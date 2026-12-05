"""Synthetic tests for preregistered MR016 clocks and estimands."""

from collections import defaultdict
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))
from displacement_features import climax, exact, history_for, peaks, price_state, rvol, volume_status, wilder
from displacement_market import bin_displacement, closest, parse_path, shared, verdict
from displacement_options import difference, weighting
from pattern_discovery.stats import BlockSummary, holm


def grid(closes):
    return {34500 + i*300: {"at":34510+i*300, "candle":None if close is None else
            {"open":close-.2,"spx":close,"high":close+.25,"low":close-.25,"spy_volume":100+i}}
            for i,close in enumerate(closes)}


class DisplacementFeaturesTest(unittest.TestCase):
    def test_wilder_seed_and_reset(self):
        self.assertEqual(wilder([1,2,1,2,1],2),[None,None,50,75,37.5])
        self.assertEqual(wilder([3,3,3,None,4,5,6],2),[None,None,50,None,None,None,100])
        self.assertEqual(wilder([3,2,1],2),[None,None,0])
        self.assertEqual(wilder([3,2],2),[None,None])

    def test_prefix_rsi_and_previous_session_no_leakage(self):
        a = grid(list(range(10,25)))
        first = history_for(a, [], "2026-04-01")
        prefix = dict(list(a.items())[:11])
        separate = history_for(prefix, [], "2026-04-01")
        self.assertEqual(separate, {t:first[t] for t in prefix})
        self.assertIsNone(next(iter(first.values()))["rsi"]["6"])
        self.assertTrue(all(r["status"] == "calendar_warmup" for r in first.values()))

    def test_exact_completed_availability(self):
        values = grid([100,101,102,103])
        self.assertIsNone(exact(values,35400,15,35400))
        self.assertIsNotNone(exact(values,35400,15,35410))
        values.pop(34800)
        self.assertIsNone(exact(values,35400,15,35410))
        history = history_for(values, [], "2026-04-01")
        self.assertEqual(history[35400]["contiguous_closes"],2)

    def test_volume_status_and_reference(self):
        for volume,status in [(0,"zero"),(-1,"negative"),(float("inf"),"nonfinite"),(None,"missing"),(2,"valid")]:
            self.assertEqual(volume_status(volume),status)
        self.assertIsNone(rvol(12,[3]*19,19)["relative"])
        self.assertIsNone(rvol(12,[3]*14+[None]*6,20)["relative"])
        self.assertEqual(rvol(12,[3]*15+[None]*5,20)["relative"],4)
        self.assertEqual(rvol(0,[3]*20,20)["status"],"zero")
        values = grid([100]*8)
        refs = [{t:25 for t in values} for _ in range(20)]
        prior = history_for(values, refs, "2026-05-30")
        self.assertEqual(prior[34500]["reference_median"],25)
        self.assertEqual(prior[34500]["relative"],4)

    def test_causal_confirmed_swing(self):
        observed = grid([10,11,14,12,11,10])
        stamps = list(observed)
        p = peaks([10,11,14,12],stamps[:4],observed,1)
        self.assertEqual(p,[])
        p = peaks([10,11,14,12,11],stamps[:5],observed,1)[0]
        self.assertEqual((p["pivot_at"],p["confirmed_at"]),(35110,35710))

    def test_states_and_boundaries(self):
        expected = ["opposite","near_zero","deceleration","stable","acceleration"]
        self.assertEqual([price_state(15,.8,v) for v in (-.2,0,.5,.81,1.0)],expected)
        self.assertEqual(price_state(10,0,.6),"no_qualifying_move")
        self.assertEqual(price_state(None,None,None),"unknown")
        self.assertEqual([bin_displacement(v) for v in (-21,-20,-10,0,10,20,21)],
                         ["lt-20","-20_to_lt-10","-10_to_lt0","zero","10_to_20","10_to_20","gt20"])

    def test_climax_response_clock(self):
        values = grid([99,100,101,102,101.9,102.4])
        ref = {t:{"relative":1.0} for t in values}
        ref[35400]["relative"]=2.0
        first = climax(35400,35410,values,ref,1)
        self.assertTrue(first["current"])
        self.assertIsNone(first["response"])
        result=climax(35700,35710,values,ref,1)["response"]
        self.assertEqual((result["climax_at"],result["confirmation_at"]),(35410,35710))
        self.assertIsNone(climax(36000,36010,values,ref,1)["response"])


class MarketAndPayoffTest(unittest.TestCase):
    def test_direction_and_strict_tail(self):
        raw={"close_return_bp":8,"up_points":10,"down_points":15,"up_bp":12,"down_bp":18,"range_points":25,
             "range_bp":30,"duration":30,"end_at":40510,"high_minutes":5,"low_minutes":10,"high":7410,"low":7385}
        call,put=(parse_path(raw,s) for s in ("CALL","PUT"))
        self.assertEqual((call["adverse_bp"],put["adverse_bp"],call["terminal_adverse_bp"],put["terminal_adverse_bp"]),
                         (12,18,8,-8))
        self.assertIs(call["strict_exceedance"]["10"],False)
        self.assertIs(put["strict_exceedance"]["10"],True)

    def test_matching_tie_and_missing_caliper(self):
        target={"time":100,"range":10}
        self.assertEqual(closest(target,[(105,{"time":105,"range":10}),(95,{"time":95,"range":10}),
                                         (99,{"time":99,"range":None})],[("time",5),("range",2)]),(1,95))

    def test_shared_risk_exact_contiguous_window(self):
        g=grid([100,101,102,103,104,105,106])
        a={"nominal":34500,"entry":34510,"spot":100}
        b={"nominal":34800,"entry":34810,"spot":101}
        result=shared(a,b,g,"CALL")
        self.assertEqual(result["duration_minutes"],25)
        self.assertGreater(result["early_anchor_bp"],result["late_anchor_bp"])
        del g[35400]
        self.assertIsNone(shared(a,b,g,"CALL"))

    def test_support_and_multiplicity(self):
        rows=[{"p":.01},{"p":.03},{"p":1.0}]
        holm(rows,"p")
        self.assertEqual([r["holm_p"] for r in rows],[.03,.06,1.0])
        groups={"2026-04-01":[-5.0]*6,"2026-04-02":[3.0]}
        self.assertEqual(BlockSummary(list(groups)).evaluate(groups)["mean"],-1.0)
        self.assertEqual(verdict({"sessions":19,"usable_pairs":100}),"insufficient support")

    def test_weighting_and_unassessed(self):
        def row(d,v):
            return {"day":d,"window_id":d,"outcomes":{"baseline":{"pnl":v}}}
        rows=[row("2026-04-01",5)]*8+[row("2026-04-02",-12),row("2026-04-02",None)]
        result=weighting(rows,"baseline","pnl")
        self.assertEqual(result["n"],9)
        self.assertEqual(result["equal_date"],-3.5)
        self.assertTrue(result["weighting_sign_reversal"])
        self.assertIsNone(difference(0,None))
        self.assertEqual(difference(-3,0),3)


if __name__ == "__main__":
    unittest.main()
