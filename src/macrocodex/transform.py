"""Transformations from 02 §5: wait migration, no-equipset mode, book remap.

apply_plan() turns loaded canonical books (40-book numbering) into output
books placed where the plan says, with every navigation line rewritten.
"""
import copy
import math
import re

from .load import CANONICAL_JOBS

_BARE_WAIT = re.compile(r"^/wait\s+(\d+(?:\.\d+)?)\s*$", re.I)
_TRAILING_WAIT = re.compile(r"\s*<wait\s+(\d+)>$")
_MACRO_BOOK = re.compile(r"^/macro book (\d+)\b(.*)$")
_MACRO_SET = re.compile(r"^/macro set (\d+)\b(.*)$")
_EQUIPSET = re.compile(r"^/equipset\b")
_NAV_TITLE = re.compile(r"^>Set \d+$")


# --- wait migration ---------------------------------------------------------

def migrate_wait_lines(lines):
    """Fold legacy `/wait n` lines into the previous line as `<wait n>`.

    Waits round up to whole seconds and add to an existing trailing wait.
    A wait on the first line has nothing to attach to and is kept, so
    validation (V5) reports it. Returns (new_lines, unmigrated_count).
    """
    out, stuck = [], 0
    for line in lines:
        m = _BARE_WAIT.match(line)
        if not m:
            out.append(line)
            continue
        if not out:
            out.append(line)
            stuck += 1
            continue
        n = math.ceil(float(m.group(1)))
        prev = out[-1]
        existing = _TRAILING_WAIT.search(prev)
        if existing:
            n += int(existing.group(1))
            prev = prev[:existing.start()]
        out[-1] = f"{prev} <wait {n}>" if n > 0 else prev
    return out, stuck


def iter_macros(obj):
    """Yield every macro dict in a set, a book, or a list of either."""
    if isinstance(obj, list):
        for item in obj:
            yield from iter_macros(item)
    elif isinstance(obj, dict):
        if "sets" in obj:
            yield from iter_macros(obj["sets"])
        elif "ctrl" in obj or "alt" in obj:
            for row in ("ctrl", "alt"):
                for macro in obj.get(row) or []:
                    if isinstance(macro, dict):
                        yield macro


def migrate_waits_in(doc):
    """Migrate every macro in a canonical document in place. Returns (changed, stuck)."""
    changed = stuck = 0
    for macro in iter_macros(doc):
        new, s = migrate_wait_lines(macro.get("lines", []))
        stuck += s
        if new != macro.get("lines"):
            macro["lines"] = new
            changed += 1
    return changed, stuck


# --- no-equipset mode -------------------------------------------------------

def strip_equipsets(macro):
    """Drop /equipset lines; None if nothing is left. A trailing wait that only
    delayed a removed line is dropped too (the last line never needs one)."""
    if macro is None:
        return None
    lines = [l for l in macro["lines"] if not _EQUIPSET.match(l)]
    if len(lines) == len(macro["lines"]):
        return macro
    if not lines:
        return None
    lines[-1] = _TRAILING_WAIT.sub("", lines[-1])
    return dict(macro, lines=lines)


# --- book remap -------------------------------------------------------------

def _canonical_target(n, plan):
    """Map a canonical book number to ("job"|"section", key, plan_book or None)."""
    for job, canon in CANONICAL_JOBS.items():
        if canon == n:
            return "job", job, plan["jobMap"].get(job)
    for key, info in plan["sharedBooks"].items():
        if info["canon"] == n and key in plan["sections"]:
            return "section", key, plan["sections"][key]["book"]
    return None


def _shift_set(s, section, plan):
    if section is None or s in plan["sharedSets"]:      # a shared set (Common) is the same set everywhere
        return s
    return s + plan["sections"][section]["set"] - 1


def remap_macro(macro, context, plan):
    """Rewrite /macro book|set lines from canonical to plan numbering.

    context is the section key whose sets this macro lives in, or None.
    Returns None when the macro jumps to a job the plan doesn't place. In mirror mode the data
    already uses game numbers, so nothing changes.
    """
    if macro is None or plan.get("mode") == "mirror":
        return macro
    section = context
    lines = []
    for line in macro["lines"]:
        m = _MACRO_BOOK.match(line)
        if m:
            target = _canonical_target(int(m.group(1)), plan)
            if target is None:
                lines.append(line)  # unknown book: leave it for V8 to report
                section = None
                continue
            kind, key, book = target
            if book is None:
                return None
            section = key if kind == "section" else None
            lines.append(f"/macro book {book}{m.group(2)}")
            continue
        m = _MACRO_SET.match(line)
        if m:
            lines.append(f"/macro set {_shift_set(int(m.group(1)), section, plan)}{m.group(2)}")
            continue
        lines.append(line)
    if lines == macro["lines"]:
        return macro
    out = dict(macro, lines=lines)
    if _NAV_TITLE.match(macro["title"]) and len(lines) == 1:
        m = _MACRO_SET.match(lines[0])
        if m:
            out["title"] = f">Set {m.group(1)}"
    return out


