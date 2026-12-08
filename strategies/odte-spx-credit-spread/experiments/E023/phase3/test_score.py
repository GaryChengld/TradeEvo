"""Synthetic tests of the frozen G3 / G4 definitions (revision 2 sections 5-6, final design section 2).

Run: python -B -m unittest test_score
"""
import unittest

import score

DAYS = [f"2026-08-{d:02d}" for d in range(24, 32)] + ["2026-09-01", "2026-09-02"]  # 8 development, 2 reference


def trade(day, pnl, reason="TAKE_PROFIT", fill=1.0, exit_fill=None, hold=60, side="CALL", short=5000.0, time="10:00:00"):
    if exit_fill is None and pnl is not None:
        exit_fill = fill - pnl / 100
    return {"date": day, "side": side, "shortStrike": short, "longStrike": short + 10, "entryTime": time,
            "entryFill": fill, "exitFill": exit_fill, "exitReason": reason, "netPnl": pnl, "holdMinutes": hold,
            "exitTime": "11:00:00"}


class Series(unittest.TestCase):
    def test_no_trade_day_is_zero_and_unresolved_is_never_zero(self):
        s = score.series([trade(DAYS[1], 50.0), trade(DAYS[2], None, "UNRESOLVED")], DAYS)
        self.assertEqual((s[DAYS[0]], s[DAYS[1]], s[DAYS[2]]), (0.0, 50.0, None))

    def test_drawdown_starts_at_zero_and_is_not_computable_with_an_unresolved_day(self):
        self.assertEqual(score.drawdown([-30.0, 10.0, -50.0, 100.0]), 70.0)
        self.assertIsNone(score.drawdown([1.0, None]))


class Overshoot(unittest.TestCase):
    def test_mark_basis_removes_the_exit_slippage(self):
        # mark 2.30 on a 1.00 credit: filled at 2.35, overshoot 0.30 = 30 USD
        d = score.decompose(trade(DAYS[0], -135.0, "STOP_LOSS", 1.0, 2.35), "MARK")
        self.assertAlmostEqual(d["overshoot"], 30.0)
        self.assertAlmostEqual(d["planned"], 100.0)
        self.assertAlmostEqual(d["slippage"], 5.0)
        self.assertAlmostEqual(d["netLoss"], d["planned"] + d["overshoot"] + d["slippage"] + d["commission"])

    def test_debit_basis_compares_the_fill_itself(self):
        d = score.decompose(trade(DAYS[0], -135.0, "STOP_LOSS", 1.0, 2.35), "ADJUSTED_DEBIT")
        self.assertAlmostEqual(d["overshoot"], 35.0)
        self.assertAlmostEqual(d["slippage"], 0.0)
        self.assertAlmostEqual(d["netLoss"], d["planned"] + d["overshoot"] + d["commission"])

    def test_overshoot_is_never_negative(self):
        self.assertEqual(score.decompose(trade(DAYS[0], -100.0, "STOP_LOSS", 1.0, 2.0), "MARK")["overshoot"], 0.0)


class Risk(unittest.TestCase):
    def arm(self, trades, basis="MARK"):
        return score.metrics(trades, DAYS, basis)

    def stops(self, n_stop, n_total, loss=-100.0, hold=60):
        return [trade(DAYS[i % len(DAYS)], loss if i < n_stop else 50.0,
                      "STOP_LOSS" if i < n_stop else "TAKE_PROFIT", hold=hold if i < n_stop else 60)
                for i in range(n_total)]

    def test_ten_percent_limit_is_inclusive(self):
        a = self.arm([trade(DAYS[0], -100.0, "TIME")])
        ok = score.risk(a, self.arm([trade(DAYS[0], -110.0, "TIME")]))
        bad = score.risk(a, self.arm([trade(DAYS[0], -110.01, "TIME")]))
        self.assertEqual(ok["R4"]["result"], "MET")
        self.assertEqual(bad["R4"]["result"], "EXCEEDED")
        self.assertEqual(bad["verdict"], "RISK CONCERN")

    def test_zero_baseline_allows_zero_only(self):
        a = self.arm([trade(DAYS[0], 10.0)])
        self.assertEqual(score.risk(a, self.arm([trade(DAYS[0], 10.0)]))["R4"]["result"], "MET")
        self.assertEqual(score.risk(a, self.arm([trade(DAYS[0], -1.0, "TIME")]))["R4"]["result"], "EXCEEDED")

    def test_stop_rate_boundary_is_exact(self):
        # 2/20 to 3/20 is exactly +5 points; 3/19 is above
        daily = [f"d{i}" for i in range(20)]
        mk = lambda s, n: score.metrics([trade(daily[i], -1.0 if i < s else 1.0, "STOP_LOSS" if i < s else "TIME")
                                         for i in range(n)], daily, "MARK")
        self.assertEqual(score.risk(mk(2, 20), mk(3, 20))["R6"]["result"], "MET")
        self.assertEqual(score.risk(mk(2, 20), mk(3, 19))["R6"]["result"], "EXCEEDED")

    def test_rapid_stop_counts_include_the_boundary_minute(self):
        m = self.arm([trade(DAYS[0], -1.0, "STOP_LOSS", hold=5), trade(DAYS[1], -1.0, "STOP_LOSS", hold=10),
                      trade(DAYS[2], -1.0, "STOP_LOSS", hold=15)])
        self.assertEqual((m["rapid5"], m["rapid10"], m["stops"]), (1, 2, 3))

    def test_no_stops_in_the_candidate(self):
        a = self.arm(self.stops(2, 10))
        r = score.risk(a, self.arm(self.stops(0, 10)))
        self.assertEqual(r["R3"]["result"], "NO STOP EVENTS")

    def test_baseline_without_stops(self):
        r = score.risk(self.arm(self.stops(0, 10)), self.arm(self.stops(2, 10)))
        self.assertEqual(r["R3"]["result"], "NOT COMPARABLE")
        self.assertIn("R3 not comparable", r["verdict"])

    def test_low_event_count_is_annotated(self):
        r = score.risk(self.arm(self.stops(1, 10)), self.arm(self.stops(1, 10)))
        self.assertTrue(r["lowEventCount"])


