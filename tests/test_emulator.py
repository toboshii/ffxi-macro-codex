"""Emulator payload and server: it must show what `build` would place."""
import json
import unittest
import urllib.error
import urllib.request

from helpers import PLAN, PLAN20, Workspace
from macrocodex import emulator


class Payload(unittest.TestCase):
    def test_placed_books_with_common(self):
        p = emulator.payload(PLAN)
        self.assertEqual(p["bookCount"], 40)
        self.assertEqual(p["start"], {"book": 6, "set": 1})
        thf = p["books"]["6"]
        self.assertEqual(thf["sets"]["10"]["name"], "Common")
        self.assertEqual(thf["sets"]["1"]["ctrl"][0]["title"], "Viper")
        self.assertIsNone(thf["sets"]["1"]["alt"][0])
        self.assertEqual(p["labels"]["23"], "Hub")
        self.assertNotIn("26", p["books"])  # spare books are never placed
        self.assertEqual(p["errors"], [])
        self.assertEqual(p["warnings"], [])
        json.dumps(p)  # served as JSON

    def test_20_book_layout_is_remapped(self):
        p = emulator.payload(PLAN20)
        self.assertEqual(p["labels"]["19"], "Hub+Chat+Emotes")
        common_alt = p["books"]["6"]["sets"]["10"]["alt"]
        self.assertEqual(common_alt[6]["lines"], ["/macro book 19", "/macro set 4"])  # Party
        self.assertEqual(sorted(p["books"]["19"]["sets"], key=int), ["1", "2", "3", "4", "5", "10"])

    def test_load_error_is_reported_not_raised(self):
        ws = Workspace()
        try:
            ws.edit_plan(bookCount=30)
            p = emulator.payload(ws.plan_path())
            self.assertIn("bookCount", p["error"])
        finally:
            ws.cleanup()


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = emulator.serve(PLAN, port=0)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as r:
            return r.status, r.read()

    def test_static_files(self):
        for path in ("/", "/app.js", "/style.css"):
            status, body = self.get(path)
            self.assertEqual(status, 200)
            self.assertTrue(body)

    def test_codex_and_plans(self):
        _, body = self.get("/api/plans")
        self.assertEqual(json.loads(body)["plans"],
                         ["center/plan-20book.json", "center/plan.json", "plan-20book.json", "plan.json"])
        _, body = self.get("/api/codex?plan=plan-20book.json")
        self.assertEqual(json.loads(body)["bookCount"], 20)
        _, body = self.get("/api/codex?plan=center/plan.json")
        center = json.loads(body)
        self.assertEqual((center["layout"], center["plan"], center["errors"]), ("center", "center/plan.json", []))

    def test_rejects_unknown_paths_and_plans(self):
        for path in ("/../README.md", "/api/codex?plan=../plan.json", "/emulator.py"):
            with self.assertRaises(urllib.error.HTTPError) as cm:
                self.get(path)
            self.assertEqual(cm.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
