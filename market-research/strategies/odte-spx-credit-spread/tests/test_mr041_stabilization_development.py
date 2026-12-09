"""MR041 synthetic fixtures. Each record is generated in this module."""

from dataclasses import replace
from datetime import date, timedelta
import hashlib
import unittest

from feature_analysis.features import features_at
from formation_diagnosis.structure import tags_for
from multi_horizon_paths import PRIMARY, describe
from pattern_priority_causal import Mark
from pattern_priority_report import canonical_bytes
from stabilization_development_causal import Observation, matching, prepare, project_mark, support
from stabilization_development_risk import disposition, evaluate, label_risk, recognition

DAY = "2026-04-01"
T = 39600


def obs(offset, state, polarity=1, day=DAY, **kwargs):
    nominal = T + offset*300
    row = Observation(Mark(day,nominal+10,"CALL"),nominal,state,
                      15*polarity if state is not None else None,True,.5,12,16)
    return replace(row,**kwargs)


def grid(prices):
    return {T-1800+300*i:{"at":T-1790+300*i,
                          "candle":{"spx":p,"open":p,"high":p+1,"low":p-1,"vwap":p}}
            for i,p in enumerate(prices)}


def risk(mark, levels):
    paths = {h:{"adverse":v,"terminal":0,"steps":(),
                "first":{str(k):mark.at+300 for k in (5,10,15,20)}}
             if v is not None else None for h,v in zip(PRIMARY,levels,strict=True)}
    return {"day":mark.day,"entry":mark.at,"side":mark.side,"paths":paths,"label":describe(paths)}


def fixture():
    dates = [(date(2026,4,1)+timedelta(days=n)).isoformat() for n in range(30)]
    observations, outcomes = [], []
    for i, day in enumerate(dates):
        rows = [obs(0,False,day=day),obs(1,True,day=day),obs(2,False,day=day),
                obs(3,True,-1,day),obs(4,False,day=day),obs(5,True,day=day)]
        observations.extend(rows)
        outcomes.extend((risk(rows[1].mark,(2,6,10,15)),
                         risk(rows[3].mark,(2,11,18,31) if i < 12 else (2,6,10,15))))
        if i != 0:
            outcomes.append(risk(rows[5].mark,(2,6,10,15) if i < 12 else (2,11,18,31)))
    return dates, observations, outcomes


def reproduce():
    dates, observations, outcomes = fixture()
    causal = prepare(observations)
    result = evaluate(causal,dates,lambda:outcomes)
    return [hashlib.sha256(canonical_bytes(value)).hexdigest() for value in (causal,result)]


