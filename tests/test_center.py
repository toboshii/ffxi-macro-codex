"""The center layout (data/center): its own rules, and no effect on classic."""
import copy
import os
import unittest

from helpers import DATA
from macrocodex.load import load
from macrocodex.transform import apply_plan, resolved_shared
from macrocodex.validate import validate

CENTER = os.path.join(DATA, "center", "plan.json")
CENTER20 = os.path.join(DATA, "center", "plan-20book.json")


def placed(plan=CENTER):
    codex = load(plan)
    out, common, errs = apply_plan(codex)
    return codex, out, common, errs


def check(codex, out, common):
    return validate(out, common, codex["plan"], shared=resolved_shared(codex))


class CenterLayout(unittest.TestCase):
    def setUp(self):
        self.codex, self.out, self.common, errs = placed()
        self.assertEqual(errs, [])

    def errors(self):
        return check(self.codex, self.out, self.common)[0]

    def test_validates(self):
        errors, warnings = check(self.codex, self.out, self.common)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_only_job_books(self):
        self.assertEqual(sorted(self.out), list(range(1, 23)))  # no Hub/Chat/Emotes books
        for ob in self.out.values():
            self.assertEqual(ob["kinds"] - {"job", "skeleton"}, set())
            self.assertEqual(ob["sets"][9]["_origin"], "Social")
            self.assertEqual(ob["sets"][10]["_origin"], "Common")
        lines = [l for ob in self.out.values() for s in ob["sets"].values() for r in ("ctrl", "alt")
                 for m in s[r] if m for l in m["lines"]]
        self.assertFalse([l for l in lines if l.startswith("/macro book")])  # never leaves the job book

    def test_slot_10_targets_and_alt_1_travels(self):
        for b, ob in self.out.items():
            for n, s in ob["sets"].items():
                self.assertEqual(s["ctrl"][9]["lines"], ["/target <bt>"], (b, n))
                self.assertEqual(s["alt"][9]["lines"], ["/assist <stpt>"], (b, n))
                self.assertEqual(s["alt"][0]["lines"], ["/macro set 1" if n == 8 else "/macro set 8"], (b, n))

    def test_most_used_in_the_middle(self):
        s1 = self.out[6]["sets"][1]
        self.assertTrue(s1["ctrl"][4]["lines"][0].startswith("/ws "))      # main weapon skill on Ctrl 5
        self.assertEqual(s1["ctrl"][5]["title"], "SATA")
        self.assertEqual(s1["alt"][4]["title"], "Berserk")

    def test_skeleton_books(self):
        war = self.out[1]["sets"]
        self.assertEqual(sorted(war), list(range(1, 11)))
        self.assertEqual([m["title"] for m in war[3]["ctrl"] + war[3]["alt"] if m], ["Battle", "Travel", "Assist"])

    def test_twenty_books_place_dnc_and_sch(self):
        codex, out, common, errs = placed(CENTER20)
        self.assertEqual(errs + check(codex, out, common)[0], [])
        self.assertEqual(sorted(out), list(range(1, 21)))
        self.assertEqual(out[20]["names"], ["SCH"])

    # crafted bad input: each center rule must fire

    def test_v10_social_must_match(self):
        self.out[6]["sets"][9]["ctrl"][4] = {"title": "Poke", "lines": ["/poke"]}
        self.assertTrue(any(e.startswith("V10: book 6 set 9") and "Social" in e for e in self.errors()))

    def test_v11_set_1_copies_set_5(self):
        self.out[6]["sets"][1]["alt"][1] = {"title": "Tool", "lines": ["/ja \"Warcry\" <me>"]}
        self.assertIn("V11: book 6: Set 1 Alt 2 differs from Set 5 Alt 2 (Set 1 must be a copy of Set 5)", self.errors())

    def test_v11_libraries_share_all_but_sub_slots(self):
        sets = self.out[6]["sets"]
        sets[6]["alt"][2] = {"title": "Tool", "lines": ["/ja \"Warcry\" <me>"]}  # Alt 3: a sub-job slot, allowed
        self.assertEqual(self.errors(), [])
        sets[6]["ctrl"][4] = {"title": "Gust", "lines": ["/ws \"Gust Slash\" <t>"]}
        self.assertIn("V11: book 6: Set 6 Ctrl 5 differs from Set 5 Ctrl 5", self.errors())

    def test_v12_fixed_slots(self):
        sets = self.out[6]["sets"]
        sets[4]["ctrl"][9] = None
        sets[8]["alt"][0] = copy.deepcopy(sets[4]["alt"][0])  # Travel where Home belongs
        errors = self.errors()
        self.assertIn("V12: book 6 set 4: Ctrl 10 must be 'Battle' -> /target <bt>", errors)
        self.assertIn("V12: book 6 set 8: Alt 1 must be 'Home' -> /macro set 1", errors)

    def test_v12_travel_must_reach_set_8(self):
        shared = resolved_shared(self.codex)
        shared[10]["alt"][0] = {"title": "Travel", "lines": ["/macro set 7"]}
        errors, _ = validate(self.out, shared[10], self.codex["plan"], shared=shared)
        self.assertIn("V12: Common Alt 1 must be the Travel jump -> /macro set 8", errors)


if __name__ == "__main__":
    unittest.main()
