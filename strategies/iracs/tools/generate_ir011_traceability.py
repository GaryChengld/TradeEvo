"""Generate clause-level IR011 traceability with explicit evidence only."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))

from iracs.seqdecision_protocol import (  # noqa: E402
    CORE_DOCUMENTS, CORE_RELATIVE_DIR, canonical_json_bytes, load_and_validate_registration,
)

ID_RE = re.compile(r"\b(?:SD-[A-Z]+-\d+|SM-\d+|PRM-[A-Z0-9]+|PCMP\d+|SCMP\d+[a-z]?)\b")

# A row is VERIFIED only when a reviewer has matched that exact normative
# clause to the named implementation function and focused test. Everything
# else remains visible but unverified; category similarity is not evidence.
VERIFIED = {
    "SD-STA-1": {
        "code": ["src/python/iracs/seqdecision_policy.py:evaluate_variant"],
        "tests": ["tests/test_ir011_s2.py::test_repair_p4_future_quantile_truncation_and_clock_wait"],
    },
    "SD-STA-5": {
        "code": ["src/python/iracs/seqdecision_policy.py:evaluate_variant"],
        "tests": ["tests/test_ir011_s2.py::test_repair_p4_future_quantile_truncation_and_clock_wait"],
    },
    "SD-EST-5": {
        "code": ["src/python/iracs/seqdecision_evaluation.py:_point_delta"],
        "tests": ["tests/test_ir011_s2.py::test_repair_point_estimates_use_registered_pair_roles"],
        "independent_code": ["tests/verify_ir011_synthetic_result.py:point_values"],
        "independent_tests": ["tests/test_ir011_s2.py::test_production_format_synthetic_end_to_end_publish_and_separate_verifier"],
    },
    "SD-EST-7": {
        "code": ["src/python/iracs/seqdecision_engine.py:_support_mask"],
        "tests": ["tests/test_ir011_s2.py::test_repair_support_decomposition_is_outcome_free_and_p1_uses_fixed_clock"],
    },
    "SD-EST-10": {
        "code": ["src/python/iracs/seqdecision_engine.py:_availability_decomposition"],
        "tests": ["tests/test_ir011_s2.py::test_repair_support_decomposition_is_outcome_free_and_p1_uses_fixed_clock"],
    },
    "SD-EVO-3": {
        "code": ["src/python/iracs/seqdecision_policy.py:evolution_descriptor"],
        "tests": ["tests/test_ir011_s2.py::test_sv08_evolution_zero_equal_sign_tables_and_geometry_change"],
    },
    "SD-EVO-4": {
        "code": ["src/python/iracs/seqdecision_policy.py:evolution_descriptor"],
        "tests": ["tests/test_ir011_s2.py::test_sv10_full_path_identity_attribution_and_digest_conflict"],
    },
    "SD-HASH-1": {
        "code": ["src/python/iracs/seqdecision_evaluation.py:seal_decisions"],
        "tests": ["tests/test_ir011_s2.py::test_sv19_deterministic_decision_seal"],
        "independent_code": ["tests/verify_ir011_synthetic_result.py:verify_object"],
        "independent_tests": ["tests/test_ir011_s2.py::test_z_repair_verifier_rejects_seal_point_and_draw_corruption"],
    },
}


def generate() -> dict:
    registration = load_and_validate_registration(ROOT)
    core_dir = ROOT / CORE_RELATIVE_DIR
    rows: dict[str, dict] = {}
    document_hashes = {}
    for name in CORE_DOCUMENTS:
        raw = (core_dir / name).read_bytes()
        document_hashes[name] = hashlib.sha256(raw).hexdigest()
        text = raw.decode("utf-8").replace("\r\n", "\n")
        for line_number, line in enumerate(text.splitlines(), start=1):
            for clause_id in ID_RE.findall(line):
                if clause_id in rows:
                    continue
                evidence = VERIFIED.get(clause_id)
                inference = clause_id.startswith(("SM-", "SD-EST-", "SD-OUT-", "PCMP", "SCMP"))
                rows[clause_id] = {
                    "clause_id": clause_id,
                    "source_document": name,
                    "source_line": line_number,
                    "clause_text_sha256": hashlib.sha256(line.encode("utf-8")).hexdigest(),
                    "code_locations": evidence["code"] if evidence else [],
                    "test_ids": evidence["tests"] if evidence else [],
                    "independent_code_locations": evidence.get("independent_code", []) if evidence else [],
                    "independent_test_ids": evidence.get("independent_tests", []) if evidence else [],
                    "independent_implementation_required": inference,
                    "status": "VERIFIED" if evidence else "UNVERIFIED",
                }
    verified = sum(row["status"] == "VERIFIED" for row in rows.values())
    matrix = {
        "schema": "IRACS-SEQDECISION-0.1-TRACEABILITY-MATRIX-2",
        "protocol_core_hash": registration["protocol_core_hash"],
        "registration_hash": hashlib.sha256(
            (core_dir / "registration_record.json").read_bytes()).hexdigest(),
        "source_core_document_sha256": document_hashes,
        "generation": "Explicit clause-to-function-and-test review; unmapped rows remain UNVERIFIED",
        "rows": [rows[key] for key in sorted(rows)],
        "coverage": {
            "clauses": len(rows),
            "verified_clause_conformance": verified,
            "unverified_clause_conformance": len(rows) - verified,
            "inference_clauses": sum(r["independent_implementation_required"] for r in rows.values()),
            "inference_clauses_with_independent_verification": sum(
                r["independent_implementation_required"] and bool(r["independent_test_ids"])
                for r in rows.values()),
        },
        "unverified_clause_ids": sorted(key for key, row in rows.items()
                                        if row["status"] != "VERIFIED"),
    }
    return matrix


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    matrix = generate()
    payload = canonical_json_bytes(matrix)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(payload)
    args.output.with_suffix(args.output.suffix + ".sha256").write_text(
        hashlib.sha256(payload).hexdigest() + "\n", encoding="ascii")
    print(json.dumps(matrix["coverage"], sort_keys=True))


if __name__ == "__main__":
    main()
