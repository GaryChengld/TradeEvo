"""MR021 preregistered admission, outcome and comparison invariants."""
import unittest

from location_admission import causal_support, category, diagnostic_episodes, ledgers, location, medoid, signal
from location_diagnostics import extrema, missed_reason
from location_metrics import (bounds, correct_family, paired, path_summary, validate_lifecycle, verdict)
from pattern_discovery.stats import BlockSummary


def mark(day, entry, loc, r=12, segment=36000):
    return {"day":day,"entry":entry,"nominal":entry//300*300,"spot":100,"location":loc,
            "ranges":{"15":10,"30":r},"segment":segment}


def supply(features, unavailable=()):
    return {(f["day"],f["entry"],s):{"status":"infeasible","position":None}
            if (f["day"],f["entry"],s) in unavailable else
            {"status":"constructed","position":{"position_id":f'{f["day"]}/{s}/{f["entry"]}'}}
            for f in features for s in ("PUT","CALL")}


class LocationAdmissionTest(unittest.TestCase):
    def test_boundaries_and_invalid_source(self):
        self.assertEqual(location(101,100,104),.25)
        self.assertEqual(location(103,100,104),.75)
        self.assertIsNone(location(100,100,100))
        self.assertIsNone(location(100,None,110))
        self.assertIsNone(location(float("nan"),100,110))
        with self.assertRaises(ValueError):
            location(111,100,110)
        self.assertTrue(signal(.25,"PUT"))
        self.assertTrue(signal(.75,"CALL"))
        self.assertFalse(signal(.25001,"PUT"))
        self.assertFalse(signal(.74999,"CALL"))
        self.assertIsNone(signal(None,"PUT"))

    def test_common_support_and_range_bins(self):
        for at,loc,r,want in ((35999,.1,10,False),(36000,.1,10,True),(36010,.1,None,False),
                              (43199,.7,10,True),(43200,.7,10,False),(36010,None,10,False)):
            self.assertEqual(causal_support(mark("2026-04-01",at,loc,r)),want)
        self.assertEqual([category(i) for i in (0,9.99,10,19.99,20,100,None)],[0,0,1,1,2,2,None])

    def test_first_feasible_and_shared_cap(self):
        d="2026-04-01"
        f=[mark(d,36010,.2,None),mark(d,36310,.25),mark(d,36610,None),mark(d,36910,.2),
           mark(d,37210,.8),mark(d,37510,.25)]
        ledger, decisions, episodes, _=ledgers([d],f,supply(f,{(d,36310,"PUT")}))
        chosen={r["book"]:r["admission"]["entry"] if r["admission"] else None for r in ledger}
        self.assertEqual(chosen,{"P-E01":36910,"P-A":36910,"P-B":None,"C-E02":37210,"C-A":36310,"C-B":None})
        put=[r for r in decisions if r["book"]=="P-E01"]
        self.assertEqual([r["decision"] for r in put],
                         ["missing_common_history","pcv2_infeasible","missing_common_history","admitted","cap_consumed","cap_consumed"])
        self.assertEqual([x["origin"] for x in episodes if x["side"]=="PUT"],["left_censored","interrupted","fresh"])

    def test_episode_unknown_break_and_fresh(self):
        rows=[{"entry":36010+i*300,"qualifies":v,"position_id":None,"eligible":False}
              for i,v in enumerate((None,True,True,None,True,False,True))]
        e,m=diagnostic_episodes("2026-04-01","PUT",rows)
        self.assertEqual([r["origin"] for r in e],["left_censored","interrupted","fresh"])
        self.assertEqual([r["termination"] for r in e],["unknown","known_false","window_end"])
        self.assertEqual(e[0]["duration_minutes"],5)
        self.assertNotIn(36910,m)

    def test_b_template_and_known_no_admission(self):
        dates=[f"2026-04-{i:02d}" for i in range(1,25)]
        f=[mark(d,36100,.2,r=25 if i==20 else 12) for i,d in enumerate(dates)]
        ledger,_,_,tt=ledgers(dates,f,supply(f))
        templates={t["day"]:t for t in tt if t["side"]=="PUT"}
        self.assertEqual(templates[dates[19]]["status"],"warmup")
        self.assertEqual(templates[dates[20]]["donor"]["day"],dates[19])
        self.assertNotIn(dates[20],[r["day"] for r in templates[dates[20]]["donors"]])
        b=[r for r in ledger if r["book"]=="P-B"]
        self.assertEqual(b[20]["status"],"known_no_admission")
        self.assertEqual(b[21]["status"],"admitted")
        self.assertTrue(all(t["status"]=="insufficient_donors" for t in tt if t["side"]=="CALL" and t["day"]>=dates[20]))

    def test_medoid_stable_recent_tie(self):
        ds=[{"day":f"2026-04-0{i}","entry":e+10,"nominal":e,"category":c,"position_id":str(i)}
            for i,e,c in ((1,36000,0),(2,36300,1),(3,36600,1),(4,42000,2))]
        self.assertEqual(medoid(ds)["day"],"2026-04-03")
        self.assertEqual(medoid(list(reversed(ds))),medoid(ds))


