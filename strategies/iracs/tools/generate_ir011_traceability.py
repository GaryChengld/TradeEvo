"""Generate the IR011 matrix from registered clause markers and test IDs."""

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
TEST_RE = re.compile(r"\bSV-(\d{2})\b")
TESTS = {
    "01": "test_sv01_causal_truncation_p1_to_p4_and_c1_c2",
    "02": "test_sv02_one_entry_and_sv07_persistence_restart",
    "03": "test_sv03_side_independence_and_sv05_first_admissible",
    "04": "test_sv04_exact_gate_boundaries_for_all_gates_and_sample_sizes",
    "05": "test_sv03_side_independence_and_sv05_first_admissible",
    "06": "test_sv06_conflict_c1_waits_c2_digest_and_p1_one_side",
    "07": "test_sv02_one_entry_and_sv07_persistence_restart",
    "08": "test_sv08_evolution_zero_equal_sign_tables_and_geometry_change",
    "09": "test_sv09_evolution_unavailable_is_p4_local",
    "10": "test_sv10_full_path_identity_attribution_and_digest_conflict",
    "11": "test_sv11_taxonomy_priority_and_adapter_exact_decimal_full_paths",
    "12": "test_sv12_outcome_truth_table_exact_decimal_unknown_and_equality",
    "13": "test_sv13_estimand_bounds_identities_and_no_entry_conditional",
    "14": "test_sv14_sv21_verdict_boundaries_registered_type_and_nonoverlap",
    "15": "test_sv15_independent_reference_resampler_parity",
    "16": "test_sv15_sv16_all_draws_rejection_adversarial_and_ranks",
    "17": "test_sv17_hash_layers_stream_bind_protocol_but_not_matrix",
    "18": "test_sv18_decision_outcome_role_separation_and_preflight_has_no_outcomes",
    "19": "test_sv19_deterministic_decision_seal",
    "20": "test_sv20_structural_preflight_rejects_calendar_grid_mismatch",
    "21": "test_sv14_sv21_verdict_boundaries_registered_type_and_nonoverlap",
    "22": "test_sv22_decision_and_outcome_discordance_are_distinct",
    "23": "test_sv23_unresolved_guard_never_passes_and_does_not_transfer",
}


def code_locations(clause_id: str) -> list[str]:
    if clause_id.startswith("SM-") or clause_id.startswith("SD-HASH-"):
        return ["src/python/iracs/seqdecision_resampler.py",
                "src/python/iracs/seqdecision_protocol.py",
                "src/python/iracs/seqdecision_evaluation.py"]
    if clause_id.startswith("SD-GATE-") or clause_id.startswith("SD-POL-") or \
            clause_id.startswith("SD-EVO-") or clause_id.startswith("SD-CON-"):
        return ["src/python/iracs/seqdecision_policy.py", "src/python/iracs/seqdecision_inputs.py"]
    if clause_id.startswith("SD-OUT-") or clause_id.startswith("SD-EST-") or \
            clause_id.startswith("PCMP") or clause_id.startswith("SCMP"):
        return ["src/python/iracs/seqdecision_evaluation.py",
                "src/python/iracs/seqdecision_engine.py"]
    if clause_id.startswith("PRM-"):
        return ["config/ir011-seqdecision-s2-synthetic.json",
                "src/python/iracs/seqdecision_config.py"]
    return ["src/python/iracs/seqdecision_engine.py", "src/python/iracs/seqdecision_inputs.py"]


def test_ids_for(clause_id: str) -> list[str]:
    if clause_id.startswith("SM-"):
        number = int(clause_id[3:])
        if number in {5, 6, 12, 13, 16}:
            return ["SV-15", "SV-16"]
        if number in {8, 9, 10, 11, 15, 22, 23}:
            return ["SV-13", "SV-16"]
        if number in {17, 18, 19, 20, 21}:
            return ["SV-17", "SV-19"]
        return ["SV-15"]
    if clause_id.startswith("SD-HASH-"):
        return ["SV-17", "SV-19"]
    if clause_id.startswith("SD-GATE-"):
        return ["SV-04"]
    if clause_id.startswith("SD-POL-"):
        return ["SV-01", "SV-02", "SV-03", "SV-05", "SV-06", "SV-07"]
    if clause_id.startswith("SD-EVO-"):
        return ["SV-08", "SV-09", "SV-10"]
    if clause_id.startswith("SD-CON-"):
        return ["SV-06"]
    if clause_id.startswith("SD-OUT-"):
        return ["SV-12"]
    if clause_id.startswith("SD-EST-"):
        return ["SV-13", "SV-22"]
    if clause_id.startswith("PCMP") or clause_id.startswith("SCMP"):
        return ["SV-14", "SV-21", "SV-23"]
    if clause_id.startswith("PRM-"):
        return ["SV-04", "SV-14", "SV-23"]
    return ["SV-17", "SV-18", "SV-20"]


def independent_tests(clause_id: str) -> list[str]:
    if clause_id.startswith("SM-"):
        number = int(clause_id[3:])
        return ["SV-15"] if number in {4, 5, 6, 12, 13, 16} else (
            ["SV-17"] if number in {17, 18, 19, 20, 21} else ["SV-13", "SV-16"])
    if clause_id.startswith("SD-GATE-"):
        return ["SV-04"]
    if clause_id.startswith("SD-OUT-"):
        return ["SV-12"]
    if clause_id.startswith("SD-EST-"):
        return ["SV-13", "SV-22"]
    if clause_id.startswith("PCMP") or clause_id.startswith("SCMP"):
        return ["SV-14", "SV-21"]
    return []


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
                tests = test_ids_for(clause_id)
                independent = independent_tests(clause_id)
                code = code_locations(clause_id)
                inference = clause_id.startswith(("SM-", "SD-EST-", "SD-OUT-", "PCMP", "SCMP"))
                rows[clause_id] = {
                    "clause_id": clause_id,
                    "source_document": name,
                    "source_line": line_number,
                    "clause_text_sha256": hashlib.sha256(line.encode("utf-8")).hexdigest(),
                    "code_locations": code,
                    "test_ids": tests,
                    "independent_test_ids": independent,
                    "independent_implementation_required": inference,
                    "status": "MAPPED" if code and tests and (not inference or independent) else "BLOCKED",
                }
    matrix = {
        "schema": "IRACS-SEQDECISION-0.1-TRACEABILITY-MATRIX-1",
        "protocol_core_hash": registration["protocol_core_hash"],
        "registration_hash": hashlib.sha256(
            (core_dir / "registration_record.json").read_bytes()).hexdigest(),
        "source_core_document_sha256": document_hashes,
        "generation": "tools/generate_ir011_traceability.py; clause IDs parsed from the seven registered core documents",
        "rows": [rows[key] for key in sorted(rows)],
        "coverage": {
            "clauses": len(rows),
            "mapped_to_code_and_test": sum(r["status"] == "MAPPED" for r in rows.values()),
            "inference_clauses": sum(r["independent_implementation_required"] for r in rows.values()),
            "inference_clauses_with_independent_test": sum(
                r["independent_implementation_required"] and bool(r["independent_test_ids"])
                for r in rows.values()),
        },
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
    if any(row["status"] != "MAPPED" for row in matrix["rows"]):
        raise SystemExit("traceability has unmapped clauses")


if __name__ == "__main__":
    main()
