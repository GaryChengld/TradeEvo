"""Amended-core traceability matrix, revision 4 (S4 Repair 001, Audit 001 A05). Outcome-free; reads documents, evidence inputs and test records.

Revision 3 counted a unit as mapped when its cited functions and tests existed, and as independently verified from declared flags. Revision 4:
  1. A cited test counts only if the recorded test runs show it PASSED (on some platform) and never FAILED or ERRORED. A unit whose cited
     tests did not all pass is not mapped. Reference counts alone count nothing.
  2. Units named by Audit 001 (CR-R, SM-8/9, SD-EST-3/4, SM-20, CR-F6/F9, PRM-GUARD, VT-5a, SV-15, SM-24, CR-V1/2/3) resolve against the
     reviewed assertion-evidence input: direct assertions for mapping and, where required, named independent assertions for independent
     verification. Each assertion's test must have passed.
  3. The six mixed-stage deferrals (CR-T, VT-3, VT-4, VT-5d, CP-1, CP-2) become two rows each: an S4-NOW obligation that must be mapped and
     passed now, and a LATER obligation that stays deferred and is never counted as verified.
Revision 3 generation (S2 carry-forward and unit resolutions) is reused unchanged as the base.

Usage: python generate_ir011_a001_matrix_r4.py OUTPUT_JSON TEST_RECORD_JSON [TEST_RECORD_JSON ...]
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import generate_ir011_a001_matrix as r3  # noqa: E402
from iracs.s4_preflight import completeness_blockers  # noqa: E402
from iracs.seqdecision_protocol import canonical_json_bytes  # noqa: E402

IR = r3.IR
EVIDENCE = IR / "research/IR011-S4-readiness/repair-001/assertion-evidence.json"


def merged_status(records: list[dict]) -> dict[str, str]:
    seen: dict[str, set[str]] = {}
    for record in records:
        for test, status in record["tests"].items():
            seen.setdefault(test, set()).add(status)
    out = {}
    for test, statuses in seen.items():
        out[test] = "FAIL" if statuses & {"FAIL", "ERROR"} else ("PASS" if "PASS" in statuses else "SKIP")
    return out


def ref_status(ref: str, status: dict[str, str], setup_errors: set[str]) -> str:
    """A matrix test ref is file::method or file::Class::method. Every recorded instance must be PASS."""
    parts = ref.split("::")
    file, method = parts[0], parts[-1]
    cls = parts[1] if len(parts) == 3 else None
    if file in setup_errors:
        return "FAIL"
    hits = [s for key, s in status.items()
            if key.split("::")[0] == file and key.split("::")[-1] == method and (cls is None or key.split("::")[1] == cls)]
    if not hits:
        return "NOT_RUN"
    if "FAIL" in hits:
        return "FAIL"
    return "PASS" if "PASS" in hits else "SKIP"


def check_class_test(ref: str) -> bool:
    file, cls, method = ref.split("::")
    path = IR / "tests" / file
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    start = re.search(rf"^class\s+{re.escape(cls)}\b", text, flags=re.M)
    if not start:
        return False
    nxt = re.search(r"^class\s+", text[start.end():], flags=re.M)
    body = text[start.end(): start.end() + nxt.start()] if nxt else text[start.end():]
    return bool(re.search(rf"^\s+def\s+{re.escape(method)}\b", body, flags=re.M))


def annotate(entries: list[dict], status: dict[str, str], setup_errors: set[str], errors: list[str], unit: str) -> list[dict]:
    out = []
    for entry in entries:
        if not check_class_test(entry["test"]):
            errors.append(f"{unit}: assertion test not found: {entry['test']}")
        out.append({**entry, "recorded": ref_status(entry["test"], status, setup_errors)})
    return out


def generate(records: list[dict]) -> dict:
    base = r3.generate()
    evidence_raw = EVIDENCE.read_bytes()
    evidence = json.loads(evidence_raw)
    status = merged_status(records)
    setup_errors = {k.split("::")[0] for r in records for k, v in r["tests"].items() if k.endswith("::SETUP")}
    errors: list[str] = []
    units = []
    for unit in base["units"]:
        name = unit["unit"]
        if name in evidence["split_deferrals"]:
            split = evidence["split_deferrals"][name]
            now = split["s4_now"]
            direct = annotate(now["direct"], status, setup_errors, errors, name)
            errors.extend(f"{name}: code reference not found: {c}" for c in now["code"] if not r3.check_code_ref(c))
            for path in now.get("real_artifact_evidence", []):
                if not (IR / path).is_file():
                    errors.append(f"{name}: real artifact evidence missing: {path}")
            passed = bool(direct) and all(d["recorded"] == "PASS" for d in direct)
            row = copy.deepcopy(unit)
            row.update({"unit": f"{name}#S4-NOW", "split_from": name, "phase": "S4_PRE_SCORING", "obligation": now["obligation"],
                        "s2_final_disposition": unit["s2_final_disposition"], "resolution_class": "SPLIT_S4_NOW",
                        "code_refs": now["code"], "test_refs": [d["test"] for d in direct], "assertion_evidence": {"direct": direct},
                        "real_artifact_evidence": [{"path": p, "sha256": hashlib.sha256((IR / p).read_bytes()).hexdigest()}
                                                   for p in now.get("real_artifact_evidence", []) if (IR / p).is_file()],
                        "remaining_gap": "" if passed else "cited tests did not all pass"})
            row["requires"] = {**unit["requires"], "production_code_mapping": True, "test_mapping": True,
                               "independent_inference_verification": False, "future_confirmation_stage_evidence": False}
            row["state"] = {"code_and_test_mapped": passed, "independent_inference_verified": False, "needs_reverification": False,
                            "deferred_not_verified": False}
            later = copy.deepcopy(unit)
            later.update({"unit": f"{name}#LATER", "split_from": name, "phase": split["later"]["stage"], "obligation": split["later"]["obligation"],
                          "resolution_class": "SPLIT_LATER_DEFERRED", "code_refs": [], "test_refs": [],
                          "remaining_gap": "registered later-stage obligation; not verified and not counted"})
            later["state"] = {**unit["state"], "deferred_not_verified": True, "code_and_test_mapped": False}
            units += [row, later]
            continue
        row = copy.deepcopy(unit)
        recorded = {t: ref_status(t, status, setup_errors) for t in row["test_refs"]}
        row["test_refs_recorded"] = recorded
        all_passed = all(s == "PASS" for s in recorded.values())
        if name in evidence["affected_units"]:
            item = evidence["affected_units"][name]
            direct = annotate(item["direct"], status, setup_errors, errors, name)
            independent = annotate(item.get("independent", []), status, setup_errors, errors, name)
            row["assertion_evidence"] = {"clause": item["clause"], "direct": direct, "independent": independent}
            if item.get("limitation"):
                row["assertion_evidence"]["limitation"] = item["limitation"]
            row["test_refs"] = list(dict.fromkeys(row["test_refs"] + [d["test"] for d in direct]))
            all_passed = all_passed and bool(direct) and all(d["recorded"] == "PASS" for d in direct)
            independent_ok = bool(independent) and all(d["recorded"] == "PASS" for d in independent)
            row["independent_implementation_test"] = "YES" if independent_ok else "NO"
            row["state"]["independent_inference_verified"] = independent_ok
            row["independent_basis"] = "NAMED_PASSED_INDEPENDENT_ASSERTIONS" if independent_ok else "NONE"
        elif row["state"]["independent_inference_verified"]:
            row["independent_basis"] = "CARRIED_FROM_REVISION_3 (S2 probe or verifier-stage tag, or reviewed resolution)"
        if not row["state"]["deferred_not_verified"] and row["requires"]["production_code_mapping"]:
            row["state"]["code_and_test_mapped"] = row["state"]["code_and_test_mapped"] and all_passed
            if not all_passed:
                row["remaining_gap"] = "cited tests not all recorded PASS: " + ", ".join(t for t, s in recorded.items() if s != "PASS")
        units.append(row)
    if errors:
        raise SystemExit("assertion evidence errors:\n" + "\n".join(errors))
    totals = Counter()
    for u in units:
        s, r = u["state"], u["requires"]
        totals["rows"] += 1
        totals["deferred_later_stage_rows"] += s["deferred_not_verified"]
        totals["require_code_and_test_mapping"] += r["production_code_mapping"] and not s["deferred_not_verified"]
        totals["code_and_test_mapped_with_passed_tests"] += r["production_code_mapping"] and not s["deferred_not_verified"] and s["code_and_test_mapped"]
        totals["require_independent_inference_verification"] += r["independent_inference_verification"] and not s["deferred_not_verified"]
        totals["independent_inference_verified"] += (r["independent_inference_verification"] and not s["deferred_not_verified"]
                                                     and s["independent_inference_verified"])
        totals["independent_by_named_passed_assertions"] += u.get("independent_basis") == "NAMED_PASSED_INDEPENDENT_ASSERTIONS"
        totals["independent_carried_from_revision_3"] += str(u.get("independent_basis", "")).startswith("CARRIED")
        totals["split_s4_now_rows"] += u.get("resolution_class") == "SPLIT_S4_NOW"
        totals["split_later_rows"] += u.get("resolution_class") == "SPLIT_LATER_DEFERRED"
    coverage = dict(totals)
    coverage["distinct_registered_units"] = len({u.get("split_from", u["unit"]) for u in units})
    coverage["traceability_100_percent_established"] = totals["code_and_test_mapped_with_passed_tests"] == totals["require_code_and_test_mapping"]
    coverage["independent_inference_100_percent_established"] = (totals["independent_inference_verified"]
                                                                  == totals["require_independent_inference_verification"])
    blockers = completeness_blockers({"units": units, "unmarked_amended_text_requiring_markers_or_owner_decision": []})
    coverage["s4_completeness_rule_blockers"] = len(blockers)
    coverage["s4_completeness_rule_satisfied"] = not blockers
    return {
        "schema": "IRACS-IR011-A001-TRACEABILITY-MATRIX-4", "revision": 4, "base_revision_3_schema": base["schema"],
        "protocol_core_hash": base["protocol_core_hash"], "amendment_id": base["amendment_id"],
        "amendment_registration_record_sha256": base["amendment_registration_record_sha256"],
        "unit_resolutions_sha256": base["unit_resolutions_sha256"], "assertion_evidence_sha256": hashlib.sha256(evidence_raw).hexdigest(),
        "test_records": [{"platform": r["platform"], "head": r["head"], "implementation_paths_modified_since_head": r["implementation_paths_modified_since_head"],
                          "totals": r["totals"], "sha256": r["_sha256"]} for r in records],
        "generation": ("Revision 3 base; a cited test counts only when recorded PASS; affected units resolve through named passed assertions; "
                       "six mixed deferrals split into S4-NOW and LATER rows. LATER rows are never counted as verified."),
        "units": units, "completeness_blockers": blockers, "coverage": coverage,
        "not_claimed": ["deferred obligations as completed verification", "any scientific result", "authorization of S4",
                        "independent re-implementation of P0-P4 (standing VT-5a limitation)"]}


def main() -> None:
    out = Path(sys.argv[1])
    records = []
    for path in sys.argv[2:]:
        raw = Path(path).read_bytes()
        records.append({**json.loads(raw), "_sha256": hashlib.sha256(raw).hexdigest()})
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
