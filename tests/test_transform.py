"""Wait migration, no-equipset mode, and the 20-book remap."""
import contextlib
import io
import json
import os
import tempfile
import unittest

from helpers import PLAN20, resolved, run_validate
from macrocodex.cli import main
from macrocodex.transform import migrate_wait_lines, strip_equipsets


class MigrateWaits(unittest.TestCase):
    def test_acceptance_example(self):
        lines, stuck = migrate_wait_lines(['/ja "A" <me>', "/wait 1", '/ja "B" <me>'])
        self.assertEqual(lines, ['/ja "A" <me> <wait 1>', '/ja "B" <me>'])
        self.assertEqual(stuck, 0)

    def test_rounds_up(self):
        self.assertEqual(migrate_wait_lines(["/a", "/wait 1.2", "/b"])[0], ["/a <wait 2>", "/b"])

    def test_adds_to_existing_wait(self):
        self.assertEqual(migrate_wait_lines(["/a <wait 1>", "/wait 2", "/b"])[0], ["/a <wait 3>", "/b"])

    def test_consecutive_waits_add(self):
        self.assertEqual(migrate_wait_lines(["/a", "/wait 1", "/wait 2"])[0], ["/a <wait 3>"])

    def test_leading_wait_is_kept_and_reported(self):
        self.assertEqual(migrate_wait_lines(["/wait 2", "/a"]), (["/wait 2", "/a"], 1))

    def test_cli_rewrites_file(self):
        book = {"book": 6, "name": "THF", "sets": [{"set": 7, "ctrl": [
            {"title": "TH tag", "lines": ["/equipset 33", "/wait 1", "/ra <t>", "/wait 4", "/equipset 31"]}
        ] + [None] * 9, "alt": [None] * 10}]}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(book, f)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["migrate-waits", f.name]), 0)
            with open(f.name) as g:
                lines = json.load(g)["sets"][0]["ctrl"][0]["lines"]
            self.assertEqual(lines, ["/equipset 33 <wait 1>", "/ra <t> <wait 4>", "/equipset 31"])
        finally:
            os.remove(f.name)


class NoEquipsets(unittest.TestCase):
    def test_single_line_becomes_empty(self):
        self.assertIsNone(strip_equipsets({"title": "TP", "lines": ["/equipset 31"]}))

    def test_multi_line_keeps_the_rest(self):
        m = strip_equipsets({"title": "TH tag", "lines": ["/equipset 33 <wait 1>", "/ra <t> <wait 4>", "/equipset 31"]})
        self.assertEqual(m["lines"], ["/ra <t>"])

    def test_plan_flag(self):
        codex, out, common, errs = resolved()
        codex["plan"]["equipsetsSupported"] = False
        from macrocodex.transform import apply_plan
        out, common, errs = apply_plan(codex)
        thf = out[6]["sets"]
        self.assertIsNone(thf[1]["alt"][4])                      # TP gear slot emptied
        self.assertEqual([m for m in thf[6]["ctrl"] if m], [thf[6]["ctrl"][9]])  # gear page: nav only
        self.assertEqual(thf[7]["ctrl"][6]["lines"], ["/ra <t>"])          # TH tag without gear swaps
        errors, _ = run_validate(out, common, codex["plan"])
        self.assertEqual(errs + errors, [])


class TwentyBook(unittest.TestCase):
    def setUp(self):
        self.codex, self.out, self.common, errs = resolved(PLAN20)
        self.assertEqual(errs, [])

    def test_shared_book_layout(self):
        b19 = self.out[19]["sets"]
        self.assertEqual(sorted(b19), [1, 2, 3, 4, 5, 10])
        self.assertEqual(b19[1]["_origin"], "Hub set 1")
        self.assertEqual(b19[3]["_origin"], "Chat set 1")
        self.assertEqual(b19[5]["_origin"], "Emotes set 1")
        self.assertNotIn(23, self.out)
        self.assertTrue(all(b <= 20 for b in self.out))

    def test_common_jumps(self):
        c = self.common
        self.assertEqual(c["ctrl"][9]["lines"], ["/macro book 19", "/macro set 1"])
        self.assertEqual(c["alt"][8]["lines"], ["/macro book 19", "/macro set 3"])   # Chat
        self.assertEqual(c["alt"][7]["lines"], ["/macro book 19", "/macro set 5"])   # Emotes
        self.assertEqual(c["alt"][9]["lines"], ["/macro set 1"])
        for ob in self.out.values():
            self.assertEqual({k: v for k, v in ob["sets"][10].items() if not k.startswith("_")}, c)

    def test_hub_jumps_follow_job_map(self):
        hub1, hub2 = self.out[19]["sets"][1], self.out[19]["sets"][2]
        self.assertEqual(hub1["ctrl"][5]["lines"], ["/macro book 6", "/macro set 1"])   # THF
        self.assertEqual(hub1["alt"][8]["lines"], ["/macro book 20", "/macro set 1"])   # DNC moved
        self.assertEqual(hub2["ctrl"][:3], [None, None, None])                          # SCH/GEO/RUN unplaced

    def test_section_internal_nav_shifts(self):
        chat = self.out[19]["sets"][3]
        self.assertEqual(chat["ctrl"][9], {"title": ">Set 4", "lines": ["/macro set 4"]})
        self.assertEqual(chat["alt"][9], {"title": "Common", "lines": ["/macro set 10"]})

    def test_validation_passes(self):
        errors, _ = run_validate(self.out, self.common, self.codex["plan"])
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
