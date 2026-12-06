"""E008 Phase 2 provenance: verify every bound input by SHA-256 before any real content is parsed.
Raw data files are hashed as bytes (never parsed) and only for dates 2026-04-01..2026-11-24.
Usage: python -B e008_provenance.py CLONE OUT_JSON"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

CLONE = Path(sys.argv[1])
OUT = Path(sys.argv[2])
SHARED = Path("C:/Workspaces/sharedData/ODTE-SPX")
RAW = SHARED / "rawdata"
RESULTS = SHARED / "backtest-results"
COMMIT = "044701f119329e01e53ffa192a4980972b69247b"
FIRST, LAST = "2026-04-01", "2026-11-24"
RUNS = {"1-1": ("20261204-011356-60461730", "55c1a97a4464a612076a897fdfd58d132f2cf7ca4fadd2115aaa4da7515a3b60"),
        "0.6-0.6": ("20261204-011406-c748fa3a", "e8da665d9fd8610f838971e25f3a4f974123783d10d4eb1b6d97ce3f0ce4b131"),
        "0.6-1.0": ("20261204-011415-c2146c24", "6c394e385560a21c078b3e2f6f3c300d2709c0b0e9e36c5b5a430e1c7600965a"),
        "1.0-0.6": ("20261204-011423-543ac7b8", "a06591edb34b7e68c2cfe8e9a461ade189de9603c944df33639ec5f1a5970916")}
EXPECTED = {
    "v3Config": ("strategies/odte-spx-credit-spread/odte-spx-credit-spread.json",
                 "7051c9138fa8a87f53f978f3d652955119a27beb86c06ea6c5792362a40e6913"),
    "pricingConfig": ("config/pricing-models.json", "932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce"),
    "design": ("strategies/odte-spx-credit-spread/experiments/E008-add-information-value.md",
               "fefc25e4d0fa790b6e419eb129974f446437118499eb0bdfc8961ebdd4c6c1d5"),
    "e008-randomization.py": ("scripts/e008-randomization.py",
                              "e268952fa183a08073e208919d6924943e75ca44a24f847b6771ae3037de70cf"),
    "e008-replay.py": ("scripts/e008-replay.py", "b21c6050d6d00318287dc5bba5d7329af69efacd9c3d7f6378d866330ce79fd4"),
    "e008-score.py": ("scripts/e008-score.py", "00c5d866a6b6926831ee9ed3fa6e4c90be4b5ad24d9275471fdc0af7ccbb0712"),
    "e008-add-information-value.py": ("scripts/e008-add-information-value.py",
                                      "8f392e00cc202968da1c82ac6ade04d55d9a1d7edbb2b3694b4d819fe7e05849"),
}
RAW_OVERALL = "90076494fa782c314d26a226cb68443f344929e21af3e08f13fa78422fefdbb2"
RAW_FILES = 148


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


problems = []


def check(name, actual, expected):
    if actual != expected:
        problems.append(f"{name}: {actual} != {expected}")
    return actual


rec = {"format": "e008-provenance/1", "commit": COMMIT, "range": [FIRST, LAST]}
head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=CLONE, capture_output=True, text=True).stdout.strip()
dirty = subprocess.run(["git", "status", "--porcelain"], cwd=CLONE, capture_output=True, text=True).stdout.strip()
autocrlf = subprocess.run(["git", "config", "core.autocrlf"], cwd=CLONE, capture_output=True, text=True).stdout.strip()
check("clone HEAD", head, COMMIT)
check("clone clean", dirty, "")
check("clone core.autocrlf", autocrlf, "false")
rec["clone"] = {"head": head, "clean": dirty == "", "autocrlf": autocrlf}
rec["files"] = {}
for name, (rel, want) in EXPECTED.items():
    rec["files"][name] = {"path": rel, "sha256": check(name, sha(CLONE / rel), want)}
for name in sorted((CLONE / "strategies/odte-spx-credit-spread/experiments/E008").iterdir()):
    rec["files"]["E008/" + name.name] = {"path": name.relative_to(CLONE).as_posix(), "sha256": sha(name)}
jar = CLONE / "tradeevo-app/target/tradeevo.jar"
rec["jar"] = {"path": jar.as_posix(), "sha256": sha(jar), "bytes": jar.stat().st_size} if jar.is_file() else None
if rec["jar"] is None:
    problems.append("JAR missing in the clone")
rec["runs"] = {}
for cell, (run_id, want) in RUNS.items():
    p = RESULTS / f"{run_id}.json"
    rec["runs"][cell] = {"runId": run_id, "path": p.as_posix(), "sha256": check(f"run {cell}", sha(p), want),
                         "bytes": p.stat().st_size}
names = sorted(n.name for n in RAW.iterdir() if n.name.endswith(".json"))
in_range = [n for n in names if f"{FIRST}.json" <= n <= f"{LAST}.json"]
files = {n[:-5]: sha(RAW / n) for n in in_range}
overall = hashlib.sha256("".join(f"{d}:{h}\n" for d, h in files.items()).encode()).hexdigest()
check("raw file count", len(files), RAW_FILES)
check("raw overall", overall, RAW_OVERALL)
rec["rawData"] = {"dir": RAW.as_posix(), "files": len(files), "overall": overall, "first": min(files),
                  "last": max(files), "filesAfterRangeNotOpened": sum(1 for n in names if n > f"{LAST}.json")}
rec["problems"] = problems
rec["status"] = "PASS" if not problems else "STOP"
OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "x", encoding="utf-8", newline="\n") as f:
    f.write(json.dumps(rec, indent=2, sort_keys=True) + "\n")
print(json.dumps({"status": rec["status"], "problems": problems, "jar": rec["jar"] and rec["jar"]["sha256"],
                  "raw": [len(files), overall[:12]]}))
sys.exit(0 if not problems else 3)
