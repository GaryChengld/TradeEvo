"""MR042 historical retrospective attribution from immutable causal tapes."""

from argparse import ArgumentParser
from collections import Counter
from datetime import datetime, timezone
from itertools import product
import json
from uuid import uuid4

from call_location_readiness import market_receipt
from displacement_market import dist
from pattern_discovery.sources import decode_gzip
from pattern_discovery.stats import FAVORABLE
from pattern_priority_archive import POPULATIONS, key, unique
from pattern_priority_attribution import ARCHIVES, MARKET_CODE, MR028, pcv2_source, verify_file
from pattern_priority_causal import Episode as MR040Episode, Mark
from pattern_priority_report import canonical_bytes
from run_mr013_market import digest, tape
from stabilization_anatomy_causal import CASE_RULES, EXPECTED, SPEC_SHA256, Anchor, Causal, Slot, View
from stabilization_anatomy_historical import BASE, ROOT, STRATEGY, STUDY, fingerprints
from stabilization_anatomy_report import rank
from stabilization_anatomy_sources import retrospective
from stabilization_development_causal import Observation

RUNS = ("20261208T155112Z-aa8794981d", "20261208T155112Z-3c005a8d5e")
RECEIPT = "d0021eee6b3bc0740ca55272e92817140d1f1d3add99da856bb3bbff3c68960c"
PAYLOAD_NAMES = ("construction.jsonl.gz", "opportunity-cells.jsonl.gz", "positions.jsonl.gz",
                 "opportunity-windows.jsonl.gz", "robust-zones.jsonl.gz", "future-risk.jsonl.gz",
                 "slr-windows.jsonl.gz")


def frozen_inputs(replica):
    spec = (STRATEGY/"studies"/STUDY/"specification.md").read_bytes()
    raw = (STRATEGY/"studies"/STUDY/"causal-freeze.json").read_bytes()
    if digest(spec) != SPEC_SHA256 or digest(raw) != RECEIPT:
        raise ValueError("approved MR042 design or freeze receipt differs")
    receipt = json.loads(raw)
    if (receipt["base"] != BASE or receipt["status"] != "verified"
            or receipt["specification_sha256"] != SPEC_SHA256 or receipt["outcome_files_opened"]
            or receipt["outcome_dependent_cases_selected"] or receipt["external_root"] != str(ROOT)
            or tuple(r["run_id"] for r in receipt["runs"]) != RUNS
            or len(receipt["outputs_sha256"]) != 10 or fingerprints() != receipt["implementation_sha256"]):
        raise ValueError("MR042 causal scope or implementation differs")
    manifests, tapes = [], []
    for run in receipt["runs"]:
        directory = ROOT/run["run_id"]
        m = json.loads(verify_file(directory, "manifest.json", run["manifest_sha256"]))
        if (m["run_id"] != run["run_id"] or m["stage"] != "historical_causal_only" or m["status"] != "completed"
                or m["base"] != BASE or m["specification_sha256"] != SPEC_SHA256
                or m["causal_payload_sha256"] != receipt["causal_payload_sha256"]
                or m["implementation_sha256"] != receipt["implementation_sha256"]
                or m["outputs_sha256"] != receipt["outputs_sha256"] or m["outcome_files_opened"]
                or m["outcome_dependent_cases_selected"]):
            raise ValueError("MR042 causal manifest differs")
        manifests.append(m)
        tapes.append({n: verify_file(directory, n, sha) for n, sha in m["outputs_sha256"].items()})
    if manifests[0]["dates"] != manifests[1]["dates"] or tapes[0] != tapes[1]:
        raise ValueError("MR042 causal replications disagree")
    files = tapes[replica]
    paths = decode_gzip(files["causal-price-paths.jsonl.gz"])
    schedule = tuple(Observation(**(r | {"mark": Mark(**r["mark"])}))
                     for r in decode_gzip(files["mr041-schedule.jsonl.gz"]))
    index = unique(schedule, lambda r: r.mark)
    anchors = []
    for r in paths:
        mark = Mark(**r["onset"]["mark"])
        if canonical_bytes(index[mark]) != canonical_bytes(r["onset"]):
            raise ValueError("frozen anchor and causal schedule identities differ")
        views = tuple(View(v["name"], tuple(Slot(**(s | {"ohlc": tuple(s["ohlc"]) if s["ohlc"] else None}))
                                            for s in v["slots"]), v["observed"], v["first_available"],
                           tuple(v["missing"])) for v in r["views"])
        anchors.append(Anchor(index[mark], views, r["anchor_close"], tuple(r["leg_clocks"])))
    runs_file = decode_gzip(files["mr041-runs.jsonl.gz"])
    transition_file = decode_gzip(files["polarity-transitions.jsonl.gz"])
    from stabilization_development_causal import Episode, Transition
    runs = tuple(Episode(tuple(Mark(**x) for x in r["members"]), r["left_censored"], r["end_reason"],
                         Mark(**r["invalidation"]) if r["invalidation"] else None) for r in runs_file)
    transitions = tuple(Transition(Mark(**r["previous"]), Mark(**r["current"]),
                                   r["from_polarity"], r["to_polarity"]) for r in transition_file)
    episodes = tuple(MR040Episode(r["family"], tuple(Mark(**x) for x in r["members"]),
                                  r["left_censored"], r["right_censored"])
                     for r in decode_gzip(files["mr040-episodes.jsonl.gz"]))
    causal = Causal(tuple(manifests[replica]["dates"]), schedule, tuple(anchors), runs, episodes, transitions, EXPECTED)
    if (causal.freeze() != receipt["causal_payload_sha256"]
            or canonical_bytes(CASE_RULES) != files["case-selection-rules.json"]
            or len(anchors) != 534 or Counter(a.onset.polarity for a in anchors) != {1: 304, -1: 230}
            or sum(r.stabilized is True for r in schedule) != 914
            or tuple(json.loads(files["causal-summary.json"])["reconciliation"]) != EXPECTED):
        raise ValueError("MR042 reconstructed causal payload differs")
    return causal, receipt


