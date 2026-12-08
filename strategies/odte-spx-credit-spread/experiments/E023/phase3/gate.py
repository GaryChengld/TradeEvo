"""E023 pre-backtest G1 gate: input provenance, identities and the freeze of the scoring tools. No candidate economics.

2026-04-01 / 04-02 are not opened: their per-file hashes come from two archived records.
Usage: python -B gate.py <E023 clean clone>      (create-only: pre-backtest-gate.json)
"""
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
E023 = HERE.parent
STRATEGY = E023.parents[1]
SHARED = Path("C:/Workspaces/sharedData/ODTE-SPX")
RESULTS = SHARED / "backtest-results" / "E023"
SEAL, EXCLUDED, DEV_END = "2026-11-24", ("2026-04-01", "2026-04-02"), "2026-08-31"
RAW_OVERALL = "90076494fa782c314d26a226cb68443f344929e21af3e08f13fa78422fefdbb2"
DAYS_SHA = "02bd591a7ac825f448851164d2a578c1589d64ff1ddf7738a8b5bdcbddf59c57"
JAR_SHA = "aeec37ff52bc53b9f2e2e51ed5182aabe78da792893700ecf454a2a3b2941f0e"
DESIGN_SHA = "6489a458ca808fc30889e4723120b4e3a732831b97523f410568ef075272d657"
IMPL = "4255d8bb6f699188714311dca1c232cd66f3cf54"
TOOLS = ["score.py", "test_score.py", "parity.py", "test_parity.py", "run.py", "gate.py", "mutate.py",
         "mutation-results.json", "mutation-results-r2.json"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def stop(m):
    sys.exit("STOP: " + m)


def main():
    clone = Path(sys.argv[1])
    m012 = load(STRATEGY / "research/M012/q0-9c0951b.json")["rawFiles"]["files"]
    mr001 = load(SHARED / "market-research/phase-01-opportunity-discovery/runs/20261204T165424Z-0838c836e1/manifest.json")
    mr001 = mr001["archive_hashes_verified_unchanged"]
    names = sorted(n[:-5] for n in (p.name for p in (SHARED / "rawdata").iterdir())
                   if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", n) and n[:-5] <= SEAL)
    if len(names) != 148 or names != sorted(m012) or names != sorted(mr001):
        stop("raw file names")
    valid = [d for d in names if d not in EXCLUDED]
    read = {d: sha(SHARED / "rawdata" / f"{d}.json") for d in valid}
    differ = [d for d in valid if not read[d] == m012[d] == mr001[d]]
    if differ or [m012[d] for d in EXCLUDED] != [mr001[d] for d in EXCLUDED]:
        stop("raw file hashes differ " + str(differ))
    composed = hashlib.sha256("".join(f"{d}:{read.get(d) or m012[d]}\n" for d in names).encode()).hexdigest()
    days = hashlib.sha256("\n".join(valid).encode()).hexdigest()
    if composed != RAW_OVERALL or days != DAYS_SHA or len([d for d in valid if d <= DEV_END]) != 95:
        stop("overall or day-list hash")

    def git(*a):
        return subprocess.check_output(["git", "-C", str(clone), *a], text=True).strip()

    jar = clone / "tradeevo-app/target/tradeevo.jar"
    if git("rev-parse", "HEAD") != IMPL or git("status", "--porcelain") or sha(jar) != JAR_SHA:
        stop("implementation clone or JAR")
    base = clone / "strategies/odte-spx-credit-spread/experiments"
    if sha(base / "E023-final-design.md") != DESIGN_SHA:
        stop("frozen design")
    provenance = load(RESULTS / "phase1-r2" / "execution-provenance.json")
    configs = {}
    for name, expected in provenance["candidateConfigs"].items():
        if sha(base / "E023" / name) != expected:
            stop("candidate configuration " + name)
        configs[name] = expected
    for key, record in provenance["storedRecords"].items():
        if sha(record["path"]) != record["sha256"]:
            stop("baseline record " + key)
    if len(configs) != 12 or sha(clone / "config/pricing-models.json") != provenance["pricingModelsFile"]["sha256"]:
        stop("configuration or pricing identity")
    level1, level2 = load(E023 / "phase2/level1-result.json"), load(E023 / "phase2/level2-result.json")
    if level1["verdict"] != "PASS" or level2["verdict"] != "PASS":
        stop("PCV2 levels")
    doc = {
        "format": "e023-pre-backtest-gate/1", "frozenAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "candidateEconomicsRead": False,
        "inputProvenance": {
            "fileNamesInRange": 148, "validFilesReadAndMatchedToTwoRecords": 146, "validDayListSha256": days,
            "overallSha256": composed, "overallMatchesFrozen": True,
            "excludedFileHashesTakenFromRecordsNotRead": {d: m012[d] for d in EXCLUDED},
            "records": ["research/M012/q0-9c0951b.json (committed)", "MR001 run manifest 20261204T165424Z-0838c836e1"],
            "limit": "the current bytes of the two excluded files were not re-verified; they are inputs of no E023 run"},
        "jarSha256": JAR_SHA, "implementationCommit": IMPL, "designSha256": DESIGN_SHA, "candidateConfigs": configs,
        "baselineRecordsVerified": len(provenance["storedRecords"]),
        "entryIdentityManifestSha256": sha(E023 / "phase1/entry-identity-manifest.json"),
        "pcv2": {"level1Sha256": sha(E023 / "phase2/level1-result.json"),
                 "level2Sha256": sha(E023 / "phase2/level2-result.json")},
        "frozenTools": {n: sha(HERE / n) for n in TOOLS},
    }
    with open(HERE / "pre-backtest-gate.json", "xb") as f:
        f.write((json.dumps(doc, indent=1) + "\n").encode("utf-8"))
    print(json.dumps(doc["inputProvenance"], indent=1))


if __name__ == "__main__":
    main()
