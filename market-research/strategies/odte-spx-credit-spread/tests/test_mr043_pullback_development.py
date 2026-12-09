import unittest
from datetime import date, timedelta
from pathlib import Path
from hashlib import sha256
from itertools import groupby

from multi_horizon_paths import LIMITS, PRIMARY, describe, windows
from pattern_priority_causal import CausalLedger, CLOCKS, DELAY, FAMILIES, Mark, Observation, Tag, episodes, price_tags
from pattern_priority_report import canonical_bytes
from phase1.data import BAR, clock
from pullback_development_causal import NOON, SPEC_SHA256, prepare, support
from pullback_development_outcomes import evaluate, progression

DAY = "2026-04-02"
T = clock("10:30")


def candle(t, close, *, low=None, high=None, at=None):
    return {"at": t+DELAY if at is None else at, "candle": {
        "open": close, "spx": close, "vwap": None, "low": close if low is None else low,
        "high": close if high is None else high}}


def episode_fixture(t=T, *, direction=-1, invalid=False):
    side = -direction
    # All prices are reflected around 6000 for the descriptive mirror.
    grid = {k: candle(k, 6000-12*side) for k in range(clock("09:30"), NOON+BAR, BAR)}
    grid[t-6*BAR] = candle(t-6*BAR, 6000)
    close = 6000 if invalid else 6000-6*side
    extremes = sorted((6000-13*side, 6000-5*side))
    grid[t] = candle(t, close, low=min(close,extremes[0]), high=max(close,extremes[1]))
    for k in range(t+BAR,NOON+BAR,BAR):
        grid[k] = candle(k, 6000-6*side)
    return grid


def ledger_for(grids, origins, *, cutoff=NOON, reverse=False):
    rows = []
    for d, grid in sorted(grids.items()):
        for t in CLOCKS:
            if t+DELAY >= cutoff:
                continue
            tag = price_tags(grid,t,t+DELAY)["pullback"] if t in origins[d] else Tag(False)
            if t in origins[d] and tag.value is not True:
                raise AssertionError((d,t,tag))
            items = tuple(tag if family=="pullback" else Tag(False) for family in FAMILIES)
            rows.append(Observation(Mark(d,t+DELAY,"CALL"),t,0,True,None,None,None,items))
    parent = episodes(rows,"pullback")
    if reverse:
        rows.reverse()
        parent = parent[::-1]
    return CausalLedger(tuple(rows), tuple(parent), ())


def single(edits=None, *, invalid=False, cutoff=NOON, t=T, direction=-1):
    grid = episode_fixture(t, direction=direction, invalid=invalid)
    ledger = ledger_for({DAY:grid},{DAY:{t}},cutoff=cutoff)
    for ts, bar in (edits or {}).items():
        if bar is None:
            grid.pop(ts)
        else:
            grid[ts] = bar
    return prepare((DAY,), ledger, {DAY:grid}, {DAY:cutoff}).setups[0]


def overlap():
    grid = episode_fixture()
    t1 = T+2*BAR
    grid[t1-6*BAR] = candle(t1-6*BAR,6002)
    grid[t1-BAR] = candle(t1-BAR,5992,low=5989)
    grid[t1] = candle(t1,5996,low=5990)
    grid[t1+BAR] = candle(t1+BAR,5986)
    return prepare((DAY,),ledger_for({DAY:grid},{DAY:{T,t1}}),{DAY:grid})


