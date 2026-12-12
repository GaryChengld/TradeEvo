"""Amended-core traceability matrix, revision 5 (S4 Final Execution Controls, delta audit 001). Outcome-free; reads documents, evidence inputs and
test records.

Revision 4 logic is reused unchanged (a cited test counts only when recorded PASS; affected units resolve through named passed assertions; mixed
deferrals split into S4-NOW and LATER rows that are never counted as verified). Revision 5 differs only in its inputs and its identity:
  * the reviewed assertion-evidence input is final-controls/assertion-evidence.json, which updates the A01/A03/A04/A05/A06/A07 mappings and
    retains the accepted focused S2 causal and P4 evidence for SM-24; every other mapping is carried from revision 4;
  * the schema is ...-MATRIX-5 and the matrix records revision 5;
  * test records are located by hash under final-controls/test-records/, which the launcher's trusted validation requires, and at least one
    record must be Linux (the locked-execution tests run only there).

Usage: python generate_ir011_a001_matrix_r5.py OUTPUT_JSON TEST_RECORD_JSON [TEST_RECORD_JSON ...]
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import generate_ir011_a001_matrix_r4 as r4  # noqa: E402
from iracs.seqdecision_protocol import canonical_json_bytes  # noqa: E402

IR = r4.IR
EVIDENCE = IR / "research/IR011-S4-readiness/final-controls/assertion-evidence.json"
SCHEMA = "IRACS-IR011-A001-TRACEABILITY-MATRIX-5"


def generate(records: list[dict]) -> dict:
    r4.EVIDENCE = EVIDENCE
    matrix = r4.generate(records)
    matrix.update(schema=SCHEMA, revision=5, base_revision_4_schema="IRACS-IR011-A001-TRACEABILITY-MATRIX-4")
    matrix["generation"] = ("Revision 4 logic over the Final Execution Controls assertion evidence: a cited test counts only when recorded PASS; "
                            "A01/A03/A04/A05/A06/A07 mappings are updated, SM-24 retains the accepted focused S2 causal and P4 evidence, and "
                            "every other mapping is carried from revision 4. LATER rows are never counted as verified.")
    return matrix


def main() -> None:
    out = Path(sys.argv[1])
    records = []
    for path in sys.argv[2:]:
        raw = Path(path).read_bytes()
        records.append({**json.loads(raw), "_sha256": hashlib.sha256(raw).hexdigest()})
    if not any(str(r["platform"]).startswith("linux") for r in records):
        raise SystemExit("STOP: a Linux test record is required (the locked-execution tests run only on Linux)")
    matrix = generate(records)
    payload = canonical_json_bytes(matrix)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "xb") as handle:
        handle.write(payload)
    (out.parent / (out.name + ".sha256")).write_text(hashlib.sha256(payload).hexdigest() + "\n", encoding="ascii")
    print(json.dumps(matrix["coverage"], sort_keys=True, indent=1))
    print(json.dumps(matrix["completeness_blockers"][:20], indent=1))


if __name__ == "__main__":
    main()