class Economic(unittest.TestCase):
    def setUp(self):
        self.periods = {"development": DAYS[:8], "reference": DAYS[8:]}

    def evaluate(self, a_pnl, b_pnl, reach=(20, 10, 5), counts=None, cells=None):
        a = [trade(d, p) for d, p in zip(DAYS, a_pnl) if p is not None]
        b = [trade(d, p, short=5005.0) for d, p in zip(DAYS, b_pnl) if p is not None]
        sa, sb = score.series(a, DAYS), score.series(b, DAYS)
        cells = cells or {c: (sa, sb) for c in score.CELLS}
        n_a, n_b = counts or (len(a), len(b))
        return score.economic(cells, DAYS, self.periods, n_a, n_b,
                              {"combined": reach[0], "development": reach[1], "reference": reach[2]})

    def test_advantage_needs_everything(self):
        r = self.evaluate([0.0] * 10, [3.0] * 10, counts=(10, 10))
        self.assertEqual(r["label"], "HISTORICAL ECONOMIC ADVANTAGE")

    def test_material_threshold_is_two_dollars_per_day_inclusive(self):
        self.assertTrue(self.evaluate([0.0] * 10, [2.0] * 10, counts=(10, 10))["E2"]["met"])
        self.assertFalse(self.evaluate([0.0] * 10, [1.99] * 10, counts=(10, 10))["E2"]["met"])

    def test_one_period_negative_is_mixed(self):
        r = self.evaluate([0.0] * 10, [10.0] * 8 + [-1.0, -1.0], counts=(10, 10))
        self.assertFalse(r["E3"]["met"])
        self.assertEqual(r["label"], "MIXED ECONOMIC EVIDENCE")

    def test_not_positive_is_no_advantage(self):
        self.assertEqual(self.evaluate([1.0] * 10, [1.0] * 10, counts=(10, 10))["label"],
                         "NO HISTORICAL ECONOMIC ADVANTAGE")

    def test_concentration(self):
        r = self.evaluate([0.0] * 10, [100.0] + [-5.0] * 9, counts=(10, 10))
        self.assertTrue(r["E1"]["met"])
        self.assertFalse(r["E7"]["met"])

    def test_frequency_bounds_are_ceil_and_floor(self):
        self.assertEqual(self.evaluate([0.0] * 10, [3.0] * 10, counts=(105, 84))["E5"]["range"], [84, 126])
        self.assertFalse(self.evaluate([0.0] * 10, [3.0] * 10, counts=(105, 83))["E5"]["met"])
        self.assertFalse(self.evaluate([0.0] * 10, [3.0] * 10, counts=(105, 127))["E5"]["met"])
        self.assertEqual(self.evaluate([0.0] * 10, [3.0] * 10, counts=(111, 100))["E5"]["range"], [89, 133])

    def test_insufficient_reach_is_marked_independently(self):
        r = self.evaluate([0.0] * 10, [3.0] * 10, reach=(9, 5, 4), counts=(10, 10))
        self.assertFalse(r["E6"]["met"])
        self.assertEqual(r["label"], "INSUFFICIENT REACH")

    def test_unresolved_base_day_is_indeterminate(self):
        a = [trade(d, 0.0) for d in DAYS]
        b = [trade(d, 3.0) for d in DAYS[1:]] + [trade(DAYS[0], None, "UNRESOLVED")]
        pair = (score.series(a, DAYS), score.series(b, DAYS))
        r = score.economic({c: pair for c in score.CELLS}, DAYS, self.periods, 10, 10,
                           {"combined": 20, "development": 10, "reference": 5})
        self.assertEqual(r["label"], "INDETERMINATE")
        self.assertEqual(r["unresolvedDays"][score.BASE], [DAYS[0]])

    def test_pricing_robustness_needs_base_and_three_cells(self):
        good = (score.series([], DAYS), score.series([trade(d, 3.0) for d in DAYS], DAYS))
        bad = (good[1], good[0])
        cells = dict(zip(score.CELLS, [good, good, bad, bad]))
        self.assertFalse(self.evaluate([0.0] * 10, [3.0] * 10, cells=cells, counts=(10, 10))["E4"]["met"])
        cells = dict(zip(score.CELLS, [bad, good, good, good]))
        self.assertFalse(self.evaluate([0.0] * 10, [3.0] * 10, cells=cells, counts=(10, 10))["E4"]["met"])


class Reselection(unittest.TestCase):
    def test_classes(self):
        t = trade(DAYS[0], 1.0)
        self.assertEqual(score.classify(None, None), "NO_TRADE_BOTH")
        self.assertEqual(score.classify(t, None), "REMOVED")
        self.assertEqual(score.classify(None, t), "NEW")
        self.assertEqual(score.classify(t, dict(t)), "UNCHANGED")
        self.assertEqual(score.classify(t, dict(t, shortStrike=5005.0)), "SAME_SIDE_STRIKE_ONLY")
        self.assertEqual(score.classify(t, dict(t, entryTime="10:05:00")), "SAME_SIDE_TIME_CHANGED")
        self.assertEqual(score.classify(t, dict(t, side="PUT")), "OPPOSITE_SIDE")


if __name__ == "__main__":
    unittest.main()