def retrospective_fixture(reverse=False, *, unknown_onset=False, merely_later=False,
                          missed=False, overlap_first=False):
    dates = tuple((date(2026, m, 1)+timedelta(days=i)).isoformat() for m in (4,7) for i in range(10))
    T2 = T+4*BAR
    grids = {}
    for d in dates:
        grid = episode_fixture()
        grid[T+BAR] = candle(T+BAR,5986)
        grid[T2-6*BAR] = candle(T2-6*BAR,6000)
        grid[T2-BAR] = candle(T2-BAR,5988)
        grid[T2] = candle(T2,5994,low=5987)
        grid[T2+BAR] = candle(T2+BAR,5986)
        grids[d] = grid
    if reverse:
        grids = {d: dict(reversed(tuple(grid.items()))) for d,grid in reversed(tuple(grids.items()))}
    origins = dict.fromkeys(dates,{T,T2})
    if overlap_first:
        d = dates[0]
        t1 = T+2*BAR
        grid = episode_fixture()
        grid[t1-6*BAR] = candle(t1-6*BAR,6002)
        grid[t1-BAR] = candle(t1-BAR,5992,low=5989)
        grid[t1] = candle(t1,5996,low=5990)
        grid[t1+BAR] = candle(t1+BAR,5986)
        grids[d], origins[d] = grid, {T,t1}
    causal = prepare(dates,ledger_for(grids,origins,reverse=reverse),grids)
    selection,cells,positions,win,risk = [],[],[],[],[]
    def values_at(t):
        if t in (T+BAR,T2+BAR):
            return (2,3,4,5)
        if unknown_onset and t==T:
            return (4,None,None,None)
        return (6,11,16,31)
    for d in dates:
        favorable = {T+2*BAR} if merely_later else {T,T+2*BAR,T2+BAR} if missed else {T,T+BAR,T2+BAR}
        ids = {}
        for _,group in groupby(enumerate(sorted(favorable)),lambda q:q[1]-q[0]*BAR):
            members = [t for _,t in group]
            w = f"{d}/{members[0]}"
            ids.update(dict.fromkeys(members,w))
            win.append({"window_id":w,"status":"favorable","day":d,"side":"CALL","start":members[0]+DELAY,
                        "end":members[-1]+DELAY,"marks":len(members),"members":[t+DELAY for t in members]})
        for t in CLOCKS:
            mark = {"day":d,"entry":t+DELAY,"side":"CALL"}
            pid = f"{d}/{t+DELAY}/CALL"
            position = mark | {"position_id":pid}
            selection.append(mark | {"position":position,"status":"feasible"})
            outcome = "isolated_robust" if t in favorable else "unfavorable"
            cells.append(mark | {"position_id":pid,"classification":outcome,"window_id":ids.get(t)})
            paint = {s: {"scenario":s,"candidate_id":pid+"/"+s,"pnl":20 if t in favorable else -40,
                         "resolved":True} for s in ("baseline","conservative")}
            positions.append({"position":position,"pricing":paint})
            paths = {h: None if v is None else {"adverse":v,"steps":[],"terminal":v,
                                               "first":{str(x):1 for x in LIMITS.values()}}
                     for h,v in zip(PRIMARY,values_at(t),strict=True)}
            risk.append(mark | {"paths":paths,"label":describe(paths)})
    sources = (selection,cells,positions,win,[],risk,list(windows(risk)))
    return causal, tuple(rows[::-1] for rows in sources) if reverse else sources


def synthetic_run(reverse=False):
    causal, sources = retrospective_fixture(reverse)
    return causal, evaluate(causal,causal.freeze(),lambda:sources,require_historical_census=False)


class PullbackDevelopmentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.causal, cls.report = synthetic_run()

    def test_frozen_specification(self):
        p = Path(__file__).resolve().parents[1]/"studies/MR043-ccs-pullback-development/specification.md"
        self.assertEqual(sha256(p.read_bytes()).hexdigest(), SPEC_SHA256)

    def test_close_equality_and_intrabar_precedence(self):
        s = single({T+BAR:candle(T+BAR,5992,low=5985,high=6001),
                    T+2*BAR:candle(T+2*BAR,5987),
                    T+3*BAR:candle(T+3*BAR,5986)})
        self.assertEqual((s.rejection_level,s.invalidation_level),(5987,6000))
        self.assertEqual([e.state for e in s.events],["setup","developing","developing","confirmed"])
        self.assertEqual(s.confirmation.at,T+3*BAR+DELAY)
        self.assertEqual(s.terminal.available_at,s.confirmation.at)

    def test_invalidation_at_equality_and_setup_invalidation(self):
        s = single({T+BAR:candle(T+BAR,6000,low=5980),
                    T+2*BAR:candle(T+2*BAR,5980)})
        self.assertEqual(s.terminal.state,"invalidated")
        self.assertIsNone(s.confirmation)
        s = single(invalid=True)
        self.assertEqual(s.terminal.clock,s.origin.at)

    def test_missing_and_late_availability_stop_first(self):
        for row, reason in ((None,"slot_absent"),(candle(T+BAR,5985,at=T+BAR+DELAY+1),"not_available"),
                            (candle(T+BAR,5985,low=7000),"invalid_candle")):
            s=single({T+BAR:row,T+2*BAR:candle(T+2*BAR,5984)})
            self.assertEqual((s.terminal.state,s.terminal.reason),("censored",reason))
            self.assertIsNone(s.confirmation)
        self.assertEqual(single({T-6*BAR:None}).terminal.reason,"setup_history_slot_absent")

    def test_prefix_and_expiration(self):
        early = T+2*BAR+DELAY+1
        final = single({T+2*BAR:candle(T+2*BAR,5986)},cutoff=early)
        self.assertEqual(final.terminal.state,"confirmed")
        self.assertEqual(single({T+2*BAR:candle(T+2*BAR,5986),
                                 T+3*BAR:candle(T+3*BAR,9999)}).events,final.events)
        s=single({NOON:candle(NOON,5986)})
        self.assertEqual((s.terminal.state,s.terminal.clock),("expired",NOON))

    def test_tag_false_keeps_setup_live_and_mirror(self):
        s=single({T+BAR:candle(T+BAR,5990),T+2*BAR:candle(T+2*BAR,5986)})
        self.assertEqual(s.terminal.state,"confirmed")
        s=single({T+BAR:candle(T+BAR,6013),T+2*BAR:candle(T+2*BAR,6014)},direction=1)
        self.assertEqual((s.rejection_level,s.invalidation_level),(6013,6000))
        self.assertEqual(s.terminal.state,"confirmed")
        self.assertEqual(s.confirmation.at,T+2*BAR+DELAY)

    def test_censored_origin(self):
        s=single(t=CLOCKS[0])
        self.assertEqual(s.origin_type,"left_censored")
        self.assertIsNone(s.rejection_level)
        self.assertEqual(s.terminal.reason,"left_censored_origin")

    def test_overlap_and_earliest_representative(self):
        c=overlap()
        self.assertEqual(len(c.setups),2)
        self.assertEqual(c.setups[0].confirmation,c.setups[1].confirmation)
        self.assertEqual(c.representatives,((c.setups[0].confirmation,c.setups[0].identity),))
        self.assertEqual(c.confirmation_inventory,((c.setups[0].confirmation,2),))
        self.assertEqual(support(s.confirmation for s in c.setups)["confirmation_marks"],1)

    def test_causal_support_and_fingerprint_before_loader(self):
        c=overlap()
        def refuse():
            self.fail("archive opened before causal freeze/support")
        self.assertEqual(evaluate(c,c.freeze(),refuse)["status"],"insufficient_causal_support")
        with self.assertRaisesRegex(ValueError,"causal freeze"):
            evaluate(c,"bad",refuse)

    def test_archived_accounting_and_primary_outcomes(self):
        r=self.report
        self.assertEqual(r["causal_support"],{"confirmation_marks":40,"dates":20,"passes":True})
        self.assertEqual(r["primary"]["difference"]["equal_date"],1)
        self.assertEqual(r["primary"]["paired_setup_slr"]["equal_date"],0)
        self.assertEqual(r["primary"]["paired_confirmation_slr"]["equal_date"],1)
        self.assertEqual(r["opportunities_by_polarity"]["-1"]["favorable"]["retained"]["setups"],20)
        self.assertEqual(r["opportunities_by_polarity"]["-1"]["favorable"]["new"]["setups"],20)
        self.assertEqual(r["progression"]["status"],"eligible_for_case_and_human_review")
        self.assertEqual(r["setups"][0]["elapsed_seconds"],BAR)
        self.assertEqual(r["setups"][0]["spx_close_change"],-8)

    def test_partial_or_unknown_support_cannot_use_another_pair(self):
        c, args=retrospective_fixture(unknown_onset=True)
        r=evaluate(c,c.freeze(),lambda:args,require_historical_census=False)
        self.assertEqual(r["primary"]["support"]["confirmation_marks"],20)
        self.assertEqual(r["primary"]["support"]["dates"],20)
        self.assertEqual(r["progression"]["status"],"insufficient_outcome_support")
        self.assertEqual(len(r["primary"]["excluded_confirmation_marks"]),20)

    def test_later_only_separate_and_missing_retention(self):
        c,args=retrospective_fixture(merely_later=True)
        r=evaluate(c,c.freeze(),lambda:args,require_historical_census=False)
        f=r["opportunities_by_polarity"]["-1"]["favorable"]
        self.assertEqual(f["later_only"]["setups"],20)
        self.assertEqual(f["new"]["setups"],0)
        self.assertEqual(r["progression"]["favorable_confirmation_dates"],0)

    def test_supported_alternate_cannot_replace_frozen_representative(self):
        c,args=retrospective_fixture(unknown_onset=True,overlap_first=True)
        r=evaluate(c,c.freeze(),lambda:args,require_historical_census=False)
        marks=[s for s in r["setups"] if s["onset"].day == c.dates[0]]
        self.assertEqual(len(marks),2)
        self.assertEqual(marks[0]["confirmation"],marks[1]["confirmation"])
        self.assertTrue(marks[0]["primary"])
        self.assertFalse(marks[1]["primary"])
        self.assertIn(marks[0]["confirmation"],r["primary"]["excluded_confirmation_marks"])

    def test_missed_window_has_no_anchor_credit(self):
        c,args=retrospective_fixture(missed=True)
        r=evaluate(c,c.freeze(),lambda:args,require_historical_census=False)
        f=r["opportunities_by_polarity"]["-1"]["favorable"]
        self.assertEqual(f["missed"]["setups"],20)
        self.assertEqual(f["retained"]["setups"],0)
        self.assertEqual(f["later_only"]["setups"],20)

    def test_strict_tail_thresholds(self):
        p=self.report["primary"]
        def changed(name,value):
            return p | {name:(p[name] | value)}
        self.assertFalse(progression(changed("60_p95",{"change":5}),10)["gates"]["60_p95"])
        self.assertFalse(progression(changed("120_p95",{"change":5}),10)["gates"]["120_p95"])
        self.assertFalse(progression(changed("strict_above_30_pp",{"equal_date":.05}),10)["gates"]["strict_above_30_pp"])
        self.assertFalse(progression(changed("difference",{"nominal_95_interval":(0,.3)}),10)["gates"]["interval_above_zero"])
        self.assertFalse(progression(p,9)["gates"]["ten_favorable_dates"])
        self.assertTrue(progression(changed("difference",{"equal_date":.10}),10)["gates"]["slr_practical"])

    def test_reversed_input_is_identical(self):
        c,r=synthetic_run(True)
        self.assertEqual(c.freeze(),self.causal.freeze())
        self.assertEqual(canonical_bytes(r),canonical_bytes(self.report))


if __name__=="__main__":
    unittest.main()
