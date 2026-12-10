"""Read the plan, its layout and the canonical data; inject the shared sets; add skeleton books.

Canonical data is always written against the 40-book layout in 01 §4. The
plan says where things actually go; transform.py does that mapping.

A plan with "mode": "mirror" skips all of that: each data file is one game book, numbered as in
the game and named freely, and nothing is renumbered (see README, "Mirror mode").
"""
import copy
import glob
import json
import os

from . import atnames, layouts


# 01 §4: the layout every canonical data file is written against.
CANONICAL_JOBS = {
    "WAR": 1, "MNK": 2, "WHM": 3, "BLM": 4, "RDM": 5, "THF": 6, "PLD": 7,
    "DRK": 8, "BST": 9, "BRD": 10, "RNG": 11, "SAM": 12, "NIN": 13, "DRG": 14,
    "SMN": 15, "BLU": 16, "COR": 17, "PUP": 18, "DNC": 19, "SCH": 20,
    "GEO": 21, "RUN": 22,
}


class LoadError(Exception):
    """Fatal problem reading the plan or data; nothing can be validated."""


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except OSError as e:
        raise LoadError(f"cannot read {path}: {e.strerror}")
    except json.JSONDecodeError as e:
        raise LoadError(f"{path}: invalid JSON: {e}")


def load_plan(path):
    """Read and normalise a plan. Section entries become {"book": n, "set": s}."""
    raw = _read_json(path)
    mode = raw.get("mode", "layout")
    mirror = mode == "mirror"
    if mode not in ("layout", "mirror"):
        raise LoadError(f"{path}: mode must be 'layout' or 'mirror', got {mode!r}")
    try:
        if mirror and "layout" not in raw:
            layout = layouts.Layout({"name": "none"})          # mirror mode: no rules unless asked for
        else:
            layout = layouts.load_layout(raw.get("layout", "classic"), os.path.dirname(os.path.abspath(path)))
    except layouts.LayoutError as e:
        raise LoadError(f"{path}: {e}")
    if mirror:
        for key in ("jobMap", "jobBooks", "books"):
            if key in raw:
                raise LoadError(f"{path}: '{key}' is not used in mirror mode (books are game books); remove it")
        if layout.sections:
            raise LoadError(f"{path}: layout {layout.name!r} has shared books, which mirror mode can't place")
        if raw.get("emitSkeletons"):
            raise LoadError(f"{path}: emitSkeletons is not available in mirror mode")
    else:
        for key in ("bookCount", "jobMap", "jobBooks") + (("books",) if layout.sections else ()):
            if key not in raw:
                raise LoadError(f"{path}: missing '{key}'")
    plan = {
        "mode": mode,
        "layout": layout.name,
        "layoutDef": layout,
        "sharedSets": {n: label for n, (_, label) in layout.shared.items()},
        "sharedBooks": layout.shared_books,
        "path": os.path.abspath(path),
        "dataDir": os.path.dirname(os.path.abspath(path)),
        "bookCount": raw.get("bookCount", 40),
        "jobMap": dict(raw.get("jobMap", {})),
        "jobBooks": dict(raw.get("jobBooks", {})),
        "equipsetsSupported": raw.get("equipsetsSupported", True),
        "emitSkeletons": raw.get("emitSkeletons", False),
        "baseline": raw.get("baseline", "keep"),
        "bookNames": {},                # mirror mode: {game book: name}, filled by load()
        "atLanguage": raw.get("atLanguage", "en"),
        "sections": {},
    }
    errors = []
    if plan["bookCount"] not in (20, 40):
        errors.append(f"bookCount must be 20 or 40, got {plan['bookCount']!r}")
    if plan["atLanguage"] not in atnames.LANGUAGES:
        errors.append(f"atLanguage must be one of {', '.join(atnames.LANGUAGES)}, got {plan['atLanguage']!r}")
    if plan["baseline"] not in ("blank", "keep"):
        errors.append(f"baseline must be 'blank' or 'keep', got {plan['baseline']!r}")
    for key in layout.sections:
        entry = raw["books"].get(key)
        if entry is None:
            errors.append(f"books.{key} is missing")
            continue
        if isinstance(entry, int):
            entry = {"book": entry, "set": 1}
        plan["sections"][key] = {"book": entry.get("book"), "set": entry.get("set", 1)}

    def check_book(label, n):
        if not isinstance(n, int) or not 1 <= n <= plan["bookCount"]:
            errors.append(f"{label} = {n!r} is not a book between 1 and {plan['bookCount']}")

    for key, sec in plan["sections"].items():
        check_book(f"books.{key}", sec["book"])
        if not isinstance(sec["set"], int) or not 1 <= sec["set"] <= 10 or sec["set"] in layout.shared:
            shared = ", ".join(f"Set {n} is {label}" for n, (_, label) in sorted(layout.shared.items()))
            errors.append(f"books.{key}.set = {sec['set']!r} must be 1-10 and not a shared set ({shared})")
    section_books = {s["book"] for s in plan["sections"].values()}
    seen = {}
    for job, n in plan["jobMap"].items():
        if job not in CANONICAL_JOBS:
            errors.append(f"jobMap.{job}: unknown job (expected one of 01 §4)")
        if n is None:
            continue
        check_book(f"jobMap.{job}", n)
        if n in section_books:
            errors.append(f"jobMap.{job} = {n} collides with a shared book")
        if n in seen:
            errors.append(f"jobMap.{job} and jobMap.{seen[n]} both use book {n}")
        seen[n] = job
    for job, n in plan["jobBooks"].items():
        if plan["jobMap"].get(job) != n:
            errors.append(f"jobBooks.{job} = {n!r} disagrees with jobMap.{job} = {plan['jobMap'].get(job)!r}")
    if errors:
        raise LoadError(f"{path}:\n  " + "\n  ".join(errors))
    return plan


