"""E023 Phase 2 / Phase 3 output manifest; re-verifies the Phase 1 storage manifest first.

Usage: python -B storage.py <create-only output-manifest.json>
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
E023 = HERE.parent
REPO = E023.parents[3]
EXTERNAL = Path("C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E023")


def entry(p, root):
    data = p.read_bytes()
    return {"path": p.relative_to(root).as_posix(), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    old = json.loads((E023 / "phase1/storage-manifest.json").read_text(encoding="utf-8"))
    changed = []
    for group, root in (("external", Path(old["externalRoot"])), ("repository", None)):
        for item in old[group]:
            p = None
            for base in ([root] if root else [REPO, E023 / "phase1", E023, E023.parent, E023.parents[1]]):
                if (base / item["path"]).is_file():
                    p = base / item["path"]
                    break
            if p is None or hashlib.sha256(p.read_bytes()).hexdigest() != item["sha256"]:
                changed.append(item["path"])
    external = [entry(p, EXTERNAL) for d in ("phase2-pcv2", "phase3-backtest")
                for p in sorted((EXTERNAL / d).rglob("*")) if p.is_file()]
    repository = [entry(p, E023) for d in ("phase2", "phase3") for p in sorted((E023 / d).rglob("*")) if p.is_file()]
    bad = [r["path"] for r in repository
           if b"\r" in (E023 / r["path"]).read_bytes() or (E023 / r["path"]).read_bytes()[:3] == b"\xef\xbb\xbf"]
    doc = {"format": "e023-phase23-storage/1", "backup": "BACKUP NOT AVAILABLE",
           "phase1ManifestFiles": len(old["external"]) + len(old["repository"]), "phase1FilesChanged": changed,
           "filesWithCrOrBom": bad, "externalRoot": EXTERNAL.as_posix(), "external": external,
           "repository": repository, "note": "this manifest does not list itself"}
    with open(sys.argv[1], "xb") as f:
        f.write((json.dumps(doc, indent=1) + "\n").encode("utf-8"))
    print("phase1", doc["phase1ManifestFiles"], "changed", changed)
    print("external", len(external), "repository", len(repository), "CR/BOM", bad)


if __name__ == "__main__":
    main()
