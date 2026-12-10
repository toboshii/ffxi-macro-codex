"""Move macros between the canonical JSON in data/ and the game's USER folder.

push  data/ -> mcr*.dat   (plan_push / apply_push)
pull  mcr*.dat -> data/   (plan_pull)
plus backups, restore, a running-game check, atomic writes and USER folder discovery.

Nothing here touches a file until apply_* runs, so --dry-run is just "plan, then print".
"""
import copy
import glob
import json
import os
import re
import shutil
import time

from . import atnames, gamefile
from .load import CANONICAL_JOBS, LoadError, load
from .transform import _map_set, apply_plan, unremap_macro

BACKUP_DIR = "macrocodex-backups"
GAME_PROCESSES = ("pol.exe", "ffxiboot.exe", "ffxi.exe", "xiloader.exe")
SETS = range(1, 11)


class SyncError(Exception):
    """Stop before writing anything; the message says what to fix."""


# --- the USER folder -------------------------------------------------------

_PF = ("Program Files (x86)", "Program Files")
_GAME = ("PlayOnline", "SquareEnix", "FINAL FANTASY XI", "USER", "*", "mcr.ttl")


def find_user_dirs(home=None):
    """Character folders (USER/<id>) found in the usual Wine / Proton / Windower prefixes."""
    home = home or os.path.expanduser("~")
    prefixes = [
        (home, ".var", "app", "*", "data", "prefixes", "*", "pfx"),
        (home, ".var", "app", "*", "data", "prefixes", "*"),
        (home, ".local", "share", "Steam", "steamapps", "compatdata", "*", "pfx"),
        (home, ".wine"),
        (home, "Games", "*", "pfx"),
        (home, "Games", "*"),
    ]
    found = set()
    for prefix in prefixes:
        for pf in _PF:
            pattern = os.path.join(*prefix, "drive_c", pf, *_GAME)
            found.update(os.path.dirname(p) for p in glob.glob(pattern))
    return sorted(found)


def resolve_user_dir(arg, env=None, home=None):
    """--user-dir, else $FFXI_USER_DIR, else the only character folder found."""
    env = os.environ if env is None else env
    path = arg or env.get("FFXI_USER_DIR")
    if path:
        return check_user_dir(path)
    found = find_user_dirs(home)
    if len(found) == 1:
        return found[0]
    if not found:
        raise SyncError("no FFXI USER folder found; pass --user-dir <path to USER/<character id>> "
                        "(or set FFXI_USER_DIR). Run `macros.py where` to list what was searched.")
    listing = "\n  ".join(found)
    raise SyncError(f"several character folders found; pass --user-dir with one of:\n  {listing}")


def check_user_dir(path, force=False):
    path = os.path.abspath(os.path.expanduser(path))
    if not os.path.isdir(path):
        raise SyncError(f"{path} is not a folder")
    if not force and not os.path.isfile(os.path.join(path, "mcr.ttl")):
        raise SyncError(f"{path} has no mcr.ttl, so it doesn't look like a character folder "
                        f"(USER/<id>). Use --force to write there anyway.")
    return path


# --- safety ------------------------------------------------------------------

def running_game_processes(proc="/proc"):
    """Names of FFXI processes that look alive (Wine shows them as Windows paths)."""
    hits = set()
    try:
        entries = os.listdir(proc)
    except OSError:
        return []
    for pid in entries:
        if not pid.isdigit():
            continue
        try:
            with open(os.path.join(proc, pid, "cmdline"), "rb") as f:
                parts = f.read().split(b"\0")
        except OSError:
            continue
        for part in parts:
            base = part.decode("utf-8", "replace").replace("\\", "/").rsplit("/", 1)[-1].lower()
            if base in GAME_PROCESSES:
                hits.add(base)
    return sorted(hits)


def atomic_write(path, data):
    """Write via a temp file in the same folder, then rename; verify by reading back."""
    tmp = path + ".macrocodex-tmp"
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    with open(path, "rb") as f:
        if f.read() != data:
            raise SyncError(f"{path}: contents differ after writing")


def _game_files(user_dir):
    return sorted(f for f in os.listdir(user_dir)
                  if f.startswith("mcr") and os.path.isfile(os.path.join(user_dir, f)))


def backup(user_dir, now=None):
    """Copy every mcr* file to USER/<id>/macrocodex-backups/<timestamp>/. Returns that path."""
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(now))
    root = os.path.join(user_dir, BACKUP_DIR)
    dest, n = os.path.join(root, stamp), 1
    while os.path.exists(dest):
        n += 1
        dest = os.path.join(root, f"{stamp}-{n}")
    os.makedirs(dest)
    for name in _game_files(user_dir):
        shutil.copy2(os.path.join(user_dir, name), os.path.join(dest, name))
    return dest


