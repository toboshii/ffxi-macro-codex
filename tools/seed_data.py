#!/usr/bin/env python3
"""One-off seeding: copy the spec's JSON blocks into data/ verbatim (no retyping).

Re-running overwrites data/common.json and the four seeded book files.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from macrocodex.specdoc import json_blocks_from  # noqa: E402

SPEC = os.path.join(ROOT, "spec")
DATA = os.path.join(ROOT, "data")

# spec file -> (book number, book name, output file)
BOOKS = [
    ("03-book-06-thief.md", 6, "THF", "06-thf.json"),
    ("04-book-23-hub.md", 23, "Hub", "23-hub.json"),
    ("05-book-24-chat.md", 24, "Chat", "24-chat.json"),
    ("06-book-25-emotes.md", 25, "Emotes", "25-emotes.json"),
]


def dump(obj, path):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=2, ensure_ascii=True)
        f.write("\n")
    print("wrote", os.path.relpath(path, ROOT))


def main():
    (common,) = json_blocks_from(os.path.join(SPEC, "07-common-set.md"))
    dump(common, os.path.join(DATA, "common.json"))
    for spec_file, number, name, out in BOOKS:
        # Set 10 is omitted from book files; it is injected from common.json when loaded.
        sets = [s for s in json_blocks_from(os.path.join(SPEC, spec_file)) if s["set"] != 10]
        dump({"book": number, "name": name, "sets": sets}, os.path.join(DATA, "books", out))


if __name__ == "__main__":
    main()
