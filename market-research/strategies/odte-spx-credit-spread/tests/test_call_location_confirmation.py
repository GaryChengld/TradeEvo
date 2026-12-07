"""Synthetic MR039 tests. No historical, sealed, prospective or economic content."""
from datetime import date, timedelta
import unittest
from unittest.mock import patch

import numpy as np

from call_location_confirmation import (attach, calendar_plan, causal_matches, cohort_lock, describe,
                                        exposure_status, features_at, fixed_paths, membership)
from call_location_power import block_variance, circular_indices, plan, scheduled_count
from call_location_readiness import MR028, market_read, opened_profile
from multi_horizon_matches import diff, slr
from pattern_discovery.stats import BlockSummary
from phase1.data import clock


START = clock("10:00")


def mark(t, close=107.5, low=100., high=110., delay=10):
    return {"at":t+delay,"candle":{"spx":close,"low":low,"high":high}}


def minutes_grid(start, stop):
    return {t:mark(t) for t in range(start,stop+1,300)}


def feature(minutes, loc, r15=5., r30=10., day="2000-01-03"):
    t = START+minutes*60
    return {"day":day,"nominal":t,"entry":t+10,"segment":START,
            "location":loc,"ranges":{"15":r15,"30":r30}}


class FeatureTests(unittest.TestCase):
    def test_exact_boundaries_and_zero_range(self):
        self.assertIs(membership({"location":.75},"C02"),True)
        self.assertIs(membership({"location":.25},"C02"),None)
        self.assertIs(membership({"location":.250001},"C02"),False)
        self.assertIs(membership({"location":.749999},"C02"),False)
        self.assertIsNone(features_at("2000-01-03",START,{START:mark(START,110.,110.,110.)})["location"])

    def test_causal_observed_extrema_and_incomplete_opening(self):
        grid = minutes_grid(clock("09:30"),clock("10:05"))
        grid.pop(clock("09:35"))
        grid[clock("10:05")] = mark(clock("10:05"),101.,50.,200.)
        grid[clock("09:40")] = mark(clock("09:40"),101.,50.,200.,delay=2000)
        r = features_at("2000-01-03",START,grid)
        self.assertEqual((r["session_high"],r["session_low"],r["location"]),(110.,100.,.75))
        self.assertFalse(r["opening_complete"])
        self.assertEqual(r["ranges"]["15"],10.)
        self.assertIsNone(r["ranges"]["30"])

    def test_fixed_horizons_exclude_anchor_and_keep_gaps(self):
        grid = minutes_grid(clock("09:30"),clock("12:00"))
        grid[START] = mark(START,107.5,50.,300.)
        f = features_at("2000-01-03",START,grid)
        paths = fixed_paths(f,grid,clock("16:00"))
        self.assertTrue(describe(paths)["slr"])
        self.assertEqual(paths["15"]["adverse"],2.5)
        grid.pop(clock("10:20"))
        paths = fixed_paths(f,grid,clock("16:00"))
        self.assertIsNone(paths["30"])
        self.assertIsNone(describe(paths)["slr"])
        grid[clock("10:05")] = mark(clock("10:05"),107.5,100.,113.)
        self.assertIs(describe(fixed_paths(f,grid,clock("16:00")))["slr"],False)

    def test_exact_slr_limits_and_early_close(self):
        grid = minutes_grid(clock("09:30"),clock("12:00"))
        for minute,limit in ((15,5),(30,10),(60,15),(120,20)):
            at=START+minute*60
            grid[at]=mark(at,107.5,100.,107.5+limit)
        f=features_at("2000-01-03",START,grid)
        self.assertTrue(describe(fixed_paths(f,grid,clock("12:00")))["slr"])
        early=fixed_paths(f,grid,clock("11:00"))
        self.assertIsNone(early["120"])
        self.assertIsNone(describe(early)["slr"])


