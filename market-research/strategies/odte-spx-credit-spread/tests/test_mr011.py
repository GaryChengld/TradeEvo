"""Regression tests for MR011 archive-only diagnostics."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from context_signals.market import START
from day_selection.context import contrast, episodes, features
from day_selection.frequency import empirical, outcomes, samples
from day_selection.ledger import classify, partitions, timing_rows, timing_stats
from phase1.data import BAR, clock, label
from signal_experiments.metrics import Blocks


def grid():
    return {t: {"at": t + 10, "candle": {"spx": 6000, "open": 6000, "high": 6002,
                                        "low": 5999, "vwap": 6001},
                "indicator_label_et": label(t), "indicator_available_et": label(t + 10),
                "add": t, "vix": 20, "tick": 10}
            for t in range(clock("09:35"), clock("10:30"), BAR)}


def ledger(admits, unresolved, net=0):
    return {"trades": admits, "unresolved": unresolved, "assessed_trades": admits - unresolved, "assessed_pnl": net,
            "day_pnl": net if not unresolved else None, "pnl_floor": net - 400 * unresolved, "pnl_ceiling": net + 100 * unresolved}


class DaySelectionTests(unittest.TestCase):
    def test_exact_scheduled_partition_and_unresolved_bounds(self):
        self.assertEqual(classify(ledger(0, 0), ledger(0, 0)), "neither")
        self.assertEqual(classify(ledger(1, 0), ledger(0, 0)), "b_only")
        self.assertEqual(classify(ledger(0, 0), ledger(1, 0)), "e04_only")
        self.assertEqual(classify(ledger(1, 0), ledger(1, 0)), "shared")
        self.assertEqual(classify(ledger(0, 0), ledger(2, 1)), "unresolved")
        from day_selection.ledger import BOOKS, KEYS
        day = "2026-04-21"
        idx = {(b, *key, day): ledger(0, 0) for b in BOOKS for key in KEYS}
        idx["B", "d10w10", "baseline", 1, day] = ledger(1, 1)
        idx["E04", "d10w10", "baseline", 1, day] = ledger(1, 0, 120)
        r = next(r for r in partitions([day], idx)
                 if (r["spread"], r["pricing"], r["cap"]) == ("d10w10", "baseline", 1))
        self.assertIsNone(r["delta"])
        self.assertEqual((r["known_delta"], r["lower"], r["upper"]), (120, 20, 520))

    def test_cutoff_is_exact_and_later_observations_do_not_change_features(self):
        source = grid()
        a = features(source, "2026-04-21", START, {})
        self.assertEqual(a["last_grid_nominal"], START - BAR)
        self.assertEqual(a["observed_or_bars"], 5)
        self.assertEqual(a["add_level"], START - BAR)
        altered = deepcopy(source)
        altered[START]["candle"]["spx"] = 5000
        altered[START]["add"] = -2500
        self.assertEqual(a, features(altered, "2026-04-21", START, {}))
        self.assertEqual(features(source, "2026-04-21", START + 10, {})["complete_or"], 1)

    def test_unknown_holds_episode_latch_without_continuity(self):
        states = [(True, False), (None, None), (True, True), (False, False), (True, True)]
        points = [{"entry": START + 10 + i * BAR, "signals": {"B": b, "E04": e}}
                  for i, (b, e) in enumerate(states)]
        result, label_ = episodes(points)
        self.assertEqual([r["known_count"] for r in result], [2, 1])
        self.assertEqual((label_["formation"], result[0]["delay_min"]), ("initial_episode_later", 10))
        self.assertFalse(result[0]["continuous_to_e04"])
        points[2]["signals"]["E04"] = False
        self.assertEqual(episodes(points)[1]["formation"], "later_episode")

    def test_frequency_draw_support_no_replacement_and_chronological_risk(self):
        b = [{"day": f"2026-04-{i:02d}", "entry": START + 10} for i in range(1, 29)]
        reference = b[:20]
        selected, _ = samples(b, reference, "R1", 100)
        self.assertTrue((selected.sum(axis=1) == 20).all())
        self.assertTrue(np.array_equal(selected, samples(b, reference, "R1", 100)[0]))
        empty, support = samples(b, [dict(r, entry=START + 3600) for r in reference], "R3", 100)
        self.assertIsNone(empty)
        self.assertTrue(any(s["available"] == 0 and s["required"] == 20 for s in support))
        one = np.array([[True, False, True, True], [False, True, True, False]])
        out = outcomes(np.array([-2., 10., -4., 9.]), one)
        self.assertEqual(list(out["pnl"]), [3., 6.])
        self.assertEqual(list(out["drawdown"]), [6., 4.])
        self.assertEqual(list(out["losing_streak"]), [2, 1])
        self.assertEqual(empirical(np.array([1., 3., np.inf]), 3.)["observed_midrank"], .5)

    def test_group_block_bootstrap_is_repeatable_with_known_effect(self):
        dates = [f"2026-04-{i:02d}" for i in range(1, 27)]
        a, b = [(d, 4) for d in dates[::2]], [(d, 2) for d in dates[1::2]]
        out = contrast(a, b, Blocks(dates))
        self.assertEqual(out, contrast(a, b, Blocks(dates)))
        self.assertEqual((out["delta"], out["ci_low"], out["ci_high"]), (2, 2, 2))

    def test_timing_summary_aggregates_the_lowercase_ledger_fields(self):
        day = "2026-04-21"
        row = {"day": day, "spread": "d10w10", "pricing": "baseline", "class": "later"}
        for arm, payout in (("b", 10), ("e04", 25)):
            row[f"{arm}_outcome"] = dict(net_pnl_dollars=payout, mae_dollars=10, mfe_dollars=50, hold_minutes=30)
            for field in ("entry", "spot", "short", "long", "distance", "credit", "liquidation_minutes"):
                row[f"{arm}_{field}"] = 10
        result = next(r for r in timing_stats([row], Blocks([day])) if r["spread"] == "d10w10" and
                      r["pricing"] == "baseline" and r["class"] == "later" and r["measure"] == "pnl")
        self.assertEqual((result["dates"], result["paired_sum"], result["mean"]), (1, 15, 15))

    def test_same_entry_cannot_have_different_policy_d_outcomes(self):
        day = "2026-04-21"
        p = {"day": day, "group": "shared", "cap": 1, "spread": "d10w10", "pricing": "baseline"}
        b = {"entry": START + 10, "candidate_id": "a", "credit_points": 1.5, "spot": 6000,
             "short": 6010, "long": 6020, "outcome": {"net_pnl_dollars": 10}}
        trades = {("B", "d10w10", "baseline", 1, day): [b],
                  ("E04", "d10w10", "baseline", 1, day): [dict(b, outcome={"net_pnl_dollars": 20})]}
        with self.assertRaisesRegex(ValueError, "different values"):
            list(timing_rows([p], trades, {}, {}))


if __name__ == "__main__":
    unittest.main()
