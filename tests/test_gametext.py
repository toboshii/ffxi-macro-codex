import unittest

from helpers import ROOT  # noqa: F401  (puts src/ on the path)
from macrocodex import atnames
from macrocodex import gametext as gt


class Tokens(unittest.TestCase):
    def setUp(self):
        atnames.use({})

    def tearDown(self):
        atnames.reset()

    def test_ascii_and_game_placeholders_pass_through(self):
        s = '/ja "Sneak Attack" <me> <wait 1>'
        self.assertEqual(gt.decode(s.encode()), s)
        self.assertEqual(gt.encode(s), s.encode())

    def test_every_byte_survives(self):
        for b in range(1, 256):
            raw = bytes([0x41, b, 0x42])
            text = gt.decode(raw)
            self.assertEqual(gt.decode(gt.encode(text)), text, hex(b))   # stable
        for b in list(range(1, 0x80)) + list(range(0xC0, 0xE0)):
            raw = bytes([0x41, b, 0x42])
            self.assertEqual(gt.encode(gt.decode(raw)), raw, hex(b))      # exact where there is one code

    def test_auto_translate_without_names(self):
        raw = b"/p \xfd\x02\x02\x0a\x13\xfd go \xef\x1f"
        text = gt.decode(raw)
        self.assertEqual(text, "/p <at:02020A13> go <ico:fire>")
        self.assertEqual(gt.encode(text), raw)
        self.assertEqual(gt.encoded_len(text), len(raw))

    def test_at_code_with_newline_like_bytes_survives(self):
        raw = b"\xfd\x02\x0a\x0d\x7f\xfd"          # LF and CR inside the code (Macro Editor mangles these)
        self.assertEqual(gt.decode(raw), "<at:020A0D7F>")
        self.assertEqual(gt.encode(gt.decode(raw)), raw)

    def test_stops_at_first_nul(self):
        self.assertEqual(gt.decode(b"Mount\0nt\0"), "Mount")

    def test_japanese_and_latin_are_real_characters(self):
        raw = b"\x82\xa0\x83\x41 \x85\xc8 \xc0"
        self.assertEqual(gt.decode(raw), "あア é ﾀ")
        self.assertEqual(gt.encode("あア é ﾀ"), raw)
        self.assertEqual(gt.encoded_len("あい"), 4)          # two bytes each

    def test_unmapped_bytes_stay_tokens(self):
        self.assertEqual(gt.decode(b"\xf0\x40"), "<b:F0>@")           # user-defined row
        self.assertEqual(gt.decode(b"\x81"), "<b:81>")                # lone lead byte
        self.assertEqual(gt.decode(b"a\xfdb"), "a<b:FD>b")            # stray FD
        self.assertEqual(gt.encode("<b:F0>@"), b"\xf0@")

    def test_icons_by_name_or_number(self):
        for n, name in ((0x1F, "fire"), (0x26, "dark"), (0x27, "atopen"), (0x28, "atclose")):
            self.assertEqual(gt.decode(bytes([0xEF, n])), f"<ico:{name}>")
            self.assertEqual(gt.encode(f"<ico:{name}>"), bytes([0xEF, n]))
        self.assertEqual(gt.decode(b"\xef\x4d"), "<ico:4D>")
        self.assertEqual(gt.encode("<ico:4d>"), b"\xef\x4d")

    def test_normalize_prefers_one_code(self):
        self.assertEqual(gt.normalize(gt.decode(b"\x85\x67")), "§")
        self.assertEqual(gt.encode("§"), b"\x81\x98")             # Macro Editor's code for it

    def test_rejects_bad_input(self):
        for bad in ("<at:12>", "<ico:ZZ>", "<ico:", "☃", "tab\there", "<b:1>", "<b:00>", "<at:02000A13>",
                    "<at:Nope>", "<item:Fire Crystal>", "<ki:X>"):
            with self.assertRaises(gt.TextError, msg=bad):
                gt.encode(bad)
        self.assertFalse(gt.is_valid("☃"))
        self.assertTrue(gt.is_valid("<b:E9>"))
        self.assertTrue(gt.is_valid("é"))

    def test_error_names_the_character(self):
        with self.assertRaisesRegex(gt.TextError, "no code in the game"):
            gt.encode("a☃")
        with self.assertRaisesRegex(gt.TextError, "no names file"):
            gt.encode("<at:Greetings>")


