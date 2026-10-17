"""Binary codec: layout, MD5, header, byte-exact round trips."""
import hashlib
import os
import tempfile
import unittest

from helpers import ROOT  # noqa: F401
from macrocodex import gamefile as gf

SAMPLES = os.path.join(os.path.dirname(ROOT), "MacroEditor", "example-files")


def m(title, *lines):
    return {"title": title, "lines": list(lines)}


class Numbering(unittest.TestCase):
    def test_file_names(self):
        self.assertEqual(gf.set_filename(1, 1), "mcr.dat")
        self.assertEqual(gf.set_filename(1, 2), "mcr1.dat")
        self.assertEqual(gf.set_filename(6, 1), "mcr50.dat")
        self.assertEqual(gf.set_filename(20, 10), "mcr199.dat")
        self.assertEqual(gf.set_filename(40, 10), "mcr399.dat")

    def test_ttl_files(self):
        self.assertTrue(gf.ttl_path("/u", 20).endswith("mcr.ttl"))
        self.assertTrue(gf.ttl_path("/u", 21).endswith("mcr_2.ttl"))


class Records(unittest.TestCase):
    def test_layout(self):
        rec = gf.record_from_macro(m("Viper", '/ws "Viper Bite" <t>', "/p go"))
        self.assertEqual(len(rec), 380)
        self.assertEqual(rec[:4], bytes(4))
        self.assertEqual(rec[4:4 + 20], b'/ws "Viper Bite" <t>')
        self.assertEqual(rec[4 + 61:4 + 61 + 5], b"/p go")
        self.assertEqual(rec[370:375], b"Viper")
        self.assertEqual(rec[375:], bytes(5))
        self.assertEqual(gf.macro_from_record(rec), m("Viper", '/ws "Viper Bite" <t>', "/p go"))

    def test_empty_and_limits(self):
        self.assertIsNone(gf.macro_from_record(bytes(380)))
        self.assertEqual(gf.record_from_macro(None), bytes(380))
        gf.record_from_macro(m("12345678", "/" + "x" * 59))  # exactly 60 bytes, 8-byte title
        with self.assertRaises(gf.GameFileError):
            gf.record_from_macro(m("t", "/" + "x" * 60))
        with self.assertRaises(gf.GameFileError):
            gf.record_from_macro(m("123456789", "/p"))
        with self.assertRaises(gf.GameFileError):
            gf.record_from_macro(m("t", *["/p"] * 7))

    def test_at_phrase_counts_six_bytes(self):
        gf.record_from_macro(m("t", "/p " + "<at:02020A13>" * 9))      # 3 + 54 = 57
        with self.assertRaises(gf.GameFileError):
            gf.record_from_macro(m("t", "/p " + "<at:02020A13>" * 10))  # 63

    def test_stale_bytes_after_nul_ignored(self):
        rec = bytearray(gf.record_from_macro(m("Mount", "/heal")))
        rec[376:378] = b"nt"                      # what the game leaves behind, after the NUL
        rec[4 + 6:4 + 9] = b"xyz"
        self.assertEqual(gf.macro_from_record(bytes(rec)), m("Mount", "/heal"))


