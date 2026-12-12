"""IR011-S4 Final Execution Controls closure artifacts (closure audit FC-A1 to FC-A5). Outcome-free; scientific scoring stays unauthorized.

Runs on Linux (WSL2 Ubuntu, native ext4), from a clone checked out at the implementation commit, because the execution environment and the
package identity are measured, not declared. No value file is opened: every step is ``dry_launch``, which records 0 value reads and stops
before the first one, or hashes and lstat-reads outcome-free documents.

  manifest   the scoring artifact manifest: its outcome entries are exactly the sealed value inventory, in calendar order (no value opened)
  preflight  the locked production preflight: dry launch with the real environment and package measurements, the G1 lineage recomputation,
             and the confinement probes on invented decoys (the real policy builders of both roles). PASS or the tool stops.
  receipt    draft receipt v9 (UNAUTHORIZED) binding every launcher expectation, plus the launcher's refusal text. Never an authorized receipt:
             the owner's scoring record does not exist, and assembling an authorized receipt is a separate, later, owner-gated step.

Admission is explicit. When all four roots are the registered fixed roots and the process is the dedicated service account, the preflight is
FIXED_ROOTS admission evidence (it also needs IRACS_OPERATOR, the interactive account whose denial is recorded). The deployed checkout is
read-only to that account, so the output goes to the account's own registered home (create-only) and the owner copies it into the repository
at the registered preflight path. With any other roots it is a DIAGNOSTIC_OVERRIDE run: it shows that the code paths work but is never
admission evidence (the launcher refuses it) and is written to the closure deployment folder.

Order after the implementation commit:  manifest (done, pinned) -> preflight -> receipt draft. Amendment 001 (verification and traceability) requires
this production-path preflight before BOTH S4 and S5 authorization: it is the S4 admission evidence, not a later-stage item. The matrix does not
cite it (a matrix reference would change the launcher, hence the package, and so invalidate the preflight); the receipt binds both hashes.

Closeout AC-A2/A4: a FIXED_ROOTS report is published as admission evidence only after the launcher's own admission predicate
(``s4_trust.validate_preflight``: registered run, zero activity, operator denial, deployment identity) accepts the completed bytes. A report
that fails it is kept under a NOT-ADMISSION name, create-only, and the tool exits non-zero. The tool holds the shared operations lock throughout.

Usage: python s4_final_controls.py ROOT_RUN006 ROOT_VALUES ROOT_RUNS ROOT_WORK manifest|preflight|receipt
       python s4_final_controls.py ROOT_RUN006 ROOT_VALUES ROOT_RUNS ROOT_WORK emit-preflight SHA256   (service-authority transfer of the report)
  Non-fixed ``runs`` and ``work`` roots are created empty with mode 0700 if absent.
"""
from __future__ import annotations

import json
import os
import sys
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve()
IR = HERE.parents[1]
sys.path[:0] = [str(IR / "src/python"), str(IR / "tests")]
from iracs import s4_launcher as L  # noqa: E402
from iracs.s3_broker import canonical  # noqa: E402
from iracs.s3_receipts import ReceiptError, receipt_identity  # noqa: E402

CLOSURE = IR / "research/IR011-S4-readiness/final-controls/closure-001"
FINAL = CLOSURE / "final"
DEPLOYMENT = CLOSURE / "deployment"
RUN_ID = L.REGISTERED_RUN_ID
DRAFT_VERSION = "v9"
PREFLIGHT_NAME = "fixed-roots-preflight.json"
NOT_MEASURED = ("NOT_MEASURED", "NOT_APPLICABLE_UNLOCKED_DECOY", "", None)


