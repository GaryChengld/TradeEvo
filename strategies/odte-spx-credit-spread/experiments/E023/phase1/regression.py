"""E023 Phase 1: execution provenance and historical baseline regression (v3 and v25, four pricing cells each).

Reads only raw files named by the 146 valid dates (2026-04-06..2026-11-24); 2026-04-01 / 04-02 (EXCLUDED / INELIGIBLE)
and every date after 2026-11-24 are never opened. All outputs are create-only. Any identity or semantic difference stops.

Usage: python -B regression.py <clean clone of 4255d8b with the built jar>
"""
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[5]
SHARED = Path("C:/Workspaces/sharedData/ODTE-SPX")
RESULTS = SHARED / "backtest-results"
OUT = RESULTS / "E023" / "phase1-r2"  # phase1/ keeps the build log and the first attempt (wrong cwd)
JAVA = Path("C:/Program Files/Java/jdk-25.0.4.1/bin/java.exe")
SDIR = "strategies/odte-spx-credit-spread"
IMPL = "4255d8bb6f699188714311dca1c232cd66f3cf54"
DESIGN_SHA = "6489a458ca808fc30889e4723120b4e3a732831b97523f410568ef075272d657"
MANIFEST_SHA_PREFIX = "ec93dd8164fdb2a6"
BINDINGS_SHA = "9e4bb7e2a7838bede19f66ac78bbcb69696a6512a6fa8510c6cd3a062e3c48b3"
STORAGE_SHA = "6fb9d14a77bce59358bc5b0a54e2545ffd8100f208864114e0bb62efd3b05f59"
CELLS = ["a1.0-b1.0", "a0.6-b0.6", "a0.6-b1.0", "a1.0-b0.6"]
EXCLUDED = ["2026-04-01", "2026-04-02"]
FIRST, LAST, DEV_END = "2026-04-06", "2026-11-24", "2026-08-31"

# Declared BEFORE any run. Every other field must be identical, number text included.
NON_SEMANTIC = {
    "runId / startedAt / finishedAt": "run identity and clock",
    "manifest.engineCommit": "build commit differs by design",
    "startDate": "requested range starts 2026-04-06 (excluded days are not read)",
    "dataDates / manifest.dataFiles": "the two excluded files are absent; the other 146 entries must be identical",
    "manifest.dataHash": "overall hash over a 146-file set; per-file hashes are compared instead",
    "manifest.missingDates": "2026-04-03..05 fall before the new range start",
    "details.dataErrors": "the two excluded-day parse errors are absent",
    "warnings": "the two excluded-day skip warnings are absent; the missing-date summary counts 3 dates fewer",
}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def stop(msg):
    sys.exit("STOP: " + msg)


