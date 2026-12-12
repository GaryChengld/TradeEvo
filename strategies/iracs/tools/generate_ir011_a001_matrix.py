"""Generate the amended-core (Amendment 001) traceability matrix for S4 readiness. Outcome-free; reads documents and evidence records only.

It carries the accepted S2 unit dispositions forward ONLY where the unit's normative text is byte-identical in the amended core, marks the
changed and new units as requiring re-verification, lists amended text that carries no registered clause marker, and states the
completeness counts honestly. Literal id references in code and tests are listed as information; they are never counted as verification.

Usage: python generate_ir011_a001_matrix.py OUTPUT_DIR
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))
from iracs.seqdecision_protocol import (  # noqa: E402
    AMENDMENT_001_RELATIVE_DIR, CORE_DOCUMENTS, CORE_RELATIVE_DIR, canonical_json_bytes, compute_protocol_core_hash,
    load_and_validate_amendment_001,
)

IR = ROOT / "strategies/iracs"
S2 = IR / "research/IR011-S2-sequential-decision-engine"
S2_MATRIX = S2 / "repair-002-B/clause-matrix-002-B.json"
S2_SUPPLEMENT = S2 / "delta-audit-001/sm16-verification/clause-matrix-supplement.json"
ID = r"(?:SD-[A-Z]+-\d+|SM-\d+|PRM-[A-Z0-9]+|PCMP\d+|SCMP\d+[a-z]?|SV-\d+)"
LEAD = re.compile(rf"^\s*(?:[-*]\s+|\|\s*)\**({ID})\b")
INFERENCE_PREFIXES = ("SM-", "SD-EST-", "SD-OUT-", "PCMP", "SCMP")

# Units added or changed by Amendment 001 that need their own evidence (amendment-record.md). Test and code names are CANDIDATES only.
NEW_UNITS = ("SD-STA-7", "SV-24", "SV-25", "SV-26")
UNMARKED_AMENDED_TEXT = ("HEADER-1", "HEADER-2", "SD-STA-0", "VER-STRUCT", "VER-FIELDS", "CONF-1")
REAL_ARTIFACT_PREFLIGHT = ("SD-STA-1", "SD-STA-7", "SD-HASH-1")  # units whose behaviour depends on the real artifact format
REAL_ARTIFACT_EVIDENCE = {
    "SD-STA-1": ["S3-B2 structural receipt 1d3a3e1d (exact quantile capability counts)", "S3-C census exact-Q witnesses re-derived by the independent verifier (43,336 cells)"],
    "SD-STA-7": ["S3-B2 structural receipt (availability classes, lineage, joins)", "S3-C census availability counts"],
}


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def doc_lines(directory: Path) -> dict[str, list[str]]:
    return {name: (directory / name).read_text(encoding="utf-8").replace("\r\n", "\n").splitlines() for name in CORE_DOCUMENTS}


def locate(lines: dict[str, list[str]], source: str, requirement: str):
    """Exact-line match first, then containment, in the unit's own source document."""
    doc = source.split(":")[0]
    text = requirement.strip()
    for n, line in enumerate(lines.get(doc, []), 1):
        if line.strip() == text:
            return {"document": doc, "line": n, "match": "EXACT_LINE"}
    for n, line in enumerate(lines.get(doc, []), 1):
        if text and text in line:
            return {"document": doc, "line": n, "match": "CONTAINED"}
    return None


def literal_refs(unit: str, paths: list[Path]) -> list[str]:
    needle = re.compile(rf"(?<![A-Za-z0-9-]){re.escape(unit)}(?![A-Za-z0-9])")
    out = []
    for p in paths:
        try:
            if needle.search(p.read_text(encoding="utf-8", errors="ignore")):
                out.append(str(p.relative_to(IR)).replace("\\", "/"))
        except OSError:
            pass
    return out


