"""Regression coverage for PCV2 selection, unchanged-leg lineage and replay accounting."""

from copy import deepcopy
from itertools import product
import json
from math import nextafter, inf
from pathlib import Path
import unittest

from pattern_discovery.stats import BlockSummary
from phase1.scan import Mark
from practical_selection import NO_BAND, UNAVAILABLE, choose, enumeration, geometry, position, pricing_settings
from unconstrained_analysis import contractual, difference_bounds, group_label, schedule_compare, schedule_payoff, windows_for
from unconstrained_selection import otm_grid, select
from unconstrained_valuation import ratio, same_geometry

ROOT=Path(__file__).resolve().parents[1]
CFG=json.loads((ROOT/"studies/MR019-S01-unconstrained-target-credit/pcv2.json").read_text())
OLD=json.loads((ROOT/"studies/MR019-practical-credit-construction/pcv1.json").read_text())
SETTINGS=pricing_settings(json.loads((ROOT/"config/phase-01.json").read_text()))
DAY="2026-04-01"
MARK=Mark(36010,6800.0,18.0,36000)


def fixture(outer=1.08,inner=1.09,side="PUT"):
    permit,within=enumeration(MARK.spot,side,OLD)
    def quote(s,c):
        return geometry(s,side,10)|{"baseline_credit":c,"raw_credit":c+.025,"executable":c>0}
    grid=[quote(s,outer if i==0 else 0) for i,s in enumerate(permit)]
    small=[quote(s,inner if i==0 else 0) for i,s in enumerate(within)]
    p,_,n=choose(grid,MARK.spot,side,OLD)
    source={"day":DAY,"entry":MARK.at,"nominal":MARK.stamp,"spot":MARK.spot,"side":side,
            "width":10,"vix":MARK.vix,"pricing_supported":True,"position":None,
            "status":NO_BAND,"n_in_band":n}
    if p:
        source.update(position=position(DAY,MARK,p,OLD,SETTINGS,"legacy","test","PCV1"),status="constructed")
    return source,{"permitted":grid,"distance_diagnostic":small}


def pick(source,grid):
    return select(source,grid,CFG,OLD,SETTINGS,"new","test")


class CandidateSelection(unittest.TestCase):
    def test_confirmation_and_atm(self):
        self.assertEqual(CFG["width"],10)
        self.assertIsNone(CFG["minimum_distance"])
        for side,s,n in (("PUT",6795,6770),("CALL",6805,6830)):
            strikes,anchor=otm_grid(MARK.spot,side,CFG)
            self.assertEqual(strikes[0],s)
            self.assertEqual(anchor,n)
            self.assertNotIn(6800,strikes)
            self.assertEqual(abs(strikes[-1]-anchor),500)

    def test_between_grid_and_decimal_sides(self):
        for spot in (6800.04,nextafter(6800.0,inf)):
            self.assertEqual(6800,otm_grid(spot,"PUT",CFG)[0][0])
            self.assertEqual(6805,otm_grid(spot,"CALL",CFG)[0][0])
        for spot in (6799.96,nextafter(6800.0,0)):
            self.assertEqual(6795,otm_grid(spot,"PUT",CFG)[0][0])
            self.assertEqual(6800,otm_grid(spot,"CALL",CFG)[0][0])

    def test_bounded_superset(self):
        for side,x in product(("PUT","CALL"),(6800.0,6800.01,6799.99)):
            values,anchor=otm_grid(x,side,CFG)
            allowed,inner=enumeration(x,side,OLD)
            self.assertEqual(set(values),set(allowed+inner))
            self.assertEqual(values[-1],allowed[-1])
            self.assertEqual(anchor,allowed[0])

    def test_inclusive_tie_and_identical_outcome_identity(self):
        for side in ("PUT","CALL"):
            old,tape=fixture(1.0,1.20,side)
            picked,_=pick(old,tape)
            self.assertEqual("G01",picked["transition"])
            self.assertTrue(same_geometry(picked["position"],old["position"]))
            self.assertNotEqual(picked["position"]["position_id"],old["position"]["position_id"])
            self.assertTrue(picked["position"]["conservative_eligible"])

    def test_adds_and_changes_inner(self):
        new,_=pick(*fixture(.99,1.09))
        changed,_=pick(*fixture(1.19,1.09))
        self.assertEqual(("G03","G02"),(new["transition"],changed["transition"]))
        self.assertLess(changed["position"]["distance"],30)
        self.assertLessEqual(changed["position"]["credit_deviation"],changed["pcv1"]["credit_deviation"])

    def test_rejects_incomplete_or_tampered_quotes(self):
        old,book=fixture()
        altered=deepcopy(book)
        altered["permitted"].pop()
        with self.assertRaises(ValueError):
            pick(old,altered)
        altered=deepcopy(book)
        altered["permitted"][0]["baseline_credit"]=1.18
        with self.assertRaises(ValueError):
            pick(old,altered)

    def test_missing_and_infeasible_remain_distinct(self):
        old,grid=fixture(.99,1.21)
        empty,_=pick(old,grid)
        self.assertEqual("G04",empty["transition"])
        unknown,_=pick(old|{"pricing_supported":False,"status":UNAVAILABLE,"position":None,"vix":None},None)
        self.assertEqual("G05",unknown["transition"])
        self.assertIsNone(unknown["position"])

    def test_unconsumed_future_payoff_cannot_change_selection(self):
        a,b=fixture()
        result,_=pick(a,b)
        rival,_=pick(a|{"future_payoff":5000.0},b|{"future_payoff":-5000.0})
        self.assertEqual(result,rival)