def write_new(path: Path, data: bytes) -> str:
    """Create-only: an existing artifact is never overwritten (a new revision gets a new name)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "xb") as handle:
        handle.write(data)
    return sha256(data).hexdigest()


def service_home() -> Path:
    """The registered home of the dedicated service account: the only place that account may write a FIXED_ROOTS artifact."""
    return Path(L.production_spec()["service_account"]["home"])


def output_dir(fixed: bool, diagnostic: Path) -> Path:
    return service_home() if fixed else diagnostic


def roots_from(run006: str, values: str, runs: str, work: str) -> L.Roots:
    roots = L.Roots(run006=Path(run006), values=Path(values), runs=Path(runs), work=Path(work))
    if not L._is_fixed(roots):                      # a diagnostic override: private empty directories on the chosen filesystem
        for directory in (roots.runs, roots.work):
            Path(directory).mkdir(parents=True, exist_ok=True, mode=0o700)
            os.chmod(directory, 0o700)
    return roots


def manifest(roots: L.Roots) -> dict:
    census = json.loads((IR / L.REPO_PATHS["census_manifest"]).read_bytes())
    calendar = tuple(census["calendar"])
    entries = L.value_inventory(census, calendar)
    if sha256(canonical(entries)).hexdigest() != L.PRODUCTION_PINS["value_inventory_sha256"]:
        raise SystemExit("STOP: sealed value inventory differs from its pinned identity")
    body = {
        "schema": "IRACS-IR011-S4-SCORING-ARTIFACT-MANIFEST-3", "status": "INVENTORIED_UNAUTHORIZED_NO_SCORING_ACCESS", "authorization": None,
        "purpose": ("Exact identities S4 scoring would consume (Final Execution Controls). Built from the sealed census value inventory only; "
                    "no value file was opened. Inventory is not authorization."),
        "tier": "EXPLORATORY", "calendar_hash": L.PRODUCTION_PINS["calendar_hash"], "calendar_dates": len(calendar),
        "decision_inputs": {"source": "S3-C RUN-006 sealed outcome-free decisions (reused, never rerun)",
                            "inventory_sha256": L.PRODUCTION_PINS["run006_inventory_sha256"],
                            "decision_seal_sha256": L.PRODUCTION_PINS["census_decision_seal_sha256"],
                            "normalized_record_chain_sha256": L.PRODUCTION_PINS["normalized_record_chain_sha256"],
                            "authenticated_by": "s4_launcher.authenticate_decision_inputs (hash and length before parsing)"},
        "outcome_inputs": {"source": "IR010-001 value ledger records (the files inspected structurally under G1)",
                           "contract": L.PRODUCTION_PINS["value_contract"], "inventory_sha256": L.PRODUCTION_PINS["value_inventory_sha256"],
                           "value_access": "NOT_GRANTED", "field_scope_requested": L.FIELD_SCOPE, "field_scope_sha256": L.FIELD_SCOPE_SHA256,
                           "files": entries},
        "guard_projection_sha256": L.PRODUCTION_PINS["guard_projection_sha256"],
        "launcher": ("iracs.s4_launcher.launch (the only path that reads values; locked execution; "
                     "disabled: SCORING_EXECUTION_ENABLED = False)"),
        "publication": ("locked evaluator then locked read-only verifier in separate processes, exact mandatory file set, cross-checked "
                        "bindings, re-authenticated staged bytes, completion seal only after PASS"),
    }
    digest = write_new(IR / L.REPO_PATHS["scoring_manifest"], canonical(body))
    return {"scoring_manifest_sha256": digest, "entries": len(entries)}


def probes() -> dict:
    """The real policy builders of both roles on invented decoys (nothing historical)."""
    import s4_locked_fixtures as F
    base = F.fresh_dir("preflight-probes")
    try:
        parts = F.build_stage(base)
        results = {role: F.run_probe(role, parts)["results"] for role in ("evaluator", "verifier")}
    finally:
        F.remove_tree(base)
    denied = unexpected = failed = 0
    outcomes = {}
    for role, rows in results.items():
        outcomes[role] = {label: row["outcome"].split(":")[0] for label, row in sorted(rows.items())}
        for row in rows.values():                                       # an outcome is "ALLOWED" or "DENIED:<error>"
            denied += row["expected"] == "DENIED" and row["outcome"].startswith("DENIED")
            unexpected += row["expected"] == "DENIED" and row["outcome"] == "ALLOWED"
            failed += not row["pass"]
    return {"decoy_only": True, "denied": denied, "unexpected_allowed": unexpected, "failed": failed, "probes": outcomes,
            "passed": failed == 0 and unexpected == 0 and denied > 0}


def deployment_block(roots: L.Roots, fixed: bool, env: dict) -> dict:
    """FIXED_ROOTS: the measured deployment (already part of the environment identity) and the recorded denial of the named interactive
    operator. Diagnostic override: records that no deployment was admitted and why the fixed deployment is not (yet) present."""
    from iracs import s4_deploy
    spec = L.production_spec()
    if not fixed:
        try:
            s4_deploy.measure_deployment(spec)
            reason = "the registered deployment measures cleanly here, but these roots are not the registered ones"
        except s4_deploy.DeploymentError as exc:
            reason = f"registered deployment not admitted from this account: {exc}"
        return {"passed": False, "operator_denied": False, "admission": "NONE", "reason": reason}
    name = os.environ.get("IRACS_OPERATOR")
    if not name:
        raise SystemExit("STOP: set IRACS_OPERATOR to the interactive account whose denial is recorded")
    import pwd
    entry = pwd.getpwnam(name)
    denial = s4_deploy.denial_report(spec, entry.pw_uid, entry.pw_gid, name)
    operator_denied = denial["all_denied"] is True
    return {"passed": bool(env.get("admission") == "FIXED_ROOTS" and env.get("deployment") and operator_denied), "operator_denied": operator_denied,
            "admission": "FIXED_ROOTS", "denial": denial, "service_account": spec["service_account"]["name"]}


def preflight(roots: L.Roots) -> dict:
    if sys.platform != "linux":
        raise SystemExit("STOP: the locked preflight is produced on Linux ext4")
    with L._operation_lock("PRODUCTION", "preflight"):
        return _preflight(roots)


def admission_verdict(raw: bytes, trusted: dict) -> str | None:
    """None when the launcher's own admission predicate accepts the completed report bytes; otherwise the refusal text."""
    from iracs import s4_trust
    try:
        s4_trust.validate_preflight(raw, trusted_public=trusted, environment_sha256=trusted["execution_environment_sha256"],
                                    package_sha256=trusted["execution_package_sha256"], scoring_execution_enabled=L.SCORING_EXECUTION_ENABLED,
                                    registered_run_id=L.REGISTERED_RUN_ID, spec=L.production_spec(),
                                    implementation_ok=lambda commit: L._implementation_matches(commit, "PRODUCTION"))
    except s4_trust.TrustError as exc:
        return str(exc)
    return None


