"""MR010 temporal, replay, support, and deterministic-market regression tests."""

from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from context_signals.market import START, flags, matched, point, schedule
from context_signals.replay import match_control
from context_signals.reporting import day_metrics
from phase1.data import BAR, clock, label
from run_mr009 import tape
from run_mr010 import run
from signal_experiments.engine import Quote, simulate
from signal_experiments.metrics import Blocks


def grid():
    return {t: {"candle": {"spx": 6000 - (t - START) / BAR, "open": 6000 - (t - START) / BAR,
                           "high": 6000.5 - (t - START) / BAR, "low": 5999.5 - (t - START) / BAR,
                           "vwap": 6001}, "at": t + 10, "indicator_label_et": label(t),
                "indicator_available_et": label(t + 10), "vix": 20 - (t - START) / BAR / 10,
                "add": -250 + (t - START) / BAR, "tick": 100}
            for t in range(clock("09:35"), clock("10:15") + 1, BAR)}


class MarketContextTests(TestCase):
    def test_frozen_direction_conditions_distinguish_level_change_and_neutral(self):
        f = flags(True, -1, +3, -.5)
        self.assertTrue(f["E02"] and f["E04"] and f["E05"] and f["E03"])
        self.assertFalse(f["E01"] or f["X03"])
        self.assertTrue(flags(False, -1, -1, .3)["E01"])
        self.assertTrue(flags(False, 1, 0, .1)["X03"])
        self.assertFalse(flags(True, -1, 0, 0)["E02"])
        self.assertIsNone(flags(None, -1, 0, None)["E04"])
        self.assertIsNone(flags(False, -1, None, -.1)["E04"])

    def test_prefix_invariance_exact_availability_and_contiguous_history(self):
        g = grid()
        d = point(g, START)
        self.assertLess(d["add"], 0)
        self.assertTrue(d["signals"]["E02"])
        late = deepcopy(g)
        late[START + BAR].update(add=-4500, vix=85)
        late[START + BAR]["candle"].update(spx=9000, high=9000)
        self.assertEqual(d, point(late, START))
        late[START]["indicator_available_et"] = label(START + 11)
        self.assertIsNone(point(late, START)["signals"]["E02"])
        g[START - 2 * BAR]["add"] = None
        self.assertIsNone(point(g, START)["signals"]["E01"])
        self.assertIsNone(point(g, START)["signals"]["E04"])

    def test_missing_state_cannot_rearm_and_raw_signals_are_kept(self):
        start = START + 10
        points = [{"entry": start + i * BAR, "signals": {"E02": val}}
                  for i, val in enumerate((True, None, True, False, True, True))]
        self.assertEqual([s.due for s in schedule(points, "E02", episode=True)], [start, start + 4 * BAR])
        self.assertEqual(len(schedule(points, "E02", episode=False)), 4)

    def test_option_runner_requires_committed_freeze_before_any_option_access(self):
        with patch("run_mr010.frozen_market", side_effect=ValueError("no receipt")), patch("run_mr010.parent_data") as opened:
            with self.assertRaisesRegex(ValueError, "no receipt"):
                run()
            opened.assert_not_called()

    def test_missing_exit_locks_book_and_resolved_exit_blocks_same_mark(self):
        from signal_experiments.engine import Order
        start = START + 10
        ticks = [start + i * BAR for i in range(4)]
        orders = [Order(t, t, "ready") for t in ticks]
        quotes = {t: Quote(str(t), 1, 5, 6000, 6010, 6015) for t in ticks}
        def walk(event):
            return simulate(orders, quotes, {ticks[1]: {str(start): event}}, ticks,
                            2, 2, start=START, end=clock("12:00"), deadline=clock("15:00"), multiplier=100)
        attempts, trades = walk(None)
        self.assertEqual([a["decision"] for a in attempts],
                         ["entered", "active_position", "active_position", "active_position"])
        self.assertFalse(trades[0]["resolved"])
        attempts, trades = walk({"net_pnl_dollars": 68, "exit_second": ticks[1], "reason": "profit_target"})
        self.assertEqual([a["decision"] for a in attempts],
                         ["entered", "active_position", "entered", "active_position"])
        self.assertEqual(len(trades), 2)
        match_control(trades, deepcopy(trades))
        bad = deepcopy(trades)
        bad[0]["credit_points"] = 9
        with self.assertRaisesRegex(ValueError, "fields changed"):
            match_control(trades, bad)

    def test_deterministic_matched_effect_blocks_dates_and_audit_zeros(self):
        dates = ["2026-04-01", "2026-04-02", "2026-04-03"]
        tape_rows = [{"day": d, "segment": START, "ret15": -1, "range15": 10, "arm": arm, "value": value}
                     for d, a, b in ((dates[0], 1, 3), (dates[1], 4, 9))
                     for arm, value in ((True, a), (False, b))]
        result = matched(tape_rows, lambda r: r["arm"], lambda r: r["value"], Blocks(dates))
        self.assertEqual(result["sessions"], 2)
        self.assertEqual(result["mean"], -3.5)
        self.assertEqual(day_metrics(dates[0], [], [])["day_pnl"], 0)
        unresolved = {"resolved": False, "bound_low": -100, "bound_high": 40}
        stats = day_metrics(dates[1], [unresolved], [])
        self.assertIsNone(stats["day_pnl"])
        self.assertEqual((stats["pnl_floor"], stats["pnl_ceiling"]), (-100, 40))
        with TemporaryDirectory() as root:
            a, b = Path(root) / "a.gz", Path(root) / "b.gz"
            tape(a, tape_rows)
            tape(b, tape_rows)
            self.assertEqual(a.read_bytes(), b.read_bytes())
