"""Protect archived identity, hindsight labeling, and session aggregation in MR015."""

from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from xml.etree.ElementTree import parse
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from daily_structure_analysis import conditional, cost, decomposition, risk, verdict
from daily_structure_atlas import aggregate_chart
from daily_structure_labels import archive_day, capacity, representatives, window_records
from market_context.analysis import POLICY, SIDES, SPREADS
from pattern_discovery.stats import BlockSummary
from run_mr015 import run

DAY="2026-04-01"
T=36010


def row(step, status="favorable", pnl=24, mae=13, stop=900):
    at=T+step*300
    valid=status!="unassessable"
    frame={"status":status,"pnl":pnl if valid else None,"mae":mae if valid else None,
           "valid_exit":valid,"assessable":valid,"exit_second":at+stop if valid else None,
           "profitable":int(pnl>0) if valid else None,"losing":int(pnl<0) if valid else None,
           "favorable":int(status=="favorable") if valid else None,"reason":"profit_target","stop":0,
           "mfe_dollars":15 if valid else None,"holding_minutes":stop/60 if valid else None,
           "return_on_risk":.2 if valid else None,"entry_credit_points":2.1 if valid else None}
    return {"day":DAY,"entry":at,"nominal":at-10,"candidate_id":str(step),"side":"CALL","spread":"d10w10",
            "original_zone":None,"short":101,"long":111,"outcomes":{
            "baseline":frame.copy(),"conservative":frame.copy(),"robust":0,"stable_robust":0,"isolated_robust":0,
            "paired":valid,"class":"baseline_only_failure" if valid else "unassessable"}}


