"""End-to-end build against fake exports in a temp workspace."""
import contextlib
import glob
import io
import json
import os
import unittest

from helpers import ROOT, Workspace, export_text, page, slot
from macrocodex import adapter
from macrocodex.cli import main


def load_json(path):
    with open(path) as f:
        return json.load(f)


def save_json(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f)


def read_text(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def run(*argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(list(argv))
    return code, buf.getvalue()


class Build(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()

    def tearDown(self):
        self.ws.cleanup()

    def build(self, *extra, plan="plan.json"):
        return run("build", "--plan", self.ws.plan_path(plan), "--out", self.ws.out,
                   "--exports", self.ws.exports, *extra)

    def test_managed_books_only(self):
        self.ws.edit_plan(emitSkeletons=False)
        code, _ = self.build()
        self.assertEqual(code, 0)
        self.assertEqual(self.ws.out_files(), [f"book-{b:02d}-Book{b:02d}.ai.txt" for b in (6, 23, 24, 25)])
        common = load_json(os.path.join(self.ws.data, "common.json"))
        for b in (6, 23, 24, 25):
            doc = self.ws.read_out(b)
            self.assertEqual(slot(doc, 10, "Ctrl10"), ("Hub", ["/macro book 23", "/macro set 1"]))
            self.assertEqual(slot(doc, 10, "Alt8"), ("Emotes", ["/macro book 25", "/macro set 1"]))
            self.assertEqual(slot(doc, 10, "Alt7"), ("Party", ["/macro book 24", "/macro set 2"]))
            self.assertEqual(slot(doc, 10, "Ctrl1"), (common["ctrl"][0]["title"], common["ctrl"][0]["lines"]))

    def test_thief_content(self):
        self.build()
        doc = self.ws.read_out(6)
        self.assertEqual(slot(doc, 1, "Ctrl3"), ("SATA", ['/ja "Sneak Attack" <me> <wait 1>',
                                                         '/ja "Trick Attack" <me> <wait 1>',
                                                         '/ws "Viper Bite" <t>']))
        self.assertEqual(page(doc, 1)["macros"], page(doc, 3)["macros"])
        m = page(doc, 1)["macros"][2]
        self.assertEqual(len(m["lines"]), 6)
        raw = read_text(os.path.join(self.ws.out, "book-06-Book06.ai.txt"))
        self.assertIn("\\u003cwait 1\\u003e", raw)          # exporter-style escaping
        self.assertIn("\r\n", raw)
        self.assertIn(adapter.END, raw)

    def test_party_management_set(self):
        self.build()
        chat = self.ws.read_out(24)
        self.assertEqual(slot(chat, 2, "Ctrl1"), ("Invite", ["/pcmd add <t>"]))
        self.assertEqual(slot(chat, 2, "Ctrl10"), (">Set 1", ["/macro set 1"]))
        self.assertEqual(slot(chat, 1, "Ctrl10"), (">Set 2", ["/macro set 2"]))
        self.assertTrue(adapter.is_blank(page(chat, 3)))

    def test_unmanaged_sets_blank_baseline(self):
        self.ws.edit_plan(emitSkeletons=False)
        self.build()
        hub = self.ws.read_out(23)
        for n in range(3, 10):
            self.assertTrue(adapter.is_blank(page(hub, n)))

    def test_unmanaged_sets_export_baseline_kept(self):
        # book 1 has player content on page 1 and page 3; as a skeleton job book
        # every set is managed, so check a section book instead.
        with open(os.path.join(self.ws.exports, "book-24-Book24.ai.txt"), "w", encoding="utf-8", newline="") as f:
            f.write(export_text(24, {(4, "Ctrl1"): ("Mine", ["/p mine"])}))
        self.ws.edit_plan(baseline="export", emitSkeletons=False)
        self.build()
        self.assertEqual(slot(self.ws.read_out(24), 4, "Ctrl1"), ("Mine", ["/p mine"]))

    def test_skeletons_cover_every_job_book(self):
        code, _ = self.build()
        self.assertEqual(code, 0)
        self.assertEqual(len(self.ws.out_files()), 25)
        war = self.ws.read_out(1)  # had player content: replaced
        self.assertEqual(slot(war, 1, "Ctrl1"), ("", []))
        self.assertEqual(slot(war, 1, "Ctrl10"), (">Set 2", ["/macro set 2"]))
        self.assertEqual(slot(war, 7, "Ctrl10"), (">Set 1", ["/macro set 1"]))
        self.assertEqual(slot(war, 3, "Alt2"), ("", []))
        self.assertEqual(slot(war, 3, "Alt10"), ("Common", ["/macro set 10"]))
        self.assertEqual(slot(war, 10, "Ctrl10")[0], "Hub")

    def test_never_emits_spare_books(self):
        self.build()
        books = {adapter.read(p)["data"]["books"][0]["book"] for p in glob.glob(os.path.join(self.ws.out, "*.ai.txt"))}
        self.assertEqual(books, set(range(1, 26)))

    def test_dry_run_writes_nothing(self):
        code, text = self.build("--dry-run")
        self.assertEqual(code, 0)
        self.assertFalse(os.path.exists(self.ws.out))
        self.assertIn("Book  6  THF", text)
        self.assertIn("Set  8  Travel & items", text)

    def test_books_filter(self):
        self.build("--books", "6,23")
        self.assertEqual(self.ws.out_files(), ["book-06-Book06.ai.txt", "book-23-Book23.ai.txt"])

    def test_books_filter_rejects_unmanaged(self):
        code, text = self.build("--books", "30")
        self.assertEqual(code, 2)
        self.assertIn("not managed", text)

    def test_refuses_to_write_on_validation_error(self):
        path = os.path.join(self.ws.data, "books", "06-thf.json")
        book = load_json(path)
        book["sets"][6]["ctrl"][0]["lines"] = ["/equipset 33", "/wait 1", "/ra <t>"]
        save_json(book, path)
        code, text = self.build()
        self.assertEqual(code, 1)
        self.assertIn("V5: book 6 set 7 Ctrl 1 'Pull'", text)
        self.assertEqual(self.ws.out_files(), [])

    def test_missing_export_stops(self):
        os.remove(os.path.join(self.ws.exports, "book-25-Book25.ai.txt"))
        code, text = self.build()
        self.assertEqual(code, 2)
        self.assertIn("25", text)
        self.assertEqual(self.ws.out_files(), [])

    def test_out_readme(self):
        self.build()
        readme = read_text(os.path.join(self.ws.out, "README.md"))
        self.assertIn("Back up first", readme)
        self.assertIn("USER", readme)
        self.assertIn("## 4. Placeholders to edit\n\nNone.", readme)
        self.assertIn("book-06-Book06.ai.txt", readme)

    def test_stale_output_removed_on_layout_change(self):
        self.build()
        self.assertIn("book-23-Book23.ai.txt", self.ws.out_files())
        code, _ = self.build(plan="plan-20book.json")
        self.assertEqual(code, 0)
        files = self.ws.out_files()
        self.assertNotIn("book-23-Book23.ai.txt", files)
        b19 = self.ws.read_out(19)
        self.assertEqual(slot(b19, 10, "Alt9"), ("Chat", ["/macro book 19", "/macro set 3"]))
        self.assertEqual(slot(b19, 3, "Ctrl1"), ("Hi", ["/p Hi all, thanks for the invite"]))
        self.assertEqual(slot(b19, 1, "Alt9"), ("DNC", ["/macro book 20", "/macro set 1"]))
        self.assertEqual(slot(b19, 10, "Alt7"), ("Party", ["/macro book 19", "/macro set 4"]))
        self.assertEqual(slot(b19, 4, "Ctrl1"), ("Invite", ["/pcmd add <t>"]))
        self.assertEqual(slot(b19, 4, "Ctrl10"), (">Set 3", ["/macro set 3"]))

    def test_new_job_needs_only_data_and_plan(self):
        nin = {"book": 13, "name": "NIN", "sets": [
            {"set": n, "name": "x",
             "ctrl": [{"title": "Blade", "lines": ['/ws "Blade: Hi" <t>']} if n in (1, 3) else None] + [None] * 8
                     + [{"title": ">Set 2" if n in (1, 3, 4, 5) else ">Set 1",
                         "lines": ["/macro set 2" if n in (1, 3, 4, 5) else "/macro set 1"]}],
             "alt": [None] * 9 + [{"title": "Common", "lines": ["/macro set 10"]}]}
            for n in (1, 3, 9)]}
        save_json(nin, os.path.join(self.ws.data, "books", "13-nin.json"))
        self.ws.edit_plan(jobBooks={"THF": 6, "NIN": 13}, emitSkeletons=False)
        code, text = self.build()
        self.assertEqual(code, 0, text)
        doc = self.ws.read_out(13)
        self.assertEqual(slot(doc, 1, "Ctrl1"), ("Blade", ['/ws "Blade: Hi" <t>']))
        self.assertEqual(slot(doc, 10, "Ctrl10")[0], "Hub")


class Adapter(unittest.TestCase):
    def test_round_trip_real_exports(self):
        paths = glob.glob(os.path.join(os.path.dirname(ROOT), "*.ai.txt"))
        if not paths:
            self.skipTest("no player exports next to the project")
        for p in paths:
            text = read_text(p)
            self.assertEqual(adapter.serialise(adapter.parse(text, p)), text, p)

    def test_round_trip_fixture(self):
        text = export_text(7, {(2, "Alt3"): ("Q", ["/p it's <t> & +1"])})
        self.assertEqual(adapter.serialise(adapter.parse(text)), text)
        self.assertIn("\\u0027", text)


if __name__ == "__main__":
    unittest.main()
