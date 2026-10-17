"""DAT readers, on synthetic game files so no install is needed (a real-install test runs if
FFXI_GAME_DIR is set), plus the names cache and the `gamedata` command."""
import json
import os
import shutil
import struct
import tempfile
import unittest

from helpers import ROOT, run  # noqa: F401
from macrocodex import atnames, gamedata as gd


# --- builders for fake game files ------------------------------------------------------------

def dmsg(flip, tocsize, esize, count, body):
    body = bytes(b ^ 0xFF for b in body) if flip else body
    head = struct.pack("<8sHHIIIIIIIII", b"d_msg", 1, flip, 3, 3, 64 + len(body), 64, tocsize, esize,
                       len(body) - tocsize, count, 1)
    return head.ljust(64, b"\0") + body


def toc_file(names, flip=1):
    toc, strings = b"", b""
    for name in names:
        raw = b"\0" * 40 + name + b"\0"
        toc += struct.pack("<II", len(strings), len(raw))
        strings += raw
    return dmsg(flip, len(toc), 0, len(names), toc + strings)


def record_file(rows, flip=0):
    """rows: lists of bytes (text fields) or ints (number fields)."""
    esize = 4 + 8 * 7 + 7 * 96
    body = b""
    for fields in rows:
        rec = bytearray(esize)
        struct.pack_into("<I", rec, 0, len(fields))
        for k, f in enumerate(fields):
            off = 4 + 8 * len(fields) + 96 * k
            struct.pack_into("<II", rec, 4 + 8 * k, off, 1 if isinstance(f, int) else 0)
            if isinstance(f, int):
                struct.pack_into("<I", rec, off, f)
            else:
                rec[off + 28:off + 28 + len(f) + 1] = f + b"\0"
        body += bytes(rec)
    return dmsg(flip, 0, esize, len(rows), body)


_UNROTATE = bytes(((b << 5) | (b >> 3)) & 0xFF for b in range(256))


def item_file(items):
    out = b""
    for ident, name in items:
        rec = bytearray(gd.ITEM_RECORD)
        struct.pack_into("<I", rec, 0, ident)
        c, p = 2, 0x20
        struct.pack_into("<II", rec, p, c, 4 + 8 * c)
        struct.pack_into("<II", rec, p + 4, 4 + 8 * c, 0)
        struct.pack_into("<II", rec, p + 12, 4 + 8 * c + 96, 0)
        rec[p + 4 + 8 * c + 28:p + 4 + 8 * c + 28 + len(name) + 1] = name + b"\0"
        out += bytes(rec.translate(_UNROTATE))
    return out


def at_file(lang, groups):
    """groups: [(group, header, completion, [(msg, text), ...])]"""
    out = b""
    two = lang in ("ja", "fr")
    for g, header, completion, entries in groups:
        out += bytes([2, gd.LANGS[lang], g, 0]) + header.ljust(32, b"\0") + completion.ljust(32, b"\0")
        out += struct.pack("<II", len(entries), 0)
        for msg, text in entries:
            out += bytes([2, gd.LANGS[lang], g, msg, len(text) + 1]) + text + b"\0"
            if two:
                out += bytes([1]) + b"\0"
    return out


