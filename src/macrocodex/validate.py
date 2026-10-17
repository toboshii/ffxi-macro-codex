"""Validation rules V1-V13 (02 §4) plus importer limits (ADAPTER_NOTES.md).

Runs on the output model from transform.apply_plan, i.e. exactly what will
be written. Every message names book / set / slot.
"""
import re

from . import layouts
from .transform import _strip

MAX_TITLE = 8
MAX_LINES = 6
MAX_LINE_LEN = 60

_PRINTABLE = re.compile(r"^[\x20-\x7e]*$")
_BARE_WAIT = re.compile(r"^/wait\b", re.I)
_ANY_WAIT = re.compile(r"<wait\b[^>]*>", re.I)
_GOOD_TRAILING_WAIT = re.compile(r" <wait ([1-9]\d*)>$")
_MACRO_BOOK = re.compile(r"^/macro book\b\s*(\S*)")
_MACRO_SET = re.compile(r"^/macro set\b\s*(\S*)")
_EQUIPSET = re.compile(r"^/equipset\b\s*(\S*)")
_NUMBER = re.compile(r"^\d+$")
_VARIABLE = re.compile(r"[{}]")

ROWS = (("ctrl", "Ctrl"), ("alt", "Alt"))
COMBAT_SETS = (1, 3, 4, 5)


def _where(book, set_no, origin, row=None, idx=None, macro=None):
    s = f"book {book} set {set_no}"
    if row is not None:
        s += f" {row} {idx + 1}"
        if isinstance(macro, dict) and isinstance(macro.get("title"), str):
            s += f" '{macro['title']}'"
    return f"{s} [{origin}]"


def check_line(line, plan, valid_books):
    """Line-level rules V4-V9 plus importer limits. Returns a list of (rule, message)."""
    out = []
    if not isinstance(line, str):
        return [("V4", f"line is not a string: {line!r}")]
    if not line.startswith("/"):
        out.append(("V4", f"line does not start with '/': {line!r}"))
    if not _PRINTABLE.match(line):
        out.append(("V4", f"line has non-printable or non-ASCII characters: {line!r}"))
    if len(line) > MAX_LINE_LEN:
        out.append(("V4", f"line is {len(line)} characters (max {MAX_LINE_LEN}): {line!r}"))
    if _BARE_WAIT.match(line):
        out.append(("V5", f"bare wait line; use an inline <wait n> on the previous line: {line!r}"))
    waits = _ANY_WAIT.findall(line)
    if len(waits) > 1:
        out.append(("V6", f"{len(waits)} <wait> tokens on one line (max 1): {line!r}"))
    elif waits and not _GOOD_TRAILING_WAIT.search(line):
        out.append(("V6", f"<wait n> must be the last token with a whole number n >= 1: {line!r}"))
    if line.count('"') % 2:
        out.append(("V7", f"unbalanced double quotes: {line!r}"))
    m = _MACRO_BOOK.match(line)
    if m:
        arg = m.group(1)
        if not _NUMBER.match(arg):
            out.append(("V8", f"/macro book needs a book number: {line!r}"))
        elif int(arg) not in valid_books:
            out.append(("V8", f"/macro book {arg} is not a book in the plan: {line!r}"))
    m = _MACRO_SET.match(line)
    if m:
        arg = m.group(1)
        if not _NUMBER.match(arg) or not 1 <= int(arg) <= 10:
            out.append(("V8", f"/macro set needs a set 1-10: {line!r}"))
    m = _EQUIPSET.match(line)
    if m:
        if not plan["equipsetsSupported"]:
            out.append(("V9", f"/equipset used but equipsetsSupported is false: {line!r}"))
        arg = m.group(1)
        if not _NUMBER.match(arg) or not 1 <= int(arg) <= 100:
            out.append(("V9", f"/equipset needs a set 1-100: {line!r}"))
    if _VARIABLE.search(line):
        out.append(("IMP", f"braces are Macro Editor variables ({{Name}}); not allowed: {line!r}"))
    return out


def check_macro(macro, plan, valid_books):
    """Rules V2-V9 for one macro. Returns (rule, message) pairs."""
    if macro is None:
        return []
    if not isinstance(macro, dict):
        return [("V1", f"slot must be a macro object or null, got {macro!r}")]
    out = []
    title = macro.get("title")
    if not isinstance(title, str) or not 1 <= len(title) <= MAX_TITLE or not _PRINTABLE.match(title):
        out.append(("V2", f"title must be 1-{MAX_TITLE} printable ASCII characters, got {title!r}"))
    lines = macro.get("lines")
    if not isinstance(lines, list) or not 1 <= len(lines) <= MAX_LINES:
        n = len(lines) if isinstance(lines, list) else lines
        out.append(("V3", f"macro must have 1-{MAX_LINES} lines, got {n!r}"))
        lines = lines if isinstance(lines, list) else []
    for line in lines:
        out.extend(check_line(line, plan, valid_books))
    return out


def _nav_ok(macro, title, target):
    return isinstance(macro, dict) and macro.get("title") == title and macro.get("lines") == [f"/macro set {target}"]


