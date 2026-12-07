"""MR026 exact thresholds, common support, event knownness and archive isolation."""
import unittest
from unittest.mock import patch

from pricing_sensitivity_analysis import run
from pricing_sensitivity_engine import (ambiguous, binary_bounds, center, close_flags, components, contrast_bounds,
                                         crossing_timing, economics_difference, evaluate, eventual_payoff_bounds,
                                         event_value, factorial, mark_pattern, mechanical, parity)
from pricing_sensitivity_support import contiguous, empty_validity


def position():
    p = {"entry":36010,"baseline_credit":1.1,"conservative_credit":.85,"width":10}
    f = lambda fee: {"outcome":{"explicit_fee":fee,"resolved":False},"end":None,"status":"missing_exit_mark"}
    return {"id":"ID","entry":36010,"position":p,"valid_credit":{"baseline":True,"conservative":True},
            "original":{"baseline":f(2),"conservative":f(4)}}


def quote(at,b,c,raw=None):
    return {"at":at,"debit_baseline":b,"debit_conservative":c,
            "baseline_headroom":2.2-b,"conservative_headroom":1.7-c,
            "exact_exit_debit":{"baseline":None,"conservative":None},"raw_support":(1,None,None) if raw is None else raw,
            "threshold_component":.5,"delta_debit":c-b,"delta_margin":.5+c-b}


SETTINGS = {"baseline":{"exit_factor":1.,"slippage_points":.025},"conservative":{"exit_factor":1.2,"slippage_points":.05}}