def make_install(root, tweak=None):
    """A tiny install with every file build() reads. Returns {name: path}."""
    ids = []
    for lang in gd.LANGS:
        ids += list(gd.DMSG[lang].values()) + [gd.AT_FILES[lang]] + list(gd.ITEM_FILES.get(lang, ()))
    ids = sorted(set(ids))
    vt = bytearray(60000)
    ft = bytearray(120000)
    paths = {}
    for n, fid in enumerate(ids):
        vt[fid] = 1
        d, f = 1 + n // 100, n % 100
        struct.pack_into("<H", ft, 2 * fid, d << 7 | f)
        paths[fid] = os.path.join(root, "ROM", str(d), f"{f}.DAT")
    with open(os.path.join(root, "VTABLE.DAT"), "wb") as fh:
        fh.write(vt)
    with open(os.path.join(root, "FTABLE.DAT"), "wb") as fh:
        fh.write(ft)

    def put(fid, data):
        os.makedirs(os.path.dirname(paths[fid]), exist_ok=True)
        with open(paths[fid], "wb") as fh:
            fh.write(data)

    for lang in gd.LANGS:
        ja = lang == "ja"
        jobs = [b"", b"Warrior".decode() and (b"\x90\x84" if ja else b"Warrior"), b"Monk"]
        put(gd.DMSG[lang]["jobs"], toc_file(jobs))
        put(gd.DMSG[lang]["areas"], toc_file([b"unknown", b"Phanauet Channel"]))
        put(gd.DMSG[lang]["abilities"], record_file([[b"."], [b"Combo"], [b"Shoulder Tackle"]]))
        put(gd.DMSG[lang]["spells"], record_file([[b"(NULL)"], [b"Cure"], [b"Cure II"]]))
        if "keyitems" in gd.DMSG[lang]:
            name_at = gd.KEY_ITEM_NAME_FIELD[lang]
            rows = []
            for ident, name in ((1, b"Zeruhn report"), (7, b"Rhinostery ring"), (5, b"Dup"), (5, b"Dup again")):
                row = [ident, b"x", b"y", b"z", b"w", b"v", b"u"] if lang == "en" else [ident, b"x", b"y"]
                row[name_at] = name
                rows.append(row)
            put(gd.DMSG[lang]["keyitems"], record_file(rows, flip=1))
        greet = {"en": b"Greetings", "ja": b"\x83A\x83C\x83T\x83c", "de": b"Begruessung", "fr": b"Salutations"}[lang]
        put(gd.AT_FILES[lang], at_file(lang, [
            (1, "【Greet】".encode("cp932"), greet, [(1, b"Nice to meet you." if lang != "ja" else b"\x8f\x89\x82\xdf\x82\xdc\x82\xb5\x82\xc4\x81B"),
                                                            (2, b" "), (3, b"Jan.")]),
            (0x10, "【Jobs】".encode("cp932"), b"Jobs", [(1, b"@J2"), (2, b"@A1"), (3, b"@Y2"), (4, b"@C1"), (5, b"@C9")]),
        ]))
        for k, fid in enumerate(gd.ITEM_FILES.get(lang, ())):
            items = [(0x1010, b"Potion")] if k == 0 else [(0x2020 + k, b"Gil" if k == 1 else b"."), (0x3030 + k, b"Twin")] if k < 3 else []
            put(fid, item_file(items) if items else b"")
    if tweak:
        tweak(paths, put)
    return paths


