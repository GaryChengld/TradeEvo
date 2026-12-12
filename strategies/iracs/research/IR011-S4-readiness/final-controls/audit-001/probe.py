"""Outcome-free Final Execution Controls audit checks. All run directories are invented."""
import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

AUDIT = Path(__file__).resolve().parent
FC = AUDIT.parent
IR = AUDIT.parents[3]
sys.path.insert(0, str(IR / "src/python"))
from iracs import s4_launcher as L, s4_trust as T


def load(path):
    return json.loads(path.read_bytes())


def digest(data):
    return sha256(data).hexdigest()


def main():
    final = FC / "final"
    matrix_path = final / "amended-core-traceability-matrix-r5.json"
    preflight_path = final / "locked-preflight-production.json"
    draft_path = final / "draft-scoring-receipt-v7-unauthorized.json"
    matrix, preflight, draft = (load(p) for p in (matrix_path, preflight_path, draft_path))
    bindings = draft["bindings"]
    assert draft["authorization"] is None and draft["grants"] == []
    assert draft["receipt_identity_sha256"] == L.receipt_identity(draft)
    assert not L.SCORING_EXECUTION_ENABLED
    for key, path in {
        "traceability_matrix_sha256": matrix_path, "preflight_sha256": preflight_path,
        "scoring_manifest_sha256": final / "scoring-artifact-manifest-final-controls-unauthorized.json",
        "execution_roots_sha256": IR / L.REPO_PATHS["production_roots"],
    }.items():
        assert digest(path.read_bytes()) == bindings[key], key
    assert digest(L.canonical(draft["field_scope"])) == bindings["field_scope_sha256"] == L.FIELD_SCOPE_SHA256
    paths = list((FC / "test-records").glob("*/record-*.json"))
    assert {digest(p.read_bytes()) for p in paths} == {e["sha256"] for e in matrix["test_records"]}
    print("RECORD HEADS:", sorted(Counter((load(p)["head"][:8], load(p)["platform"]) for p in paths).items()))
    for group in ("win32", "linux"):
        totals = sum((Counter(load(p)["tests"].values()) for p in paths if p.parent.name == group), Counter())
        print("RECORDED", group, dict(totals))
    required = [u for u in matrix["units"] if u["requires"]["independent_inference_verification"] and not u["state"]["deferred_not_verified"]]
    n = sum(u.get("independent_basis", "").startswith("NAMED") for u in required)
    extras = [u["unit"] for u in matrix["units"] if u not in required and u.get("independent_basis", "").startswith("NAMED")]
    assert (len(required), n, len(extras)) == (77, 11, 3)
    assert T.validate_matrix(matrix_path.read_bytes(), ir=IR, pins=L.PRODUCTION_PINS)["mapped"] == 179
    print("MATRIX: actual r5 passes. 77 required = 11 named + 66 carried; extra named:", sorted(extras))

    # Keep genuine evidence everywhere else. Check whether omission lowers its own denominator.
    matrix["units"] = [u for u in matrix["units"] if u["unit"] != "VT-4#S4-NOW"]
    matrix["coverage"]["rows"] -= 1
    for k in ("require_code_and_test_mapping", "code_and_test_mapped_with_passed_tests"):
        matrix["coverage"][k] -= 1
    assert T.validate_matrix(L.canonical(matrix), ir=IR, pins=L.PRODUCTION_PINS)["mapped"] == 178
    print("MATRIX NEGATIVE: omission of current VT-4 row with reduced counts is accepted.")

    opts = dict(trusted_public=bindings, environment_sha256=bindings["execution_environment_sha256"],
                package_sha256=bindings["execution_package_sha256"])
    assert T.validate_preflight(preflight_path.read_bytes(), **opts)["denied_probe_accesses"] == 60
    preflight["bindings"]["execution_roots_sha256"] = "0" * 64
    assert T.validate_preflight(L.canonical(preflight), **opts)["denied_probe_accesses"] == 60
    print("PREFLIGHT NEGATIVE: altered fixed-roots identity is accepted.")
    try:
        L.authenticate_receipt("PRODUCTION", draft, bindings, draft["run_id"])
    except L.ReceiptError as exc:
        assert str(exc) == "receipt is not authorized"
    else:
        raise AssertionError("unauthorized draft accepted")
    print("V7: exact metadata bindings and canonical receipt identity checked; unauthorized draft refused.")

    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        runs = root / "runs"
        work = root / "work"
        run = "S4-RUN-096"
        L.reserve_run(runs, run)
        (work / run).mkdir(parents=True)
        (runs / run).mkdir()
        # Model interruption after final directory rename and before seal publication.
        assert L.run_state(runs, run) == "INCOMPLETE_NO_COMPLETION_MARKER"
        try:
            L.recover_interrupted(L.Roots(root, root, runs, work=work), run)
        except L.LaunchError as exc:
            assert "INCOMPLETE_NO_COMPLETION_MARKER" in str(exc)
        else:
            raise AssertionError("unexpected recovery")
    print("RECOVERY NEGATIVE: post-rename pre-seal interruption is incomplete and not recoverable by the provided helper.")

    # Invented metadata only, no launcher or evaluator run.
    run = "S4-RUN-097"
    mode = "DECOY"
    trusted = dict(bindings, _calendar=["2099-01-01"])
    receipt = dict(schema=L.RECEIPT_SCHEMA, status="AUTHORIZED", run_id=run,
                   **{"class": L.RECEIPT_CLASS[mode]}, bindings=bindings)
    receipt["receipt_identity_sha256"] = identity = L.receipt_identity(receipt)
    ctx = L._mint(mode, run, identity, trusted)
    payload = dict(run_id=run, launch_mode=mode, schema=L.RESULT_SCHEMA, data_tier=L.DATA_TIER[mode],
                   scoring_receipt_identity_sha256=identity, receipt_bindings=bindings,
                   sealed_decision_reuse=dict(decisions_equal_sealed=True, records=trusted["decision_record_count"], dates=1))
    files = {"result.json": L.canonical(payload), "receipt.json": L.canonical(receipt),
             "launch-manifest.json": L.canonical(L.launch_manifest(ctx, trusted, receipt, "NONE")),
             "verifier-inputs.json": b"{}", "verifier-outcomes.json": b"{}"}
    files["verification-report.json"] = L.canonical(dict(
        exit_code=0, verifier_sha256=trusted["verifier_sha256"], profile=L.VERIFIER_PROFILE[mode],
        run_id=run, receipt_identity_sha256=identity, outcomes_sha256=digest(files["verifier-outcomes.json"]),
        inputs_sha256=digest(files["verifier-inputs.json"]), report=dict(status="PASS",
            result_sha256=digest(files["result.json"]), checks_not_performed=L.STANDING_VERIFIER_LIMITATIONS)))
    seal = dict(schema="IRACS-IR011-S4-RUN-COMPLETION-SEAL-2", run_id=run, mode=mode,
                confinement="LOCKED", verification_status="PASS", protected_files=[],
                receipt_identity_sha256="0" * 64, bindings_sha256="0" * 64, implementation_commit="0" * 40,
                files={name: digest(raw) for name, raw in files.items()}, result_sha256=digest(files["result.json"]),
                verification_report_sha256=digest(files["verification-report.json"]),
                **{k: trusted[k] for k in ("verifier_sha256", "scoring_manifest_sha256",
                                           "execution_package_sha256", "execution_environment_sha256")})
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / run
        path.mkdir()
        for name, raw in files.items():
            (path / name).write_bytes(raw)
        (path / "COMPLETION-SEAL.json").write_bytes(L.canonical(dict(seal, seal_identity_sha256=digest(L.canonical(seal)))))
        assert L.verify_completed_run(path, trusted=trusted, run_id=run, mode=mode, confinement="NONE")["confinement"] == "LOCKED"
    print("SEAL NEGATIVE: exact invented file set accepted with unbound seal fields, incomplete receipt and no verifier check counters.")


if __name__ == "__main__":
    main()