class WithNames(unittest.TestCase):
    DATA = {
        "phrases": {"en": {"257": "Nice to meet you.", "258": "Good-bye.", "4353": "Jan.", "4354": "Jan."},
                    "ja": {"257": "初めまして。"}},
        "items": {"en": {"4112": "Potion", "4113": "Twin", "4114": "Twin", "4096": "Fire Crystal", "16": "Low Item"}},
        "keyitems": {"en": {"1281": "Some Key", "102": "stamp sheet", "512": "Low Key"}},
    }

    def setUp(self):
        atnames.use(self.DATA)

    def tearDown(self):
        atnames.reset()

    def test_names_shown_and_hex_authoritative(self):
        raw = b"\xfd\x02\x02\x01\x01\xfd"
        self.assertEqual(gt.decode(raw), "<at:02020101|Nice to meet you.>")
        self.assertEqual(gt.encode("<at:02020101|Nice to meet you.>"), raw)
        self.assertEqual(gt.encode("<at:02020101|a stale or wrong name>"), raw)
        self.assertEqual(gt.encode("<at:02020101>"), raw)

    def test_names_for_items_and_key_items(self):
        self.assertEqual(gt.decode(b"\xfd\x07\x02\x10\x10\xfd"), "<at:07021010|Potion>")
        self.assertEqual(gt.decode(b"\xfd\x13\x02\x05\x01\xfd"), "<at:13020501|Some Key>")
        self.assertEqual(gt.decode(b"\xfd\x55\x02\x10\x11\xfd"), "<at:55021011>")        # unknown type: hex only
        self.assertEqual(gt.decode(b"\xfd\x0a\x02\x10\x11\xfd"), "<at:0A021011>")        # 0A needs FF in the low slot

    def test_name_only_forms(self):
        self.assertEqual(gt.encode("<at:Nice to meet you.>"), b"\xfd\x02\x02\x01\x01\xfd")
        self.assertEqual(gt.encode("<at:初めまして。>"), b"\xfd\x02\x02\x01\x01\xfd")
        self.assertEqual(gt.encode("<item:Potion>"), b"\xfd\x07\x02\x10\x10\xfd")
        self.assertEqual(gt.encode("<ki:Some Key>"), b"\xfd\x13\x02\x05\x01\xfd")

    def test_duplicate_phrase_uses_lowest_id(self):
        self.assertEqual(gt.encode("<at:Jan.>"), b"\xfd\x02\x02\x11\x01\xfd")

    def test_ambiguous_item_is_an_error(self):
        with self.assertRaisesRegex(gt.TextError, "ambiguous"):
            gt.encode("<item:Twin>")

    def test_zero_byte_ids_as_the_game_writes_them(self):
        """Seen in a real macro file: Fire Crystal (0x1000) is FD 0A 02 10 FF FD and key item 0x0066 is
        FD 15 02 FF 66 FD, because a zero byte would end the text."""
        fire = b"\xfd\x0a\x02\x10\xff\xfd"
        stamp = b"\xfd\x15\x02\xff\x66\xfd"
        self.assertEqual(gt.decode(fire), "<at:0A0210FF|Fire Crystal>")
        self.assertEqual(gt.decode(stamp), "<at:1502FF66|stamp sheet>")
        self.assertEqual(gt.encode("<item:Fire Crystal>"), fire)
        self.assertEqual(gt.encode("<ki:stamp sheet>"), stamp)
        self.assertEqual(gt.encode("<at:0A0210FF>"), fire)
        self.assertEqual(gt.normalize("<at:0A0210FF>"), "<at:0A0210FF|Fire Crystal>")

    def test_unseen_zero_byte_types_are_refused_by_name_but_read(self):
        with self.assertRaisesRegex(gt.TextError, "hasn't been seen"):
            gt.encode("<item:Low Item>")            # 0x0010: type 09 (Windower's scheme, not seen in a file yet)
        with self.assertRaisesRegex(gt.TextError, "hasn't been seen"):
            gt.encode("<ki:Low Key>")               # 0x0200: type 16
        self.assertEqual(gt.decode(b"\xfd\x09\x02\xff\x10\xfd"), "<at:0902FF10|Low Item>")
        self.assertEqual(gt.decode(b"\xfd\x16\x02\x02\xff\xfd"), "<at:160202FF|Low Key>")
        self.assertEqual(gt.encode("<at:0902FF10>"), b"\xfd\x09\x02\xff\x10\xfd")   # by hand is fine

    def test_normalize_makes_spellings_equal(self):
        a = gt.normalize("/p <at:Nice to meet you.>")
        b = gt.normalize("/p <at:02020101>")
        self.assertEqual(a, b)
        self.assertEqual(a, "/p <at:02020101|Nice to meet you.>")

    def test_language_for_display(self):
        atnames.language = "ja"
        try:
            self.assertEqual(gt.decode(b"\xfd\x02\x02\x01\x01\xfd"), "<at:02020101|初めまして。>")
            self.assertEqual(gt.decode(b"\xfd\x02\x02\x01\x02\xfd"), "<at:02020102|Good-bye.>")   # falls back to English
        finally:
            atnames.language = "en"

    def test_names_never_break_the_token(self):
        atnames.use({"phrases": {"en": {"257": "a<b>|c\nd"}}})
        self.assertEqual(gt.decode(b"\xfd\x02\x02\x01\x01\xfd"), "<at:02020101|abcd>")


if __name__ == "__main__":
    unittest.main()