class Sets(unittest.TestCase):
    def make(self, **named):
        slots = [None] * 20
        for k, v in named.items():
            slots[int(k[1:])] = v
        return gf.blank_set().with_slots(slots)

    def test_round_trip_and_md5(self):
        s = self.make(s0=m("A", "/a"), s10=m("B", "/b"))
        data = s.to_bytes()
        self.assertEqual(len(data), 7624)
        self.assertEqual(data[:8], gf.NEW_DAT_HEADER)
        self.assertEqual(data[8:24], hashlib.md5(data[24:]).digest())
        back = gf.parse_set(data)
        self.assertTrue(back.md5_valid)
        self.assertEqual(back.rows(), ([m("A", "/a")] + [None] * 9, [m("B", "/b")] + [None] * 9))
        self.assertEqual(back.to_bytes(), data)

    def test_unchanged_slots_keep_their_bytes_and_header(self):
        s = self.make(s0=m("A", "/a"))
        odd = bytearray(s.to_bytes())
        odd[:8] = b"\x01\0\0\0\xd0\x6b\x53\x04"      # header from a real file
        odd[24 + 380 * 5:24 + 380 * 5 + 4] = b"\x60\x51\xa4\x0d"   # junk prefix on an empty slot
        odd[8:24] = hashlib.md5(bytes(odd[24:])).digest()
        old = gf.parse_set(bytes(odd))
        new = old.with_slots([m("A", "/a"), None, None, None, None, None] + [None] * 14)
        self.assertEqual(new.to_bytes(), bytes(odd))                # nothing changed: identical bytes
        changed = old.with_slots([m("A", "/changed")] + [None] * 19)
        self.assertEqual(changed.header, bytes(odd[:8]))
        self.assertEqual(changed.records[5], old.records[5])        # untouched slot, junk and all
        self.assertNotEqual(changed.records[0], old.records[0])
        self.assertTrue(gf.md5_ok(changed.to_bytes()))

    def test_bad_files(self):
        with self.assertRaises(gf.GameFileError):
            gf.parse_set(b"\0" * 100)
        data = bytearray(self.make().to_bytes())
        data[100] ^= 1
        self.assertFalse(gf.parse_set(bytes(data)).md5_valid)

    def test_missing_file_is_empty(self):
        with tempfile.TemporaryDirectory() as d:
            s = gf.read_set(d, 3, 4)
            self.assertFalse(s.exists)
            self.assertEqual(s.slots, [None] * 20)


class Titles(unittest.TestCase):
    def ttl(self, names, header=b"\x01\0\0\0\xd0\x6b\x53\x04"):
        body = b"".join(n.encode().ljust(16, b"\0") for n in names)
        return header + hashlib.md5(body).digest() + body

    def test_read_and_update_keeps_the_rest(self):
        with tempfile.TemporaryDirectory() as d:
            raw = self.ttl(["Book%02d" % i for i in range(1, 21)])
            with open(os.path.join(d, "mcr.ttl"), "wb") as f:
                f.write(raw)
            self.assertEqual(gf.read_titles(d, 20)[6], "Book06")
            path, data = gf.build_titles(d, 6, {6: "THF"})
            self.assertEqual(data[:8], raw[:8])
            self.assertTrue(gf.md5_ok(data))
            self.assertEqual(data[24 + 16 * 5:24 + 16 * 6], b"THF".ljust(16, b"\0"))
            self.assertEqual(data[24 + 16 * 6:], raw[24 + 16 * 6:])
            self.assertIsNone(gf.build_titles(d, 25, {25: "X"}))     # no mcr_2.ttl: never invent one
            with self.assertRaises(gf.GameFileError):
                gf.build_titles(d, 6, {6: "x" * 16})


@unittest.skipUnless(os.path.isdir(SAMPLES), "Macro Editor example files not present")
class RealSamples(unittest.TestCase):
    def test_every_sample_parses_and_round_trips(self):
        for name in sorted(os.listdir(SAMPLES)):
            if not name.endswith(".dat"):
                continue
            data = open(os.path.join(SAMPLES, name), "rb").read()
            s = gf.parse_set(data)
            self.assertTrue(s.md5_valid, name)
            self.assertEqual(s.to_bytes(), data, name)
            # decoding then re-applying the same slots must not change a byte
            self.assertEqual(s.with_slots(s.slots).to_bytes(), data, name)

    def test_stale_bytes_do_not_leak_into_titles(self):
        s = gf.parse_set(open(os.path.join(SAMPLES, "nmcr.dat"), "rb").read())
        titles = [x["title"] for x in s.slots if x]
        self.assertTrue(titles)
        self.assertNotIn("Mountnt", titles)
        self.assertNotIn("Restr", titles)

    def test_ttl_names(self):
        names = gf.read_titles(SAMPLES, 40)
        self.assertEqual(len(names), 40)
        self.assertEqual(names[1], "Warrior")


if __name__ == "__main__":
    unittest.main()
