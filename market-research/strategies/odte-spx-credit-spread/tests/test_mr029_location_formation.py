import unittest
from unittest.mock import patch

from location_formation_admission import audit_window, capture_value, layers, position_state
from location_formation_episodes import causal_day, origin_pair, window_relation
from location_formation_market import assess
from pattern_discovery.stats import BlockSummary

DAY = "2026-04-01"


def mark(i, location):
    return {"day":DAY,"entry":36010+i*300,"location":location,
            "spot":None if location is None else 100+location,"session_low":100,"session_high":101,
            "ranges":{"15":5,"30":8},"segment":36000,"core":True,"opening":True,"vix_level":16,
            "or_state":"inside","vwap_distance":0,"signals":{"B":False}}


def day(states):
    return causal_day(DAY,[mark(i,x) for i,x in enumerate(states+[.5]*(24-len(states)))])


class LocationFormationTests(unittest.TestCase):
    def test_known_outside_and_unknown_do_not_share_origin_semantics(self):
        seq,eps = day([.75,.875,None,.75,.875,.5,.75,.875])
        self.assertEqual([e["origin"] for e in eps],["left_censored","interrupted","fresh"])
        self.assertEqual([e["termination"] for e in eps],["unknown","known_false","known_false"])
        self.assertIsNone(seq[4]["observable_age"])
        self.assertEqual(seq[4]["observed_elapsed"],5)
        self.assertEqual(seq[7]["observable_age"],5)
        self.assertEqual(seq[7]["location_change"],.125)

    def test_only_exact_15_minute_pair_and_inclusive_ranges(self):
        seq,_ = day([.5,.75,.875,.875,.875,.875])
        index={x["entry"]:x for x in seq}
        origin=seq[1]
        seq[4]["ranges"]["30"] += 5
        self.assertEqual(origin_pair(origin,index)["later"],seq[4]["entry"])
        self.assertEqual(origin_pair(origin,index)["status"],"paired")
        seq[4]["ranges"]["30"] += .01
        self.assertEqual(origin_pair(origin,index)["status"],"range_incompatible")
        del index[seq[4]["entry"]]
        self.assertEqual(origin_pair(origin,index)["status"],"missing_exact_identity")

    def test_no_substitution_after_interruption(self):
        seq,_=day([.5,.75,.875,None,.875,.875])
        self.assertEqual(origin_pair(seq[1],{r["entry"]:r for r in seq})["status"],"location_unknown")

    def test_window_crossing_and_unknown(self):
        seq,_=day([.5,.75,.875,.5,None])
        idx={(DAY,r["entry"]):r for r in seq}
        def relation(i,j):
            return window_relation({"day":DAY,"start":seq[i]["entry"],"end":seq[j]["entry"]},idx)["relation"]
        self.assertEqual([relation(1,2),relation(1,3),relation(0,2),relation(0,3),relation(1,4)],
                         ["A","B","C","E","E"])

    def test_cap_is_only_attribution_after_other_gates(self):
        seq,_=day([.5,.75])
        frozen={"position_id":"p","eligible":True,"decision":"cap_consumed"}
        self.assertFalse(layers(seq[0],frozen)["cap_only"])
        self.assertTrue(layers(seq[1],frozen)["cap_only"])
        self.assertFalse(layers(seq[1],frozen | {"position_id":None})["cap_only"])
        frame={"resolved":True,"exit_event":{"exit_second":36400}}
        self.assertEqual([position_state(frame,t) for t in (36310,36400,36610)],["open","at_exit","after_exit"])
        self.assertEqual(position_state({"resolved":False},36500),"unknown")

    def test_window_reason_precedence(self):
        seq,_=day([.5,.75,None])
        marks={(DAY,r["entry"]):r for r in seq}
        e={"position_id":None,"eligible":False,"decision":"cap_consumed"}
        dec={k:e for k in marks}
        def audit(i,j):
            return audit_window({"day":DAY,"start":seq[i]["entry"],"end":seq[j]["entry"]},marks,dec,36010,None)["reason"]
        self.assertEqual(audit(0,0),"captured")
        self.assertEqual(audit(1,2),"pcv2_infeasible")
        self.assertEqual(audit(2,2),"insufficient_history")

    def test_unavailable_book_is_different_from_known_nonadmission(self):
        self.assertIsNone(capture_value({"status":"warmup"},{}))
        self.assertEqual(capture_value({"status":"known_no_admission","admission":None},{}),0)

    def test_empty_primary_preserves_insufficient_support(self):
        result,_=assess([],{}, {},BlockSummary([DAY]))
        self.assertFalse(any(result["gates"].values()))

    def test_stage_b_freeze_precedes_join(self):
        from location_formation_join import run
        with patch("location_formation_join.stage_a_freeze",side_effect=ValueError), patch(
                "location_formation_join.join_positions") as archive:
            with self.assertRaises(ValueError):
                run()
            archive.assert_not_called()
