"""Check the market freeze gate and exact archived-label accounting."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from market_context.analysis import POLICY
from run_mr013_options import SIDES, SPREADS, exact_join, run, state_tables

DAY = "2026-04-01"
ENTRY = 36010


def cells():
    event = {"reason": "profit_target", "net_pnl_dollars": 25, "mae_dollars": 17, "hold_minutes": 30,
             "exit_second": 37810, "assessable": True, "ambiguous": False}
    return [{"date": DAY, "entry_second": ENTRY, "side": side, "spread": spread, "spot": 1000,
             "short": 995, "long": 990, "candidate_id": f"{side}/{spread}", "policy": POLICY, "policy_key": "D",
             "clocks": {"0": {"class": "stable_robust", "baseline": {"status": "favorable", "event": event.copy()},
                              "conservative": {"status": "favorable", "event": event.copy()}}}}
            for side in SIDES for spread in SPREADS]


POINTS = [{"entry": ENTRY, "market": {"spx": 1000}}]


class OpeningLabelTests(unittest.TestCase):
    def test_market_gate_precedes_option_manifest(self):
        with patch("run_mr013_options.frozen_market", side_effect=ValueError("missing receipt")), \
                patch("run_mr013_options.read_bytes") as option_files:
            with self.assertRaisesRegex(ValueError, "missing receipt"):
                run()
            option_files.assert_not_called()

    def test_exact_label_identity_no_fuzzy_clock_or_missing_cells(self):
        archive = cells()
        self.assertEqual(len(exact_join(DAY, POINTS, archive)), 6)
        for field, invalid in (("entry_second", 36000), ("date", "2026-04-02"), ("spot", 1001), ("spread", "unknown")):
            wrong = deepcopy(archive)
            wrong[0][field] = invalid
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "provenance"):
                exact_join(DAY, POINTS, wrong)
        with self.assertRaisesRegex(ValueError, "universe"):
            exact_join(DAY, POINTS, archive[1:])
        with self.assertRaisesRegex(ValueError, "provenance"):
            exact_join(DAY, POINTS, archive + archive[:1])

    def test_baseline_favorable_and_joint_robust_denominators(self):
        archive = cells()
        archive[0]["clocks"]["0"]["class"] = "baseline_only_uncertain"
        archive[0]["clocks"]["0"]["conservative"] = {"status": "unassessable", "event": None}
        joined = exact_join(DAY, POINTS, archive)
        metric = joined[(ENTRY, *[archive[0][k] for k in ("side", "spread")])]["outcomes"]
        self.assertIsNone(metric["robust"])
        self.assertEqual(metric["baseline"]["target"], 1)
        self.assertEqual(metric["baseline"]["holding_minutes"], 30)
        self.assertIsNone(metric["conservative"]["pnl"])
        tables = list(state_tables(dict(r, core=False, states=["complete_all"]) for r in joined.values()))
        unpaired = next(r for r in tables if r["side"] == archive[0]["side"] and r["spread"] == archive[0]["spread"]
                        and r["pricing"] == "baseline")
        self.assertEqual((unpaired["scheduled_cells"], unpaired["classified"], unpaired["valid_exits"],
                          unpaired["paired"], unpaired["robust_rate"]), (1, 1, 1, 0, None))
        self.assertEqual(unpaired["favorable"], {"n": 1, "rate": 1})


if __name__ == "__main__":
    unittest.main()
