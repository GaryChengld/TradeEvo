"""Storage verification and complete output hashes of E023 Phase 1. Create-only: storage-manifest.json.

Usage: python -B storage.py
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path("C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E023")
FORBIDDEN = {"netPnl", "exitTime", "exitFill", "exitReason", "markPrice", "mae", "mfe", "breached", "exitByDistanceEm",
             "maxMoveTowardShortEm", "metrics", "trades", "holdMinutes", "lateMinutes", "profitFactor", "expectancy"}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def keys(node, out):
    if isinstance(node, dict):
        out.update(node)
        for v in node.values():
            keys(v, out)
    elif isinstance(node, list):
        for v in node:
            keys(v, out)


def main():
    scan = {}
    for p in sorted((ROOT / "phase1-coverage" / "candidates").glob("*.json")):
        found = set()
        keys(json.loads(p.read_text(encoding="utf-8")), found)
        scan[p.name] = sorted(found & FORBIDDEN)
    if len(scan) != 3 or any(scan.values()):
        sys.exit("STOP: unexpected field in a candidate output " + str(scan))
    frozen = json.loads((HERE / "harness-freeze.json").read_text(encoding="utf-8"))["files"]
    for name, value in frozen.items():
        if name.startswith("harness") and sha(HERE / name) != value:
            sys.exit("STOP: frozen file changed " + name)
    earlier = json.loads((HERE / "output-manifest.json").read_text(encoding="utf-8"))
    for e in earlier["files"]:
        if sha(ROOT / e["path"]) != e["sha256"]:
            sys.exit("STOP: earlier output changed " + e["path"])

    def listing(base):
        return [{"path": p.relative_to(base).as_posix(), "bytes": p.stat().st_size, "sha256": sha(p)}
                for p in sorted(base.rglob("*")) if p.is_file() and p.name != "storage-manifest.json"]

    bad = [p.as_posix() for p in HERE.rglob("*") if p.is_file()
           and (b"\r" in p.read_bytes() or p.read_bytes()[:3] == b"\xef\xbb\xbf")]
    doc = {"format": "e023-phase1-storage/1", "backup": "BACKUP NOT AVAILABLE",
           "candidateOutputFieldScan": scan, "frozenFilesUnchanged": True, "earlierOutputsUnchanged": True,
           "filesWithCrOrBom": bad, "externalRoot": ROOT.as_posix(), "external": listing(ROOT), "repository": listing(HERE)}
    with open(HERE / "storage-manifest.json", "xb") as f:
        f.write((json.dumps(doc, indent=1) + "\n").encode("utf-8"))
    print("scan", scan, "CR/BOM", bad, "external", len(doc["external"]), "repository", len(doc["repository"]))
    for e in doc["external"]:
        if e["path"].startswith("phase1-coverage"):
            print(e["sha256"][:16], e["bytes"], e["path"])
    for e in doc["repository"]:
        if "/" not in e["path"]:
            print(e["sha256"][:16], e["path"])


if __name__ == "__main__":
    main()
