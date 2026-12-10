"""Macro layouts: the structural rules of a macro system, read from JSON files in layouts/.

A plan names its layout with "layout": "<name>" (layouts/<name>.json) or a path ending in
.json relative to the plan; the default is "classic". See docs/LAYOUTS.md for the format.

A layout says:
- sharedSets   sets identical in every book, injected from a data file (rule V10)
- sharedBooks  books shared by every job (classic's Hub/Chat/Emotes), placed by the plan
- copies       sets that must copy another set, wholly or in some slots (V11)
- fixed        slots every job-book set must hold, literally or as a copy of a shared slot (V12)
- sharedChecks a shared set's slot that must hold certain lines (V12)
- skeleton     what a job book without data gets: the fixed slots on these sets

Everything else (line rules, equipsets, game files, remaps) is the same for every layout.
"""
import copy
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LAYOUTS_DIR = os.path.join(ROOT, "layouts")
JOB_BOOKS = range(1, 23)                 # canonical job books (01 §4); shared books must avoid them
ROW_NAMES = {"ctrl": "Ctrl", "alt": "Alt"}
_KEYS = {"name", "description", "sharedSets", "sharedBooks", "copies", "fixed", "sharedChecks", "skeleton"}


class LayoutError(Exception):
    """A layout file is missing or malformed; the message names the file and the key."""


def available(folder=LAYOUTS_DIR):
    """Names of the layouts in the layouts/ folder."""
    if not os.path.isdir(folder):
        return []
    return sorted(f[:-5] for f in os.listdir(folder) if f.endswith(".json"))


def path_for(ref, plan_dir=None, folder=LAYOUTS_DIR):
    """A layout reference from a plan -> file path. A name is looked up in layouts/; a path ending in
    .json is relative to the plan's folder."""
    if ref.endswith(".json"):
        return os.path.normpath(os.path.join(plan_dir or os.getcwd(), ref))
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", ref):
        raise LayoutError(f"layout name {ref!r} must be a plain name (or a path ending in .json)")
    return os.path.join(folder, ref + ".json")


_cache = {}


def load_layout(ref, plan_dir=None, folder=LAYOUTS_DIR):
    """Read and check a layout. Cached by path and modification time."""
    path = path_for(ref, plan_dir, folder)
    try:
        stamp = os.stat(path).st_mtime_ns
    except OSError:
        known = ", ".join(available(folder)) or "none"
        raise LayoutError(f"layout {ref!r}: {path} not found (layouts in {folder}: {known})")
    hit = _cache.get(path)
    if hit and hit[0] == stamp:
        return hit[1]
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError) as e:
        raise LayoutError(f"{path}: {e}")
    layout = Layout(raw, path)
    _cache[path] = (stamp, layout)
    return layout


# --- parsing helpers -------------------------------------------------------------------

def parse_sets(spec, where):
    """[1, 3] or "1-9" or "1,3-5" -> sorted list of set numbers; "all" -> None (every set)."""
    if spec == "all":
        return None
    if isinstance(spec, list):
        nums = spec
    elif isinstance(spec, str):
        nums = []
        for part in spec.split(","):
            m = re.fullmatch(r"\s*(\d+)\s*(?:-\s*(\d+)\s*)?", part)
            if not m:
                raise LayoutError(f"{where}: bad set list {spec!r} (use [1, 3], \"1-9\", \"1,3-5\" or \"all\")")
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
            if a > b:
                raise LayoutError(f"{where}: bad range {part.strip()!r}")
            nums.extend(range(a, b + 1))
    else:
        raise LayoutError(f"{where}: sets must be a list or a string, got {spec!r}")
    for n in nums:
        if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 10:
            raise LayoutError(f"{where}: set {n!r} is not 1-10")
    return sorted(set(nums))


