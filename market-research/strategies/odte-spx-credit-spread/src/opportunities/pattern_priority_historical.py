"""MR040 authorized historical causal-only extraction and deterministic publishing."""

from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
from uuid import uuid4

from call_location_confirmation import CLOCKS, DELAY, features_at
from call_location_readiness import compare_features, market_receipt, scope
from context_signals.source import market_inputs
from feature_analysis.features import features_at as source_features
from formation_diagnosis.structure import tags_for
from location_admission import REPO
from morning.audit import SHARED_RESEARCH
from multi_horizon_source import MARKET_CODE as CODE28, STUDY as MR028
from opening_range_stats import comparison
from pattern_discovery.sources import decode_gzip
from pattern_priority_causal import FAMILIES, classify_day, matching, prepare
from pattern_priority_report import canonical_bytes
from phase1.data import BAR
from phase1.pricing import git
from risk_discovery_market import MARKET_CODE as CODE20, STUDY as MR020
from run_mr013_market import digest, tape
from underlying_risk.source import git_blob

BASE = "ce3e6421f224f98d386af94dc0a7f31d849b851f"
BRANCH = "track-b/initialize-market-research"
SPEC_HASH = "a4d99350aa27e7f68eea3fe53f2782202bb21a7f0eed0b2bed40d2c9aa5ebdfe"
PREFIX = "market-research/strategies/odte-spx-credit-spread/"
STUDY = "MR040-archived-opportunity-pattern-prioritization"
MR013 = "MR013-opening-range-breakout"
MR015 = "MR015-daily-opportunity-structure-discovery"
ROOT = SHARED_RESEARCH / STUDY / "runs"
PARENTS = {
    MR013: ("market-freeze.json", "market_only", "0f53e2c6a68f1f5db038a06928cb3ebe0ef6b6e1"),
    MR015: ("feature-freeze.json", "causal_feature_freeze", "ac28bedf6f8d6ded74a558a5180324fe836f9d1e"),
}
CAUSAL_FILES = {
    MR013: {"market-features.jsonl.gz"},
    MR015: {"pre-entry-paths.jsonl.gz", "features.jsonl.gz"},
    MR020: {"causal.jsonl.gz"},
    MR028: {"causal.jsonl.gz"},
}


def freeze_inputs():
    if git(REPO, "symbolic-ref","--short","HEAD") != BRANCH or git(REPO,"rev-parse","HEAD") != BASE:
        raise ValueError("MR040 worktree differs from its approved base")
    spec = REPO / PREFIX / "studies" / STUDY / "specification.md"
    if digest(spec.read_bytes()) != SPEC_HASH:
        raise ValueError("MR040 specification hash differs")
    relative = ["pattern_priority_"+part+".py" for part in ("causal","archive","report","historical")]
    tests = PREFIX + "tests/test_mr040_pattern_priority.py"
    paths = [PREFIX + "src/opportunities/" + p for p in relative] + [tests]
    return {p:digest((REPO/p).read_bytes()) for p in paths}


def causal_parent(study, dates, profiles):
    name, stage, revision = PARENTS[study]
    relative = PREFIX+"studies/"+study+"/"+name
    blob = git_blob(BASE,relative)
    if blob != git_blob(revision,relative) or blob != (REPO/relative).read_bytes():
        raise ValueError("causal parent receipt differs")
    receipt = json.loads(blob)
    if receipt["stage"] != stage:
        raise ValueError("unexpected parent stage")
    parent = SHARED_RESEARCH/study/"runs"
    evidence = []
    original = None
    for run in (receipt["run_id"], receipt["reproduction_run_id"]):
        root = parent/run
        if root.resolve() != root or root.parent != parent:
            raise ValueError("invalid parent run path")
        raw = (root/"manifest.json").read_bytes()
        manifest = json.loads(raw)
        mh = digest(raw)
        if (manifest["stage"] != stage or manifest["status"] != "completed" or manifest["run_id"] != run
                or manifest["dates"] != dates or manifest["outputs_sha256"] != receipt["outputs_sha256"]):
            raise ValueError("causal parent metadata differs from its committed receipt")
        if original is None:
            if mh != receipt["manifest_sha256"]:
                raise ValueError("causal parent primary manifest hash differs")
            original = manifest
        if original["source_sha256"] != manifest["source_sha256"]:
            raise ValueError("causal parent reproduction code differs")
        input_hashes, outcome_reads = (
            (manifest["input_profile_sha256"],manifest["outcome_files_opened"]) if study == MR013 else
            (manifest["parents"]["mr001_via_mr002"],manifest["policy_outcomes_read"]))
        if input_hashes != profiles or outcome_reads:
            raise ValueError("causal parent scope or outcome isolation differs")
        for path, expected in manifest["source_sha256"].items():
            if digest(git_blob(revision,path)) != expected:
                raise ValueError("parent causal implementation differs at freeze revision")
        # Verify only the explicitly authorized causal artifacts in each run.
        evidence.append({"run":run,"manifest_sha256":mh,"files":{
            file:digest(causal_bytes(study,root,manifest,file)) for file in sorted(CAUSAL_FILES[study])}})
    return parent/receipt["run_id"], original, evidence