class LocationMetricsTest(unittest.TestCase):
    def test_contractual_bounds_and_unresolved_cancellation(self):
        frame={"assessment_status":"missing_exit_mark","pnl":None,"credit":1.1,"max_risk":890,"resolved":False}
        self.assertAlmostEqual(bounds(frame,"baseline")[0],-892)
        self.assertAlmostEqual(bounds(frame,"baseline")[1],108)
        self.assertEqual(bounds(frame|{"assessment_status":"entry_ineligible"},"conservative"),(0.,0.))
        row={"day":"2026-04-01","scenario":"baseline","pnl":None,"low":-892,"high":108,"outcome":frame,
             "position":{"position_id":"p","distance":24},"admission":{"entry":36010},
             "feature":{"location":.2,"ranges":{"15":10,"30":20}},"risk":{}}
        p=paired(row,row)
        self.assertEqual((p["category"],p["delta"],p["low"],p["high"]),("D01",0,0,0))
        other=row|{"position":{"position_id":"other","distance":24}}
        p=paired(row,other)
        self.assertEqual((p["category"],p["delta"],p["low"],p["high"]),("D06",None,-1000,1000))

    def test_lifecycle_strict_stop_and_fee(self):
        p={"position_id":"p","entry":36010,"baseline_credit":1.0}
        f={"candidate_id":"p/baseline","scenario":"baseline","credit":1.0,"explicit_fee":2,
           "planned_stop":100,"planned_target":70,"max_risk":900,"resolved":True,
           "exit_reason":"stop_loss","gross":-100,"pnl":-102,"stop_overshoot":0,
           "exit_event":{"exit_second":36310,"debit_points":2.0,"reason":"stop_loss"}}
        with self.assertRaises(ValueError):
            validate_lifecycle(p,f,"baseline")
        validate_lifecycle(p,f|{"gross":-105,"pnl":-107,"stop_overshoot":5,"exit_event":f["exit_event"]|{"debit_points":2.05}},"baseline")

    def test_holm_unsupported_still_counts(self):
        v=[{"directional_p":p} for p in (.01,.04,None,.9)]
        correct_family(v)
        self.assertEqual([r["holm_p"] for r in v],[.04,.12,None,1.0])
        dates=[f"2026-04-{i:02d}" for i in range(1,25)]
        blocks=BlockSummary(dates)
        self.assertEqual(blocks.weights.shape,(2000,24))
        self.assertEqual(blocks.evaluate({dates[3]:[-2],dates[15]:[2]})["mean"],0)

    def test_risk_strict_endpoint_and_missing(self):
        p=dict(adverse=10,adverse_bp=15,favorable=3,terminal=4,recovery=6,range=13,efficiency=.1,
               first=dict.fromkeys(map(str,(5,10,15,20,30))),end=36910,duration=15)
        r=path_summary([None,p,p|{"adverse":10.01}])
        self.assertEqual(r["n"],2)
        self.assertEqual(r["strict_exceedance"]["10"],.5)

    def test_missed_window_precedence(self):
        base={"entry":36010,"location":None,"qualifies":None,"eligible":False}
        self.assertEqual(missed_reason([base],"E",None,None),"M01")
        f=base|{"location":.4,"qualifies":False}
        self.assertEqual(missed_reason([f],"E",None,None),"M02")
        self.assertEqual(missed_reason([f|{"qualifies":True}],"E",None,None),"M03")
        self.assertEqual(missed_reason([f|{"qualifies":True,"eligible":True}],"E",{"entry":35910},None),"M04")

    def test_completed_extrema_excludes_future_and_ties(self):
        g={1:{"at":36010,"candle":{"low":100,"high":105}},2:{"at":36310,"candle":{"low":100,"high":106}},
           3:{"at":36610,"candle":{"low":99,"high":107}}}
        f=[{"day":"2026-04-01","entry":t,"session_low":100,"session_high":h} for t,h in ((36010,105),(36310,106))]
        result=extrema(g,f,("PUT","CALL"))
        self.assertFalse(result["2026-04-01",36310,"PUT"]["latest_bar_new_extreme"])
        self.assertTrue(result["2026-04-01",36310,"CALL"]["latest_bar_new_extreme"])


if __name__=="__main__":
    unittest.main()
