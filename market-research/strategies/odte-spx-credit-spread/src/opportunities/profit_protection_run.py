"""MR038 source authentication, isolated replay and immutable stage receipts."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime, timezone
import json
from uuid import uuid4

from historical_archive_inputs import ROOT as HISTORY, REL as PARENT, calendar, stage_a_gate
from historical_archive_legacy import SCENARIOS
from historical_archive_parity import candidate_fields
from historical_archive_replay import run_one, services
from historical_archive_run import hashed_rows, indexed_archive
from location_admission import REPO, run_manifest
from morning.audit import SHARED_RESEARCH
from phase1.pricing import git
from phase1.reporting import write_json
from post_entry_source import pinned
from pricing_sensitivity_support import phase_parameters
from profit_protection import Protection
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import fingerprints
from valuation_archive_prototype import D, schedule
from valuation_archive_writer import read_partition

BASE = "d655916ae3fee34a47bf9a6ad0c8ca1cf998c473"
PREREG = "44fc3bf88563d7c7540c674788b7c078c721a796"
STUDY = "MR038-profit-protection"
REL = PARENT.rsplit("/", 1)[0] + "/" + STUDY
ROOT = SHARED_RESEARCH / STUDY / "runs"
CAUSAL_CODE = ("profit_protection_run.py", "profit_protection.py", "historical_archive_replay.py",
               "valuation_archive_reader.py", "realistic_exit/policy.py")


def committed_receipt(stage):
    relative = f"{REL}/{stage}-freeze.json"
    revision = git(REPO, "log", "-1", "--format=%H", "--", relative)
    if not revision or git(REPO, "merge-base", PREREG, revision) != PREREG:
        raise ValueError(f"committed {stage} receipt required")
    receipt = json.loads(pinned(revision, relative))
    if receipt["decision"] != "PASS":
        raise ValueError(f"{stage} integrity gate did not pass")
    runs = [run_manifest(ROOT, receipt[label], stage) for label in ("primary", "reproduction")]
    if runs[0][0] == runs[1][0] or runs[0][1]["outputs_sha256"] != runs[1][1]["outputs_sha256"]:
        raise ValueError("independent deterministic outputs differ")
    for path, manifest in runs:
        for name in manifest["outputs_sha256"]:
            artifact(path, manifest, name)
    return *runs[0], revision


def verify_source():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("use the preregistered Track B branch")
    # The parent helper authenticates both previously committed pilot receipts and artifact hashes.
    root = stage_a_gate()
    parent = json.loads(pinned(BASE, PARENT + "/stage-a-freeze.json"))
    path, manifest = run_manifest(HISTORY, parent["primary"], "pilot")
    if root != path:
        raise ValueError("pilot archive differs from authorized base")
    dates = calendar(manifest)
    expected = json.loads(artifact(root, manifest, "D01-calendar.json"))
    index = json.loads(artifact(root, manifest, "archive-index.json"))
    if list(expected) != dates or any(day not in expected for day in index):
        raise ValueError("archive dates differ from frozen D01 calendar")
    archive = indexed_archive(root)
    identities = {value[2] for value in expected.values() if value}
    if set(archive) != identities or len(identities) != 143 or Counter(
            value[1] for value in expected.values() if value) != {"PUT": 59, "CALL": 84}:
        raise ValueError("D01 cohort did not authenticate")
    phase, settings, phase_hash = phase_parameters()
    prior = json.loads(pinned(BASE, PARENT + "/source-freeze.json"))
    if phase_hash != prior["phase"]:
        raise ValueError("Policy D parameters differ from MR037")
    source = {"pilot":parent["primary"], "phase":phase_hash, "archive": str(root),
              "preregistration":PREREG}
    for day, entry in expected.items():
        if entry is None:
            continue
        at, side, ident = entry
        definition, _, _ = archive[ident]
        if (definition["entryAvailableAt"], definition["side"], definition["sessionDate"],
                float(definition["spreadWidth"]), definition["quantity"], definition["contractMultiplier"]) != (
                    at, side, day, 10., 1, phase["contract_multiplier"]):
            raise ValueError("archive position geometry differs from exact scope")
        for item in definition["entryScenarioRecords"]:
            scenario = settings[item["scenarioId"]]
            if (float(item["entryPriceFactor"]), float(item["entryExecutionSlippage"]),
                    float(item["transactionCostConfiguration"]["roundTripCost"])) != (
                    scenario["entry_factor"], scenario["slippage_points"], scenario["round_trip_cost"]):
                raise ValueError("archive original scenario parameters differ")
    return root, manifest, dates, expected, index, archive, phase, source


def publish(stage, dates, tables, streams, source, code=CAUSAL_CODE, render=None):
    root = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10])
    root.mkdir(parents=True, exist_ok=False)
    for name, value in tables.items():
        write_json(root / name, value)
    for name, values in streams.items():
        tape(root / name, values)
    charts = render(root) if render else []
    outputs = {name: digest((root / name).read_bytes()) for name in (*tables, *streams, *charts)}
    write_json(root / "manifest.json", {"stage":stage, "status":"completed", "run_id":root.name,
               "dates":dates, "source":source, "code":fingerprints(code), "outputs_sha256":outputs})
    print(json.dumps({"run_id": root.name, "stage": stage, "outputs_sha256": outputs if not charts else
                      {n:h for n,h in outputs.items() if not n.startswith("atlas/")},
                      "manifest_sha256": digest((root / "manifest.json").read_bytes())}), flush=True)
    return root


def replay_stage(stage):
    enabled = stage == "decisions"
    previous = committed_receipt("parity") if enabled else None
    root, manifest, dates, admissions, index, archive, phase, source = verify_source()
    output, traces = [], []
    with services(phase, Protection if enabled else None) as service:
        for day, entry in admissions.items():
            if entry is None:
                continue
            at, side, ident = entry
            info = index[day]
            partition = root / info["relativePath"]
            close = info["index"]["sessionClose"]
            clocks = schedule(at, close, phase["indicator_capture_delay_seconds"])
            for scenario in SCENARIOS:
                trace = [] if enabled else None
                result = run_one(partition, ident, scenario, clocks, close, service, trace)
                frame = {"day":day, "id":ident, "side":side, "entry":at, "scenario":scenario}
                output.append(frame | {"result":result})
                if enabled:
                    traces.append(frame | {"observations":trace})
    for day, info in index.items():
        if read_partition(root / info["relativePath"]) != info["index"]:
            raise ValueError("source archive changed during replay")
    if len(output) != 286:
        raise ValueError("missing scenario replay frames")
    if not enabled:
        refs = {(r["id"],r["scenario"]):r for r in hashed_rows(root, manifest, "lifecycle-parity.jsonl.gz")}
        comparisons = []
        for row in output:
            key = row["id"],row["scenario"]
            ref = refs[key]
            fee = 2 if key[1] == "baseline" else 4
            result = candidate_fields(row["result"], fee)
            comparisons.append({**row, "exact": result == ref["expected"] and
                                row["day"] == ref["day"] and not ref["differences"]})
        good = len(refs) == 286 and all(row["exact"] for row in comparisons)
        publish(stage, dates, {"summary.json":{"comparisons":286, "exact":sum(r["exact"] for r in comparisons),
                "integrity":"PASS" if good else "FAIL"},"calendar.json":admissions},
                {"parity-ledger.jsonl.gz":comparisons}, source)
        if not good:
            raise ValueError("Stage A failed exact disabled-module parity")
    else:
        source["parity_commit"] = previous[2]
        publish(stage, dates, {"summary.json":{"scenario_frames":286,"causal_only":True},
                               "calendar.json":admissions},
                {"frozen-decisions.jsonl.gz":output, "causal-observations.jsonl.gz":traces}, source)


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("stage", choices=("parity", "decisions", "evaluation"))
    args = parser.parse_args()
    if args.stage == "evaluation":
        from profit_protection_evaluation import evaluate
        evaluate()
    else:
        replay_stage(args.stage)
