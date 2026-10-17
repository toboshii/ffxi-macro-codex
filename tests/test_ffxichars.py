"""The game's character set: Shift-JIS variant, row 0x85, and what falls back to tokens."""
import random
import unittest

from helpers import ROOT  # noqa: F401
from macrocodex import _ffxichars_data as data
from macrocodex import atnames, ffxichars as fc
from macrocodex import gametext as gt


def codes():
    for lead, runs in data.VALID.items():
        for lo, hi in runs:
            for t in range(lo, hi + 1):
                yield lead, t


class Charset(unittest.TestCase):
    def setUp(self):
        atnames.use({})

    def tearDown(self):
        atnames.reset()

    def test_every_valid_code_is_stable(self):
        """decode -> encode -> decode gives the same character, and the same bytes unless the
        character has an earlier code (then it must be the cp932 row or a single byte)."""
        total = changed = 0
        for lead, t in codes():
            raw = bytes([lead, t])
            ch, n = fc.decode_at(raw, 0)
            self.assertEqual(n, 2)
            code = fc.encode_char(ch)
            self.assertIsNotNone(code, raw.hex())
            self.assertEqual(fc.decode_at(code, 0), (ch, len(code)), raw.hex())
            total += 1
            changed += code != raw
        self.assertGreater(total, 7000)
        self.assertLess(changed, 60)          # duplicates in cp932 itself and a few single bytes

    def test_row_85_is_the_latin_row(self):
        cases = {0x40: "€", 0x52: "’", 0x60: " ", 0x7F: "¿", 0x80: "｡", 0x9E: "ｿ",
                 0x9F: "À", 0xC8: "é", 0xDE: "ÿ"}
        for t, ch in cases.items():
            self.assertEqual(fc.decode_at(bytes([0x85, t]), 0), (ch, 2), hex(t))
            self.assertIsNotNone(fc.encode_char(ch))
        self.assertEqual(fc.encode_char("é"), b"\x85\xc8")
        self.assertEqual(fc.encode_char("À"), b"\x85\x9f")

    def test_unsure_and_missing_codes_are_not_guessed(self):
        for t in (0x4B, 0x5B, 0x41, 0x4D, 0xDF, 0xFD):
            self.assertIsNone(fc.decode_at(bytes([0x85, t]), 0), hex(t))

    def test_single_bytes(self):
        self.assertEqual(fc.decode_at(b"A", 0), ("A", 1))
        self.assertEqual(fc.decode_at(b"\xc0", 0), ("ﾀ", 1))       # half-width katakana
        self.assertEqual(fc.decode_at(b"\xdf", 0), ("ﾟ", 1))
        for b in (0x00, 0x1F, 0x7F, 0x80, 0xA1, 0xBF, 0xFF):       # no single-byte character
            self.assertIsNone(fc.decode_at(bytes([b]), 0), hex(b))

    def test_repaired_kanji(self):
        """Macro Editor's table maps these to the wrong character; cp932 has them right."""
        for raw, ch in ((b"\x88\xf9", "飲"), (b"\x89\x41", "陰"), (b"\x89\x65", "影"), (b"\x8c\x76", "計")):
            self.assertEqual(fc.decode_at(raw, 0), (ch, 2))
            self.assertEqual(fc.encode_char(ch), raw)

    def test_game_does_not_map_user_defined_rows_or_dropped_codes(self):
        for raw in (b"\xf0\x40", b"\xf9\xfc", b"\x83\xb8", b"\x86\x40", b"\xeb\x40", b"\xef\x40", b"\xfd\x40"):
            self.assertIsNone(fc.decode_at(raw, 0), raw.hex())

    def test_truncated_and_bad_trail(self):
        self.assertIsNone(fc.decode_at(b"\x82", 0))
        self.assertIsNone(fc.decode_at(b"\x82\x7f", 0))
        self.assertIsNone(fc.decode_at(b"\x85", 0))

    def test_characters_without_a_code(self):
        for ch in ("☃", "à".upper() + "́", "\U0001f600", "\u0000"):
            if len(ch) == 1:
                self.assertIsNone(fc.encode_char(ch), repr(ch))

    def test_fuzz_never_raises_and_normalize_is_stable(self):
        rng = random.Random(1)
        for _ in range(3000):
            raw = bytes(rng.choice((rng.randrange(1, 256), rng.randrange(0x80, 0xFD))) for _ in range(rng.randrange(1, 12)))
            text = gt.decode(raw)
            again = gt.decode(gt.encode(text))
            self.assertEqual(again, text, raw.hex())
            self.assertEqual(gt.decode(gt.encode(again)), again)


if __name__ == "__main__":
    unittest.main()
