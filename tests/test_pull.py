"""pull: the game folder -> data/. Round trips must be lossless."""
import copy
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from helpers import DATA, Workspace, m, read_bytes, run, write_bytes
from macrocodex import atnames
from macrocodex import gamefile as gf
from macrocodex import gamesync
from macrocodex.load import load
from macrocodex.transform import apply_plan


def jload(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def jsave(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)


def placed(plan_path):
    """The placed books without bookkeeping keys, for comparing two data folders."""
    codex = load(plan_path)
    out, common, errs = apply_plan(codex)
    assert not errs, errs
    return {b: {n: {k: v for k, v in s.items() if not k.startswith("_") and k not in ("name", "purpose")}
                for n, s in ob["sets"].items()} for b, ob in out.items()}


class PullBase(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()
        self._procs = gamesync.running_game_processes
        gamesync.running_game_processes = lambda: []

    def tearDown(self):
        gamesync.running_game_processes = self._procs
        self.ws.cleanup()

    def push(self, plan="plan.json", *extra):
        code, text = run("push", "--plan", self.ws.plan_path(plan), "--user-dir", self.ws.user, *extra)
        self.assertEqual(code, 0, text)

    def pull(self, *extra, plan="plan.json"):
        return run("pull", "--plan", self.ws.plan_path(plan), "--user-dir", self.ws.user, *extra)

    def edit_game(self, book, set_no, changes):
        """Change some slots of a set in the game folder: {index: macro or None}."""
        slots = self.ws.read_slots(book, set_no)
        for i, mac in changes.items():
            slots[i] = mac
        self.ws.write_set(book, set_no, {i: x for i, x in enumerate(slots) if x})

    def snapshot_data(self):
        out = {}
        for root, _, files in os.walk(self.ws.data):
            for f in files:
                p = os.path.join(root, f)
                out[os.path.relpath(p, self.ws.data)] = read_bytes(p)
        return out


class RoundTrip(PullBase):
    def check_plan(self, plan, skeletons):
        self.ws.edit_plan(plan, emitSkeletons=skeletons)
        self.push(plan)
        before = self.snapshot_data()
        code, text = self.pull(plan=plan)
        self.assertEqual(code, 0, text)
        self.assertIn("already matches", text)
        self.assertEqual(self.snapshot_data(), before)        # not a byte of data/ changed

    def test_nothing_changes_when_game_matches(self):
        for plan in ("plan.json", "plan-20book.json", "center/plan.json", "center/plan-20book.json"):
            with self.subTest(plan=plan):
                self.check_plan(plan, skeletons=False)

    def test_nothing_changes_with_skeletons(self):
        self.check_plan("plan.json", skeletons=True)

    def test_game_rebuilds_wiped_data(self):
        """push(pull(game)) == game: wipe every macro in a copy of data/, pull, compare placement."""
        for plan in ("plan.json", "plan-20book.json", "center/plan.json", "center/plan-20book.json"):
            with self.subTest(plan=plan):
                self.ws.edit_plan(plan, emitSkeletons=False)
                self.push(plan)
                want = placed(self.ws.plan_path(plan))
                wiped = tempfile.mkdtemp(prefix="macros-wiped-")
                try:
                    shutil.rmtree(wiped)
                    shutil.copytree(self.ws.data, wiped)
                    books_dir = os.path.join(wiped, "center" if plan.startswith("center") else "", "books")
                    for name in os.listdir(books_dir):
                        path = os.path.join(books_dir, name)
                        book = jload(path)
                        for s in book["sets"]:
                            s["ctrl"], s["alt"] = [None] * 10, [None] * 10
                        jsave(book, path)
                    code, text = run("pull", "--plan", os.path.join(wiped, plan), "--user-dir", self.ws.user)
                    self.assertIn(code, (0, 1), text)
                    # unplaced jumps (20-book layouts leave some jobs out) can't come back; they are None
                    # in the game too, so placement still matches
                    self.assertEqual(placed(os.path.join(wiped, plan)), want)
                finally:
                    shutil.rmtree(wiped, ignore_errors=True)


class Merge(PullBase):
    def setUp(self):
        super().setUp()
        self.ws.edit_plan(emitSkeletons=False)
        self.push()
        self.thf = os.path.join(self.ws.data, "books", "06-thf.json")

    def test_one_edited_slot_changes_only_that_slot(self):
        before = jload(self.thf)
        self.edit_game(6, 2, {0: m("Cyclone", '/ws "Cyclone" <t>', "/p edited")})
        code, text = self.pull()
        self.assertEqual(code, 0, text)
        self.assertIn("book  6 THF      game set  2", text)
        after = jload(self.thf)
        before["sets"][1]["ctrl"][0] = m("Cyclone", '/ws "Cyclone" <t>', "/p edited")
        self.assertEqual(after, before)             # names, purposes and every other slot untouched

    def test_edit_in_game_then_push_is_stable(self):
        for n in (1, 3, 4, 5):                # combat pages share Ctrl 1-10 (V11)
            self.edit_game(6, n, {3: m("SA", '/ja "Sneak Attack" <me>', "/p SA up")})
        code, text = self.pull()
        self.assertEqual(code, 0, text)
        snap = self.ws.snapshot()
        code, text = run("push", "--plan", self.ws.plan_path(), "--user-dir", self.ws.user)
        self.assertEqual(code, 0, text)
        self.assertEqual(self.ws.snapshot()["mcr50.dat"], snap["mcr50.dat"])   # the pulled edit survives a push
        self.assertEqual(self.ws.read_slots(6, 1)[3]["lines"], ['/ja "Sneak Attack" <me>', "/p SA up"])

    def test_placeholder_kept_when_lines_unchanged(self):
        book = jload(self.thf)
        book["sets"][7]["alt"][3] = dict(m("Food", '/item "FOOD_NAME" <me>'), placeholder="pick a food")
        jsave(book, self.thf)
        self.push()
        self.edit_game(6, 8, {13: m("Meal", '/item "FOOD_NAME" <me>')})   # only the title changed in game
        self.assertEqual(self.pull()[0], 0)
        alt4 = jload(self.thf)["sets"][7]["alt"][3]
        self.assertEqual(alt4, {"title": "Meal", "lines": ['/item "FOOD_NAME" <me>'], "placeholder": "pick a food"})

    def test_hand_formatted_data_is_left_alone_when_nothing_changed(self):
        book = jload(self.thf)
        with open(self.thf, "w", encoding="utf-8") as f:
            json.dump(book, f)                       # compact, no trailing newline
        before = read_bytes(self.thf)
        code, text = self.pull()
        self.assertEqual(code, 0, text)
        self.assertIn("already matches", text)
        self.assertEqual(read_bytes(self.thf), before)

    def test_dry_run_writes_nothing(self):
        self.edit_game(6, 2, {0: m("X", "/p x")})
        before = self.snapshot_data()
        code, text = self.pull("--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("would write", text)
        self.assertEqual(self.snapshot_data(), before)

    def test_new_set_in_a_managed_job_book(self):
        book = jload(self.thf)
        book["sets"] = [s for s in book["sets"] if s["set"] != 9]     # Content is no longer managed
        jsave(book, self.thf)
        self.ws.write_set(6, 9, {0: m("Event", "/p event <t>"), 9: m(">Set 1", "/macro set 1"),
                                 19: m("Common", "/macro set 10")})
        code, text = self.pull()
        self.assertEqual(code, 0, text)
        self.assertIn("new set", text)
        s9 = next(s for s in jload(self.thf)["sets"] if s["set"] == 9)
        self.assertEqual(s9["ctrl"][0], m("Event", "/p event <t>"))
        self.assertEqual(self.pull()[1].count("would"), 0)

    def test_special_text_survives_a_round_trip(self):
        raw = b"/p \xfd\x02\x02\x0a\x13\xfd \xef\x1f \x82\xa0 \x85\xc8 \xf0@"
        s = gf.read_set(self.ws.user, 6, 7)
        rec = bytearray(380)
        rec[4:4 + len(raw)] = raw
        rec[370:373] = b"AT!"
        s.records = s.records[:4] + [bytes(rec)] + s.records[5:]
        write_bytes(gf.set_path(self.ws.user, 6, 7), s.to_bytes())
        original = read_bytes(gf.set_path(self.ws.user, 6, 7))
        code, text = self.pull()
        self.assertEqual(code, 0, text)
        line = next(s for s in jload(self.thf)["sets"] if s["set"] == 7)["ctrl"][4]["lines"][0]
        self.assertEqual(line, "/p <at:02020A13> <ico:fire> \u3042 \u00e9 <b:F0>@")
        self.assertIn("\u3042".encode("utf-8"), read_bytes(self.thf))     # real characters on disk, not \\u escapes
        code, text = run("push", "--plan", self.ws.plan_path(), "--user-dir", self.ws.user)
        self.assertEqual(code, 0, text)
        self.assertEqual(read_bytes(gf.set_path(self.ws.user, 6, 7)), original)

    def test_macro_without_title_is_reported_not_dropped(self):
        self.edit_game(6, 2, {1: {"title": "", "lines": ["/p untitled"]}})
        code, text = self.pull()
        self.assertEqual(code, 1, text)
        self.assertIn("1 errors", text)
        self.assertEqual(jload(self.thf)["sets"][1]["ctrl"][1], {"title": "", "lines": ["/p untitled"]})


class Text(PullBase):
    """Japanese text and auto-translate codes through pull and push."""
    DATA = {"phrases": {"en": {"257": "Nice to meet you.", "258": "Good-bye."}},
            "items": {"en": {"4112": "Potion", "4096": "Fire Crystal", "16": "Low Item"}}}

    def setUp(self):
        super().setUp()
        atnames.use(self.DATA)
        self.ws.edit_plan(emitSkeletons=False)
        self.push()
        self.thf = os.path.join(self.ws.data, "books", "06-thf.json")

    def tearDown(self):
        atnames.reset()
        super().tearDown()

    def put_macro(self, set_no, idx, title, *lines):
        book = jload(self.thf)
        s = next(x for x in book["sets"] if x["set"] == set_no)
        s["ctrl"][idx] = m(title, *lines)
        with open(self.thf, "w", encoding="utf-8") as f:
            json.dump(book, f, indent=2, ensure_ascii=False)

    def game_line(self, set_no=2, slot=0):
        return self.ws.read_slots(6, set_no)[slot]["lines"][0]

    def test_japanese_pulled_as_characters_and_pushed_back_exactly(self):
        s = gf.read_set(self.ws.user, 6, 2)
        rec = bytearray(380)
        body = b"/p \x82\xb1\x82\xf1\x82\xc9\x82\xbf\x82\xcd \x85\xc8"       # /p こんにちは é
        rec[4:4 + len(body)] = body
        rec[370:373] = b"Hi\0"
        s.records = [bytes(rec)] + s.records[1:]
        write_bytes(gf.set_path(self.ws.user, 6, 2), s.to_bytes())
        before = read_bytes(gf.set_path(self.ws.user, 6, 2))
        code, text = self.pull()
        self.assertEqual(code, 0, text)
        line = jload(self.thf)["sets"][1]["ctrl"][0]["lines"][0]
        self.assertEqual(line, "/p \u3053\u3093\u306b\u3061\u306f \u00e9")
        self.assertIn("\u3053\u3093".encode("utf-8"), read_bytes(self.thf))
        code, text = run("push", "--plan", self.ws.plan_path(), "--user-dir", self.ws.user)
        self.assertEqual(code, 0, text)
        self.assertEqual(read_bytes(gf.set_path(self.ws.user, 6, 2)), before)

    def test_named_phrase_written_by_hand(self):
        self.put_macro(2, 0, "Hi", "/p <at:Nice to meet you.>")
        code, text = run("push", "--plan", self.ws.plan_path(), "--user-dir", self.ws.user)
        self.assertEqual(code, 0, text)
        raw = read_bytes(gf.set_path(self.ws.user, 6, 2))
        self.assertIn(b"/p \xfd\x02\x02\x01\x01\xfd", raw)
        self.assertEqual(self.game_line(), "/p <at:02020101|Nice to meet you.>")

    def test_no_churn_whichever_way_the_code_is_spelled(self):
        for spelling in ("/p <at:Nice to meet you.>", "/p <at:02020101>", "/p <at:02020101|an old name>",
                         "/p <at:02020101|Nice to meet you.>"):
            with self.subTest(spelling=spelling):
                self.put_macro(2, 0, "Hi", spelling)
                code, text = run("push", "--plan", self.ws.plan_path(), "--user-dir", self.ws.user)
                self.assertEqual(code, 0, text)
                snap = self.ws.snapshot()
                before = self.snapshot_data()
                code, text = run("push", "--plan", self.ws.plan_path(), "--user-dir", self.ws.user)
                self.assertIn("already matches", text)
                self.assertEqual(self.ws.snapshot(), snap)
                code, text = self.pull()
                self.assertEqual(code, 0, text)
                self.assertIn("already matches", text)
                self.assertEqual(self.snapshot_data(), before)         # data/ keeps the author's spelling

    def test_pull_shows_names_when_the_data_had_hex(self):
        self.put_macro(2, 0, "Hi", "/p <at:02020101>")
        self.push()
        self.put_macro(2, 0, "Hi", "/p <at:02020101>")
        self.edit_game(6, 2, {0: m("Hi", "/p <at:02020102>")})        # game now holds Good-bye.
        self.assertEqual(self.pull()[0], 0)
        self.assertEqual(jload(self.thf)["sets"][1]["ctrl"][0]["lines"], ["/p <at:02020102|Good-bye.>"])

    def test_item_by_name_and_refusals(self):
        self.put_macro(2, 0, "Pot", "/p <item:Potion>")
        code, text = run("push", "--plan", self.ws.plan_path(), "--user-dir", self.ws.user)
        self.assertEqual(code, 0, text)
        self.assertIn(b"\xfd\x07\x02\x10\x10\xfd", read_bytes(gf.set_path(self.ws.user, 6, 2)))
        before = self.ws.snapshot()
        self.put_macro(2, 0, "Crys", "/p <item:Fire Crystal>")            # 0x1000: type 0A, seen in a real file
        code, text = run("push", "--plan", self.ws.plan_path(), "--user-dir", self.ws.user)
        self.assertEqual(code, 0, text)
        self.assertIn(b"\xfd\x0a\x02\x10\xff\xfd", read_bytes(gf.set_path(self.ws.user, 6, 2)))
        before = self.ws.snapshot()
        self.put_macro(2, 0, "Low", "/p <item:Low Item>")                 # 0x0010: type 09, not seen yet
        code, text = run("push", "--plan", self.ws.plan_path(), "--user-dir", self.ws.user)
        self.assertEqual(code, 1, text)
        self.assertIn("hasn't been seen", text)
        self.assertEqual(self.ws.snapshot(), before)
        self.put_macro(2, 0, "X", "/p <at:No such phrase>")
        code, text = run("push", "--plan", self.ws.plan_path(), "--user-dir", self.ws.user)
        self.assertEqual(code, 1)
        self.assertIn("unknown auto-translate phrase", text)
        self.put_macro(2, 0, "X", "/p \u2603")
        code, text = run("push", "--plan", self.ws.plan_path(), "--user-dir", self.ws.user)
        self.assertEqual(code, 1)
        self.assertIn("no code in the game", text)

    def test_plan_language_picks_the_names(self):
        atnames.use({"phrases": {"en": {"257": "Nice to meet you."}, "ja": {"257": "\u521d\u3081\u307e\u3057\u3066\u3002"}}})
        self.ws.edit_plan(atLanguage="ja", emitSkeletons=False)
        self.edit_game(6, 2, {0: m("Hi", "/p <at:02020101>")})
        self.assertEqual(self.pull()[0], 0)
        self.assertEqual(jload(self.thf)["sets"][1]["ctrl"][0]["lines"], ["/p <at:02020101|\u521d\u3081\u307e\u3057\u3066\u3002>"])
        self.ws.edit_plan(atLanguage="klingon")
        code, text = run("validate", "--plan", self.ws.plan_path())
        self.assertEqual(code, 2)
        self.assertIn("atLanguage", text)

    def test_hint_when_codes_have_no_names(self):
        atnames.use({})
        self.edit_game(6, 2, {0: m("Hi", "/p <at:02020101>")})
        code, text = self.pull()
        self.assertEqual(code, 0, text)
        self.assertIn("run `macros.py gamedata`", text)


class LayoutGuard(PullBase):
    """Pulling with a plan the game doesn't hold asks first (it never fails outright)."""

    def setUp(self):
        super().setUp()
        for name in ("plan.json", "center/plan.json"):
            self.ws.edit_plan(name, emitSkeletons=False)
        self.push("center/plan.json")                     # the game now holds the center layout
        self.classic = self.ws.plan_path("plan.json")

    def pull_classic(self, *extra):
        return run("pull", "--plan", self.classic, "--user-dir", self.ws.user, *extra)

    def test_declined_changes_nothing(self):
        before = self.snapshot_data()
        with mock.patch("macrocodex.cli._confirm", return_value=False) as ask:
            code, text = self.pull_classic()
        self.assertEqual(code, 2, text)
        ask.assert_called_once()
        self.assertIn("matches", text)
        self.assertIn("center", text)
        self.assertIn("cancelled", text)
        self.assertEqual(self.snapshot_data(), before)

    def test_accepted_goes_ahead(self):
        before = self.snapshot_data()
        with mock.patch("macrocodex.cli._confirm", return_value=True):
            code, text = self.pull_classic()
        self.assertIn(code, (0, 1), text)
        self.assertNotEqual(self.snapshot_data(), before)         # the classic book now holds center macros

    def test_no_terminal_means_no_without_yes(self):
        before = self.snapshot_data()
        with mock.patch.object(sys, "stdin", io.StringIO("")):
            code, text = self.pull_classic()
        self.assertEqual(code, 2, text)
        self.assertIn("--yes", text)
        self.assertEqual(self.snapshot_data(), before)
        with mock.patch.object(sys, "stdin", io.StringIO("")):
            code, text = self.pull_classic("--yes")
        self.assertIn(code, (0, 1), text)
        self.assertNotEqual(self.snapshot_data(), before)

    def test_yes_skips_the_question(self):
        with mock.patch("macrocodex.cli._confirm", side_effect=AssertionError("asked")):
            code, text = self.pull_classic("-y")
        self.assertIn(code, (0, 1), text)
        self.assertIn("Did you mean: pull --plan", text)           # still says so

    def test_dry_run_warns_without_asking(self):
        before = self.snapshot_data()
        with mock.patch("macrocodex.cli._confirm", side_effect=AssertionError("asked")):
            code, text = self.pull_classic("--dry-run")
        self.assertEqual(code, 0, text)
        self.assertIn("matches", text)
        self.assertEqual(self.snapshot_data(), before)

    def test_right_plan_is_not_questioned(self):
        with mock.patch("macrocodex.cli._confirm", side_effect=AssertionError("asked")):
            code, text = run("pull", "--plan", self.ws.plan_path("center/plan.json"), "--user-dir", self.ws.user)
        self.assertEqual(code, 0, text)
        self.assertNotIn("much better", text)

    def test_scores(self):
        center = self.ws.plan_path("center/plan.json")
        self.assertGreater(gamesync.plan_match(center, self.ws.user), 0.95)
        self.assertLess(gamesync.plan_match(self.classic, self.ws.user), 0.3)
        self.assertIsNone(gamesync.layout_check(center, self.ws.user))
        verdict = gamesync.layout_check(self.classic, self.ws.user)
        self.assertTrue(verdict["best_path"].endswith(os.path.join("center", "plan.json")))
        others = [os.path.relpath(p, self.ws.data) for p in gamesync.other_plans(center)]
        self.assertIn("plan.json", others)
        self.assertIn(os.path.join("center", "plan-20book.json"), others)

    def test_an_empty_game_folder_asks_nothing(self):
        for f in self.ws.dat_files():
            os.remove(os.path.join(self.ws.user, f))
        self.assertIsNone(gamesync.layout_check(self.classic, self.ws.user))

    def test_the_gap_decides_not_a_fixed_cutoff(self):
        """The real game scored 47% against the wrong plan and 99% against the right one."""
        def verdict(current, other):
            scores = {self.classic: (current, 40), "other.json": (other, 40)}
            with mock.patch.object(gamesync, "_score", side_effect=lambda path, _u: scores[path]), \
                    mock.patch.object(gamesync, "other_plans", return_value=["other.json"]):
                return gamesync.layout_check(self.classic, self.ws.user)
        self.assertIsNotNone(verdict(0.47, 0.99))
        self.assertIsNotNone(verdict(0.55, 0.99))        # above 50%, still clearly the wrong plan
        self.assertIsNone(verdict(0.55, 0.75))           # better, but not by 25 points
        self.assertIsNone(verdict(0.10, 0.55))           # the other plan doesn't really match either
        self.assertIsNone(verdict(0.99, 0.99))
        self.assertIsNone(verdict(None, 0.99))           # nothing to compare

    def test_a_small_drift_is_not_a_different_layout(self):
        self.push("plan.json")                            # the game holds classic ...
        self.edit_game(6, 2, {0: m("X", "/p x")})         # ... with one macro changed
        with mock.patch("macrocodex.cli._confirm", side_effect=AssertionError("asked")):
            code, text = self.pull_classic()
        self.assertEqual(code, 0, text)


class Shared(PullBase):
    def setUp(self):
        super().setUp()
        self.ws.edit_plan(emitSkeletons=False)
        self.push()

    def edit_common_everywhere(self, books, lines=("/p everyone")):
        for b in books:
            self.edit_game(b, 10, {0: m("brb", *([lines] if isinstance(lines, str) else lines))})

    def test_agreed_edit_is_reported_then_taken(self):
        self.edit_common_everywhere([6, 23, 24, 25])
        before = self.snapshot_data()
        code, text = self.pull()
        self.assertEqual(code, 0, text)
        self.assertIn("use --update-common", text)
        self.assertEqual(self.snapshot_data(), before)
        code, text = self.pull("--update-common")
        self.assertEqual(code, 0, text)
        self.assertEqual(jload(os.path.join(self.ws.data, "common.json"))["ctrl"][0]["lines"], ["/p everyone"])

    def test_disagreeing_books_never_fork_common(self):
        self.edit_common_everywhere([6], "/p only here")
        before = self.snapshot_data()
        code, text = self.pull("--update-common")
        self.assertEqual(code, 0, text)
        self.assertIn("not identically", text)
        self.assertEqual(self.snapshot_data(), before)


class NewBooks(PullBase):
    def setUp(self):
        super().setUp()
        self.ws.edit_plan(emitSkeletons=True)
        self.push()

    def test_add_a_job_book(self):
        for n in (1, 3, 4, 5):                # combat pages share Ctrl 1-10 (V11)
            self.edit_game(1, n, {0: m("Berserk", '/ja "Berserk" <me>'), 4: m("Prov", '/ja "Provoke" <t>')})
        before = jload(self.ws.plan_path())
        code, text = self.pull("--add-books", "1")
        self.assertEqual(code, 0, text)
        war = jload(os.path.join(self.ws.data, "books", "01-war.json"))
        self.assertEqual((war["book"], war["name"]), (1, "WAR"))
        s1 = next(s for s in war["sets"] if s["set"] == 1)
        self.assertEqual(s1["ctrl"][0], m("Berserk", '/ja "Berserk" <me>'))
        self.assertEqual(s1["ctrl"][9], m(">Set 2", "/macro set 2"))
        plan = jload(self.ws.plan_path())
        self.assertEqual(plan["jobBooks"], dict(before["jobBooks"], WAR=1))
        self.assertTrue(all(s["set"] != 10 for s in war["sets"]))     # Common is injected, not stored
        self.assertEqual(run("validate", "--plan", self.ws.plan_path())[0], 0)
        self.assertEqual(self.pull()[1].count("would"), 0)

    def test_only_job_books_without_data_can_be_added(self):
        for b in ("6", "23", "30"):
            code, text = self.pull("--add-books", b)
            self.assertEqual(code, 2, text)
            self.assertIn("not a job book without data", text)

    def test_skeleton_books_are_not_pulled_by_default(self):
        self.edit_game(1, 1, {0: m("X", "/p x")})
        code, text = self.pull()
        self.assertEqual(code, 0, text)
        self.assertFalse(os.path.exists(os.path.join(self.ws.data, "books", "01-war.json")))


if __name__ == "__main__":
    unittest.main()
