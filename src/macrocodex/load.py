"""Read the plan and canonical data; inject Common into Set 10; add skeleton books.

Canonical data is always written against the 40-book layout in 01 §4. The
plan says where things actually go; transform.py does that mapping.
"""
import copy
import glob
import json
import os

from . import atnames, layouts

SLOTS_PER_ROW = 10
SETS_PER_BOOK = 10
COMMON_SET = 10

# 01 §4: the layout every canonical data file is written against.
CANONICAL_JOBS = {
    "WAR": 1, "MNK": 2, "WHM": 3, "BLM": 4, "RDM": 5, "THF": 6, "PLD": 7,
    "DRK": 8, "BST": 9, "BRD": 10, "RNG": 11, "SAM": 12, "NIN": 13, "DRG": 14,
    "SMN": 15, "BLU": 16, "COR": 17, "PUP": 18, "DNC": 19, "SCH": 20,
    "GEO": 21, "RUN": 22,
}
CANONICAL_SECTIONS = {"hub": 23, "chat": 24, "emotes": 25}
SECTION_TITLES = {"hub": "Hub", "chat": "Chat", "emotes": "Emotes"}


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
    layout_name = raw.get("layout", "classic")
    if layout_name not in layouts.LAYOUTS:
        raise LoadError(f"{path}: unknown layout {layout_name!r} (known: {', '.join(layouts.LAYOUTS)})")
    layout = layouts.get(layout_name)
    for key in ("bookCount", "jobMap", "jobBooks") + (("books",) if layout.sections else ()):
        if key not in raw:
            raise LoadError(f"{path}: missing '{key}'")
    plan = {
        "layout": layout_name,
        "sharedSets": {n: label for n, (_, label) in layout.shared.items()},
        "path": os.path.abspath(path),
        "dataDir": os.path.dirname(os.path.abspath(path)),
        "bookCount": raw["bookCount"],
        "jobMap": dict(raw["jobMap"]),
        "jobBooks": dict(raw["jobBooks"]),
        "equipsetsSupported": raw.get("equipsetsSupported", True),
        "emitSkeletons": raw.get("emitSkeletons", False),
        "baseline": raw.get("baseline", "keep"),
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
        if not isinstance(sec["set"], int) or not 1 <= sec["set"] <= 9:
            errors.append(f"books.{key}.set = {sec['set']!r} must be 1-9 (Set 10 is Common)")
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


def _nav(title, target_set):
    return {"title": title, "lines": [f"/macro set {target_set}"]}


def skeleton_book(job):
    """Navigation-only job book (README §Skeleton books): Sets 1-9 plus Common."""
    sets = []
    for n in range(1, 10):
        ctrl = [None] * SLOTS_PER_ROW
        alt = [None] * SLOTS_PER_ROW
        ctrl[9] = _nav(">Set 2", 2) if n in (1, 3, 4, 5) else _nav(">Set 1", 1)
        alt[9] = _nav("Common", 10)
        sets.append({"set": n, "name": "Skeleton", "purpose": "Navigation only.", "ctrl": ctrl, "alt": alt})
    return {"book": CANONICAL_JOBS[job], "name": job, "sets": sets}


def load(plan_path):
    """Return {"plan", "common", "shared", "books"}; books carry canonical numbers and a kind.

    shared is {set number: set} for the sets the layout puts in every book
    (classic: Common in 10; center: Social in 9 and Common in 10).

    kind is "job", "skeleton" or a section key ("hub", "chat", "emotes").
    """
    plan = load_plan(plan_path)
    atnames.language = plan["atLanguage"]       # names in auto-translate tokens follow the plan
    layout = layouts.get(plan["layout"])
    shared = {n: _read_json(os.path.join(plan["dataDir"], f)) for n, (f, _) in layout.shared.items()}
    common = shared[COMMON_SET]
    available = _index_books(os.path.join(plan["dataDir"], "books"))

    books = []
    for job in plan["jobBooks"]:
        if job not in available:
            raise LoadError(f"jobBooks lists {job} but data/books has no book named {job!r}")
        books.append(dict(available[job], kind="job"))
    for key in layout.sections:
        name = SECTION_TITLES[key]
        if name not in available:
            raise LoadError(f"data/books has no book named {name!r}")
        books.append(dict(available[name], kind=key))
    if plan["emitSkeletons"]:
        for job, n in plan["jobMap"].items():
            if n is not None and job not in plan["jobBooks"]:
                skel = layout.skeleton(job, CANONICAL_JOBS[job], shared)
                books.append(dict(skel, kind="skeleton", _file="(generated skeleton)"))

    for book in books:
        expected = CANONICAL_SECTIONS.get(book["kind"]) or CANONICAL_JOBS.get(book["name"])
        if book.get("book") != expected:
            raise LoadError(f"{book['_file']}: 'book' is {book.get('book')!r}; canonical data uses "
                            f"the 40-book layout, so {book['name']} must be book {expected}")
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
    return {"plan": plan, "common": common, "shared": shared, "books": books}