def parse_slots(spec, where):
    """"Ctrl 10" or "Alt 5-10" (or a list of them) -> list of (row, index) in Ctrl-then-Alt order."""
    specs = spec if isinstance(spec, list) else [spec]
    out = set()
    for s in specs:
        m = re.fullmatch(r"\s*(ctrl|alt)\s+(\d+)\s*(?:-\s*(\d+)\s*)?", str(s), re.I)
        if not m:
            raise LayoutError(f"{where}: bad slot {s!r} (use \"Ctrl 10\" or \"Alt 5-10\")")
        a, b = int(m.group(2)), int(m.group(3) or m.group(2))
        if not 1 <= a <= b <= 10:
            raise LayoutError(f"{where}: slot numbers in {s!r} must be 1-10")
        out.update((m.group(1).lower(), i - 1) for i in range(a, b + 1))
    return sorted(out, key=lambda rs: (rs[0] != "ctrl", rs[1]))


def parse_slot(spec, where):
    slots = parse_slots(spec, where)
    if len(slots) != 1:
        raise LayoutError(f"{where}: {spec!r} must name one slot")
    return slots[0]


def _macro(raw, where):
    if not isinstance(raw, dict) or not isinstance(raw.get("title"), str) or not isinstance(raw.get("lines"), list) \
            or not all(isinstance(l, str) for l in raw["lines"]):
        raise LayoutError(f"{where}: a macro needs \"title\" (text) and \"lines\" (list of text)")
    return {"title": raw["title"], "lines": list(raw["lines"])}


def _only(raw, allowed, where):
    if not isinstance(raw, dict):
        raise LayoutError(f"{where}: expected an object")
    extra = set(raw) - set(allowed)
    if extra:
        raise LayoutError(f"{where}: unknown key(s) {', '.join(sorted(extra))} (allowed: {', '.join(sorted(allowed))})")


def _int(value, where, lo, hi):
    if not isinstance(value, int) or isinstance(value, bool) or not lo <= value <= hi:
        raise LayoutError(f"{where}: must be a number {lo}-{hi}, got {value!r}")
    return value


# --- the layout -------------------------------------------------------------------------------

