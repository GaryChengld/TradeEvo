"""Amended-core traceability matrix, revision 6 (S4 Final Execution Controls closure, audit FC-A1 to FC-A5). Outcome-free.

Revision 4 logic is reused unchanged (a cited test counts only when recorded PASS; mixed deferrals split into S4-NOW and LATER rows that are
never counted as verified). Revision 6 differs in its inputs and identity only:
  * the assertion evidence is final-controls/closure-001/assertion-evidence.json (revision 5 mappings plus the closure tests);
  * the schema is ...-MATRIX-6;
  * each test record is bound by hash AND names its platform and its single test module; the launcher admits exactly the reviewed set of
    (platform, module) pairs, each once (see the reviewed inventory), so a matrix cannot choose its own records.

Two modes:
  matrix mode      python generate_ir011_a001_matrix_r6.py matrix OUTPUT_JSON RECORD_JSON [RECORD_JSON ...]
  inventory mode   python generate_ir011_a001_matrix_r6.py inventory
     builds the reviewed clause inventory (config/ir011-s4-reviewed-evidence.json) from the STRUCTURE of the matrix, with an assume-pass
     pseudo-record standing in for the test records. It records no test result; the digest of the inventory file is pinned in the launcher.
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import generate_ir011_a001_matrix as r3  # noqa: E402
import generate_ir011_a001_matrix_r4 as r4  # noqa: E402
from iracs import s4_trust  # noqa: E402
from iracs.seqdecision_protocol import canonical_json_bytes  # noqa: E402

IR = r4.IR
EVIDENCE = IR / "research/IR011-S4-readiness/final-controls/closure-001/assertion-evidence.json"
ACCEPTED_MATRIX = "research/IR011-S4-readiness/repair-001/final/amended-core-traceability-matrix.json"
INVENTORY = IR / "config/ir011-s4-reviewed-evidence.json"
SCHEMA = s4_trust.MATRIX_SCHEMA

WIN32_MODULES = ["test_ir011_amendment001", "test_ir011_s2", "test_ir011_s2_repair002b", "test_ir011_s2_repair002b_unit", "test_ir011_s3b1",
                 "test_ir011_s3b1_amended", "test_ir011_s3b2", "test_ir011_s3b2_structural", "test_ir011_s3c", "test_ir011_s4_closure",
                 "test_ir011_s4_final_controls", "test_ir011_s4_g1", "test_ir011_s4_preflight", "test_ir011_s4_readiness",
                 "test_ir011_s4_repair001", "test_ir011_s4_runner", "test_ir011_s4_unit_evidence"]
LINUX_MODULES = ["test_ir011_s3b2", "test_ir011_s4_closure", "test_ir011_s4_final_controls", "test_ir011_s4_g1", "test_ir011_s4_repair001",
                 "test_ir011_s4_runner"]
REQUIRED_MODULES = {"win32": WIN32_MODULES, "linux": LINUX_MODULES}


def generate(records: list[dict], evidence: Path = EVIDENCE) -> dict:
    r4.EVIDENCE = evidence
    matrix = r4.generate(records)
    matrix.update(schema=SCHEMA, revision=6, base_revision_4_schema="IRACS-IR011-A001-TRACEABILITY-MATRIX-4")
    matrix["test_records"] = [{"platform": r["platform"], "modules": r["modules"], "head": r["head"],
                               "implementation_paths_modified_since_head": r["implementation_paths_modified_since_head"],
                               "totals": r["totals"], "sha256": r["_sha256"]} for r in records]
    matrix["generation"] = ("Revision 4 logic over the closure assertion evidence: a cited test counts only when recorded PASS; the closure tests "
                            "are added to the split S4-NOW rows they support; every other mapping is carried. LATER rows are never counted as "
                            "verified. The launcher admits only the reviewed clause inventory and the reviewed set of test records.")
    return matrix


def pseudo_record(ref_sets: list[list[str]]) -> dict:
    """The structure-only stand-in: every cited reference reads as PASS. It is used only to build the reviewed inventory and is never written."""
    tests = {}
    for refs in ref_sets:
        for ref in refs:
            parts = ref.split("::")
            tests[f"{parts[0]}::{parts[1] if len(parts) == 3 else 'X'}::{parts[-1]}"] = "PASS"
    return {"platform": "structure", "modules": ["structure"], "head": "0" * 40, "implementation_paths_modified_since_head": False,
            "totals": {"PASS": len(tests), "FAIL": 0, "ERROR": 0, "SKIP": 0}, "tests": tests, "_sha256": "0" * 64}


def structure_matrix() -> dict:
    refs = [u.get("test_refs", []) for u in r3.generate()["units"]]
    evidence = json.loads(EVIDENCE.read_bytes())
    for item in evidence["affected_units"].values():
        refs.append([e["test"] for e in item["direct"] + item.get("independent", [])])
    for split in evidence["split_deferrals"].values():
        refs.append([e["test"] for e in split["s4_now"]["direct"]])
        split["s4_now"].pop("real_artifact_evidence", None)       # produced after the implementation commit; not part of the reviewed identity
    with tempfile.TemporaryDirectory() as tmp:
        stripped = Path(tmp) / "assertion-evidence.json"
        stripped.write_bytes(json.dumps(evidence).encode())
        return generate([pseudo_record(refs)], evidence=stripped)


def build_inventory() -> bytes:
    matrix = structure_matrix()
    accepted = IR / ACCEPTED_MATRIX
    reviewed = s4_trust.reviewed_from_matrix(
        matrix, accepted_matrix={"path": ACCEPTED_MATRIX, "sha256": hashlib.sha256(accepted.read_bytes()).hexdigest()},
        assertion_evidence={"path": str(EVIDENCE.relative_to(IR)).replace("\\", "/"), "sha256": hashlib.sha256(EVIDENCE.read_bytes()).hexdigest()},
        required_modules=REQUIRED_MODULES)
    return canonical_json_bytes(reviewed)


def main(argv: list[str]) -> int:
    if len(argv) >= 1 and argv[0] == "inventory":
        payload = build_inventory()
        if INVENTORY.exists() and INVENTORY.read_bytes() != payload:
            print("STOP: the reviewed inventory exists and differs; evidence is never overwritten", file=sys.stderr)
            return 1
        if not INVENTORY.exists():
            INVENTORY.parent.mkdir(parents=True, exist_ok=True)
            with open(INVENTORY, "xb") as handle:
                handle.write(payload)
        print(json.dumps({"path": str(INVENTORY.relative_to(IR)), "sha256": hashlib.sha256(payload).hexdigest(),
                          "counts": json.loads(payload)["counts"]}, sort_keys=True, indent=1))
        return 0
    if len(argv) >= 3 and argv[0] == "matrix":
        out = Path(argv[1])
        records = []
        for path in argv[2:]:
            raw = Path(path).read_bytes()
            records.append({**json.loads(raw), "_sha256": hashlib.sha256(raw).hexdigest()})
        if not any(str(r["platform"]).startswith("linux") for r in records):
            raise SystemExit("STOP: a Linux test record is required (the locked-execution tests run only there)")
        matrix = generate(records)
        payload = canonical_json_bytes(matrix)
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "xb") as handle:
            handle.write(payload)
        (out.parent / (out.name + ".sha256")).write_text(hashlib.sha256(payload).hexdigest() + "\n", encoding="ascii")
        print(json.dumps(matrix["coverage"], sort_keys=True, indent=1))
        print(json.dumps(matrix["completeness_blockers"][:20], indent=1))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
