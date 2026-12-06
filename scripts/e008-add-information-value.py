"""E008 driver: the frozen seed manifest, outcome-free coverage, parity seed configs, the engine-output check, scoring
and the storage manifest. Design: strategies/odte-spx-credit-spread/experiments/E008-add-information-value.md.

  manifest     --run RUN --out FILE [--dev-end D] [--n-seeds N]
               the seed manifest from the run's valid days (development = days <= D, reference = later days)
  coverage     --run RUN --manifest FILE --manifest-sha256 S --out FILE [--summary-out FILE]
               binding, reach, every seed's replayed entries and digests, direction properties (no outcome)
  seed-config  --config RESEARCH --manifest FILE --seed ID --out FILE
               a full-CLI research config for one seed (parity P4), the same override the batch runner builds
  check        --coverage FILE --manifest FILE --manifest-sha256 S --batch CELL=DIR ... --out FILE
               P5 (cells), P6 (cache), P7 (directions) and engine = replay, on identities and equality only
  score        --coverage FILE --check FILE --manifest FILE --batch CELL=DIR ... --config CELL=FILE ...
               [--reach FILE] --out FILE [--summary-out FILE]
  storage      --root DIR --out FILE | --verify FILE --root DIR
               relative paths, byte counts and SHA-256 of a bulk output tree, or their verification

Every output is create-only (UTF-8, LF, final newline). Nothing here reads a date after 2026-11-24: the manifest
refuses such dates, and the coverage verifies the manifest against the run's valid days. Exit 0 = done, 2 = invalid
input, 3 = STOP (recorded in the output where one is written).
"""

import argparse
import gzip
import hashlib
import importlib.util
import json
import math
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sc = _load("e008_score", "e008-score.py")
rp = sc.rp
rnd = rp.rnd
Stop = rp.Stop

DEV_END = "2026-08-31"          # the frozen development / reference boundary (M011 periods)
SEED_FORMAT = "e008-seed-run/1"
CODE_FILES = ("e008-randomization.py", "e008-replay.py", "e008-score.py", "e008-add-information-value.py")
E008_DIR = REPO / "strategies" / "odte-spx-credit-spread" / "experiments" / "E008"
PARITY_FORMAT = "e008-parity/1"
# run-specific fields that differ between any two runs of the same inputs; every other field must be equal
VOLATILE_RUN_FIELDS = ("runId", "startedAt", "finishedAt")
VOLATILE_MANIFEST_FIELDS = ("engineVersion", "engineCommit", "engineDirty")
# fields a research output may add to v3's (registered explicitly; none is ignored in comparisons of equals)
REGISTERED_RESEARCH_FIELDS = ("details.addOverride", "trades[].ruleResults.<ADD rule>:real (SEEDED only)")


class Invalid(ValueError):
    pass


# --- files ---------------------------------------------------------------------------------------------------------

def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    return sha256_bytes(Path(path).read_bytes())


def load_json(path):
    p = Path(path)
    data = gzip.decompress(p.read_bytes()) if p.name.endswith(".gz") else p.read_bytes()
    return json.loads(data.decode("utf-8"))


def jsonable(x):
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        items = [jsonable(v) for v in x]
        return sorted(items, key=lambda v: json.dumps(v, sort_keys=True)) if isinstance(x, set) else items
    if isinstance(x, Fraction):
        return str(x) if x.denominator != 1 else x.numerator
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return x


