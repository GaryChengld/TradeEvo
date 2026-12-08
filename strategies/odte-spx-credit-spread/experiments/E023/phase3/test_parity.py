"""Synthetic tests: the exit and cost verifier must detect each wrong record. Run: python -B -m unittest test_parity"""
import unittest

import parity


def step(time, decision="HOLD", mark=0.9, reason=None):
    return {"time": time, "decision": decision, "markPrice": mark, "reason": reason}


def trade(reason, mark, fill=1.0, time="11:00:00", pnl=None):
    exit_fill = None if mark is None else mark + 0.05
    if pnl is None and exit_fill is not None:
        pnl = (fill - exit_fill) * 100
    return {"entryTime": "10:00:00", "entryFill": fill, "exitTime": time, "exitFill": exit_fill, "exitReason": reason,
            "netPnl": pnl, "lateMinutes": 0}


def check(t, basis, tp, steps=None):
    return parity.exit_violations(t, basis, tp, steps)


class Mark(unittest.TestCase):
    def test_valid_stop_and_take_profit(self):
        self.assertEqual(check(trade("STOP_LOSS", 2.0), "MARK", 0.25), [])
        self.assertEqual(check(trade("TAKE_PROFIT", 0.25), "MARK", 0.25), [])

    def test_stop_below_the_trigger(self):
        self.assertTrue(check(trade("STOP_LOSS", 1.99), "MARK", 0.25))

    def test_take_profit_above_the_trigger(self):
        self.assertTrue(check(trade("TAKE_PROFIT", 0.26), "MARK", 0.25))

    def test_cost_identity(self):
        self.assertTrue(check(trade("STOP_LOSS", 2.0, pnl=-100.0), "MARK", 0.25))

    def test_held_step_that_should_have_closed(self):
        t = trade("TIME", 0.9, time="15:45:00")
        self.assertEqual(check(t, "MARK", 0.25, [step("10:05:00"), step("15:45:00", "CLOSE", 0.9)]), [])
        self.assertTrue(check(t, "MARK", 0.25, [step("10:05:00", mark=2.1), step("15:45:00", "CLOSE", 0.9)]))

    def test_holding_exactly_at_a_trigger_is_a_violation(self):
        t = trade("TIME", 0.9, time="15:45:00")
        for mark in (2.0, 0.25):
            self.assertTrue(check(t, "MARK", 0.25, [step("10:05:00", mark=mark), step("15:45:00", "CLOSE", 0.9)]))

    def test_time_exit_that_was_a_stop(self):
        self.assertTrue(check(trade("TIME", 2.5, time="15:45:00"), "MARK", 0.25))

    def test_time_exit_at_the_wrong_time(self):
        self.assertTrue(check(trade("TIME", 0.9, time="15:30:00"), "MARK", 0.25))

    def test_fill_must_be_the_mark_of_the_closing_step(self):
        t = trade("STOP_LOSS", 2.0)
        self.assertTrue(check(t, "MARK", 0.25, [step("11:00:00", "CLOSE", 2.2)]))


class Debit(unittest.TestCase):
    def test_boundaries_use_the_adjusted_debit(self):
        self.assertEqual(check(trade("TAKE_PROFIT", 0.28, fill=1.1), "ADJUSTED_DEBIT", 0.30), [])  # D 0.33
        self.assertTrue(check(trade("TAKE_PROFIT", 0.281, fill=1.1), "ADJUSTED_DEBIT", 0.30))
        self.assertEqual(check(trade("STOP_LOSS", 2.15, fill=1.1), "ADJUSTED_DEBIT", 0.30), [])  # D 2.20
        self.assertTrue(check(trade("STOP_LOSS", 2.149, fill=1.1), "ADJUSTED_DEBIT", 0.30))


class Other(unittest.TestCase):
    def test_unresolved_has_no_payoff(self):
        t = trade("UNRESOLVED", None, time="16:00:00")
        self.assertEqual(check(t, "MARK", 0.25), [])
        self.assertTrue(check(dict(t, netPnl=0.0), "MARK", 0.25))


if __name__ == "__main__":
    unittest.main()
