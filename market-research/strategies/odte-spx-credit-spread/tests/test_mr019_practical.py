"""PCV1 construction, exact pairing and lifecycle regressions."""

from pathlib import Path
import json
import math
import unittest

from phase1.scan import Mark
from practical_analysis import attach, count_by_date, pair_row, pairs_summary
from practical_selection import (choose, construction, distance, enumeration, executable, geometry, nearest,
                                 position, pricing_settings)
from practical_valuation import horizon, lifecycle, raw_outcome
from pattern_discovery.stats import BlockSummary

ROOT=Path(__file__).resolve().parents[1]
CFG=json.loads((ROOT/"studies/MR019-practical-credit-construction/pcv1.json").read_text())
PHASE=json.loads((ROOT/"config/phase-01.json").read_text())
PRICE=pricing_settings(PHASE)
DAY="2026-04-01"
MARK=Mark(36010,6030.0,20,36000)
DIRECTIONS=("PUT","CALL")


def quote(short,side="PUT",width=10,c=1.1):
    return {**geometry(short,side,width),"baseline_credit":c,"raw_credit":c+.025,"executable":0<c<width}


def entry(side="PUT"):
    q=quote(nearest(MARK.spot,side,30,5),side)
    return position(DAY,MARK,q,CFG,PRICE,"versioned-example","example","PCV1")


def future(bars):
    return {36000+300*i:{"at":36010+300*i,"candle":{"spx":c,"low":lo,"high":hi}}
            for i,(c,lo,hi) in enumerate(bars)}


def path(*raw):
    return [(36010+300*i,36000+300*i,v,None,None) for i,v in enumerate(raw)]


class PracticalSelection(unittest.TestCase):
    def test_exact_and_rounded_minimum(self):
        for side in DIRECTIONS:
            for spot,want in ((6030.0,30),(6030.01,30.01 if side=="PUT" else 34.99),
                              (6029.99,34.99 if side=="PUT" else 30.01)):
                short=nearest(spot,side,30,5)
                self.assertEqual(0,short%5)
                self.assertEqual(want,float(distance(spot,short,side)))
                self.assertGreaterEqual(distance(spot,short,side),30)
        self.assertEqual(5995,nearest(math.nextafter(6030.0,0),"PUT",30,5))
        self.assertEqual(6065,nearest(math.nextafter(6030.0,math.inf),"CALL",30,5))

    def test_enumeration_bounds_and_width(self):
        for side in DIRECTIONS:
            out,inner=enumeration(6032.,side,CFG)
            self.assertEqual(101,len(out))
            self.assertEqual(500,abs(out[0]-out[-1]))
            self.assertTrue(all(distance(6032.,k,side)>=30 for k in out))
            self.assertTrue(all(0<distance(6032.,k,side)<30 for k in inner))
            for w in (5,10):
                g=geometry(out[0],side,w)
                self.assertEqual(w,abs(g["short_strike"]-g["long_strike"]))

    def test_inclusive_band_and_ties(self):
        for side,shorts in (("PUT",(6000,5995,5990,5985)),("CALL",(6060,6065,6070,6075))):
            q=[quote(s,side,c=c) for s,c in zip(shorts,(1.20,1.00,1.20001,.99999),strict=True)]
            winner,off,count=choose(q,6030.,side,CFG)
            self.assertEqual(2,count)
            self.assertEqual(shorts[1],winner["short_strike"])
            self.assertIn(off["short_strike"],shorts[2:])
            winner,_,_=choose(q+[quote(shorts[2],side,c=1.10)],6030.,side,CFG)
            self.assertEqual(shorts[2],winner["short_strike"])

    def test_unavailable_distinct_from_search_failure(self):
        result,detail=construction(DAY,MARK.at,MARK.stamp,MARK.spot,None,"PUT",10,{},CFG,PRICE,"versioned","example")
        self.assertFalse(result["pricing_supported"])
        self.assertIsNone(detail)
        safe,_=enumeration(MARK.spot,"PUT",CFG)
        req={}
        for s in (*safe,5990,6005,6010,6015,6020,6025):
            for k in (s,s-10):
                req[MARK.request(k,"PUT",1.0)]=k/5
        result,_=construction(DAY,MARK.at,MARK.stamp,MARK.spot,MARK,"PUT",10,req,CFG,PRICE,"versioned","example")
        self.assertEqual("search_bound_or_invalid_tail",result["status"])
        self.assertIsNone(result["position"])
        result,_=construction(DAY,MARK.at,MARK.stamp,MARK.spot,MARK,"PUT",10,
                             {k:0.0 for k in req},CFG,PRICE,"versioned","example")
        self.assertEqual("NO_ELIGIBLE_PRACTICAL_SPREAD",result["status"])

    def test_future_quote_in_archive_cannot_change_construction(self):
        permitted,diagnostic=enumeration(MARK.spot,"PUT",CFG)
        strikes=set(permitted+diagnostic)
        strikes |= {k-10 for k in strikes}
        before={MARK.request(k,"PUT",1.0):1.125 if k==6000 else 0.0 for k in strikes}
        later=Mark(36310,MARK.spot,MARK.vix,36300)
        after={**before,**{later.request(k,"PUT",1.0):10.0 if k==6000 else 0.0 for k in strikes}}
        args=(DAY,MARK.at,MARK.stamp,MARK.spot,MARK,"PUT",10)
        old,_=construction(*args,before,CFG,PRICE,"hash","revision")
        new,_=construction(*args,after,CFG,PRICE,"hash","revision")
        self.assertIsNotNone(old["position"])
        self.assertEqual(old,new)

    def test_stress_identity_and_inherited_validity(self):
        for side in DIRECTIONS:
            p=entry(side)
            self.assertEqual(30.0,p["distance"])
            self.assertAlmostEqual(.85,p["conservative_credit"])
            self.assertTrue(p["conservative_eligible"])
            self.assertFalse(executable(Mark(36010,6030.0,float("nan"),36000),quote(6000),1.1))
            self.assertFalse(executable(MARK,quote(6000),0.0))


