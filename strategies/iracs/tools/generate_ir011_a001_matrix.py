"""Generate the amended-core (Amendment 001) traceability matrix for S4 readiness. Outcome-free; reads documents and evidence records only.

Revision 2. Accepted S2 unit dispositions are carried forward ONLY where the unit's normative text is identical in the amended core
(compared line by line, then as whitespace-normalized multi-line text) and the S2 disposition was CONFORMANT. Every other unit (changed,
new, partially verified, unverified, or without a code or test reference) is resolved only through the reviewed input
``research/IR011-S4-readiness/unit-resolutions.json``; the generator checks that every function and test named there exists and counts
nothing it cannot find. Literal id mentions in code and tests are information only and are never counted.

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
from iracs.s4_preflight import completeness_blockers  # noqa: E402
from iracs.seqdecision_protocol import (  # noqa: E402
    AMENDMENT_001_RELATIVE_DIR, CORE_DOCUMENTS, CORE_RELATIVE_DIR, canonical_json_bytes, compute_protocol_core_hash,
    load_and_validate_amendment_001,
)

IR = ROOT / "strategies/iracs"
S2 = IR / "research/IR011-S2-sequential-decision-engine"
S2_MATRIX = S2 / "repair-002-B/clause-matrix-002-B.json"
S2_SUPPLEMENT = S2 / "delta-audit-001/sm16-verification/clause-matrix-supplement.json"
RESOLUTIONS = IR / "research/IR011-S4-readiness/unit-resolutions.json"
AMENDMENT_RECORD = ROOT / AMENDMENT_001_RELATIVE_DIR / "amendment-record.md"
ID = r"(?:SD-[A-Z]+-\d+|SM-\d+|PRM-[A-Z0-9]+|PCMP\d+|SCMP\d+[a-z]?|SV-\d+)"
LEAD = re.compile(rf"^\s*(?:[-*]\s+|\|\s*)\**({ID})\b")
INFERENCE_PREFIXES = ("SM-", "SD-EST-", "SD-OUT-", "PCMP", "SCMP")
NEW_UNITS = ("SD-STA-7", "SV-24", "SV-25", "SV-26")
REAL_ARTIFACT_PREFLIGHT = ("SD-STA-1", "SD-STA-7", "SD-HASH-1")  # units whose behaviour depends on the real artifact format
CODE_ROOTS = (IR / "src/python/iracs", IR / "tools")


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def doc_text(directory: Path) -> dict[str, str]:
    return {name: (directory / name).read_text(encoding="utf-8").replace("\r\n", "\n") for name in CORE_DOCUMENTS}


def locate(texts: dict[str, str], source: str, requirement: str):
    """Exact line, then single-line containment, then whitespace-normalized multi-line containment, in the unit's own document."""
    doc = source.split(":")[0]
    text = requirement.strip()
    lines = texts.get(doc, "").splitlines()
    for n, line in enumerate(lines, 1):
        if line.strip() == text:
            return {"document": doc, "line": n, "match": "EXACT_LINE"}
    for n, line in enumerate(lines, 1):
        if text and text in line:
            return {"document": doc, "line": n, "match": "CONTAINED"}
    if text and squash(text) in squash(texts.get(doc, "")):
        return {"document": doc, "line": None, "match": "MULTILINE_NORMALIZED"}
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


def _find_code_file(name: str) -> Path | None:
    if "/" in name:
        return IR / name if (IR / name).is_file() else None
    for root in CODE_ROOTS:
        if (root / name).is_file():
            return root / name
    return None


def check_code_ref(ref: str) -> bool:
    name, _, symbol = ref.partition(":")
    path = _find_code_file(name)
    if path is None or not symbol:
        return False
    symbol = symbol.split(".")[-1]  # Class.method: the method name must exist in the file
    text = path.read_text(encoding="utf-8")
    return bool(re.search(rf"^\s*(?:def|class)\s+{re.escape(symbol)}\b|^{re.escape(symbol)}\s*[:=]", text, flags=re.M))