def _preflight(roots: L.Roots) -> dict:
    reads_before = L.value_reads()
    dry = L.dry_launch("PRODUCTION", None, RUN_ID, roots, locked=True)
    if dry["value_files_read"] or L.value_reads() != reads_before:
        raise SystemExit("STOP: a value file was read")
    trusted = L.derive_trusted("PRODUCTION", roots, locked=True, evidence="report")
    status = dry["evidence_status"]
    env = dry["environment"]
    package = trusted["execution_package_sha256"]
    fixed = L._is_fixed(roots)
    checks = {
        "trusted_expectations": {"passed": True, "keys": sorted(dry["trusted_expectations"])},
        "decision_inputs": {"passed": dry["decision_inputs"]["evaluator_decision_phase_equals_the_authenticated_seal"], **dry["decision_inputs"]},
        "value_manifest": {"passed": dry["value_manifest"]["bytes_read"] == 0 and dry["value_manifest"]["ordered_calendar"], **dry["value_manifest"]},
        "guard_projection": {"passed": bool(dry["guard_projection"]["statuses"]), **dry["guard_projection"]},
        "g1_lineage": {"passed": status["g1_lineage"]["status"] == "VALID", **status["g1_lineage"]},
        "environment": {"passed": env not in NOT_MEASURED and trusted["execution_environment_sha256"] not in NOT_MEASURED, "measured": env,
                        "identity_sha256": trusted["execution_environment_sha256"]},
        "package": {"passed": package not in NOT_MEASURED, "identity_sha256": package, "files": len(trusted["_package_files"])},
        "confinement_probes": probes(),
        "deployment": deployment_block(roots, fixed, env),
    }
    ok = all(block["passed"] for name, block in checks.items() if fixed or name != "deployment")
    report = {"schema": "IRACS-IR011-S4-LOCKED-PREFLIGHT-1", "status": "PASS" if ok else "FAIL", "mode": "PRODUCTION", "run_id_checked": RUN_ID,
              "admission": "FIXED_ROOTS" if fixed else "DIAGNOSTIC_OVERRIDE",
              "value_files_read": 0, "scoring_execution_enabled": L.SCORING_EXECUTION_ENABLED, "checks": checks,
              "bindings": L.public_trusted(trusted), "evidence_status_at_generation": status,
              "boundary": {"value_files_opened": 0, "value_file_metadata": "stat through the pinned root descriptor only",
                           "outcomes_classified": False, "bootstrap_run": False, "scoring_started": False, "census_rerun": False,
                           "roots": ("the registered fixed roots under the dedicated service account" if fixed else
                                     "DIAGNOSTIC OVERRIDE: roots named by the operator; not admission evidence, refused by the launcher"),
                           "note": "the matrix does not cite this preflight (circular: the package would change); the receipt binds both hashes"}}
    if not ok:
        raise SystemExit("STOP: the locked preflight did not pass: " + json.dumps({k: v["passed"] for k, v in checks.items()}))
    body = json.dumps(report, sort_keys=True, indent=1).encode() + b"\n"
    if fixed:
        refusal = admission_verdict(body, trusted)
        if refusal is not None:                                   # a report that would be refused as admission evidence is never published as such
            kept = write_new(service_home() / f"fixed-roots-preflight-NOT-ADMISSION-{sha256(body).hexdigest()[:16]}.json", body)
            raise SystemExit(f"STOP: the completed report is not admission evidence ({refusal}); kept as NOT-ADMISSION (sha256 {kept}); nothing published")
    target = service_home() / PREFLIGHT_NAME if fixed else DEPLOYMENT / "diagnostic-preflight-override.json"
    digest = write_new(target, body)
    return {"admission": report["admission"], "written": str(target), "copy_to_repository_path": L.REPO_PATHS["preflight"] if fixed else None,
            "preflight_sha256": digest, "denied_probe_accesses": checks["confinement_probes"]["denied"],
            "environment_sha256": trusted["execution_environment_sha256"], "package_sha256": package}