class Reader(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="gd-")
        self.paths = make_install(self.dir)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_resolve_with_rom_n_tables(self):
        inst = gd.Install(self.dir)
        self.assertEqual(inst.resolve(gd.AT_FILES["en"]), os.path.relpath(self.paths[gd.AT_FILES["en"]], self.dir).replace(os.sep, "/"))
        self.assertIsNone(inst.resolve(12))
        os.makedirs(os.path.join(self.dir, "ROM3"))
        vt = bytearray(60000)
        vt[100] = 3
        ft = bytearray(120000)
        struct.pack_into("<H", ft, 200, 7 << 7 | 9)
        for name, data in (("VTABLE3.DAT", vt), ("FTABLE3.DAT", ft)):
            with open(os.path.join(self.dir, "ROM3", name), "wb") as fh:
                fh.write(data)
        self.assertEqual(gd.Install(self.dir).resolve(100), "ROM3/7/9.DAT")

    def test_find_install(self):
        self.assertEqual(gd.find_install(explicit=self.dir), self.dir)
        user = os.path.join(self.dir, "USER", "abc")
        os.makedirs(user)
        self.assertEqual(gd.find_install(user_dir=user, env={}), self.dir)
        with self.assertRaises(gd.GameDataError):
            gd.find_install(explicit=os.path.join(self.dir, "nope"))
        with self.assertRaises(gd.GameDataError):
            gd.find_install(env={})

    def test_dmsg_toc_and_flip(self):
        for flip in (0, 1):
            kind, rows = gd.parse_dmsg(toc_file([b"", b"Warrior", b"Black Mage"], flip=flip))
            self.assertEqual((kind, rows), ("toc", [b"", b"Warrior", b"Black Mage"]))
        self.assertEqual(gd.names_list(toc_file([b"None", b"Monk"])), ["None", "Monk"])

    def test_dmsg_records(self):
        kind, rows = gd.parse_dmsg(record_file([[b"Cure", 5], [b"Cure II", 6]]))
        self.assertEqual((kind, rows), ("records", [[b"Cure", 5], [b"Cure II", 6]]))
        self.assertEqual(gd.names_list(record_file([[b"."], [b"Combo"]])), [".", "Combo"])

    def test_dmsg_guards(self):
        good = toc_file([b"a"])
        with self.assertRaises(gd.GameDataError):
            gd.parse_dmsg(good + b"\0")                         # size field no longer matches
        with self.assertRaises(gd.GameDataError):
            gd.parse_dmsg(b"nope" * 20)

    def test_key_items_keyed_by_id_not_position(self):
        rows = [[9, b"", b"", b"", b"Nine", b"", b""], [2, b"", b"", b"", b"Two", b"", b""],
                [2, b"", b"", b"", b"Two again", b"", b""], [0, b"", b"", b"", b"in-text name", b"", b""]]
        out = gd.key_items(record_file(rows), "en")
        self.assertEqual(out, {9: "Nine", 2: "Two again"})
        jp = gd.key_items(record_file([[3, b"\x83A\x83C", b"d"]]), "ja")
        self.assertEqual(jp, {3: "アイ"})

    def test_items(self):
        data = item_file([(0x1010, b"Potion"), (0xFFFF, b"Gil"), (7, b"."), (8, b"dummy"), (9, b"\x83A")])
        self.assertEqual(gd.parse_items(data), {0x1010: "Potion", 0xFFFF: "Gil", 9: "ア"})
        with self.assertRaises(gd.GameDataError):
            gd.parse_items(data + b"\0")

    def test_at_file_layout_and_markers(self):
        en = at_file("en", [(1, b"\x81yGreet\x81z", b"Greetings", [(1, b"Hi"), (2, b" ")]), (2, b"\x81yJobs\x81z", b"", [(1, b"@J2")])])
        rows = gd.parse_at(en, "en")
        self.assertEqual([(i, t, h) for i, t, h in rows],
                         [(0x100, b"Greetings", True), (0x101, b"Hi\0", False), (0x102, b" \0", False),
                          (0x200, b"\x81yJobs\x81z", True), (0x201, b"@J2\0", False)])
        out = gd.phrases(en, "en", lambda kind, i: {"jobs": ["", "Warrior", "Monk"]}[kind][i])
        self.assertEqual(out, {0x100: "Greetings", 0x101: "Hi", 0x200: "Jobs", 0x201: "Monk"})   # blank skipped, brackets stripped
        fr = at_file("fr", [(1, b"h", b"c", [(1, b"Salut")])])
        self.assertEqual(gd.phrases(fr, "fr", None), {0x100: "c", 0x101: "Salut"})
        with self.assertRaises(gd.GameDataError):
            gd.parse_at(en + b"junk", "en")

    def test_japanese_text(self):
        self.assertEqual(gd.dat_text(b"\x83A\x83C\x85\xc8\0junk"), "アイé")
        self.assertEqual(gd.dat_text(b"a\xf0\x40b"), "a@b")             # unmapped lead byte dropped


class Build(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="gd-")
        self.paths = make_install(self.dir)
        self.names = os.path.join(self.dir, "names.json")
        self._env = os.environ.get("MACROCODEX_NAMES")
        os.environ["MACROCODEX_NAMES"] = self.names
        atnames.reset()

    def tearDown(self):
        atnames.reset()
        if self._env is None:
            os.environ.pop("MACROCODEX_NAMES", None)
        else:
            os.environ["MACROCODEX_NAMES"] = self._env
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_build_all_languages(self):
        c = gd.build(self.dir)
        self.assertEqual(set(c["phrases"]), {"en", "ja", "de", "fr"})
        en = c["phrases"]["en"]
        self.assertEqual(en["257"], "Nice to meet you.")
        self.assertEqual(en["256"], "Greetings")
        self.assertEqual(en["4097"], "Monk")                       # @J2
        self.assertEqual(en["4098"], "Phanauet Channel")           # @A1
        self.assertEqual(en["4099"], "Shoulder Tackle")            # @Y2
        self.assertEqual(en["4100"], "Cure")                       # @C1
        self.assertNotIn("4101", en)                               # @C9 resolves to nothing
        self.assertNotIn("258", en)                                # blank
        self.assertEqual(c["phrases"]["ja"]["257"], "初めまして。")
        self.assertEqual(c["phrases"]["ja"]["256"], "アイサツ")
        self.assertEqual(c["items"]["en"]["4112"], "Potion")
        self.assertNotIn("8226", c["items"]["en"])                 # "." is junk
        self.assertEqual(c["items"]["en"]["8225"], "Gil")
        self.assertEqual(c["keyitems"]["en"], {"1": "Zeruhn report", "7": "Rhinostery ring", "5": "Dup again"})
        self.assertEqual(set(c["items"]), {"en", "ja"})
        self.assertGreater(len(c["source"]["files"]), 30)

    def test_names_flow_into_text(self):
        from macrocodex import gametext
        with open(self.names, "w", encoding="utf-8") as f:
            json.dump(gd.build(self.dir), f, ensure_ascii=False)
        self.assertTrue(atnames.available())
        self.assertEqual(gametext.decode(b"\xfd\x02\x02\x01\x01\xfd"), "<at:02020101|Nice to meet you.>")
        self.assertEqual(gametext.encode("<at:Nice to meet you.>"), b"\xfd\x02\x02\x01\x01\xfd")
        self.assertEqual(gametext.encode("<item:Potion>"), b"\xfd\x07\x02\x10\x10\xfd")

    def test_stale_detection(self):
        c = gd.build(self.dir)
        self.assertEqual(gd.stale(c, self.dir), [])
        path = self.paths[gd.AT_FILES["en"]]
        with open(path, "ab") as f:
            f.write(b"x")
        self.assertEqual(len(gd.stale(c, self.dir)), 1)
        os.remove(self.paths[gd.DMSG["en"]["jobs"]])
        self.assertEqual(len(gd.stale(c, self.dir)), 2)

    def test_command(self):
        code, text = run("gamedata", "--check", "--game-dir", self.dir)
        self.assertEqual(code, 1)
        self.assertIn("no names file", text)
        code, text = run("gamedata", "--game-dir", self.dir)
        self.assertEqual(code, 0, text)
        self.assertIn("not committed", text)
        self.assertEqual(run("gamedata", "--check", "--game-dir", self.dir)[0], 0)
        with open(self.paths[gd.AT_FILES["en"]], "ab") as f:
            f.write(b"x")
        code, text = run("gamedata", "--check", "--game-dir", self.dir)
        self.assertEqual(code, 1)
        self.assertIn("out of date", text)
        code, text = run("gamedata", "--game-dir", os.path.join(self.dir, "nowhere"))
        self.assertEqual(code, 2)


