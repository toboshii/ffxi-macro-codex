import unittest

from helpers import ROOT  # noqa: F401  (puts src/ on the path)
from macrocodex import gametext as gt


class Tokens(unittest.TestCase):
    def test_ascii_and_game_placeholders_pass_through(self):
        s = '/ja "Sneak Attack" <me> <wait 1>'
        self.assertEqual(gt.decode(s.encode()), s)
        self.assertEqual(gt.encode(s), s.encode())

    def test_every_byte_round_trips(self):
        for b in range(1, 256):
            raw = bytes([0x41, b, 0x42])
            self.assertEqual(gt.encode(gt.decode(raw)), raw, hex(b))

    def test_auto_translate_and_icon(self):
        raw = b"/p \xfd\x02\x02\x0a\x13\xfd go \xef\x1f"
        text = gt.decode(raw)
        self.assertEqual(text, "/p <at:02020A13> go <ico:1F>")
        self.assertEqual(gt.encode(text), raw)
        self.assertEqual(gt.encoded_len(text), len(raw))

    def test_at_code_with_newline_like_bytes_survives(self):
        raw = b"\xfd\x02\x0a\x0d\x7f\xfd"          # LF and CR inside the code (Macro Editor mangles these)
        self.assertEqual(gt.decode(raw), "<at:020A0D7F>")
        self.assertEqual(gt.encode(gt.decode(raw)), raw)

    def test_stops_at_first_nul(self):
        self.assertEqual(gt.decode(b"Mount\0nt\0"), "Mount")

    def test_double_byte_is_two_tokens(self):
        self.assertEqual(gt.decode(b"\x81\x9a"), "<b:81><b:9A>")

    def test_stray_fd_is_a_byte(self):
        self.assertEqual(gt.decode(b"a\xfdb"), "a<b:FD>b")

    def test_rejects_bad_input(self):
        for bad in ("<at:12>", "<ico:ZZ>", "café", "tab\there", "<b:1>"):
            with self.assertRaises(gt.TextError, msg=bad):
                gt.encode(bad)
        self.assertFalse(gt.is_valid("é"))
        self.assertTrue(gt.is_valid("<b:E9>"))


if __name__ == "__main__":
    unittest.main()