def receipt(roots: L.Roots) -> dict:
    with L._operation_lock("PRODUCTION", "draft receipt"):
        return _receipt(roots)


def _receipt(roots: L.Roots) -> dict:
    """The draft receipt, never an authorized one: status DRAFT_UNAUTHORIZED, authorization null, no grants. Both receipt gates must refuse it
    (the launcher's own check and the scoring-class validator), which this builder proves before writing anything."""
    from iracs.s4_receipts import require_scoring_authority
    trusted = L.derive_trusted("PRODUCTION", roots, locked=True, evidence="report")
    draft = {"schema": L.RECEIPT_SCHEMA, "class": L.RECEIPT_CLASS["PRODUCTION"], "status": "DRAFT_UNAUTHORIZED", "run_id": RUN_ID,
             "authorization": None, "grants": [], "field_scope": L.FIELD_SCOPE, "bindings": L.public_trusted(trusted),
             "requires": ["an owner scoring authorization record at the launcher's fixed path, whose SHA-256 the receipt binds, naming this run, "
                          "the field scope and every binding (the owner's separate decision; it does not exist)",
                          "status AUTHORIZED, authorization {authorized, PROJECT_OWNER, EXPLICIT_OWNER_WRITTEN_APPROVAL, record hash}, assembled "
                          "only after that record exists and is committed",
                          f"grants {list(L.GRANTS)}",
                          "the FIXED_ROOTS preflight, the matrix and the deployed checkout at the commit that carries them"],
             "purpose": (f"UNAUTHORIZED draft {DRAFT_VERSION}. Scientific scoring is not authorized; no outcome value may be read. "
                         "The activated implementation refuses this draft at both receipt gates.")}
    draft["receipt_identity_sha256"] = receipt_identity(draft)
    refusals = {}
    for gate, call in (("launcher", lambda: L.authenticate_receipt("PRODUCTION", draft, trusted, RUN_ID)),
                       ("scoring_class_validator", lambda: require_scoring_authority(
                           draft, trusted, run_id=RUN_ID, schema=L.RECEIPT_SCHEMA, grants=list(L.GRANTS), field_scope=L.FIELD_SCOPE,
                           binding_keys=L.BINDING_KEYS, implementation_ok=lambda commit: False))):
        try:
            call()
        except ReceiptError as exc:
            refusals[gate] = str(exc)
        else:
            raise SystemExit(f"STOP: the draft receipt was accepted by the {gate}")
    out = output_dir(L._is_fixed(roots), FINAL)
    digest = write_new(out / f"draft-scoring-receipt-{DRAFT_VERSION}-unauthorized.json", json.dumps(draft, sort_keys=True, indent=1).encode() + b"\n")
    write_new(out / f"draft-scoring-receipt-{DRAFT_VERSION}-refusals.txt",
              "".join(f"{gate} refused draft {DRAFT_VERSION}: {reason}\n" for gate, reason in refusals.items()).encode())
    absent = [k for k, v in draft["bindings"].items() if v == "ABSENT"]
    return {"draft_receipt_sha256": digest, "receipt_identity_sha256": draft["receipt_identity_sha256"], "refusals": refusals,
            "written_to": str(out), "absent_bindings": absent, "evidence_status": trusted["_evidence"]}


