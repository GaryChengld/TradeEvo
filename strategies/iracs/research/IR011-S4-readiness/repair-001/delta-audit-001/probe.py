"""Outcome-free metadata checks and invented-only Repair 001 audit probes."""
import json
import sys
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
REPAIR = HERE.parent
IR = HERE.parents[3]
sys.path[:0] = [str(IR / "src/python"), str(IR / "tests")]
from iracs import s4_launcher as launcher
from iracs import s4_outcome_adapter as adapter
from iracs.seqdecision_evaluation import _conditional_draw_value
from iracs.seqdecision_resampler import order_statistic_rank
import s4_decoy_fixtures as decoys


def sha(data):
    return sha256(data).hexdigest()


def canon(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode()


def read(path):
    return json.loads(path.read_bytes())


def main():
    final = REPAIR / "final"
    matrix_file = final / "amended-core-traceability-matrix.json"
    draft_file = final / "draft-scoring-receipt-v6-unauthorized.json"
    manifest_file = final / "scoring-artifact-manifest-repair-001-unauthorized.json"
    dry_file = final / "dry-launch-preflight-production.json"
    stage_file = final / "stage-b-preflight-run-002.json"
    matrix, draft, manifest, dry, stage = map(read, (matrix_file, draft_file, manifest_file, dry_file, stage_file))
    bindings = draft["bindings"]
    assert draft["receipt_identity_sha256"] == sha(canon({k: v for k, v in draft.items() if k != "receipt_identity_sha256"}))
    assert draft["status"] == "DRAFT_UNAUTHORIZED" and draft["authorization"] is None and draft["grants"] == []
    assert set(bindings) == set(launcher.BINDING_KEYS)
    assert all(bindings[k] == v for k, v in launcher.PRODUCTION_PINS.items())
    assert {
        k for k in bindings if bindings[k] != dry["trusted_expectations"][k]
    } == {"traceability_matrix_sha256", "preflight_sha256"}
    for k, path in {"traceability_matrix_sha256": matrix_file, "preflight_sha256": dry_file, "scoring_manifest_sha256": manifest_file}.items():
        assert bindings[k] == sha(path.read_bytes())
    assert draft["field_scope"] == launcher.FIELD_SCOPE == manifest["outcome_inputs"]["field_scope_requested"]
    try:
        launcher.authenticate_receipt("PRODUCTION", draft, bindings, draft["run_id"])
    except launcher.ReceiptError as exc:
        assert str(exc) == "receipt is not authorized"
    else:
        raise AssertionError("draft accepted")
    assert dry["value_files_read"] == stage["boundary"]["outcome_value_files_opened_by_this_preflight"] == 0
    assert len(stage["checks"]) == 11 and all(x["pass"] for x in stage["checks"].values())
    census = read(IR / launcher.REPO_PATHS["census_manifest"])
    value_entries = launcher.value_inventory(census, tuple(census["calendar"]))
    assert manifest["outcome_inputs"]["files"] == value_entries and len(value_entries) == 148
    assert sha(canon(value_entries)) == bindings["value_inventory_sha256"]
    assert sha((IR / launcher.REPO_PATHS["guard_projection"]).read_bytes()) == bindings["guard_projection_sha256"]
    assert sha((REPAIR / "assertion-evidence.json").read_bytes()) == matrix["assertion_evidence_sha256"]
    windows = sorted((REPAIR / "test-records/win32").glob("record-*.json"))
    linux = REPAIR / "test-records/test-record-linux-001.json"
    assert {sha(p.read_bytes()) for p in [*windows, linux]} == {r["sha256"] for r in matrix["test_records"]}
    status = {}
    for p in [*windows, linux]:
        record = read(p)
        assert record["head"] == bindings["implementation_commit"]
        assert all(Counter(record["tests"].values())[k] == n for k, n in record["totals"].items())
        for t, s in record["tests"].items():
            status.setdefault(t, set()).add(s)
    def passed(ref):
        parts = ref.split("::")
        found = [v for t, v in status.items()
                 if t.split("::")[0] == parts[0] and t.split("::")[-1] == parts[-1]
                 and (len(parts) == 2 or t.split("::")[1] == parts[1])]
        return bool(found) and any("PASS" in s for s in found) and not any(s & {"FAIL", "ERROR"} for s in found)
    units = matrix["units"]
    required = [u for u in units if u["requires"]["independent_inference_verification"] and not u["state"]["deferred_not_verified"]]
    bases = Counter(u.get("independent_basis", "").split(" ")[0] for u in required)
    extra = sorted(u["unit"] for u in units if u.get("independent_basis", "").startswith("NAMED") and u not in required)
    assert bases == {"NAMED_PASSED_INDEPENDENT_ASSERTIONS": 11, "CARRIED_FROM_REVISION_3": 66}
    assert extra == ["CR-R", "SV-15", "VT-5a"]
    mapped = [u for u in units if u["requires"]["production_code_mapping"] and not u["state"]["deferred_not_verified"]]
    assert len(units) == 197 and len(mapped) == 179 and all(u["state"]["code_and_test_mapped"] for u in mapped)
    assert all(passed(t) for u in mapped for t in u["test_refs"])
    assert all(passed(a["test"]) for u in units for a in u.get("assertion_evidence", {}).get("independent", []))
    split = {u["split_from"] for u in units if u.get("split_from")}
    assert split == {"CR-T", "VT-3", "VT-4", "VT-5d", "CP-1", "CP-2"}
    assert all({u["resolution_class"] for u in units if u.get("split_from") == s} ==
               {"SPLIT_LATER_DEFERRED", "SPLIT_S4_NOW"} for s in split)
    assert sum(u["state"]["deferred_not_verified"] for u in units) == 12
    print("METADATA: draft v6 refused; matrix, preflight, manifest, inventory, projection and test-record hashes reproduced; Stage B 11/11 recorded.")
    print("MATRIX: 197 rows, 179/179 recorded mappings, 77 required = 11 named + 66 carried; three extra named units:", ", ".join(extra))
    print("RECORDS: Windows", dict(sum((Counter(read(p)["tests"].values()) for p in windows), Counter())),
          "Linux", dict(Counter(read(linux)["tests"].values())))
    print("SPLITS:", ", ".join(sorted(split)))

    # D2: repeated sampled positions count toward the same policy's entered denominator.
    assert _conditional_draw_value((1, 2, 3, 0), (0, 1, 1, 2, 3), (True, True, True, True)) == (Fraction(1, 2), Fraction(3, 4))
    assert _conditional_draw_value((1, 2, 3, 0), (0, 1, 1, 2, 3), (False, False, False, True)) == (None, None)
    rank = order_statistic_rank(1, 40)
    assert (rank, 10001 - rank) == (251, 9750)
    print("D2: independent expected-value check agrees for duplicate positions, UNKNOWN bounds, zero denominator and ranks.")

    # Same five-horizon producer format and valid state, different invented fifth-horizon magnitude.
    day = "2099-03-03"
    rows = decoys.value_rows(day)
    adapter.validate_value_rows(rows, day, decoys.CONTRACT)
    cell = next(r["horizons"]["UNTIL_1545"] for r in rows if r["horizons"]["UNTIL_1545"]["state"] == "COMPLETE")
    cell["observedMae"] = str(int(cell["mae"].split(".")[0]) + 100)
    try:
        adapter.validate_value_rows(rows, day, decoys.CONTRACT)
    except adapter.OutcomeContractError as exc:
        assert "observedMae equal to mae" in str(exc)
    else:
        raise AssertionError("fifth-horizon magnitude was not checked")
    print("A07: loader rejected a changed fifth-horizon magnitude with unchanged state; diagnostic isolation does not imply state-only inspection.")

    # A checksum that trusts its own directory cannot establish completeness independently.
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        result = b'{"invented":true}\n'
        (root / "result.json").write_bytes(result)
        body = {"files": {"result.json": sha(result)}, "verification_status": "PASS"}
        (root / "COMPLETION-SEAL.json").write_bytes(canon(dict(body, seal_identity_sha256=sha(canon(body)))))
        assert launcher.verify_completed_run(root) == dict(body, seal_identity_sha256=sha(canon(body)))
    print("A06: standalone completion check accepted a self-consistent invented directory with no receipt, verifier report, or run binding.")


if __name__ == "__main__":
    main()
