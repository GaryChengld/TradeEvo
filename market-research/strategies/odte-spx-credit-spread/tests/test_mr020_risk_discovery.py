"""MR020 causal paths, exact boundaries, registered matches and retrospective state checks."""

from pathlib import Path
import json
import unittest

from pattern_discovery.stats import BlockSummary, holm
from risk_discovery_market import completed_range, exposure, match, path, taxonomy
from risk_discovery_join import consume, opp_state, ratio, risk_state

ROOT=Path(__file__).resolve().parents[1]


def fixture():
    grid={}
    for i,t in enumerate(range(36000,38101,300)):
        grid[t]={"at":t+10,"candle":{"high":110+i,"low":90-i,"spx":100+i}}
    return grid


class Market(unittest.TestCase):
    def test_pcv2_contract(self):
        cfg=json.loads((ROOT/"studies/MR019-S01-unconstrained-target-credit/pcv2.json").read_text())
        self.assertEqual((cfg["width"],cfg["minimum_distance"],cfg["target_credit"],cfg["credit_band"]),
                         (10,None,1.10,[1,1.20]))

    def test_contiguous_and_availability(self):
        g=fixture()
        self.assertEqual(completed_range(g,36600,10,36610),24)
        self.assertIsNone(completed_range(g,36600,10,36609))
        self.assertIsNone(completed_range(g,36300,10,36310))
        g.pop(36300)
        self.assertIsNone(completed_range(g,36600,10,36610))

    def test_path_direction_anchor_and_strict_exceedance(self):
        g=fixture()
        g[36000]["candle"]["high"]=900
        self.assertEqual(path(g,36010,36310,100,"CALL")["adverse"],11)
        self.assertEqual(path(g,36010,36310,100,"PUT")["favorable"],11)
        g[36300]["candle"]["low"]=90
        q=path(g,36010,36310,100,"PUT")
        self.assertEqual(q["adverse"],10)
        self.assertIsNone(q["first"]["10"])
        self.assertIsNone(path(g,36010,36311,100,"PUT"))

    def test_path_taxonomy_precedence(self):
        a={"adverse":12}
        b={"adverse":18,"favorable":12,"terminal":-1,"closes_adverse":5}
        self.assertEqual(taxonomy(a,b),"P06")
        self.assertEqual(taxonomy(a,b|{"favorable":3}),"P02")
        self.assertEqual(taxonomy(a,b|{"favorable":3,"terminal":12}),"P03")
        self.assertEqual(taxonomy(None,b),"P08")

    def test_location_and_displacement_boundaries(self):
        f={"location":.25,"dynamics":{"PUT":{"displacement_30":10},"CALL":{"displacement_30":9.99}}}
        self.assertTrue(exposure(f,"PUT","C02"))
        self.assertIsNone(exposure(f,"CALL","C02"))
        self.assertTrue(exposure(f,"PUT","C01"))
        self.assertFalse(exposure(f,"CALL","C01"))

    def test_matching_knownness_and_reuse(self):
        a={"day":"2026-04-01","segment":1,"entry":36010,"range":10}
        b=[a|{"entry":t,"range":x} for t,x in ((36310,11),(36610,None),(36910,10))]
        p=match([a,a|{"entry":37210}],b,[lambda r:r["range"]])
        self.assertEqual([x["reference"] for x in p],[36910,36910])
        self.assertEqual(match([a],b[1:2],[lambda r:r["range"]]),[])

    def test_bootstrap_and_holm(self):
        b=BlockSummary(["2026-04-01","2026-04-02"])
        self.assertEqual(b.weights.shape,(2000,2))
        rows=[{"p_normal_block":.01},{"p_normal_block":.02}]
        holm(rows)
        self.assertEqual(rows[0]["holm_p"],.02)


class Joined(unittest.TestCase):
    def test_inclusive_touch_and_strict_penetration(self):
        p={"side":"PUT","distance":25}
        h={"adverse":25,"terminal":-2,"steps":[[1,12.5,-2],[2,25,-2]]}
        result=consume(h,p)
        self.assertTrue(result["touch"])
        self.assertFalse(result["cross"])
        self.assertEqual(result["first"]["0.5"],1)
        self.assertLess(result["current"],0)

    def test_unknown_ratios_and_state(self):
        self.assertIsNone(ratio(1,0))
        self.assertIsNone(ratio(1,None))
        self.assertEqual(risk_state(False,True),"D1")
        self.assertEqual(risk_state(True,False),"D2")
        self.assertEqual(risk_state(None,False),"D5")
        self.assertEqual(opp_state(True,True),"O01")
        self.assertEqual(opp_state(False,None),"O05")
