"""push: data/ -> the game folder. Nothing outside the managed books may change."""
import json
import os
import unittest

from helpers import Workspace, m, read_bytes, run, write_bytes
from macrocodex import gamefile as gf
from macrocodex import gamesync


def load_json(path):
    with open(path) as f:
        return json.load(f)


def save_json(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f)


class Push(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()
        self._procs = gamesync.running_game_processes
        gamesync.running_game_processes = lambda: []
        self.ws.edit_plan(emitSkeletons=False)

    def tearDown(self):
        gamesync.running_game_processes = self._procs
        self.ws.cleanup()

    def push(self, *extra, plan="plan.json"):
        return run("push", "--plan", self.ws.plan_path(plan), "--user-dir", self.ws.user, *extra)

    def test_writes_managed_sets_only(self):
        before = self.ws.snapshot()
        code, text = self.push()
        self.assertEqual(code, 0, text)
        after = self.ws.snapshot()
        changed = sorted(f for f in after if before.get(f) != after[f])
        # Thief 1-9 + Common = book 6 (mcr50..59), Hub 1,2 + 10 = book 23 (mcr220,221,229),
        # Chat 1,2 + 10 = book 24, Emotes 1 + 10 = book 25
        want = {gf.set_filename(6, n) for n in range(1, 11)} \
            | {gf.set_filename(23, n) for n in (1, 2, 10)} \
            | {gf.set_filename(24, n) for n in (1, 2, 10)} \
            | {gf.set_filename(25, n) for n in (1, 10)}
        self.assertEqual(set(changed), want)
        self.assertEqual(before["mcr.sys"], after["mcr.sys"])
        self.assertEqual(before["mcr.ttl"], after["mcr.ttl"])

    def test_content_and_files(self):
        self.push()
        s1 = self.ws.read_slots(6, 1)
        self.assertEqual(s1[2], m("SATA", '/ja "Sneak Attack" <me> <wait 1>', '/ja "Trick Attack" <me> <wait 1>', '/ws "Viper Bite" <t>'))
        self.assertEqual(s1[10], None)                                   # Alt 1 is empty in Set 1
        self.assertEqual(self.ws.read_slots(6, 10)[9], m("Hub", "/macro book 23", "/macro set 1"))
        self.assertEqual(self.ws.read_slots(24, 2)[0], m("Invite", "/pcmd add <t>"))
        self.assertTrue(os.path.exists(os.path.join(self.ws.user, "mcr50.dat")))
        for f in self.ws.dat_files():
            data = read_bytes(os.path.join(self.ws.user, f))
            self.assertEqual(len(data), 7624)
            self.assertTrue(gf.md5_ok(data), f)

    def test_second_push_is_a_no_op(self):
        self.push()
        before = self.ws.snapshot()
        code, text = self.push()
        self.assertEqual(code, 0)
        self.assertIn("already matches", text)
        self.assertEqual(self.ws.snapshot(), before)

    def test_unmanaged_sets_blanked_by_default_plan(self):
        self.ws.write_set(23, 5, {0: m("Mine", "/p mine")})
        self.push()
        self.assertEqual(self.ws.read_slots(23, 5), [None] * 20)

    def test_baseline_keep_leaves_unmanaged_sets(self):
        self.ws.edit_plan(baseline="keep")
        self.ws.write_set(23, 5, {0: m("Mine", "/p mine")})
        mine = self.ws.snapshot()["mcr224.dat"]
        self.push()
        self.assertEqual(self.ws.snapshot()["mcr224.dat"], mine)

    def test_other_books_never_touched(self):
        self.ws.write_set(1, 1, {0: m("Old", "/say old")})
        self.ws.write_set(30, 4, {3: m("Keep", "/wave")})
        before = self.ws.snapshot()
        self.push()
        after = self.ws.snapshot()
        for f in ("mcr.dat", gf.set_filename(30, 4)):
            self.assertEqual(before[f], after[f])
        self.assertEqual(self.ws.read_slots(1, 1)[0], m("Old", "/say old"))

    def test_skeletons_replace_player_content(self):
        self.ws.edit_plan(emitSkeletons=True)
        self.ws.write_set(1, 1, {0: m("Old", "/say old")})
        code, text = self.push()
        self.assertEqual(code, 0, text)
        war = self.ws.read_slots(1, 1)
        self.assertIsNone(war[0])
        self.assertEqual(war[9], m(">Set 2", "/macro set 2"))
        self.assertEqual(self.ws.read_slots(1, 10)[9], m("Hub", "/macro book 23", "/macro set 1"))
        self.assertIn("replaces", text)

    def test_unchanged_slots_keep_their_bytes(self):
        self.push()
        path = os.path.join(self.ws.user, "mcr51.dat")        # Thief set 2
        raw = bytearray(read_bytes(path))
        raw[24 + 380 * 9:24 + 380 * 9 + 4] = b"\x60\x51\xa4\x0d"   # junk in an unrelated slot's prefix? slot 10 is used; use slot 18
        raw[24 + 380 * 18:24 + 380 * 18 + 4] = b"\x60\x51\xa4\x0d"  # Alt 9 of set 2 is empty
        import hashlib
        raw[8:24] = hashlib.md5(bytes(raw[24:])).digest()
        write_bytes(path, bytes(raw))
        data = load_json(os.path.join(self.ws.data, "books", "06-thf.json"))
        data["sets"][1]["ctrl"][0]["lines"] = ['/ws "Cyclone" <t> ']  # one real change in set 2
        save_json(data, os.path.join(self.ws.data, "books", "06-thf.json"))
        code, text = self.push()
        self.assertEqual(code, 0, text)
        new = read_bytes(path)
        self.assertEqual(new[24 + 380 * 18:24 + 380 * 18 + 4], b"\x60\x51\xa4\x0d")   # junk preserved
        self.assertEqual(self.ws.read_slots(6, 2)[0]["lines"], ['/ws "Cyclone" <t> '])

    def test_dry_run_writes_nothing(self):
        before = self.ws.snapshot()
        code, text = self.push("--dry-run")
        self.assertEqual(code, 0)
        self.assertEqual(self.ws.snapshot(), before)
        self.assertFalse(os.path.exists(os.path.join(self.ws.user, gamesync.BACKUP_DIR)))
        self.assertIn("Book  6  THF", text)
        self.assertIn("Set  8  Travel & items", text)

    def test_books_filter(self):
        code, _ = self.push("--books", "6")
        self.assertEqual(code, 0)
        self.assertEqual(set(self.ws.dat_files()), {gf.set_filename(6, n) for n in range(1, 11)})

    def test_books_filter_rejects_unmanaged(self):
        code, text = self.push("--books", "30")
        self.assertEqual(code, 2)
        self.assertIn("not managed", text)

    def test_refuses_on_validation_error(self):
        path = os.path.join(self.ws.data, "books", "06-thf.json")
        book = load_json(path)
        book["sets"][6]["ctrl"][0]["lines"] = ["/equipset 33", "/wait 1", "/ra <t>"]
        save_json(book, path)
        code, text = self.push()
        self.assertEqual(code, 1)
        self.assertIn("V5: book 6 set 7 Ctrl 1 'Pull'", text)
        self.assertEqual(self.ws.dat_files(), [])

    def test_twenty_book_plan(self):
        self.ws.edit_plan("plan-20book.json", emitSkeletons=False)
        code, text = self.push(plan="plan-20book.json")
        self.assertEqual(code, 0, text)
        numbers = [int(f[3:-4] or 0) for f in self.ws.dat_files() if f != "mcr.dat"]
        self.assertEqual(max(numbers), 189)                  # book 19 set 10; never beyond mcr199.dat
        self.assertEqual(self.ws.read_slots(19, 10)[18], m("Chat", "/macro book 19", "/macro set 3"))
        self.assertEqual(self.ws.read_slots(19, 4)[9], m(">Set 3", "/macro set 3"))

    def test_new_job_needs_only_data_and_plan(self):
        nin = {"book": 13, "name": "NIN", "sets": [
            {"set": n, "name": "x",
             "ctrl": [m("Blade", '/ws "Blade: Hi" <t>') if n in (1, 3) else None] + [None] * 8
                     + [m(">Set 2" if n in (1, 3, 4, 5) else ">Set 1", "/macro set 2" if n in (1, 3, 4, 5) else "/macro set 1")],
             "alt": [None] * 9 + [m("Common", "/macro set 10")]}
            for n in (1, 3, 9)]}
        save_json(nin, os.path.join(self.ws.data, "books", "13-nin.json"))
        self.ws.edit_plan(jobBooks={"THF": 6, "NIN": 13}, emitSkeletons=False)
        code, text = self.push()
        self.assertEqual(code, 0, text)
        self.assertEqual(self.ws.read_slots(13, 1)[0], m("Blade", '/ws "Blade: Hi" <t>'))

    def test_book_names_are_opt_in(self):
        before = read_bytes(os.path.join(self.ws.user, "mcr.ttl"))
        self.push()
        self.assertEqual(read_bytes(os.path.join(self.ws.user, "mcr.ttl")), before)
        code, text = self.push("--set-book-names")
        self.assertEqual(code, 0, text)
        names = gf.read_titles(self.ws.user, 40)
        self.assertEqual((names[6], names[23], names[1]), ("THF", "Hub", "Book01"))


class Safety(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()
        self.ws.edit_plan(emitSkeletons=False)
        self._procs = gamesync.running_game_processes
        gamesync.running_game_processes = lambda: []

    def tearDown(self):
        gamesync.running_game_processes = self._procs
        self.ws.cleanup()

    def push(self, *extra):
        return run("push", "--plan", self.ws.plan_path(), "--user-dir", self.ws.user, *extra)

    def test_backup_then_restore(self):
        self.ws.write_set(6, 1, {0: m("Old", "/say old")})
        before = self.ws.snapshot()
        self.assertEqual(self.push()[0], 0)
        backups = gamesync.list_backups(self.ws.user)
        self.assertEqual(len(backups), 1)
        self.assertNotEqual(self.ws.snapshot(), before)
        code, text = run("restore", "--user-dir", self.ws.user, "--latest")
        self.assertEqual(code, 0, text)
        after = self.ws.snapshot()
        self.assertEqual(after, before)                       # files created by the push are gone again
        self.assertEqual(len(gamesync.list_backups(self.ws.user)), 2)   # plus the pre-restore safety copy

    def test_refuses_while_game_runs(self):
        gamesync.running_game_processes = lambda: ["pol.exe"]
        before = self.ws.snapshot()
        code, text = self.push()
        self.assertEqual(code, 2)
        self.assertIn("running", text)
        self.assertEqual(self.ws.snapshot(), before)
        self.assertEqual(self.push("--force")[0], 0)

    def test_refuses_damaged_file(self):
        self.ws.write_set(6, 1, {0: m("Old", "/say old")})
        path = gf.set_path(self.ws.user, 6, 1)
        raw = bytearray(read_bytes(path))
        raw[100] ^= 1
        write_bytes(path, bytes(raw))
        before = self.ws.snapshot()
        code, text = self.push()
        self.assertEqual(code, 2)
        self.assertIn("checksum", text)
        self.assertEqual(self.ws.snapshot(), before)
        self.assertEqual(self.push("--force")[0], 0)

    def test_refuses_wrong_size_file(self):
        write_bytes(gf.set_path(self.ws.user, 6, 1), b"\0" * 100)
        code, text = self.push()
        self.assertEqual(code, 2)
        self.assertIn("7624", text)

    def test_not_a_character_folder(self):
        os.remove(os.path.join(self.ws.user, "mcr.ttl"))
        code, text = self.push()
        self.assertNotEqual(code, 0)
        self.assertIn("mcr.ttl", text)

    def test_atomic_write_leaves_no_temp_and_old_file_on_failure(self):
        path = os.path.join(self.ws.user, "x.dat")
        gamesync.atomic_write(path, b"one")
        self.assertEqual(os.listdir(self.ws.user).count("x.dat.macrocodex-tmp"), 0)
        real = os.replace
        os.replace = lambda *a: (_ for _ in ()).throw(OSError("disk"))
        try:
            with self.assertRaises(OSError):
                gamesync.atomic_write(path, b"two")
        finally:
            os.replace = real
        self.assertEqual(read_bytes(path), b"one")

    def test_game_process_detection(self):
        import tempfile
        with tempfile.TemporaryDirectory() as proc:
            for pid, cmd in (("12", b"Z:\\Program Files\\PlayOnline\\pol.exe\0--x"), ("13", b"/usr/bin/bash\0"), ("abc", b"x")):
                os.makedirs(os.path.join(proc, pid))
                write_bytes(os.path.join(proc, pid, "cmdline"), cmd)
            self.assertEqual(self._procs(proc), ["pol.exe"])

    def test_find_user_dirs(self):
        import tempfile
        with tempfile.TemporaryDirectory() as home:
            d = os.path.join(home, ".var", "app", "net.windower.Lumoria", "data", "prefixes", "prefix-1", "pfx",
                             "drive_c", "Program Files (x86)", "PlayOnline", "SquareEnix", "FINAL FANTASY XI", "USER", "abc123")
            os.makedirs(d)
            write_bytes(os.path.join(d, "mcr.ttl"), b"")
            self.assertEqual(gamesync.find_user_dirs(home), [d])
            self.assertEqual(gamesync.resolve_user_dir(None, env={}, home=home), d)
            with self.assertRaises(gamesync.SyncError):
                gamesync.resolve_user_dir(None, env={}, home=os.path.join(home, "nothing"))


if __name__ == "__main__":
    unittest.main()
