"""Regression of the Final Execution Controls closure audit probe (audit-001/probe.py): every counterexample it reproduced must now be REFUSED.

Outcome-free: invented run directories and metadata only; no value file is opened. Run from any directory:
    python audit-probe-regression.py
Each line printed is `REFUSED <counterexample>: <reason>`; the script exits non-zero (an AssertionError) if any counterexample is still accepted.
Recovery and the seal are exercised here on the platform running the script; the process-level recovery (killed launcher, live children) is in
tests/test_ir011_s4_closure.py on native ext4.
"""
import json
import os
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

CLOSURE = Path(__file__).resolve().parent
FC = CLOSURE.parent
AUDIT = FC / "audit-001"
IR = CLOSURE.parents[3]
sys.path.insert(0, str(IR / "src/python"))
from iracs import s4_launcher as L, s4_trust as T  # noqa: E402


def load(path):
    return json.loads(path.read_bytes())


def digest(data):
    return sha256(data).hexdigest()


def refused(label, call, exc=(T.TrustError, L.IntegrityFailure, L.LaunchError, L.ReceiptError)):
    try:
        call()
    except exc as error:
        print(f"REFUSED {label}: {str(error)[:150]}")
        return
    raise AssertionError(f"STILL ACCEPTED: {label}")


def main():
    reviewed = T.load_reviewed(IR, L.REVIEWED_EVIDENCE_PATH, L.REVIEWED_EVIDENCE_SHA256)
    # ---- FC-A1: the reviewed (r5) matrix of the audit, and its omission counterexample
    r5 = AUDIT.parent / "final" / "amended-core-traceability-matrix-r5.json"
    refused("the audited r5 matrix (revision 5, no reviewed inventory)",
            lambda: T.validate_matrix(r5.read_bytes(), ir=IR, pins=L.PRODUCTION_PINS, reviewed=reviewed, implementation_ok=lambda c: True))
    r6 = IR / L.REPO_PATHS["traceability_matrix"]
    if r6.is_file():
        matrix = load(r6)
        matrix["units"] = [u for u in matrix["units"] if u["unit"] != "VT-4#S4-NOW"]
        matrix["coverage"]["rows"] -= 1
        for key in ("require_code_and_test_mapping", "code_and_test_mapped_with_passed_tests"):
            matrix["coverage"][key] -= 1
        refused("omission of the current VT-4 row with reduced counters",
                lambda: T.validate_matrix(L.canonical(matrix), ir=IR, pins=L.PRODUCTION_PINS, reviewed=reviewed, implementation_ok=lambda c: True))
    else:
        print("NOTE the r6 matrix is not present in this tree; the omission counterexample is covered by test_removing_a_required_row_and_lowering_its_counters_is_refused")
    # ---- FC-A2: the audited preflight (no admission, no deployment block) and the altered fixed-roots identity
    old = AUDIT.parent / "final" / "locked-preflight-production.json"
    draft = load(AUDIT.parent / "final" / "draft-scoring-receipt-v7-unauthorized.json")
    opts = dict(trusted_public=draft["bindings"], environment_sha256=draft["bindings"]["execution_environment_sha256"],
                package_sha256=draft["bindings"]["execution_package_sha256"])
    refused("the audited preflight (no fixed-root admission or deployment block)", lambda: T.validate_preflight(old.read_bytes(), **opts))
    # the audit's own counterexample, isolated: the audited preflight completed with every field the closure requires (fixed-roots admission, a
    # deployment block, no failed probe) is accepted, and then changing ONLY the fixed-roots identity is refused
    completed = load(old)
    completed.update(admission="FIXED_ROOTS")
    completed["checks"]["environment"]["measured"] = dict(completed["checks"]["environment"].get("measured") or {}, admission="FIXED_ROOTS")
    completed["checks"]["confinement_probes"]["failed"] = 0
    completed["checks"]["deployment"] = {"passed": True, "operator_denied": True}
    assert T.validate_preflight(L.canonical(completed), **opts)["denied_probe_accesses"] == 60
    completed["bindings"]["execution_roots_sha256"] = "0" * 64
    refused("altered fixed-roots identity (only that field differs)", lambda: T.validate_preflight(L.canonical(completed), **opts))
    refused("the unauthorized v7 draft", lambda: L.authenticate_receipt("PRODUCTION", draft, draft["bindings"], draft["run_id"]))
    # ---- FC-A4: post-rename, pre-seal interruption
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        runs, work, run = root / "runs", root / "work", "S4-RUN-096"
        L.reserve_run(runs, run)
        L.release_live(run)                                          # the launcher died: its liveness lock is gone
        (work / run).mkdir(parents=True)
        (runs / run).mkdir()
        assert L.run_phase(runs, run) == "POST_RENAME_PRE_SEAL", L.run_phase(runs, run)
        if sys.platform == "win32":
            print("NOTE supervised recovery needs /proc; the post-rename pre-seal recovery is exercised on native ext4 in tests/test_ir011_s4_closure.py")
        else:
            out = L.recover_interrupted(L.Roots(root, root, runs, work=work), run)
            assert (out["phase_found"], out["phase_after"]) == ("POST_RENAME_PRE_SEAL", "FAILED"), out
            assert (runs / f"{run}.FAILED").is_dir() and (runs / f".reserved-{run}").exists()
            print("RECOVERED post-rename pre-seal interruption: reservation kept, evidence under .FAILED, work area removed, no retry")
    # ---- FC-A3: the invented seal with unbound fields, incomplete receipt and no verifier check counters
    bindings = draft["bindings"]
    run, mode = "S4-RUN-097", "DECOY"
    trusted = dict(bindings, _calendar=["2099-01-01"])
    receipt = dict(schema=L.RECEIPT_SCHEMA, status="AUTHORIZED", run_id=run, **{"class": L.RECEIPT_CLASS[mode]}, bindings=bindings)
    receipt["receipt_identity_sha256"] = identity = L.receipt_identity(receipt)
    ctx = L._mint(mode, run, identity, trusted)
    payload = dict(run_id=run, launch_mode=mode, schema=L.RESULT_SCHEMA, data_tier=L.DATA_TIER[mode], scoring_receipt_identity_sha256=identity,
                   receipt_bindings=bindings, sealed_decision_reuse=dict(decisions_equal_sealed=True, records=trusted["decision_record_count"], dates=1))
    files = {"result.json": L.canonical(payload), "receipt.json": L.canonical(receipt),
             "launch-manifest.json": L.canonical(L.launch_manifest(ctx, trusted, receipt, "NONE")),
             "verifier-inputs.json": b"{}", "verifier-outcomes.json": b"{}"}
    files["verification-report.json"] = L.canonical(dict(
        exit_code=0, verifier_sha256=trusted["verifier_sha256"], profile=L.VERIFIER_PROFILE[mode], run_id=run, receipt_identity_sha256=identity,
        outcomes_sha256=digest(files["verifier-outcomes.json"]), inputs_sha256=digest(files["verifier-inputs.json"]),
        report=dict(status="PASS", result_sha256=digest(files["result.json"]), checks_not_performed=L.STANDING_VERIFIER_LIMITATIONS)))
    seal = dict(schema="IRACS-IR011-S4-RUN-COMPLETION-SEAL-2", run_id=run, mode=mode, confinement="LOCKED", verification_status="PASS",
                protected_files=[], receipt_identity_sha256="0" * 64, bindings_sha256="0" * 64, implementation_commit="0" * 40,
                files={name: digest(raw) for name, raw in files.items()}, result_sha256=digest(files["result.json"]),
                verification_report_sha256=digest(files["verification-report.json"]),
                **{k: trusted[k] for k in ("verifier_sha256", "scoring_manifest_sha256", "execution_package_sha256", "execution_environment_sha256")})
    sealed = L.canonical(dict(seal, seal_identity_sha256=digest(L.canonical(seal))))
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / run
        path.mkdir()
        for name, raw in files.items():
            (path / name).write_bytes(raw)
        (path / "COMPLETION-SEAL.json").write_bytes(sealed)
        refused("the invented exact-file-set run (no completion evidence)",
                lambda: L.verify_completed_run(path, trusted=trusted, run_id=run, mode=mode, confinement="NONE", require_sealed_modes=False))
        refused("the invented exact-file-set run even when it names its own seal digest",
                lambda: L.verify_completed_run(path, trusted=trusted, run_id=run, mode=mode, confinement="NONE",
                                               expected_seal_sha256=json.loads(sealed)["seal_identity_sha256"], require_sealed_modes=False))
    print("ALL AUDIT COUNTEREXAMPLES REFUSED")


if __name__ == "__main__":
    main()
