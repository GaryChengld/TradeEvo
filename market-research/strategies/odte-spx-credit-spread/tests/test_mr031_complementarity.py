"""Focused MR031 tests for coverage, missingness and archive stage boundaries."""
import sys
import unittest
from itertools import product
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from complementarity_books import window_reason
from complementarity_causal import CLOCKS, all_known, any_known, make_membership, pairs
from complementarity_coverage import capture_options, precision_limits, progression, quality_limit
from complementarity_market import paired_state, windows_coverage
from complementarity_source import CAUSAL_CODE
from multi_horizon_paths import windows
from pattern_discovery.stats import BlockSummary, holm


def feature(loc, d, t=36010):
    return {"day": "2026-04-01", "entry": t, "nominal": t - 10, "segment": 0, "core": True,
            "ranges": {"15": 8, "30": 15}, "spot": 6000, "opening": {}, "location": loc,
            "vix_level": None, "dynamics": {"PUT": {"displacement_30": d}, "CALL": {"displacement_30": d}}}


def row(l, d, y):
    return {"L": l, "D": d, "U": any_known((l, d)), "I": all_known((l, d)), "label": {"slr": y}}


class MR031Coverage(unittest.TestCase):
    def test_thresholds_and_reference_exclusions(self):
        self.assertEqual(make_membership(feature(.25, 10), "PUT")["category"], "BOTH")
        self.assertEqual(make_membership(feature(.75, 10), "CALL")["category"], "BOTH")
        self.assertEqual(make_membership(feature(.2, 9.99), "CALL")["category"], "NEITHER")
        self.assertEqual(make_membership(feature(.85, -1), "CALL")["category"], "L_ONLY")
        self.assertEqual(make_membership(feature(.85, None), "CALL")["category"], "UNKNOWN")
        self.assertEqual(make_membership(feature(None, 10), "CALL")["category"], "UNKNOWN")
        self.assertTrue(make_membership(feature(None, 10), "CALL")["U"])
        self.assertFalse(make_membership(feature(None, -1), "CALL")["I"])

    def test_available_clock(self):
        self.assertEqual((len(CLOCKS), CLOCKS[0], CLOCKS[-1]), (24, 36010, 42910))
        self.assertTrue(all(t % 300 == 10 for t in CLOCKS))

    def test_paired_bound_constraints(self):
        values = (None, True, False)
        for l, d, y in product(values, repeat=3):
            captures = capture_options([row(l, d, y)])
            self.assertNotIn((True, False), captures)
            if y is False:
                self.assertEqual(captures, [(False, False)])
        self.assertEqual(capture_options([row(False, True, True), row(None, False, True)]),
                         [(False, True), (True, True)])
        self.assertEqual(capture_options([row(False, True, True), row(False, False, None)]), [(False, True)])
        self.assertEqual(capture_options([row(True, False, True), row(True, True, True)]), [(True, True)])

    def test_quality_bounds(self):
        group = [row(True, False, True), row(False, True, False)]
        self.assertEqual(quality_limit([group]), [-.5, -.5])
        self.assertEqual(quality_limit([[row(True, False, None)]]), [0., 0.])
        self.assertEqual(precision_limits([row(None, False, True)], "L"), (1., 1.))
        self.assertEqual(precision_limits([row(None, False, False)], "L"), (0., 0.))
        self.assertEqual(quality_limit([[row(False, True, True)]]), [None, None])

    def test_exact_window_and_shared_clock(self):
        r = [make_membership(feature(.9, d, t), "CALL") for t, d in zip(CLOCKS, (None, 10, 10, -1))]
        for i, x in enumerate(r):
            x["label"] = {"complete": i != 1, "slr": None if i == 1 else True}
        obs = list(windows(r))
        self.assertEqual([(x["start"], x["marks"], x["stable"]) for x in obs], [(36010, 1, False), (36610, 2, False)])
        links = list(windows_coverage(obs, {(x["day"], x["entry"], x["side"]): x for x in r}))
        self.assertEqual(links[1]["coverage"]["U"]["count"], 2)
        self.assertEqual(links[1]["coverage"]["I"]["first"], 36610)
        self.assertEqual(paired_state(None, True), "unknown")
        self.assertEqual(paired_state(True, False), "put_only")

    def test_matching_determinism_and_calipers(self):
        base = [feature(.4, 10), feature(.8, -1, 36310), feature(.8, -1, 36610)]
        rows = [make_membership(f, "CALL") for f in base]
        links, _ = pairs(rows)
        chosen = [p for p in links if p["comparison"] == "CALL/D_ONLY/L_ONLY"]
        self.assertEqual([p["reference"] for p in chosen], [36310])
        rows[1]["ranges"] = {"15": 14, "30": 15}
        self.assertEqual([p["reference"] for p in pairs(rows)[0] if p["comparison"] == "CALL/D_ONLY/L_ONLY"], [36610])

    def test_equal_date_and_complete_two_member_family(self):
        dates = ["2026-04-01", "2026-04-02"]
        summary = BlockSummary(dates).evaluate({dates[0]: [1., 1., 1.], dates[1]: [0.]})
        self.assertEqual(summary["mean"], .5)
        family = [{"p": .02}, {"p": 1.}]
        holm(family, "p")
        self.assertEqual([x["holm_p"] for x in family], [.04, 1.])

    def test_tail_boundary_and_quality_floor(self):
        effect = {"coverage": {"mean": .05, "ci_low": .01, "holm_p": .01},
                  "quality": {"mean": -.05}, "quality_bounds": [-.05, .2],
                  "tail_rate": {"mean": .05}, "periods": {0: {"gain": .01}, 1: {"gain": .02}}}
        def summary(p95, marks):
            return {"slr": marks, "adverse": {h: {"p95": p95} for h in ("60", "120")}}
        _, gates = progression(effect, {"D_ONLY": {"supported": 50, "precision_date": {"sessions": 30}},
                                        "U": summary(20, 110), "L": summary(15, 100)})
        self.assertTrue(all(gates[g] for g in ("G01", "G02", "G03", "G04", "G06")))
        self.assertFalse(gates["G05"])

    def test_missed_reason_precedence(self):
        r = {"entry": 36610, "L": True, "history_support": True}
        self.assertEqual(window_reason(r, None, 36010, "L"), "construction_failure")
        self.assertEqual(window_reason(r, True, 36010, "L"), "earlier_cap_consumption")
        self.assertEqual(window_reason(r, True, 36910, "L"), "admission_selection_failure")
        r["history_support"] = False
        self.assertEqual(window_reason(r, None, 36010, "L"), "causal_support_failure")

    def test_stage_boundaries(self):
        from complementarity_market import load_market
        from complementarity_correspondence import run

        with patch("complementarity_market.freeze", side_effect=ValueError("unfrozen")) as guard, \
                patch("complementarity_market.rows") as tape:
            with self.assertRaisesRegex(ValueError, "unfrozen"):
                load_market()
            guard.assert_called_once_with("causal", CAUSAL_CODE)
            tape.assert_not_called()
        with patch("complementarity_correspondence.freeze", side_effect=ValueError("unfrozen")), \
                patch("complementarity_correspondence.archived_positions") as archive:
            with self.assertRaisesRegex(ValueError, "unfrozen"):
                run()
            archive.assert_not_called()


if __name__ == "__main__":
    unittest.main()