class DiscoveryTests(unittest.TestCase):
    def test_separate_unknown_and_missing_mark_break_windows(self):
        rows=[row(0),row(1),row(2,"unassessable"),row(3),row(5),row(6,"unfavorable",-41)]
        groups=list(window_records(rows))
        self.assertEqual([w["marks"] for w in groups],[2,1,1,1,1])
        self.assertEqual([w["status"] for w in groups],["favorable","unassessable","favorable","favorable","unfavorable"])
        self.assertEqual(groups[0]["representative"],"0")
        self.assertEqual(groups[1]["pricing"]["baseline"]["pnl"],{"n":0})

    def test_fixed_ranking_ties_and_absence(self):
        rows=[row(0,pnl=30,mae=20),row(1,pnl=30,mae=10),row(2,pnl=30,mae=10),
              row(3,"unfavorable",-90),row(4,"unfavorable",-10),row(5,"unfavorable",-40)]
        picks=representatives(rows,list(window_records(rows)))
        self.assertEqual(picks,{"R01":"0","R02":"1","R03":"1","R04":None,"R05":"3","R06":"5"})

    def test_disjoint_windows_and_exit_equality(self):
        rows=[row(0,stop=600),row(1,"unassessable"),row(2,stop=600)]
        list(window_records(rows))
        result=capacity(rows,"favorable")
        self.assertEqual(result["witness"],["0","2"])
        self.assertTrue(result["two"])
        rows[0]["outcomes"]["baseline"]["exit_second"]+=1
        self.assertEqual(capacity(rows,"favorable")["holding_overlap_blocks_all_pairs"],1)

    def test_archived_winner_and_zone_preserved_exactly(self):
        given={"assessable":True,"ambiguous":False,"exit_second":T+900,"reason":"profit_target","net_pnl_dollars":80,
               "hold_minutes":15,"mae_dollars":20,"mfe_dollars":100,"return_on_risk":.2}
        records=[{"policy_key":"D","policy":POLICY,"date":DAY,"side":s,"spread":w,"spot":1000,
                  "entry_second":T,"candidate_id":f"{s}/{w}","short":1020,"long":1030,
                  "clocks":{"0":{"class":"stable_robust" if s=="CALL" else "baseline_only_failure",
                                 "baseline":{"status":"favorable","event":given,"credit_points":2.5},
                                 "conservative":{"status":"favorable" if s=="CALL" else "unfavorable","event":given,"credit_points":2}}}}
                 for s in SIDES for w in SPREADS]
        zone={"scope":"primary","clock":"0","policy_key":"D","zone_id":"parent-zone","side":"CALL","stable":True,"day":DAY,
              "candidate_ids":[r["candidate_id"] for r in records if r["side"]=="CALL"]}
        archive={"candidates":records,"zones":[zone]}
        schedule=[{"entry":T,"spot":1000,"nominal":T-10}]
        labels,zones=archive_day(DAY,schedule,archive)
        self.assertEqual(zones,[zone])
        self.assertEqual(sum(r["original_zone"]=="parent-zone" for r in labels),3)
        self.assertEqual(labels[0]["outcomes"]["baseline"]["mfe_dollars"],100)
        wrong=deepcopy(archive)
        wrong["candidates"][0]["spot"]+=1
        with self.assertRaisesRegex(ValueError,"provenance"):
            archive_day(DAY,schedule,wrong)
        wrong=deepcopy(archive)
        wrong["zones"][0]["candidate_ids"].pop()
        with self.assertRaisesRegex(ValueError,"zone"):
            archive_day(DAY,schedule,wrong)

    def test_leave_feature_out_and_clock_calipers(self):
        a={"segment":36000,"entry":T,"return_5m_bp":30,"range_15m_bp":100,"vwap_distance_bp":3,
           "efficiency_15m":.9,"or_state":"L"}
        b=a|{"entry":T+300,"return_5m_bp":5,"range_15m_bp":5,"efficiency_15m":0}
        self.assertIsNone(cost(a,b,"C",None))
        self.assertAlmostEqual(cost(a,b,"D","stabilization"),1/3)
        self.assertIsNone(cost(a,b|{"segment":36900},"C","stabilization"))

    def test_equal_date_reversal_and_holm_eligibility(self):
        days=[DAY,"2026-04-02","2026-04-03"]
        rows=[{"day":DAY,"x":5}]*20+[{"day":days[1],"x":-6},{"day":days[2],"x":-6},{"day":days[2],"x":None}]
        result=conditional(rows,lambda r:r["x"])
        self.assertGreater(result["candidate_weighted"],0)
        self.assertLess(result["equal_date"],0)
        self.assertTrue(decomposition(result,{"by_date":{}},BlockSummary(days))["weighting_reversal"])
        self.assertEqual(verdict({"sessions":19,"matched_exposed":50}),"insufficient_support")

    def test_directional_risk_and_strict_threshold(self):
        c=row(0)
        p={"up_bp":40,"down_bp":20,"up_points":10,"down_points":5,"duration":30,
           "close_return_bp":5,"low":95,"high":110,"range_points":15,"range_bp":60}
        a,b=risk(c,p),risk(c|{"side":"PUT","short":95},p)
        self.assertEqual(a["adverse_points"],10)
        self.assertFalse(a["gt_10_points"])
        self.assertFalse(b["short_strike_penetration"])
        self.assertEqual(b["signed_return_bp"],5)

    def test_aggregate_chart_handles_missing_nested_support(self):
        group={"population":"favorable_start","example_overlay_ids":[],"aligned_paths":[
            {"offset_minutes":-45,"bp":{"equal_date_distribution":{"n":0}}},
            {"offset_minutes":0,"bp":{"equal_date_distribution":{"n":1,"p05":0,"p95":0,"p25":0,"p75":0,"median":0}}},
        ]}
        with TemporaryDirectory() as tmp:
            dest=Path(tmp)/"paths.svg"
            aggregate_chart(dest,"CALL",[group],{},{},"bp")
            self.assertTrue(parse(dest).getroot().tag.endswith("}svg"))

    def test_option_read_is_after_gate(self):
        with patch("run_mr015.frozen_features",side_effect=ValueError("no freeze")),patch("run_mr015.read_bytes") as reads:
            with self.assertRaisesRegex(ValueError,"no freeze"):
                run()
            reads.assert_not_called()


if __name__=="__main__":
    unittest.main()
