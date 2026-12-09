"""MR041 historical causal-only verification using the approved opened archives."""

from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
from statistics import mean
from uuid import uuid4

from call_location_readiness import market_receipt, scope
from context_signals.source import market_inputs
from displacement_market import dist
from morning.audit import SHARED_RESEARCH
from multi_horizon_source import MARKET_CODE as CODE28, STUDY as MR028
from pattern_discovery.stats import chronology
from pattern_priority_attribution import frozen_causal
from pattern_priority_historical import BASE, BRANCH, MR015, PREFIX, REPO, causal_parent, checked_rows
from pattern_priority_report import canonical_bytes
from phase1.pricing import git
from practical_selection import label_segment
from run_mr013_market import digest, tape
from stabilization_development_causal import CALIPERS, CLOCKS, DELAY, causal_summary, prepare, project_day, support

STUDY = "MR041-ccs-stabilization-development"
ROOT = SHARED_RESEARCH / STUDY / "runs"
SPEC_SHA256 = "0ba63806cf61745463fe357240fe03d2ce739a5c882aeccb3fece4f81d5373e3"
INPUTS = {
    "studies/" + STUDY + "/specification.md":SPEC_SHA256,
    "src/opportunities/stabilization_development_causal.py":"d11dc03e25806ef6b8df6deafadd94a8d73e2f75811c818ca38d4cf3f99531a2",
    "src/opportunities/stabilization_development_risk.py":"ae6f7498dd46ffa11866136d183dc9130ffd4a5ed4df9cc9adf24794ffb22a29",
    "tests/test_mr041_stabilization_development.py":"6783c5d5c45c7ea6ad3cb805efb71ad17fa7f2bcfd265b06ef331c3b9e31fe50",
    "studies/MR040-archived-opportunity-pattern-prioritization/causal-freeze.json":
        "49ae8bb27279814b0f33c5d6c8ffb4ee98c612a8fb9ce57ec06d868d5542c312",
}


def authenticate_implementation():
    if git(REPO,"symbolic-ref","--short","HEAD") != BRANCH or git(REPO,"rev-parse","HEAD") != BASE:
        raise ValueError("approved Track B base or branch differs")
    observed = {p:digest((REPO/PREFIX/p).read_bytes()) for p in INPUTS}
    if observed != INPUTS:
        raise ValueError("approved MR041 specification, implementation or MR040 receipt differs")
    return observed


def recover_grids(snapshots):
    by_date = defaultdict(dict)
    for (day,at), snap in snapshots.items():
        for bar in snap["observations"]:
            t, available = bar["nominal"],bar["available_at"]
            if t > at-DELAY or (available is not None and not t <= available <= at):
                raise ValueError("future or misaligned input in MR015 pre-entry tape")
            if available is None:
                if bar["candle"] is not None:
                    raise ValueError("candle available without its source clock")
                continue
            projected = {"at":available,"candle":bar["candle"]}
            if by_date[day].setdefault(t,projected) != projected:
                raise ValueError("conflicting repeated MR015 observations")
    return by_date


