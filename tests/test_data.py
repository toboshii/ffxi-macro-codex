"""data/ must match the authoritative JSON blocks in the spec exactly."""
import json
import os
import unittest

from helpers import DATA, SPEC
from macrocodex.specdoc import json_blocks_from


def read(*parts):
    with open(os.path.join(DATA, *parts)) as f:
        return json.load(f)


class DataMatchesSpec(unittest.TestCase):
    def check_book(self, spec_file, data_file, number, name):
        blocks = json_blocks_from(os.path.join(SPEC, spec_file))
        book = read("books", data_file)
        self.assertEqual(book["book"], number)
        self.assertEqual(book["name"], name)
        self.assertEqual(book["sets"], [b for b in blocks if b["set"] != 10])
        common = read("common.json")
        for b in blocks:
            if b["set"] == 10:  # where a spec file reproduces Common, it is the shared one
                self.assertEqual(b, common)

    def test_thief(self):
        self.check_book("03-book-06-thief.md", "06-thf.json", 6, "THF")

    def test_hub(self):
        self.check_book("04-book-23-hub.md", "23-hub.json", 23, "Hub")

    def test_chat(self):
        self.check_book("05-book-24-chat.md", "24-chat.json", 24, "Chat")

    def test_emotes(self):
        self.check_book("06-book-25-emotes.md", "25-emotes.json", 25, "Emotes")

    def test_common(self):
        (block,) = json_blocks_from(os.path.join(SPEC, "07-common-set.md"))
        self.assertEqual(read("common.json"), block)

    def test_thief_set_numbers(self):
        self.assertEqual([s["set"] for s in read("books", "06-thf.json")["sets"]], list(range(1, 10)))


if __name__ == "__main__":
    unittest.main()
