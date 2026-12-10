"""Mirror mode: the game's books as plain JSON files, with no layout and no renumbering."""
import glob
import json
import os
import unittest

from helpers import Workspace, m, run
from macrocodex import emulator, gamefile, gamesync
from macrocodex.load import LoadError, load


def jload(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def jsave(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)


JUMP = m("Craft", "/macro book 30", "/macro set 2")
OLD_WAIT = m("Old", '/ja "Steal" <t>', "/wait 2", "/p done")     # the game takes it; the codex's style doesn't


class Mirror(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()
        self._procs = gamesync.running_game_processes
        gamesync.running_game_processes = lambda: []
        self.dir = os.path.join(self.ws.data, "mine")
        self.plan = os.path.join(self.dir, "plan.json")
        jsave({"mode": "mirror"}, self.plan)                    # a new profile: no books/ folder yet
        self.ws.write_set(6, 1, {0: m("Hi", "/p hi"), 5: JUMP, 6: OLD_WAIT})
        self.ws.write_set(6, 10, {0: m("", "/heal")})          # an empty title is fine in game
        self.ws.write_set(30, 2, {0: m("Synth", "/lastsynth")})
        self.ws.write_set(33, 4, {19: m("Echo", "/echo hi")})

    def tearDown(self):
        gamesync.running_game_processes = self._procs
        self.ws.cleanup()

    def pull(self, *extra):
        return run("pull", "--plan", self.plan, "--user-dir", self.ws.user, *extra)

    def push(self, *extra):
        return run("push", "--plan", self.plan, "--user-dir", self.ws.user, *extra)

    def book(self, n):
        (path,) = glob.glob(os.path.join(self.dir, "books", f"{n:02d}-*.json"))
        return path, jload(path)

    def test_pull_takes_every_book(self):
        code, text = self.pull()
        self.assertEqual(code, 0, text)
        files = sorted(os.path.basename(p) for p in glob.glob(os.path.join(self.dir, "books", "*.json")))
        self.assertEqual(files, ["06-book06.json", "30-book30.json", "33-book33.json"])   # not only job books
        _, b6 = self.book(6)
        self.assertEqual((b6["book"], b6["name"]), (6, "Book06"))                        # the game's book title
        self.assertEqual([s["set"] for s in b6["sets"]], [1, 10])
        self.assertEqual(b6["sets"][0]["ctrl"][5], JUMP)                                  # not renumbered
        self.assertEqual(b6["sets"][0]["ctrl"][6], OLD_WAIT)                              # not rewritten
        self.assertEqual(b6["sets"][1]["ctrl"][0], m("", "/heal"))
        self.assertEqual(self.book(33)[1]["sets"][0]["alt"][9], m("Echo", "/echo hi"))
        self.assertEqual(jload(self.plan), {"mode": "mirror"})                            # the plan is left alone
        code, text = self.pull()
        self.assertIn("already matches", text)

    def test_style_rules_warn_game_limits_fail(self):
        self.pull()
        code, text = run("validate", "--plan", self.plan)
        self.assertEqual(code, 0, text)
        self.assertIn("warning V5: book 6 set 1 Ctrl 7 'Old'", text)
        path, b6 = self.book(6)
        b6["sets"][0]["ctrl"][0] = m("Toolongtitle", "say hi", '/p "open')
        jsave(b6, path)
        code, text = run("validate", "--plan", self.plan)
        self.assertEqual(code, 1, text)
        self.assertIn("error   V2: book 6 set 1 Ctrl 1", text)                           # 12 bytes > 8: game limit
        self.assertIn("warning V4: book 6 set 1 Ctrl 1", text)                            # no leading slash: style
        self.assertIn("warning V7: book 6 set 1 Ctrl 1", text)
        self.assertIn("push refused", self.push()[1])

    def test_edit_push_round_trip(self):
        self.pull()
        path, b30 = self.book(30)
        b30["sets"][0]["ctrl"][1] = m("Again", "/lastsynth", "/echo again")
        jsave(b30, path)
        before = self.ws.snapshot()
        code, text = self.push()
        self.assertEqual(code, 0, text)
        self.assertNotIn("placeholder", text)
        self.assertEqual(self.ws.read_slots(30, 2)[:2], [m("Synth", "/lastsynth"), m("Again", "/lastsynth", "/echo again")])
        after = self.ws.snapshot()
        changed = {f for f in after if before.get(f) != after[f]}
        self.assertEqual(changed, {gamefile.set_filename(30, 2)})                       # nothing else touched
        self.assertIn("already matches", self.pull()[1])

    def test_in_game_edits_come_back(self):
        self.pull()
        self.ws.write_set(6, 1, {0: m("Bye", "/p bye"), 5: JUMP, 6: OLD_WAIT})
        self.ws.write_set(6, 3, {2: m("New", "/sit")})
        code, text = self.pull()
        self.assertEqual(code, 0, text)
        _, b6 = self.book(6)
        self.assertEqual(b6["sets"][0]["ctrl"][0], m("Bye", "/p bye"))
        self.assertEqual([s["set"] for s in b6["sets"]], [1, 3, 10])

    def test_books_and_dry_run(self):
        code, text = self.pull("--books", "30", "--dry-run")
        self.assertIn("would write", text)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "books")))
        self.pull("--books", "30")
        self.assertEqual(len(glob.glob(os.path.join(self.dir, "books", "*.json"))), 1)
        code, text = self.pull("--add-books", "6")
        self.assertEqual(code, 2)
        self.assertIn("not needed in mirror mode", text)

    def test_names_from_the_game_and_clashes(self):
        path, data = gamefile.build_titles(self.ws.user, 1, {6: "THF", 7: "THF"})
        with open(path, "wb") as f:
            f.write(data)
        self.ws.write_set(7, 1, {0: m("x", "/p x")})
        self.pull()
        names = sorted(jload(p)["name"] for p in glob.glob(os.path.join(self.dir, "books", "*.json")))
        self.assertEqual(names, ["Book30", "Book33", "THF", "THF (7)"])
        self.assertTrue(os.path.exists(os.path.join(self.dir, "books", "07-thf-7.json")))
        self.assertEqual(emulator.book_labels(load(self.plan)["plan"])[7], "THF (7)")

    def test_push_book_names(self):
        self.pull()
        path, b30 = self.book(30)
        b30["name"] = "Crafting"
        jsave(b30, path)
        code, text = self.push("--set-book-names")
        self.assertEqual(code, 0, text)
        self.assertEqual(gamefile.read_titles(self.ws.user)[30], "Crafting")

    def test_a_layout_is_optional(self):
        self.pull()
        jsave({"name": "mine", "copies": [{"sets": [10], "of": 1, "slots": ["Ctrl 1"]}]},
              os.path.join(self.dir, "rules.json"))
        jsave({"mode": "mirror", "layout": "./rules.json"}, self.plan)
        code, text = run("validate", "--plan", self.plan)
        self.assertIn("error   V11: book 6: Set 10 Ctrl 1 differs from Set 1 Ctrl 1", text)


