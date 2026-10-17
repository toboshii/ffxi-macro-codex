"""validate passes on shipped data, and each V-rule fails on crafted bad input."""
import unittest

from helpers import PLAN20, clone, resolved, run_validate


def M(title, *lines, **extra):
    return dict({"title": title, "lines": list(lines)}, **extra)


class ShippedData(unittest.TestCase):
    def test_40_book_passes(self):
        codex, out, common, errs = resolved()
        self.assertEqual(errs, [])
        errors, warnings = run_validate(out, common, codex["plan"])
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])  # the Food placeholder is filled in (Squid Sushi)

    def test_20_book_passes(self):
        codex, out, common, errs = resolved(PLAN20)
        errors, _ = run_validate(out, common, codex["plan"])
        self.assertEqual(errs + errors, [])


class Rules(unittest.TestCase):
    """Each test breaks one thing in a valid resolved model and expects that rule."""

    def setUp(self):
        self.codex, out, self.common, _ = resolved()
        self.out = clone(out)
        self.thf = self.out[6]["sets"]

    def errors(self):
        return run_validate(self.out, self.common, self.codex["plan"])[0]

    def assertRule(self, rule, where=None):
        errs = self.errors()
        hits = [e for e in errs if e.startswith(rule + ":")]
        self.assertTrue(hits, f"expected a {rule} error, got {errs}")
        if where:
            self.assertTrue(any(where in e for e in hits), f"{where!r} not in {hits}")

    def set_slot(self, set_no, row, idx, macro, sets=None):
        (sets or self.thf)[set_no][row][idx] = macro

    def put(self, *lines, set_no=7, row="ctrl", idx=4, title="X"):
        self.set_slot(set_no, row, idx, M(title, *lines))

    # V1
    def test_v1_short_row(self):
        self.thf[7]["ctrl"].pop()
        self.assertRule("V1", "book 6 set 7")

    def test_v1_long_row(self):
        self.thf[7]["alt"].append(None)
        self.assertRule("V1")

    # V2
    def test_v2_title_too_long(self):
        self.put("/wave", title="HateCall9")
        self.assertRule("V2", "Ctrl 5")

    def test_v2_title_empty(self):
        self.put("/wave", title="")
        self.assertRule("V2")

    def test_v2_title_unicode(self):
        self.put("/wave", title="\u2603Set 2")          # no game code for a snowman
        self.assertRule("V2")
        self.put("/wave", title="\u2192Set 2")         # an arrow the game has: 2 + 5 bytes
        self.assertEqual(self.errors(), [])
        self.put("/wave", title="\u30a2\u30a4\u30b5\u30c4\u30a2")  # five katakana = 10 bytes
        self.assertRule("V2")

    # V3
    def test_v3_no_lines(self):
        self.put()
        self.assertRule("V3")

    def test_v3_seven_lines(self):
        self.put(*["/wave"] * 7)
        self.assertRule("V3")

    # V4
    def test_v4_no_slash(self):
        self.put("wave")
        self.assertRule("V4")

    def test_v4_too_long(self):
        self.put("/p " + "x" * 58)
        self.assertRule("V4")

    def test_v4_non_ascii(self):
        self.put("/p caf\u00e9")                         # the game has e-acute (row 0x85)
        self.assertEqual(self.errors(), [])
        self.put("/p \u2603")
        self.assertRule("V4", "no code in the game")

    # V5
    def test_v5_bare_wait(self):
        self.put('/ja "Sneak Attack" <me>', "/wait 1", '/ja "Trick Attack" <me>')
        self.assertRule("V5", "book 6 set 7 Ctrl 5")

    def test_v5_bare_wait_any_case(self):
        self.put('/ja "A" <me>', "/WAIT 2")
        self.assertRule("V5")

    # V6
    def test_v6_wait_not_last(self):
        self.put('/ja "Sneak Attack" <me> <wait 1> extra')
        self.assertRule("V6")

    def test_v6_two_waits(self):
        self.put('/ja "Sneak Attack" <me> <wait 1> <wait 2>')
        self.assertRule("V6")

    def test_v6_decimal_wait(self):
        self.put('/ja "Sneak Attack" <me> <wait 1.5>')
        self.assertRule("V6")

    def test_v6_zero_wait(self):
        self.put('/ja "Sneak Attack" <me> <wait 0>')
        self.assertRule("V6")

    def test_v6_wait_without_space(self):
        self.put('/ja "Sneak Attack" <me><wait 1>')
        self.assertRule("V6")

    def test_v6_good_wait_ok(self):
        self.put('/ja "Sneak Attack" <me> <wait 12>')
        self.assertEqual(self.errors(), [])

    # V7
    def test_v7_unbalanced_quotes(self):
        self.put('/ja "Sneak Attack <me>')
        self.assertRule("V7")

    # V8
    def test_v8_book_not_in_plan(self):
        self.put("/macro book 30", "/macro set 1")
        self.assertRule("V8", "/macro book 30")

    def test_v8_set_out_of_range(self):
        self.put("/macro set 11")
        self.assertRule("V8")

    def test_v8_set_zero(self):
        self.put("/macro set 0")
        self.assertRule("V8")

    # V9
    def test_v9_equipset_range(self):
        self.put("/equipset 101")
        self.assertRule("V9")

    def test_v9_equipset_zero(self):
        self.put("/equipset 0")
        self.assertRule("V9")

    def test_v9_equipset_when_unsupported(self):
        self.codex["plan"]["equipsetsSupported"] = False
        self.assertRule("V9", "equipsetsSupported")

    # V10
    def test_v10_common_differs(self):
        self.out[24]["sets"][10]["ctrl"][0] = M("brb", "/p brb!!")
        self.assertRule("V10", "book 24 set 10")

    def test_v10_common_missing(self):
        del self.out[25]["sets"][10]
        self.assertRule("V10", "book 25")

    # V11
    def test_v11_library_ctrl_differs(self):
        self.set_slot(4, "ctrl", 0, M("Exent", '/ws "Exenterator" <t>'))
        self.assertRule("V11", "Set 4 Ctrl 1")

    def test_v11_library_alt5_differs(self):
        self.set_slot(5, "alt", 4, M("TP", "/equipset 32"))
        self.assertRule("V11", "Set 5 Alt 5")

    def test_v11_alt1_to_4_may_differ(self):
        self.set_slot(5, "alt", 0, M("Other", "/wave"))
        self.assertEqual(self.errors(), [])

    def test_v11_set1_not_copy_of_set3(self):
        self.set_slot(1, "alt", 0, M("Berserk", '/ja "Berserk" <me>'))
        self.assertRule("V11", "Set 1 Alt 1 differs from Set 3")

    # V12
    def test_v12_ctrl10_not_nav(self):
        self.set_slot(7, "ctrl", 9, M("Wave", "/wave"))
        self.assertRule("V12", "book 6 set 7: Ctrl 10")

    def test_v12_combat_ctrl10_wrong_target(self):
        for n in (1, 3, 4, 5):  # keep V11 quiet so only V12 fires
            self.set_slot(n, "ctrl", 9, M(">Set 1", "/macro set 1"))
        self.assertRule("V12", "book 6 set 1")

    def test_v12_alt10_missing(self):
        self.set_slot(2, "alt", 9, None)
        self.assertRule("V12", "book 6 set 2: Alt 10")

    # V13
    def test_v13_placeholder_is_warning_not_error(self):
        self.set_slot(9, "ctrl", 0, M("Ody", '/item "ITEM" <me>', placeholder="Pick an item"))
        errors, warnings = run_validate(self.out, self.common, self.codex["plan"])
        self.assertEqual(errors, [])
        self.assertTrue(any("Pick an item" in w and "set 9 Ctrl 1" in w for w in warnings))

    # game-file limits
    def test_braces_are_fine_in_game_text(self):
        self.put("/p {Name}")
        self.assertEqual(self.errors(), [])

    def test_tokens_count_as_bytes(self):
        self.put("/p " + "<at:02020A13>" * 9)           # 3 + 6 x 9 = 57 bytes
        self.assertEqual(self.errors(), [])
        self.put("/p " + "<at:02020A13>" * 10)          # 63 bytes
        self.assertRule("V4")
        self.put("/p <at:12>")                         # not hex and not a known phrase
        self.assertRule("V4")
        self.put("/p " + "\u30a2" * 28)                 # 56 bytes: Japanese costs 2 each
        self.assertEqual(self.errors(), [])
        self.put("/p " + "\u30a2" * 29)                 # 61
        self.assertRule("V4")


if __name__ == "__main__":
    unittest.main()
