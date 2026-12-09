"""Synthetic MR040 fixtures only. No market or economic archive reads."""

from copy import deepcopy
from dataclasses import replace
import hashlib
import pickle
import unittest

from feature_analysis.features import features_at
from formation_diagnosis.structure import tags_for
from multi_horizon_paths import PRIMARY, describe, windows
from opening_range import session as mr013_session
from opening_range_stats import comparison
from pattern_priority_archive import archive, Opportunity
from pattern_priority_causal import (
    CLOCKS, FAMILIES, SIDES, Episode, Mark, Observation, Tag, classify_day,
    failure_tag, matching, prepare, price_tags,
)
from pattern_priority_report import count_windows, evaluate, occurrence, prioritize, screen, window_summary

DAY = "2026-04-01"
T = 36600


def candle(spot):
    return {"spx":spot,"open":spot,"high":spot+1,"low":spot-1,"vwap":spot}


def grid_for(values, t=T):
    return {n:{"at":n+10,"candle":candle(spot)} for n,spot in
            zip(range(t-1800,t+300,300),values)}


def obs(at, value, *, side="CALL", polarity=1, start=T, loc=.5):
    return Observation(Mark(DAY,at,side),at-10,start,True,loc,12,14,
                       (Tag(value,1,polarity,at),Tag(False),Tag(False),Tag(False)))


def h02(event, *, zone="inside", complete=True, side="U"):
    return {"day":DAY,"nominal":T,"entry":T+10,"opening_complete":complete,"region":zone,
            "market":{"spx":5000},"events":{side:event}}


def risk_paths(level):
    return {h:{"adverse":level,"terminal":0,"steps":(),
               "first":{str(n):T+310 for n in (5,10,15,20)}} for h in PRIMARY}


def fixture():
    obs_rows, construction, cells, positions, risks = [], [], [], [], []
    favorable, stable = [], []
    for side in SIDES:
        members, ids = [], []
        for i in range(6):
            at = T+10+i*300
            mark = {"day":DAY,"entry":at,"side":side}
            p = mark | {"position_id":f"{side}/{i}","short":5000+i,"width":10}
            p = p if i != 5 else None
            pid = p["position_id"] if p else None
            cls = ["stable_robust","stable_robust","unfavorable","unfavorable","unassessable",None][i]
            construction.append(mark | {"position":p,"status":"constructed" if p else "infeasible"})
            cells.append(mark | {"position_id":pid,"classification":cls,"window_id":f"W/{side}" if i<2 else None})
            if p:
                pricing = {s:{"candidate_id":pid+"/"+s,"scenario":s,"resolved":i!=4,
                             "pnl":float(20-i*10) if i!=4 else None,
                             "exit_reason":"stop_loss" if i==3 else None,"assessment_status":"fixture"}
                           for s in ("baseline","conservative")}
                positions.append({"position":p,"pricing":pricing})
            if i < 2:
                members.append(at)
                ids.append(pid)
            paths = risk_paths(1 if i<3 else 25)
            risks.append(mark | {"paths":paths,"label":describe(paths)})
            obs_rows.append(obs(at, [True,True,False,False,None,True][i],side=side))
        favorable.append({"window_id":f"W/{side}","day":DAY,"side":side,"status":"favorable","members":members,
                          "start":members[0],"end":members[-1],"marks":2})
        stable.append({"zone_id":f"Z/{side}","day":DAY,"side":side,"start":members[0],"end":members[-1],
                       "marks":2,"stable":True,"members":ids})
    return obs_rows, (construction,cells,positions,favorable,stable,risks,list(windows(risks)))