def write_new(path, data):
    """Create-only write of bytes; refuses an existing file."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "xb") as f:
        f.write(data)
    return {"path": str(p), "bytes": len(data), "sha256": sha256_bytes(data)}


def write_json(path, obj):
    return write_new(path, (json.dumps(jsonable(obj), indent=2, sort_keys=True, ensure_ascii=False) + "\n")
                     .encode("utf-8"))


def code_binding():
    return {f: sha256_file(HERE / f) for f in CODE_FILES}


def provenance():
    def git(*args):
        r = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True)
        return r.returncode, r.stdout.strip()
    rc1, commit = git("rev-parse", "HEAD")
    rc2, status = git("status", "--porcelain")
    _, autocrlf = git("config", "--get", "core.autocrlf")
    return {"commit": commit if rc1 == 0 else "", "clean": rc2 == 0 and status == "", "autocrlf": autocrlf}


def input_record(path):
    return {"path": str(path), "bytes": Path(path).stat().st_size, "sha256": sha256_file(path)}


# --- manifest and coverage -----------------------------------------------------------------------------------------

def periods_from_days(days, dev_end=DEV_END):
    return {"development": [d for d in days if d <= dev_end], "reference": [d for d in days if d > dev_end]}


def manifest_from_run(run, dev_end=DEV_END, n_seeds=rnd.N_SEEDS):
    return rnd.build_manifest(periods_from_days(rp.valid_days(run), dev_end), n_seeds)


def read_manifest(path, expected_sha):
    data = Path(path).read_bytes()
    if sha256_bytes(data) != expected_sha:
        raise Stop(f"the manifest SHA-256 is {sha256_bytes(data)}, not {expected_sha}")
    return data, json.loads(data)


def cell_settings(configs=None):
    """cell -> (entry multiplier or None, slippage, width) from the four research configs, with their SHA-256."""
    out, inputs = {}, {}
    for cell in sc.CELLS:
        path = Path(configs[cell]) if configs else E008_DIR / f"research-{cell}.json"
        b = path.read_bytes()
        s = json.loads(b)["settings"]
        ps = s.get("priceScenario")
        out[cell] = ((ps or {}).get("entryMultiplier"), s["slippage"], s["width"])
        inputs[cell] = {"path": path.as_posix(), "sha256": sha256_bytes(b)}
    return out, inputs


def coverage_record(run, run_path, manifest_bytes, manifest, configs=None):
    """The coverage of one base-cell trace run; the manifest must regenerate byte for byte from its valid days."""
    rnd.verify_manifest(manifest_bytes, periods_from_days(rp.valid_days(run), max(manifest["periods"]["development"])),
                        manifest["nSeeds"], manifest["masterSeed"])
    view = rp.outcome_free_view(run)
    align = rp.alignment_rows(run, view["validDays"])
    cov = rp.coverage(view, manifest, align)
    s = run["strategy"]["settings"]
    cells, cell_inputs = cell_settings(configs)
    for cell, (_, slip, width) in cells.items():
        if slip != s["slippage"] or width != s["width"]:
            raise Stop(f"{cell}: slippage or width differ from the base run")
    cov["scenarioFill"] = rp.scenario_fill_coverage(run, cov, cells)
    cov["inputs"] = {"run": {**input_record(run_path), "runId": run.get("runId")},
                     "manifestSha256": sha256_bytes(manifest_bytes), "cellConfigs": cell_inputs}
    return cov


# --- seed configs and batch outputs ---------------------------------------------------------------------------------

def seed_override(manifest, seed_id):
    arm = seed_id[:1]
    if arm not in ("C", "D"):
        raise Invalid(f"seed {seed_id}: not an arm C or D seed")
    entry = next((e for e in manifest["arms"][arm] if e["seedId"] == seed_id), None)
    if entry is None:
        raise Invalid(f"seed {seed_id} is not in the manifest")
    table = "calls" if arm == "C" else "donors"
    return {"mode": "SEEDED", "callRule": manifest["callRule"], "putRule": manifest["putRule"], "arm": arm,
            "seedId": seed_id, table: entry[table]}


def seed_config(config, manifest, seed_id):
    cfg = json.loads(json.dumps(config))
    if cfg.get("strategyClass") != "com.tradeevo.strategies.odtespx.AddOverrideOdteStrategy":
        raise Invalid("the config must use the research class")
    cfg["settings"]["addOverride"] = seed_override(manifest, seed_id)
    return cfg


def read_batch(directory, manifest_sha):
    """seedId -> seed record of one cell's batch directory; unfinished or foreign files stop."""
    d = Path(directory)
    out = {}
    for p in sorted(d.iterdir()):
        name = p.name
        if name.startswith("_session-"):
            continue
        if name.startswith(".") and ".tmp-" in name:
            raise Stop(f"{p}: an unfinished temporary file")
        if not name.endswith(".json.gz"):
            raise Stop(f"{p}: not a seed record")
        rec = load_json(p)
        sid = name[: -len(".json.gz")]
        if rec.get("format") != SEED_FORMAT or rec.get("seedId") != sid:
            raise Stop(f"{p}: format or seed id mismatch")
        if rec.get("manifestSha256") != manifest_sha:
            raise Stop(f"{p}: manifest SHA-256 {rec.get('manifestSha256')}")
        if rec.get("status") != "COMPLETED":
            raise Stop(f"{p}: status {rec.get('status')}: {rec.get('error')}")
        out[sid] = rec
    return out