def write(name, doc):
    with open(OUT / name, "xb") as f:
        f.write((json.dumps(doc, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f, parse_float=str)  # compare number text, not parsed doubles


def git(*args, cwd=REPO):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def configs(clone):
    base = clone / SDIR
    out = {}
    for cell in CELLS:
        out[("v3", cell)] = base / ("odte-spx-credit-spread.json" if cell == "a1.0-b1.0" else f"experiments/E004/{cell}.json")
        out[("v25", cell)] = base / f"experiments/E022/v25-{cell}.json"
    return out


def stored_runs():
    if sha(RESULTS / "E022/phase2-r3/bindings.json") != BINDINGS_SHA:
        stop("E022 bindings.json identity")
    if sha(RESULTS / "E022/phase2-r3-storage.json") != STORAGE_SHA:
        stop("E022 phase2-r3-storage.json identity")
    bindings = load(RESULTS / "E022/phase2-r3/bindings.json")
    storage = {e["path"]: e for e in load(RESULTS / "E022/phase2-r3-storage.json")["files"]}
    out = {}
    for cell in CELLS:
        v3 = bindings["v3Runs"][cell]
        out[("v3", cell)] = (Path(v3["path"]), v3["sha256"], bindings["refConfigs"][cell]["sha256"])
        prefix = f"cand/run-E-{cell}/"
        entry = [p for p in storage if p.startswith(prefix)]
        if len(entry) != 1:
            stop("stored v25 run " + cell)
        out[("v25", cell)] = (RESULTS / "E022/phase2-r3" / entry[0], storage[entry[0]]["sha256"],
                              bindings["candConfigs"]["E:" + cell]["sha256"])
    for key, (path, expected, _) in out.items():
        if sha(path) != expected:
            stop(f"stored record identity {key}")
    return out


def provenance(clone):
    jar = clone / "tradeevo-app/target/tradeevo.jar"
    if git("rev-parse", "HEAD", cwd=clone) != IMPL or git("status", "--porcelain", cwd=clone):
        stop("clone is not a clean checkout of the implementation commit")
    if sha(clone / SDIR / "experiments/E023-final-design.md") != DESIGN_SHA:
        stop("frozen design identity")
    manifest_path = clone / SDIR / "experiments/E023/configuration-manifest.json"
    if not sha(manifest_path).startswith(MANIFEST_SHA_PREFIX):
        stop("configuration manifest identity")
    manifest = load(manifest_path)
    cand = {}
    for c in manifest["configs"]:
        actual = sha(clone / SDIR / "experiments/E023" / c["file"])
        derived = sha(clone / SDIR / "experiments" / c["derivedFrom"].split("experiments/")[1])
        if actual != c["sha256"] or derived != c["derivedFromSha256"]:
            stop("candidate configuration identity " + c["file"])
        cand[c["file"]] = actual
    if len(cand) != 12:
        stop("expected 12 candidate configurations")
    unchanged = ["config/pricing-models.json", "tradeevo-core", "tradeevo-app/src/main/java/com/tradeevo/pricing",
                 SDIR + "/odte-spx-credit-spread.json", SDIR + "/experiments/E004"]
    for base in ["6974ee9", "7ff4af7", "8052133"]:
        if git("diff", "--name-only", base, IMPL, "--", *unchanged):
            stop("core / pricing / v3 changed since " + base)
    for base in ["7ff4af7", "8052133"]:
        if git("diff", "--name-only", base, IMPL, "--", SDIR + "/experiments/E022"):
            stop("v25 files changed since " + base)
    stored = stored_runs()
    cfg = configs(clone)
    for key, path in cfg.items():
        if sha(path) != stored[key][2]:
            stop(f"baseline configuration identity {key}")
    ref = load(stored[("v3", "a1.0-b1.0")][0])
    files = {f["date"]: f["sha256"] for f in ref["manifest"]["dataFiles"]}
    dates = sorted(d for d in files if d not in EXCLUDED)
    if len(dates) != 146 or dates[0] != FIRST or dates[-1] != LAST or sum(d <= DEV_END for d in dates) != 95:
        stop("valid-day set")
    # The manifest's per-file hash is over the file's canonical JSON (engine RunManifest), so input identity is checked by
    # comparing every run's manifest entries with the stored ones. Raw byte hashes of the open files are recorded here.
    raw = {d: sha(SHARED / "rawdata" / f"{d}.json") for d in dates}
    doc = {
        "format": "e023-phase1-provenance/1",
        "designSha256": DESIGN_SHA, "implementationCommit": IMPL,
        "configurationManifestSha256": sha(manifest_path), "candidateConfigs": cand,
        "baselineConfigs": {f"{v}:{c}": sha(p) for (v, c), p in cfg.items()},
        "storedRecords": {f"{v}:{c}": {"path": str(p).replace("\\", "/"), "sha256": s} for (v, c), (p, s, _) in stored.items()},
        "jar": {"sha256": sha(jar), "bytes": jar.stat().st_size},
        "java": subprocess.run([str(JAVA), "-version"], capture_output=True, text=True).stderr.strip().splitlines(),
        "platform": sys.platform, "python": sys.version.split()[0], "cpuCount": os.cpu_count(),
        "pricingModel": ref["manifest"]["assumptions"].get("pricing"),
        "pricingModelsFile": {"path": "config/pricing-models.json", "sha256": sha(clone / "config/pricing-models.json")},
        "input": {"dir": "C:/Workspaces/sharedData/ODTE-SPX/rawdata", "files": 146, "first": FIRST, "last": LAST,
                  "development": 95, "reference": 51, "excludedNotRead": EXCLUDED,
                  "perFileCanonicalJsonSha256Expected": {d: files[d] for d in dates}, "perFileRawBytesSha256": raw},
        "unchanged": "tradeevo-core, pricing simulator, v3 and v25 files: no git difference",
        "trackBTip": git("rev-parse", "track-b/initialize-market-research"),
        "nonSemanticDeclaredBeforeRuns": NON_SEMANTIC,
    }
    write("execution-provenance.json", doc)
    return jar, cfg, stored


def canonical(run):
    r = json.loads(json.dumps(run))
    for k in ["runId", "startedAt", "finishedAt", "startDate"]:
        r.pop(k, None)
    r["dataDates"] = [d for d in r["dataDates"] if d not in EXCLUDED]
    m = r["manifest"]
    m.pop("engineCommit")
    m.pop("dataHash")
    m["dataFiles"] = [f for f in m["dataFiles"] if f["date"] not in EXCLUDED]
    m["missingDates"] = [d for d in m["missingDates"] if d >= FIRST]
    r["details"].pop("dataErrors", None)
    r["warnings"] = [w for w in r["warnings"]
                     if not w.startswith(tuple(d + ": skipped" for d in EXCLUDED)) and "have no data file" not in w]
    return r


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def sections(r):
    d = r["details"]
    trades = d["trades"]

    def pick(*keys):
        return [{k: t.get(k) for k in keys} for t in trades]

    some = trades[0]
    entry_keys = [k for k in some if k in ("date", "side", "shortStrike", "longStrike", "entryTime", "modelPrice", "entryCredit",
                                             "credit", "entryPrice")]
    exit_keys = [k for k in some if k in ("date", "exitTime", "exitReason", "reason", "exitPrice", "exitDebit", "pnl")]
    return {
        "dailyDecisions(days)": d["days"],
        "stepDecisions(trace)": d.get("trace"),
        "entries": pick(*entry_keys),
        "exitsAndPnl": pick(*exit_keys),
        "tradesAllFields": trades,
        "aggregateMetrics": r["metrics"],
        "groups": d["groups"],
        "ruleStats": r["ruleStats"],
        "assumptions": r["manifest"]["assumptions"],
        "tradeFieldNames": sorted(some),
    }


def main():
    clone = Path(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    jar, cfg, stored = provenance(clone)
    print("provenance PASS", flush=True)
    report = {"format": "e023-baseline-regression/1", "nonSemanticDeclaredBeforeRuns": NON_SEMANTIC, "runs": {}}
    failed = []
    for (version, cell), config in cfg.items():
        key = f"{version}:{cell}"
        out_dir = OUT / "regression" / f"{version}-{cell}"
        out_dir.mkdir(parents=True)
        started = time.perf_counter()
        p = subprocess.run([str(JAVA), "-jar", str(jar), "backtest", "--config", str(config), "--from", FIRST, "--to", LAST,
                            "--data-dir", str(SHARED), "--out", str(out_dir)], capture_output=True, cwd=clone)
        seconds = round(time.perf_counter() - started, 1)
        (OUT / "regression" / f"{version}-{cell}.log").write_bytes(p.stdout + p.stderr)
        produced = list(out_dir.glob("*.json"))
        if p.returncode != 0 or len(produced) != 1:
            stop(f"run failed {key} exit {p.returncode}")
        new, old = load(produced[0]), load(stored[(version, cell)][0])
        cn, co = canonical(new), canonical(old)
        sn, so = sections(new), sections(old)
        mismatched = [k for k in sn if sn[k] != so[k]]
        differing_top = sorted(k for k in set(cn) | set(co) if cn.get(k) != co.get(k))
        same = digest(cn) == digest(co) and not mismatched and new["status"] == "COMPLETED"
        if not same:
            failed.append(key)
        trades = new["details"]["trades"]
        report["runs"][key] = {
            "newFile": str(produced[0]).replace("\\", "/"), "newSha256": sha(produced[0]), "storedSha256": stored[(version, cell)][1],
            "rawByteIdentity": sha(produced[0]) == stored[(version, cell)][1],
            "canonicalIdentity": same, "canonicalSha256": {"new": digest(cn), "stored": digest(co)},
            "sections": {k: {"identical": sn[k] == so[k], "sha256": digest(sn[k])} for k in sn},
            "differingCanonicalKeys": differing_top, "mismatchedSections": mismatched,
            "strategyHashEqual": new["manifest"]["strategyHash"] == old["manifest"]["strategyHash"],
            "trades": len(trades), "days": len(new["details"]["days"]),
            "unresolved": sum(1 for t in trades if "UNRESOLVED" in json.dumps(t)),
            "traceSteps": len(new["details"].get("trace") or []), "seconds": seconds,
        }
        print(key, "canonical", same, "raw", report["runs"][key]["rawByteIdentity"], "trades", len(trades), seconds, "s",
              differing_top, mismatched, flush=True)
    if git("status", "--porcelain", cwd=clone):
        stop("the runs changed the clean clone")
    report["verdict"] = "PASS" if not failed else "STOP"
    report["failed"] = failed
    write("baseline-regression-report.json", report)
    print("VERDICT", report["verdict"])
    if failed:
        stop("baseline regression mismatch " + ", ".join(failed))


if __name__ == "__main__":
    main()