class Lifecycle(unittest.TestCase):
    def test_strict_stop_and_inclusive_target(self):
        b=PRICE["baseline"]
        # Raw credit 1.125 -> adjusted 1.10. Raw debit 2.175 -> adjusted 2.20.
        r=raw_outcome(path(1.125,2.175,2.185),10,b,PHASE,57600)
        self.assertEqual("stop_loss",r["event"]["reason"])
        self.assertEqual(36610,r["event"]["exit_second"])
        self.assertAlmostEqual(-113,r["event"]["net_pnl_dollars"])
        t=raw_outcome(path(1.125,.30),10,b,PHASE,57600)
        self.assertEqual("profit_target",t["event"]["reason"])

    def test_overshoot_and_fees(self):
        p=entry()
        g=future([(6030,6029,6031),(6016,6010,6031)])
        frame=lifecycle(path(1.125,2.275),p,"baseline",PRICE["baseline"],PHASE,57600,g,CFG)
        self.assertAlmostEqual(10,frame["stop_overshoot"])
        self.assertAlmostEqual(-122,frame["pnl"])
        self.assertEqual("no_touch",frame["exit_strike_order"])

    def test_unknown_retains_null(self):
        p=entry()
        frame=lifecycle(path(1.125),p,"baseline",PRICE["baseline"],PHASE,57600,{},CFG)
        self.assertEqual("missing_exit_mark",frame["assessment_status"])
        self.assertIsNone(frame["pnl"])
        self.assertIsNone(frame["exit_reason"])

    def test_buffer_touch_penetration_and_gap(self):
        for side,history in (("PUT",[(6030,6029,6031),(6020,6000,6040),(6015,5999,6041)]),
                             ("CALL",[(6030,6029,6031),(6040,6020,6060),(6045,6019,6061)])):
            g=future(history)
            r=horizon(g,entry(side),36610,CFG["risk_distances"])
            self.assertEqual(36310,r["short_touch_at"])
            self.assertEqual(36610,r["short_cross_at"])
            self.assertEqual(36610,r["strict_exceedance"]["30"])
            self.assertAlmostEqual(.5,r["consumption"])
            g.pop(36300)
            self.assertIsNone(horizon(g,entry(side),36610,CFG["risk_distances"]))


class Population(unittest.TestCase):
    def test_equal_date_and_date_blocks(self):
        a=[{"day":DAY,"pay":1} for _ in range(3)]+[{"day":"2026-04-02","pay":-1}]
        v=count_by_date(a,lambda r:r["pay"])
        self.assertEqual(0,v["equal_date"])
        self.assertEqual(.5,v["weighted"])
        b=BlockSummary([DAY,"2026-04-02"])
        self.assertEqual((2000,2),b.weights.shape)
        common={"pnl":10.0,"assessment_status":"resolved","exit_reason":"profit_target"}
        absent={"pnl":None,"assessment_status":"unresolved"}
        pair=pair_row(DAY,36010,6030,common,absent,30,35,None,None)
        self.assertIsNone(pair["metrics"]["pnl"])
        self.assertEqual(0,pairs_summary([pair],b)["resolved_pairs"])

    def test_window_unknown_and_width_isolation(self):
        rows=[]
        computed={}
        context={}
        for side in DIRECTIONS:
            for w in (5,10):
                for i in range(4):
                    t=36010+i*300
                    pid=f"{side}-{w}-{i}"
                    position_={"position_id":pid} if i!=2 else None
                    rows.append({"day":DAY,"entry":t,"nominal":t-10,"side":side,"width":w,
                                 "position":position_,"status":"constructed" if position_ else "NO_ELIGIBLE_PRACTICAL_SPREAD"})
                    if position_:
                        computed[pid]={"pricing":{"baseline":{"status":"favorable"}},"class":"robust"}
                    context[DAY,t]={}
        _,windows,zones=attach(rows,computed,context,[DAY])
        self.assertEqual(12,len(windows))
        self.assertEqual(4,sum(z["stable"] for z in zones))
        self.assertTrue(all(group["width"]==int(group["positions"][0].split("-")[1]) for group in zones))