def list_backups(user_dir):
    root = os.path.join(user_dir, BACKUP_DIR)
    return sorted(os.listdir(root)) if os.path.isdir(root) else []


def restore(user_dir, name=None):
    """Put a backup back (newest by default). The current files are backed up first and
    files that did not exist when the backup was made are removed, so the folder
    ends up exactly as it was. Returns (restored name, safety backup path)."""
    found = list_backups(user_dir)
    if not found:
        raise SyncError(f"no backups in {os.path.join(user_dir, BACKUP_DIR)}")
    name = name or found[-1]
    if name not in found:
        raise SyncError(f"no backup named {name!r}; have: {', '.join(found)}")
    src = os.path.join(user_dir, BACKUP_DIR, name)
    safety = backup(user_dir)
    keep = set(os.listdir(src))
    for f in _game_files(user_dir):
        if f not in keep:
            os.remove(os.path.join(user_dir, f))
    for f in keep:
        with open(os.path.join(src, f), "rb") as fh:
            atomic_write(os.path.join(user_dir, f), fh.read())
    return name, safety


# --- slots -------------------------------------------------------------------

def _same_slots(a, b):
    """Two lists of slots hold the same macros (compared as stored bytes)."""
    return len(a) == len(b) and all(gamefile.same_macro(x, y) for x, y in zip(a, b))


def _same_lines(a, b):
    return gamefile.same_macro({"title": "x", "lines": a}, {"title": "x", "lines": b})


def _plain(macro):
    """A canonical or game macro as {"title","lines"} (placeholders and extras dropped)."""
    if macro is None:
        return None
    return {"title": macro["title"], "lines": list(macro["lines"])}


def _slots_of(placed_set):
    return [_plain(m) for m in placed_set["ctrl"]] + [_plain(m) for m in placed_set["alt"]]


# --- push --------------------------------------------------------------------

def plan_push(out_books, plan, user_dir, books=None, set_book_names=False, force=False):
    """Work out what pushing would change. Reads the game folder, writes nothing.

    Returns {"sets": [...], "titles": [...], "errors": [...]}. Each set entry has
    book, set, path, kind ("managed" | "blanked"), filled, overwritten, new (a GameSet).
    """
    selected = sorted(out_books)
    if books:
        unknown = set(books) - set(out_books)
        if unknown:
            raise SyncError(f"--books {sorted(unknown)}: not managed by this plan (managed: {selected})")
        selected = sorted(books)
    result = {"sets": [], "titles": [], "errors": [], "books": selected}
    for b in selected:
        ob = out_books[b]
        for n in SETS:
            managed = n in ob["sets"]
            if not managed and plan["baseline"] != "blank":
                continue
            desired = _slots_of(ob["sets"][n]) if managed else [None] * gamefile.SLOTS
            path = gamefile.set_path(user_dir, b, n)
            try:
                old = gamefile.read_set(user_dir, b, n)
                new = old.with_slots(desired)
            except gamefile.GameFileError as e:
                result["errors"].append(str(e))
                continue
            if old.exists and not old.md5_valid and not force:
                result["errors"].append(f"{path}: checksum does not match; the file may be damaged "
                                        f"(use --force to overwrite it)")
                continue
            if gamefile.sets_equal(old, new) or (not old.exists and not any(desired)):
                continue
            before = old.slots
            result["sets"].append({
                "book": b, "set": n, "path": path, "kind": "managed" if managed else "blanked",
                "filled": sum(1 for m in desired if m),
                "overwritten": sum(1 for o, d in zip(before, desired) if o and o != d),
                "cleared": sum(1 for o in before if o) if not managed else 0,
                "new": new,
            })
    if set_book_names:
        result["titles"] = _plan_titles(out_books, selected, user_dir, result["errors"])
    return result


def _plan_titles(out_books, selected, user_dir, errors):
    names = {b: " + ".join(out_books[b]["names"]) for b in selected}
    out = []
    for first, last in ((1, 20), (21, 40)):
        group = {b: n for b, n in names.items() if first <= b <= last}
        if not group:
            continue
        try:
            built = gamefile.build_titles(user_dir, first, group)
        except gamefile.GameFileError as e:
            errors.append(str(e))
            continue
        if built is None:
            errors.append(f"no {os.path.basename(gamefile.ttl_path(user_dir, first))} in {user_dir}; "
                          f"cannot set book names")
            continue
        path, data = built
        with open(path, "rb") as f:
            if f.read() != data:
                out.append({"path": path, "data": data, "books": sorted(group)})
    return out