def check_test_ref(ref: str) -> bool:
    path = IR / "tests" / ref.split("::")[0]
    test = ref.split("::")[-1]
    return path.is_file() and bool(re.search(rf"^\s*def\s+{re.escape(test)}\b", path.read_text(encoding="utf-8"), flags=re.M))


def expand(refs: list[str], groups: dict[str, list[str]]) -> list[str]:
    out: list[str] = []
    for ref in refs:
        for item in (groups[ref[1:]] if ref.startswith("@") else [ref]):
            if item not in out:
                out.append(item)
    return out


def s2_test_ids(row: dict) -> list[str]:
    ids = []
    for t in row.get("test_refs", []):
        raw = t.get("test", t) if isinstance(t, dict) else t
        ids.append(raw.split("::")[0] + "::" + raw.split("::")[-1])
    return ids


def generate() -> dict:
    amended = load_and_validate_amendment_001(ROOT)
    core_hash, _rows = compute_protocol_core_hash(ROOT, AMENDMENT_001_RELATIVE_DIR)
    rev1_hash, _ = compute_protocol_core_hash(ROOT, CORE_RELATIVE_DIR)
    amd_text, rev_text = doc_text(ROOT / AMENDMENT_001_RELATIVE_DIR), doc_text(ROOT / CORE_RELATIVE_DIR)
    s2 = json.loads(S2_MATRIX.read_bytes())
    rows = {r["id"]: r for r in s2["rows"]}
    resolutions_raw = RESOLUTIONS.read_bytes()
    res_file = json.loads(resolutions_raw)
    groups, resolutions = res_file["evidence_groups"], res_file["resolutions"]
    supplement_units = {e["unit"] for e in json.loads(S2_SUPPLEMENT.read_bytes())["entries"]}
    supplement = {u: {"disposition": "CONFORMANT"} for u in supplement_units & {"SD-SCO-3", "SM-16"}}  # S2 closure record
    code_files = sorted((IR / "src/python/iracs").glob("*.py"))
    test_files = sorted((IR / "tests").glob("*.py"))
    errors: list[str] = []

    def resolve(unit_id: str, res: dict, row: dict | None) -> tuple[list[str], list[str]]:
        code = expand(res.get("code", []), groups)
        tests = expand(res.get("tests", []), groups)
        if res.get("reuse_s2_refs") and row is not None:
            code = list(dict.fromkeys(code + list(row.get("code_refs", []))))
            tests = list(dict.fromkeys(tests + s2_test_ids(row)))
        for alias in res.get("alias_of", []):
            arow = rows[alias]
            if arow["disposition"] != "CONFORMANT":
                errors.append(f"{unit_id}: alias {alias} is not CONFORMANT")
            code += [c for c in arow.get("code_refs", []) if c not in code]
            tests += [t for t in s2_test_ids(arow) if t not in tests]
        tests = list(dict.fromkeys(tests + expand(res.get("tests_add", []), groups)))
        errors.extend(f"{unit_id}: code reference not found: {c}" for c in code if not check_code_ref(c))
        errors.extend(f"{unit_id}: test reference not found: {t}" for t in tests if not check_test_ref(t))
        return code, tests

    units = []
    for row in s2["rows"]:
        unit = row["id"]
        disposition = supplement.get(unit, {}).get("disposition", row["disposition"])
        in_rev = locate(rev_text, row["source"], row["requirement"])
        in_amd = locate(amd_text, row["source"], row["requirement"])
        if row["source"].endswith(":0"):
            text_status = "NOT_A_DEFINED_UNIT_DANGLING_REFERENCE"
        elif in_rev and in_amd:
            text_status = "UNCHANGED"
        elif in_rev and not in_amd:
            text_status = "CHANGED_BY_AMENDMENT_001"
        else:
            text_status = "NOT_LOCATED_IN_FROZEN_DOCUMENT"
        independent_ev = row.get("independent_evidence") or {}
        independent_s2 = bool(independent_ev.get("audit_001_probes") or independent_ev.get("verifier_stages"))
        inference = bool(row.get("inference")) or unit.startswith(INFERENCE_PREFIXES)
        descriptive = bool(row.get("absence_or_descriptive_property"))
        reusable = text_status == "UNCHANGED" and disposition == "CONFORMANT"
        deferred = disposition == "DEFERRED_TO_AUTHORIZED_LATER_STAGE"
        code_refs = list(row.get("code_refs", [])) if reusable else []
        test_refs = s2_test_ids(row) if reusable else []
        independent_verified = reusable and inference and independent_s2
        needs_reverification = text_status != "UNCHANGED" or disposition in ("PARTIALLY_VERIFIED", "UNVERIFIED")
        res = resolutions.get(unit)
        resolved = bool(res) and not deferred
        if resolved:
            code_refs, test_refs = resolve(unit, res, row)
            independent_verified = inference and (bool(res.get("independent")) or independent_verified)
            needs_reverification = False  # reviewed against the amended text through the resolution record
        owner_grant = res.get("owner_grant_required") if resolved else None
        units.append({
            "unit": unit, "set": row["set"], "kind": "S2_UNIT", "amended_core_location": in_amd, "text_status": text_status,
            "clause_text_sha256": sha(squash(row["requirement"])),
            "s2_final_disposition": disposition, "s2_evidence_reusable": reusable,
            "resolution_class": res["class"] if resolved else None, "owner_acceptance": res.get("owner_acceptance") if resolved else None,
            "owner_grant_required": owner_grant, "residual_note": res.get("residual_note") if resolved else None,
            "code_refs": code_refs, "test_refs": test_refs,
            "independent_implementation_test": "YES" if independent_verified else "NO",
            "code_literal_refs": literal_refs(unit, code_files), "test_literal_refs": literal_refs(unit, test_files),
            "requires": {
                "production_code_mapping": not descriptive and not deferred,
                "test_mapping": not descriptive and not deferred,
                "independent_inference_verification": inference and not deferred,
                "real_artifact_structural_preflight": unit in REAL_ARTIFACT_PREFLIGHT,
                "future_confirmation_stage_evidence": deferred or row["source"].startswith(("confirmation-plan.md",))},
            "state": {
                "code_and_test_mapped": bool(code_refs) and bool(test_refs) and (reusable or resolved),
                "independent_inference_verified": bool(independent_verified),
                "needs_reverification": needs_reverification,
                "deferred_not_verified": deferred},
            "amendment_001_changed_text_for_deferred_unit": deferred and text_status == "CHANGED_BY_AMENDMENT_001",
            "real_artifact_evidence": res.get("real_artifact_evidence", []) if resolved else [],
            "remaining_gap": row.get("remaining_gap", "") if (disposition != "CONFORMANT" or text_status != "UNCHANGED") and not resolved else ""})
    for unit in NEW_UNITS:
        found = next(((d, n, line) for d, text in amd_text.items() for n, line in enumerate(text.splitlines(), 1)
                      if LEAD.match(line) and LEAD.match(line).group(1) == unit), None)
        res = resolutions.get(unit)
        code_refs, test_refs = resolve(unit, res, None) if res else ([], [])
        independent = bool(res and res.get("independent"))
        units.append({
            "unit": unit, "set": "A001", "kind": "AMENDMENT_001_NEW_UNIT",
            "amended_core_location": {"document": found[0], "line": found[1], "match": "DEFINITION_LINE"} if found else None,
            "clause_text_sha256": sha(squash(found[2])) if found else None,
            "text_status": "NEW_IN_AMENDMENT_001", "s2_final_disposition": None, "s2_evidence_reusable": False,
            "resolution_class": res["class"] if res else None, "owner_acceptance": None, "owner_grant_required": None, "residual_note": None,
            "code_refs": code_refs, "test_refs": test_refs, "independent_implementation_test": "YES" if independent else "NO",
            "code_literal_refs": literal_refs(unit, code_files), "test_literal_refs": literal_refs(unit, test_files),
            "requires": {"production_code_mapping": True, "test_mapping": True, "independent_inference_verification": unit == "SD-STA-7" or unit.startswith("SV-"),
                         "real_artifact_structural_preflight": unit in REAL_ARTIFACT_PREFLIGHT, "future_confirmation_stage_evidence": False},
            "state": {"code_and_test_mapped": bool(res and code_refs and test_refs), "independent_inference_verified": independent,
                      "needs_reverification": res is None, "deferred_not_verified": False},
            "amendment_001_changed_text_for_deferred_unit": False,
            "real_artifact_evidence": res.get("real_artifact_evidence", []) if res else [],
            "remaining_gap": "" if res else "no reviewed clause-to-function-and-test mapping"})
    # amended text that carries no registered clause marker: identified by its amendment-record section, mapped without touching the frozen core
    record_text = AMENDMENT_RECORD.read_text(encoding="utf-8").replace("\r\n", "\n")
    for unit, res in res_file["amendment_text_units"].items():
        section = re.search(rf"^### {re.escape(unit)} \(`[^`]+`\)\n(.*?)(?=^### |^## )", record_text, flags=re.M | re.S)
        new_text = ""
        if section:
            new_text = "\n".join(line[2:] for line in section.group(1).split("New:")[-1].splitlines() if line.startswith("> "))
        else:
            errors.append(f"{unit}: amendment record section not found")
        code_refs, test_refs = resolve(unit, res, None)
        units.append({
            "unit": unit, "set": "A001", "kind": "AMENDMENT_TEXT_UNIT",
            "amended_core_location": {"document": res["document"], "amendment_record_section": unit, "match": "AMENDMENT_RECORD_NEW_TEXT"},
            "clause_text_sha256": sha(squash(new_text)) if new_text else None, "text_status": "AMENDED_TEXT_WITHOUT_CLAUSE_MARKER",
            "s2_final_disposition": None, "s2_evidence_reusable": False, "resolution_class": res["class"], "owner_acceptance": None,
            "owner_grant_required": None, "residual_note": None, "code_refs": code_refs, "test_refs": test_refs, "independent_implementation_test": "NO",
            "code_literal_refs": [], "test_literal_refs": [],
            "requires": {"production_code_mapping": True, "test_mapping": True, "independent_inference_verification": False,
                         "real_artifact_structural_preflight": False, "future_confirmation_stage_evidence": False},
            "state": {"code_and_test_mapped": bool(code_refs and test_refs and new_text), "independent_inference_verified": False,
                      "needs_reverification": False, "deferred_not_verified": False},
            "amendment_001_changed_text_for_deferred_unit": False, "real_artifact_evidence": res.get("real_artifact_evidence", []),
            "remaining_gap": ""})
    if errors:
        raise SystemExit("unit resolution errors:\n" + "\n".join(errors))
    totals = Counter()
    for u in units:
        s, r = u["state"], u["requires"]
        totals["units"] += 1
        totals["s2_reusable_conformant_unchanged"] += u["s2_evidence_reusable"]
        totals["changed_by_amendment_001"] += u["text_status"] == "CHANGED_BY_AMENDMENT_001"
        totals["new_in_amendment_001"] += u["text_status"] == "NEW_IN_AMENDMENT_001"
        totals["amended_text_without_clause_marker"] += u["kind"] == "AMENDMENT_TEXT_UNIT"
        totals["partially_verified_or_unverified_in_s2"] += u["s2_final_disposition"] in ("PARTIALLY_VERIFIED", "UNVERIFIED")
        totals["deferred_to_later_stage"] += s["deferred_not_verified"]
        totals["require_code_and_test_mapping"] += r["production_code_mapping"]
        totals["code_and_test_mapped"] += r["production_code_mapping"] and s["code_and_test_mapped"]
        totals["require_independent_inference_verification"] += r["independent_inference_verification"]
        totals["independent_inference_verified"] += r["independent_inference_verification"] and s["independent_inference_verified"]
        totals["require_real_artifact_structural_preflight"] += r["real_artifact_structural_preflight"]
        totals["real_artifact_structural_evidence_recorded"] += r["real_artifact_structural_preflight"] and bool(u["real_artifact_evidence"])
        totals["require_future_confirmation_evidence"] += r["future_confirmation_stage_evidence"]
        totals["descriptive_not_requiring_code"] += (not r["production_code_mapping"]) and not s["deferred_not_verified"]
        totals["owner_accepted_text_limitation"] += bool(u["owner_acceptance"])
        totals["owner_grant_required"] += bool(u["owner_grant_required"])
    coverage = dict(totals)
    coverage["applicable_to_s4_pre_scoring_stage"] = totals["units"] - totals["deferred_to_later_stage"]
    coverage["traceability_complete_pct_of_code_and_test_required"] = round(100 * totals["code_and_test_mapped"] / totals["require_code_and_test_mapping"], 2)
    coverage["independent_inference_complete_pct_of_required"] = round(
        100 * totals["independent_inference_verified"] / totals["require_independent_inference_verification"], 2)
    coverage["traceability_100_percent_established"] = totals["code_and_test_mapped"] == totals["require_code_and_test_mapping"]
    coverage["independent_inference_100_percent_established"] = totals["independent_inference_verified"] == totals["require_independent_inference_verification"]
    blockers = completeness_blockers({"units": units, "unmarked_amended_text_requiring_markers_or_owner_decision": []})
    coverage["s4_completeness_rule_blockers"] = len(blockers)
    coverage["s4_completeness_rule_satisfied"] = not blockers
    return {
        "schema": "IRACS-IR011-A001-TRACEABILITY-MATRIX-3",
        "protocol_core_hash": core_hash, "superseded_revision_1_core_hash": rev1_hash,
        "amendment_registration_record_sha256": hashlib.sha256((ROOT / AMENDMENT_001_RELATIVE_DIR / "registration_record.json").read_bytes()).hexdigest(),
        "amendment_id": amended["amendment_id"],
        "s2_matrix_sha256": hashlib.sha256(S2_MATRIX.read_bytes()).hexdigest(), "s2_supplement_sha256": hashlib.sha256(S2_SUPPLEMENT.read_bytes()).hexdigest(),
        "unit_resolutions_sha256": hashlib.sha256(resolutions_raw).hexdigest(),
        "independent_verifier_evidence": res_file["independent_verifier_evidence"],
        "generation": ("S2 dispositions are carried only where the unit text is unchanged in the amended core and the S2 disposition was CONFORMANT. Every other unit "
                       "resolves only through the reviewed unit-resolutions input, whose functions and tests are verified to exist. Deferred units are NOT counted as verified."),
        "units": units, "unmarked_amended_text_requiring_markers_or_owner_decision": [],
        "amended_text_units_mapped_through_the_amendment_record": [u["unit"] for u in units if u["kind"] == "AMENDMENT_TEXT_UNIT"],
        "completeness_blockers": blockers, "coverage": coverage,
        "not_claimed": ["deferred obligations as completed verification", "any scientific result", "authorization of S4"]}


def main() -> None:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    matrix = generate()
    payload = canonical_json_bytes(matrix)
    (out / "amended-core-traceability-matrix.json").write_bytes(payload)
    (out / "amended-core-traceability-matrix.json.sha256").write_text(hashlib.sha256(payload).hexdigest() + "\n", encoding="ascii")
    print(json.dumps(matrix["coverage"], sort_keys=True, indent=1))
    print(json.dumps(matrix["completeness_blockers"], indent=1))


if __name__ == "__main__":
    main()
