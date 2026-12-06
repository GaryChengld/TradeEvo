"""Regression tests for MR025's causal boundaries and archive arithmetic."""
import unittest
from unittest.mock import patch

from post_entry_analysis import run
from post_entry_lifecycle import (cash_components, competing, intervals, margin_components, recovery,
                                  scenario_state, stop_accounting, stop_class)
from post_entry_market import COLUMNS, band, dynamics, geometry_path, ratio, recovery_rows
from post_entry_warning import confusion, matched, next_stop, still_open, warning_group


def market(rows):
    return {35400+i*300:{"at":35410+i*300,"candle":{"spx":close,"low":low,"high":high}}
            for i,(close,low,high) in enumerate(rows)}


def position(side):
    return {"entry":35410,"nominal":35400,"side":side,"spot":100,"short":110 if side=="CALL" else 90,
            "long":120 if side=="CALL" else 80,"distance":10}


class PostEntryRiskTest(unittest.TestCase):
    def test_buffer_identity_direction_and_unclipped_ratios(self):
        grid = market([(100,80,130),(113,104,115),(96,95,110)])
        obs = {r["at"]:(5,0,15,None) for r in grid.values()}
        xs = [dict(zip(COLUMNS,r)) for r in dynamics(grid,position("CALL"),36010,obs)]
        self.assertEqual((xs[0]["clearance"],xs[0]["net"],xs[0]["peak"]),(-3,1.3,1.5))
        self.assertEqual((xs[1]["clearance"],xs[1]["net"],xs[1]["peak"]),(14,-.4,1.5))
        self.assertIsNone(xs[0]["ratio30"])
        self.assertAlmostEqual(xs[1]["d5"],-1.7)
        low = market([(100,90,110),(87,85,96),(104,100,105)])
        xs = [dict(zip(COLUMNS,r)) for r in dynamics(low,position("PUT"),36010,obs)]
        self.assertEqual((xs[0]["clearance"],xs[0]["net"],xs[0]["peak"]),(-3,1.3,1.5))
        self.assertEqual(xs[1]["net"],-.4)
        with self.assertRaises(ValueError):
            dynamics(grid,position("CALL")|{"distance":0},36010,obs)

    def test_contiguous_availability_and_anchor_exclusion(self):
        grid = market([(100,20,200),(103,96,106),(104,98,111)])
        p = position("CALL")
        v = geometry_path(grid,p,36010)
        self.assertEqual(v["adverse"],11)
        self.assertEqual(v["touch_at"],36010)
        self.assertEqual(v["penetration_at"],36010)
        v = geometry_path(grid,p,35710)
        self.assertIsNone(v["touch_at"])
        del grid[35700]
        self.assertIsNone(geometry_path(grid,p,36010))
        self.assertEqual(dynamics(grid,p,36010,{}),[])
        self.assertIsNone(geometry_path(grid,p,36000))

    def test_touch_and_ambiguity(self):
        p = position("CALL")
        grid = market([(100,90,140),(108,102,110),(107,102,111)])
        touch = geometry_path(grid,p,35710)
        self.assertEqual(touch["touch_at"],35710)
        self.assertIsNone(touch["penetration_at"])
        h = {"short_cross_at":36010,"short_touch_at":35710,"terminal_clearance_points":3}
        self.assertEqual(stop_class(h,36010),"G4")
        self.assertEqual(stop_class(h|{"terminal_clearance_points":-1},36010),"G1")
        self.assertEqual(stop_class(h|{"short_cross_at":None},36010),"G2")
        self.assertEqual(stop_class(h|{"short_cross_at":None,"short_touch_at":None},36010),"G3")
        self.assertEqual(stop_class(None,36010),"G5")

    def test_bands_and_recovery(self):
        self.assertEqual([band(x) for x in (-.01,0,.25,.5,.75,1,1.2,None)],
                         ["B0","B1","B2","B3","B4","B5","B5","B6"])
        self.assertIsNone(ratio(1,0))
        self.assertEqual(ratio(-10,5),-2)
        grid = market([(100,100,100),(101,99,106),(106,104,109),(113,111,115),(97,96,100)])
        steps = dynamics(grid,position("CALL"),36610,{r["at"]:(5,5,15,None) for r in grid.values()})
        p = recovery_rows(steps)
        self.assertEqual((p["0.5"]["first"],p["0.5"]["restored_at"],p["0.5"]["reexpanded_at"]),(35710,35710,36010))
        self.assertIsNotNone(p["1.0"]["restored_at"])

    def test_post_stop_uses_next_bar_and_deadline_truncation(self):
        grid = market([(100,70,180),(108,95,175),(101,99,110),(111,104,115)])
        p = position("CALL")
        before = {"stop":35710,"penetrated":True,"adverse":75}
        result = recovery(p,before,{"deadline":{"touch_at":35710}},grid,36310)
        self.assertEqual(result["5"]["adverse"],2)
        self.assertTrue(result["5"]["R3_close"])
        self.assertFalse(result["5"]["R4_close"])
        self.assertTrue(result["5"]["R4_ohlc"])
        self.assertFalse(result["15"]["supported"])
        self.assertEqual(result["deadline"]["first_post_stop_penetration"],36310)

    def test_strict_stop_and_fee_accounting(self):
        p = {"entry":36010,"position_id":"ID","baseline_credit":1.1}
        base = {"candidate_id":"ID/baseline","scenario":"baseline","credit":1.1,"explicit_fee":2,
                "planned_stop":110,"planned_target":77,"max_risk":890,"resolved":True,"exit_reason":"stop_loss"}
        stop = base | {"exit_event":{"exit_second":36310,"reason":"stop_loss","debit_points":2.3},
                       "stop_overshoot":10,"gross":-120,"pnl":-122}
        src = {"exit":36310,"reason":"stop_loss","adjusted_exit_debit":2.3}
        self.assertAlmostEqual(stop_accounting(p,stop,src),.1)
        exact = stop | {"exit_event":stop["exit_event"]|{"debit_points":2.2},"stop_overshoot":0,"gross":-110,"pnl":-112}
        with self.assertRaises(ValueError):
            stop_accounting(p,exact,src|{"adjusted_exit_debit":2.2})

    def test_common_mark_and_payoff_decompositions(self):
        q = margin_components(1.1,.85,.3,-.25)
        self.assertAlmostEqual(q["delta_margin"],.55)
        self.assertAlmostEqual(q["delta_debit"],.05)
        self.assertAlmostEqual(q["threshold_component"],.5)
        a = {"credit":1.1,"pnl":78,"explicit_fee":2,"exit_event":{"debit_points":.30,"exit_second":37000}}
        b = {"credit":.8,"pnl":-104,"explicit_fee":4,"exit_event":{"debit_points":1.8,"exit_second":36400}}
        self.assertEqual(cash_components(a,b)["net"],-182)
        self.assertEqual(scenario_state({"resolved":False,"assessment_status":"missing_exit_mark"}),"missing_exit_mark")

    def test_competing_risk_and_warning_censoring(self):
        x = {"entry":36010,"end":36910,"last_lifecycle_observed":36910,"last_spx_observed":39610,"status":"profit_target"}
        y = x | {"end":37810,"last_lifecycle_observed":37810,"status":"stop_loss"}
        z = x | {"end":None,"last_lifecycle_observed":36010,"status":"missing_exit_mark"}
        q = competing([x,y,z])
        self.assertEqual([r["risk"] for r in q],[3,2,1])
        self.assertEqual(q[-1]["incidence"]["stop_loss"],.5)
        self.assertEqual(intervals([x,y,z])[1]["open_at_start"],1)
        self.assertFalse(still_open(x,36910))
        self.assertFalse(still_open(z,36010+300))
        self.assertIsNone(next_stop(z,36010,15))
        self.assertFalse(next_stop(x,36310,15))
        self.assertTrue(next_stop(y,36910,15))

    def test_warning_quality_and_calipers(self):
        pos = {"day":"2026-07-01","segment":36000,"id":"A","entry":36010,"at":36910,"W01":.5,
               "range":10,"initial":20,"credit":1.1,"stop15":True}
        neg = pos | {"id":"B","W01":.49,"range":15,"initial":30,"credit":1.2,"stop15":False}
        self.assertEqual(warning_group(pos),"positive")
        self.assertEqual(warning_group(neg|{"W01":-.01}),"favorable")
        self.assertEqual(matched([pos,neg]),[(pos,neg)])
        self.assertEqual(matched([pos,neg|{"initial":30.0001}]),[])
        self.assertEqual(confusion([pos],[neg])["precision"],1)
        self.assertEqual(confusion([pos],[neg])["specificity"],1)

    def test_future_archive_load_is_guarded(self):
        with patch("post_entry_analysis.frozen",side_effect=ValueError("blocked")), \
                patch("post_entry_analysis.verified") as archive:
            with self.assertRaisesRegex(ValueError,"blocked"):
                run()
            archive.assert_not_called()
