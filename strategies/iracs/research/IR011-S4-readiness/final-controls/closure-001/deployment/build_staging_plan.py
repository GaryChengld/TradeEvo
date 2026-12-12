"""Build the exact inventory-based staging plan for the fixed-root inputs (closure-001). Outcome-free and read-only.

  * RUN-006 (outcome-free sealed decisions): the 151 files the launcher authenticates (inventory.sha256, decision-seal.json, census-result.json and the
    148 worker day files). Hashes come from the pinned inventory.sha256 (whose own digest is checked against the pinned expectation); sizes from stat.
    The source files are NOT opened here.
  * Values (PROTECTED historical outcome values): the 148 value-record files, from the already-committed scoring manifest. No value file is opened
    and none is stat-ed; names, lengths and digests all come from the manifest.

Usage: python build_staging_plan.py RUN006_SOURCE OUTPUT_JSON          (create-only)
"""
import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
IR = HERE.parents[3]
MANIFEST = HERE.parent / "final/scoring-artifact-manifest-closure-001-unauthorized.json"
PINNED_RUN006_INVENTORY = "0820f12c2f9a8fd38485723940a61ab8975b31e0d99000e359ce4089ba2f87f0"


def main(source: str, out: str) -> None:
    src = Path(source)
    inv_raw = (src / "inventory.sha256").read_bytes()
    if hashlib.sha256(inv_raw).hexdigest() != PINNED_RUN006_INVENTORY:
        raise SystemExit("STOP: inventory.sha256 is not the pinned RUN-006 inventory")
    listed = {}
    for line in inv_raw.decode("ascii").splitlines():
        digest, name = line.split(" *./", 1)
        listed[name] = digest
    manifest = json.loads(MANIFEST.read_bytes())
    days = [e["day"] for e in manifest["outcome_inputs"]["files"]]
    names = ["inventory.sha256", "decision-seal.json", "census-result.json"] + [f"workers/worker-{d}/day-{d}.json" for d in days]
    files = []
    for name in names:
        size = os.stat(src / name).st_size
        digest = hashlib.sha256(inv_raw).hexdigest() if name == "inventory.sha256" else listed[name]
        files.append({"path": name, "sha256": digest, "bytes": size})
    values = [{"path": e["path"], "sha256": e["sha256"], "bytes": e["length_bytes"], "day": e["day"]} for e in manifest["outcome_inputs"]["files"]]
    plan = {
        "schema": "IRACS-IR011-S4-STAGING-PLAN-1", "status": "PLAN_ONLY_NOT_EXECUTED",
        "attributes": {"owner": "root", "group": "iracs-s4", "file_mode": "0440", "directory_mode": "0550", "root_directory_mode": "0750",
                       "hard_links": "none (one name per file)", "symbolic_links": "none", "extra_files": "none"},
        "run006": {"class": "OUTCOME_FREE_SEALED_DECISIONS", "source": "IR011-S3-C-CENSUS-RUN-006", "destination": "/srv/iracs-s4/inputs/run006",
                   "pinned_inventory_sha256": PINNED_RUN006_INVENTORY, "file_count": len(files), "total_bytes": sum(f["bytes"] for f in files),
                   "files": files},
        "values": {"class": "PROTECTED_HISTORICAL_OUTCOME_VALUES", "source": "IR010-001 value ledger", "destination": "/srv/iracs-s4/inputs/values",
                   "authorization": "NOT GRANTED: requires the owner's explicit provisioning authorization; scoring is separately withheld",
                   "file_count": len(values), "total_bytes": sum(v["bytes"] for v in values), "files": values},
    }
    plan["values"]["inventory_pin"] = "value_inventory_sha256 in s4_launcher.PRODUCTION_PINS (the launcher recomputes the 148-entry inventory from the census manifest)"
    data = (json.dumps(plan, indent=1, sort_keys=True) + "\n").encode("ascii")
    with open(out, "xb") as handle:
        handle.write(data)
    print(json.dumps({"out": out, "sha256": hashlib.sha256(data).hexdigest(), "run006_files": len(files), "run006_bytes": plan["run006"]["total_bytes"],
                      "value_files": len(values), "value_bytes": plan["values"]["total_bytes"]}, indent=1))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
