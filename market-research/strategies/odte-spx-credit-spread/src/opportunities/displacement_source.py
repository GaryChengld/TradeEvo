"""Closed-scope MR016 research manifests and committed stage guards."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
from uuid import uuid4
import json

from context_signals.source import market_inputs, profile
from displacement_features import build_day, history_for, raw_volume, volume_audit, LOOKBACKS
from morning.audit import SHARED_RESEARCH
from pattern_discovery.sources import decode_gzip
from phase1.data import label
from phase1.pricing import git
from phase1.reporting import write_json
from post_open.source import RUN_ID, read_bytes
from run_morning import REPO
from run_mr013_market import artifact, digest, tape
from run_mr015_features import frozen_features as mr015_features
from underlying_risk.source import file_blob, fingerprints, git_blob

PREREG = "9fd7b2b0bcddca9a43334c84148dbeb958f1e5d9"
STUDY = "MR016-directional-displacement-exhaustion"
REL = "market-research/strategies/odte-spx-credit-spread/studies/" + STUDY
SPEC = REL + "/specification.md"
DICT = REL + "/feature-dictionary.md"
OUTPUT = SHARED_RESEARCH / STUDY / "runs"
BRANCH = "track-b/initialize-market-research"
FEATURE_CODE = ("displacement_source.py", "displacement_features.py", "context_signals/source.py",
                "run_mr015_features.py", "market_context/features.py", "pattern_discovery/pricing_clock.py")
FEATURE_RECEIPT = REL + "/feature-freeze.json"
MARKET_RECEIPT = REL + "/market-freeze.json"
MARKET_FINDINGS = REL + "/market-findings.md"


def prereg():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != BRANCH or
            git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("MR016 requires its registered branch")
    blob = git_blob(PREREG, SPEC)
    if blob != file_blob(SPEC):
        raise ValueError("MR016 specification differs from registration")
    return digest(blob)


def keyed(rows, columns=("day", "entry")):
    indexed = {tuple(row[field] for field in columns): row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError(f"duplicate MR016 keys for {columns}")
    return indexed


def new_run(stage, info, tables, tapes, extra=()):
    run = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    path = OUTPUT / run
    if path.resolve() != path:
        raise ValueError("MR016 output root differs")
    path.mkdir(parents=True, exist_ok=False)
    print(f"{stage} run {run}", flush=True)
    result = dict(info, stage=stage, run_id=run, specification_sha256=prereg(), preregistration=PREREG,
                  software_revision=git(REPO, "rev-parse", "HEAD"), status="started")
    try:
        for name, contents in tables.items():
            write_json(path / name, contents)
        for name, contents in tapes.items():
            tape(path / name, contents)
        additional = extra(path) if extra else ()
        result.update(status="completed", outputs_sha256={
            name: digest(read_bytes(path / name)) for name in (*tables, *tapes, *additional)})
    except BaseException as error:
        result.update(status="failed", error=str(error))
        raise
    finally:
        write_json(path / "manifest.json", result)
    return path


def frozen(receipt_name, stage, documents=()):
    spec_hash = prereg()
    commit = git(REPO, "log", "-1", "--format=%H", "--", receipt_name)
    if not commit or git(REPO, "merge-base", PREREG, commit) != PREREG:
        raise ValueError(f"commit the MR016 {stage} freeze before accessing the next stage")
    receipt_blob = git_blob(commit, receipt_name)
    if receipt_blob != file_blob(receipt_name):
        raise ValueError("MR016 receipt differs from its committed form")
    receipt = json.loads(receipt_blob)
    for file in documents:
        if digest(git_blob(commit, file)) != receipt["documents_sha256"][file] or file_blob(file) != git_blob(commit, file):
            raise ValueError("MR016 frozen findings or feature document changed")
    if receipt["stage"] != stage or not RUN_ID.fullmatch(receipt["run_id"]):
        raise ValueError("invalid stage receipt")
    root = OUTPUT / receipt["run_id"]
    blob = read_bytes(root / "manifest.json")
    manifest = json.loads(blob)
    if (digest(blob) != receipt["manifest_sha256"] or manifest["stage"] != stage
            or manifest["run_id"] != root.name or manifest["status"] != "completed"
            or manifest["preregistration"] != PREREG or manifest["specification_sha256"] != spec_hash
            or manifest["option_outcomes_accessed"] or manifest["outputs_sha256"] != receipt["outputs_sha256"]):
        raise ValueError("MR016 committed manifest differs")
    for source, expected in manifest["source_sha256"].items():
        if digest(git_blob(commit, source)) != expected or digest(file_blob(source)) != expected:
            raise ValueError(f"MR016 frozen code differs: {source}")
    for name in manifest["outputs_sha256"]:
        artifact(root, manifest, name)
    return root, manifest, commit


def parents():
    source, manifest, freeze = mr015_features()
    def rows(name):
        return decode_gzip(artifact(source, manifest, name))
    return source, manifest, freeze, rows


def coverage(rows):
    checks = {f"lag_{n}": lambda r, n=n: r["spx"][str(n)] is not None for n in LOOKBACKS} | {
        "rsi6": lambda r: r["momentum"]["6"]["value"] is not None,
        "rsi14": lambda r: r["momentum"]["14"]["value"] is not None,
        "rsi6_change15": lambda r: r["momentum"]["6"]["changes"]["15"] is not None,
        "rsi14_change15": lambda r: r["momentum"]["14"]["changes"]["15"] is not None,
        "spy_volume": lambda r: r["participation"]["quality"] == "valid",
        "rvol": lambda r: r["participation"]["relative"] is not None,
        "rvol_change": lambda r: r["participation"]["decline"] is not None,
        "opening_range": lambda r: bool(r["context"]["opening"]),
        "expected_move": lambda r: r["expected_move_points"] is not None,
        "price_rsi_rvol": lambda r: r["spx"]["30"] is not None and
        r["momentum"]["6"]["changes"]["15"] is not None and r["participation"]["decline"] is not None}
    thresholds = {f"lag_{n}": 1 + n // 5 for n in LOOKBACKS} | {
        "rsi6": 7, "rsi14": 15, "rsi6_change15": 10, "rsi14_change15": 18,
        "rvol": 1, "rvol_change": 6, "price_rsi_rvol": 10}
    result = {}
    for name, check in checks.items():
        known = [r for r in rows if check(r)]
        gaps = [r for r in rows if not check(r)]
        warm = [r for r in gaps if r["structural_closes_max"] < thresholds.get(name, 1) or (
            name in ("rvol", "rvol_change", "price_rsi_rvol") and r["participation"]["reference_calendar"] < 20)]
        result[name] = {"supported": len(known), "scheduled": len(rows), "supported_dates": len({r["day"] for r in known}),
                        "first_observed": min((r["entry"] for r in known), default=None),
                        "hard_calendar_warmup": len(warm), "other_missing": len(gaps) - len(warm),
                        "by_nominal": dict(sorted(Counter(label(r["nominal"]) for r in known).items()))}
    return result


def feature_run():
    prereg()
    source, manifest, freeze, parent_rows = parents()
    dates, admission = market_inputs()
    grouped = defaultdict(list)
    for row in parent_rows("features.jsonl.gz"):
        grouped[row["day"]].append(row)
    ordered = keyed(parent_rows("pre-entry-paths.jsonl.gz"))
    projections = {r["day"]: r["observations"] for r in parent_rows("atlas-observations.jsonl.gz")}
    features, histories, references, stats = [], [], [], []
    for i, day in enumerate(dates):
        grid, audit = profile(day, admission[day])
        for obs in projections[day]:
            t = obs["nominal"]
            if grid[t]["candle"] != obs["candle"] or grid[t]["at"] != obs["at"]:
                raise ValueError("MR015 atlas market projection differs")
        prior = references[-20:]
        history = history_for(grid, [ref[1] for ref in prior], day)
        features.extend(build_day(day, grouped[day], grid, history, ordered))
        histories += list(history.values())
        stats.append({"day": day, "reference_dates": [ref[0] for ref in prior],
                      "source_sha256": admission[day]["daily_sha256"],
                      **volume_audit(history, audit["duplicate_candle_labels"])})
        references.append((day, {t: raw_volume(row) for t, row in grid.items()}))
    if not len(dates) == 148 or any(len(grouped[d]) != 24 for d in dates) or len(keyed(features)) != 3552:
        raise ValueError("MR016 scheduled universe mismatch")
    if len({r["day"] for r in features if r["context"]["opening"]}) != 71:
        raise ValueError("MR016 complete OR count mismatch")
    info = {"dates": dates, "market_marks": len(features), "option_outcomes_accessed": [],
            "dictionary_sha256": digest(file_blob(DICT)), "source_sha256": fingerprints(FEATURE_CODE),
            "parents": {"mr015_market_run": source.name, "mr015_freeze": freeze,
                        "mr015_market_artifacts_sha256": manifest["outputs_sha256"],
                        "mr001_via_mr002": {d: admission[d]["daily_sha256"] for d in dates}},
            "fields": {"mr001": ["date", "duplicate_candle_labels", "observations.at", "observations.candle.open",
                                 "candle.high", "candle.low", "candle.spx", "candle.spy_volume", "candle.vwap",
                                 "09:30.vix/indicator_label_et/indicator_available_et if present"],
                       "mr015": ["day", "entry", "nominal", "spot", "segment", "core", "price", "ordered candles",
                                 "range_15m_bp", "range_ratio_15m", "opening/state/age/episode/transitions/events",
                                 "swings", "pattern", "vwap/distance/slope", "indicators", "gamma"]}}
    return new_run("features", info, {"feature-coverage.json": coverage(features), "volume-audit.json": stats},
                   {"causal-features.jsonl.gz": features, "rsi-volume-history.jsonl.gz": histories})


if __name__ == "__main__":
    print(feature_run())
