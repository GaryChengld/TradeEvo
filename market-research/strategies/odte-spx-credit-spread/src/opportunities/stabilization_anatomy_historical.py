"""Authorized MR042 causal-only source reconciliation and deterministic publication."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from uuid import uuid4

from call_location_confirmation import CLOCKS, DELAY
from call_location_readiness import scope
from context_signals.source import market_inputs
from formation_diagnosis.structure import bp
from morning.audit import SHARED_RESEARCH, SOURCE
from pattern_discovery.stats import chronology
from pattern_priority_attribution import frozen_causal, verify_file
from pattern_priority_historical import BASE, MR015, PREFIX, REPO, causal_parent, checked_rows
from pattern_priority_report import canonical_bytes
from phase1.data import BAR, label
from practical_selection import label_segment
from run_mr013_market import digest, load_market_profile, tape
from stabilization_anatomy_causal import CASE_RULES, SPEC_SHA256, VIEWS, price_views
from stabilization_anatomy_sources import (
    MR041_RECEIPT, causal_artifacts, causal_projection, frozen_mr041,
)

STUDY = "MR042-ccs-stabilization-opportunity-anatomy"
MR041 = "MR041-ccs-stabilization-development"
ROOT = SHARED_RESEARCH / STUDY / "runs"
STRATEGY = REPO / PREFIX


def fingerprints():
    src = STRATEGY / "src/opportunities"
    names = ("stabilization_anatomy_causal.py", "stabilization_anatomy_sources.py",
             "stabilization_anatomy_report.py", "stabilization_anatomy_timing.py",
             "stabilization_anatomy_outcomes.py", "stabilization_anatomy_historical.py",
             "stabilization_development_causal.py")
    files = [src/n for n in names]
    files.append(STRATEGY/"tests/test_mr042_stabilization_anatomy.py")
    return {str(p.relative_to(STRATEGY)).replace("\\", "/"): digest(p.read_bytes()) for p in files}


def source_inputs():
    spec = (STRATEGY/"studies"/STUDY/"specification.md").read_bytes()
    if digest(spec) != SPEC_SHA256:
        raise ValueError("MR042 approved specification differs")
    dates, audit = market_inputs()
    scope(dates)
    earlier, evidence40 = frozen_causal(dates)
    mr41 = SHARED_RESEARCH/MR041/"runs"
    raw41 = (STRATEGY/"studies"/MR041/"causal-freeze.json").read_bytes()
    inputs41 = frozen_mr041(raw41, dates, lambda run, name, sha: verify_file(mr41/run, name, sha))
    profiles = {day: audit[day]["daily_sha256"] for day in dates}
    source15 = causal_parent(MR015, dates, profiles)
    paths15 = checked_rows(MR015, source15, "pre-entry-paths.jsonl.gz", dates)
    features15 = checked_rows(MR015, source15, "features.jsonl.gz", dates)
    grids = {}
    for day in dates:
        raw, _ = load_market_profile(day, audit[day])
        grids[day] = {t: {"at": r["at"], "candle": r["candle"]}
                      for t, r in raw.items() if t <= CLOCKS[-1]}
    parents = {
        "MR001": {"run": SOURCE.name, "profiles": profiles},
        "MR015": source15[2],
        "MR040": {"receipt_sha256": evidence40["freeze_sha256"], "runs": evidence40["receipt"]["runs"],
                  "artifacts": evidence40["receipt"]["outputs_sha256"]},
        "MR041": {"receipt_sha256": MR041_RECEIPT, "runs": json.loads(raw41)["runs"],
                  "artifacts": json.loads(raw41)["outputs_sha256"]},
    }
    return spec, dates, earlier, evidence40, inputs41, grids, paths15, features15, parents


def prior_source_parity(causal, grids, snapshots, features):
    totals = Counter()
    for observation in causal.schedule:
        day, at, nominal = observation.mark.day, observation.mark.at, observation.nominal
        grid = grids[day]
        feature = features[day, at]
        raw_anchor = grid.get(nominal)
        if (raw_anchor is None or raw_anchor["at"] != at
                or feature["spot"] != (raw_anchor["candle"] or {}).get("spx")
                or feature["stabilization"] is not observation.stabilized
                or bool(feature["opening"]) != observation.opening_complete
                or observation.prior_bp != feature["prior_trend_25m_bp"]):
            raise ValueError(f"MR015 causal context differs at {day}/{at}")
        seen = snapshots[day, at]["observations"]
        if [r["nominal"] for r in seen] != list(range(nominal-9*BAR, nominal+BAR, BAR)):
            raise ValueError(f"MR015 causal slot inventory differs at {day}/{at}")
        totals["scheduled_marks"] += 1
        for old in seen:
            t = old["nominal"]
            row = grid.get(t)
            available = row["at"] if row is not None and row["at"] <= at else None
            candle = row["candle"] if available is not None else None
            expected = (available, candle)
            if expected != (old["available_at"], old["candle"]):
                raise ValueError(f"MR015 observation clock or OHLC differs at {day}/{at}/{t}")
            totals["mr015_slot_checks"] += 1
            totals["mr015_supported_ohlc_checks"] += candle is not None
    return dict(totals)


def missing_reason(grid, t, at, start):
    row = grid.get(t)
    if row is None:
        return "before_observed_session_no_source_slot" if t < start else "source_slot_absent"
    if row["at"] is None or row["at"] > at:
        return "not_available_at_anchor"
    if row["candle"] is None:
        return "before_observed_session_no_completed_bar" if t < start else "completed_bar_absent"
    raise ValueError("supported observation recorded as missing")


def path_audit(causal, grids, features):
    rows = []
    for anchor in causal.anchors:
        o = anchor.onset
        grid = grids[o.mark.day]
        at = o.mark.at
        # Independent reconstruction of each anchor prefix, without price_views.
        prefix = {t: r for t, r in grid.items()
                  if t <= o.nominal and r["at"] is not None and t <= r["at"] <= at}
        start = min(t for t in prefix if prefix[t]["candle"])
        supported = [r["candle"] for r in prefix.values() if r["candle"]]
        extrema = {"high": max(r["high"] for r in supported), "low": min(r["low"] for r in supported)}
        f15 = features[o.mark.day, at]
        if extrema != f15["extrema"] or anchor.anchor_close != f15["spot"]:
            raise ValueError(f"MR015 anchor or observed-session extrema differ at {o.mark}")
        if grid[o.nominal]["at"] != at:
            raise ValueError(f"anchor does not use the original exact availability clock at {o.mark}")
        by_view = {}
        for name, view, beginning in zip(VIEWS, anchor.views, (o.nominal-6*BAR, o.nominal-12*BAR, start), strict=True):
            expected = list(range(beginning, o.nominal+1, BAR))
            if [s.observation_time for s in view.slots] != expected or name != view.name:
                raise ValueError(f"view grid differs at {o.mark}/{name}")
            missing = []
            checked = 0
            for s in view.slots:
                t = s.observation_time
                r = prefix.get(t)
                c = r["candle"] if r else None
                expected_ohlc = tuple(c[k] for k in ("open", "high", "low", "spx")) if c else None
                if (s.elapsed, s.available_at, s.ohlc, s.status) != (
                        t-o.nominal, r["at"] if r else None, expected_ohlc, "observed" if c else "unavailable"
                ):
                    raise ValueError(f"independent OHLC projection differs at {o.mark}/{name}/{t}")
                if c:
                    checked += 1
                else:
                    missing.append({"observation_time": t, "reason": missing_reason(grid, t, at, start)})
            if (view.observed != checked or view.missing != tuple(m["observation_time"] for m in missing)
                    or view.first_available != next((s.available_at for s in view.slots if s.ohlc is not None), None)):
                raise ValueError(f"view missingness or counts differ at {o.mark}/{name}")
            by_view[name] = {"expected": len(expected), "observed": checked, "complete": view.complete,
                             "first_available": view.first_available, "missing": missing}
        # Run the original implementation against this anchor-only prefix as a separate access check.
        if price_views(o, prefix) != anchor:
            raise ValueError(f"post-anchor information changed a price view at {o.mark}")
        primary = anchor.views[0]
        if primary.complete and bp(primary.slots[-2].ohlc[-1], primary.slots[0].ohlc[-1]) != o.prior_bp:
            raise ValueError(f"frozen 25-minute prior move differs at {o.mark}")
        rows.append({"mark": o.mark, "polarity": o.polarity, "period": chronology(o.mark.day),
                     "segment": label(label_segment(o.nominal)), "opening_complete": o.opening_complete,
                     "first_observed_nominal": start, "views": by_view})
    return rows


def recognition_ledger(causal):
    observations = {o.mark: o for o in causal.schedule}
    schedule_keys = {(m.day, m.at): m for m in observations}
    fresh = {a.mark for a in causal.anchors}
    ep_by_mark = {m: e for e in causal.episodes for m in e.members}
    transitions = {t.current: t for t in causal.transitions}
    rows = []
    for run in causal.runs:
        origin = run.members[0]
        prev = schedule_keys.get((origin.day, origin.at-BAR))
        previous = observations[prev].stabilized if prev else None
        if (origin in fresh) != (prev is not None and previous is False) or run.left_censored == (origin in fresh):
            raise ValueError(f"noncausal or inconsistent fresh recognition at {origin}")
        if run.left_censored and prev is not None and previous is not None:
            raise ValueError(f"unexplained censored run origin at {origin}")
        reason = None if not run.left_censored else "previous_unknown" if prev else "morning_boundary"
        for i, mark in enumerate(run.members):
            episode = ep_by_mark[mark]
            if i and (mark.day != run.members[i-1].day or mark.at-run.members[i-1].at != BAR):
                raise ValueError(f"nonconsecutive TRUE run member at {mark}")
            transition = transitions.get(mark)
            if i:
                prior = run.members[i-1]
                signs = observations[prior].polarity, observations[mark].polarity
                if ((transition is not None) != (signs[0] != signs[1])
                        or (transition and (transition.previous, transition.from_polarity, transition.to_polarity)
                            != (prior, *signs))):
                    raise ValueError(f"polarity transition differs at {mark}")
            elif transition:
                raise ValueError(f"transition cannot be a run origin at {mark}")
            rows.append({"mark": mark, "polarity": observations[mark].polarity, "fresh": mark in fresh,
                         "run_origin": origin, "recognition": origin if not run.left_censored else None,
                         "run_left_censored": run.left_censored, "run_end_reason": run.end_reason,
                         "run_origin_reason": reason, "invalidation": run.invalidation,
                         "mr040_episode_origin": episode.members[0],
                         "mr040_left_censored": episode.left_censored,
                         "mr040_right_censored": episode.right_censored, "transition": transition})
    return rows


def summarize(rows, causal, recognition, parity):
    def stats(group):
        return {"anchors": len(group), "dates": len({r["mark"].day for r in group}), "views": {
            name: {"complete": sum(r["views"][name]["complete"] for r in group),
                   "incomplete": sum(not r["views"][name]["complete"] for r in group),
                   "expected_slots": sum(r["views"][name]["expected"] for r in group),
                   "observed_slots": sum(r["views"][name]["observed"] for r in group),
                   "missing_reasons": dict(Counter(m["reason"] for r in group for m in r["views"][name]["missing"]))}
            for name in VIEWS}}

    groups = {}
    for name in ("polarity", "period", "segment", "opening_complete"):
        buckets = defaultdict(list)
        for r in rows:
            buckets[str(r[name])].append(r)
        groups[name] = {label: stats(group) for label, group in sorted(buckets.items())}
    complete = {r.mark.day for r in causal.schedule if r.opening_complete}
    return {"reconciliation": causal.reconciliation, "opening_complete_dates": len(complete),
            "opening_incomplete_dates": len(causal.dates)-len(complete),
            "support": stats(rows), "support_by": groups, "source_parity": parity,
            "run_count": len(causal.runs), "mr040_episode_count": len(causal.episodes),
            "run_end_reasons": dict(Counter(r.end_reason for r in causal.runs)),
            "censored_origins": dict(Counter(r["run_origin_reason"] for r in recognition
                                            if r["run_origin_reason"] and r["mark"] == r["run_origin"])),
            "mr040_left_censored": sum(e.left_censored for e in causal.episodes),
            "mr040_right_censored": sum(e.right_censored for e in causal.episodes),
            "transition_count": len(causal.transitions), "transitions": causal.transitions,
            "causal_prefix_invariance_checks": len(rows), "discrepancies": [],
            "outcome_files_opened": [], "outcome_dependent_cases_selected": 0}


def publish(reverse):
    implementation = fingerprints()
    spec, dates, mr040, evidence40, inputs41, grids, snapshots, features, parents = source_inputs()
    if reverse:
        inputs41 = tuple(tuple(reversed(rows)) for rows in inputs41)
        grids = {day: dict(reversed(tuple(grid.items()))) for day, grid in reversed(tuple(grids.items()))}
    causal = causal_projection(spec, dates, mr040, evidence40, inputs41, grids)
    parity = prior_source_parity(causal, grids, snapshots, features)
    audit = path_audit(causal, grids, features)
    recognition = recognition_ledger(causal)
    out = causal_artifacts(causal)
    summary = summarize(audit, causal, recognition, parity)
    if implementation != fingerprints():
        raise ValueError("MR042 code changed during causal verification")
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10]
    root = ROOT/run_id
    if root.resolve() != root:
        raise ValueError("unexpected MR042 external causal path")
    root.mkdir(parents=True, exist_ok=False)
    tapes = {"causal-price-paths.jsonl.gz": out["paths"], "path-support.jsonl.gz": audit,
             "causal-recognition.jsonl.gz": recognition, "mr041-schedule.jsonl.gz": out["schedule"],
             "mr041-runs.jsonl.gz": out["runs"], "mr040-episodes.jsonl.gz": out["episodes"],
             "polarity-transitions.jsonl.gz": out["transitions"]}
    records = {"causal-summary.json": summary, "source-reconciliation.json": parents,
               "case-selection-rules.json": CASE_RULES}
    for name, rows in tapes.items():
        tape(root/name, (json.loads(canonical_bytes(row)) for row in rows))
    for name, value in records.items():
        (root/name).write_bytes(canonical_bytes(value))
    manifest = {"run_id": run_id, "stage": "historical_causal_only", "status": "completed",
                "base": BASE, "dates": dates, "reverse_input": reverse,
                "specification_sha256": SPEC_SHA256, "causal_payload_sha256": causal.freeze(),
                "implementation_sha256": implementation, "outcome_files_opened": [],
                "outcome_dependent_cases_selected": 0,
                "outputs_sha256": {name: digest((root/name).read_bytes()) for name in sorted((*tapes, *records))}}
    (root/"manifest.json").write_bytes(canonical_bytes(manifest))
    return root


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reverse-input", action="store_true")
    print(publish(parser.parse_args().reverse_input))