def identities(rec, days):
    by = {t["date"]: sc.identity(t) for t in rec["trades"]}
    if len(by) != len(rec["trades"]):
        raise Stop(f"{rec['seedId']}: more than one trade per day")
    if not set(by) <= set(days):
        raise Stop(f"{rec['seedId']}: a trade outside the valid days")
    return {d: by.get(d) for d in days}


def check_record(coverage, manifest, manifest_sha, batches):
    """Equality checks on the engine outputs; the record holds identities' counts and verdicts, no economics."""
    days = sorted(manifest["periods"]["development"] + manifest["periods"]["reference"])
    expected = {"A": ["A"], "B": ["B"], **{arm: [e["seedId"] for e in manifest["arms"][arm]] for arm in ("C", "D")}}
    want = {sid for ids in expected.values() for sid in ids}
    cells, ids_by_cell, missing = {}, {}, []
    for cell, directory in sorted(batches.items()):
        recs = read_batch(directory, manifest_sha)
        missing += [f"{cell} {sid}" for sid in sorted(want - set(recs))]
        unexpected = sorted(set(recs) - want)
        if unexpected:
            raise Stop(f"{cell}: unexpected seed records {unexpected[:3]}")
        for key in ("configSha256", "dataHash"):
            vals = {r[key] for r in recs.values()}
            if len(vals) > 1:
                raise Stop(f"{cell}: seed records disagree on {key}")
        cache = sc.trade_cache({sid: r["trades"] for sid, r in recs.items()})
        ids_by_cell[cell] = {sid: identities(r, days) for sid, r in recs.items()}
        bad_digest = [sid for sid, r in recs.items()
                      if (r.get("addOverride") or {}).get("digest") != coverage["digests"].get(sid)]
        if bad_digest:
            raise Stop(f"P7: {cell} applied directions differ from the manifest and trace for {bad_digest[:3]}")
        cells[cell] = {"seeds": len(recs), "identities": len(cache["records"]),
                       "configSha256": next(iter(recs.values()))["configSha256"] if recs else None}
    complete = not missing
    if ids_by_cell:
        common = set.intersection(*(set(v) for v in ids_by_cell.values()))
        sc.check_cells({c: {sid: v[sid] for sid in common} for c, v in ids_by_cell.items()})
    expected_ids = {"A": coverage["v3"], "B": coverage["armBEntries"], **coverage["entries"]}
    for cell, ids in ids_by_cell.items():
        sc.check_replay(ids, {sid: {d: tuple(e) if e else None for d, e in expected_ids[sid].items()} for sid in ids})
    return {"format": "e008-check/1", "status": "PASS" if complete else "INCOMPLETE", "complete": complete,
            "missing": missing, "cells": cells, "gates": {"P5": "pass", "P6": "pass", "P7": "pass",
                                                          "engineEqualsReplay": "pass"}}