def validate(out_books, common, plan, load_errors=(), shared=None):
    """Return (errors, warnings); both are lists of strings prefixed with the rule.

    shared is {set number: resolved set} for every set the layout puts in every
    book (transform.resolved_shared); it defaults to Common alone in Set 10.
    """
    if shared is None:
        shared = {10: common}
    errors = [f"PLACE: {e}" for e in load_errors]
    warnings = []
    valid_books = {n for n in plan["jobMap"].values() if n is not None}
    valid_books |= {s["book"] for s in plan["sections"].values()}

    for b in sorted(out_books):
        ob = out_books[b]
        is_job = ob["kinds"] <= {"job", "skeleton"}
        for set_no in sorted(ob["sets"]):
            s = ob["sets"][set_no]
            origin = s["_origin"]
            for key, label in ROWS:
                row = s.get(key)
                if not isinstance(row, list) or len(row) != 10:
                    n = len(row) if isinstance(row, list) else row
                    errors.append(f"V1: {_where(b, set_no, origin)}: '{key}' must have exactly 10 entries, got {n!r}")
                    continue
                for i, macro in enumerate(row):
                    for rule, msg in check_macro(macro, plan, valid_books):
                        errors.append(f"{rule}: {_where(b, set_no, origin, label, i, macro)}: {msg}")
                    if isinstance(macro, dict) and macro.get("placeholder"):
                        warnings.append(f"V13: {_where(b, set_no, origin, label, i, macro)}: {macro['placeholder']}")

        # V10: Set 10 is exactly Common (and, in the center layout, Set 9 exactly Social).
        for n, want in sorted(shared.items()):
            label = plan["sharedSets"].get(n, "Common")
            got = ob["sets"].get(n)
            if got is None:
                errors.append(f"V10: book {b}: Set {n} ({label}) is missing")
            elif _strip(got) != want:
                errors.append(f"V10: book {b} set {n} [{got['_origin']}]: differs from the {label} set")

        if not is_job:
            continue
        if plan.get("layout", "classic") == "center":
            errors.extend(_center_job_rules(b, ob["sets"], shared))
        else:
            errors.extend(_classic_job_rules(b, ob["sets"]))
    if plan.get("layout") == "center":
        travel = shared[10]["alt"][0] if _rows_ok(shared[10]) else None
        want = f"/macro set {layouts.Center.TRAVEL_SET}"
        if not isinstance(travel, dict) or travel.get("lines") != [want]:
            errors.append(f"V12: Common Alt 1 must be the Travel jump -> {want}")
    return errors, warnings


def _classic_job_rules(b, sets):
    """V11/V12 as written in 02 §4 (classic layout)."""
    errors = []
    # V11: combat pages share Ctrl 1-10 and Alt 5-10; Set 1 == Set 3.
    combat = [n for n in COMBAT_SETS if n in sets and _rows_ok(sets[n])]
    if combat:
        ref = combat[0]
        for n in combat[1:]:
            for i in range(10):
                if sets[n]["ctrl"][i] != sets[ref]["ctrl"][i]:
                    errors.append(f"V11: book {b}: Set {n} Ctrl {i + 1} differs from Set {ref} Ctrl {i + 1}")
            for i in range(4, 10):
                if sets[n]["alt"][i] != sets[ref]["alt"][i]:
                    errors.append(f"V11: book {b}: Set {n} Alt {i + 1} differs from Set {ref} Alt {i + 1}")
    if 1 in sets and 3 in sets and _rows_ok(sets[1]) and _rows_ok(sets[3]):
        for key, label in ROWS:
            for i in range(10):
                if sets[1][key][i] != sets[3][key][i]:
                    errors.append(f"V11: book {b}: Set 1 {label} {i + 1} differs from Set 3 (Set 1 must be a copy of Set 3)")
    # V12: slot 10 navigates (01 §3.5, 08 navigation table).
    for n in range(1, 10):
        if n not in sets or not _rows_ok(sets[n]):
            continue
        want = (">Set 2", 2) if n in COMBAT_SETS else (">Set 1", 1)
        if not _nav_ok(sets[n]["ctrl"][9], *want):
            errors.append(f"V12: book {b} set {n}: Ctrl 10 must be '{want[0]}' -> /macro set {want[1]}")
        if not _nav_ok(sets[n]["alt"][9], "Common", 10):
            errors.append(f"V12: book {b} set {n}: Alt 10 must be 'Common' -> /macro set 10")
    return errors


def _center_job_rules(b, sets, shared):
    """V11/V12 for the center layout (data/center/LAYOUT.md)."""
    lay = layouts.get("center")
    errors = []
    # V11: library pages share everything but the sub-job slots (Alt 2-5); Set 1 == Set 5.
    lib = [n for n in lay.LIBRARY if n in sets and _rows_ok(sets[n])]
    ref = lay.LIBRARY_REF
    if ref in lib:
        for n in lib:
            if n == ref:
                continue
            for key, label in ROWS:
                for i in range(10):
                    if key == "alt" and i in lay.SUB_ALT and n != 1:
                        continue
                    if sets[n][key][i] != sets[ref][key][i]:
                        why = " (Set 1 must be a copy of Set 5)" if n == 1 else ""
                        errors.append(f"V11: book {b}: Set {n} {label} {i + 1} differs from Set {ref} {label} {i + 1}{why}")
    # V12: Ctrl 10 / Alt 10 target and Alt 1 travels (Home on the Travel set), on every set.
    if not _rows_ok(shared[10]):
        return errors
    for n in sorted(sets):
        if not _rows_ok(sets[n]):
            continue
        for (key, i), want in lay.fixed(n, shared).items():
            if sets[n][key][i] != want:
                label = dict(ROWS)[key]
                errors.append(f"V12: book {b} set {n}: {label} {i + 1} must be '{want['title']}' -> "
                              f"{' / '.join(want['lines'])}")
    return errors


def _rows_ok(s):
    return all(isinstance(s.get(k), list) and len(s[k]) == 10 for k, _ in ROWS)