class Layout:
    def __init__(self, raw, path="<memory>"):
        where = os.path.basename(path)
        self.path = path
        _only(raw, _KEYS, where)
        self.name = raw.get("name") or os.path.splitext(where)[0]
        self.description = raw.get("description", "")

        self.shared = {}             # {set number: (data file, label)}
        for k, s in enumerate(raw.get("sharedSets", [])):
            w = f"{where} sharedSets[{k}]"
            _only(s, {"set", "file", "label"}, w)
            n = _int(s.get("set"), f"{w}.set", 1, 10)
            if n in self.shared:
                raise LayoutError(f"{w}: set {n} is listed twice")
            if not isinstance(s.get("file"), str) or not s["file"].endswith(".json"):
                raise LayoutError(f"{w}.file: needs a .json data file name")
            self.shared[n] = (s["file"], s.get("label") or f"Set {n}")

        self.shared_books = {}       # {key: {"canon": book, "title": title}}
        for k, s in enumerate(raw.get("sharedBooks", [])):
            w = f"{where} sharedBooks[{k}]"
            _only(s, {"key", "book", "title"}, w)
            key = s.get("key")
            if not isinstance(key, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", key):
                raise LayoutError(f"{w}.key: a lower-case name such as \"hub\", got {key!r}")
            book = _int(s.get("book"), f"{w}.book", 1, 40)
            if book in JOB_BOOKS:
                raise LayoutError(f"{w}.book: {book} is a job book (1-22); shared books use 23-40")
            if key in self.shared_books or any(b["canon"] == book for b in self.shared_books.values()):
                raise LayoutError(f"{w}: key {key!r} or book {book} is listed twice")
            if not isinstance(s.get("title"), str) or not s["title"]:
                raise LayoutError(f"{w}.title: needs the book's name (its data file's \"name\")")
            self.shared_books[key] = {"canon": book, "title": s["title"]}

        self.copies = []
        for k, c in enumerate(raw.get("copies", [])):
            w = f"{where} copies[{k}]"
            _only(c, {"sets", "of", "slots", "note"}, w)
            sets = parse_sets(c.get("sets"), f"{w}.sets")
            if sets is None:
                raise LayoutError(f"{w}.sets: \"all\" is not allowed here; list the sets")
            raw_of = c.get("of")
            if isinstance(raw_of, list):
                if not raw_of:
                    raise LayoutError(f"{w}.of: list at least one set")
                of = [_int(x, f"{w}.of", 1, 10) for x in raw_of]
            else:
                of = [_int(raw_of, f"{w}.of", 1, 10)]
            for x in of:
                if x in sets:
                    raise LayoutError(f"{w}: set {x} can't copy itself")
            slots = parse_slots(c["slots"], f"{w}.slots") if "slots" in c else \
                [(r, i) for r in ("ctrl", "alt") for i in range(10)]
            self.copies.append({"sets": sets, "of": of, "slots": slots, "note": c.get("note")})

        self.fixed = []
        for k, f in enumerate(raw.get("fixed", [])):
            w = f"{where} fixed[{k}]"
            _only(f, {"sets", "slot", "macro"}, w)
            sets = parse_sets(f.get("sets"), f"{w}.sets")
            slot = parse_slot(f.get("slot"), f"{w}.slot")
            m = f.get("macro")
            if isinstance(m, dict) and "from" in m:
                _only(m, {"from", "slot"}, f"{w}.macro")
                src = _int(m["from"], f"{w}.macro.from", 1, 10)
                if src not in self.shared:
                    raise LayoutError(f"{w}.macro.from: set {src} is not one of this layout's sharedSets")
                macro = ("from", src, parse_slot(m.get("slot"), f"{w}.macro.slot"))
            else:
                macro = ("literal", _macro(m, f"{w}.macro"))
            self.fixed.append({"sets": sets, "slot": slot, "macro": macro})

        self.shared_checks = []
        for k, c in enumerate(raw.get("sharedChecks", [])):
            w = f"{where} sharedChecks[{k}]"
            _only(c, {"set", "slot", "lines", "message"}, w)
            n = _int(c.get("set"), f"{w}.set", 1, 10)
            if n not in self.shared:
                raise LayoutError(f"{w}.set: set {n} is not one of this layout's sharedSets")
            slot = parse_slot(c.get("slot"), f"{w}.slot")
            lines = c.get("lines")
            if not isinstance(lines, list) or not all(isinstance(l, str) for l in lines):
                raise LayoutError(f"{w}.lines: a list of macro lines")
            label = self.shared[n][1]
            message = c.get("message") or f"{label} {ROW_NAMES[slot[0]]} {slot[1] + 1} must be {' / '.join(lines)}"
            self.shared_checks.append({"set": n, "slot": slot, "lines": lines, "message": message})

        sk = raw.get("skeleton", {})
        _only(sk, {"sets", "name", "purpose"}, f"{where} skeleton")
        default_sets = [n for n in range(1, 11) if n not in self.shared]
        sets = parse_sets(sk.get("sets", default_sets), f"{where} skeleton.sets")
        self.skeleton_sets = [n for n in (sets or default_sets) if n not in self.shared]
        self.skeleton_name = sk.get("name", "Skeleton")
        self.skeleton_purpose = sk.get("purpose", "Fixed slots only.")

    @property
    def sections(self):
        """Keys of the shared books, in file order."""
        return tuple(self.shared_books)

    def fixed_for(self, set_no, shared):
        """{(row, index): macro} that a job-book set must hold. `shared` maps set numbers to the shared
        sets (resolved for validation, as loaded for skeletons). A rule whose source set is missing or
        malformed is left out."""
        out = {}
        for f in self.fixed:
            if f["sets"] is not None and set_no not in f["sets"]:
                continue
            kind = f["macro"][0]
            if kind == "literal":
                out[f["slot"]] = f["macro"][1]
                continue
            src, (row, i) = f["macro"][1], f["macro"][2]
            s = shared.get(src)
            if isinstance(s, dict) and isinstance(s.get(row), list) and len(s[row]) == 10:
                out[f["slot"]] = s[row][i]
        return out

    def skeleton(self, job, number, shared):
        """A job book with no data: the fixed slots on the skeleton sets."""
        sets = []
        for n in self.skeleton_sets:
            s = {"set": n, "name": self.skeleton_name, "purpose": self.skeleton_purpose,
                 "ctrl": [None] * 10, "alt": [None] * 10}
            for (row, i), macro in self.fixed_for(n, shared).items():
                s[row][i] = copy.deepcopy(macro)
            sets.append(s)
        return {"book": number, "name": job, "sets": sets}