def score_inputs(coverage, check, manifest, manifest_sha, batches, configs, reach=None):
    periods = manifest["periods"]
    runs, settings = {}, {}
    for cell in sc.CELLS:
        recs = read_batch(batches[cell], manifest_sha)
        cfg_bytes = Path(configs[cell]).read_bytes()
        if any(r["configSha256"] != sha256_bytes(cfg_bytes) for r in recs.values()):
            raise Stop(f"{cell}: the config does not match the seed records")
        settings[cell] = json.loads(cfg_bytes)["settings"]
        runs[cell] = {"A": recs["A"]["trades"] if "A" in recs else [],
                      "B": recs["B"]["trades"] if "B" in recs else [],
                      "C": {sid: r["trades"] for sid, r in recs.items() if sid[:1] == "C"},
                      "D": {sid: r["trades"] for sid, r in recs.items() if sid[:1] == "D"}}
    stops = [] if check.get("status") == "PASS" else [f"check status {check.get('status')}"]
    return {"periods": periods, "settings": settings, "runs": runs, "stops": stops,
            "expectedSeeds": {arm: [e["seedId"] for e in manifest["arms"][arm]] for arm in ("C", "D")},
            "binding": {t["date"]: t["decisionBinding"] for t in coverage["binding"]["trades"]},
            "insufficientReach": reach}


# --- storage manifest ------------------------------------------------------------------------------------------------

def file_entry(p, root):
    """Path, bytes, physical SHA-256 and, for a gzip file, the SHA-256 of its uncompressed content (the deflate bytes
    are not portable; the content digest is). JSON records add their schema, seed identity, bindings and status."""
    raw = p.read_bytes()
    e = {"path": p.relative_to(root).as_posix(), "bytes": len(raw), "sha256": sha256_bytes(raw)}
    try:
        content = gzip.decompress(raw) if p.name.endswith(".gz") else raw
    except (OSError, EOFError) as x:
        raise Stop(f"{e['path']}: a damaged or truncated gzip file ({x})")
    if p.name.endswith(".gz"):
        e["contentSha256"] = sha256_bytes(content)
    if p.name.endswith((".json", ".json.gz")):
        try:
            rec = json.loads(content)
        except ValueError as x:
            raise Stop(f"{e['path']}: not JSON ({x})")
        if isinstance(rec, dict):
            for k in ("format", "seedId", "arm", "manifestSha256", "configSha256", "status", "from", "to"):
                if k in rec:
                    e[k] = rec[k]
    return e


def storage_manifest(root):
    root = Path(root)
    files = sorted(p for p in root.rglob("*") if p.is_file())
    return {"format": "e008-storage/1", "files": [file_entry(p, root) for p in files],
            "note": "physical SHA-256 per file; gzip records also carry the content SHA-256 of their JSON"}


def verify_storage(manifest, root):
    root = Path(root)
    problems = []
    listed = set()
    for f in manifest["files"]:
        p = root / f["path"]
        listed.add(f["path"])
        if not p.is_file():
            problems.append(f"missing {f['path']}")
        elif p.stat().st_size != f["bytes"] or sha256_file(p) != f["sha256"]:
            if "contentSha256" not in f:
                problems.append(f"changed {f['path']}")
                continue
            try:                                  # a gzip file: tell a recompressed copy from a changed record
                same = sha256_bytes(gzip.decompress(p.read_bytes())) == f["contentSha256"]
            except (OSError, EOFError) as x:
                problems.append(f"unreadable {f['path']}: {x}")
                continue
            problems.append(f"{'recompressed, content identical' if same else 'changed'} {f['path']}")
    extra = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()
                   and p.relative_to(root).as_posix() not in listed)
    problems += [f"unlisted {x}" for x in extra]
    return problems


# --- parity comparisons P1-P4 (design 8.2): equality only ------------------------------------------------------------

def _diff(a, b, path, out, limit):
    if len(out) >= limit:
        out.append(None)
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append({"path": f"{path}.{k}", "only": "expected" if k in a else "actual"})
            else:
                _diff(a[k], b[k], f"{path}.{k}", out, limit)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append({"path": path, "lengths": [len(a), len(b)]})
        for i, (x, y) in enumerate(zip(a, b)):
            _diff(x, y, f"{path}[{i}]", out, limit)
    elif type(a) is not type(b) or a != b:
        out.append({"path": path, "expected": a, "actual": b})


