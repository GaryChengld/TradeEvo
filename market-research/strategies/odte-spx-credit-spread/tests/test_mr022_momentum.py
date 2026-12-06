"""MR022 causal calculation and registered discovery invariants."""
import unittest
from unittest.mock import patch

from displacement_features import history_for, rvol, trend, wilder
from location_admission import signal
from momentum_market import (bar_features, classify, expansion, exposure, gates_for, limits, match,
                             momentum_state, running, transitions, velocity)
from momentum_outcomes import run, support_pattern, trajectory


def grid(prices):
    return {35100+i*300:{"at":35110+i*300,
                         "candle":{"low":v,"high":v+3,"spx":v+1,"spy_volume":100+i} if v is not None else None}
            for i,v in enumerate(prices)}


class MomentumFeatures(unittest.TestCase):
    def test_inclusive_quarters(self):
        self.assertTrue(signal(.25,"PUT"))
        self.assertTrue(signal(.75,"CALL"))
        self.assertFalse(signal(.251,"PUT"))
        self.assertFalse(signal(.749,"CALL"))
        self.assertIsNone(signal(None,"PUT"))

    def test_strict_extreme_anchor_and_incomplete_gap(self):
        g=grid([100,100,97,None,97,96,105])
        p=running(g,"PUT")
        c=running(g,"CALL")
        self.assertIsNone(p[35100]["new"])
        self.assertFalse(p[35400]["new"])
        self.assertTrue(p[35700]["new"])
        self.assertFalse(p[36300]["new"])
        self.assertTrue(c[36900]["new"])
        self.assertIsNone(bar_features(g,p,36300,36310,"PUT")["count15"])
        self.assertEqual(bar_features(g,p,35400,35410,"PUT")["extreme_history"],"left_censored")
        self.assertEqual(bar_features(g,p,35700,35710,"PUT")["since"],0)
        self.assertEqual(bar_features(g,p,36300,36310,"PUT")["since"],10)

    def test_exact_nonoverlapping_expansion_and_velocity(self):
        g=grid([100,98,96,94,93,92,91,90])
        p=running(g,"PUT")
        one=bar_features(g,p,36900,36910,"PUT")
        self.assertEqual((one["recent_expansion"],one["prior_expansion"],one["expansion"]),(3,6,"E2"))
        self.assertEqual((one["count15"],one["count30"],one["ratio"]),(3,6,.5))
        self.assertAlmostEqual(one["recent_velocity"],.2)
        self.assertAlmostEqual(one["prior_velocity"],.2)
        gone=bar_features(g,p,36900,36909,"PUT")
        self.assertIsNone(gone["recent_expansion"])
        self.assertIsNone(gone["recent_velocity"])
        self.assertEqual(one,bar_features({t:r for t,r in g.items() if t<=36900},running(g,"PUT"),36900,36910,"PUT"))

    def test_category_boundaries(self):
        self.assertEqual([expansion(a,b) for a,b in ((1,1),(.5,1),(0,1),(1,0),(0,0),(None,0))],
                         ["E1","E2","E3","E4","E5","E6"])
        self.assertEqual([velocity(a,b) for a,b in ((1,1),(.5,1),(0,1),(1,0),(None,0))],
                         ["V1","V2","V3","V4","V5"])
        with self.assertRaises(ValueError):
            expansion(-1,1)
        self.assertEqual(momentum_state("E2","V1",1),"M5")
        self.assertEqual(momentum_state("E1","V2",1),"M5")
        self.assertEqual(momentum_state("E3","V3",0),"M3")
        self.assertEqual(momentum_state("E3","V3",-1),"M4")

    def test_inherited_rsi_and_prior_only_volume(self):
        g=grid(list(range(100,115)))
        self.assertEqual(wilder([100,101,102,103,104,105,106],6)[-1],100)
        self.assertIsNone(wilder([100,101,102,None,103,104,105,106],6)[-1])
        ref=[{k:100 for k in g} for _ in range(20)]
        warm=history_for(g,ref[:-1],"2026-04-01")
        h=history_for(g,ref,"2026-04-01")
        t=max(g)
        self.assertIsNone(warm[t]["relative"])
        self.assertEqual(h[t]["reference_median"],100)
        self.assertEqual(h[t]["relative"],1.14)
        self.assertFalse(trend(t,h)["decline"])
        self.assertEqual(rvol(120,[100]*15+[0]*5,20)["relative"],1.2)
        self.assertIsNone(rvol(120,[100]*14+[0]*6,20)["relative"])

    def test_transitions_do_not_bridge_unknowns(self):
        base={"day":"2026-04-01","side":"PUT","episode":"x","episode_age":0,"location":.1,
              "high":110,"low":100,"since":0}
        found=transitions([base|{"entry":t+10,"nominal":t,"state":s} for t,s in
                           ((36000,"M1"),(36300,"M2"),(36600,"M6"),(36900,"M3"),(37200,"M1"))])
        self.assertEqual([r["event"] for r in found],["M1→M2","M3→M1"])


