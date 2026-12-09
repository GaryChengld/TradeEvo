"""MR041 MR028-only evaluation after the outcome-blind support gate."""

from collections import defaultdict

from displacement_market import dist
from multi_horizon_matches import adverse, diff, slr, tails
from multi_horizon_paths import PRIMARY, STAGES, describe
from pattern_discovery.stats import BlockSummary, share
from pattern_priority_causal import Mark
from stabilization_development_causal import causal_summary, support

PRACTICAL = .10


def label_risk(rows, scope):
    """Bind the original Call risk paths and check their archived labels when supplied."""
    result = {}
    for row in rows:
        mark = Mark(row["day"],row["entry"],row["side"])
        if mark not in scope or mark in result:
            raise ValueError("duplicate or unauthorized Call risk identity")
        label = describe(row["paths"])
        inherited = row.get("label")
        if inherited is not None and any(inherited[k] != label[k] for k in label if k != "later_anchor"):
            raise ValueError("MR028 risk label parity differs")
        result[mark] = {"day":mark.day,"paths":row["paths"],"label":label}
    return result


def absolute(records, blocks):
    records = tuple(records)
    complete = [r for r in records if r["label"]["complete"]]
    assessable = [r for r in records if r["label"]["slr"] is not None]
    def rate(rows, endpoint):
        daily = defaultdict(list)
        for row in rows:
            v = endpoint(row)
            if v is not None:
                daily[row["day"]].append(int(v))
        n = sum(map(len,daily.values()))
        hits = sum(map(sum,daily.values()))
        return {"assessed":n,"hits":hits,"pooled":share(hits,n),"equal_date":blocks.evaluate(daily)}
    early = [r for r in complete if r["label"]["early_safe"]]
    return {"rollup":{"supplied_marks":len(records),"complete_marks":len(complete),
                      "complete_dates":len({r["day"] for r in complete}),
                      "partially_known_failures":len(assessable)-len(complete),
                      "unknown_slr":len(records)-len(assessable)},
            "slr":rate(complete,slr),
            "delayed_unconditional":rate(complete,lambda r:r["label"]["delayed_unconditional"]),
            "delayed_given_early_safe":rate(early,lambda r:r["label"]["delayed"]),
            "adverse":{h:dist([adverse(r,h) for r in records]) for h in PRIMARY},
            "tail_common":{h:dist([adverse(r,h) for r in complete]) for h in ("60","120")},
            "strict_120_above_30":rate(complete,lambda r:adverse(r,"120")>30),
            "incremental":{a+"_"+b:dist([r["label"]["incremental_peaks"][a+"_"+b] for r in records])
                           for a,b in STAGES}}


def paired(records, common, blocks):
    both_early = [(a,b) for a,b in common if a["label"]["early_safe"] and b["label"]["early_safe"]]
    return {"slr":diff(common,slr,blocks),
            "delayed_unconditional":diff(common,lambda r:r["label"]["delayed_unconditional"],blocks),
            "delayed_given_both_early_safe":diff(both_early,lambda r:r["label"]["delayed"],blocks),
            "adverse":{h:diff(records,lambda r:adverse(r,h),blocks) for h in PRIMARY},
            "incremental":{name:diff(records,lambda r:r["label"]["incremental_peaks"][name],blocks)
                           for name in (a+"_"+b for a,b in STAGES)},
            "tail_common":{h:tails(common,h,blocks) for h in ("60","120")}}


def disposition(causal_support, actual_support=None, primary=None):
    if not causal_support["sufficient"]:
        return {"status":"insufficient_comparable_support","stage":"before_outcome_attachment"}
    if not actual_support["sufficient"]:
        return {"status":"insufficient_comparable_support","stage":"after_outcome_attachment"}
    low, high, effect = (primary[k] for k in ("ci_low","ci_high","mean"))
    if abs(effect) >= PRACTICAL and (low > 0 or high < 0):
        return {"status":"supported_exploratory_polarity_separation",
                "direction":"upward_prior_higher_slr" if effect > 0 else "downward_prior_higher_slr"}
    return {"status":"inconclusive_polarity_separation","interval_strictly_inside_practical_band":
            -PRACTICAL < low and high < PRACTICAL}


def recognition(onsets, windows, scope):
    """Relate already-observed onset clocks to the fixed MR028 catalog descriptively."""
    by_day = defaultdict(list)
    identities = set()
    for w in windows:
        identity = w["day"],w["start"],w["end"]
        if (w["side"] != "CALL" or identity in identities or w["end"] < w["start"]
                or Mark(w["day"],w["start"],"CALL") not in scope or Mark(w["day"],w["end"],"CALL") not in scope):
            raise ValueError("duplicate or unauthorized Call SLR window")
        identities.add(identity)
        by_day[w["day"]].append((w["start"],w["end"]))
    result = []
    for row in onsets:
        t = row.mark.at
        intervals = by_day[row.mark.day]
        overlapping = next(((a,b) for a,b in intervals if a <= t <= b),None)
        before = max((b for a,b in intervals if b < t),default=None)
        after = min((a for a,b in intervals if a > t),default=None)
        result.append({"mark":row.mark,"polarity":row.polarity,"overlap":overlapping,
                       "onset_lag_seconds":t-overlapping[0] if overlapping else None,
                       "seconds_after_previous_expiration":t-before if before is not None else None,
                       "seconds_before_next_onset":after-t if after is not None else None})
    return result


def evaluate(study, dates, load_risk, load_windows=None):
    """The loader is never called when the frozen causal ceiling is insufficient."""
    dates = tuple(dates)
    available = {r.mark for r in study.observations}
    if tuple(sorted(set(dates))) != dates or {m.day for m in available} != set(dates):
        raise ValueError("study observations do not match the authorized chronological slots")
    ceiling = support(study.pairs)
    result = {"causal":causal_summary(study),"outcomes_attached":False}
    if not ceiling["sufficient"]:
        return result | {"decision":disposition(ceiling)}

    blocks = BlockSummary(dates)
    risk = label_risk(load_risk(),available)
    links = [(p,risk[p.upward],risk[p.downward]) for p in study.pairs if p.upward in risk and p.downward in risk]
    common = [(p,a,b) for p,a,b in links if a["label"]["complete"] and b["label"]["complete"]]
    records = [(a,b) for _,a,b in links]
    complete = [(a,b) for _,a,b in common]
    assessed = support(p for p,_,_ in common)
    report = paired(records,complete,blocks)
    by_side = {}
    for name, polarity, member in (("upward",1,1),("downward",-1,2)):
        onsets = [o for o in study.onsets if o.polarity==polarity]
        by_side[name] = {
            "all_onsets":absolute([risk[o.mark] for o in onsets if o.mark in risk],blocks),
            "matched_complete":absolute([r[member] for r in common],blocks),
            "opening_history":{str(state):absolute([risk[o.mark] for o in onsets
                                                     if o.opening_complete==state and o.mark in risk],blocks)
                               for state in (True,False)}}
        by_side[name]["all_onsets"]["rollup"]["missing_risk_records"] = sum(o.mark not in risk for o in onsets)
    onset_index = {o.mark:o for o in study.onsets}
    report["slr_by_opening_history"] = {
        str(state):diff([(a,b) for p,a,b in common if onset_index[p.upward].opening_complete==state],slr,blocks)
        for state in (True,False)}
    return result | {"outcomes_attached":True,"fixed_pair_support":assessed,"paired":report,
                     "absolute":by_side,"decision":disposition(ceiling,assessed,report["slr"]),
                     "recognition":recognition(study.onsets,load_windows(),available) if load_windows else None}
