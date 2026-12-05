"""MR006 recorded-clock and decomposition regressions."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"/"opportunities"))

from formation_diagnosis.audit import disposition, summarize_capture
from formation_diagnosis.confirmation import setup_events
from formation_diagnosis.friction import fixed_mark, scenarios
from formation_diagnosis.structure import point, underlying, signed
from phase1.data import BAR, clock, label
from signal_experiments.engine import Order, Quote, simulate

START = clock("10:00")
T = START+10


def timeline():
    times = range(clock("09:35"),clock("11:31"),BAR)
    return {t:{"at":t+10,"at_et":label(t+10),"candle":{
               "spx":6000+(i%3),"high":6001+(i%3),"low":5999+(i%3),"open":6000+i%3,"vwap":6001}}
            for i,t in enumerate(times)}


class CausalStructure(unittest.TestCase):
    def test_future_confirmation_does_not_enter_earlier_structure(self):
        grid=timeline()
        pivot=clock("10:10")
        grid[pivot]["candle"]["high"]=6010
        early=point(grid,pivot,pivot+10)
        self.assertEqual(early["left_only_pivots"]["high"]["level"],6010)
        self.assertNotEqual(early["swing_confirmed"].get("high",{}).get("level"),6010)
        after=point(grid,pivot+2*BAR,pivot+2*BAR+10)
        self.assertEqual(after["swing_confirmed"]["high"]["known"],pivot+2*BAR+10)
        grid[pivot+BAR]["candle"]["high"]=6020
        self.assertEqual(point(grid,pivot,pivot+10),early)

    def test_underlying_gaps_and_extreme_time(self):
        grid=timeline()
        grid[START+BAR]["candle"]["high"]=6030
        result=underlying(grid,START)
        call=signed(result["5"],"CALL",6020)
        self.assertTrue(call["strike_penetrated"])
        self.assertEqual(call["adverse_minutes"],5)
        self.assertFalse(call["strike_close_penetrated"])
        grid[START+2*BAR]["candle"]=None
        self.assertEqual(set(underlying(grid,START)),{"5"})

    def test_extension_confirmation_moves_forward(self):
        changes=(6000,6006,6001)
        contexts={T+BAR*i:{"pattern":"consolidation","offsets":{"0":{"candle":{"spx":spot},
                  "near_boundary_bp":7,"close_minus_vwap_bp":10-i*3}}} for i,spot in enumerate(changes)}
        self.assertFalse(setup_events(T,T,contexts)["failed_extension"])
        self.assertTrue(setup_events(T,T+BAR,contexts)["up"])
        self.assertTrue(setup_events(T,T+2*BAR,contexts)["failed_extension"])


class Reconciliation(unittest.TestCase):
    def test_ready_raw_only_accounts_for_rearm_and_operational_reasons(self):
        m={T:{"status":"ready","episode":True}}
        self.assertEqual(disposition(T,{},m,{}, {},0,"active_position"),"position_open")
        self.assertEqual(disposition(T,{},m,{}, {T:{}},0,"entered"),"entered")
        row={"variant":"E01","side":"CALL","clock":"0","pricing":"baseline","cap":1,"entry":T,
             "spread":"d10w10","policy":"half-credit-60m","day":"2026-05-04","zone":None}
        data=[{**row,"ready_raw":True,"reason":"position_open"},{**row,"ready_raw":False,"reason":"pattern_absent"}]
        main=summarize_capture(data,[])[0]
        self.assertEqual(main["robust_universe"],2)
        self.assertEqual(main["raw_ready"],1)
        self.assertEqual(main["operational"],0)

    def test_fixed_mark_cost_slippage_and_entry_exit_stress(self):
        base={"id":"baseline","iv_factor":1,"entry_factor":1,"exit_factor":1,
              "round_trip_cost":2,"slippage_points":.025}
        stress={**base,"id":"conservative","entry_factor":.8,"exit_factor":1.2,
                "round_trip_cost":4,"slippage_points":.05}
        prices=[(T,START,2,None,None),(T+BAR,START+BAR,1.5,None,None)]
        values={k:fixed_mark(prices,T+BAR,5,p,100)["net_pnl_dollars"]
                for k,p in scenarios({"scenarios":[base,stress]}).items()}
        self.assertAlmostEqual(values["baseline"],43)
        self.assertAlmostEqual(values["entry_only"]-values["baseline"],-40)
        self.assertAlmostEqual(values["exit_only"]-values["baseline"],-30)
        self.assertAlmostEqual(values["cost_only"]-values["baseline"],-2)
        self.assertAlmostEqual(values["slippage_only"]-values["baseline"],-5)
        self.assertAlmostEqual(values["combined"],-34)

    def test_altered_policy_event_changes_what_next_attempt_can_enter(self):
        ticks=[T+i*BAR for i in range(4)]
        quotes={T:Quote("first",1,5,6000,6010,6015),
                T+2*BAR:Quote("second",1,5,6000,6010,6015)}
        signals=[Order(t,t,"ready") for t in quotes]
        opts={"start":START,"end":clock("12:00"),"deadline":clock("13:00"),"multiplier":100}
        before=simulate(signals,quotes,{},ticks,2,2,**opts)
        after=simulate(signals,quotes,{T+BAR:{"first":{"net_pnl_dollars":-30,"exit_second":T+BAR}}},
                       ticks,2,2,**opts)
        self.assertEqual(len(before[1]),1)
        self.assertEqual(len(after[1]),2)
        self.assertEqual(before[1][0]["entry"],after[1][0]["entry"])


if __name__=="__main__":
    unittest.main()
