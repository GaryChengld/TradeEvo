"""Independent, read-only verifier for an S2 synthetic result JSON file."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))

from iracs.seqdecision_config import load_engine_config  # noqa: E402
from iracs.seqdecision_protocol import canonical_json_bytes, load_and_validate_registration  # noqa: E402


def verify(path: Path) -> dict:
    raw = path.read_bytes()
    result = json.loads(raw.decode("utf-8"))
    if raw != canonical_json_bytes(result):
        raise ValueError("result is not canonical JSON")
    registration = load_and_validate_registration(ROOT)
    config = load_engine_config(ROOT)
    if result.get("schema") != "IRACS-SEQDECISION-0.1-SYNTHETIC-RESULT-1":
        raise ValueError("wrong result schema")
    if result.get("data_tier") != "SYNTHETIC":
        raise PermissionError("result tier is not synthetic")
    if result.get("protocol_core_hash") != registration["protocol_core_hash"] or \
            result.get("protocol_core_hash") != config["protocol_core_hash"]:
        raise ValueError("protocol identity mismatch")
    if result.get("registration_hash") != config["registration_hash"]:
        raise ValueError("registration identity mismatch")
    if result.get("historical_access") is not False or result.get("historical_scoring") is not False:
        raise PermissionError("result claims historical access or scoring")
    if result.get("delay5") != "NOT_ASSESSABLE" or \
            result.get("configuration_robustness") != "NOT_ASSESSABLE":
        raise ValueError("registered scope limitations were not preserved")
    dates = result.get("calendar")
    if not isinstance(dates, list) or dates != sorted(set(dates)) or \
            result.get("decision_record_count") != 26 * len(dates):
        raise ValueError("synthetic decision calendar/count mismatch")
    if len(result.get("decision_records", [])) != result["decision_record_count"]:
        raise ValueError("sealed decision records are incomplete")
    if result.get("preflight", {}).get("scoring_started") is not False or \
            result.get("preflight", {}).get("outcome_fields_opened") is not False:
        raise ValueError("preflight role boundary mismatch")
    primary = result.get("primary_comparisons", {})
    block10 = result.get("primary_block10_sensitivity", {})
    secondary = result.get("secondary_comparisons", {})
    if set(primary) != {f"PCMP{i}" for i in range(1, 6)} or set(block10) != set(primary):
        raise ValueError("primary comparison inventory mismatch")
    if len(secondary) != 38:
        raise ValueError("synthetic secondary comparison inventory mismatch")
    for table in (primary, block10):
        if any(value.get("draw_count") != 10_000 for value in table.values()):
            raise ValueError("registered bootstrap draw count mismatch")
    if len(result.get("decision_seal_sha256", "")) != 64:
        raise ValueError("decision seal digest is absent")
    hindsight = result.get("non_executable_hindsight_diagnostic", {})
    if hindsight.get("label") != "NON-EXECUTABLE" or hindsight.get("used_for_policy_or_verdict") is not False:
        raise ValueError("hindsight diagnostic boundary mismatch")
    return {
        "status": "PASS",
        "result_sha256": hashlib.sha256(raw).hexdigest(),
        "protocol_core_hash": registration["protocol_core_hash"],
        "calendar_dates": len(dates),
        "decision_records": result["decision_record_count"],
        "primary_comparisons": len(primary),
        "block10_comparisons": len(block10),
        "secondary_comparisons": len(secondary),
        "delay5": result["delay5"],
        "configuration_robustness": result["configuration_robustness"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.result), sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