def _index_books(books_dir):
    found = {}
    for path in sorted(glob.glob(os.path.join(books_dir, "*.json"))):
        book = _read_json(path)
        name = book.get("name")
        if name in found:
            raise LoadError(f"{path}: book name {name!r} also used by {found[name]['_file']}")
        book["_file"] = os.path.relpath(path, os.path.dirname(books_dir))
        found[name] = book
    return found


def load(plan_path):
    """Return {"plan", "common", "shared", "books"}; books carry canonical numbers and a kind.

    shared is {set number: set} for the sets the layout puts in every book
    (classic: Common in 10; center: Social in 9 and Common in 10). common is Set 10, or None
    when the layout shares no Set 10.

    kind is "job", "skeleton" or a shared-book key from the layout ("hub", "chat", "emotes").
    """
    plan = load_plan(plan_path)
    atnames.language = plan["atLanguage"]       # names in auto-translate tokens follow the plan
    layout = plan["layoutDef"]
    shared = {n: _read_json(os.path.join(plan["dataDir"], f)) for n, (f, _) in layout.shared.items()}
    for n, s in shared.items():
        if not isinstance(s, dict) or s.get("set") != n:
            got = s.get("set") if isinstance(s, dict) else s
            raise LoadError(f"{layout.shared[n][0]}: 'set' is {got!r} but the layout shares it as Set {n}")
    common = shared.get(10)
    available = _index_books(os.path.join(plan["dataDir"], "books"))
    if plan["mode"] == "mirror":
        books = _mirror_books(plan, available)
        _inject_shared(books, shared)
        return {"plan": plan, "common": common, "shared": shared, "books": books}

    books = []
    for job in plan["jobBooks"]:
        if job not in available:
            raise LoadError(f"jobBooks lists {job} but data/books has no book named {job!r}")
        books.append(dict(available[job], kind="job"))
    for key in layout.sections:
        name = layout.shared_books[key]["title"]
        if name not in available:
            raise LoadError(f"data/books has no book named {name!r}")
        books.append(dict(available[name], kind=key))
    if plan["emitSkeletons"]:
        for job, n in plan["jobMap"].items():
            if n is not None and job not in plan["jobBooks"]:
                skel = layout.skeleton(job, CANONICAL_JOBS[job], shared)
                books.append(dict(skel, kind="skeleton", _file="(generated skeleton)"))

    for book in books:
        section = layout.shared_books.get(book["kind"])
        expected = section["canon"] if section else CANONICAL_JOBS.get(book["name"])
        if book.get("book") != expected:
            raise LoadError(f"{book['_file']}: 'book' is {book.get('book')!r}; canonical data uses "
                            f"the 40-book layout, so {book['name']} must be book {expected}")
    _inject_shared(books, shared)
    return {"plan": plan, "common": common, "shared": shared, "books": books}


def _inject_shared(books, shared):
    """Check each book's sets, and add the shared sets it doesn't define itself."""
    for book in books:
        if not isinstance(book.get("sets"), list):
            raise LoadError(f"{book.get('_file')}: 'sets' must be a list")
        numbers = [s.get("set") for s in book["sets"]]
        if len(numbers) != len(set(numbers)):
            raise LoadError(f"{book['_file']}: duplicate set numbers {numbers}")
        for n, s in shared.items():
            if n not in numbers:
                # Injected copy; transform remaps it exactly like the shared file so V10 holds.
                book["sets"] = book["sets"] + [copy.deepcopy(s)]
        book["sets"] = sorted(book["sets"], key=lambda s: s.get("set") or 0)


def _mirror_books(plan, available):
    """Mirror mode: every data file is a game book; its "book" is the game book number."""
    books, seen = [], {}
    for name, book in sorted(available.items(), key=lambda kv: kv[1]["_file"]):
        n = book.get("book")
        if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= plan["bookCount"]:
            raise LoadError(f"{book['_file']}: 'book' is {n!r}; in mirror mode it is the game book, "
                            f"1-{plan['bookCount']}")
        if n in seen:
            raise LoadError(f"{book['_file']}: book {n} is also {seen[n]}")
        if not isinstance(name, str) or not name:
            raise LoadError(f"{book['_file']}: 'name' must be a non-empty string")
        seen[n] = book["_file"]
        plan["bookNames"][n] = name
        books.append(dict(book, kind="mirror"))
    return books