def causal_bytes(study, root, manifest, name):
    if name not in CAUSAL_FILES[study] or root.parent != SHARED_RESEARCH/study/"runs":
        raise ValueError("non-causal input prohibited")
    path = root/name
    if path.resolve() != path:
        raise ValueError("unexpected causal artifact path")
    raw = path.read_bytes()
    if digest(raw) != manifest["outputs_sha256"][name]:
        raise ValueError("causal artifact fingerprint differs")
    return raw


def checked_rows(study, source, name, dates):
    root, manifest, _ = source
    result = {}
    for row in decode_gzip(causal_bytes(study,root,manifest,name)):
        identity = row["day"],row["entry"]
        if identity in result or row["day"] not in dates or row["entry"]-DELAY not in CLOCKS:
            raise ValueError("causal archive identity outside the exact opened calendar")
        result[identity] = row
    if len(result) != 3552:
        raise ValueError("causal archive mark census differs")
    return result


def historical():
    fingerprints = freeze_inputs()
    dates, attestations = market_inputs()
    scope(dates)
    profiles = {d:attestations[d]["daily_sha256"] for d in dates}
    lineage = {study:causal_parent(study,dates,profiles) for study in PARENTS}
    lineage |= {study:market_receipt(study,dates,code) for study,code in ((MR020,CODE20),(MR028,CODE28))}
    original13 = checked_rows(MR013,lineage[MR013],"market-features.jsonl.gz",dates)
    original15 = checked_rows(MR015,lineage[MR015],"features.jsonl.gz",dates)
    original20 = checked_rows(MR020,lineage[MR020],"causal.jsonl.gz",dates)
    original28 = checked_rows(MR028,lineage[MR028],"causal.jsonl.gz",dates)
    snapshots = checked_rows(MR015,lineage[MR015],"pre-entry-paths.jsonl.gz",dates)
    grid_by_day = defaultdict(dict)
    for (day,at), snapshot in snapshots.items():
        cut = {}
        for bar in snapshot["observations"]:
            t, available = bar["nominal"],bar["available_at"]
            if t > at-DELAY or (available is not None and not t <= available <= at):
                raise ValueError("future or misaligned MR015 pre-entry input")
            if available is None:
                if bar["candle"] is not None:
                    raise ValueError("candle present without availability")
                continue
            projection = {"at":available,"candle":bar["candle"]}
            old = grid_by_day[day].setdefault(t,projection)
            if old != projection:
                raise ValueError("MR015 repeated pre-entry observation differs")
            cut[t] = projection
        # Retain each source snapshot for independent per-anchor source parity.
        snapshot["_causal_grid"] = cut
    observations = []
    missing = {}
    for day in dates:
        grid = grid_by_day[day]
        day_rows = classify_day(day,grid,[original13[day,t+DELAY] for t in CLOCKS])
        observations.extend(day_rows)
        for r in (row for row in day_rows if row.mark.side == "CALL"):
            t, at = r.nominal, r.mark.at
            key = day,at
            src13, src15, src20, src28 = (tape_[key] for tape_ in (original13,original15,original20,original28))
            actual = features_at(day,t,{n:v for n,v in grid.items() if n<=t and v["at"]<=at})
            if not compare_features(actual,src20) or not compare_features(actual,src28):
                raise ValueError(f"MR020/MR028 causal feature parity differs at {key}")
            if (src13["market"]["spx"] != src15["spot"] or src15["spot"] != actual["spot"]
                    or bool(src15["opening"]) != r.opening_complete):
                raise ValueError(f"MR013/MR015 opening or spot parity differs at {key}")
            cut = snapshots[key]["_causal_grid"]
            context = source_features(cut,t,at)
            reference = tags_for(cut,t,at,{"0":context,"5":None,"15":None},{})
            for name, original_name in (("pullback","pullback"),("stabilization","extension_stabilizes"),
                                        ("trend_continuation","pause_continuation")):
                if r.tag(name).value is not reference[original_name]:
                    raise ValueError(f"MR006 historical pattern parity differs at {key}/{name}")
                if r.tag(name).value is None:
                    missing[day,at,name] = ("anchor_missing" if actual["spot"] is None else
                                            "incomplete_completed_30m_snapshot")
            event = r.tag("failed_breakout")
            expected = [s for s in ("U","L") if comparison(src13,"H02",s) is True]
            if (event.value is True) != bool(expected):
                raise ValueError(f"MR013 H02 true membership differs at {key}")
            if expected and (event.boundary, event.age, event.event_at) != (
                    expected[0],src13["events"][expected[0]]["age"],
                    src13["events"][expected[0]]["prior_episode_start"]):
                raise ValueError(f"MR013 H02 polarity, age or origin differs at {key}")
            if event.value is None:
                missing[day,at,"failed_breakout"] = (
                    "incomplete_opening_range" if not r.opening_complete else
                    "anchor_missing" if actual["spot"] is None else
                    "unsupported_previous_close_or_episode_origin")
    ledger = prepare(observations)
    complete = {r.mark.day for r in ledger.observations if r.opening_complete}
    if (len(dates),len(ledger.observations),len(complete)) != (148,7104,71):
        raise ValueError("authorized calendar or opening census differs")
    if fingerprints != freeze_inputs():
        raise ValueError("MR040 implementation changed during execution")
    source_summary = {
        study:{"primary_run":source[0].name,
               "source_manifest":source[2],
               "causal_file_sha256":{k:source[1]["outputs_sha256"][k] for k in sorted(CAUSAL_FILES[study])}}
        for study,source in lineage.items()
    }
    return ledger, dates, missing, {"source_reconciliation":{
        "dates":dates,"scheduled_marks":3552,"direction_specific_marks":7104,
        "opening_complete_dates":sorted(complete),"opening_incomplete_dates":sorted(set(dates)-complete),
        "approved_base":BASE,"spec_sha256":SPEC_HASH,"implementation_sha256":fingerprints,
        "source_profile_attestations":profiles,"sources":source_summary,
        "parity":{"MR020_causal_marks":3552,"MR028_causal_marks":3552,
                  "MR013_and_MR015_spot_opening_marks":3552,"MR006_tag_comparisons":10656,
                  "MR013_H02_event_checks":3552},
        "opportunity_files_opened":[],"economic_files_opened":[],"future_risk_files_opened":[]}}


