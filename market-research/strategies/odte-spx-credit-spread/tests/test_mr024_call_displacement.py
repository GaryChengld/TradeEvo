"""MR024 admission, archived joins and case ordering regression tests."""
from datetime import date, timedelta
import unittest
from unittest.mock import patch

from call_displacement_admission import displacement, ledger, not_known, signal
from call_displacement_diagnostics import missed, path_metrics
from call_displacement_outcomes import run
from location_admission import category, medoid
from location_metrics import correct_family, verdict


class CallDisplacementTest(unittest.TestCase):
    def test_exact_inherited_denominator_and_availability(self):
        grid = {t:{"at":t+300,"candle":{"spx":1000+i}}
                for i,t in enumerate(range(34200,36001,300))}
        self.assertEqual(displacement(grid,36000,36300),6/1006*10000)
        self.assertIsNone(displacement(grid,36000,36299))
        del grid[35100]
        self.assertIsNone(displacement(grid,36000,36300))
        self.assertIsNone(displacement({},36000,36300))

    def test_inclusive_signal_and_no_location_eligibility(self):
        self.assertEqual([signal(x) for x in (-10, 9.999, 10, 10.01, None)],
                         [False, False, True, True, None])
        f = {"entry":36000,"spot":6900,"location":None,"displacement":10,"ranges":{"15":5,"30":10}}
        self.assertEqual(not_known(f),[])
        self.assertEqual(not_known(f|{"entry":43200,"displacement":None}),["window","displacement"])

    def test_first_feasible_after_unknown_and_daily_cap(self):
        d = "2026-05-01"
        values = (12,None,10,11,11)
        causal = [{"day":d,"entry":36000+i*300,"nominal":35700+i*300,"segment":36000,"opening":False,
                   "location":None,"displacement":v,"new_high":None,"ranges":{"15":5,"30":10},"spot":6900}
                  for i,v in enumerate(values)]
        cells = {(d,f["entry"],"CALL"):{"position":{"position_id":str(i)} if i else None,"status":"frozen"}
                 for i,f in enumerate(causal)}
        schedule,decisions,episodes,_ = ledger([d],causal,cells)
        self.assertEqual([r["decision"] for r in decisions if r["book"]=="E01"],
                         ["pcv2_infeasible","missing_common_history","admitted","cap_consumed","cap_consumed"])
        self.assertEqual(schedule[0]["admission"]["position_id"],"2")
        self.assertEqual(schedule[1]["admission"]["position_id"],"2")
        self.assertEqual(schedule[2]["status"],"warmup")
        self.assertEqual([(r["origin"],r["admitted"]) for r in episodes],[("left_censored",None),("interrupted",36600)])

    def test_causal_template_prior_days_only_and_no_timing_fallback(self):
        days = [(date(2026,4,1)+timedelta(days=i)).isoformat() for i in range(22)]
        causal = [{"day":d,"entry":36000,"nominal":35700,"segment":36000,"opening":True,"location":None,
                   "displacement":10,"new_high":False,"ranges":{"15":6,"30":10 if i<20 else 20},"spot":6900}
                  for i,d in enumerate(days)]
        cells = {(d,36000,"CALL"):{"position":{"position_id":d},"status":"frozen"} for d in days}
        schedule,_,_,templates = ledger(days,causal,cells)
        self.assertTrue(all(r["status"]=="warmup" for r in templates[:20]))
        self.assertEqual(templates[20]["donor"]["day"],days[19])
        self.assertEqual(len(templates[20]["donors"]),20)
        self.assertEqual(next(r["status"] for r in schedule if r["day"]==days[20] and r["book"]=="B"),"known_no_admission")
        self.assertNotIn(days[20],{r["day"] for r in templates[20]["donors"]})
        self.assertEqual(category(9.999),0)
        self.assertEqual(category(10),1)
        self.assertEqual(category(20),2)
        self.assertEqual(medoid(reversed_list:=list(reversed(templates[20]["donors"]))),reversed_list[0])
        for f in causal[4:20]:
            f["displacement"] = 0
        _,_,_,sparse = ledger(days,causal,cells)
        self.assertEqual(sparse[20]["status"],"insufficient_donors")
        self.assertIsNone(sparse[20]["donor"])

    def test_opportunity_precedence(self):
        m = {"entry":36300,"support":True,"eligible":True,"qualifies":True,"segment":36000,"category":0}
        donor = {"segment":36000,"category":1}
        self.assertEqual(missed([m],"B",None,None),"unsupported_template")
        self.assertEqual(missed([m],"B",None,donor),"no_compatible_clock_range")
        self.assertEqual(missed([m],"E",{"entry":36000},None),"earlier_cap")
        self.assertEqual(missed([m|{"qualifies":False}],"E",None,None),"condition_never_true")
        self.assertEqual(missed([m|{"support":False}],"E",None,None),"insufficient_causal_history")

    def test_path_strict_exceedance_and_inclusive_touch(self):
        p = dict.fromkeys(("adverse_bp","favorable","terminal","recovery","range","efficiency"),0)
        p.update(adverse=10,end=36900,duration=15,peak_at=36900,first={str(k):None for k in (5,10,15,20,30)})
        r = {"position":{"distance":10},"admission":{"entry":36000},"risk":{"15":p}}
        metrics = path_metrics([r])["15"]
        self.assertEqual(metrics["strict_exceedance"]["10"],0)
        self.assertEqual(metrics["strike_touch"],1)
        self.assertEqual(metrics["strike_penetration"],0)

    def test_holm_unsupported_and_gate_precedence(self):
        fam = [{"directional_p":.02},{"directional_p":None}]
        correct_family(fam)
        self.assertEqual(fam[0]["holm_p"],.04)
        self.assertEqual(fam[1]["holm_input"],1)
        self.assertIsNone(fam[1]["holm_p"])
        candidate = {"admitted":40,"resolved":40,"known_net":400,"expectancy":10,"low":400}
        payoff = {"joint_resolved_trades":25,"complete_case":{"sessions":110,"mean":15,"ci_low":1,"holm_p":.04},
                  "lower_daily":15}
        risk = {"n":30,"p95_bp_delta":4.99,"gt20_delta":{"mean":.099},
                "rapid_delta":{"mean":-.05},"mean_delta":{"sessions":20,"mean":-2,"ci_high":-.01,"holm_p":.04,
                "chronology":{"early":{"mean":-1},"mid":{"mean":-1}}}}
        good = {"payoff":payoff,"risk":risk,"conservative":{"known":1}}
        ps = [{"known_net":1},{"known_net":1}]
        self.assertEqual(verdict(candidate,ps,{"A":good,"B":good})["verdict"],"V01")
        self.assertEqual(verdict(candidate,ps,{"A":good,"B":good|{"conservative":{"known":-1}}})["verdict"],"V04")
        self.assertEqual(verdict(candidate,ps,{"A":good,"B":good|{"payoff":payoff|{"joint_resolved_trades":24}}})["verdict"],"V05")

    def test_stage_guard_precedes_future_archive(self):
        with patch("call_displacement_outcomes.frozen", side_effect=ValueError("freeze required")), \
                patch("call_displacement_outcomes.verified") as source:
            with self.assertRaisesRegex(ValueError,"freeze required"):
                run()
            source.assert_not_called()