def source_archive(dates, replica):
    sources = {
        "selection": pcv2_source("selection-freeze.json", "selection", list(dates)),
        "revaluation": pcv2_source("revaluation-receipt.json", "revaluation", list(dates)),
        "market": market_receipt(MR028, list(dates), MARKET_CODE),
    }
    files, receipts = {}, {}
    for stage, (root, manifest, sha) in sources.items():
        receipts[stage] = {"run_id": root.name, "manifest_sha256": sha, "files": {}}
        for name in ARCHIVES[stage]:
            expected = manifest["outputs_sha256"][name]
            rows = decode_gzip(verify_file(root, name, expected))
            files[name] = rows[::-1] if replica else rows
            receipts[stage]["files"][name] = expected
    return tuple(files[name] for name in PAYLOAD_NAMES), receipts


def audit(causal, args, result):
    selection, cells, positions, _, _, risk, _ = args
    selected, original, paths = (unique(rows, key) for rows in (selection, cells, risk))
    prices = unique(positions, lambda r: r["position"]["position_id"])
    joined = result["joined"]
    if tuple(r.mark for r in joined) != tuple(a.mark for a in causal.anchors):
        raise ValueError("retrospective anchors differ from frozen anchors")
    independent = Counter()
    for r in joined:
        cell = original[r.mark]
        p = cell["position_id"]
        if (p, cell["classification"], paths[r.mark]) != (r.position_id, r.classification, r.risk):
            raise ValueError("archived anchor identity or payload differs")
        s = selected[r.mark]["position"]
        if s and (s["position_id"] != p or r.pricing != prices[p]["pricing"]):
            raise ValueError("archived position or scenario identity differs")
        if not s and (p is not None or r.pricing):
            raise ValueError("no-construction mark acquired a position")
        label = paths[r.mark]["label"]["slr"]
        if p is not None and label is not None:
            if cell["classification"] in FAVORABLE:
                independent["A" if label else "B"] += 1
            elif cell["classification"] == "unfavorable":
                independent["C" if label else "D"] += 1
    for g, row in result["description"]["all"]["joint"]["cells"].items():
        if row["n"] != independent[g]:
            raise ValueError("independent joint-group counts disagree")
    true = {x.mark for x in causal.schedule if x.stabilized is True}
    anchors = {r.mark for r in joined}
    for p in POPULATIONS:
        rows = [r for r in result["timing"]["windows"] if r["window"].population == p]
        for name, marks in (("all_true", true), ("fresh_anchor", anchors)):
            members = [m for w in rows for m in w["window"].members if m in marks]
            counts = result["timing"]["coverage"][p][name]
            if (counts["marks"], counts["windows"], counts["dates"]) != (
                    len(set(members)), sum(bool(set(w["window"].members) & marks) for w in rows),
                    len({m.day for m in members})):
                raise ValueError("independent exact-coverage audit disagrees")
    for item in result["cases"]["selection"]:
        if item["selected"] and item["digest"] != rank(item["selected"])[0]:
            raise ValueError("representative case rank differs")
    return {"joined_anchors": len(joined), "joint_groups": dict(independent),
            "verified_case_keys": len(result["cases"]["display"]), "distinct_coverage_populations": 4}


