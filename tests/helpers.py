import copy
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from macrocodex import adapter  # noqa: E402
from macrocodex.load import load  # noqa: E402
from macrocodex.transform import apply_plan  # noqa: E402
from macrocodex.validate import validate  # noqa: E402

DATA = os.path.join(ROOT, "data")
PLAN = os.path.join(DATA, "plan.json")
PLAN20 = os.path.join(DATA, "plan-20book.json")
SPEC = os.path.join(ROOT, "spec")

HEADER = "=== INSTRUCTIONS ===\r\nTest export.\r\n=== END INSTRUCTIONS ===\r\n\r\n"


def resolved(plan=PLAN):
    codex = load(plan)
    out, common, errs = apply_plan(codex)
    return codex, out, common, errs


def run_validate(out, common, plan):
    return validate(out, common, plan)


def export_text(book, filled=None):
    """A Macro Editor export for one blank book; filled = {(page, slot): (title, lines)}."""
    pages = [adapter.blank_page(p) for p in range(1, 11)]
    for (p, slot), (title, lines) in (filled or {}).items():
        m = next(m for m in pages[p - 1]["macros"] if m["slot"] == slot)
        m["title"], m["lines"] = title, lines + [""] * (6 - len(lines))
    data = {"format": "macro-editor-ai-v1", "character": "test123", "scope": "book",
            "books": [{"book": book, "name": f"Book{book:02d}", "pages": pages}]}
    doc = {"head": HEADER + adapter.BEGIN + "\r\n", "tail": "\r\n" + adapter.END + "\r\n",
           "newline": "\r\n", "data": data}
    return adapter.serialise(doc)


class Workspace:
    """Temp copy of data/ plus fake exports for books 1-40, for build tests."""

    def __init__(self, content_book=1):
        self.dir = tempfile.mkdtemp(prefix="macros-test-")
        self.data = os.path.join(self.dir, "data")
        shutil.copytree(DATA, self.data)
        self.exports = os.path.join(self.dir, "exports")
        self.out = os.path.join(self.dir, "out")
        os.makedirs(self.exports)
        for b in range(1, 41):
            filled = {(1, "Ctrl1"): ("Old", ["/say old macro"]), (3, "Alt2"): ("Keep", ["/wave"])} \
                if b == content_book else None
            with open(os.path.join(self.exports, f"book-{b:02d}-Book{b:02d}.ai.txt"), "w",
                      encoding="utf-8", newline="") as f:
                f.write(export_text(b, filled))

    def plan_path(self, name="plan.json"):
        return os.path.join(self.data, name)

    def edit_plan(self, name="plan.json", **changes):
        path = self.plan_path(name)
        with open(path) as f:
            plan = json.load(f)
        plan.update(changes)
        with open(path, "w") as f:
            json.dump(plan, f, indent=2)
        return plan

    def out_files(self):
        return sorted(f for f in os.listdir(self.out) if f.endswith(".ai.txt")) if os.path.isdir(self.out) else []

    def read_out(self, book):
        return adapter.read(os.path.join(self.out, f"book-{book:02d}-Book{book:02d}.ai.txt"))

    def cleanup(self):
        shutil.rmtree(self.dir, ignore_errors=True)


def page(doc, n):
    return doc["data"]["books"][0]["pages"][n - 1]


def slot(doc, n, name):
    m = next(m for m in page(doc, n)["macros"] if m["slot"] == name)
    return m["title"], [l for l in m["lines"] if l]


def clone(x):
    return copy.deepcopy(x)