def generate() -> dict:
    amended = load_and_validate_amendment_001(ROOT)
    core_hash, _rows = compute_protocol_core_hash(ROOT, AMENDMENT_001_RELATIVE_DIR)
    rev1_hash, _ = compute_protocol_core_hash(ROOT, CORE_RELATIVE_DIR)
    amd_lines, rev_lines = doc_lines(ROOT / AMENDMENT_001_RELATIVE_DIR), doc_lines(ROOT / CORE_RELATIVE_DIR)
    s2 = json.loads(S2_MATRIX.read_bytes())
    supplement_units = {e["unit"] for e in json.loads(S2_SUPPLEMENT.read_bytes())["entries"]}
    # S2 closure record: SD-SCO-3 and SM-16 were each accepted as CONFORMANT (SM-16 within its documented bounded scope)
    supplement = {u: {"disposition": "CONFORMANT"} for u in supplement_units & {"SD-SCO-3", "SM-16"}}
    code_files = sorted((IR / "src/python/iracs").glob("*.py"))
    test_files = sorted((IR / "tests").glob("*.py"))
    units = []
    for row in s2["rows"]:
        unit = row["id"]
        disposition = row["disposition"]
        if unit in supplement:
            disposition = supplement[unit]["disposition"]
        in_rev = locate(rev_lines, row["source"], row["requirement"])
        in_amd = locate(amd_lines, row["source"], row["requirement"])
        if in_rev and in_amd:
            text_status = "UNCHANGED"
        elif in_rev and not in_amd:
            text_status = "CHANGED_BY_AMENDMENT_001"
        else:
            text_status = "NOT_LOCATED_IN_FROZEN_DOCUMENT"
        independent_ev = row.get("independent_evidence") or {}
        independent_done = bool(independent_ev.get("audit_001_probes") or independent_ev.get("verifier_stages"))
        inference = bool(row.get("inference")) or unit.startswith(INFERENCE_PREFIXES)
        descriptive = bool(row.get("absence_or_descriptive_property"))
        reusable = text_status == "UNCHANGED" and disposition == "CONFORMANT"
        deferred = disposition == "DEFERRED_TO_AUTHORIZED_LATER_STAGE"
        units.append({
            "unit": unit, "set": row["set"], "kind": "S2_UNIT", "amended_core_location": in_amd, "text_status": text_status,
            "s2_final_disposition": disposition, "s2_evidence_reusable": reusable,
            "code_refs": row.get("code_refs", []) if reusable else [], "test_refs": [t.get("id", t) if isinstance(t, dict) else t for t in row.get("test_refs", [])] if reusable else [],
            "code_literal_refs": literal_refs(unit, code_files), "test_literal_refs": literal_refs(unit, test_files),
            "requires": {
                "production_code_mapping": not descriptive and not deferred,
                "test_mapping": not descriptive and not deferred,
                "independent_inference_verification": inference and not deferred,
                "real_artifact_structural_preflight": unit in REAL_ARTIFACT_PREFLIGHT,
                "future_confirmation_stage_evidence": deferred or row["source"].startswith(("confirmation-plan.md",))},
            "state": {
                "code_and_test_mapped": reusable and bool(row.get("code_refs")) and bool(row.get("test_refs")),
                "independent_inference_verified": reusable and inference and independent_done,
                "needs_reverification": text_status != "UNCHANGED" or disposition in ("PARTIALLY_VERIFIED", "UNVERIFIED"),
                "deferred_not_verified": deferred},
            "real_artifact_evidence": REAL_ARTIFACT_EVIDENCE.get(unit, []),
            "remaining_gap": row.get("remaining_gap", "") if disposition != "CONFORMANT" or text_status != "UNCHANGED" else ""})
    for unit in NEW_UNITS:
        line = next(((d, n, l) for d, ls in amd_lines.items() for n, l in enumerate(ls, 1) if LEAD.match(l) and LEAD.match(l).group(1) == unit), None)
        units.append({
            "unit": unit, "set": "A001", "kind": "AMENDMENT_001_NEW_UNIT",
            "amended_core_location": {"document": line[0], "line": line[1], "match": "DEFINITION_LINE", "text_sha256": sha(line[2])} if line else None,
            "text_status": "NEW_IN_AMENDMENT_001", "s2_final_disposition": None, "s2_evidence_reusable": False, "code_refs": [], "test_refs": [],
            "code_literal_refs": literal_refs(unit, code_files), "test_literal_refs": literal_refs(unit, test_files),
            "requires": {"production_code_mapping": True, "test_mapping": True, "independent_inference_verification": unit == "SD-STA-7" or unit.startswith("SV-"),
                         "real_artifact_structural_preflight": unit in REAL_ARTIFACT_PREFLIGHT, "future_confirmation_stage_evidence": False},
            "state": {"code_and_test_mapped": False, "independent_inference_verified": False, "needs_reverification": True, "deferred_not_verified": False},
            "real_artifact_evidence": REAL_ARTIFACT_EVIDENCE.get(unit, []),
            "remaining_gap": "no explicit reviewed clause-to-function-and-test mapping exists (candidate code and tests are listed as literal references only)"})
    totals = Counter()
    for u in units:
        totals["units"] += 1
        totals["s2_reusable_conformant_unchanged"] += u["s2_evidence_reusable"]
        totals["changed_by_amendment_001"] += u["text_status"] == "CHANGED_BY_AMENDMENT_001"
        totals["new_in_amendment_001"] += u["text_status"] == "NEW_IN_AMENDMENT_001"
        totals["partially_verified_or_unverified"] += u["s2_final_disposition"] in ("PARTIALLY_VERIFIED", "UNVERIFIED")
        totals["deferred_to_later_stage"] += u["state"]["deferred_not_verified"]
        totals["require_code_and_test_mapping"] += u["requires"]["production_code_mapping"]
        totals["code_and_test_mapped"] += u["state"]["code_and_test_mapped"]
        totals["require_independent_inference_verification"] += u["requires"]["independent_inference_verification"]
        totals["independent_inference_verified"] += u["state"]["independent_inference_verified"]
        totals["require_real_artifact_structural_preflight"] += u["requires"]["real_artifact_structural_preflight"]
        totals["require_future_confirmation_evidence"] += u["requires"]["future_confirmation_stage_evidence"]
    coverage = dict(totals)
    coverage["traceability_complete_pct_of_code_and_test_required"] = round(100 * totals["code_and_test_mapped"] / totals["require_code_and_test_mapping"], 2)
    coverage["independent_inference_complete_pct_of_required"] = round(
        100 * totals["independent_inference_verified"] / totals["require_independent_inference_verification"], 2)
    coverage["traceability_100_percent_established"] = totals["code_and_test_mapped"] == totals["require_code_and_test_mapping"]
    coverage["independent_inference_100_percent_established"] = totals["independent_inference_verified"] == totals["require_independent_inference_verification"]
    return {
        "schema": "IRACS-IR011-A001-TRACEABILITY-MATRIX-1",
        "protocol_core_hash": core_hash, "superseded_revision_1_core_hash": rev1_hash,
        "amendment_registration_record_sha256": hashlib.sha256((ROOT / AMENDMENT_001_RELATIVE_DIR / "registration_record.json").read_bytes()).hexdigest(),
        "amendment_id": amended["amendment_id"],
        "s2_matrix_sha256": hashlib.sha256(S2_MATRIX.read_bytes()).hexdigest(), "s2_supplement_sha256": hashlib.sha256(S2_SUPPLEMENT.read_bytes()).hexdigest(),
        "generation": ("Accepted S2 unit dispositions are carried only where the unit text is unchanged in the amended core and the S2 disposition was CONFORMANT; "
                       "changed, new, partially verified, unverified and deferred units are NOT counted as verified. Literal references are information only."),
        "units": units, "unmarked_amended_text_requiring_markers_or_owner_decision": list(UNMARKED_AMENDED_TEXT),
        "coverage": coverage,
        "not_claimed": ["100% traceability", "100% independent inference completeness", "deferred obligations as completed verification"]}


def main() -> None:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    matrix = generate()
    payload = canonical_json_bytes(matrix)
    (out / "amended-core-traceability-matrix.json").write_bytes(payload)
    (out / "amended-core-traceability-matrix.json.sha256").write_text(hashlib.sha256(payload).hexdigest() + "\n", encoding="ascii")
    print(json.dumps(matrix["coverage"], sort_keys=True))


if __name__ == "__main__":
    main()