class StabilizationDevelopment(unittest.TestCase):
    def test_inherits_stabilization_and_enforces_availability(self):
        data = grid([10000,10003,10006,10009,10012,10015,10019])
        legacy = tags_for(data,T,T+10,{"0":features_at(data,T,T+10),"5":None,"15":None},{})
        current = project_mark(DAY,T,data)
        self.assertTrue(legacy["extension_stabilizes"])
        self.assertEqual((current.stabilized,current.prior_bp),(legacy["extension_stabilizes"],15))
        data[T+300] = {"at":None,"candle":object()}
        self.assertEqual(project_mark(DAY,T,data),current)
        data[T-300]["at"] = T+11
        self.assertIsNone(project_mark(DAY,T,data).stabilized)
        data[T-300]["at"] = T-301
        with self.assertRaisesRegex(ValueError,"invalid available-at"):
            project_mark(DAY,T,data)

    def test_fresh_onset_and_polarity_transition(self):
        items = [obs(0,False),obs(1,True),obs(2,True,-1),obs(3,False),obs(4,True,-1)]
        result = prepare(items)
        self.assertEqual([r.mark for r in result.onsets],[items[1].mark,items[4].mark])
        self.assertEqual((result.transitions[0].from_polarity,result.transitions[0].to_polarity),(1,-1))
        self.assertEqual(result.episodes[0].invalidation,items[3].mark)
        self.assertEqual(len(result.episodes[0].members),2)
        self.assertEqual(prepare(items[:2]).onsets[0],result.onsets[0])

    def test_boundary_unknown_and_gaps_are_censored(self):
        items = [obs(0,True),obs(1,None),obs(2,True),obs(4,True),obs(5,False),
                 obs(0,True,day="2026-04-02")]
        result = prepare(items)
        self.assertFalse(result.onsets)
        self.assertEqual([e.end_reason for e in result.episodes],
                         ["unknown_observation","missing_observation","observed_false","session_boundary"])
        self.assertTrue(all(e.left_censored for e in result.episodes))

    def test_matching_first_minimizes_scaled_gaps_then_clock_then_earlier(self):
        exposure = obs(3,True)
        near = obs(4,True,-1,range30=17)
        early = obs(1,True,-1)
        late = obs(5,True,-1)
        result,_ = matching([late,near,exposure,early])
        self.assertEqual((result[0].downward,result[0].compatible_references),(early.mark,3))
        self.assertEqual(result,matching([early,exposure,near,late])[0])
        self.assertEqual(matching([late,near,exposure,early,obs(2,True,-1)])[0][0].downward,
                         obs(2,True,-1).mark)

    def test_all_calipers_inclusive_and_no_cross_date_or_segment(self):
        exposure = obs(3,True,location=.1)
        reference = obs(1,True,-1,location=.2,range15=17,range30=21,prior_bp=-20)
        pairs,_ = matching([exposure,reference])
        self.assertEqual(tuple(abs(v) for v in pairs[0].signed_gaps),(.1,5,5,5))
        for name,value in (("location",.2001),("range15",17.0001),("range30",21.0001),("prior_bp",-20.0001)):
            pairs,audit = matching([exposure,replace(reference,**{name:value})])
            self.assertFalse(pairs)
            self.assertEqual(audit[0].unmatched_reason,"outside_frozen_calipers")
        other_day = obs(1,True,-1,day="2026-04-02",location=.1)
        other_segment = obs(6,True,-1,location=.1)
        self.assertFalse(matching([exposure,other_day,other_segment])[0])

    def test_reference_reuse_and_fixed_causal_support(self):
        dates,observations,_ = fixture()
        result = prepare(observations)
        self.assertEqual(support(result.pairs),{"pairs":60,"dates":30,"sufficient":True,
                         "unique_references":30,"reference_reuse":30,"maximum_reference_use":2})
        self.assertEqual(result,prepare(list(reversed(observations))))
        self.assertEqual(len(dates),30)

    def test_causal_ceiling_stops_outcome_and_window_access(self):
        result = prepare([obs(0,False),obs(1,True)])
        def prohibited():
            self.fail("retrospective loader called before enough causal support")
        output = evaluate(result,[DAY],prohibited,prohibited)
        self.assertEqual(output["decision"]["stage"],"before_outcome_attachment")
        self.assertFalse(output["outcomes_attached"])

    def test_post_attachment_support_never_rematches(self):
        dates,observations,outcomes = fixture()
        result = prepare(observations)
        fixed = result.pairs
        output = evaluate(result,dates,lambda:outcomes[:12])
        self.assertEqual(output["decision"]["stage"],"after_outcome_attachment")
        self.assertEqual(result.pairs,fixed)

    def test_mr028_label_parity_including_known_partial_failure(self):
        a,b,c = (obs(i,True).mark for i in (1,2,3))
        data = [risk(a,(5,10,15,20)),risk(b,(6,None,None,None)),risk(c,(5,None,None,None))]
        actual = label_risk(data,{a,b,c})
        self.assertEqual([actual[m]["label"]["slr"] for m in (a,b,c)],[True,False,None])
        self.assertFalse(actual[b]["label"]["complete"])
        data[0]["label"]["slr"] = False
        with self.assertRaisesRegex(ValueError,"parity"):
            label_risk(data,{a,b,c})

    def test_equal_date_interpretation_and_frozen_pairs(self):
        dates,observations,outcomes = fixture()
        result = prepare(observations)
        before = canonical_bytes(result)
        output = evaluate(result,dates,lambda:outcomes)
        primary = output["paired"]["slr"]
        self.assertEqual((primary["pairs"],primary["sessions"]),(59,30))
        # First date only has one assessed +1 pair. Other 11 early dates
        # average +1 and the remaining 18 dates average -0.5.
        self.assertAlmostEqual(primary["mean"],(12-9)/30)
        self.assertAlmostEqual(primary["pooled"],5/59)
        self.assertNotAlmostEqual(primary["mean"],primary["pooled"])
        self.assertEqual(before,canonical_bytes(result))
        self.assertEqual(output["absolute"]["upward"]["all_onsets"]["rollup"]["missing_risk_records"],1)
        self.assertIn("Apr–Jun",primary["chronology"])

    def test_boundaries_for_symmetric_practical_and_interval_rules(self):
        ready = {"sufficient":True}
        for mean,low,high in ((.1,.01,.2),(-.1,-.2,-.01)):
            self.assertEqual(disposition(ready,ready,{"mean":mean,"ci_low":low,"ci_high":high})["status"],
                             "supported_exploratory_polarity_separation")
        touch = disposition(ready,ready,{"mean":.15,"ci_low":0,"ci_high":.25})
        self.assertEqual(touch["status"],"inconclusive_polarity_separation")
        band = disposition(ready,ready,{"mean":.02,"ci_low":-.09,"ci_high":.09})
        self.assertTrue(band["interval_strictly_inside_practical_band"])

    def test_recognition_remains_descriptive(self):
        rows = [obs(i,True) for i in range(6)]
        w = {"day":DAY,"side":"CALL","start":rows[1].mark.at,"end":rows[3].mark.at}
        records = recognition((rows[0],rows[2],rows[4]),[w],{r.mark for r in rows})
        self.assertEqual(records[0]["seconds_before_next_onset"],300)
        self.assertEqual(records[1]["onset_lag_seconds"],300)
        self.assertEqual(records[2]["seconds_after_previous_expiration"],300)


if __name__ == "__main__":
    unittest.main()