class PricingSensitivityTest(unittest.TestCase):
    def test_exact_initial_clock_and_missing_intermediate_observation(self):
        common = {36310,36610,37210}
        w = contiguous(36010,53710,None,37210,common,common)
        self.assertEqual(w["clock"],[36310,36610])
        self.assertEqual(w["first_missing"],36910)
        self.assertEqual(w["reason"],"missing_intermediate_adjusted_mark")
        late = contiguous(36010,53710,None,None,{36610},{36610})
        self.assertEqual(late["clock"],[])
        self.assertEqual(late["reason"],"missing_first_adjusted_mark")
        exact = contiguous(36010,36910,None,37210,{36310,36610,36910,37210},range(36310,37211,300))
        self.assertEqual(exact["reason"],"inherited_deadline")
        self.assertEqual(exact["last"],36910)

    def test_strict_stop_inclusive_target_and_exact_component_mapping(self):
        self.assertEqual(close_flags(1.1,2.2),(False,False))
        self.assertEqual(close_flags(1.1,2.2000001),(True,False))
        self.assertEqual(close_flags(1.1,1.1*.30),(False,True))
        self.assertFalse(empty_validity(.85,10))
        self.assertTrue(empty_validity(0,10))
        self.assertTrue(empty_validity(10,10))
        spec = components(position())
        v = mechanical(quote(36310,1.8,2.1),spec)
        self.assertEqual(v["four_bits"],"0101")
        self.assertEqual(v["pattern"],"credit_only")
        self.assertAlmostEqual(v["credit_component"],.5)
        self.assertAlmostEqual(v["debit_component"],.3)
        self.assertAlmostEqual(v["target_credit_component"],-.075)
        self.assertAlmostEqual(v["target_debit_component"],-.3)
        self.assertAlmostEqual(v["margin_interaction"],0)
        self.assertEqual(mark_pattern([False,False,False,True]),"both_required")
        self.assertEqual(mark_pattern([False,True,True,True]),"either")
        self.assertEqual(mark_pattern([False,False,True,True]),"debit_only")
        self.assertEqual(mark_pattern([False,None,True,True]),"other")
        self.assertFalse(mechanical(quote(36310,1.8,1.7),spec)["debit_monotone"])

    def test_inverse_raw_guard_and_ambiguous_censor(self):
        spec = components(position())["S00"]
        self.assertTrue(ambiguous(quote(36310,1.8,2.0,(1.7,.1,2.4)),spec,SETTINGS["baseline"]))
        self.assertFalse(ambiguous(quote(36310,1.8,2.0,(1.7,.6,2.4)),spec,SETTINGS["baseline"]))
        self.assertIsNone(ambiguous(quote(36310,1.8,2.0,(1.7,.33-.025,2.4)),spec,SETTINGS["baseline"]))
        w = {"deadline":53710,"reason":"original_conservative_exit"}
        _,cross,life,_ = evaluate(position(),w,[quote(36310,1.8,2.0,(1.7,.1,2.4))],SETTINGS)
        self.assertEqual(life["S00"]["reason"],"archived_ambiguous_trigger")
        self.assertIsNone(life["S00"]["net"])
        self.assertFalse(cross["S00"].get("stop_indeterminate",False))

    def test_original_exact_debit_breaks_rounding_tie(self):
        s = components(position())["S00"]
        x = quote(36310,2.2,2.3)
        self.assertIsNone(center(x,s,1.1)[1][0])
        x["exact_exit_debit"]["baseline"]=2.2
        self.assertEqual(center(x,s,1.1)[1],(False,False))

    def test_competing_event_censoring_and_early_positive_knownness(self):
        w = {"deadline":53710,"reason":"original_baseline_exit"}
        _,cross,life,_ = evaluate(position(),w,[quote(36310,.31,.4),quote(36610,2.4,2.6)],SETTINGS)
        self.assertEqual(life["S00"]["status"],"profit_target")
        self.assertEqual(life["S00"]["event"],36310)
        self.assertEqual(cross["S00"]["stop"],36610)
        self.assertFalse(event_value(life["S00"],36010,36910,"stop","lifecycle"))
        self.assertTrue(event_value(cross["S00"],36010,36910,"stop","crossing"))
        _,x,y,_ = evaluate(position(),w,[quote(36310,1,1.1)],SETTINGS)
        self.assertIsNone(event_value(x["S00"],36010,36910,"stop","crossing"))
        self.assertIsNone(y["S00"]["net"])
        self.assertIsNone(event_value(y["S00"],36010,36910,"stop","lifecycle"))
        self.assertEqual(y["S00"]["censor"],36310)

    def test_deadline_priority_and_standardized_fee_parity(self):
        w = {"deadline":36310,"reason":"inherited_deadline","clock":[36310]}
        p = position()
        q = quote(36310,2.4,2.6,(2.3,.1,2.9))
        for n,d,c,f in (("baseline",2.4,1.1,2.),("conservative",2.6,.85,4.)):
            p["original"][n]={"end":36310,"status":"deadline_liquidation","outcome":{
                "resolved":True,"explicit_fee":f,"gross":100*(c-d),"pnl":100*(c-d)-f,"exit_event":{"debit_points":d}}}
        _,_,life,_ = evaluate(p,w,[q],SETTINGS)
        self.assertTrue(all(x["status"]=="deadline_liquidation" for x in life.values()))
        self.assertTrue(parity(p,w,life)["S03"]["observable"])
        self.assertAlmostEqual(life["S03"]["net"]-p["original"]["conservative"]["outcome"]["pnl"],2.)

    def test_bounds_factorial_and_holding_specific_economics(self):
        self.assertEqual(binary_bounds(None),(0,1))
        self.assertEqual(contrast_bounds(None,True),(-1,0))
        self.assertEqual(contrast_bounds(False,None),(-1,0))
        f = factorial(dict(S00=False,S01=False,S02=False,S03=True))
        self.assertEqual((f["credit"],f["debit"],f["interaction"]),(.5,.5,1))
        self.assertIsNone(factorial(dict(S00=False,S01=None,S02=False,S03=True)))
        w = {"deadline":53710,"reason":"original_conservative_exit"}
        _,_,ab,_ = evaluate(position(),w,[quote(36310,1.9,2.25)],SETTINGS)
        self.assertIsNone(economics_difference(ab["S00"],ab["S01"]))
        m = economics_difference(ab["S01"],ab["S02"])
        self.assertAlmostEqual(m["credit"]+m["exit_debit"]+m["fee"],m["net"])
        floor, ceiling = eventual_payoff_bounds(ab["S00"],10)
        self.assertAlmostEqual(floor,-892)
        self.assertAlmostEqual(ceiling,108)
        self.assertAlmostEqual(ab["S01"]["overshoot"],20.)
        h = crossing_timing({"stop":None,"stop_last":36910},{"stop":36310,"stop_last":36910},"stop")
        self.assertIsNone(h["earlier_minutes"])
        self.assertEqual(h["minimum_lead"],10)

    def test_support_guard_precedes_source_reads(self):
        with patch("pricing_sensitivity_analysis.frozen",side_effect=ValueError("freeze required")), \
             patch("pricing_sensitivity_analysis.archive25") as source:
            with self.assertRaisesRegex(ValueError,"freeze required"):
                run()
            source.assert_not_called()
