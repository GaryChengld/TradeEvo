"""E023 Phase 1: the user's post-result adjudication of the baseline regression (Option A), recorded as new files.

Reads only archived outputs and archived control records. Reads no raw data, runs nothing, changes no earlier record.
Usage: python -B adjudicate.py
"""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("regression", HERE / "regression.py")
reg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reg)  # constants and comparison functions only; main() is not run

METRIC = "daysWithDataErrors"


def main():
    manifest = json.loads((HERE / "output-manifest.json").read_text(encoding="utf-8"))
    root = Path(manifest["root"])
    for e in manifest["files"]:
        if reg.sha(root / e["path"]) != e["sha256"]:
            reg.stop("archived output changed: " + e["path"])
    if reg.sha(HERE / "regression.py") != manifest["repositoryScripts"]["regression.py"]:
        reg.stop("regression.py changed since the runs")
    out = reg.OUT
    prov = json.loads((out / "execution-provenance.json").read_text(encoding="utf-8"))
    report = json.loads((out / "baseline-regression-report.json").read_text(encoding="utf-8"))
    if report["verdict"] != "STOP" or len(report["failed"]) != 8:
        reg.stop("unexpected original result")
    runs = {}
    for key, r in report["runs"].items():
        stored_path = Path(prov["storedRecords"][key]["path"])
        new_path = Path(r["newFile"])
        if reg.sha(stored_path) != prov["storedRecords"][key]["sha256"] or reg.sha(new_path) != r["newSha256"]:
            reg.stop("record identity " + key)
        old, new = reg.load(stored_path), reg.load(new_path)
        errors = [e["date"] for e in old["details"]["dataErrors"]]
        if errors != reg.EXCLUDED or old["metrics"][METRIC] != 2 or new["metrics"][METRIC] != 0 or new["details"]["dataErrors"]:
            reg.stop("the difference is not the known input-range change: " + key)
        co, cn = reg.canonical(old), reg.canonical(new)
        co["metrics"].pop(METRIC)
        cn["metrics"].pop(METRIC)
        if reg.digest(co) != reg.digest(cn):
            reg.stop("another unexplained difference: " + key)
        steps = old["details"].get("trace")
        runs[key] = {
            "original": "FAIL", "adjudicated": "PASS - APPROVED NON-SEMANTIC EXCEPTION",
            "archivedDataErrorDates": errors, "archivedMetric": 2, "currentMetric": 0,
            "canonicalSha256WithoutTheMetric": reg.digest(cn), "newSha256": r["newSha256"],
            "storedSha256": prov["storedRecords"][key]["sha256"],
            "stepDecisionsCompared": len(steps) if steps else 0,
            "stepDecisionsIdentical": len(steps) if steps and steps == new["details"]["trace"] else 0,
            "daySummaries": len(old["details"]["days"]), "trades": len(old["details"]["trades"]),
        }
        if steps and runs[key]["stepDecisionsIdentical"] != len(steps):
            reg.stop("step decisions " + key)
    doc = {
        "format": "e023-regression-adjudication/1", "date": "2026-12-07",
        "decidedBy": "user, 'E023 Phase 1 Regression Adjudication & Outcome-free Coverage Continuation', Option A",
        "acceptanceTiming": "POST-RESULT HUMAN ADJUDICATION",
        "exception": "metrics." + METRIC,
        "scope": "this metric of these eight runs only; not a general waiver of hash or field differences",
        "originalResult": "8/8 FAIL", "adjudicatedResult": "8/8 PASS - APPROVED NON-SEMANTIC EXCEPTION",
        "excludedRawDataRead": False, "baselinesRerun": False,
        "implementationCommit": prov["implementationCommit"], "jarSha256": prov["jar"]["sha256"],
        "designSha256": prov["designSha256"], "configurationManifestSha256": prov["configurationManifestSha256"],
        "pricingModelsSha256": prov["pricingModelsFile"]["sha256"],
        "parityScope": {
            "stepLevel": "base cells only: v3 10,220 of 10,220 and v25 10,220 of 10,220 decision records",
            "tradeAndDayLevel": "8 of 8 runs: all trade fields and all day summaries (non-base cells store no step trace)",
        },
        "runs": runs,
    }
    with open(HERE / "regression-adjudication.json", "xb") as f:
        f.write((json.dumps(doc, indent=1) + "\n").encode("utf-8"))
    for k, v in runs.items():
        print(k, v["adjudicated"][:4], "steps", v["stepDecisionsIdentical"], "/", v["stepDecisionsCompared"], "days",
              v["daySummaries"], "trades", v["trades"])
    print("record", reg.sha(HERE / "regression-adjudication.json"))


if __name__ == "__main__":
    sys.exit(main())