def unmatched_reason(row, family, peers):
    if None in (row.location, row.range15, row.range30):
        return "exposure_context_missing"
    candidates = [p for p in peers if p.tag(family).value is False]
    if not candidates:
        return "no_known_false_same_date_segment"
    if family == "failed_breakout":
        tag = row.tag(family)
        candidates = [p for p in candidates if (tag.boundary,tag.age) in p.failure_controls]
        if not candidates:
            return "no_same_boundary_age_continuation"
    candidates = [p for p in candidates if None not in (p.location,p.range15,p.range30)]
    if not candidates:
        return "reference_context_missing"
    return "outside_fixed_calipers"


def summary(ledger, missing):
    groups = defaultdict(list)
    for row in ledger.observations:
        groups[row.mark.day,row.mark.side,row.segment].append(row)
    daily_unmatched = []
    stats = {}
    for side in ("PUT","CALL"):
        sample = [r for r in ledger.observations if r.mark.side == side]
        by_family = {}
        for family in FAMILIES:
            known = [r for r in sample if r.tag(family).value is not None]
            true = [r for r in known if r.tag(family).value is True]
            false = [r for r in known if r.tag(family).value is False]
            unknown = [r for r in sample if r.tag(family).value is None]
            match_set = [p for p in ledger.pairs if p.exposed.side==side and p.family==family]
            if tuple(match_set) != matching(reversed(sample),family):
                raise ValueError("outcome-blind matching depends on input order")
            episodes = [e for e in ledger.episodes if e.family==family and e.members[0].side==side]
            true_dates = {r.mark.day for r in true}
            pair_keys = {p.exposed for p in match_set}
            pair_dates = {p.exposed.day for p in match_set}
            ref_counts = Counter(p.reference for p in match_set)
            unmatched = {r.mark:unmatched_reason(r,family,groups[r.mark.day,side,r.segment])
                         for r in true if r.mark not in pair_keys}
            daily_unmatched.extend({"family":family,"mark":asdict(mark),"reason":reason}
                                   for mark,reason in sorted(unmatched.items()))
            polarity = Counter((r.tag(family).prior,r.tag(family).polarity,r.tag(family).boundary) for r in true)
            clock = {str(block):{"true":sum(r.segment==block for r in true),
                                "false":sum(r.segment==block for r in false),
                                "unknown":sum(r.segment==block for r in unknown)}
                     for block in sorted({r.segment for r in sample})}
            openings = {str(full):{"true":sum(r.opening_complete==full for r in true),
                                  "false":sum(r.opening_complete==full for r in false),
                                  "unknown":sum(r.opening_complete==full for r in unknown),
                                  "assessable_dates":len({r.mark.day for r in known if r.opening_complete==full})}
                        for full in (True,False)}
            by_family[family] = {
                "assessable_observations":len(known),"assessable_dates":len({r.mark.day for r in known}),
                "true":len(true),"false":len(false),"unknown":len(unknown),"occurrence_dates":len(true_dates),
                "opening_history":openings,
                "episodes":len(episodes),
                "episode_span_minutes":dict(Counter(str((e.members[-1].at-e.members[0].at)//60) for e in episodes)),
                "episode_censoring":{"left":sum(e.left_censored for e in episodes),
                                     "right":sum(e.right_censored for e in episodes)},
                "polarity":[{"prior":a,"event":b,"boundary":c,"count":n}
                            for (a,b,c),n in sorted(polarity.items(),key=lambda item:str(item[0]))],
                "clock_segment":clock,
                "missing_reasons":dict(Counter(missing[r.mark.day,r.mark.at,family] for r in unknown)),
                "matched":len(match_set),"matched_dates":len(pair_dates),"unmatched":len(unmatched),
                "unmatched_reasons":dict(Counter(unmatched.values())),
                "unique_references":len(ref_counts),"reference_reuse":len(match_set)-len(ref_counts),
                "maximum_reference_use":max(ref_counts.values(),default=0),
                "reference_reuse_histogram":dict(Counter(str(v) for v in ref_counts.values())),
                "outcome_blind_support_ceiling":{
                    "true_marks":len(true),"true_dates":len(true_dates),"matched_pairs":len(match_set),
                    "matched_dates":len(pair_dates),"can_meet_50_marks_30_dates":len(true)>=50 and len(true_dates)>=30,
                    "can_meet_30_pairs_20_dates":len(match_set)>=30 and len(pair_dates)>=20}}
        stats[side] = by_family
    shared = [r for r in ledger.observations if r.mark.side=="CALL"]
    overlap = Counter(("+".join(f for f in FAMILIES if r.tag(f).value is True),
                       "+".join(f for f in FAMILIES if r.tag(f).value is None)) for r in shared)
    cooccurrence = {a:{b:sum(r.tag(a).value is True and r.tag(b).value is True for r in shared)
                       for b in FAMILIES} for a in FAMILIES}
    return {"directions":stats,
            "shared_clock_overlap":[{"true":a,"unknown":b,"observations":n}
                                    for (a,b),n in sorted(overlap.items())],
            "shared_clock_cooccurrence":cooccurrence,
            "shared_clocks_with_multiple_true":sum(n for (names,_),n in overlap.items() if "+" in names),
            "shared_other_clocks":overlap["",""]}, daily_unmatched


def publish():
    ledger, dates, missing, evidence = historical()
    stats, unmatched = summary(ledger,missing)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10]
    run = ROOT/run_id
    if run.resolve()!=run:
        raise ValueError("unexpected MR040 output path")
    run.mkdir(parents=True,exist_ok=False)
    outputs = {
        "causal-patterns.jsonl.gz":({"observation":asdict(r),"other":r.other,
                                    "confirmed_families":[f for f in FAMILIES if r.tag(f).value is True],
                                    "confirmation_available_at":r.mark.at,
                                    "missing_reasons":{f:missing[r.mark.day,r.mark.at,f] for f in FAMILIES
                                                       if r.tag(f).value is None}} for r in ledger.observations),
        "structural-episodes.jsonl.gz":(asdict(e)|{"observed_recognition_at":e.members[0].at,
                                       "observed_span_seconds":e.members[-1].at-e.members[0].at} for e in ledger.episodes),
        "causal-matches.jsonl.gz":(asdict(p) for p in ledger.pairs),
        "unmatched-reasons.jsonl.gz":unmatched,
    }
    for name, records in outputs.items():
        tape(run/name,records)
    (run/"source-reconciliation.json").write_bytes(canonical_bytes(evidence["source_reconciliation"]))
    (run/"causal-summary.json").write_bytes(canonical_bytes(stats))
    files = sorted((*outputs,"source-reconciliation.json","causal-summary.json"))
    manifest = {"run_id":run_id,"stage":"historical_causal_only","status":"completed",
                "dates":dates,"specification_sha256":SPEC_HASH,
                "opportunity_files_opened":[],"economic_files_opened":[],"future_risk_files_opened":[],
                "outputs_sha256":{name:digest((run/name).read_bytes()) for name in files}}
    (run/"manifest.json").write_bytes(canonical_bytes(manifest))
    return run


if __name__ == "__main__":
    print(publish())