class PatternPriority(unittest.TestCase):
    def test_source_tags_match_mr006(self):
        variants = (
            ([10000,10003,10006,10009,10011,10013,10007],"pullback"),
            ([10000,10003,10006,10009,10011,10013,10017],"stabilization"),
            ([10000,10003,10006,10009,10012,10014,10020],"trend_continuation"),
        )
        for values, label in variants:
            with self.subTest(label=label):
                grid = grid_for(values)
                current = features_at(grid,T,T+10)
                reference = tags_for(grid,T,T+10,{"0":current,"5":None,"15":None},{})
                projected = price_tags(grid,T,T+10)
                self.assertTrue(projected[label].value)
                for a,b in (("pullback","pullback"),("stabilization","extension_stabilizes"),
                            ("trend_continuation","pause_continuation")):
                    self.assertEqual(projected[a].value,reference[b])
        grid[T-300]["at"] = T+11
        self.assertIsNone(price_tags(grid,T,T+10)["trend_continuation"].value)

    def test_mr013_event_parity_and_missing_history(self):
        row = h02({"failure":True,"age":2,"prior_episode_start":T-590,"approach_after_breakout":True})
        tag,_ = failure_tag(row,5002)
        self.assertEqual(tag.value,comparison(row,"H02","U"))
        self.assertEqual((tag.prior,tag.polarity,tag.event_at),(1,-1,T-590))
        ref = h02({"failure":False,"age":2,"approach_after_breakout":False},zone="U")
        self.assertIs(comparison(ref,"H02","U"),False)
        self.assertEqual(failure_tag(ref,5002)[1],(("U",2),))
        self.assertIsNone(failure_tag(row|{"opening_complete":False},5002)[0].value)
        interrupted = h02({"failure":False,"age":1,"prior_episode_start":T-290})
        self.assertIsNone(failure_tag(interrupted,5002)[0].value)

    def test_mr013_full_synthetic_opening_sequence(self):
        grid = {t:{"at":t+10,"candle":candle(5000)} for t in range(34500,43200,300)}
        grid[36300]["candle"] = candle(5003)
        grid[36600]["candle"] = candle(5001)
        inherited = mr013_session(DAY,grid,{})["features"]
        rows = classify_day(DAY,grid,inherited)
        actual = {r.nominal:r.tag("failed_breakout").value for r in rows if r.mark.side=="CALL"}
        expected = {r["nominal"] for r in inherited
                    if any(comparison(r,"H02",side) is True for side in ("U","L"))}
        self.assertEqual({t for t,v in actual.items() if v is True},expected)
        self.assertEqual(expected,{36600})

    def test_future_grid_not_consumed(self):
        grid = grid_for([10000,10003,10006,10009,10012,10014,10020])
        first = classify_day(DAY,grid,[])
        grid[CLOCKS[-1]+300] = {"at":None,"candle":object()}
        self.assertEqual(first,classify_day(DAY,grid,[]))
        self.assertEqual(len(first),48)
        now = next(r for r in first if r.nominal==T)
        self.assertTrue(now.tag("trend_continuation").value)
        self.assertIsNone(now.tag("failed_breakout").value)
        self.assertIsNone(next(r for r in first if r.nominal==T-300).tag("trend_continuation").value)

    def test_polarity_and_unknown_split_episodes_and_keep_overlap(self):
        start = T+10
        a = obs(start,True)
        a = replace(a,tags=(a.tags[0],Tag(True,1,-1,start-300),Tag(False),Tag(False)))
        b = obs(start+300,True,polarity=-1)
        c = obs(start+600,None)
        d = obs(start+900,True,polarity=-1)
        result = prepare([d,c,b,a])
        pullbacks = [episode for episode in result.episodes if episode.family=="pullback"]
        self.assertEqual([len(ep.members) for ep in pullbacks],[1,1,1])
        self.assertTrue(pullbacks[1].right_censored)
        self.assertTrue(pullbacks[2].left_censored)
        self.assertFalse(a.other)
        self.assertTrue(obs(start,False).other)
        self.assertFalse(c.other)

    def test_matching_ties_sides_and_calipers(self):
        at = T+310
        sample = [obs(at+300,False),obs(at-300,False),obs(at,True),
                  obs(at+1,False,side="PUT"),obs(at+2,False,loc=.601)]
        pairs = matching(sample,"pullback")
        self.assertEqual(pairs[0].reference.at,at-300)
        self.assertEqual(pairs,matching(reversed(sample),"pullback"))
        self.assertEqual(matching([obs(at,True,loc=.10),obs(at+300,False,loc=.20)],"pullback")[0].gaps[0],.10)

    def test_failed_breakout_matches_inherited_boundary_and_age(self):
        at = T+10
        x = obs(at,False)
        x = replace(x,tags=(Tag(False),Tag(True,1,-1,at-600,"U",2),Tag(False),Tag(False)))
        refs = [replace(obs(at+i*300,False),failure_controls=((edge,age),))
                for i,(edge,age) in enumerate((("L",2),("U",1),("U",2)),1)]
        self.assertEqual(matching([x,*refs],"failed_breakout")[0].reference,refs[-1].mark)

    def test_timing_counts_expired_and_non_overlapping_lead(self):
        base = T+10
        items = [obs(base+i*300,i in (0,2,3,6)) for i in range(8)]
        index = {r.mark:r for r in items}
        eps = prepare(items).episodes
        w = Opportunity("favorable","W",tuple(r.mark for r in items[2:5]))
        rows = window_summary([w],eps,index,"pullback")
        self.assertEqual([r["timing"] for r in rows[0]["recognitions"]],["before","at","after"])
        self.assertTrue(rows[0]["onset"])
        self.assertEqual(rows[0]["recognitions"][-1]["members_remaining"],0)
        self.assertEqual(count_windows(rows)["windows"],1)
        self.assertEqual(count_windows(rows)["marks"],2)

    def test_occurrence_positive_unknown_and_negative(self):
        marks = [obs(T+10+i*300,True).mark for i in range(4)]
        es = [Episode("pullback",tuple(marks[:2]),False,True),
              Episode("pullback",(marks[2],),False,False),Episode("pullback",(marks[3],),False,False)]
        labels = {m:{"slr":v} for m,v in zip(marks,(True,None,None,False))}
        out = occurrence(marks,es,labels,"slr")
        self.assertEqual((out["mark_rate"],out["episode_rate"],out["unknown_episodes"]),(.5,.5,1))

    def test_archive_parity_and_no_mutation(self):
        observations, raw = fixture()
        original = deepcopy(raw)
        result = archive(*raw)
        self.assertEqual(raw,original)
        self.assertEqual(len(result.opportunities),8)
        self.assertEqual(result.labels[observations[4].mark]["favorable"],None)
        self.assertTrue(result.labels[observations[2].mark]["stable_slr"])
        raw[1][0]["position_id"] = "different"
        with self.assertRaisesRegex(ValueError,"cell position differs"):
            archive(*raw)

    def test_synthetic_end_to_end_reproduces_and_preserves_causal_freeze(self):
        observations, raw = fixture()
        ledger = prepare(observations)
        freeze = pickle.dumps(ledger)
        result = evaluate(ledger,archive(*raw),[DAY])
        self.assertEqual(freeze,pickle.dumps(ledger))
        replica = evaluate(prepare(reversed(observations)),archive(*(list(reversed(r)) for r in raw)),[DAY])
        self.assertEqual(result,replica)
        self.assertEqual(hashlib.sha256(pickle.dumps(result)).hexdigest(),
                         hashlib.sha256(pickle.dumps(replica)).hexdigest())
        self.assertEqual(len(result["decisions"]),8)
        self.assertIsNone(result["recommendation"]["candidate"])
        first = result["decisions"][0]
        self.assertEqual(first["occurrences"]["favorable"]["mark_rate"],1)
        self.assertEqual(first["occurrences"]["favorable"]["unknown"],1)
        self.assertEqual(first["coverage"]["favorable"]["dates"],1)
        self.assertEqual(first["coverage"]["stable_robust"]["windows"],1)
        self.assertEqual(first["coverage"]["slr"]["onset_dates"],1)
        self.assertEqual(first["stage_a"]["status"],"INSUFFICIENT SUPPORT")

    def test_revision_one_gate_and_rank(self):
        estimate = {"pairs":30,"sessions":20,"mean":0,"ci_low":0}
        occurrence_row = {"true":25,"false":25,"assessed_dates":30}
        prices = {s:{"payoff":estimate.copy()} for s in ("baseline","conservative")}
        risk = {"slr":estimate,"tail":{"60":{"p95":4.99},"120":{"p95":4.99,"over":{"30":estimate.copy()}}}}
        stable = estimate | {"mean":-.10,"ci_low":-.20}
        out = screen(estimate,stable,occurrence_row,prices,risk)
        self.assertEqual(out["status"],"PASS")
        self.assertEqual(len(out["quality_concerns"]),2)
        prices["baseline"]["payoff"]["mean"] = -10
        self.assertEqual(screen(estimate,stable,occurrence_row,prices,risk)["status"],"FAIL")
        def row(name, favors, robusts):
            def counts(n):
                return {"dates":n,"windows":n,"upper_dates":n,"upper_windows":n}
            return {"family":name,"side":"PUT","stage_a":{"status":"PASS"},
                    "coverage":{"favorable":counts(favors),"stable_robust":counts(robusts)}}
        a,b = row(FAMILIES[0],15,0),row(FAMILIES[1],14,10)
        self.assertEqual(prioritize([b,a])["candidate"],(FAMILIES[0],"PUT"))
        b["coverage"]["favorable"]["upper_dates"] = 16
        self.assertIsNone(prioritize([a,b])["candidate"])