def historical():
    implementation = authenticate_implementation()
    dates, audit = market_inputs()
    scope(dates)
    inherited, mr040 = frozen_causal(dates)
    profiles = {d:audit[d]["daily_sha256"] for d in dates}
    mr015 = causal_parent(MR015,dates,profiles)
    mr028 = market_receipt(MR028,dates,CODE28)
    snapshots = checked_rows(MR015,mr015,"pre-entry-paths.jsonl.gz",dates)
    features = checked_rows(MR015,mr015,"features.jsonl.gz",dates)
    risk_context = checked_rows(MR028,mr028,"causal.jsonl.gz",dates)
    grids = recover_grids(snapshots)
    original = {r.mark:r for r in inherited.observations if r.mark.side=="CALL"}
    observations = tuple(r for d in dates for r in project_day(d,grids[d]))
    if len(observations) != 3552 or {r.mark for r in observations} != original.keys():
        raise ValueError("exact authorized Call observation census differs")
    for row in observations:
        old = original[row.mark]
        tag = old.tag("stabilization")
        key = row.mark.day,row.mark.at
        f15,f28 = features[key],risk_context[key]
        if (row.stabilized is not tag.value or row.polarity != tag.prior
                or (row.location,row.range15,row.range30,row.opening_complete) != (
                    old.location,old.range15,old.range30,old.opening_complete)):
            raise ValueError(f"MR040 stabilization, polarity or context differs at {key}")
        if row.stabilized is not f15["stabilization"] or (row.prior_bp is not None
                and row.prior_bp != f15["prior_trend_25m_bp"]):
            raise ValueError(f"MR015 original numeric displacement or stabilization differs at {key}")
        if (row.nominal,label_segment(row.nominal),row.opening_complete,row.location,row.range15,row.range30) != (
                f28["nominal"],f28["segment"],bool(f28["opening"]),f28["location"],
                f28["ranges"]["15"],f28["ranges"]["30"]):
            raise ValueError(f"MR028 causal balance inputs differ at {key}")
    study = prepare(observations)
    if prepare(tuple(reversed(observations))) != study:
        raise ValueError("causal result depends on source row ordering")
    summary = causal_summary(study)
    if summary["schedule"] != {"true":914,"false":2413,"unknown":225}:
        raise ValueError("frozen stabilization tag census differs")
    evidence = {"calendar":dates,"scheduled_morning_observations":3552,
                "observed_opening_complete_dates":sum(observations[i].opening_complete for i in range(0,3552,24)),
                "causal_implementation":implementation,
                "market_calendar_profile_attestations":profiles,
                "MR040":{"freeze_sha256":mr040["freeze_sha256"],"runs":mr040["receipt"]["runs"],
                         "outputs_sha256":mr040["receipt"]["outputs_sha256"],"parity_marks":3552},
                "MR015":{"verified_receipts":mr015[2],"parity_marks":3552,
                         "numeric_prior_move_checks":sum(r.prior_bp is not None for r in observations)},
                "MR028":{"run":mr028[0].name,"manifest_sha256":mr028[2],"parity_marks":3552,
                         "causal_tape_sha256":mr028[1]["outputs_sha256"]["causal.jsonl.gz"]},
                "outcome_files_opened":[]}
    if evidence["observed_opening_complete_dates"] != 71:
        raise ValueError("opening completeness reconciliation differs")
    evidence["observed_opening_incomplete_dates"] = len(dates)-71
    return study, dates, evidence


def independent_match_audit(study):
    """Enumerate complete comparisons independently and audit the approved first rank."""
    match_by_up = {p.upward:p for p in study.pairs}
    candidates = defaultdict(list)
    for r in study.onsets:
        if r.polarity == -1 and None not in r.controls:
            candidates[r.mark.day,label_segment(r.nominal)].append(r)
    eligible_down = set()
    rank_check = {}
    for o in study.onsets:
        if o.polarity != 1 or None in o.controls:
            continue
        compatible = []
        for r in candidates[o.mark.day,label_segment(o.nominal)]:
            gaps = tuple(x-y for x,y in zip(o.controls,r.controls,strict=True))
            if not all(abs(g)<=cap for g,cap in zip(gaps,CALIPERS,strict=True)):
                continue
            clock = abs(o.mark.at-r.mark.at)
            rank = (sum(abs(g)/cap for g,cap in zip(gaps,CALIPERS,strict=True)),clock,r.mark.at,r.mark)
            compatible.append((rank,gaps))
            eligible_down.add(r.mark)
        if compatible:
            rank,gaps = sorted(compatible)[0]
            pair = match_by_up[o.mark]
            if (pair.downward,pair.clock_gap,pair.signed_gaps,pair.compatible_references) != (
                    rank[3],rank[1],gaps,len(compatible)):
                raise ValueError("independent deterministic reference selection differs")
            rank_check[o.mark] = len(compatible)
    expected = {r.onset:r.compatible_references for r in study.match_audit if r.compatible_references}
    if expected != rank_check or set(match_by_up) != set(rank_check):
        raise ValueError("compatible reference inventory or pair membership differs")
    return {"downward_onsets_with_complete_controls":sum(map(len,candidates.values())),
            "downward_onsets_compatible_with_an_upward_onset":len(eligible_down),
            "upward_onsets_with_compatible_reference":len(rank_check),
            "compatible_links":sum(rank_check.values()),
            "compatible_reference_count_per_matched_upward":dict(Counter(str(n) for n in rank_check.values()))}


