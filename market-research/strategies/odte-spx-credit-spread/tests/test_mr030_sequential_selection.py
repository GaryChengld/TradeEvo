import gzip
import json
import unittest
from fractions import Fraction
from unittest.mock import patch

from location_metrics import paired
from pattern_discovery.stats import BlockSummary
from sequential_selection_admission import PastLabels, STATES, decide, estimates, original_eligible, state
from sequential_selection_market import capture_day, precision_compare, result, risk_summary

DATE="2026-04-01"


def feature(age=0,kind="fresh_origin",qualified=True):
    return {"day":DATE,"entry":36010,"location":.75 if qualified else .5,"state":kind,"observable_age":age,
            "qualifies":qualified,"support":True,"episode":"p","segment":36000,"core":True,
            "opening":True,"ranges":{"15":3,"30":8}}


def archive(f):
    return {k:f[k] for k in ("qualifies","support","episode","location")} | {"eligible":True,"position_id":"position"}


class SequentialTests(unittest.TestCase):
    def test_inherited_causal_states_and_boundary(self):
        self.assertEqual([state(feature(n)) for n in (0,5,10,15,20,30,35)],
                         ["S0","S1","S2","S2","S3","S3","S4"])
        self.assertEqual(state(feature(None,"left_censored")),"S5")
        self.assertIsNone(state(feature(qualified=None)))
        with self.assertRaises(ValueError):
            state(feature(5,"left_censored"))

    def test_common_eligibility_ignores_original_cap(self):
        f=feature()
        prior=archive(f) | {"decision":"cap_consumed"}
        self.assertTrue(original_eligible(f,prior))
        with self.assertRaises(ValueError):
            original_eligible(f,prior | {"location":.7499})
        low=feature(qualified=False)
        self.assertFalse(original_eligible(low,archive(low)))

    def test_both_history_gates_and_equal_date_weighting(self):
        h={s:[] for s in STATES}
        h["S0"]=[(1,1)]*5+[(0,4)]*5
        h["S1"]=[(1,4)]*9
        h["S2"]=[(1,1)]*10
        self.assertEqual(estimates(h)["S0"],(25,10,Fraction(1,2)))
        self.assertIsNone(estimates(h)["S1"][2])
        self.assertIsNone(estimates(h)["S2"][2])

    def test_acceptance_order_and_no_forced_noon_entry(self):
        f=feature()
        original=archive(f)
        def selected(p,cap=False,warm=False):
            return decide(f,original,{"S0":(20,10,p)},DATE,None,cap,warm)
        self.assertEqual(selected(Fraction(1,2))["admitted_id"],"position")
        self.assertEqual(selected(Fraction(1,2),cap=True)["reason"],"DAILY_CAP_CONSUMED")
        self.assertEqual(selected(Fraction(1,2),warm=True)["reason"],"WARMUP")
        self.assertEqual(selected(None)["reason"],"INSUFFICIENT_STATE_SUPPORT")
        f["entry"]=42910
        self.assertEqual(selected(Fraction(49,100))["reason"],"LOW_ESTIMATED_SLR_PROBABILITY")

    def test_release_guard_prevents_same_day_or_future_training(self):
        later="2026-04-02"
        stamps=set(range(36010,43200,300))
        raw=gzip.compress("".join(json.dumps({"day":DATE,"entry":t,"side":s,
                        "label":{"slr":True,"complete":True}})+"\n" for t in sorted(stamps)
                        for s in ("PUT","CALL")).encode())
        g=PastLabels(raw,[DATE,later],{DATE:stamps})
        sealed=[{"day":DATE,"entry":t} for t in stamps]
        with self.assertRaises(ValueError):
            g.release(DATE,later,sealed[:-1])
        with self.assertRaises(ValueError):
            g.release(DATE,DATE,sealed)
        self.assertEqual(set(g.release(DATE,later,sealed)),stamps)

    def test_precision_uses_disjoint_admissions_and_unknown_bounds(self):
        dates=[f"2026-04-0{i}" for i in range(1,5)]
        paths={h:None for h in ("5","10","15","30","60","90","120","deadline")}
        def schedules(g):
            records=[]
            risk={}
            for d,v in zip(dates,g,strict=True):
                admitted=v!="none"
                a={"entry":36010,"position_id":"p"+d} if admitted else None
                complete=v in (True,False)
                risk[d,36010]={"label":{"slr":v if admitted else None,"complete":complete,
                    "category":"P1" if v is True else "P7","early_safe":False,"delayed":None,
                    "incremental_peaks":{"15_30":0,"30_60":0,"60_120":0}},
                    "paths":{h:{"adverse":0} if complete else None for h in paths}}
                records.append(result({"day":d,"status":"admitted" if admitted else "known_no_admission","admission":a},risk))
            return records
        a=schedules((True,None,"none","none"))
        b=schedules(("none","none",False,"none"))
        aa,bb=risk_summary(a),risk_summary(b)
        p=precision_compare(a,b,BlockSummary(dates),aa,bb)
        self.assertEqual((aa["precision"],aa["capture"],p["mean"],p["bounds"]),(1,.25,1,[.5,1]))
        self.assertEqual(aa["capture_bounds"],[.25,.5])

    def test_identical_unknown_market_cancels_and_no_trade_distinct(self):
        x={"day":DATE,"id":"p","status":"admitted","capture":None}
        self.assertEqual(capture_day(x,x)["value"],0)
        y=x | {"id":None,"status":"known_no_admission","capture":0}
        a=capture_day(x,y)
        self.assertEqual((a["value"],a["lower"],a["upper"]),(None,0,1))

    def test_identical_unresolved_contractual_economics_cancel(self):
        r={"day":DATE,"scenario":"baseline","position":{"position_id":"p"},"outcome":{"resolved":False,"credit":1.1},
           "admission":{"entry":36010},"pnl":None,"low":-890,"high":110,
           "risk":{},"feature":{"location":.8,"ranges":{"15":6,"30":9}}}
        r["position"]["distance"]=15
        p=paired(r,r)
        self.assertEqual((p["delta"],p["low"],p["high"]),(0,0,0))
        self.assertIsNone(p["candidate_pnl"])

    def test_evaluation_cannot_open_archives_before_freeze(self):
        from sequential_selection_evaluation import run
        with patch("sequential_selection_evaluation.freeze",side_effect=ValueError), patch(
                "sequential_selection_evaluation.market_archives") as archives, patch(
                "sequential_selection_evaluation.economics") as payoff:
            with self.assertRaises(ValueError):
                run()
            archives.assert_not_called()
            payoff.assert_not_called()