class BufferAndReplay(unittest.TestCase):
    def test_buffer_requires_positive_known_history(self):
        self.assertIsNone(ratio(35,None))
        self.assertIsNone(ratio(35,0))
        self.assertEqual(ratio(35,20),1.75)
        self.assertEqual(group_label({"position":{"distance":30}}),"at_least30")

    def test_only_known_no_positions_become_zero(self):
        unresolved={"assessment_status":"missing_exit_mark","credit":1.10,"max_risk":890,"pnl":None}
        self.assertIsNone(schedule_payoff("missing_exit_mark",unresolved))
        self.assertIsNone(schedule_payoff(UNAVAILABLE,unresolved))
        self.assertEqual(schedule_payoff(NO_BAND,unresolved),0)
        self.assertEqual(contractual(unresolved,None,"baseline"),(-892,108.00000000000001))

    def test_shared_unresolved_outcome_cancels_only_for_identical_archived_path(self):
        self.assertEqual(difference_bounds(-890,110,-890,110,True),(0,0))
        self.assertEqual(difference_bounds(-890,110,-890,110,False),(-1000,1000))

    def test_replay_contribution_reconciles(self):
        dates=[DAY,"2026-04-02"]
        rows=[{"day":dates[0],"new_daily":70.0,"reference_daily":0.0,"category":"G03","floor":70.0,"ceiling":70.0},
              {"day":dates[1],"new_daily":None,"reference_daily":10.0,"category":"unsupported_or_unresolved",
               "floor":-800.0,"ceiling":100.0}]
        blocks=BlockSummary(dates)
        d=schedule_compare(rows,blocks)
        self.assertEqual(blocks.weights.shape,(2000,2))
        self.assertEqual(d["known_difference"],60)
        self.assertEqual(d["bounded_difference"],[-730,170])
        self.assertEqual(d["complete_days"],1)

    def test_unavailable_breaks_contiguous_windows(self):
        g=[]
        for i in range(5):
            t=36010+300*i
            p=None if i==2 else {"position_id":str(i)}
            g.append({"day":DAY,"entry":t,"nominal":t-10,"side":"PUT","width":10,"position":p,
                      "status":UNAVAILABLE if not p else "constructed","result":
                      {"class":"robust","pricing":{"baseline":{"status":"favorable"}}} if p else None})
        w,z=windows_for(g)
        self.assertEqual([r["marks"] for r in w],[2,1,2])
        self.assertEqual(len(z),2)
        self.assertTrue(all(r["stable"] for r in z))