def summarize(study):
    index = {r.mark:r for r in study.observations}
    summary = causal_summary(study)
    included = {r.mark for r in study.onsets}
    censored = [e.members[0] for e in study.episodes if e.left_censored]
    unknown = [r for r in study.observations if r.stabilized is None]
    if len(study.episodes) != len(included)+len(censored):
        raise ValueError("fresh/censored episode partition differs")
    summary |= {"fresh_onsets":len(included),"fresh_dates":len({m.day for m in included}),
                "distinct_censored_origin_dates":len({m.day for m in censored}),
                "exclusions":{"false_marks":summary["schedule"]["false"],"unknown_marks":len(unknown),
                              "censored_initial_true":len(censored),
                              "other_uninterrupted_true":summary["schedule"]["true"]-len(included)-len(censored)},
                "censored_origin_by_polarity":dict(Counter(str(index[m].polarity) for m in censored)),
                "onset_dates_by_polarity":{str(s):len({r.mark.day for r in study.onsets if r.polarity==s})
                                          for s in (1,-1)},
                "transition_direction":dict(Counter(f"{t.from_polarity}_to_{t.to_polarity}" for t in study.transitions)),
                "transition_dates":len({t.current.day for t in study.transitions}),
                "episode_end_reasons":dict(Counter(e.end_reason for e in study.episodes)),
                "eligible_reference_pool":independent_match_audit(study)}
    summary["balance"] = {}
    for i, name in enumerate(("location","range15_points","range30_points","absolute_prior_move_bp")):
        up = [index[p.upward].controls[i] for p in study.pairs]
        down = [index[p.downward].controls[i] for p in study.pairs]
        gaps = [p.signed_gaps[i] for p in study.pairs]
        summary["balance"][name] = {"upward_matched_mean":mean(up) if up else None,
                                    "downward_matched_mean":mean(down) if down else None,
                                    "signed_gap":dist(gaps),"absolute_gap":dist(map(abs,gaps))}
    summary["balance"]["clock_gap_seconds"] = dist(p.clock_gap for p in study.pairs)

    def strata(group):
        labels = sorted({group(r) for r in study.observations})
        return {name:{"scheduled":sum(group(r)==name for r in study.observations),
                      "scheduled_dates":len({r.mark.day for r in study.observations if group(r)==name}),
                      "unknown":sum(group(r)==name for r in unknown),
                      "upward":sum(group(r)==name and r.polarity==1 for r in study.onsets),
                      "downward":sum(group(r)==name and r.polarity==-1 for r in study.onsets),
                      "matched":support(p for p in study.pairs if group(index[p.upward])==name)}
                for name in labels}
    summary["clock_segments"] = strata(lambda r:str(label_segment(r.nominal)))
    summary["chronological_periods"] = strata(lambda r:chronology(r.mark.day))
    summary["opening_history"] = strata(lambda r:"complete" if r.opening_complete else "incomplete")
    ce = summary["support"]
    summary["support_gate"] = {"minimum_pairs":50,"minimum_dates":30,
                               "passed_pairs":ce["pairs"]>=50,"passed_dates":ce["dates"]>=30,
                               "disposition":"causal_support_met" if ce["sufficient"] else
                                             "insufficient_comparable_support",
                               "outcome_attachment_authorized":False}
    return summary


def publish():
    study, dates, evidence = historical()
    summary = summarize(study)
    if authenticate_implementation() != evidence["causal_implementation"]:
        raise ValueError("frozen implementation changed during verification")
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10]
    root = ROOT/run_id
    if root.resolve() != root:
        raise ValueError("unexpected external causal path")
    root.mkdir(parents=True,exist_ok=False)
    tapes = {
        "causal-stabilization.jsonl.gz":(asdict(r)|{"prior_polarity":r.polarity} for r in study.observations),
        "fresh-onsets.jsonl.gz":(asdict(r)|{"prior_polarity":r.polarity} for r in study.onsets),
        "episodes-and-censoring.jsonl.gz":(asdict(r) for r in study.episodes),
        "polarity-transitions.jsonl.gz":(asdict(r) for r in study.transitions),
        "outcome-blind-pairs.jsonl.gz":(asdict(r) for r in study.pairs),
        "reference-support-audit.jsonl.gz":(asdict(r) for r in study.match_audit),
    }
    for name, rows in tapes.items():
        tape(root/name,rows)
    (root/"source-reconciliation.json").write_bytes(canonical_bytes(evidence))
    (root/"causal-summary.json").write_bytes(canonical_bytes(summary))
    files = sorted((*tapes,"source-reconciliation.json","causal-summary.json"))
    manifest = {"stage":"historical_causal_only","status":"completed","run_id":run_id,"dates":dates,
                "specification_sha256":SPEC_SHA256,"outcome_files_opened":[],
                "runner_sha256":digest((REPO/PREFIX/"src/opportunities/stabilization_development_historical.py").read_bytes()),
                "outputs_sha256":{name:digest((root/name).read_bytes()) for name in files}}
    (root/"manifest.json").write_bytes(canonical_bytes(manifest))
    return root


if __name__ == "__main__":
    print(publish())
