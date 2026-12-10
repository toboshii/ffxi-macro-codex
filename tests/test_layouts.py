"""Layouts are data: classic and center load from layouts/, and a new layout needs no Python."""
import copy
import json
import os
import unittest

from helpers import ROOT, Workspace, m, run
from macrocodex import gamesync, layouts
from macrocodex.load import LoadError, load


def jsave(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)


def jload(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class Shipped(unittest.TestCase):
    def test_available(self):
        self.assertEqual(layouts.available(), ["center", "classic"])
        self.assertEqual(layouts.available(os.path.join(ROOT, "nowhere")), [])

    def test_classic(self):
        lay = layouts.load_layout("classic")
        self.assertEqual(lay.shared, {10: ("common.json", "Common")})
        self.assertEqual(lay.sections, ("hub", "chat", "emotes"))
        self.assertEqual(lay.shared_books["chat"], {"canon": 24, "title": "Chat"})
        self.assertEqual(lay.fixed_for(1, {})[("ctrl", 9)], m(">Set 2", "/macro set 2"))
        self.assertEqual(lay.fixed_for(7, {})[("ctrl", 9)], m(">Set 1", "/macro set 1"))
        self.assertEqual(lay.fixed_for(7, {})[("alt", 9)], m("Common", "/macro set 10"))
        self.assertEqual(lay.fixed_for(10, {}), {})

    def test_classic_skeleton(self):
        book = layouts.load_layout("classic").skeleton("WAR", 1, {})
        self.assertEqual([s["set"] for s in book["sets"]], list(range(1, 10)))
        s1, s2 = book["sets"][0], book["sets"][1]
        self.assertEqual((s1["name"], s1["purpose"]), ("Skeleton", "Navigation only."))
        self.assertEqual(s1["ctrl"][9], m(">Set 2", "/macro set 2"))
        self.assertEqual(s2["ctrl"][9], m(">Set 1", "/macro set 1"))
        self.assertEqual(s2["alt"][9], m("Common", "/macro set 10"))
        self.assertEqual(sum(1 for s in book["sets"] for x in s["ctrl"] + s["alt"] if x), 18)

    def test_center_reads_fixed_slots_from_common(self):
        lay = layouts.load_layout("center")
        common = {"ctrl": [None] * 9 + [m("Battle", "/target <bt>")],
                  "alt": [m("Travel", "/macro set 8")] + [None] * 8 + [m("Assist", "/assist <stpt>")]}
        self.assertEqual(lay.fixed_for(3, {10: common}), {          # Alt 10 is not fixed: each page picks its own
            ("ctrl", 9): m("Battle", "/target <bt>"), ("alt", 0): m("Travel", "/macro set 8")})
        self.assertEqual(lay.fixed_for(8, {10: common})[("alt", 0)], m("Home", "/macro set 1"))
        self.assertEqual([s["set"] for s in lay.skeleton("WAR", 1, {10: common})["sets"]], list(range(1, 9)))
        self.assertEqual(lay.fixed_for(3, {}), {})                           # no Common given: nothing to copy


# A layout that exists only as JSON: one shared set, a shared book at canonical 30, a copy rule,
# fixed slots (one literal, one copied from Common) and a three-set skeleton.
MIRROR = {
    "name": "mirror",
    "sharedSets": [{"set": 10, "file": "common.json", "label": "Common"}],
    "sharedBooks": [{"key": "lounge", "book": 30, "title": "Lounge"}],
    "copies": [{"sets": [2], "of": 1, "slots": ["Ctrl 1-3"]}],
    "fixed": [
        {"sets": "1-9", "slot": "Alt 10", "macro": {"title": "Home", "lines": ["/macro set 1"]}},
        {"sets": "all", "slot": "Ctrl 10", "macro": {"from": 10, "slot": "Ctrl 10"}},
    ],
    "skeleton": {"sets": "1-3", "name": "Bare", "purpose": "Home and lounge only."},
}
LOUNGE_JUMP = m("Lounge", "/macro book 30", "/macro set 1")       # canonical numbers
HOME = m("Home", "/macro set 1")


def row(**slots):
    r = [None] * 10
    for k, v in slots.items():
        r[int(k[1:]) - 1] = v
    return r


class JsonOnlyLayout(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()
        self._procs = gamesync.running_game_processes
        gamesync.running_game_processes = lambda: []
        self.dir = os.path.join(self.ws.data, "mirror")
        jsave(MIRROR, os.path.join(self.dir, "mirror.json"))
        jsave({"set": 10, "name": "Common", "ctrl": row(c1=m("hi", "/p hi"), c10=LOUNGE_JUMP), "alt": row()},
              os.path.join(self.dir, "common.json"))
        thf = {"book": 6, "name": "THF", "sets": [
            {"set": 1, "name": "Main", "ctrl": row(c1=m("Viper", '/ws "Viper Bite" <t>'), c2=m("SA", '/ja "Sneak Attack" <me>'),
                                                  c10=LOUNGE_JUMP), "alt": row(c10=HOME)},
            {"set": 2, "name": "Same", "ctrl": row(c1=m("Viper", '/ws "Viper Bite" <t>'), c2=m("SA", '/ja "Sneak Attack" <me>'),
                                                  c5=m("Steal", '/ja "Steal" <t>'), c10=LOUNGE_JUMP), "alt": row(c10=HOME)}]}
        lounge = {"book": 30, "name": "Lounge", "sets": [
            {"set": 1, "name": "Lounge", "ctrl": row(c1=m("Wave", "/wave"), c10=LOUNGE_JUMP), "alt": row(c10=HOME)}]}
        jsave(thf, os.path.join(self.dir, "books", "06-thf.json"))
        jsave(lounge, os.path.join(self.dir, "books", "30-lounge.json"))
        self.plan = os.path.join(self.dir, "plan.json")
        jsave({"layout": "./mirror.json", "bookCount": 40, "books": {"lounge": {"book": 26, "set": 1}},
               "jobMap": {"WAR": 1, "THF": 6}, "jobBooks": {"THF": 6}, "emitSkeletons": True, "baseline": "blank"},
              self.plan)

    def tearDown(self):
        gamesync.running_game_processes = self._procs
        self.ws.cleanup()

    def errors(self):
        code, text = run("validate", "--plan", self.plan)
        return code, [l for l in text.splitlines() if l.startswith("error")]

    def edit(self, rel, fn):
        path = os.path.join(self.dir, rel)
        d = jload(path)
        fn(d)
        jsave(d, path)

    def test_validates_pushes_and_pulls(self):
        self.assertEqual(self.errors(), (0, []))
        code, text = run("push", "--plan", self.plan, "--user-dir", self.ws.user)
        self.assertEqual(code, 0, text)
        placed_jump = m("Lounge", "/macro book 26", "/macro set 1")         # remapped to the plan's book
        self.assertEqual(self.ws.read_slots(26, 1)[0], m("Wave", "/wave"))
        self.assertEqual(self.ws.read_slots(26, 1)[9], placed_jump)
        self.assertEqual(self.ws.read_slots(6, 10)[9], placed_jump)       # Common, injected
        self.assertEqual(self.ws.read_slots(6, 2)[4], m("Steal", '/ja "Steal" <t>'))
        war = [self.ws.read_slots(1, n) for n in (1, 2, 3, 4)]
        self.assertEqual(war[0][9], placed_jump)                           # skeleton: fixed slots on sets 1-3
        self.assertEqual(war[2][19], HOME)
        self.assertEqual(war[3], [None] * 20)                              # set 4 is not a skeleton set
        code, text = run("pull", "--plan", self.plan, "--user-dir", self.ws.user)
        self.assertEqual(code, 0, text)
        self.assertIn("already matches", text)

    def test_its_rules_are_enforced(self):
        self.edit("books/06-thf.json", lambda d: d["sets"][1]["ctrl"].__setitem__(1, m("TA", '/ja "Trick Attack" <me>')))
        self.edit("books/30-lounge.json", lambda d: d["sets"][0]["alt"].__setitem__(9, None))   # shared book: not a job book
        self.edit("books/06-thf.json", lambda d: d["sets"][0]["alt"].__setitem__(9, m("Back", "/macro set 2")))
        code, errors = self.errors()
        self.assertEqual(code, 1)
        self.assertIn("error   V11: book 6: Set 2 Ctrl 2 differs from Set 1 Ctrl 2", errors)
        self.assertIn("error   V12: book 6 set 1: Alt 10 must be 'Home' -> /macro set 1", errors)
        self.assertEqual(len(errors), 2, errors)                           # book 26 is a shared book, so no V12 there

    def test_common_is_still_shared(self):
        self.edit("books/06-thf.json", lambda d: d["sets"].append(
            {"set": 10, "name": "Mine", "ctrl": row(c10=LOUNGE_JUMP), "alt": row()}))
        code, errors = self.errors()
        self.assertTrue(any(e.startswith("error   V10: book 6 set 10") for e in errors), errors)

    def test_named_layout_folder(self):
        folder = os.path.join(self.ws.dir, "layouts")
        jsave(MIRROR, os.path.join(folder, "mirror.json"))
        lay = layouts.load_layout("mirror", folder=folder)
        self.assertEqual(lay.name, "mirror")
        self.assertEqual(layouts.available(folder), ["mirror"])


class NoCommonInSet10(unittest.TestCase):
    """Common in Set 10 is classic's and center's choice, not the codex's: a layout may share no set at all,
    or put its shared set anywhere."""

    def setUp(self):
        self.ws = Workspace()
        self._procs = gamesync.running_game_processes
        gamesync.running_game_processes = lambda: []
        self.dir = os.path.join(self.ws.data, "plain")
        thf = {"book": 6, "name": "THF", "sets": [
            {"set": n, "name": f"S{n}", "ctrl": row(c1=m("Viper", '/ws "Viper Bite" <t>')), "alt": row()} for n in (1, 2)]}
        jsave(thf, os.path.join(self.dir, "books", "06-thf.json"))
        self.plan = os.path.join(self.dir, "plan.json")
        jsave({"layout": "./plain.json", "bookCount": 40, "jobMap": {"WAR": 1, "THF": 6}, "jobBooks": {"THF": 6},
               "emitSkeletons": True, "baseline": "blank"}, self.plan)

    def tearDown(self):
        gamesync.running_game_processes = self._procs
        self.ws.cleanup()

    def layout(self, rules):
        jsave(dict({"name": "plain"}, **rules), os.path.join(self.dir, "plain.json"))

    def round_trip(self):
        code, text = run("validate", "--plan", self.plan)
        self.assertEqual(code, 0, text)
        code, text = run("push", "--plan", self.plan, "--user-dir", self.ws.user)
        self.assertEqual(code, 0, text)
        code, text = run("pull", "--plan", self.plan, "--user-dir", self.ws.user)
        self.assertEqual(code, 0, text)
        self.assertIn("already matches", text)

    def test_no_shared_sets(self):
        self.layout({})
        self.assertIsNone(load(self.plan)["common"])
        self.round_trip()
        self.assertEqual(self.ws.read_slots(6, 10), [None] * 20)            # nothing injected into Set 10

    def test_shared_set_elsewhere(self):
        self.layout({"sharedSets": [{"set": 4, "file": "common.json", "label": "Common"}]})
        jsave({"set": 4, "name": "Common", "ctrl": row(c1=m("hi", "/p hi")), "alt": row()},
              os.path.join(self.dir, "common.json"))
        self.round_trip()
        self.assertEqual(self.ws.read_slots(6, 4)[0], m("hi", "/p hi"))      # injected into Set 4

    def test_shared_file_names_another_set(self):
        self.layout({"sharedSets": [{"set": 4, "file": "common.json", "label": "Common"}]})
        jsave({"set": 10, "name": "Common", "ctrl": row(), "alt": row()}, os.path.join(self.dir, "common.json"))
        with self.assertRaisesRegex(LoadError, "'set' is 10 but the layout shares it as Set 4"):
            load(self.plan)


class Malformed(unittest.TestCase):
    def check(self, change, expected):
        raw = copy.deepcopy(MIRROR)
        change(raw)
        with self.assertRaises(layouts.LayoutError) as cm:
            layouts.Layout(raw, "/x/broken.json")
        self.assertIn("broken.json", str(cm.exception))
        self.assertIn(expected, str(cm.exception))

    def test_cases(self):
        cases = [
            (lambda r: r.update(extra=1), "unknown key(s) extra"),
            (lambda r: r["copies"][0].update(sets="1-x"), "copies[0].sets: bad set list"),
            (lambda r: r["copies"][0].update(sets=[11]), "set 11 is not 1-10"),
            (lambda r: r["copies"][0].update(sets="all"), "\"all\" is not allowed"),
            (lambda r: r["copies"][0].update(of=2, sets=[2]), "can't copy itself"),
            (lambda r: r["copies"][0].update(of=[1, 2], sets=[2]), "can't copy itself"),
            (lambda r: r["copies"][0].update(of=[]), "at least one set"),
            (lambda r: r["copies"][0].update(of=[1, "x"]), "must be a number 1-10"),
            (lambda r: r["copies"][0].update(slots=["Ctl 1"]), "bad slot 'Ctl 1'"),
            (lambda r: r["fixed"][0].update(slot="Alt 1-2"), "must name one slot"),
            (lambda r: r["fixed"][0].update(slot="Alt 11"), "must be 1-10"),
            (lambda r: r["fixed"][1]["macro"].update({"from": 9}), "set 9 is not one of this layout's sharedSets"),
            (lambda r: r["fixed"][0].update(macro={"title": "x"}), "needs \"title\""),
            (lambda r: r["sharedBooks"][0].update(book=6), "6 is a job book"),
            (lambda r: r["sharedBooks"].append({"key": "two", "book": 30, "title": "Two"}), "listed twice"),
            (lambda r: r["sharedBooks"][0].update(key="Lounge!"), "lower-case name"),
            (lambda r: r["sharedSets"].append({"set": 10, "file": "x.json"}), "set 10 is listed twice"),
            (lambda r: r["sharedSets"][0].update(file="common.txt"), "needs a .json data file"),
            (lambda r: r.update(sharedChecks=[{"set": 4, "slot": "Alt 1", "lines": []}]), "set 4 is not one of"),
            (lambda r: r["skeleton"].update(sets="0-3"), "set 0 is not 1-10"),
        ]
        for change, expected in cases:
            with self.subTest(expected=expected):
                self.check(change, expected)

    def test_missing_and_bad_names(self):
        with self.assertRaisesRegex(layouts.LayoutError, "not found .*center, classic"):
            layouts.load_layout("nope")
        with self.assertRaisesRegex(layouts.LayoutError, "plain name"):
            layouts.load_layout("../evil")

    def test_plan_reports_layout_errors(self):
        ws = Workspace()
        try:
            ws.edit_plan(layout="nope")
            with self.assertRaisesRegex(LoadError, "plan.json: layout 'nope'"):
                load(ws.plan_path())
            ws.edit_plan(layout="./broken.json")
            jsave({"name": "b", "copies": [{"sets": "x", "of": 1}]}, os.path.join(ws.data, "broken.json"))
            code, text = run("validate", "--plan", ws.plan_path())
            self.assertEqual(code, 2)
            self.assertIn("broken.json copies[0].sets", text)
        finally:
            ws.cleanup()


if __name__ == "__main__":
    unittest.main()
