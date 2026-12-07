"""Synthetic tests of m021-consistency-check.py (no real data). Run from scripts/: python -B -m unittest test_m021_consistency_check"""
import importlib.util
import unittest
from fractions import Fraction as F
from pathlib import Path

here = Path(__file__).parent
spec = importlib.util.spec_from_file_location("cc", here / "m021-consistency-check.py")
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)
tspec = importlib.util.spec_from_file_location("t021", here / "test_m021_rapid_loss.py")
t021 = importlib.util.module_from_spec(tspec)
tspec.loader.exec_module(t021)
trade, R = t021.trade, t021.R


class Consistency(unittest.TestCase):
    def test_version_metrics_rates_and_denominators(self):
        ts = [trade(hold=5), trade(date="2026-05-05", hold=10), trade(date="2026-05-06", reason="TAKE_PROFIT", exit_fill=0.2, hold=40)]
        v, ov = cc.ver_metrics(R, ["a"] * 4, ts)
        self.assertEqual((v["trades"], v["stops"], v["rapid5"], v["rapid10"], v["rapid6to10Only"]), (3, 2, 1, 2, 1))
        self.assertAlmostEqual(v["stopRate"], 2 / 3)
        self.assertAlmostEqual(v["overshootPerStop"], 20.0)
        self.assertAlmostEqual(v["overshootPerTrade"], 40 / 3)
        self.assertAlmostEqual(v["overshootPerValidDay"], 10.0)
        self.assertEqual(ov, F(40))

    def test_paired_difference_is_not_the_new_trades_own_net(self):
        a = trade(reason="TAKE_PROFIT", exit_fill=0.2)          # original: take profit, net +50
        b = trade(entry="10:30:00")                            # replacement: stop, net -95
        row = cc.pair_row(a, b, R, R)
        self.assertAlmostEqual(row["v25"]["netPnl"], -95.0)
        self.assertAlmostEqual(row["pairedNetDifference"], -145.0)
        self.assertEqual(row["entryDelayMinutes"], 20)
        self.assertAlmostEqual(row["pairedOvershootDifference"], 20.0)

    def test_pair_with_a_missing_side(self):
        row = cc.pair_row(trade(), None, R, R)
        self.assertIsNone(row["v25"])
        self.assertAlmostEqual(row["pairedNetDifference"], 95.0)
        self.assertNotIn("entryDelayMinutes", row)

    def test_group_rows_separate_total_from_unit_risk(self):
        ts = [trade(add=-600.0), trade(date="2026-05-05", add=-700.0, reason="TAKE_PROFIT", exit_fill=0.2),
              trade(date="2026-05-06", add=-100.0)]
        g = cc.group_rows(ts, cc.m.strength_group, R, ["a"] * 3)
        self.assertEqual((g["(500,1000]"]["trades"], g["(500,1000]"]["stops"]), (2, 1))
        self.assertAlmostEqual(g["(500,1000]"]["overshootPerStop"], 20.0)
        self.assertAlmostEqual(g["(500,1000]"]["overshootPerTrade"], 10.0)


if __name__ == "__main__":
    unittest.main()