def supplemental(result):
    """Add population-level timing and continuous, outcome-stratified path descriptions."""
    joined = result["joined"]
    timing = result["timing"]
    groups = []
    for polarity, group in product((-1, 1), ("A", "B", "C", "D", None)):
        members = [r for r in joined if r.anchor.onset.polarity == polarity and r.joint_group == group]
        supported = [r.anchor.views[0].slots for r in members if r.anchor.views[0].complete]
        groups.append({"polarity": polarity, "joint_group": group, "anchors": len(members),
                       "dates": len({r.mark.day for r in members}),
                       "terminal_5m_points": dist(s[-1].ohlc[-1]-s[-2].ohlc[-1] for s in supported),
                       "prior_leg_points": dist(s[-2].ohlc[-1]-s[0].ohlc[-1] for s in supported),
                       "peak_elapsed_minutes": dist(max(s, key=lambda slot: slot.ohlc[1]).elapsed/60 for s in supported),
                       "low_elapsed_minutes": dist(min(s, key=lambda slot: slot.ohlc[2]).elapsed/60 for s in supported)})
    coverage = {}
    for p in POPULATIONS:
        links = [r for r in timing["onset_links"] if r["window"].population == p]
        onset = {r["anchor"] for r in links if r["onset_member"]}
        later = {r["anchor"] for r in links if not r["onset_member"]} - onset
        later_gaps = {m: min(r["seconds_after_anchor"] for r in links if r["anchor"] == m) for m in later}
        proximity = [r for r in timing["proximity_only"] if r["window"].population == p]
        coverage[p] = {"exact_anchor_marks": len(onset), "later_only_anchors": len(later),
                       "later_only_dates": len({m.day for m in later}), "later_only_minutes": dist(t/60 for t in later_gaps.values()),
                       "proximity_only_links": dict(Counter(r["timing"] for r in proximity)),
                       "proximity_only_windows": {side: len({r["window"].identity for r in proximity if r["timing"] == side})
                                                  for side in ("before", "after")}}
    return {"primary_path_diagnostics": groups, "timing_anchor_partition": coverage}


def descriptive_output(value):
    """Preserve an absent archive category as a named count bucket for JSON."""
    if isinstance(value, list):
        return [descriptive_output(v) for v in value]
    if isinstance(value, dict):
        if None in value:
            if "missing_archive_value" in value:
                raise ValueError("archived category collides with missing bucket")
            value = {("missing_archive_value" if k is None else k): v for k, v in value.items()}
        return {k: descriptive_output(v) for k, v in value.items()}
    return value


def publish(replica=False):
    causal, receipt = frozen_inputs(replica)
    args, parents = source_archive(causal.dates, replica)
    source_hash = digest(canonical_bytes(args))
    result = retrospective(causal, receipt["causal_payload_sha256"], lambda: args)
    audit_result = audit(causal, args, result)
    if source_hash != digest(canonical_bytes(args)) or causal.freeze() != receipt["causal_payload_sha256"]:
        raise ValueError("retrospective stage altered authenticated inputs")
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10]
    directory = ROOT/run_id
    if directory.resolve() != directory:
        raise ValueError("unexpected output location")
    directory.mkdir(parents=True, exist_ok=False)
    outputs = {"descriptive-tables.json": descriptive_output(result["description"]), "opportunity-timing.json": result["timing"],
               "representative-cases.json": result["cases"], "path-anatomy.json": result["path_anatomy"],
               "supplemental-descriptions.json": supplemental(result), "join-and-coverage-audit.json": audit_result,
               "archive-source-reconciliation.json": parents}
    for name, data in outputs.items():
        (directory/name).write_bytes(canonical_bytes(data))
    name = "onset-outcomes.jsonl.gz"
    tape(directory/name, (json.loads(canonical_bytes({k: v for k,v in vars(r).items() if k != "anchor"}
                                                     | {"mark": r.mark})) for r in result["joined"]))
    chart = "representative-cases.html"
    (directory/chart).write_text(result["case_html"], encoding="utf-8", newline="\n")
    m = {"stage": "historical_opportunity_anatomy", "status": "completed", "run_id": run_id, "replica": replica,
         "prior_freeze_sha256": RECEIPT, "causal_payload_sha256": causal.freeze(), "specification_sha256": SPEC_SHA256,
         "attribution_runner_sha256": digest((STRATEGY/"src/opportunities/stabilization_anatomy_attribution.py").read_bytes()),
         "outputs_sha256": {n: digest((directory/n).read_bytes()) for n in sorted((*outputs, name, chart))}}
    (directory/"manifest.json").write_bytes(canonical_bytes(m))
    return directory


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--replica", action="store_true")
    print(publish(parser.parse_args().replica))
