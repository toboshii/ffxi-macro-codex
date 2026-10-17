import contextlib
import copy
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from macrocodex import gamefile  # noqa: E402
from macrocodex.cli import main  # noqa: E402
from macrocodex.load import load  # noqa: E402
from macrocodex.transform import apply_plan  # noqa: E402
from macrocodex.validate import validate  # noqa: E402

DATA = os.path.join(ROOT, "data")
PLAN = os.path.join(DATA, "plan.json")
PLAN20 = os.path.join(DATA, "plan-20book.json")
SPEC = os.path.join(ROOT, "spec")


def resolved(plan=PLAN):
    codex = load(plan)
    out, common, errs = apply_plan(codex)
    return codex, out, common, errs


def run_validate(out, common, plan):
    return validate(out, common, plan)


def run(*argv):
    """Run the CLI, returning (exit code, printed text)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            code = main(list(argv))
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 2
            buf.write(str(e.code) if not isinstance(e.code, int) else "")
    return code, buf.getvalue()


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def write_bytes(path, data):
    with open(path, "wb") as f:
        f.write(data)


def m(title, *lines):
    return {"title": title, "lines": list(lines)}


def ttl_bytes(book_count=40):
    """A mcr.ttl (and mcr_2.ttl) with the game's default-looking names."""
    out = {}
    for first, name in ((1, "mcr.ttl"), (21, "mcr_2.ttl")):
        body = b"".join(f"Book{i:02d}".encode().ljust(16, b"\0") for i in range(first, first + 20))
        out[name] = b"\x01\0\0\0\xd0\x6b\x53\x04" + hashlib.md5(body).digest() + body
    return out


class Workspace:
    """A temp copy of data/ plus a fake game folder (USER/<id>) with mcr.ttl and a few macros."""

    def __init__(self, with_ttl=True):
        self.dir = tempfile.mkdtemp(prefix="macros-test-")
        self.data = os.path.join(self.dir, "data")
        shutil.copytree(DATA, self.data)
        self.user = os.path.join(self.dir, "USER", "16b2734")
        os.makedirs(self.user)
        if with_ttl:
            for name, raw in ttl_bytes().items():
                with open(os.path.join(self.user, name), "wb") as f:
                    f.write(raw)
        with open(os.path.join(self.user, "mcr.sys"), "wb") as f:
            f.write(b"\x01\0\0\0\xd0\x6b\x53\x04" + bytes(16) + b"\xdc\0\0\0")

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

    # the game folder

    def write_set(self, book, set_no, slots=None, header=None):
        """Put a set in the game folder. slots: {index 0-19: macro}."""
        s = gamefile.blank_set()
        arr = [None] * 20
        for i, mac in (slots or {}).items():
            arr[i] = mac
        s = s.with_slots(arr)
        if header:
            s.header = header
        with open(gamefile.set_path(self.user, book, set_no), "wb") as f:
            f.write(s.to_bytes())

    def read_slots(self, book, set_no):
        return gamefile.read_set(self.user, book, set_no).slots

    def snapshot(self):
        """{file name: sha1} of every game file, to prove what was and wasn't touched."""
        out = {}
        for name in sorted(os.listdir(self.user)):
            path = os.path.join(self.user, name)
            if os.path.isfile(path):
                with open(path, "rb") as f:
                    out[name] = hashlib.sha1(f.read()).hexdigest()
        return out

    def dat_files(self):
        return sorted(f for f in os.listdir(self.user) if f.endswith(".dat"))

    def cleanup(self):
        shutil.rmtree(self.dir, ignore_errors=True)


def clone(x):
    return copy.deepcopy(x)