class MomentumInference(unittest.TestCase):
    def test_caliper_ties_and_reference_reuse(self):
        base={"day":"2026-04-01","side":"PUT","segment":36000,"entry":36600,
              "range15":10.,"range30":30.,"location":.1,"episode":"e","episode_age":5,
              "displacement":12,"recent_velocity":.3,"prior_expansion":3}
        a=base|{"entry":36600}
        earlier=base|{"entry":36300,"range15":15.,"location":.2}
        later=earlier|{"entry":36900}
        out=list(match([a,a|{"entry":36610}],[later,earlier]))
        self.assertEqual([r["reference"] for r in out],[36300,36900])
        self.assertEqual([r["reference"] for r in match([a,a|{"entry":36610}],[earlier])],[36300,36300])
        self.assertEqual(list(match([a],[earlier|{"range15":15.001}])),[])
        self.assertEqual(list(match([a],[earlier|{"episode":"other"}],*limits("H01","episode"))),[])

    def test_secondary_knownness_and_reference_population(self):
        f={"inside":True,"new":False,"velocity":"V2","displacement":10.,"rsi_weakening":3.,"volume_weakening":False}
        self.assertTrue(exposure(f,"H01"))
        self.assertTrue(exposure(f,"H05"))
        self.assertFalse(exposure(f,"H06"))
        self.assertIsNone(exposure(f|{"displacement":9.99},"H05"))
        self.assertIsNone(exposure(f|{"new":None},"H01"))

    def test_practical_threshold_exact_boundary(self):
        v={"sessions":20,"mean":-2,"ci_low":-3,"ci_high":-.1,"chronology":{"A":{"mean":-1},"B":{"mean":-1}}}
        gates=gates_for(30,v,-.05,4.99,.099,.049)
        self.assertTrue(all(gates.values()))
        self.assertEqual(classify(gates,v),"Supported exploratory association")
        self.assertFalse(gates_for(30,v,-.05,5,.099,.049)["tail"])
        self.assertFalse(gates_for(30,v,-.05,4,.10,.049)["tail"])
        self.assertFalse(gates_for(30,v,-.05,4,0,.05)["p"])
        self.assertEqual(classify(gates_for(29,v,-.05,4,0,.049),v),"Insufficient support")

    def test_stage_guard_blocks_outcome_access(self):
        with patch("momentum_outcomes.guard",side_effect=ValueError("freeze required")), \
             patch("momentum_outcomes.verified") as archives:
            with self.assertRaisesRegex(ValueError,"freeze required"):
                run()
            archives.assert_not_called()

    def test_onset_trajectory_never_imputes_preceding_support(self):
        t=36010
        f=dict.fromkeys(("count15","count30","since","recent_expansion","expansion_change","recent_velocity","velocity_change",
                         "rsi6","rsi_weakening","relative_volume","location","range30","displacement","new","state","inside",
                         "high","low","entry"))
        f["count15"]=1
        q=trajectory({("2026-04-01",t,"PUT"):f},"2026-04-01",t,"PUT")
        self.assertIsNone(q["-5"])
        self.assertFalse(any(support_pattern(q)[0]))
        self.assertTrue(support_pattern(q)[3][0])


if __name__=="__main__":
    unittest.main()