def apply_push(result, user_dir, force=False, procs=None):
    """Back up, then write every planned file atomically. Returns the backup path (or None)."""
    if not result["sets"] and not result["titles"]:
        return None
    running = running_game_processes() if procs is None else procs
    if running and not force:
        raise SyncError(f"the game looks like it is running ({', '.join(running)}). It saves macros on "
                        f"logout and would overwrite this push: log out and close it, or use --force.")
    dest = backup(user_dir)
    for s in result["sets"]:
        atomic_write(s["path"], s["new"].to_bytes())
    for t in result["titles"]:
        atomic_write(t["path"], t["data"])
    return dest


# --- which plan does the game hold? -----------------------------------------------

# A pull with the wrong plan (say the default one while the game holds the center layout) rewrites that
# plan's data with another layout's macros. This notices it: how much of each plan's managed macros does
# the game hold? Ask when another plan matches well and beats this one by a clear margin.
MATCH_HIGH, MATCH_GAP = 0.6, 0.25


def plan_match(plan_path, user_dir):
    """Fraction (0-1) of a plan's macros that the game holds, over the sets that have data (books with
    a data file, plus the shared sets) and the slots where either side has something. None if there
    is nothing to compare."""
    return _score(plan_path, user_dir)[0]


def _score(plan_path, user_dir):
    """(match fraction or None, the plan's book count)."""
    keep = atnames.language
    try:
        codex = load(plan_path)
    finally:
        atnames.language = keep
    out_books, _common, _errors = apply_plan(codex)
    total = same = 0
    for b in sorted(out_books):
        ob = out_books[b]
        if ob["kinds"] == {"skeleton"}:
            continue
        for n, placed in ob["sets"].items():
            try:
                game = gamefile.read_set(user_dir, b, n).slots
            except gamefile.GameFileError:
                continue
            for want, have in zip(_slots_of(placed), game):
                if want is None and have is None:
                    continue
                total += 1
                same += gamefile.same_macro(want, have)
    return (same / total if total else None), codex["plan"]["bookCount"]


def other_plans(plan_path):
    """The other plan files in the same data tree: data/plan*.json and data/*/plan*.json, where data/
    is this plan's folder, or its parent when this plan sits in a layout folder such as data/center/."""
    here = os.path.abspath(plan_path)
    base = os.path.dirname(here)
    if os.path.isfile(os.path.join(os.path.dirname(base), "plan.json")):
        base = os.path.dirname(base)
    found = set(glob.glob(os.path.join(base, "plan*.json"))) | set(glob.glob(os.path.join(base, "*", "plan*.json")))
    return sorted(p for p in found if os.path.abspath(p) != here)


def layout_check(plan_path, user_dir):
    """None when the plan looks right; otherwise {"current", "best_path", "best"}: another plan matches
    the game much better than this one."""
    current, book_count = _score(plan_path, user_dir)
    if current is None:
        return None
    best_path, best, best_key = None, 0.0, None
    for other in other_plans(plan_path):
        try:
            score, count = _score(other, user_dir)
        except (LoadError, SyncError):
            continue
        if score is None:
            continue
        key = (round(score, 3), count == book_count, -len(other))      # ties: same book count, then shorter name
        if best_key is None or key > best_key:
            best_path, best, best_key = other, score, key
    if best_path and best >= MATCH_HIGH and best - current >= MATCH_GAP:
        return {"current": current, "best_path": best_path, "best": best}
    return None


# --- pull --------------------------------------------------------------------