class MirrorPlanErrors(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()
        self.dir = os.path.join(self.ws.data, "mine")
        self.plan = os.path.join(self.dir, "plan.json")

    def tearDown(self):
        self.ws.cleanup()

    def check(self, plan, expected, books=()):
        jsave(plan, self.plan)
        for i, b in enumerate(books):
            jsave(b, os.path.join(self.dir, "books", f"{i}.json"))
        with self.assertRaisesRegex(LoadError, expected):
            load(self.plan)

    def test_cases(self):
        self.check({"mode": "copy"}, "mode must be 'layout' or 'mirror'")
        self.check({"mode": "mirror", "jobMap": {}}, "'jobMap' is not used in mirror mode")
        self.check({"mode": "mirror", "layout": "classic"}, "shared books, which mirror mode can't place")
        self.check({"mode": "mirror", "emitSkeletons": True}, "emitSkeletons is not available")

    def test_bad_books(self):
        sets = [{"set": 1, "ctrl": [None] * 10, "alt": [None] * 10}]
        self.check({"mode": "mirror"}, "'book' is 41", [{"book": 41, "name": "A", "sets": sets}])

    def test_duplicate_books(self):
        sets = [{"set": 1, "ctrl": [None] * 10, "alt": [None] * 10}]
        self.check({"mode": "mirror"}, "book 3 is also",
                   [{"book": 3, "name": "A", "sets": sets}, {"book": 3, "name": "B", "sets": sets}])

    def test_center_layout_works(self):
        jsave({"mode": "mirror", "layout": "center"}, self.plan)
        for f in ("common.json", "social.json"):
            jsave(jload(os.path.join(self.ws.data, "center", f)), os.path.join(self.dir, f))
        codex = load(self.plan)
        self.assertEqual(sorted(codex["shared"]), [9, 10])


if __name__ == "__main__":
    unittest.main()