class MatchingTests(unittest.TestCase):
    def test_inclusive_calipers_time_tie_and_reference_reuse(self):
        refs = [feature(0,.5,10.,15.),feature(10,.5,10.,15.),feature(15,.5)]
        refs[-1]["segment"] = START+900
        exposures = [feature(5,.8),feature(10,.8,r30=None)]
        a,b,m = causal_matches([*refs,*exposures])
        self.assertEqual((len(a),len(b),len(m)),(1,3,1))
        self.assertEqual(m[0]["reference"],START+10)
        self.assertEqual(m[0]["range_gaps"],[-5.,-5.])
        rows = [feature(0,.5),feature(5,.8),feature(10,.8)]
        self.assertEqual([p["reference"] for p in causal_matches(rows)[2]],[START+10]*2)

    def test_match_is_fixed_before_future_support(self):
        source = [feature(0,.5),feature(5,.8),feature(10,.5,r30=11.)]
        _,_,matches = causal_matches(source)
        d = source[0]["day"]
        index = {(d,r["entry"]):{"day":d,"entry":r["entry"],
                 "label":{"complete":i!=0,"slr":True if i!=0 else None}} for i,r in enumerate(source)}
        links,_,ledger = attach(matches,index)
        self.assertFalse(ledger[0]["paired_complete"])
        self.assertEqual(ledger[0]["reference"],source[0]["entry"])
        self.assertEqual(diff(links,slr,BlockSummary([d]))["pairs"],0)

    def test_equal_date_weighting(self):
        dates=["2026-04-01","2026-04-02"]
        row=lambda d,b:{"day":d,"label":{"complete":True,"slr":b}}
        links=[(row(dates[0],True),row(dates[0],False))]*3+[(row(dates[1],False),row(dates[1],False))]
        result=diff(links,slr,BlockSummary(dates))
        self.assertEqual(result["mean"],.5)
        self.assertEqual(result["pooled"],.75)


class PlanningAndScopeTests(unittest.TestCase):
    def test_circular_blocks_power_and_fixed_schedule(self):
        self.assertEqual(circular_indices(8,5)[-1].tolist(),[7,0,1,2,3])
        self.assertAlmostEqual(block_variance(np.array([1.,-1.]*8),5),.2)
        self.assertGreater(scheduled_count(.5,.10,.9),scheduled_count(.5,.10,.8))
        daily=[{"supported_pairs":2 if i%4 else 0,"effect":(.1 if i%2 else .2) if i%4 else None}
               for i in range(40)]
        first=plan(daily)
        self.assertEqual(first,plan(daily))
        self.assertEqual(first["matching_yield"],.75)
        self.assertEqual(first["fixed_scheduled_sessions"]%30,0)
        self.assertGreater(first["scenarios"]["conservative"]["scheduled_variance"],
                           first["scenarios"]["observed"]["scheduled_variance"])

    def test_protected_and_economic_artifacts_rejected_before_io(self):
        # A synthetic, well-formed scope reaches the actual membership guard.
        dates=[(date(2026,4,1)+timedelta(days=i)).isoformat() for i in range(147)]+["2026-11-24"]
        with patch("call_location_readiness.market_profile") as profile, patch("call_location_readiness.artifact") as read:
            with self.assertRaises(ValueError):
                opened_profile("2026-11-25",dates,{"2026-11-25": {"synthetic": True}})
            with self.assertRaises(ValueError):
                market_read(MR028,None,"economic-ledger.jsonl.gz")
            with self.assertRaises(ValueError):
                market_read("MR038",None,"primary.json")
            profile.assert_not_called()
            read.assert_not_called()

    def test_inventory_never_infers_untouched_from_seal(self):
        status=lambda **kw:exposure_status(**({"exposed":False,"sealed":False,"future":False,
                                              "verified_nonexposure":False}|kw))
        self.assertEqual(status(sealed=True,verified_nonexposure=True),"SEALED_HOLDOUT")
        self.assertEqual(status(exposed=True,sealed=True),"EXPLORATORY_EXPOSED")
        self.assertEqual(status(),"EXPOSURE_UNKNOWN")
        self.assertEqual(status(future=True),"PROSPECTIVE_NOT_ENROLLED")
        self.assertEqual(status(verified_nonexposure=True),"UNTOUCHED_CANDIDATE")

    def test_fixed_enrollment_and_no_replacement_or_interim_release(self):
        one,two,three,four = [date(2030,1,d) for d in (2,3,4,7)]
        calendar=[date(2029,12,31),one,two,three,four]
        with self.assertRaises(ValueError):
            calendar_plan(date(2029,12,31),False,calendar,3)
        slots=calendar_plan(date(2029,12,31),True,calendar,3)
        self.assertEqual(slots,[one,two,three])
        with self.assertRaises(ValueError):
            cohort_lock(slots,{one:"CAPTURED"},two)
        with self.assertRaises(ValueError):
            cohort_lock(slots,{four:"REPLACEMENT"},four)
        self.assertEqual(cohort_lock(slots,{one:"CAPTURED",two:"EMERGENCY_CLOSURE"},three),
                         [(one,"CAPTURED"),(two,"EMERGENCY_CLOSURE"),(three,"MISSING")])
