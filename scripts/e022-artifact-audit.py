#!/usr/bin/env python
"""E022 limited artifact-contract audit (design 22.12): the formats of the HISTORICAL files E022 reuses and of the
engine's real output, checked as non-economic metadata and schema only.

  python -B scripts/e022-artifact-audit.py --bindings B --bindings-sha256 H [--cand-dir D] [--rerun-dir D] --out FILE

Checked: E008's storage manifest (format, entry keys, relative paths, SHA-256 representation); for every run: status,
run-manifest fields, engine commit representation (7-40 lowercase hex), strategy version against the bound config,
pricing-scenario identifier against the cell name, trace availability against the config, date-range representation,
required trade fields (presence only), SHA-256 representation of every bound hash. Trade values are never read or
printed. The output is create-only. Exit 0 when every check passes, 3 on a failed check (reported, never repaired).
"""

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("e022_for_audit", HERE / "e022-add-threshold.py")
e22 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e22)
drv = e22.drv

SHA = re.compile(r"[0-9a-f]{64}")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
RUN_KEYS = ("runId", "status", "mode", "strategy", "manifest", "dataDates", "startDate", "endDate", "details", "ruleStats")
MANIFEST_KEYS = ("engineVersion", "engineCommit", "engineDirty", "dataHash", "strategyHash", "strategyClass", "dataset")
DETAIL_KEYS = ("trades", "dataErrors")


def walk_shas(o, path=""):
    """Every key named sha256 / *Sha256 / overall / dataHash in a bindings record."""
    if isinstance(o, dict):
        for k, v in o.items():
            if isinstance(v, str) and (k.lower().endswith("sha256") or k in ("overall", "dataHash")):
                yield f"{path}.{k}", v
            else:
                yield from walk_shas(v, f"{path}.{k}")