def _run_view(rec, kind):
    """The compared part of a run file or a batch seed record."""
    if "details" in rec or "startedAt" in rec:      # a CLI run file
        trades, dates = rec["details"]["trades"], rec["dataDates"]
        errors, data_hash = rec["details"].get("dataErrors"), rec["manifest"]["dataHash"]
        digest = (rec["details"].get("addOverride") or {}).get("digest")
    else:                                            # a batch seed record
        trades, dates, errors, data_hash = rec["trades"], rec["dataDates"], rec.get("dataErrors"), rec["dataHash"]
        digest = (rec.get("addOverride") or {}).get("digest")
    if kind == "full":
        full = {k: v for k, v in rec.items() if k not in VOLATILE_RUN_FIELDS}
        full["manifest"] = {k: v for k, v in rec["manifest"].items() if k not in VOLATILE_MANIFEST_FIELDS}
        return full, trades
    view = {"status": rec["status"], "trades": trades, "dataDates": dates, "dataErrors": errors,
            "dataHash": data_hash}
    if digest is not None:
        view["addOverrideDigest"] = digest
    return view, trades


def compare_runs(expected, actual, kind, limit=20):
    """kind 'full': the whole run record except the volatile fields (P1: the new JAR against a pinned run);
    kind 'trades': status, every field of every trade, data dates, data errors, data hash and, when both carry it,
    the applied-direction digest (P2-P4). Exact equality; the record holds counts and, on a mismatch only, the first
    differing paths with their values."""
    if kind not in ("full", "trades"):
        raise Invalid(f"kind {kind}")
    ev, et = _run_view(expected, kind)
    av, at = _run_view(actual, kind)
    if kind == "trades" and ("addOverrideDigest" in ev) != ("addOverrideDigest" in av):
        ev.pop("addOverrideDigest", None)
        av.pop("addOverrideDigest", None)
    diffs = []
    _diff(ev, av, "$", diffs, limit)
    truncated = bool(diffs) and diffs[-1] is None
    diffs = [d for d in diffs if d is not None]
    trace = lambda r: len(((r.get("details") or {}).get("trace")) or [])
    return {"format": PARITY_FORMAT, "kind": kind, "status": "PASS" if not diffs else "FAIL",
            "compared": {"trades": [len(et), len(at)], "traceRows": [trace(expected), trace(actual)]},
            "mismatches": len(diffs), "truncated": truncated, "firstMismatches": diffs,
            "ignored": {"run": list(VOLATILE_RUN_FIELDS), "manifest": list(VOLATILE_MANIFEST_FIELDS)}
            if kind == "full" else "fields outside the trade view"}


# --- CLI -----------------------------------------------------------------------------------------------------------