def _dump(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _section_sizes(codex):
    return {b["kind"]: len(b["sets"]) - len(codex["shared"])
            for b in codex["books"] if b["kind"] in codex["plan"]["sharedBooks"]}


def _canonical_row(game_macros, expected, existing, context, plan, sizes):
    """One row: keep the existing canonical slot when the game still holds what pushing it
    would have produced; otherwise take the game's macro back into canonical numbering."""
    out, changed = [], 0
    for g, e, old in zip(game_macros, expected, existing):
        if gamefile.same_macro(g, e):
            out.append(old)
            continue
        changed += 1
        new = unremap_macro(g, context, plan, sizes)
        if new is not None and old and "placeholder" in old and _same_lines(new["lines"], old["lines"]):
            new = dict(new, placeholder=old["placeholder"])
        out.append(new)
    return out, changed


def plan_pull(codex, out_books, plan, user_dir, books=None, add_books=None, update_common=False):
    """Work out what pulling would change in data/. Reads the game folder, writes nothing.

    books: restrict to these game book numbers. add_books: game books with no data file yet,
    to be created as new job books. Returns {"files": {path: new text}, "changes": [...],
    "drift": [...], "warnings": [...]}.

    In mirror mode every game book that holds macros is pulled: books without a data file get one,
    named from the game's book titles, so add_books is not needed.
    """
    sizes = _section_sizes(codex)
    result = {"files": {}, "changes": [], "drift": [], "warnings": []}
    shared = codex["shared"]
    seen_shared = {n: {} for n in shared}      # set number -> {game book: slots}
    mirror = plan["mode"] == "mirror"
    if mirror and add_books:
        raise SyncError("--add-books is not needed in mirror mode: pull takes every book that holds macros")
    for b in add_books or ():
        if b not in out_books or out_books[b]["kinds"] != {"skeleton"}:
            raise SyncError(f"--add-books {b}: not a job book without data (those are: "
                            f"{sorted(k for k, v in out_books.items() if v['kinds'] == {'skeleton'})})")

    by_name = {b["name"]: b for b in codex["books"]}
    docs = {}                                   # book name -> (path, parsed JSON, original text)

    def doc(name):
        if name not in docs:
            path = os.path.join(plan["dataDir"], by_name[name]["_file"])
            parsed = _read(path)
            docs[name] = (path, parsed, copy.deepcopy(parsed))
        return docs[name]

    wanted = set(books) if books else None
    if mirror:
        _pull_mirror_new(result, codex, plan, user_dir, out_books, wanted, shared)
    for b in sorted(out_books):
        ob = out_books[b]
        if wanted is not None and b not in wanted and b not in (add_books or ()):
            continue
        kinds = ob["kinds"]
        is_new = b in (add_books or ())
        if kinds == {"skeleton"} and not is_new:
            for n in shared:                     # still watch the shared sets
                seen_shared[n][b] = _read_game_set(user_dir, b, n).slots
            continue
        for n in SETS:
            game = _read_game_set(user_dir, b, n)
            if n in shared:
                seen_shared[n][b] = game.slots
                continue
            if game.exists and not game.md5_valid:
                result["warnings"].append(f"{gamefile.set_filename(b, n)}: checksum does not match")
            g_slots = game.slots
            placed = ob["sets"].get(n)
            if placed is not None and placed.get("_src") and not is_new:
                _pull_managed(result, doc, b, n, placed, g_slots, plan, sizes)
            elif kinds <= {"job", "mirror"} and not is_new and any(g_slots):
                _pull_new_set(result, doc, ob, b, n, g_slots, plan, sizes)
            elif is_new and any(g_slots):
                _pull_new_book(result, ob, b, n, g_slots, plan, sizes, codex)

    for name, (path, parsed, original) in docs.items():
        if parsed != original:          # compare content: a hand-formatted file is left alone
            result["files"][path] = _dump(parsed)

    _finish_shared(result, codex, plan, seen_shared, shared, update_common, sizes)
    _finish_new_books(result, plan)
    return result


def _read_game_set(user_dir, b, n):
    try:
        return gamefile.read_set(user_dir, b, n)
    except gamefile.GameFileError as e:
        raise SyncError(str(e))


def _pull_managed(result, doc, b, n, placed, g_slots, plan, sizes):
    name, canon_set = placed["_src"]
    path, parsed, _ = doc(name)
    target = next((s for s in parsed["sets"] if s["set"] == canon_set), None)
    if target is None:
        return
    context = placed["_kind"] if placed["_kind"] in plan["sharedBooks"] else None
    expected = _slots_of(placed)
    ctrl, c1 = _canonical_row(g_slots[:10], expected[:10], target["ctrl"], context, plan, sizes)
    alt, c2 = _canonical_row(g_slots[10:], expected[10:], target["alt"], context, plan, sizes)
    if c1 + c2:
        target["ctrl"], target["alt"] = ctrl, alt
        result["changes"].append({"book": b, "set": n, "name": name, "canon_set": canon_set,
                                  "slots": c1 + c2, "new": False})


def _pull_new_set(result, doc, ob, b, n, g_slots, plan, sizes):
    job = next(iter(ob["names"]))
    path, parsed, _ = doc(job)
    if any(s["set"] == n for s in parsed["sets"]):
        return
    ctrl = [unremap_macro(m, None, plan, sizes) for m in g_slots[:10]]
    alt = [unremap_macro(m, None, plan, sizes) for m in g_slots[10:]]
    parsed["sets"].append({"set": n, "name": f"Set {n}", "purpose": "Pulled from the game.",
                           "ctrl": ctrl, "alt": alt})
    parsed["sets"].sort(key=lambda s: s["set"])
    result["changes"].append({"book": b, "set": n, "name": job, "canon_set": n,
                              "slots": sum(1 for m in g_slots if m), "new": True})


def _pull_new_book(result, ob, b, n, g_slots, plan, sizes, codex):
    job = next(iter(ob["names"]))
    new = result.setdefault("_new", {}).setdefault(b, {"job": job, "sets": []})
    new["sets"].append({"set": n, "name": f"Set {n}", "purpose": "Pulled from the game.",
                        "ctrl": [unremap_macro(m, None, plan, sizes) for m in g_slots[:10]],
                        "alt": [unremap_macro(m, None, plan, sizes) for m in g_slots[10:]]})
    result["changes"].append({"book": b, "set": n, "name": job, "canon_set": n,
                              "slots": sum(1 for m in g_slots if m), "new": True})


def _pull_mirror_new(result, codex, plan, user_dir, out_books, wanted, shared):
    """Mirror mode: a data file for every game book that holds macros and has none yet."""
    try:
        titles = gamefile.read_titles(user_dir, plan["bookCount"])
    except gamefile.GameFileError as e:
        raise SyncError(str(e))
    taken = {b["name"] for b in codex["books"]}
    for b in range(1, plan["bookCount"] + 1):
        if b in out_books or (wanted is not None and b not in wanted):
            continue
        sets = []
        for n in SETS:
            if n in shared:
                continue                         # injected from the shared file, like every book
            game = _read_game_set(user_dir, b, n)
            if not any(game.slots):
                continue
            if not game.md5_valid:
                result["warnings"].append(f"{gamefile.set_filename(b, n)}: checksum does not match")
            g_slots = game.slots
            sets.append({"set": n, "name": f"Set {n}", "ctrl": g_slots[:10], "alt": g_slots[10:]})
        if not sets:
            continue
        name = (titles.get(b) or "").strip() or f"Book {b}"
        if name in taken:
            name = f"{name} ({b})"
        taken.add(name)
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "book"
        path = os.path.join(plan["dataDir"], "books", f"{b:02d}-{slug}.json")
        if os.path.exists(path):
            raise SyncError(f"{path} already exists but is not book {b}; rename it or fix its 'book'")
        result["files"][path] = _dump({"book": b, "name": name, "sets": sets})
        for s in sets:
            result["changes"].append({"book": b, "set": s["set"], "name": name, "canon_set": s["set"],
                                      "slots": sum(1 for m in s["ctrl"] + s["alt"] if m), "new": True})


def _finish_new_books(result, plan):
    new = result.pop("_new", {})
    if not new:
        return
    raw = _read(plan["path"])
    for b, entry in sorted(new.items()):
        job = entry["job"]
        canon = CANONICAL_JOBS[job]
        fname = f"{canon:02d}-{job.lower()}.json"
        path = os.path.join(plan["dataDir"], "books", fname)
        if os.path.exists(path):
            raise SyncError(f"{path} already exists")
        result["files"][path] = _dump({"book": canon, "name": job, "sets": entry["sets"]})
        raw["jobBooks"][job] = plan["jobMap"][job]
    result["files"][plan["path"]] = _dump(raw)


def _finish_shared(result, codex, plan, seen, shared, update_common, sizes):
    layout = plan["layoutDef"]
    for n, per_book in sorted(seen.items()):
        label = plan["sharedSets"][n]
        # a shared file is plan-remapped before it goes into a book, so compare that form
        resolved = _map_set(shared[n], None, plan)
        want = [_plain(m) for m in resolved["ctrl"]] + [_plain(m) for m in resolved["alt"]]
        drifted = sorted(b for b, slots in per_book.items() if not _same_slots(slots, want))
        if not drifted:
            continue
        variants = {json.dumps(per_book[b], sort_keys=True) for b in drifted}
        agree = len(drifted) == len(per_book) and len(variants) == 1
        result["drift"].append({"set": n, "label": label, "books": drifted, "agree": agree,
                                "total": len(per_book)})
        if update_common and agree:
            slots = per_book[drifted[0]]
            new = copy.deepcopy(shared[n])
            new["ctrl"] = [unremap_macro(m, None, plan, sizes) for m in slots[:10]]
            new["alt"] = [unremap_macro(m, None, plan, sizes) for m in slots[10:]]
            fname = layout.shared[n][0]
            result["files"][os.path.join(plan["dataDir"], fname)] = _dump(new)
