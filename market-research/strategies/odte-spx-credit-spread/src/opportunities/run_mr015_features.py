"""Authenticate and freeze the outcome-independent MR015 research inputs."""

from collections import defaultdict
from datetime import datetime, timezone
import json
from uuid import uuid4

from context_signals.source import market_inputs
from daily_structure_features import feature_coverage, session_features
from market_context.features import aligned_row
from morning.audit import SHARED_RESEARCH
from pattern_discovery.sources import decode_gzip
from phase1.data import clock
from phase1.pricing import git
from phase1.reporting import write_json
from post_open.source import RUN_ID, read_bytes
from run_morning import REPO
from run_mr013_market import artifact, digest, frozen_market as mr013_market, load_market_profile, tape
from run_mr014_market import frozen_market as mr014_market
from underlying_risk.source import file_blob, fingerprints, git_blob

PREREG = "6c4e490de101d9ab43abfb99b12bc4d158c204ce"
STUDY = "MR015-daily-opportunity-structure-discovery"
RELATIVE = "market-research/strategies/odte-spx-credit-spread/studies/" + STUDY
SPEC = RELATIVE + "/specification.md"
DICTIONARY = RELATIVE + "/feature-dictionary.md"
RECEIPT = RELATIVE + "/feature-freeze.json"
OUTPUT = SHARED_RESEARCH / STUDY
CODE = ("run_mr015_features.py", "daily_structure_features.py", "context_signals/source.py",
        "run_mr013_market.py", "run_mr014_market.py", "feature_analysis/features.py", "formation_diagnosis/structure.py",
        "pattern_discovery/market.py", "market_context/features.py", "underlying_risk/source.py")


def registered():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("MR015 requires its preregistered branch")
    raw = git_blob(PREREG, SPEC)
    if raw != file_blob(SPEC):
        raise ValueError("MR015 preregistration changed")
    return digest(raw)


def new_run():
    ident = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    root = OUTPUT / "runs" / ident
    if root.resolve() != root:
        raise ValueError("unexpected MR015 output path")
    root.mkdir(parents=True, exist_ok=False)
    return root


def frozen_features():
    prereg = registered()
    commit = git(REPO, "log", "-1", "--format=%H", "--", RECEIPT, DICTIONARY)
    if not commit or commit == PREREG or git(REPO, "merge-base", PREREG, commit) != PREREG:
        raise ValueError("commit feature definitions and fingerprints before accessing opportunity outcomes")
    for name in (RECEIPT, DICTIONARY):
        if git_blob(commit, name) != file_blob(name):
            raise ValueError("the committed feature freeze differs locally")
    receipt = json.loads(git_blob(commit, RECEIPT))
    if receipt["stage"] != "causal_feature_freeze" or not RUN_ID.fullmatch(receipt["run_id"]):
        raise ValueError("bad MR015 feature receipt")
    root = OUTPUT / "runs" / receipt["run_id"]
    raw = read_bytes(root / "manifest.json")
    data = json.loads(raw)
    if (digest(raw) != receipt["manifest_sha256"] or data["stage"] != "causal_feature_freeze"
            or data["status"] != "completed" or data["run_id"] != root.name
            or data["specification_sha256"] != prereg or data["policy_outcomes_read"] != []
            or data["outputs_sha256"] != receipt["outputs_sha256"]
            or data["feature_dictionary_sha256"] != digest(git_blob(commit, DICTIONARY))):
        raise ValueError("MR015 feature receipt lineage differs")
    for name, expected in data["source_sha256"].items():
        if digest(git_blob(commit, name)) != expected or digest(file_blob(name)) != expected:
            raise ValueError(f"changed MR015 feature source: {name}")
    for name in data["outputs_sha256"]:
        artifact(root, data, name)
    return root, data, commit


def run():
    prereg = registered()
    dates, admission = market_inputs()
    parent13, mr13, commit13 = mr013_market()
    parent14, mr14, commit14 = mr014_market()
    if mr13["dates"] != dates or mr14["dates"] != dates or len(dates) != 148:
        raise ValueError("mismatched MR015 parent dates")
    inherited = defaultdict(dict)
    state_bytes = artifact(parent14, mr14, "state-features.jsonl.gz")
    for row in decode_gzip(state_bytes):
        if row["nominal"] in inherited[row["day"]]:
            raise ValueError("duplicate OR state")
        inherited[row["day"]][row["nominal"]] = row
    forward_bytes = artifact(parent13, mr13, "market-paths.jsonl.gz")
    forwarded = decode_gzip(forward_bytes)
    root = new_run()
    info = {"stage": "causal_feature_freeze", "study": STUDY, "run_id": root.name, "status": "started",
            "specification_sha256": prereg, "preregistration": PREREG, "dates": dates,
            "source_sha256": fingerprints(CODE), "policy_outcomes_read": [],
            "feature_dictionary_sha256": digest(file_blob(DICTIONARY)),
            "parents": {"mr013": {"run": parent13.name, "freeze": commit13, "market_paths_sha256": digest(forward_bytes)},
                        "mr014": {"run": parent14.name, "freeze": commit14, "or_state_sha256": digest(state_bytes)},
                        "mr001_via_mr002": {day: admission[day]["daily_sha256"] for day in dates}}}
    write_json(root / "manifest.json", info)
    print(f"MR015 feature run {root.name}", flush=True)
    try:
        features, ordered, observations = [], [], []
        for n, day in enumerate(dates, 1):
            grid, gamma = load_market_profile(day, admission[day])
            marks, paths = session_features(day, grid, inherited[day], gamma)
            features.extend(marks)
            ordered.extend(paths)
            day_rows = []
            for nominal, row in sorted(grid.items()):
                if not clock("09:30") <= row["at"] <= clock("15:00"):
                    continue
                accepted = aligned_row(grid, nominal, row["at"])
                day_rows.append({"nominal": nominal, "at": row["at"], "candle": row["candle"],
                                 "indicators": {k: accepted.get(k) for k in ("add", "tick", "vix")}})
            observations.append({"day": day, "observations": day_rows})
            if n % 50 == 0 or n == len(dates):
                print(f"Admitted causal features on {n}/{len(dates)} dates", flush=True)
        keys = {(r["day"], r["entry"]) for r in features}
        if len(keys) != len(features) or len(keys) != 3552 or {(r["day"], r["entry"]) for r in forwarded} != keys:
            raise ValueError("market feature schedule differs")
        coverage = feature_coverage(features)
        files = {"features.jsonl.gz": features, "pre-entry-paths.jsonl.gz": ordered,
                 "observed-forward-paths.jsonl.gz": forwarded, "atlas-observations.jsonl.gz": observations}
        for name, rows in files.items():
            tape(root / name, rows)
        write_json(root / "feature-coverage.json", coverage)
        if prereg != registered() or fingerprints(CODE) != info["source_sha256"]:
            raise ValueError("MR015 feature specification or implementation changed")
        info.update(status="completed", counts=coverage,
                    outputs_sha256={name: digest(read_bytes(root / name)) for name in (*files, "feature-coverage.json")})
    except BaseException as error:
        info.update(status="failed", error=str(error))
        raise
    finally:
        write_json(root / "manifest.json", info)
    return root


if __name__ == "__main__":
    print(run())