def audit_run(name, run, cfg, cell, bound_commit, expect_trace):
    p = []
    for k in RUN_KEYS:
        if k not in run:
            p.append(f"{name}: run lacks {k}")
    m = run.get("manifest") or {}
    for k in MANIFEST_KEYS:
        if k not in m:
            p.append(f"{name}: manifest lacks {k}")
    if run.get("status") != "COMPLETED":
        p.append(f"{name}: status {run.get('status')!r}")
    if run.get("mode") != "BACKTEST":
        p.append(f"{name}: mode {run.get('mode')!r}")
    c = m.get("engineCommit")
    if not (isinstance(c, str) and e22.SHORT_COMMIT.fullmatch(c)):
        p.append(f"{name}: engineCommit {c!r} is not 7-40 lowercase hex")
    elif bound_commit and e22.commit_identity_problems(c, bound_commit):
        p.append(f"{name}: engineCommit {c} is not the bound commit")
    if m.get("engineDirty") is not False:
        p.append(f"{name}: engineDirty {m.get('engineDirty')!r}")
    for k in ("dataHash", "strategyHash"):
        if not (isinstance(m.get(k), str) and SHA.fullmatch(m[k])):
            p.append(f"{name}: manifest.{k} is not a lowercase 64-hex SHA-256")
    st = run.get("strategy") or {}
    if st.get("version") != cfg.get("version"):
        p.append(f"{name}: strategy version {st.get('version')!r} != config {cfg.get('version')!r}")
    ps = (st.get("settings") or {}).get("priceScenario") or {"entryMultiplier": 1.0, "markMultiplier": 1.0}
    a, b = re.fullmatch(r"a([0-9.]+)-b([0-9.]+)", cell).groups()
    if (float(a), float(b)) != (ps.get("entryMultiplier"), ps.get("markMultiplier")):
        p.append(f"{name}: priceScenario {ps} does not match the cell {cell}")
    det = run.get("details") or {}
    for k in DETAIL_KEYS:
        if k not in det:
            p.append(f"{name}: details lack {k}")
    if ("trace" in det) != expect_trace or bool((st.get("settings") or {}).get("trace")) != expect_trace:
        p.append(f"{name}: trace availability differs from the config (expected {expect_trace})")
    dd = run.get("dataDates") or []
    if not dd or not all(isinstance(d, str) and DATE.fullmatch(d) for d in dd) or dd != sorted(dd) \
            or dd[0] < e22.RAW_FIRST or dd[-1] > e22.SEAL:
        p.append(f"{name}: dataDates are not sorted ISO dates inside {e22.RAW_FIRST}..{e22.SEAL}")
    for k in ("startDate", "endDate"):
        if not (isinstance(run.get(k), str) and DATE.fullmatch(run[k])):
            p.append(f"{name}: {k} is not an ISO date")
    if run.get("startDate") != e22.RAW_FIRST or run.get("endDate") != e22.SEAL:
        p.append(f"{name}: run range {run.get('startDate')}..{run.get('endDate')}")
    for t in det.get("trades") or []:
        miss = [f for f in e22.TRADE_FIELDS if f not in t]
        if miss:
            p.append(f"{name}: a trade lacks {miss}")
            break
    return p


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--bindings", required=True)
    ap.add_argument("--bindings-sha256", required=True)
    ap.add_argument("--cand-dir")
    ap.add_argument("--rerun-dir")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    bb = Path(args.bindings).read_bytes()
    if drv.sha256_bytes(bb) != args.bindings_sha256:
        print("STOP: bindings hash mismatch", file=sys.stderr)
        return 3
    b = json.loads(bb)
    checks, problems = {}, []

    def record(name, p):
        checks[name] = {"status": "PASS" if not p else "FAIL", "problems": p[:20]}
        problems.extend(p)

    # E008 storage manifest
    e8 = Path(b["e008Provenance"]["path"]).parent.parent
    p = []
    try:
        entries = e22.load_storage_manifest(e8 / "storage-phase2.json", e22.E008_STORAGE_SHA)
        raw = json.loads((e8 / "storage-phase2.json").read_bytes())
        keys = {k for f in raw["files"] for k in f}
        for k in ("path", "sha256"):
            if k not in keys:
                p.append(f"storage manifest entries lack {k}")
        for rel, sha in entries.items():
            if rel.startswith(("/", "phase2/")) or "\\" in rel or ".." in rel.split("/") or not SHA.fullmatch(sha):
                p.append(f"storage manifest entry {rel!r} is not a relative path with a lowercase SHA-256")
                break
        for f in ("coverage-full.json",) + tuple(f"p3/run-{c}" for c in e22.CELLS):
            if not any(k == f or k.startswith(f + "/") for k in entries):
                p.append(f"storage manifest has no entry for {f}")
    except e22.Stop as e:
        p.append(str(e))
    record("e008StorageManifest", p)

    # SHA-256 representation of every bound hash
    bad = [f"{k}={v[:12]}" for k, v in walk_shas({k: v for k, v in b.items() if k not in ("code", "checkout")})
           if not SHA.fullmatch(v)]
    bad += [f"code.{k}" for k, v in (b.get("code") or {}).items() if not SHA.fullmatch(v)]
    record("sha256Representation", bad)

    full = b.get("implementationCommit")
    cfg_path = {c: Path(b["refConfigs"][c]["path"]) for c in e22.CELLS}
    runs = {}
    for c in e22.CELLS:
        runs[f"v3 {c}"] = (json.loads(Path(b["v3Runs"][c]["path"]).read_bytes()), json.loads(cfg_path[c].read_bytes()), c, None)
        runs[f"v22 {c}"] = (json.loads(Path(b["v22Runs"][c]["path"]).read_bytes()),
                            json.loads(Path(b["v22Configs"][c]["path"]).read_bytes()), c, None)
    for label, d in (("cand", args.cand_dir), ("rerun", args.rerun_dir)):
        if not d:
            continue
        for sub in sorted(Path(d).glob("run-*")):
            if not sub.is_dir():
                continue
            files = list(sub.glob("*.json"))
            if len(files) != 1:
                record(f"{label} {sub.name}", [f"{len(files)} run files"])
                continue
            m = re.fullmatch(r"run-(?:([CDE])-)?(a[0-9.]+-b[0-9.]+)", sub.name)
            arm, cell = (m.group(1), m.group(2)) if m else (None, None)
            if cell not in e22.CELLS or (label == "cand") != bool(arm):
                record(f"{label} {sub.name}", [f"unexpected directory name {sub.name}"])
                continue
            cfg = b["candConfigs"][f"{arm}:{cell}"] if arm else b["refConfigs"][cell]
            runs[f"{label} {arm or ''}{cell}"] = (json.loads(files[0].read_bytes()),
                                                 json.loads(Path(cfg["path"]).read_bytes()), cell, full)
    for name, (run, cfg, cell, bound_commit) in runs.items():
        # old runs (v3 pinned, v22) carry the commit of E008's engine build; only new runs are tied to the bound commit
        record(f"run {name}", audit_run(name, run, cfg, cell, bound_commit, bool(cfg["settings"].get("trace"))))
    rec = {"format": "e022-artifact-audit/1", "status": "PASS" if not problems else "FAIL", "checks": checks,
           "runsChecked": len(runs), "bindingsSha256": args.bindings_sha256, "implementationCommit": full,
           "note": "non-economic metadata and schema only; no trade value was read or printed"}
    with open(args.out, "x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"status": rec["status"], "runsChecked": len(runs),
                      "failed": [k for k, v in checks.items() if v["status"] != "PASS"]}))
    return 0 if not problems else 3


if __name__ == "__main__":
    sys.exit(main())