def _pairs(values):
    out = {}
    for v in values or []:
        if "=" not in v:
            raise Invalid(f"expected CELL=PATH, got {v}")
        k, p = v.split("=", 1)
        if k in out:
            raise Invalid(f"{k} given twice")
        out[k] = p
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("manifest")
    m.add_argument("--run", required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--dev-end", default=DEV_END)
    m.add_argument("--n-seeds", type=int, default=rnd.N_SEEDS)
    c = sub.add_parser("coverage")
    for a in ("--run", "--manifest", "--manifest-sha256", "--out"):
        c.add_argument(a, required=True)
    c.add_argument("--summary-out")
    c.add_argument("--cell-config", action="append")
    q = sub.add_parser("parity")
    for a in ("--gate", "--expected", "--actual", "--kind", "--out"):
        q.add_argument(a, required=True)
    s = sub.add_parser("seed-config")
    for a in ("--config", "--manifest", "--seed", "--out"):
        s.add_argument(a, required=True)
    k = sub.add_parser("check")
    for a in ("--coverage", "--manifest", "--manifest-sha256", "--out"):
        k.add_argument(a, required=True)
    k.add_argument("--batch", action="append", required=True)
    g = sub.add_parser("score")
    for a in ("--coverage", "--check", "--manifest", "--manifest-sha256", "--out"):
        g.add_argument(a, required=True)
    g.add_argument("--batch", action="append", required=True)
    g.add_argument("--config", action="append", required=True)
    g.add_argument("--reach")
    g.add_argument("--summary-out")
    t = sub.add_parser("storage")
    t.add_argument("--root", required=True)
    t.add_argument("--out")
    t.add_argument("--verify")
    args = ap.parse_args(argv)
    meta = {"code": code_binding(), "provenance": provenance()}
    try:
        if args.cmd == "manifest":
            data = rnd.manifest_bytes(manifest_from_run(load_json(args.run), args.dev_end, args.n_seeds))
            info = write_new(args.out, data)
            print(json.dumps({"sha256": info["sha256"], "bytes": info["bytes"]}))
        elif args.cmd == "coverage":
            data, manifest = read_manifest(args.manifest, args.manifest_sha256)
            rec = coverage_record(load_json(args.run), args.run, data, manifest,
                                  _pairs(args.cell_config) if args.cell_config else None)
            full = write_json(args.out, {**rec, **meta})
            print(json.dumps(full))
            if args.summary_out:
                print(json.dumps(write_json(args.summary_out, {**rp.coverage_summary(rec), **meta,
                                                               "fullRecord": full})))
            if rec["scenarioFill"]["stop"]:
                raise Stop("scenario fill: a frozen arm or seed selects an invalid scenario entry fill; "
                           "stop before real economic execution (see scenarioFill in the coverage record)")
        elif args.cmd == "parity":
            rec = compare_runs(load_json(args.expected), load_json(args.actual), args.kind)
            rec = {**rec, "gate": args.gate, "inputs": {"expected": input_record(args.expected),
                                                        "actual": input_record(args.actual)}}
            print(json.dumps({**write_json(args.out, {**rec, **meta}), "status": rec["status"],
                              "mismatches": rec["mismatches"]}))
            if rec["status"] != "PASS":
                raise Stop(f"{args.gate}: {rec['mismatches']} mismatches")
        elif args.cmd == "seed-config":
            manifest = json.loads(Path(args.manifest).read_bytes())
            cfg = seed_config(load_json(args.config), manifest, args.seed)
            write_json(args.out, cfg)
        elif args.cmd == "check":
            data, manifest = read_manifest(args.manifest, args.manifest_sha256)
            try:
                rec = check_record(load_json(args.coverage), manifest, args.manifest_sha256, _pairs(args.batch))
            except Stop as e:
                write_json(args.out, {"format": "e008-check/1", "status": "STOP", "reason": str(e), **meta})
                raise
            print(json.dumps(write_json(args.out, {**rec, **meta})))
        elif args.cmd == "score":
            data, manifest = read_manifest(args.manifest, args.manifest_sha256)
            reach = load_json(args.reach) if args.reach else None
            inputs = score_inputs(load_json(args.coverage), load_json(args.check), manifest, args.manifest_sha256,
                                  _pairs(args.batch), _pairs(args.config), reach)
            rec = sc.score(inputs)
            full = write_json(args.out, {**rec, **meta})
            print(json.dumps(full))
            if args.summary_out:
                print(json.dumps(write_json(args.summary_out, {**sc.score_summary(rec), **meta, "fullRecord": full})))
        elif args.cmd == "storage":
            if args.verify:
                problems = verify_storage(load_json(args.verify), args.root)
                print(json.dumps({"problems": problems}))
                return 3 if problems else 0
            if not args.out:
                raise Invalid("storage needs --out or --verify")
            print(json.dumps(write_json(args.out, storage_manifest(args.root))))
    except (Invalid, FileExistsError) as e:
        print(f"invalid: {e}", file=sys.stderr)
        return 2
    except (Stop, rnd.ManifestError) as e:
        print(f"STOP: {e}", file=sys.stderr)
        return 3
    except Exception as e:                        # never a verdict: an unexpected error is reported as such
        import traceback
        traceback.print_exc()
        print(f"ERROR (unexpected, not a validation result): {type(e).__name__}: {e}", file=sys.stderr)
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
