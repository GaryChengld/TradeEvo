"""E023 closing hash verification and final integrity manifest. Hashes only: no run, no scoring.

Usage: python -B finalize.py                          (verify and print)
       python -B finalize.py <create-only manifest>   (verify, then write)
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
E023 = HERE.parent
EXPERIMENTS = E023.parent
STRATEGY = EXPERIMENTS.parent
RESULTS = Path("C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E023")
DESIGN_SHA = "6489a458ca808fc30889e4723120b4e3a732831b97523f410568ef075272d657"
CONFIG_MANIFEST_SHA = "ec93dd8164fdb2a66a15e5ea67ae22599088c1416fe40b0332436df65de43c79"
IMPL = "4255d8bb6f699188714311dca1c232cd66f3cf54"
JAR_SHA = "aeec37ff52bc53b9f2e2e51ed5182aabe78da792893700ecf454a2a3b2941f0e"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def main():
    gate = load(E023 / "phase3/pre-backtest-gate.json")
    index = load(RESULTS / "phase3-backtest/run-index.json")
    provenance = load(RESULTS / "phase1-r2/execution-provenance.json")
    prior = load(HERE / "closing-file-manifest.json")
    runs = {k: {"path": v["path"], "sha256": v["sha256"], "evidence": "FORMAL" if k.endswith(":a1.0-b1.0")
                else "EXPLORATORY ONLY - NON-COMPLIANT (EPD-1)"} for k, v in index["runs"].items()}
    checks = {
        "candidateRuns": sum(sha(v["path"]) == v["sha256"] for v in runs.values()),
        "baselineRecords": sum(sha(v["path"]) == v["sha256"] for v in provenance["storedRecords"].values()),
        "formalCandidateRuns": sum(v["evidence"] == "FORMAL" for v in runs.values()),
        "frozenDesign": sha(EXPERIMENTS / "E023-final-design.md") == DESIGN_SHA,
        "configurationManifest": sha(E023 / "configuration-manifest.json") == CONFIG_MANIFEST_SHA,
        "candidateConfigs": sum(sha(E023 / n) == h for n, h in gate["candidateConfigs"].items()),
        "scoringTools": all(sha(E023 / "phase3" / n) == h for n, h in gate["frozenTools"].items()),
        "entryIdentityManifest": sha(E023 / "phase1/entry-identity-manifest.json") == gate["entryIdentityManifestSha256"],
        "earlierRepositoryFilesChanged": [x["path"] for x in prior["repository"] if sha(STRATEGY / x["path"]) != x["sha256"]],
        "earlierExternalFilesChanged": [x["path"] for x in prior["external"] if sha(RESULTS / x["path"]) != x["sha256"]],
    }
    external = [{"path": p.relative_to(RESULTS).as_posix(), "bytes": p.stat().st_size, "sha256": sha(p)}
                for p in sorted(RESULTS.rglob("*")) if p.is_file()]
    files = [p for d in ("phase2", "phase3", "closing") for p in sorted((E023 / d).rglob("*"))
             if p.is_file() and p.name != "final-integrity-manifest.json"]
    files += [STRATEGY / "research-index.md", STRATEGY / "lessons-learned.md"]
    checks["filesWithCrOrBom"] = [p.name for p in files if b"\r" in p.read_bytes() or p.read_bytes()[:3] == b"\xef\xbb\xbf"]
    expected = {"candidateRuns": 12, "baselineRecords": 8, "formalCandidateRuns": 3, "frozenDesign": True,
                "configurationManifest": True, "candidateConfigs": 12, "scoringTools": True, "entryIdentityManifest": True,
                "earlierRepositoryFilesChanged": ["research-index.md"], "earlierExternalFilesChanged": [],
                "filesWithCrOrBom": []}
    failed = [k for k, v in expected.items() if checks[k] != v]
    print(json.dumps(checks), "\nfiles", len(files) + (len(sys.argv) > 1), "external", len(external), "failed", failed)
    if failed:
        sys.exit("STOP: verification failed")
    if len(sys.argv) > 1:
        doc = {"format": "e023-final-integrity/1", "backup": "BACKUP NOT AVAILABLE", "committed": False,
               "closed": False, "implementationCommit": IMPL, "jarSha256Recorded": JAR_SHA, "designSha256": DESIGN_SHA,
               "checks": checks, "candidateRuns": runs, "baselineRecords": provenance["storedRecords"],
               "repositoryRoot": "strategies/odte-spx-credit-spread",
               "note": "closing commit files = repositoryFiles plus this manifest",
               "repositoryFiles": [{"path": p.relative_to(STRATEGY).as_posix(), "bytes": p.stat().st_size,
                                    "sha256": sha(p)} for p in files],
               "externalRoot": RESULTS.as_posix(), "externalFiles": external}
        with open(sys.argv[1], "xb") as f:
            f.write((json.dumps(doc, indent=1) + "\n").encode("utf-8"))
        print("written", sys.argv[1])


if __name__ == "__main__":
    main()
