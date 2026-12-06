"""E008 closing: does the descriptive equality tolerance (1e-9, descriptive-analysis.json) change any rank against the
formal tolerance (1e-6, score-full.json)? Reads only the fixed Phase 3 records (hash-checked first); regenerates no
formal score. Usage: python -B e008_tolerance_check.py OUT_JSON"""
import hashlib
import json
import sys
from pathlib import Path

P3 = Path("C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E008/phase3")
WANT = {"score-full.json": "7fa06929af0711b29df1b80b04ca8432ee2bdd96874a86d8911f7a6c5fc2e63e",
        "descriptive-analysis.json": "bcceaba761a92dfae98db5ba9c14d65adefd0c7ce0c6b8f6aeaed14283342403"}
blobs = {}
for name, sha in WANT.items():
    b = (P3 / name).read_bytes()
    if hashlib.sha256(b).hexdigest() != sha:
        sys.exit(f"hash mismatch {name}")
    blobs[name] = json.loads(b)
formal, desc = blobs["score-full.json"], blobs["descriptive-analysis.json"]

compared, diffs, formal_only = 0, [], 0
for cell, arms in formal["distributions"].items():
    for arm in ("C", "D"):
        for period in ("combined", "development", "reference"):
            fd = arms[arm][period]
            dd = desc["cells"][cell][arm][period]
            for metric, f in fd.items():
                if "v3Rank" not in f:
                    continue
                d = dd.get(metric)
                if not d or "v3Rank" not in d:
                    formal_only += 1
                    continue
                compared += 1
                if abs(f["v3Rank"] - d["v3Rank"]) > 1e-12 or f["v3Ties"] != d["equal"]:
                    diffs.append({"cell": cell, "arm": arm, "period": period, "metric": metric,
                                  "formalRank": f["v3Rank"], "formalTies": f["v3Ties"],
                                  "descriptiveRank": d["v3Rank"], "descriptiveEqual": d["equal"]})
# the formal endpoint ranks (ranks section) against the descriptive total
endpoint = []
for cell, arms in formal["ranks"].items():
    for arm in ("C", "D"):
        for period, r in arms[arm].items():
            d = desc["cells"][cell][arm][period]["total"]
            endpoint.append({"cell": cell, "arm": arm, "period": period, "formalRank": r["rank"],
                             "formalBelow": r["below"], "formalTies": r["ties"], "descriptiveBelow": d["below"],
                             "descriptiveEqual": d["equal"],
                             "agree": r["below"] == d["below"] and r["ties"] == d["equal"]})
out = {"format": "e008-tolerance-check/1", "inputs": WANT, "formalTolerance": "1e-6 (exact fractions)",
       "descriptiveTolerance": "1e-9 (floats)", "metricRanksCompared": compared,
       "metricRanksOnlyInFormal": formal_only, "metricRankDifferences": diffs,
       "endpointRanks": endpoint, "endpointAllAgree": all(e["agree"] for e in endpoint),
       "conclusion": ("no difference" if not diffs and all(e["agree"] for e in endpoint) else "differences listed")}
with open(sys.argv[1], "x", encoding="utf-8", newline="\n") as fh:
    fh.write(json.dumps(out, indent=1) + "\n")
print(json.dumps({k: v for k, v in out.items() if k not in ("endpointRanks",)}, indent=1)[:3000])