class Cache(unittest.TestCase):
    def tearDown(self):
        atnames.reset()

    def test_missing_cache_means_no_names(self):
        old = os.environ.get("MACROCODEX_NAMES")
        os.environ["MACROCODEX_NAMES"] = os.path.join(tempfile.gettempdir(), "does-not-exist.json")
        atnames.reset()
        try:
            self.assertFalse(atnames.available())
            self.assertIsNone(atnames.name(2, 257))
            self.assertEqual(atnames.find("phrases", "x"), [])
        finally:
            atnames.reset()
            if old is None:
                os.environ.pop("MACROCODEX_NAMES", None)
            else:
                os.environ["MACROCODEX_NAMES"] = old

    def test_lookup_helpers(self):
        atnames.use({"phrases": {"en": {"257": "Hi <there>|you", "300": "Hi"}, "ja": {"257": "やあ"}}})
        self.assertEqual(atnames.name("phrases", 257), "Hi thereyou")
        self.assertEqual(atnames.name("phrases", 999), None)
        self.assertIsNone(atnames.resolve(0x55, 1, 1))
        self.assertEqual(atnames.find("phrases", "やあ"), [257])
        self.assertEqual(atnames.find("phrases", "Hi"), [300])


@unittest.skipUnless(os.environ.get("FFXI_GAME_DIR"), "set FFXI_GAME_DIR to the FINAL FANTASY XI folder to run this")
class RealInstall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = gd.build(os.environ["FFXI_GAME_DIR"])

    def test_counts(self):
        c = self.cache
        self.assertEqual(len(c["phrases"]["en"]), 2579)
        self.assertEqual(len(c["phrases"]["ja"]), 2579)
        self.assertGreater(len(c["items"]["en"]), 23500)
        self.assertGreater(len(c["items"]["ja"]), 23500)
        self.assertGreater(len(c["keyitems"]["en"]), 3200)

    def test_spot_names(self):
        c = self.cache
        self.assertEqual(c["phrases"]["en"]["257"], "Nice to meet you.")
        self.assertEqual(c["phrases"]["ja"]["257"], "初めまして。")
        self.assertEqual(c["phrases"]["en"]["4097"], "Thief")                # @J6
        self.assertEqual(c["phrases"]["en"]["6913"], "Protect")               # @C
        self.assertEqual(c["items"]["en"]["4096"], "Fire Crystal")
        self.assertEqual(c["items"]["ja"]["1356"], "呪われた鎖帷子")   # the 9BE7 kanji
        self.assertEqual(c["keyitems"]["en"]["3142"], "Fu’s bead")


if __name__ == "__main__":
    unittest.main()