def unremap_macro(macro, context, plan, section_sizes):
    """Inverse of remap_macro: game text back to canonical numbering (for pull).

    context is the section key whose canonical set this slot belongs to, or None.
    section_sizes is {section key: number of canonical sets}; in a shared book
    (20-book layout) the set number after a `/macro book` line tells which
    section the jump lands in. Lines that name an unknown book are left alone. In mirror mode
    nothing changes.
    """
    if macro is None or plan.get("mode") == "mirror":
        return macro
    section = context
    lines = []
    src = macro["lines"]
    for i, line in enumerate(src):
        m = _MACRO_BOOK.match(line)
        if m:
            game = int(m.group(1))
            nxt = next((_MACRO_SET.match(l) for l in src[i + 1:] if _MACRO_SET.match(l)), None)
            target = _game_target(game, int(nxt.group(1)) if nxt else None, plan, section_sizes)
            if target is None:
                lines.append(line)
                section = None
                continue
            kind, key, canon = target
            section = key if kind == "section" else None
            lines.append(f"/macro book {canon}{m.group(2)}")
            continue
        m = _MACRO_SET.match(line)
        if m:
            s = int(m.group(1))
            if section is not None and s not in plan["sharedSets"]:
                s = s - plan["sections"][section]["set"] + 1
            lines.append(f"/macro set {s}{m.group(2)}")
            continue
        lines.append(line)
    if lines == src:
        return macro
    out = dict(macro, lines=lines)
    if _NAV_TITLE.match(macro["title"]) and len(lines) == 1:
        m = _MACRO_SET.match(lines[0])
        if m:
            out["title"] = f">Set {m.group(1)}"
    return out


def _game_target(game, game_set, plan, section_sizes):
    """Game book number (and the set it jumps to) -> ("job"|"section", key, canonical number)."""
    for job, n in plan["jobMap"].items():
        if n == game:
            return "job", job, CANONICAL_JOBS[job]
    here = [(key, sec) for key, sec in plan["sections"].items() if sec["book"] == game]
    for key, sec in here:
        if game_set is not None and sec["set"] <= game_set < sec["set"] + section_sizes.get(key, 1):
            return "section", key, plan["sharedBooks"][key]["canon"]
    if here and game_set is None:
        key = here[0][0]
        return "section", key, plan["sharedBooks"][key]["canon"]
    return None


def _map_set(s, context, plan):
    """Apply remap then no-equipset mode to every slot of a set (copy)."""
    s = copy.deepcopy(s)
    for row in ("ctrl", "alt"):
        if not isinstance(s.get(row), list):
            continue
        new = []
        for macro in s[row]:
            if isinstance(macro, dict) and isinstance(macro.get("lines"), list):
                macro = remap_macro(macro, context, plan)
                if not plan["equipsetsSupported"]:
                    macro = strip_equipsets(macro)
            new.append(macro)
        s[row] = new
    return s


def resolved_common(common, plan):
    """Common (Set 10) after the plan's remapping, or None when the layout shares no Set 10."""
    return None if common is None else _map_set(common, None, plan)


def resolved_shared(codex):
    """{set number: resolved set} for every set the layout puts in every book."""
    return {n: _map_set(s, None, codex["plan"]) for n, s in codex["shared"].items()}


def apply_plan(codex):
    """Place canonical books into plan books. Returns (out_books, common, errors).

    out_books: {book_number: {"book", "names", "kinds", "sets": {n: set}}}.
    Each output set carries "_origin" (e.g. "Chat set 1") and "_kind".
    """
    plan = codex["plan"]
    out, errors = {}, []
    for book in codex["books"]:
        kind = book["kind"]
        if kind == "mirror":
            dest = book["book"]                    # already the game book
        elif kind in plan["sharedBooks"]:
            dest = plan["sections"][kind]["book"]
        else:
            dest = plan["jobMap"][book["name"]]
        ob = out.setdefault(dest, {"book": dest, "names": [], "kinds": set(), "sets": {}})
        ob["names"].append(book["name"])
        ob["kinds"].add(kind)
        for s in book["sets"]:
            n = s.get("set")
            is_common = n in plan["sharedSets"]  # Common, and Social in the center layout
            context = kind if kind in plan["sharedBooks"] and not is_common else None
            target = n if is_common or context is None else _shift_set(n, context, plan)
            if not isinstance(target, int) or not 1 <= target <= 10:
                errors.append(f"book {dest} ({book['name']}): set {n} lands on set {target}, outside 1-10")
                continue
            placed = _map_set(s, context, plan)
            placed["_origin"] = plan["sharedSets"][n] if is_common else f"{book['name']} set {n}"
            placed["_src"] = None if is_common else (book["name"], n)  # canonical book name and set
            placed["_kind"] = kind
            if target in ob["sets"]:
                prev = ob["sets"][target]
                if is_common and _strip(prev) == _strip(placed):
                    continue  # several sections share one book: Common once
                errors.append(f"book {dest}: set {target} claimed by both {prev['_origin']} and {placed['_origin']}")
                continue
            ob["sets"][target] = placed
    return out, resolved_common(codex["common"], plan), errors


def _strip(s):
    return {k: v for k, v in s.items() if not k.startswith("_")}
