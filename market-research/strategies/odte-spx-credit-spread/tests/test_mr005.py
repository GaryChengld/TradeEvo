"""Causal entry, event-tape, and identification regression checks for MR005."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from phase1.data import BAR, clock
from signal_experiments.engine import Order, Quote, book_inputs, orders, simulate
from signal_experiments.identification import daily_variant, signal_day
from signal_experiments.metrics import Blocks, paired_daily

START = clock("10:00")
STOP = clock("12:00")
DEADLINE = clock("13:00")
T = START + 10
TICKS = list(range(T, DEADLINE, BAR))
SCOPE = {"start": START, "end": STOP, "deadline": DEADLINE, "multiplier": 100}


def fake(mid, credit, *, exit_=None, favorable="unfavorable"):
    case = {"credit_points": credit, "status": favorable, "event": exit_}
    item = {"baseline": case, "conservative": case, "vix": 17,
            "class": "stable_robust" if favorable == "favorable" else "unfavorable"}
    return {"candidate_id": f"d/{mid}/{credit}", "entry_second": mid, "spot": 6000, "short": 6010, "long": 6020,
            "width": 10, "side": "CALL", "spread": f"d{credit}", "policy": "policy",
            "clocks": {"0": item, "15": item}}


def event(t, pnl=-40):
    return {"exit_second": t, "net_pnl_dollars": pnl, "mae_dollars": abs(pnl), "reason": "stop_loss",
            "return_on_risk": pnl/800, "hold_minutes": 5}


class Scheduler(unittest.TestCase):
    def test_latch_rearms_only_on_known_false_and_consumes_persistent_run(self):
        ticks = TICKS[:7]
        labels = dict(zip(ticks, ["consolidation", "missing_history", "consolidation", "sideways_other",
                                  "consolidation", "consolidation", "missing_history"]))
        result = orders(ticks, labels, "consolidation", 0, False, episode=True, end=STOP)
        self.assertEqual([r.origin for r in result], [ticks[0], ticks[4]])
        raw = orders(ticks, labels, "consolidation", 0, False, episode=False, end=STOP)
        self.assertEqual(len(raw), 4)

    def test_delay_uses_exact_execution_mark_and_checks_intermediate_pattern(self):
        ticks = TICKS[:4]
        labels = dict(zip(ticks, ["consolidation", "stabilization", "consolidation", "missing_history"]))
        pers = orders(ticks, labels, "consolidation", 2, True, episode=True, end=STOP)
        self.assertEqual(pers[0], Order(ticks[0], ticks[2], "pattern_failed"))
        any_ = orders(ticks, labels, "consolidation", 2, False, episode=True, end=STOP)
        self.assertEqual(any_[0], Order(ticks[0], ticks[2], "ready"))
        cutoff = orders([STOP-BAR+10], {}, "time", 1, False, episode=False, end=STOP)
        self.assertEqual(cutoff[0].status, "entry_cutoff")


class Chronology(unittest.TestCase):
    def test_future_profit_never_a_condition_of_admission(self):
        ticks = TICKS[:4]
        index = {t: fake(t, 1.0, exit_=event(t+BAR)) for t in ticks[:3]}
        quote, tape = book_inputs(index, "0", "baseline", START, STOP, DEADLINE)
        alerts = [Order(t,t,"ready") for t in ticks[:3]]
        decisions, ledger = simulate(alerts, quote, tape, ticks, 2, 2, **SCOPE)
        self.assertEqual([r["decision"] for r in decisions], ["entered","active_position","entered"])
        self.assertEqual([r["outcome"]["net_pnl_dollars"] for r in ledger], [-40,-40])
        self.assertEqual(ledger[0]["entry"], ticks[0])

    def test_missing_or_unassessable_exit_keeps_book_blocked(self):
        ticks = TICKS[:4]
        quote, tape = book_inputs({ticks[0]:fake(ticks[0],1.1,exit_=event(ticks[1]),favorable="unassessable"),
                                   ticks[2]:fake(ticks[2],1.2,exit_=event(ticks[3]))},
                                  "0","baseline",START,STOP,DEADLINE)
        results, trades = simulate([Order(ticks[0],ticks[0],"ready"),Order(ticks[2],ticks[2],"ready")],
                                   quote,tape,ticks,2,2,**SCOPE)
        self.assertIsNone(trades[0]["outcome"])
        self.assertEqual(results[1]["decision"],"active_position")
        self.assertAlmostEqual(trades[0]["bound_low"],-892)

    def test_actual_delayed_quote_controls_strikes_and_missing_entry(self):
        quote = {T+BAR:Quote("d/delay", .8, 5, 6021, 6035, 6040)}
        options = [Order(T,T+BAR,"ready"),Order(T+BAR,T+2*BAR,"ready")]
        decisions, trades = simulate(options, quote, {T+2*BAR:{"d/delay":event(T+2*BAR)}}, TICKS, 2, 2, **SCOPE)
        self.assertEqual(trades[0]["short"],6035)
        self.assertEqual(trades[0]["origin"],T)
        self.assertEqual(decisions[1]["decision"],"active_position")
        lost, no_trades = simulate(options, {}, {}, TICKS, 2, 2, **SCOPE)
        self.assertEqual([a["decision"] for a in lost], ["entry_mark_unavailable"]*2)
        self.assertEqual(no_trades,[])


class Metrics(unittest.TestCase):
    def test_robust_hit_keeps_candidate_and_timestamp_denominators_separate(self):
        a,b,c = fake(T,1.0,favorable="favorable"),fake(T,1.4),fake(T+BAR,1.0,favorable="favorable")
        zones=[{"side":"CALL","clock":"0","candidate_ids":[a["candidate_id"],c["candidate_id"]]}]
        cells, slots = signal_day([a,b,c],[Order(T,T,"ready")],{T,T+BAR},zones,"2026-05-04","E01","CALL","0",
                                   "primary",START,STOP)
        self.assertEqual((cells["tp"],cells["fp"],cells["fn"]),(1,1,1))
        self.assertEqual((slots["tp"],slots["fp"],slots["fn"]),(1,0,1))
        book = {"clock":"0","side":"CALL"}
        variant = daily_variant("2026-05-04",book,[{"entry":T,"resolved":False,"candidate_id":b["candidate_id"],
                                "bound_low":-860,"bound_high":138}],[b],zones,STOP)
        self.assertEqual(variant["robust_hits"],0)
        self.assertIsNone(variant["day_pnl"])

    def test_paired_statistics_include_zero_days_and_exclude_unresolved_with_bounds(self):
        dates = ["2026-05-04","2026-05-05","2026-05-06"]
        a = [{"day":d,"day_pnl":n,"pnl_floor":l,"pnl_ceiling":u}
             for d,(n,l,u) in zip(dates,[(0,0,0),(10,10,10),(None,-30,4)])]
        b = [{"day":d,"day_pnl":0,"pnl_floor":0,"pnl_ceiling":0} for d in dates]
        result = paired_daily(a,b,Blocks(dates))
        self.assertEqual(result["mean"],5)
        self.assertEqual(result["sessions"],2)
        self.assertEqual(result["sum_delta_floor"],-20)
        self.assertEqual(result,paired_daily(a,b,Blocks(dates)))


if __name__ == "__main__":
    unittest.main()