MAX_REPORT_BYTES = 4 << 20


def emit_preflight(expected_sha256: str) -> None:
    """Service-authority transfer (closeout AC-A4): stream the service-home report to standard output, after opening it WITHOUT following links
    and checking that it is a regular file with one name that this account owns and nobody else can write, and that its bytes have the digest the
    preflight printed. The owner's root script captures standard output; root never opens the service-writable path."""
    import re
    import stat
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise SystemExit("STOP: the expected digest is not a SHA-256")
    path = service_home() / PREFLIGHT_NAME
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0))
    except OSError as exc:
        raise SystemExit(f"STOP: the report cannot be opened: {exc.strerror or exc}")
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_nlink != 1 or info.st_mode & 0o022
                or info.st_size > MAX_REPORT_BYTES):
            raise SystemExit("STOP: the report is not a single-name regular file this account owns and only it can write")
        data = b""
        while len(data) <= MAX_REPORT_BYTES:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            data += chunk
    finally:
        os.close(fd)
    if sha256(data).hexdigest() != expected_sha256:
        raise SystemExit("STOP: the report bytes do not have the expected digest")
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    if len(sys.argv) == 7 and sys.argv[5] == "emit-preflight":
        emit_preflight(sys.argv[6])
        raise SystemExit(0)
    if len(sys.argv) != 6 or sys.argv[5] not in ("manifest", "preflight", "receipt"):
        raise SystemExit(__doc__)
    chosen = roots_from(*sys.argv[1:5])
    print(json.dumps({"manifest": manifest, "preflight": preflight, "receipt": receipt}[sys.argv[5]](chosen), indent=1, sort_keys=True))
