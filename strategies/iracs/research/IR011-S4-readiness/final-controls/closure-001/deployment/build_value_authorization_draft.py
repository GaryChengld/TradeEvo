"""Build the DRAFT, UNSIGNED historical-value provisioning authorization record bound to the exact plan, tool, source and destination.

Outcome-free: it reads the staging plan and the tool, never a value file. The draft is DRAFT_NOT_AUTHORIZED with no owner and no dates, so
stage_inputs.py refuses it. Only the owner makes it effective, by copying it to a NEW file and setting status, owner, authorized_at_utc and
valid_until_utc (nothing else may change; every other field is checked against the plan and the tool at use).

Usage: python build_value_authorization_draft.py OUTPUT_JSON          (create-only)
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stage_inputs as S                                          # noqa: E402

SOURCE = "/mnt/c/Workspaces/sharedData/IRACS/inputs/IR010-001"
DESTINATION = "/srv/iracs-s4/inputs/values"
PLAN = HERE / "staging-plan-inventory.json"


def main(out: str) -> None:
    section = json.loads(PLAN.read_bytes())["values"]
    record = {
        "schema": S.AUTHORIZATION_SCHEMA,
        "status": "DRAFT_NOT_AUTHORIZED",
        "owner": "",
        "authorized_at_utc": "",
        "valid_until_utc": "",
        "kind": "values",
        "classification": "PROTECTED_HISTORICAL_OUTCOME_VALUES",
        "plan_file": "strategies/iracs/research/IR011-S4-readiness/final-controls/closure-001/deployment/staging-plan-inventory.json",
        "plan_sha256": hashlib.sha256(PLAN.read_bytes()).hexdigest(),
        "values_listing_sha256": hashlib.sha256(json.dumps(section["files"], sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
        "file_count": section["file_count"],
        "total_bytes": section["total_bytes"],
        "source": SOURCE,
        "destination": DESTINATION,
        "tool": "strategies/iracs/research/IR011-S4-readiness/final-controls/closure-001/deployment/stage_inputs.py",
        "tool_sha256": S.sha_file(Path(S.__file__).resolve()),
        "permitted_operations": S.PERMITTED_VALUE_OPERATIONS,
        "not_authorized": S.NOT_AUTHORIZED_VALUE_OPERATIONS,
        "informational_not_checked_by_the_tool": {
            "launcher_pin_value_inventory_sha256": "298e98aae0edf156690553039ae52cc0cbecff3bff4906a936e40bc3c4d8c98b",
            "value_contract": "IRACS-DATA-0.2",
            "baseline_commit": "4cf0847c6cc73cc7684f9a3cfdb5443e35c36640",
            "authorizes_scoring": False,
            "note": "Provisioning only. Scoring, the FIXED_ROOTS preflight, receipt v9 and activation each need their own owner decision.",
        },
    }
    data = (json.dumps(record, indent=1, sort_keys=True) + "\n").encode("ascii")
    with open(out, "xb") as handle:
        handle.write(data)
    print(json.dumps({"out": out, "sha256": hashlib.sha256(data).hexdigest(), "tool_sha256": record["tool_sha256"],
                      "values_listing_sha256": record["values_listing_sha256"], "file_count": record["file_count"], "total_bytes": record["total_bytes"]}, indent=1))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
