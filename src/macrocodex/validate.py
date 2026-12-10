"""Validation rules V1-V13 (02 §4), with game-file limits (docs/GAMEFILES.md).

Runs on the output model from transform.apply_plan, i.e. exactly what will
be written. Every message names book / set / slot.
"""
import re

from . import gametext, layouts
from .transform import _strip

MAX_TITLE = 8
MAX_LINES = 6
MAX_LINE_LEN = 60

_BARE_WAIT = re.compile(r"^/wait\b", re.I)
_ANY_WAIT = re.compile(r"<wait\b[^>]*>", re.I)
_GOOD_TRAILING_WAIT = re.compile(r" <wait ([1-9]\d*)>$")
_MACRO_BOOK = re.compile(r"^/macro book\b\s*(\S*)")
_MACRO_SET = re.compile(r"^/macro set\b\s*(\S*)")
_EQUIPSET = re.compile(r"^/equipset\b\s*(\S*)")
_NUMBER = re.compile(r"^\d+$")

ROWS = (("ctrl", "Ctrl"), ("alt", "Alt"))

# Mirror mode keeps only what the game file itself requires as errors (V1-V4 sizes and text, V9
# equipsets). The codex's own conventions are warnings there: these rules, and a line that doesn't
# start with "/" (the game sends it as /say).
STYLE_RULES = {"V5", "V6", "V7", "V8"}
_NO_SLASH = "line does not start with '/'"


def _is_style(rule, msg):
    return rule in STYLE_RULES or msg.startswith(_NO_SLASH)


def _where(book, set_no, origin, row=None, idx=None, macro=None):
    s = f"book {book} set {set_no}"
    if row is not None:
        s += f" {row} {idx + 1}"
        if isinstance(macro, dict) and isinstance(macro.get("title"), str):
            s += f" '{macro['title']}'"
    return f"{s} [{origin}]"


def check_line(line, plan, valid_books):
    """Line-level rules V4-V9 plus game-file limits. Returns a list of (rule, message)."""
    out = []
    if not isinstance(line, str):
        return [("V4", f"line is not a string: {line!r}")]
    if not line.startswith("/"):
        out.append(("V4", f"{_NO_SLASH}: {line!r}"))
    try:
        size = gametext.encoded_len(line)
    except gametext.TextError as e:
        out.append(("V4", f"line is not printable ASCII or valid tokens ({e}): {line!r}"))
    else:
        if size > MAX_LINE_LEN:
            out.append(("V4", f"line is {size} bytes in the game file (max {MAX_LINE_LEN}): {line!r}"))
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
    return out


def check_macro(macro, plan, valid_books):
    """Rules V2-V9 for one macro. Returns (rule, message) pairs."""
    if macro is None:
        return []
    if not isinstance(macro, dict):
        return [("V1", f"slot must be a macro object or null, got {macro!r}")]
    out = []
    least = 0 if plan.get("mode") == "mirror" else 1      # the game allows an empty title, or no lines
    title = macro.get("title")
    if not isinstance(title, str) or not gametext.is_valid(title) or not least <= gametext.encoded_len(title) <= MAX_TITLE:
        out.append(("V2", f"title must be {least}-{MAX_TITLE} bytes of printable ASCII or tokens, got {title!r}"))
    lines = macro.get("lines")
    if not isinstance(lines, list) or not least <= len(lines) <= MAX_LINES:
        n = len(lines) if isinstance(lines, list) else lines
        out.append(("V3", f"macro must have {least}-{MAX_LINES} lines, got {n!r}"))
        lines = lines if isinstance(lines, list) else []
    for line in lines:
        out.extend(check_line(line, plan, valid_books))
    return out


def validate(out_books, common, plan, load_errors=(), shared=None):
    """Return (errors, warnings); both are lists of strings prefixed with the rule.

    shared is {set number: resolved set} for every set the layout puts in every
    book (transform.resolved_shared); it defaults to Common alone in Set 10, or to
    nothing when common is None (a layout with no shared Set 10).
    """
    if shared is None:
        shared = {} if common is None else {10: common}
    layout = plan.get("layoutDef") or layouts.load_layout(plan.get("layout", "classic"))
    errors = [f"PLACE: {e}" for e in load_errors]
    warnings = []
    mirror = plan.get("mode") == "mirror"
    if mirror:
        valid_books = set(range(1, plan["bookCount"] + 1))
    else:
        valid_books = {n for n in plan["jobMap"].values() if n is not None}
        valid_books |= {s["book"] for s in plan["sections"].values()}

    for b in sorted(out_books):
        ob = out_books[b]
        is_job = ob["kinds"] <= {"job", "skeleton", "mirror"}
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
                        text = f"{rule}: {_where(b, set_no, origin, label, i, macro)}: {msg}"
                        (warnings if mirror and _is_style(rule, msg) else errors).append(text)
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
        errors.extend(_layout_rules(b, ob["sets"], shared, layout))
    for chk in layout.shared_checks:
        s = shared.get(chk["set"])
        row, i = chk["slot"]
        got = s[row][i] if isinstance(s, dict) and _rows_ok(s) else None
        if not isinstance(got, dict) or got.get("lines") != chk["lines"]:
            errors.append(f"V12: {chk['message']}")
    return errors, warnings


def _layout_rules(b, sets, shared, layout):
    """V11 (copies) and V12 (fixed slots) for one job book, from the layout file."""
    errors = []
    # V11: a set copies another one, wholly or in some slots.
    # With several sets in "of", a set only has to match one of them; the differences are reported
    # against the closest one (fewest differing slots, then the lowest set number).
    for rule in layout.copies:
        refs = [r for r in rule["of"] if r in sets and _rows_ok(sets[r])]
        if not refs:
            continue
        why = f" ({rule['note']})" if rule["note"] else ""
        for n in rule["sets"]:
            if n not in sets or not _rows_ok(sets[n]):
                continue
            diffs = {r: [(key, i) for key, i in rule["slots"] if sets[n][key][i] != sets[r][key][i]] for r in refs}
            ref = min(refs, key=lambda r: (len(diffs[r]), r))
            for key, i in diffs[ref]:
                label = dict(ROWS)[key]
                errors.append(f"V11: book {b}: Set {n} {label} {i + 1} differs from Set {ref} {label} {i + 1}{why}")
    # V12: slots every set must hold (navigation, targeting, travel ...).
    for n in sorted(sets):
        if not _rows_ok(sets[n]):
            continue
        for (key, i), want in layout.fixed_for(n, shared).items():
            got = sets[n][key][i]
            if not (isinstance(got, dict) and isinstance(want, dict)
                    and got.get("title") == want.get("title") and got.get("lines") == want.get("lines")):
                label = dict(ROWS)[key]
                title = want.get("title") if isinstance(want, dict) else want
                lines = " / ".join(want.get("lines", [])) if isinstance(want, dict) else ""
                errors.append(f"V12: book {b} set {n}: {label} {i + 1} must be '{title}' -> {lines}")
    return errors


def _rows_ok(s):
    return all(isinstance(s.get(k), list) and len(s[k]) == 10 for k, _ in ROWS)
