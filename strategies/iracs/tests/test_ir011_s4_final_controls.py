"""IR011-S4 Final Execution Controls: tests for the locked execution package, trusted-evidence validation, verified publication and the
outcome field scope (delta audit 001 A01, A03, A04, A05, A06, A07).

Invented data only. Nothing here reads a historical value file. Classes marked LINUX run the real Landlock and seccomp confinement on native
ext4 (WSL2); on any other platform they are skipped, and the matrix requires the Linux record.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import signal
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
IR = HERE.parent
sys.path[:0] = [str(IR / "src/python"), str(HERE)]

import s4_decoy_fixtures as D  # noqa: E402
import s4_locked_fixtures as F  # noqa: E402
from iracs import s4_fsafe, s4_launcher as L, s4_locked, s4_trust  # noqa: E402
from iracs.s3_broker import canonical  # noqa: E402
from iracs.s3_receipts import ReceiptError, receipt_identity  # noqa: E402
from iracs.s4_outcome_adapter import OutcomeContractError, split_day, validate_value_rows  # noqa: E402
from test_ir011_s4_repair001 import DecoyCase, tmpdir  # noqa: E402

LOCKED = F.locked_tests_available()
needs_linux = unittest.skipUnless(LOCKED, "LINUX: needs Linux x86-64, Landlock ABI 3 and a native ext4 test directory")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ===================================================================================================================== 1. OS confinement (LINUX)
@needs_linux
class FC1RoleSeparationAndPolicies(unittest.TestCase):
    """Delta audit A01/A04/A06: the evaluator and the read-only verifier run under different OS policies, and every access outside them is
    denied, on invented decoys, using the real policy builders of the real roles."""

    @classmethod
    def setUpClass(cls):
        cls.base = F.fresh_dir("fc1")
        cls.parts = F.build_stage(cls.base)
        cls.evaluator = F.run_probe("evaluator", cls.parts)["results"]
        cls.verifier = F.run_probe("verifier", cls.parts)["results"]

    @classmethod
    def tearDownClass(cls):
        F.remove_tree(cls.base)

    def assertAllExpected(self, results):
        failed = {k: v for k, v in results.items() if not v["pass"]}
        self.assertEqual(failed, {})

    def test_the_evaluator_policy_allows_only_its_staged_reads_and_its_own_output(self):
        self.assertAllExpected(self.evaluator)
        allowed = {k for k, v in self.evaluator.items() if v["outcome"] == "ALLOWED"}
        self.assertEqual(allowed, {"read_staged_code", "read_staged_run006", "read_staged_value", "read_protocol_doc", "create_out_file",
                                   "hardlink_inside_write_root_second_name"})

    def test_the_evaluator_cannot_reach_the_source_roots_other_runs_or_the_verifier_inputs(self):
        for label in ("source_value_root", "other_run", "sibling", "orders_work_order", "verify_in", "staging_result"):
            self.assertTrue(self.evaluator[f"read_denied_{label}"]["pass"], label)

    def test_the_evaluator_cannot_alter_staged_code_or_inputs_nor_remove_rename_or_link_its_output(self):
        for label in ("staged_code", "staged_values", "staged_run006", "stage_root", "runs_root", "outside"):
            self.assertTrue(self.evaluator[f"create_denied_{label}"]["pass"], label)
        for label in ("staged_code", "staged_value", "staged_run006"):
            self.assertTrue(self.evaluator[f"overwrite_denied_{label}"]["pass"], label)
        for action in ("unlink", "rename", "symlink"):
            self.assertTrue(self.evaluator[f"{action}_denied_parent_created_output"]["pass"], action)
        for label in ("staged_code_into_output", "staged_value_into_output", "staged_code_beside_itself"):
            self.assertTrue(self.evaluator[f"hardlink_denied_{label}"]["pass"], label)
        # a second name for its own output stays inside the create-only directory; the parent's exact output-set check rejects it
        self.assertEqual(self.evaluator["hardlink_inside_write_root_second_name"]["outcome"], "ALLOWED")
        self.assertTrue(self.evaluator["mkdir_denied_in_write_root"]["pass"])

    def test_the_verifier_policy_is_read_only_and_cannot_see_values_code_or_the_evaluator_output(self):
        self.assertAllExpected(self.verifier)
        allowed = {k for k, v in self.verifier.items() if v["outcome"] == "ALLOWED"}
        self.assertEqual(allowed, {"read_staged_run_file", "read_sealed_input", "read_protocol_doc"})
        for label in ("staged_values", "staged_run006", "production_source", "out_dir"):
            self.assertTrue(self.verifier[f"read_denied_{label}"]["pass"], label)
        for label in ("staging", "verify_in", "out", "outside"):
            self.assertTrue(self.verifier[f"create_denied_{label}"]["pass"], label)

    def test_both_roles_are_denied_every_socket_and_exec_and_any_read_outside_their_roots(self):
        for results in (self.evaluator, self.verifier):
            for label in ("create_inet_socket", "create_udp_socket", "create_unix_socket", "create_socketpair", "exec_another_program",
                          "read_outside_every_root"):
                self.assertTrue(results[label]["pass"], label)

    def test_the_two_roles_have_different_policies(self):
        evaluator = s4_locked.policy("evaluator", Path("/s"))
        verifier = s4_locked.policy("verifier", Path("/s"), staging=Path("/r/.staging-X"))
        self.assertTrue(evaluator["write_dirs"] and not verifier["write_dirs"])
        self.assertFalse(set(evaluator["read_dirs"]) & set(verifier["read_dirs"]))
        with self.assertRaises(ValueError):
            s4_locked.policy("verifier", Path("/s"))                 # a verifier policy cannot be built without naming what it reads
        with self.assertRaises(ValueError):
            s4_locked.policy("operator", Path("/s"))

    def test_replacing_a_staged_path_after_the_policy_binds_does_not_move_the_policy(self):
        base = F.fresh_dir("fc1-substitution")
        try:
            parts = F.build_stage(base)
            results = F.run_substitution_probe(parts)["results"]
            self.assertTrue(results["read_after_path_substitution"]["pass"], results["read_after_path_substitution"])
        finally:
            F.remove_tree(base)


# ===================================================================================================================== 2. safe path resolution (LINUX)
@needs_linux
class FC2SafePathResolution(unittest.TestCase):
    def setUp(self):
        self.base = F.fresh_dir("fc2")
        self.root = self.base / "root"
        (self.root / "a/b").mkdir(parents=True)
        (self.root / "a/b/f.txt").write_bytes(b"inside\n")
        self.outside = self.base / "outside"
        self.outside.mkdir()
        (self.outside / "f.txt").write_bytes(b"OUTSIDE\n")

    def tearDown(self):
        F.remove_tree(self.base)

    def test_a_contained_file_is_read_through_one_descriptor_with_its_length_checked(self):
        self.assertEqual(s4_fsafe.read_beneath(self.root, "a/b/f.txt", length=7), b"inside\n")
        with self.assertRaises(OSError):
            s4_fsafe.read_beneath(self.root, "a/b/f.txt", length=8)

    def test_a_symbolic_link_anywhere_on_the_path_is_refused_by_the_kernel_resolution(self):
        os.symlink(self.outside, self.root / "link")
        with self.assertRaises(OSError):
            s4_fsafe.read_beneath(self.root, "link/f.txt")
        (self.root / "a/b/f.txt").unlink()
        os.symlink(self.outside / "f.txt", self.root / "a/b/f.txt")
        with self.assertRaises(OSError):
            s4_fsafe.read_beneath(self.root, "a/b/f.txt")

    def test_dotdot_absolute_and_empty_components_are_refused(self):
        for rel in ("../outside/f.txt", "/etc/hostname", "a//b/f.txt", "a/./b/f.txt", ""):
            with self.assertRaises(OSError, msg=rel):
                s4_fsafe.read_beneath(self.root, rel)

    def test_a_directory_swapped_for_a_link_after_the_root_was_pinned_is_not_followed(self):
        with s4_fsafe.pinned_root(self.root) as root_fd:
            os.rename(self.root / "a", self.base / "a-moved")
            os.symlink(self.outside, self.root / "a")
            with self.assertRaises(OSError):
                s4_fsafe.open_beneath(root_fd, "a/f.txt")

    def test_the_launcher_reads_authenticated_files_only_through_this_resolution(self):
        os.symlink(self.outside, self.root / "link")
        with self.assertRaises(L.IntegrityFailure) as caught:
            L._read_authenticated(self.root, "link/f.txt")
        self.assertEqual(caught.exception.stage, "containment")
        self.assertEqual(L._read_authenticated(self.root, "a/b/f.txt", sha(b"inside\n"), 7), b"inside\n")
        with self.assertRaises(L.IntegrityFailure) as caught:
            L._read_authenticated(self.root, "a/b/f.txt", "0" * 64, 7)
        self.assertEqual(caught.exception.stage, "hash")

    def test_a_fixed_root_that_others_can_write_to_is_refused(self):
        os.chmod(self.root, 0o777)
        with self.assertRaises(PermissionError):
            s4_fsafe.check_private_root(self.root)
        os.chmod(self.root, 0o700)
        s4_fsafe.check_private_root(self.root)
        os.symlink(self.root, self.base / "rootlink")
        with self.assertRaises(OSError):
            s4_fsafe.check_private_root(self.base / "rootlink")


# ===================================================================================================================== 3. trusted evidence
HEAD_OK = lambda commit: commit == "a" * 40  # noqa: E731  (the implementation rule the launcher would apply)


def synthetic_matrix(tree: Path, *, fail_a_test=False, lose_linux=False, blocker=False, wrong_counts=False, unmapped_row=False):
    """A minimal valid revision 6 matrix, its reviewed inventory, assertion evidence and test records, under ``tree`` (an invented repository).
    Returns the matrix bytes, the pins and the reviewed inventory built from the GOOD matrix (a mutated matrix is checked against it)."""
    final = tree / "research/IR011-S4-readiness/final-controls/closure-001"
    (final / "test-records").mkdir(parents=True, exist_ok=True)
    evidence = canonical({"schema": "invented"})
    (final / "assertion-evidence.json").write_bytes(evidence)

    def record(platform, state):
        body = {"platform": platform, "head": "a" * 40, "implementation_paths_modified_since_head": False, "modules": ["t"],
                "seconds": 1.5, "totals": {"PASS": 2, "FAIL": 1 if state != "PASS" else 0, "ERROR": 0, "SKIP": 0},
                "tests": {"t.py::C::good": "PASS", "t.py::C::other": state}}
        raw = canonical(body)
        (final / "test-records" / f"record-{platform}.json").write_bytes(raw)
        return {"platform": platform, "sha256": sha(raw), "totals": body["totals"]}
    records = [record("win32", "PASS")]
    if not lose_linux:
        records.append(record("linux", "FAIL" if fail_a_test else "PASS"))

    def row(name, **state):
        base = {"deferred_not_verified": False, "code_and_test_mapped": True, "independent_inference_verified": True, "needs_reverification": False}
        base.update(state)
        return {"unit": name, "kind": "S2_UNIT", "clause_text_sha256": sha(name.encode()), "text_status": "UNCHANGED", "state": base,
                "requires": {"production_code_mapping": True, "independent_inference_verification": True, "real_artifact_structural_preflight": False},
                "independent_basis": "NAMED_PASSED_INDEPENDENT_ASSERTIONS",
                "test_refs": ["t.py::C::good"], "assertion_evidence": {"direct": [{"test": "t.py::C::good"}], "independent": [{"test": "t.py::C::other"}]}}
    units = [row("U1"), row("U2", code_and_test_mapped=not unmapped_row), {**row("U3", deferred_not_verified=True)}]
    coverage = {"rows": 3, "deferred_later_stage_rows": 1, "require_code_and_test_mapping": 2,
                "code_and_test_mapped_with_passed_tests": 2, "require_independent_inference_verification": 2, "independent_inference_verified": 2}
    if wrong_counts:
        coverage["code_and_test_mapped_with_passed_tests"] = 3
    pins = {"protocol_core_hash": "c" * 64, "registration_hash": "d" * 64}
    matrix = {"schema": s4_trust.MATRIX_SCHEMA, "revision": s4_trust.MATRIX_REVISION, "protocol_core_hash": pins["protocol_core_hash"],
              "amendment_registration_record_sha256": pins["registration_hash"], "assertion_evidence_sha256": sha(evidence),
              "units": units, "test_records": records, "coverage": coverage, "completeness_blockers": [{"unit": "U9"}] if blocker else []}
    reviewed = s4_trust.reviewed_from_matrix(
        matrix, accepted_matrix={"path": "unused.json", "sha256": "0" * 64},
        assertion_evidence={"path": "research/IR011-S4-readiness/final-controls/closure-001/assertion-evidence.json", "sha256": sha(evidence)},
        required_modules={"win32": ["t"], "linux": ["t"]})
    return canonical(matrix), pins, reviewed


class FC3TrustedEvidence(unittest.TestCase):
    """Delta audit A03: evidence is validated for completeness and PASS status, not merely hashed."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tree = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def validate(self, raw, pins, reviewed, ir=None, ok=HEAD_OK):
        return s4_trust.validate_matrix(raw, ir=ir or self.tree, pins=pins, reviewed=reviewed, implementation_ok=ok)

    def assertTrust(self, raw, pins, reviewed, **kw):
        with self.assertRaises(s4_trust.TrustError):
            self.validate(raw, pins, reviewed, **kw)

    def test_a_complete_matrix_with_passing_records_is_accepted(self):
        raw, pins, reviewed = synthetic_matrix(self.tree)
        summary = self.validate(raw, pins, reviewed)
        self.assertEqual((summary["rows"], summary["mapped"], summary["independent_verified"], summary["deferred_later_rows"]), (3, 2, 2, 1))

    def test_a_test_record_may_carry_its_wall_clock_seconds_but_an_identity_document_may_not_carry_a_float(self):
        raw, pins, reviewed = synthetic_matrix(self.tree)                        # the synthetic records hold "seconds": 1.5
        self.validate(raw, pins, reviewed)
        with self.assertRaises(s4_trust.TrustError):
            s4_trust._json(b'{"x": 1.5}', "identity document")
        with self.assertRaises(s4_trust.TrustError):
            s4_trust._json(b'{"seconds": NaN}', "test record", exact=False)
        self.assertEqual(s4_trust._json(b'{"seconds": 1.5}', "test record", exact=False), {"seconds": 1.5})

    def test_a_matrix_with_a_failed_recorded_test_a_blocker_or_a_wrong_count_is_refused(self):
        for kind in ({"fail_a_test": True}, {"blocker": True}, {"wrong_counts": True}, {"unmapped_row": True}, {"lose_linux": True}):
            with self.subTest(kind=kind):
                tree = self.tree / ("-".join(kind))
                raw, pins, reviewed = synthetic_matrix(tree, **kind)
                with self.assertRaises(s4_trust.TrustError):
                    self.validate(raw, pins, reviewed, ir=tree)

    def test_a_matrix_bound_to_another_protocol_or_to_other_assertion_evidence_is_refused(self):
        raw, pins, reviewed = synthetic_matrix(self.tree)
        self.assertTrust(raw, {**pins, "protocol_core_hash": "e" * 64}, reviewed)
        (self.tree / "research/IR011-S4-readiness/final-controls/closure-001/assertion-evidence.json").write_bytes(b"{}\n")
        self.assertTrust(raw, pins, reviewed)

    def test_a_matrix_whose_cited_test_has_no_recorded_pass_is_refused(self):
        raw, pins, reviewed = synthetic_matrix(self.tree)
        matrix = json.loads(raw)
        matrix["units"][0]["test_refs"] = ["t.py::C::never_run"]
        self.assertTrust(canonical(matrix), pins, reviewed)               # also differs from the reviewed cited tests
        reviewed_loose = s4_trust.reviewed_from_matrix(matrix, accepted_matrix=reviewed["carry_forward"], assertion_evidence=reviewed["assertion_evidence"],
                                                       required_modules={"win32": ["t"], "linux": ["t"]})
        self.assertTrust(canonical(matrix), pins, reviewed_loose)         # reviewed to cite it, but it has no recorded PASS

    def test_the_old_revision_is_not_accepted(self):
        raw, pins, reviewed = synthetic_matrix(self.tree)
        matrix = json.loads(raw)
        matrix.update(schema="IRACS-IR011-A001-TRACEABILITY-MATRIX-5", revision=5)
        self.assertTrust(canonical(matrix), pins, reviewed)

    def test_a_pinned_text_document_is_accepted_only_in_the_form_the_evidence_sealed(self):
        lf = b'{"a":1}\n{"b":2}\n'
        crlf = lf.replace(b"\n", b"\r\n")
        pin = sha(crlf)
        self.assertEqual(L.sealed_form(crlf, pin), crlf)                       # as sealed
        self.assertEqual(L.sealed_form(lf, pin), crlf)                         # a Linux checkout of the same text, deterministically restored
        self.assertIsNone(L.sealed_form(lf.replace(b"1", b"9"), pin))          # any content difference
        self.assertIsNone(L.sealed_form(b'{"a":1}\r\n{"b":2}\n', pin))         # mixed line endings are not reconciled
        self.assertIsNone(L.sealed_form(lf, sha(lf + b" ")))
        live = IR / L.REPO_PATHS["guard_projection"]
        self.assertIsNotNone(L.sealed_form(live.read_bytes(), L.PRODUCTION_PINS["guard_projection_sha256"]))

    # -- preflight
    def good_preflight(self):
        trusted = {k: f"{i:064x}" for i, k in enumerate(("protocol_core_hash", "registration_hash", "calendar_hash", "stream_registry_hash",
                                                           "census_decision_seal_sha256", "value_inventory_sha256", "guard_projection_sha256",
                                                           "g1_receipt_identity_sha256", "config_sha256", "verifier_sha256",
                                                           "reference_resampler_sha256", "execution_roots_sha256", "field_scope_sha256",
                                                           "run006_inventory_sha256", "normalized_record_chain_sha256", "scoring_manifest_sha256",
                                                           "value_contract", "amendment_id", "method_id"))}
        trusted["implementation_commit"] = "b" * 40
        steps = ("trusted_expectations", "decision_inputs", "value_manifest", "guard_projection", "g1_lineage", "confinement_probes",
                 "environment", "package", "deployment")
        spec = L.production_spec()
        account = spec["service_account"]
        measured = {"admission": "FIXED_ROOTS", "deployment": {"service_account": {k: account[k] for k in ("name", "uid", "gid")}}}
        env_id = s4_trust.environment_identity(measured)
        report = {"schema": s4_trust.PREFLIGHT_SCHEMA, "status": "PASS", "mode": "PRODUCTION", "value_files_read": 0,
                  "run_id_checked": L.REGISTERED_RUN_ID, "scoring_execution_enabled": L.SCORING_EXECUTION_ENABLED,
                  "boundary": {"value_files_opened": 0, "outcomes_classified": False, "scoring_started": False, "bootstrap_run": False,
                               "census_rerun": False},
                  "admission": "FIXED_ROOTS", "checks": {s: {"passed": True} for s in steps},
                  "bindings": {**trusted, "execution_environment_sha256": env_id, "execution_package_sha256": "f" * 64}}
        report["checks"]["confinement_probes"].update(decoy_only=True, unexpected_allowed=0, denied=40, failed=0)
        report["checks"]["environment"].update(measured=measured, identity_sha256=env_id)
        report["checks"]["package"]["identity_sha256"] = "f" * 64
        report["checks"]["deployment"].update(
            operator_denied=True, admission="FIXED_ROOTS", service_account=account["name"],
            denial={"operator_uid": 1000, "all_denied": True, "paths": [{"root": r, "denied": True} for r in s4_trust.PROTECTED_ROOTS]})
        return report, trusted

    def preflight_check(self, report, trusted, **over):
        env_id = s4_trust.environment_identity({"admission": "FIXED_ROOTS", "deployment": {"service_account": {
            k: L.production_spec()["service_account"][k] for k in ("name", "uid", "gid")}}})
        args = dict(trusted_public=trusted, environment_sha256=env_id, package_sha256="f" * 64,
                    scoring_execution_enabled=L.SCORING_EXECUTION_ENABLED, registered_run_id=L.REGISTERED_RUN_ID, spec=L.production_spec())
        args.update(over)
        return s4_trust.validate_preflight(canonical(report), **args)

    def test_a_passed_locked_preflight_bound_to_this_package_and_environment_is_accepted(self):
        report, trusted = self.good_preflight()
        self.assertEqual(self.preflight_check(report, trusted)["denied_probe_accesses"], 40)

    def test_a_document_bound_to_an_earlier_implementation_commit_is_accepted_only_when_the_launcher_says_the_paths_are_unchanged(self):
        report, trusted = self.good_preflight()
        trusted = {**trusted, "implementation_commit": "c" * 40}                  # HEAD moved on (a documents-only commit)
        with self.assertRaises(s4_trust.TrustError):
            self.preflight_check(report, trusted)                                 # no callback: equality is required
        with self.assertRaises(s4_trust.TrustError):
            self.preflight_check(report, trusted, implementation_ok=lambda commit: False)
        seen = []
        self.preflight_check(report, trusted, implementation_ok=lambda commit: seen.append(commit) or True)
        self.assertEqual(seen, ["b" * 40])                                        # the callback was asked about the document's commit
        record, owner_trusted = self.good_owner()
        owner_trusted = {**owner_trusted, "implementation_commit": "c" * 40}
        raw = self.owner_md(record)
        kw = dict(trusted=owner_trusted, run_id="S4-RUN-001", field_scope_sha256=L.FIELD_SCOPE_SHA256, grants=list(L.GRANTS))
        with self.assertRaises(s4_trust.TrustError):
            s4_trust.validate_owner_authorization(raw, **kw)
        with self.assertRaises(s4_trust.TrustError):
            s4_trust.validate_owner_authorization(raw, implementation_ok=lambda commit: False, **kw)
        s4_trust.validate_owner_authorization(raw, implementation_ok=lambda commit: True, **kw)
        stale = dict(record, execution_package_sha256="9" * 64)                    # the callback never excuses any other binding
        with self.assertRaises(s4_trust.TrustError):
            s4_trust.validate_owner_authorization(self.owner_md(stale), implementation_ok=lambda commit: True, **kw)

    def test_a_failed_incomplete_or_unbound_preflight_is_refused(self):
        def mutated(change):
            report, trusted = self.good_preflight()
            change(report)
            return report, trusted
        cases = {
            "status": lambda r: r.update(status="FAIL"),
            "value read": lambda r: r.update(value_files_read=1),
            "scoring flag differs from the validating implementation": lambda r: r.update(scoring_execution_enabled=not L.SCORING_EXECUTION_ENABLED),
            "scoring flag not a boolean": lambda r: r.update(scoring_execution_enabled=1),
            "value file opened": lambda r: r["boundary"].update(value_files_opened=1),
            "scoring started": lambda r: r["boundary"].update(scoring_started=True),
            "outcomes classified": lambda r: r["boundary"].update(outcomes_classified=True),
            "boundary missing": lambda r: r.pop("boundary"),
            "step failed": lambda r: r["checks"]["g1_lineage"].update(passed=False),
            "step missing": lambda r: r["checks"].pop("g1_lineage"),
            "probe allowed a denied access": lambda r: r["checks"]["confinement_probes"].update(unexpected_allowed=1),
            "probe not decoy": lambda r: r["checks"]["confinement_probes"].update(decoy_only=False),
            "no probes": lambda r: r["checks"]["confinement_probes"].update(denied=0),
            "diagnostic override admission": lambda r: r.update(admission="DIAGNOSTIC_OVERRIDE"),
            "deployment step missing": lambda r: r["checks"].pop("deployment"),
            "operator not denied": lambda r: r["checks"]["deployment"].update(operator_denied=False),
            "altered roots identity": lambda r: r["bindings"].update(execution_roots_sha256="0" * 64),
            "altered field scope": lambda r: r["bindings"].update(field_scope_sha256="0" * 64),
            "other package": lambda r: r["bindings"].update(execution_package_sha256="0" * 64),
            "other environment": lambda r: r["bindings"].update(execution_environment_sha256="0" * 64),
            "other commit": lambda r: r["bindings"].update(implementation_commit="0" * 40),
            "schema": lambda r: r.update(schema="IRACS-IR011-S4-DRY-LAUNCH-2"),
            # closeout AC-A2
            "another run": lambda r: r.update(run_id_checked="S4-RUN-999"),
            "run missing": lambda r: r.pop("run_id_checked"),
            "bootstrap run recorded": lambda r: r["boundary"].update(bootstrap_run=True),
            "census rerun recorded": lambda r: r["boundary"].update(census_rerun=True),
            "bootstrap flag missing": lambda r: r["boundary"].pop("bootstrap_run"),
            "operator denial not recorded": lambda r: r["checks"]["deployment"].pop("denial"),
            "operator denial incomplete": lambda r: r["checks"]["deployment"]["denial"]["paths"].pop(),
            "one root not denied": lambda r: r["checks"]["deployment"]["denial"]["paths"][0].update(denied=False),
            "denial summary false": lambda r: r["checks"]["deployment"]["denial"].update(all_denied=False),
            "operator is root": lambda r: r["checks"]["deployment"]["denial"].update(operator_uid=0),
            "operator is the service account": lambda r: r["checks"]["deployment"]["denial"].update(operator_uid=62411),
            "deployment admission not fixed": lambda r: r["checks"]["deployment"].update(admission="NONE"),
            "another service account": lambda r: r["checks"]["deployment"].update(service_account="gary"),
            "measured environment edited": lambda r: r["checks"]["environment"]["measured"].update(machine="arm64"),
            "environment identity edited": lambda r: r["checks"]["environment"].update(identity_sha256="0" * 64),
            "measured deployment names another account": lambda r: r["checks"]["environment"]["measured"]["deployment"]["service_account"].update(uid=1000),
            "package block differs": lambda r: r["checks"]["package"].update(identity_sha256="0" * 64),
        }
        for name, change in cases.items():
            report, trusted = mutated(change)
            with self.assertRaises(s4_trust.TrustError, msg=name):
                self.preflight_check(report, trusted)

    # -- G1 lineage (real retained artifacts, read only; outcome-free)
    def g1(self, ir=IR):
        census = json.loads((IR / L.REPO_PATHS["census_manifest"]).read_bytes())
        inventory = L.value_inventory(census, tuple(census["calendar"]))
        return s4_trust.validate_g1_lineage(ir, pins=L.PRODUCTION_PINS, inventory=inventory,
                                            paths={"g1_dir": "research/IR011-S4-readiness/g1-outcome-structural/r2",
                                                   "g1_result": "run-002/outcome-structural-result.json"})

    def copied_g1(self):
        dst = self.tree / "research/IR011-S4-readiness/g1-outcome-structural"
        shutil.copytree(IR / "research/IR011-S4-readiness/g1-outcome-structural", dst)
        return self.tree, dst / "r2"

    def test_the_retained_g1_lineage_validates_by_recomputation(self):
        summary = self.g1()
        self.assertEqual((summary["files_inspected"], summary["findings"]), (148, 0))
        self.assertEqual(summary["receipt_identity_sha256"], L.PRODUCTION_PINS["g1_receipt_identity_sha256"])

    def test_a_g1_result_with_findings_a_changed_manifest_or_other_evidence_is_refused(self):
        def edit(name, change):
            tree = self.tree / name.replace(" ", "-")
            dst = tree / "research/IR011-S4-readiness/g1-outcome-structural"
            shutil.copytree(IR / "research/IR011-S4-readiness/g1-outcome-structural", dst)
            change(dst / "r2")
            with self.assertRaises(s4_trust.TrustError, msg=name):
                self.g1(tree)

        def result_findings(r2):
            p = r2 / "run-002/outcome-structural-result.json"
            d = json.loads(p.read_bytes())
            d["inspection"]["findings"] = ["invented finding"]
            p.write_bytes(canonical(d))

        def result_other_receipt(r2):
            p = r2 / "run-002/outcome-structural-result.json"
            d = json.loads(p.read_bytes())
            d["receipt_identity_sha256"] = "0" * 64
            p.write_bytes(canonical(d))

        def manifest_changed(r2):
            p = r2 / "g1-outcome-manifest.json"
            d = json.loads(p.read_bytes())
            first = next(iter(d["inventory"]["values"]))
            d["inventory"]["values"][first]["sha256"] = "0" * 64
            p.write_bytes(canonical(d))

        def probe_failed(r2):
            p = r2 / "g1-isolation-probe-evidence.json"
            d = json.loads(p.read_bytes())
            d["all_expectations_met"] = False
            p.write_bytes(canonical(d))

        def inspection_check_false(r2):
            p = r2 / "run-002/outcome-structural-result.json"
            d = json.loads(p.read_bytes())
            key = next(iter(d["inspection"]["checks"]))
            d["inspection"]["checks"][key] = False
            p.write_bytes(canonical(d))

        for name, change in (("findings", result_findings), ("other receipt", result_other_receipt), ("manifest", manifest_changed),
                             ("probe", probe_failed), ("inspection check", inspection_check_false)):
            edit(name, change)

    # -- owner record
    def good_owner(self):
        trusted = {k: f"{i:064x}" for i, k in enumerate(("execution_package_sha256", "execution_environment_sha256", "traceability_matrix_sha256",
                                                           "preflight_sha256", "scoring_manifest_sha256", "guard_projection_sha256",
                                                           "g1_receipt_identity_sha256", "value_inventory_sha256", "verifier_sha256", "config_sha256",
                                                           "execution_roots_sha256", "reference_resampler_sha256", "protocol_core_hash",
                                                           "registration_hash", "calendar_hash", "stream_registry_hash", "census_decision_seal_sha256",
                                                           "run006_inventory_sha256"))}
        trusted["implementation_commit"] = "a" * 40
        record = {"schema": s4_trust.OWNER_RECORD_SCHEMA, "authority": "PROJECT_OWNER", "approval": "EXPLICIT_OWNER_WRITTEN_APPROVAL",
                  "run_id": "S4-RUN-001", "single_run": True, "grants": list(L.GRANTS), "field_scope_sha256": L.FIELD_SCOPE_SHA256, **trusted}
        return record, trusted

    @staticmethod
    def owner_md(record):
        return ("# Owner scoring authorization\n\n```json\n" + json.dumps(record, sort_keys=True) + "\n```\n").encode()

    def test_an_owner_record_naming_this_run_and_the_derived_bindings_is_accepted(self):
        record, trusted = self.good_owner()
        out = s4_trust.validate_owner_authorization(self.owner_md(record), trusted=trusted, run_id="S4-RUN-001",
                                                    field_scope_sha256=L.FIELD_SCOPE_SHA256, grants=list(L.GRANTS))
        self.assertEqual(out["run_id"], "S4-RUN-001")

    def test_an_owner_record_for_another_run_scope_authority_or_binding_is_refused(self):
        def check(change, run_id="S4-RUN-001"):
            record, trusted = self.good_owner()
            change(record)
            with self.assertRaises(s4_trust.TrustError):
                s4_trust.validate_owner_authorization(self.owner_md(record), trusted=trusted, run_id=run_id,
                                                      field_scope_sha256=L.FIELD_SCOPE_SHA256, grants=list(L.GRANTS))
        check(lambda r: None, run_id="S4-RUN-002")
        check(lambda r: r.update(authority="REVIEWER"))
        check(lambda r: r.update(single_run=False))
        check(lambda r: r.update(grants=["ALL"]))
        check(lambda r: r.update(field_scope_sha256="0" * 64))
        check(lambda r: r.update(execution_package_sha256="9" * 64))
        check(lambda r: r.update(preflight_sha256="9" * 64))
        check(lambda r: r.pop("verifier_sha256"))
        check(lambda r: r.pop("execution_roots_sha256"))                         # the roots binding is required (closure audit FC-A2)
        check(lambda r: r.update(execution_roots_sha256="9" * 64))
        with self.assertRaises(s4_trust.TrustError):
            s4_trust.parse_owner_authorization(b"no fenced object\n")
        record, _ = self.good_owner()
        with self.assertRaises(s4_trust.TrustError):
            s4_trust.parse_owner_authorization(self.owner_md(record) + self.owner_md(record))

    # -- the launcher's use of the validators
    def test_the_launcher_refuses_to_launch_while_any_evidence_item_is_absent_or_invalid(self):
        roots = L.Roots(run006=self.tree, values=self.tree, runs=self.tree)
        with mock.patch.object(L, "implementation_identity", return_value=L._git("rev-parse", "HEAD")):
            report = L.derive_trusted("PRODUCTION", roots, evidence="report", measure=False)
            self.assertEqual(report["_evidence"]["g1_lineage"]["status"], "VALID")
            self.assertEqual(report["_evidence"]["owner_authorization"]["status"], "ABSENT")        # until the owner records one
            with self.assertRaises(L.LaunchError) as caught:
                L.derive_trusted("PRODUCTION", roots, evidence="enforce", measure=False)
            self.assertEqual(caught.exception.stage, "evidence")

    @needs_linux
    def test_the_execution_environment_must_be_native_ext4_unprivileged_with_landlock(self):
        base = F.fresh_dir("fc3-env")
        try:
            (base / "runs").mkdir()
            (base / "work").mkdir()
            env = s4_trust.measure_environment(runs=base / "runs", work=base / "work")
            self.assertEqual((env["filesystem"], env["landlock_abi"] >= 3, env["unprivileged"]), ("ext4", True, True))
            self.assertEqual(s4_trust.environment_identity(env), s4_trust.environment_identity(dict(env)))
            with self.assertRaises(s4_trust.TrustError):                  # a tmpfs or drive mount is not the execution filesystem
                s4_trust.measure_environment(runs=Path("/dev/shm"), work=base / "work")
        finally:
            F.remove_tree(base)

    def test_the_execution_package_identity_follows_the_bytes_of_the_staged_code(self):
        identity, rows = s4_trust.package_identity(IR)
        self.assertEqual(identity, s4_trust.package_identity(IR)[0])
        paths = {r["path"] for r in rows}
        self.assertTrue({"src/python/iracs/s4_launcher.py", "src/python/iracs/s4_locked.py", "tests/verify_ir011_synthetic_result.py",
                         "tests/reference_jdmb.py", "config/ir011-seqdecision-s4-exploratory.json"} <= paths)
        self.assertTrue(any(p.startswith("research/IR011-S1-protocol-preparation/amendment-001/") for p in paths))


# ===================================================================================================================== 4. publication rules
class FC4PublicationRules(DecoyCase):
    """Delta audit A06: verifier substitution prohibited, the exact file set, cross-checked bindings, re-authentication before completion,
    forged and self-consistent invalid seals rejected, interruption and OS errors keep evidence without a completion marker."""

    RUN = "S4-RUN-030"

    def setUp(self):
        super().setUp()
        self.forged_seals = {}
        self.trusted = L._load_context_and_trusted("DECOY", self.decoy.roots)
        self.receipt = self.decoy.receipt(self.RUN)
        self.ctx = L._mint("DECOY", self.RUN, self.receipt["receipt_identity_sha256"], self.trusted)
        result = {"run_id": self.RUN, "launch_mode": "DECOY", "schema": L.RESULT_SCHEMA, "data_tier": L.DATA_TIER["DECOY"],
                  "scoring_receipt_identity_sha256": self.receipt["receipt_identity_sha256"], "receipt_bindings": self.receipt["bindings"],
                  "sealed_decision_reuse": {"decisions_equal_sealed": True, "records": self.trusted["decision_record_count"],
                                            "dates": len(self.trusted["_calendar"])}}
        self.files = {"result.json": canonical(result), "verifier-outcomes.json": b'{"invented":true}\n',
                      "verifier-inputs.json": b'{"invented":true}\n', "receipt.json": canonical(self.receipt)}
        L.reserve_run(self.decoy.roots.runs, self.RUN)

    def stub(self, mutate=None):
        def verify(staging, mode, trusted, roots):
            if mutate:
                mutate(staging)
            return {"exit_code": 0, "report": {"status": "PASS", "result_sha256": L._sha((staging / "result.json").read_bytes()),
                                               "checks_performed": {c: 1 for c in L.REQUIRED_VERIFIER_CHECKS},
                                               "checks_not_performed": L.STANDING_VERIFIER_LIMITATIONS}}
        return verify

    def publish(self, verify=None):
        out = L.publish_and_verify(self.ctx, self.decoy.roots, self.trusted, self.receipt, self.files, verify or self.stub())
        self.recorded_seal = out["completion"]["seal_identity_sha256"]
        return out

    def audit(self, run_dir, run_id=None, confinement="NONE", expected=None):
        """Audit with trusted completion evidence from outside the run directory: the seal digest the launcher returned and the owner recorded."""
        expected = expected or self.forged_seals.get(Path(run_dir)) or getattr(self, "recorded_seal", None)
        return L.verify_completed_run(Path(run_dir), trusted=self.trusted, run_id=run_id or self.RUN, mode="DECOY", confinement=confinement,
                                      expected_seal_sha256=expected)

    # -- verifier substitution
    def test_a_production_launch_refuses_any_verifier_substitute_unconditionally(self):
        with self.assertRaises(L.LaunchError) as caught:
            L.launch("PRODUCTION", {}, "S4-RUN-031", None, verify=lambda *a: {"exit_code": 0, "report": {}})
        self.assertEqual(caught.exception.stage, "verifier")
        with self.assertRaises(L.LaunchError):
            L.launch("PRODUCTION", {}, "S4-RUN-031", self.decoy.roots)                   # nor caller-supplied roots
        with self.assertRaises(L.LaunchError):
            L.launch("DECOY", {}, "S4-RUN-031", self.decoy.roots, confinement="LOCKED", verify=lambda *a: {})   # nor a hook in a locked run
        from inspect import signature
        self.assertNotIn("verify", signature(s4_locked.run_locked).parameters)
        self.assertNotIn("verify", signature(L.finalize_publication).parameters)

    def test_a_locked_or_production_trust_cannot_be_published_with_a_substituted_verifier(self):
        locked = dict(self.trusted, _locked=True)
        with self.assertRaises(L.LaunchError):
            L.publish_and_verify(self.ctx, self.decoy.roots, locked, self.receipt, self.files, self.stub())

    # -- exact set, cross-check, re-authentication
    def test_a_passing_run_publishes_exactly_the_mandatory_file_set_and_audits_clean(self):
        out = self.publish()
        run_dir = Path(out["run_dir"])
        self.assertEqual(sorted(p.name for p in run_dir.iterdir()), sorted(L.MANDATORY_FILES))
        seal = self.audit(run_dir)
        self.assertEqual(set(seal["files"]), set(L.SEALED_FILES))
        self.assertEqual(L.run_state(self.decoy.roots.runs, self.RUN), "COMPLETE_CANDIDATE")

    def test_a_staged_byte_changed_before_completion_fails_the_run_without_a_seal(self):
        def tamper(staging):
            path = staging / "verifier-inputs.json"
            os.chmod(path, 0o600)
            path.write_bytes(b'{"invented":"changed"}\n')
        with self.assertRaises(L.IntegrityFailure):
            self.publish(self.stub(mutate=tamper))
        failed = self.decoy.roots.runs / f"{self.RUN}.FAILED"
        self.assertTrue((failed / "FAILURE.json").is_file())
        self.assertFalse((failed / "COMPLETION-SEAL.json").exists())
        self.assertFalse((self.decoy.roots.runs / self.RUN).exists())

    def test_an_extra_file_in_the_staged_directory_fails_the_run(self):
        def add(staging):
            (staging / "notes.txt").write_bytes(b"unsealed\n")
        with self.assertRaises(L.IntegrityFailure):
            self.publish(self.stub(mutate=add))
        self.assertFalse((self.decoy.roots.runs / self.RUN).exists())

    def test_an_interruption_keeps_the_evidence_and_writes_no_completion_marker(self):
        def interrupt(staging, mode, trusted, roots):
            raise KeyboardInterrupt("simulated external interruption")
        with self.assertRaises(KeyboardInterrupt):
            self.publish(interrupt)
        failed = self.decoy.roots.runs / f"{self.RUN}.FAILED"
        self.assertTrue((failed / "FAILURE.json").is_file() and (failed / "result.json").is_file())
        self.assertFalse((failed / "COMPLETION-SEAL.json").exists() or (self.decoy.roots.runs / self.RUN).exists())
        self.assertEqual(L.run_state(self.decoy.roots.runs, self.RUN), "FAILED")

    def test_an_os_error_at_the_final_rename_keeps_the_evidence_and_the_reservation(self):
        with mock.patch.object(L, "_rename_directory", side_effect=PermissionError(5, "Access is denied")):
            with self.assertRaises(PermissionError):
                self.publish()
        failed = self.decoy.roots.runs / f"{self.RUN}.FAILED"
        self.assertTrue((failed / "FAILURE.json").is_file())
        self.assertFalse((self.decoy.roots.runs / self.RUN).exists())
        self.assertFalse(any(p.name == "COMPLETION-SEAL.json" for p in failed.iterdir()))
        with self.assertRaises(L.LaunchError):
            L.reserve_run(self.decoy.roots.runs, self.RUN)

    def test_launch_records_an_os_error_during_the_run_as_a_failed_run(self):
        with mock.patch.object(L, "load_values", side_effect=OSError(28, "No space left on device")):
            with self.assertRaises(OSError):
                L.launch("DECOY", self.decoy.receipt("S4-RUN-032"), "S4-RUN-032", self.decoy.roots)
        failure = json.loads((self.decoy.roots.runs / "S4-RUN-032.FAILED" / "FAILURE.json").read_bytes())
        self.assertEqual((failure["completed"], failure["error_type"]), (False, "OSError"))

    # -- forged and self-consistent invalid seals
    def forge(self, run_dir, name, mutate, run_id=None):
        """A copy of a published run with ``mutate`` applied to its files and EVERYTHING recomputed so that the seal is self-consistent."""
        files = {p.name: p.read_bytes() for p in Path(run_dir).iterdir()}
        seal = json.loads(files.pop("COMPLETION-SEAL.json"))
        files = mutate(files) or files
        target = self.decoy.roots.runs.parent / "forged" / (run_id or self.RUN)
        if target.exists():
            D.make_writable(target.parent)
            shutil.rmtree(target.parent)
        target.mkdir(parents=True)
        for fname, data in files.items():
            (target / fname).write_bytes(data)
        body = {k: v for k, v in seal.items() if k != "seal_identity_sha256"}
        body["files"] = {n: L._sha(files[n]) for n in L.SEALED_FILES if n in files}
        body["result_sha256"] = body["files"].get("result.json")
        body["verification_report_sha256"] = body["files"].get("verification-report.json")
        (target / "COMPLETION-SEAL.json").write_bytes(canonical({**body, "seal_identity_sha256": L._sha(canonical(body))}))
        self.forged_seals[target] = L._sha(canonical(body))                      # the forger also "records" its own seal: the cross-checks must refuse it
        if sys.platform != "win32":
            for fname in os.listdir(target):
                os.chmod(target / fname, 0o400)
            os.chmod(target, 0o500)
        return target

    def test_a_result_only_seal_a_missing_file_and_an_extra_file_are_rejected(self):
        run_dir = Path(self.publish()["run_dir"])
        only = self.decoy.roots.runs.parent / "result-only" / self.RUN
        only.mkdir(parents=True)
        result = (run_dir / "result.json").read_bytes()
        (only / "result.json").write_bytes(result)
        body = {"schema": "IRACS-IR011-S4-RUN-COMPLETION-SEAL-2", "run_id": self.RUN, "mode": "DECOY", "files": {"result.json": L._sha(result)},
                "result_sha256": L._sha(result), "verification_status": "PASS"}
        (only / "COMPLETION-SEAL.json").write_bytes(canonical({**body, "seal_identity_sha256": L._sha(canonical(body))}))
        with self.assertRaises(L.IntegrityFailure):
            self.audit(only)
        missing = self.forge(run_dir, "missing", lambda f: {k: v for k, v in f.items() if k != "verifier-inputs.json"})
        with self.assertRaises(L.IntegrityFailure):
            self.audit(missing)
        extra = self.forge(run_dir, "extra", lambda f: {**f, "extra.txt": b"x"})
        with self.assertRaises(L.IntegrityFailure):
            self.audit(extra)

    def test_a_self_consistent_seal_over_files_bound_to_something_else_is_rejected(self):
        run_dir = Path(self.publish()["run_dir"])

        def change(name, edit):
            def mutate(files):
                doc = json.loads(files[name])
                edit(doc)
                files[name] = canonical(doc)
                return files
            return mutate

        def other_receipt(doc):
            doc["bindings"]["config_sha256"] = "0" * 64
            doc["receipt_identity_sha256"] = receipt_identity(doc)

        cases = {
            "result names another receipt": change("result.json", lambda d: d.update(scoring_receipt_identity_sha256="0" * 64)),
            "result names another run": change("result.json", lambda d: d.update(run_id="S4-RUN-099")),
            "result for another data tier": change("result.json", lambda d: d.update(data_tier="EXPLORATORY_HISTORICAL")),
            "result without sealed decision equality": change("result.json", lambda d: d["sealed_decision_reuse"].update(decisions_equal_sealed=False)),
            "receipt bound to another configuration": change("receipt.json", other_receipt),
            "receipt names another run": change("receipt.json", lambda d: (d.update(run_id="S4-RUN-099"),
                                                                           d.update(receipt_identity_sha256=receipt_identity(d)))),
            "launch manifest for another run": change("launch-manifest.json", lambda d: d.update(run_id="S4-RUN-099")),
            "launch manifest with another bindings digest": change("launch-manifest.json", lambda d: d.update(bindings_sha256="0" * 64)),
            "report from another verifier": change("verification-report.json", lambda d: d.update(verifier_sha256="0" * 64)),
            "report profile": change("verification-report.json", lambda d: d.update(profile="EXPLORATORY")),
            "report for other outcomes": change("verification-report.json", lambda d: d.update(outcomes_sha256="0" * 64)),
            "report omits a check": change("verification-report.json", lambda d: d["report"].update(checks_not_performed=[])),
            "report not PASS": change("verification-report.json", lambda d: d["report"].update(status="FAIL")),
            "report for another result": change("verification-report.json", lambda d: d["report"].update(result_sha256="0" * 64)),
        }
        for name, mutate in cases.items():
            forged = self.forge(run_dir, name, mutate)
            with self.assertRaises(L.IntegrityFailure, msg=name):
                self.audit(forged)
        wrong_name = self.forge(run_dir, "name", lambda f: f, run_id="S4-RUN-031")
        with self.assertRaises(L.IntegrityFailure):
            self.audit(wrong_name)                                                    # a seal for this run presented under another id
        with self.assertRaises(L.IntegrityFailure):
            self.audit(run_dir, confinement="LOCKED")                                 # an unlocked run is not a locked run

    def test_an_audit_derives_its_expectations_independently_of_the_run_and_notices_a_changed_input(self):
        run_dir = Path(self.publish()["run_dir"])
        self.audit(run_dir)
        other = dict(self.trusted, verifier_sha256="0" * 64)
        with self.assertRaises(L.IntegrityFailure):
            L.verify_completed_run(run_dir, trusted=other, run_id=self.RUN, mode="DECOY", expected_seal_sha256=self.recorded_seal)
        other = dict(self.trusted, scoring_manifest_sha256="0" * 64)
        with self.assertRaises(L.IntegrityFailure):
            L.verify_completed_run(run_dir, trusted=other, run_id=self.RUN, mode="DECOY", expected_seal_sha256=self.recorded_seal)

    def test_collisions_with_completed_failed_staged_and_reserved_ids_are_refused_without_a_change(self):
        run_dir = self.publish()["run_dir"]
        before = sorted(p.name for p in self.decoy.roots.runs.iterdir())
        with self.assertRaises(L.LaunchError):
            L.launch("DECOY", self.decoy.receipt(self.RUN), self.RUN, self.decoy.roots)
        self.assertEqual(sorted(p.name for p in self.decoy.roots.runs.iterdir()), before)
        self.assertTrue(Path(run_dir).is_dir())
        for name in (f"{self.RUN}.FAILED", f".staging-{self.RUN}"):
            (self.decoy.roots.runs / name).mkdir()
            self.assertTrue(L._reservation_conflicts(self.decoy.roots.runs, self.RUN))
            (self.decoy.roots.runs / name).rmdir()


# ===================================================================================================================== 5. field scope
class FC5OutcomeFieldScope(unittest.TestCase):
    """Delta audit A07: UNTIL_1545 reaches the confined validator for integrity only; only its state is released; hindsight scope exact."""

    def rows(self):
        return D.value_rows("2026-01-05")

    def test_the_receipt_field_scope_states_the_integrity_only_inspection_and_the_full_grid_hindsight_fields(self):
        scope = L.FIELD_SCOPE
        self.assertEqual(scope["diagnostic_only_horizons"], ["UNTIL_1545"])
        self.assertEqual(scope["diagnostic_fields_used"], ["state"])
        inspection = scope["until_1545_integrity_inspection"]
        self.assertEqual(inspection["released"], ["state"])
        self.assertIn("observedMae", inspection["fields_inspected"])
        self.assertTrue(set(inspection["never_released_or_used"]).isdisjoint(inspection["released"]))
        self.assertIn("confined evaluator", inspection["performed_by"])
        for consumer in ("gate", "label", "classification", "estimator", "bootstrap", "verdict"):
            self.assertIn(consumer, inspection["never_an_input_of"])
        hind = scope["hindsight_diagnostic"]
        self.assertFalse(hind["executable"])
        self.assertEqual(hind["rows"], "FULL_GRID_24_CLOCKS_X_2_SIDES_ON_EVERY_REGISTERED_DATE")
        self.assertEqual(hind["fields_by_horizon"]["UNTIL_1545"], ["state"])
        self.assertEqual({h for h in hind["fields_by_horizon"]}, {"H15", "H30", "H60", "H120", "UNTIL_1545"})

    def test_a_receipt_with_a_widened_or_altered_scope_is_refused(self):
        trusted = {"owner_authorization_record_sha256": "a" * 64}
        for name, scope in {
            "until_1545 released fields": {**L.FIELD_SCOPE, "until_1545_integrity_inspection": {**L.UNTIL_1545_INTEGRITY, "released": ["state", "mae"]}},
            "until_1545 as a gate horizon": {**L.FIELD_SCOPE, "gate_horizons": [*L.FIELD_SCOPE["gate_horizons"], "UNTIL_1545"]},
            "hindsight executable": {**L.FIELD_SCOPE, "hindsight_diagnostic": {**L.HINDSIGHT_SCOPE, "executable": True}},
            "hindsight fifth horizon magnitudes": {**L.FIELD_SCOPE, "hindsight_diagnostic": {
                **L.HINDSIGHT_SCOPE, "fields_by_horizon": {**L.HINDSIGHT_SCOPE["fields_by_horizon"], "UNTIL_1545": ["state", "mae"]}}},
            "diagnostic fields": {**L.FIELD_SCOPE, "diagnostic_fields_used": ["state", "observedMae"]},
        }.items():
            self.assertNotEqual(sha(canonical(scope)), L.FIELD_SCOPE_SHA256, name)
            receipt = {"schema": L.RECEIPT_SCHEMA, "class": L.RECEIPT_CLASS["DECOY"], "status": "AUTHORIZED", "run_id": "S4-RUN-001",
                       "authorization": {"authorized": True, "role": "PROJECT_OWNER", "approval": "EXPLICIT_OWNER_WRITTEN_APPROVAL",
                                         "authorization_record_sha256": "a" * 64},
                       "grants": list(L.GRANTS), "field_scope": scope, "bindings": {k: "x" for k in L.BINDING_KEYS}}
            receipt["receipt_identity_sha256"] = receipt_identity(receipt)
            with self.assertRaises(ReceiptError, msg=name):
                L.authenticate_receipt("DECOY", receipt, trusted, "S4-RUN-001")

    def test_changing_only_the_fifth_horizon_magnitudes_changes_no_gate_cell_and_no_released_field(self):
        base = self.rows()
        changed = copy.deepcopy(base)
        for row in changed:
            cell = row["horizons"]["UNTIL_1545"]
            for key in ("observedMae", "mae"):
                if cell[key] is not None:
                    cell[key] = "9.99"
        # keep the producer relations intact: a COMPLETE cell has mae == observedMae and a representation of bp
        validate_value_rows(base, "2026-01-05", "IRACS-DATA-0.2")
        gate_a, diag_a = split_day(base, "2026-01-05")
        gate_b, diag_b = split_day(changed, "2026-01-05")
        self.assertEqual(gate_a, gate_b)
        self.assertEqual(diag_a, diag_b)
        for entry in diag_a.values():
            self.assertEqual(set(entry), {"state"})

    def test_the_fifth_horizon_is_inspected_for_integrity_by_the_validator_but_never_released(self):
        base = self.rows()
        broken = copy.deepcopy(base)
        cell = next(r["horizons"]["UNTIL_1545"] for r in broken if r["horizons"]["UNTIL_1545"]["state"] == "COMPLETE")
        cell["observedMae"] = "123.4"                                   # no longer equals mae: an integrity failure, found only by inspecting it
        with self.assertRaises(OutcomeContractError):
            validate_value_rows(broken, "2026-01-05", "IRACS-DATA-0.2")

    def test_production_values_are_validated_only_inside_the_confined_evaluator(self):
        ctx = L._mint("PRODUCTION", "S4-RUN-001", "1" * 64, {"k": "v"})
        with self.assertRaises(L.LaunchError) as caught:
            L.load_values(ctx, [], Path("."), "IRACS-DATA-0.2", ())
        self.assertEqual(caught.exception.stage, "values")
        self.assertFalse(L._CONFINED[0])

    def test_the_gate_cell_reader_never_touches_the_fifth_horizon_fields(self):
        import ast
        import inspect
        from iracs import s4_outcome_adapter as adapter
        tree = ast.parse(inspect.getsource(adapter.split_day))
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        self.assertIn("GATE_KEYS", names)
        text = inspect.getsource(adapter.split_day)
        self.assertEqual(text.count("DIAGNOSTIC_KEY"), 1)
        self.assertIn('["state"]', text)


# ===================================================================================================================== 6. the locked launch end to end (LINUX)
@needs_linux
class FC6LockedLaunch(unittest.TestCase):
    """A full decoy launch under the real confinement on native ext4, with the real separate-process verifier (about two minutes)."""

    RUN = "S4-RUN-001"

    @classmethod
    def setUpClass(cls):
        cls.base = F.fresh_dir("fc6")
        cls.decoy = D.DecoyRoot(cls.base / "decoy")
        cls.reads = L.value_reads()
        cls.receipt = cls.decoy.receipt(cls.RUN, locked=True)
        cls.out = L.launch("DECOY", cls.receipt, cls.RUN, cls.decoy.roots, confinement="LOCKED")
        cls.run_dir = Path(cls.out["run_dir"])
        cls.reads_after = L.value_reads()
        cls.trusted = L._load_context_and_trusted("DECOY", cls.decoy.roots, locked=True)

    @classmethod
    def tearDownClass(cls):
        F.remove_tree(cls.base)

    def test_the_run_is_published_sealed_and_audits_clean_against_independently_derived_expectations(self):
        seal = L.verify_completed_run(self.run_dir, trusted=self.trusted, run_id=self.RUN, mode="DECOY", confinement="LOCKED",
                                      expected_seal_sha256=self.out["completion"]["seal_identity_sha256"])
        self.assertEqual(seal["confinement"], "LOCKED")
        self.assertEqual(sorted(p.name for p in self.run_dir.iterdir()), sorted(L.MANDATORY_FILES))
        report = json.loads((self.run_dir / "verification-report.json").read_bytes())
        self.assertEqual((report["exit_code"], report["report"]["status"]), (0, "PASS"))
        self.assertEqual(report["report"]["checks_not_performed"], L.STANDING_VERIFIER_LIMITATIONS)

    def test_the_run_is_bound_to_the_measured_environment_and_the_staged_package(self):
        self.assertEqual(self.receipt["bindings"]["execution_environment_sha256"], self.trusted["execution_environment_sha256"])
        self.assertEqual(self.receipt["bindings"]["execution_package_sha256"], self.trusted["execution_package_sha256"])
        self.assertNotIn(self.trusted["execution_package_sha256"], ("", "NOT_APPLICABLE_UNLOCKED_DECOY", "NOT_MEASURED"))
        seal = json.loads((self.run_dir / "COMPLETION-SEAL.json").read_bytes())
        self.assertEqual(seal["execution_package_sha256"], self.trusted["execution_package_sha256"])
        self.assertEqual(seal["execution_environment_sha256"], self.trusted["execution_environment_sha256"])

    def test_the_staged_value_copies_do_not_outlive_the_run_and_the_decoy_source_is_untouched(self):
        self.assertFalse((self.decoy.roots.work / self.RUN).exists())
        self.assertNotIn(self.RUN, {p.name for p in self.decoy.roots.work.iterdir()})
        self.assertEqual(L.run_state(self.decoy.roots.runs, self.RUN), "COMPLETE_CANDIDATE")
        names = {p.name for p in self.decoy.roots.runs.iterdir()}
        self.assertTrue({self.RUN, f".reserved-{self.RUN}"} <= names)
        self.assertFalse(any(n.startswith(".staging") for n in names))

    def test_protected_exports_are_private_read_only_and_cited_only_by_hash(self):
        self.assertEqual(os.stat(self.run_dir).st_mode & 0o077, 0)
        for name in L.MANDATORY_FILES:
            self.assertEqual(os.stat(self.run_dir / name).st_mode & 0o222, 0, name)
        self.assertEqual(os.stat(self.run_dir / "verifier-outcomes.json").st_mode & 0o077, 0)
        seal = json.loads((self.run_dir / "COMPLETION-SEAL.json").read_bytes())
        self.assertEqual(seal["protected_files"], list(L.PROTECTED_FILES))
        text = (self.run_dir / "result.json").read_text()
        self.assertNotIn("observedMae", text)                              # the publishable result carries no per-key outcome magnitude

    def test_only_the_registered_fifth_horizon_state_leaves_the_confined_validator(self):
        outcomes = json.loads((self.run_dir / "verifier-outcomes.json").read_bytes())
        self.assertGreater(len(outcomes["records"]), 0)
        for record in outcomes["records"]:
            self.assertEqual(set(record["until_1545"]), {"state"})
            self.assertEqual(set(record["horizons"]), {"15", "30", "60", "120"})        # the four gate horizons only; UNTIL_1545 is never a gate cell
        result = json.loads((self.run_dir / "result.json").read_bytes())
        self.assertEqual(result["until_1545_diagnostic"]["status"], "REPORTED")

    def test_value_files_were_read_once_each_by_the_parent_and_the_run_id_cannot_be_reused(self):
        self.assertEqual(self.reads_after - self.reads, len(self.decoy.calendar))
        before = sorted(p.name for p in self.decoy.roots.runs.iterdir())
        with self.assertRaises(L.LaunchError):
            L.launch("DECOY", self.decoy.receipt(self.RUN, locked=True), self.RUN, self.decoy.roots, confinement="LOCKED")
        self.assertEqual(sorted(p.name for p in self.decoy.roots.runs.iterdir()), before)

    def test_an_evaluator_that_leaves_an_unexpected_file_or_a_verifier_that_fails_cannot_publish(self):
        # a decoy receipt for the same code, a fresh run id, and a changed staged input: the parent's tree digest or the child fails the run
        run = "S4-RUN-002"
        receipt = self.decoy.receipt(run, locked=True)
        with mock.patch.object(s4_locked, "EVALUATOR_OUTPUTS", ("result.json", "verifier-outcomes.json")):
            with self.assertRaises(L.LaunchError):
                L.launch("DECOY", receipt, run, self.decoy.roots, confinement="LOCKED")
        failed = self.decoy.roots.runs / f"{run}.FAILED"
        self.assertTrue((failed / "FAILURE.json").is_file())
        self.assertFalse((self.decoy.roots.runs / run).exists())
        self.assertFalse((self.decoy.roots.work / run).exists())


# ===================================================================================================================== 7. interruption (LINUX)
@needs_linux
class FC7InterruptionAndRecovery(unittest.TestCase):
    """The intended execution filesystem: a killed or terminated launch leaves no completion marker, keeps the reservation, and recovery is audited."""

    def setUp(self):
        self.base = F.fresh_dir("fc7")
        self.decoy = D.DecoyRoot(self.base / "decoy")

    def tearDown(self):
        F.remove_tree(self.base)

    def start(self, run_id):
        receipt = self.decoy.receipt(run_id, locked=True)
        proc = F.launch_in_subprocess(self.decoy.roots, receipt, run_id, self.base)
        order = self.decoy.roots.work / run_id / "orders" / "evaluator.json"
        deadline = time.time() + 600
        while not order.exists():
            if proc.poll() is not None or time.time() > deadline:
                self.fail(f"the launch ended before the evaluator started: {proc.communicate()[1][-600:]}")
            time.sleep(0.2)
        return proc

    def test_a_killed_launch_leaves_a_reserved_unsealed_run_that_audited_recovery_closes(self):
        run = "S4-RUN-040"
        proc = self.start(run)
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
        F.kill_children_of(self.decoy.roots.work / run)
        time.sleep(0.5)
        runs = self.decoy.roots.runs
        self.assertEqual(L.run_state(runs, run), "INTERRUPTED_RESERVED")
        self.assertFalse((runs / run).exists())
        self.assertTrue((self.decoy.roots.work / run).exists())            # the private work area is left for the audited recovery
        for attempt in (L.reserve_run, ):
            with self.assertRaises(L.LaunchError):
                attempt(runs, run)
        with self.assertRaises(L.LaunchError):
            L.launch("DECOY", self.decoy.receipt(run, locked=True), run, self.decoy.roots, confinement="LOCKED")
        done = L.recover_interrupted(self.decoy.roots, run)
        self.assertEqual((done["state"], done["work_area_removed"]), ("FAILED", True))
        self.assertTrue((runs / f"{run}.FAILED" / "FAILURE.json").is_file())
        self.assertFalse((runs / run).exists() or (runs / f"{run}.FAILED" / "COMPLETION-SEAL.json").exists())
        with self.assertRaises(L.LaunchError):                              # recovery is for interrupted reservations only
            L.recover_interrupted(self.decoy.roots, run)

    def test_a_terminated_launch_writes_a_failure_record_stops_its_children_and_removes_its_work_area(self):
        run = "S4-RUN-041"
        proc = self.start(run)
        os.kill(proc.pid, signal.SIGTERM)
        proc.wait(timeout=120)
        F.kill_children_of(self.decoy.roots.work / run)
        runs = self.decoy.roots.runs
        failure = json.loads((runs / f"{run}.FAILED" / "FAILURE.json").read_bytes())
        self.assertEqual((failure["completed"], failure["error_type"]), (False, "KeyboardInterrupt"))
        self.assertFalse((runs / run).exists())
        self.assertFalse((self.decoy.roots.work / run).exists())
        self.assertEqual(L.run_state(runs, run), "FAILED")


# ===================================================================================================================== 8. activation change 001
class AC1ActivatedScoringGate(unittest.TestCase):
    """The scoring implementation is enabled (activation change 001, an implementation authorization only) but grants nothing: a PRODUCTION
    launch still needs the owner's scoring record, an AUTHORIZED receipt bound to it, the registered run, grants and field scope, and every
    independently derived binding. Each defect below must refuse the launch BEFORE any outcome read and BEFORE any run reservation.

    Invented data only: the trusted expectations, the owner record and the receipts are made here. No historical file is named or opened and the
    launcher's value reader is never reached (asserted by a counter and by sentinels on every later step)."""

    RUN = "S4-RUN-001"
    IMPL = "a" * 40

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="ac1-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.reads = L.value_reads()
        self.trusted, self.record = self.make_trusted()
        self.patches = [mock.patch.object(L, "_implementation_matches", lambda bound, mode: bound == self.IMPL),
                        mock.patch.object(L, "_owner_record_provenance", lambda raw, record: {"approval_commit": "c" * 40})]
        for patch in self.patches:
            patch.start()
            self.addCleanup(patch.stop)

    # -- invented material
    def make_trusted(self):
        trusted = {key: f"{i + 1:064x}" for i, key in enumerate(L.BINDING_KEYS)}
        trusted["implementation_commit"] = self.IMPL
        trusted["field_scope_sha256"] = L.FIELD_SCOPE_SHA256                       # the registered scope is a binding too
        rel = L.REPO_PATHS["owner_authorization"]
        trusted["_files"] = {"owner_authorization": rel}
        trusted["_decoy_root"] = str(self.root)
        bound = {k: trusted[k] for k in L.BINDING_KEYS if k != "owner_authorization_record_sha256"}
        record = {"schema": s4_trust.OWNER_RECORD_SCHEMA, "authority": "PROJECT_OWNER", "approval": "EXPLICIT_OWNER_WRITTEN_APPROVAL",
                  "run_id": self.RUN, "single_run": True, "grants": list(L.GRANTS), "field_scope_sha256": L.FIELD_SCOPE_SHA256, **bound}
        self.place(trusted, record)
        return trusted, record

    def place(self, trusted, record):
        """Write the (invented) owner record where the launcher looks for it and bind its hash."""
        raw = FC3TrustedEvidence.owner_md(record)
        target = self.root / L.REPO_PATHS["owner_authorization"]
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            target.unlink()
        target.write_bytes(raw)
        trusted["owner_authorization_record_sha256"] = sha(raw)

    def receipt(self, trusted=None, **over):
        trusted = trusted or self.trusted
        body = {"schema": L.RECEIPT_SCHEMA, "class": L.RECEIPT_CLASS["PRODUCTION"], "status": "AUTHORIZED", "run_id": self.RUN,
                "authorization": {"authorized": True, "role": "PROJECT_OWNER", "approval": "EXPLICIT_OWNER_WRITTEN_APPROVAL",
                                  "authorization_record_sha256": trusted["owner_authorization_record_sha256"]},
                "grants": list(L.GRANTS), "field_scope": copy.deepcopy(L.FIELD_SCOPE),
                "bindings": {k: trusted[k] for k in L.BINDING_KEYS}}
        body.update(over)
        body["receipt_identity_sha256"] = receipt_identity(body)
        return body

    def reseal(self, receipt):
        receipt = dict(receipt)
        receipt["receipt_identity_sha256"] = receipt_identity({k: v for k, v in receipt.items() if k != "receipt_identity_sha256"})
        return receipt

    def validator(self, receipt, trusted=None, **over):
        from iracs.s4_receipts import require_scoring_authority
        args = dict(run_id=self.RUN, schema=L.RECEIPT_SCHEMA, grants=list(L.GRANTS), field_scope=L.FIELD_SCOPE, binding_keys=L.BINDING_KEYS,
                    implementation_ok=lambda commit: commit == self.IMPL)
        args.update(over)
        return require_scoring_authority(receipt, trusted or self.trusted, **args)

    # -- the defect catalogue: (name, receipt builder, trusted builder). Each must be refused.
    def defects(self):
        t = self.trusted
        good = self.receipt()
        other_record = dict(self.record, execution_package_sha256="9" * 64)
        cases = {}
        # missing or unauthorized scoring receipt
        cases["empty receipt"] = ({}, t)
        cases["draft receipt"] = (self.receipt(status="DRAFT_UNAUTHORIZED", authorization=None, grants=[]), t)
        cases["authorization false"] = (self.receipt(authorization={**good["authorization"], "authorized": False}), t)
        cases["authorization role"] = (self.receipt(authorization={**good["authorization"], "role": "REVIEWER"}), t)
        cases["authorization approval"] = (self.receipt(authorization={**good["authorization"], "approval": "IMPLIED"}), t)
        cases["identity not recomputing"] = (dict(good, receipt_identity_sha256="0" * 64), t)
        cases["edited after sealing"] = (dict(good, run_id="S4-RUN-001", extra="x"), t)
        # wrong run id or receipt class
        for name, cls in (("decoy class", L.RECEIPT_CLASS["DECOY"]), ("G1 class", "S4_G1_OUTCOME_STRUCTURAL_RECEIPT"),
                          ("structural class", "STRUCTURAL_INSPECTION_RECEIPT"), ("census class", "OUTCOME_FREE_CENSUS_RECEIPT")):
            cases[name] = (self.receipt(**{"class": cls}), t)
        cases["receipt names another run"] = (self.receipt(run_id="S4-RUN-002"), t)
        cases["wrong schema"] = (self.receipt(schema="IRACS-IR011-S4-SCORING-RECEIPT-0.1"), t)
        cases["widened grants"] = (self.receipt(grants=[*L.GRANTS, "SCIENTIFIC_SCORING"]), t)
        cases["no grants"] = (self.receipt(grants=[]), t)
        cases["widened field scope"] = (self.receipt(field_scope={**L.FIELD_SCOPE, "gate_horizons": [*L.FIELD_SCOPE["gate_horizons"], "UNTIL_1545"]}), t)
        # invalid authorization bindings
        for key in L.BINDING_KEYS:
            if key in ("implementation_commit", "owner_authorization_record_sha256"):
                continue
            bad = self.receipt()
            bad["bindings"] = {**bad["bindings"], key: "f" * 64}
            cases[f"receipt binding {key}"] = (self.reseal(bad), t)
        missing = self.receipt()
        missing["bindings"] = {k: v for k, v in missing["bindings"].items() if k != "preflight_sha256"}
        cases["receipt binding missing"] = (self.reseal(missing), t)
        extra = self.receipt()
        extra["bindings"] = {**extra["bindings"], "unregistered": "1"}
        cases["receipt binding extra"] = (self.reseal(extra), t)
        cases["receipt implementation commit"] = (self.reseal({**good, "bindings": {**good["bindings"], "implementation_commit": "b" * 40}}), t)
        cases["receipt owner record hash"] = (self.reseal({**good, "authorization": {**good["authorization"], "authorization_record_sha256": "9" * 64}}), t)
        return cases, other_record

    # -- the gate itself
    def test_a_receipt_with_every_registered_element_opens_the_gate_and_nothing_less_does(self):
        context = L.authenticate_receipt("PRODUCTION", self.receipt(), self.trusted, self.RUN)
        self.assertEqual((context.mode, context.run_id), ("PRODUCTION", self.RUN))        # invented data: the positive control for every refusal below
        self.assertEqual(self.validator(self.receipt()), frozenset(L.GRANTS))
        cases, _ = self.defects()
        self.assertGreater(len(cases), 30)
        for name, (receipt, trusted) in cases.items():
            with self.assertRaises(ReceiptError, msg=f"launcher gate: {name}"):
                L.authenticate_receipt("PRODUCTION", receipt, trusted, self.RUN)
            self.assertEqual(L.value_reads(), self.reads, name)

    def test_the_scoring_class_validator_refuses_each_defect_on_its_own(self):
        cases, _ = self.defects()
        for name, (receipt, trusted) in cases.items():
            with self.assertRaises(ReceiptError, msg=f"scoring-class validator: {name}"):
                self.validator(receipt, trusted)
        for name in ("run_id", "schema", "grants", "field_scope", "binding_keys"):          # no registered context: nothing can be checked
            with self.assertRaises(ReceiptError, msg=name):
                self.validator(self.receipt(), **{name: None})
        with self.assertRaises(ReceiptError):
            self.validator(self.receipt(), implementation_ok=None)
        with self.assertRaises(ReceiptError):
            self.validator(self.receipt(), run_id="S4-RUN-002")
        with self.assertRaises(ReceiptError):
            self.validator(self.receipt(), grants=["OTHER"])
        with self.assertRaises(ReceiptError):
            self.validator(self.receipt(), field_scope={**L.FIELD_SCOPE, "rows": "ALL"})

    def test_the_scoring_flag_is_necessary_and_not_sufficient(self):
        self.assertTrue(L.SCORING_EXECUTION_ENABLED)
        with mock.patch.object(L, "SCORING_EXECUTION_ENABLED", False):
            with self.assertRaisesRegex(ReceiptError, "not enabled"):
                L.authenticate_receipt("PRODUCTION", self.receipt(), self.trusted, self.RUN)
        absent = {**self.trusted, "owner_authorization_record_sha256": "ABSENT"}
        with self.assertRaises(ReceiptError):                                              # flag on, no owner record: still refused
            L.authenticate_receipt("PRODUCTION", self.receipt(trusted=absent), absent, self.RUN)

    def test_an_owner_record_that_is_missing_unreadable_or_not_this_run_refuses_the_launch(self):
        # missing: the record file does not exist although the receipt names its hash
        (self.root / L.REPO_PATHS["owner_authorization"]).unlink()
        with self.assertRaises(ReceiptError):
            L.authenticate_receipt("PRODUCTION", self.receipt(), self.trusted, self.RUN)
        cases, other_record = self.defects()
        changes = {
            "owner record binding differs": dict(self.record, execution_package_sha256="9" * 64),
            "owner record preflight binding differs": dict(self.record, preflight_sha256="9" * 64),
            "owner record binding missing": {k: v for k, v in self.record.items() if k != "traceability_matrix_sha256"},
            "owner record names another run": dict(self.record, run_id="S4-RUN-002"),
            "owner record is not single run": dict(self.record, single_run=False),
            "owner record widened grants": dict(self.record, grants=[*L.GRANTS, "SCIENTIFIC_SCORING"]),
            "owner record other field scope": dict(self.record, field_scope_sha256="0" * 64),
            "owner record not the owner": dict(self.record, authority="REVIEWER"),
            "owner record implied approval": dict(self.record, approval="IMPLIED"),
            "owner record implementation differs": dict(self.record, implementation_commit="b" * 40),
        }
        for name, record in changes.items():
            trusted = dict(self.trusted)
            self.place(trusted, record)
            with self.assertRaises(ReceiptError, msg=name):
                L.authenticate_receipt("PRODUCTION", self.receipt(trusted=trusted), trusted, self.RUN)
        trusted = dict(self.trusted)                                                          # a record that is not the owner's JSON object
        self.place(trusted, self.record)
        (self.root / L.REPO_PATHS["owner_authorization"]).write_bytes(b"no fenced object here")
        with self.assertRaises(ReceiptError):
            L.authenticate_receipt("PRODUCTION", self.receipt(trusted=trusted), trusted, self.RUN)
        self.assertEqual(L.value_reads(), self.reads)

    def test_every_refusal_happens_before_any_outcome_read_and_before_any_run_reservation(self):
        cases, _ = self.defects()
        cases["wrong run id argument"] = (self.receipt(), self.trusted)
        with tempfile.TemporaryDirectory() as runs_dir:
            sentinel = mock.Mock(side_effect=AssertionError("a step after the receipt gate ran"))
            with mock.patch.object(L, "_load_context_and_trusted", side_effect=lambda *a, **k: dict(current["trusted"])), \
                    mock.patch.object(L, "_outcome_free_steps", sentinel), mock.patch.object(L, "reserve_run", sentinel), \
                    mock.patch.object(L, "_run_unlocked", sentinel), mock.patch.object(s4_locked, "run_locked", sentinel), \
                    mock.patch.object(L, "validate_value_rows", sentinel), mock.patch.object(L, "_read_authenticated", sentinel):
                for name, (receipt, trusted) in cases.items():
                    current = {"trusted": trusted}
                    run = "S4-RUN-002" if name == "wrong run id argument" else self.RUN
                    with self.assertRaises((ReceiptError, L.LaunchError), msg=name):
                        L.launch("PRODUCTION", receipt, run)
                    self.assertEqual(L.value_reads(), self.reads, name)
                    self.assertEqual(os.listdir(runs_dir), [], name)                                  # nothing was created
                self.assertEqual(sentinel.call_count, 0)
                current = {"trusted": self.trusted}
                with self.assertRaises(L.LaunchError):                                                # a run id that is not S4-RUN-nnn
                    L.launch("PRODUCTION", self.receipt(), "S4-RUN-1")
                self.assertEqual(sentinel.call_count, 0)
                # the positive control reaches the first step after the gate and stops there (the sentinel): the gate is the only thing in the way
                with self.assertRaises(AssertionError):
                    L.launch("PRODUCTION", self.receipt(), self.RUN)
                self.assertEqual(sentinel.call_count, 1)
                self.assertEqual(L.value_reads(), self.reads)

    def test_a_production_launch_still_takes_no_caller_roots_verifier_or_confinement(self):
        with self.assertRaises(L.LaunchError):
            L.launch("PRODUCTION", self.receipt(), self.RUN, L.Roots(self.root, self.root, self.root))
        with self.assertRaises(L.LaunchError):
            L.launch("PRODUCTION", self.receipt(), self.RUN, None, verify=lambda *a: {})
        with self.assertRaises(L.LaunchError):
            L.launch("PRODUCTION", self.receipt(), self.RUN, None, confinement="NONE")
        self.assertEqual(L.value_reads(), self.reads)

    def test_the_s3_validator_keeps_its_own_scope_and_refuses_the_scoring_class(self):
        from iracs.s3_receipts import SCORING, validate_receipt
        with self.assertRaisesRegex(ReceiptError, "outside S3-B1"):
            validate_receipt(self.receipt(), SCORING, {})

    # -- the draft builder
    def load_builder(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("s4_final_controls_under_test", IR / "tools/s4_final_controls.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_the_receipt_builder_writes_only_an_unauthorized_draft_that_both_gates_refuse(self):
        builder = self.load_builder()
        trusted = {**self.trusted, "owner_authorization_record_sha256": "ABSENT", "preflight_sha256": "ABSENT",
                   "traceability_matrix_sha256": "ABSENT", "_evidence": {}}
        builder.FINAL = self.root / "final"
        with mock.patch.object(L, "derive_trusted", return_value=trusted), mock.patch.object(L, "_is_fixed", return_value=False):
            out = builder.receipt(L.Roots(self.root, self.root, self.root))
        self.assertEqual(set(out["refusals"]), {"launcher", "scoring_class_validator"})
        draft = json.loads((self.root / "final" / f"draft-scoring-receipt-{builder.DRAFT_VERSION}-unauthorized.json").read_bytes())
        self.assertEqual((draft["status"], draft["authorization"], draft["grants"]), ("DRAFT_UNAUTHORIZED", None, []))
        self.assertEqual(draft["receipt_identity_sha256"], receipt_identity(draft))
        for gate in (lambda: L.authenticate_receipt("PRODUCTION", draft, trusted, self.RUN), lambda: self.validator(draft, trusted)):
            with self.assertRaises(ReceiptError):
                gate()
        with self.assertRaises(FileExistsError):                                       # create-only: a draft is never overwritten
            with mock.patch.object(L, "derive_trusted", return_value=trusted), mock.patch.object(L, "_is_fixed", return_value=False):
                builder.receipt(L.Roots(self.root, self.root, self.root))
        self.assertEqual(L.value_reads(), self.reads)

    def test_the_fixed_roots_preflight_is_written_to_the_service_home_create_only(self):
        builder = self.load_builder()
        home = self.root / "home"
        spec = {"service_account": {"home": str(home), "name": "iracs-s4"}}
        with mock.patch.object(L, "production_spec", return_value=spec):
            self.assertEqual(builder.service_home(), home)
            self.assertEqual(builder.output_dir(True, self.root / "diag"), home)
            self.assertEqual(builder.output_dir(False, self.root / "diag"), self.root / "diag")
        digest = builder.write_new(home / builder.PREFLIGHT_NAME, b"{}\n")
        self.assertEqual(digest, sha(b"{}\n"))
        with self.assertRaises(FileExistsError):
            builder.write_new(home / builder.PREFLIGHT_NAME, b"{}\n")
        self.assertNotIn(str(IR), str(home))                                           # never inside the read-only deployed checkout



# ====================================================================================================================================
# Closeout 001 (audit AC-A1 .. AC-A5). Invented data only: no historical file is named, opened or read.
# ====================================================================================================================================
import subprocess  # noqa: E402

from iracs import s4_authorize, s4_oplock  # noqa: E402

POSIX = os.name == "posix"
needs_posix = unittest.skipUnless(POSIX and sys.platform == "linux", "LINUX: file ownership, modes and flock")


def make_git_repo(base: Path):
    """An invented repository standing in for the deployed checkout: commit I (implementation), then the owner's record in its own commit A."""
    repo = Path(base) / "repo"
    repo.mkdir()

    def git(*args, check=True):
        return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false", *args],
                              capture_output=True, check=check)
    git("init", "-q")
    (repo / "src").mkdir()
    (repo / "src/x.py").write_bytes(b"print(1)\n")
    git("add", "-A")
    git("commit", "-q", "-m", "implementation")
    impl = git("rev-parse", "HEAD").stdout.decode().strip()
    return repo, git, impl


class CO1EvidenceBytes(unittest.TestCase):
    """AC-A1: the bytes that are hashed are the bytes that are parsed, and the record is the file one reviewed approval commit introduced."""

    def setUp(self):
        self.ac = AC1ActivatedScoringGate()
        self.ac.setUp()
        self.addCleanup(self.ac.doCleanups)
        self.reads = L.value_reads()

    def test_probe_one_an_owner_record_changed_after_the_trusted_hash_is_refused_not_parsed(self):
        receipt = self.ac.receipt()
        owner = self.ac.root / L.REPO_PATHS["owner_authorization"]
        owner.write_bytes(owner.read_bytes() + b"\n")                            # the audit's probe: a byte change after derivation
        self.assertNotEqual(sha(owner.read_bytes()), self.ac.trusted["owner_authorization_record_sha256"])
        with mock.patch.object(L, "load_values", side_effect=AssertionError("value access")):
            with self.assertRaises(ReceiptError) as raised:
                L.authenticate_receipt("PRODUCTION", receipt, self.ac.trusted, self.ac.RUN)
        self.assertIn("owner scoring authorization record is not valid", str(raised.exception))
        self.assertEqual(L.value_reads(), self.reads)

    def test_the_authenticated_snapshot_is_what_is_parsed_and_staged_even_if_the_file_changes_later(self):
        trusted, owner = self.ac.trusted, self.ac.root / L.REPO_PATHS["owner_authorization"]
        original = owner.read_bytes()
        trusted["_evidence_bytes"] = {"owner_authorization": original}            # the single read made in derive_trusted
        owner.write_bytes(original + b"\n")                                        # changed afterwards
        self.assertEqual(L._evidence_bytes(trusted, "owner_authorization"), original)
        self.assertEqual(L.staged_source_bytes(trusted, "owner_authorization", owner), original)
        L.authenticate_receipt("PRODUCTION", self.ac.receipt(), trusted, self.ac.RUN)          # the gate judged the authenticated bytes
        trusted["_evidence_bytes"] = {"owner_authorization": original + b"\n"}      # snapshot bytes that do not carry the trusted digest
        with self.assertRaises(L.IntegrityFailure):
            L._evidence_bytes(trusted, "owner_authorization")
        with self.assertRaises(ReceiptError):
            L.authenticate_receipt("PRODUCTION", self.ac.receipt(), trusted, self.ac.RUN)
        self.assertEqual(L.value_reads(), self.reads)

    def test_the_gate_requires_the_approval_commit_provenance_in_the_parent_and_not_in_the_confined_child(self):
        calls = []

        def refuse(raw, record):
            calls.append(record["implementation_commit"])
            raise s4_trust.TrustError("not introduced by an approval commit")
        with mock.patch.object(L, "_owner_record_provenance", refuse):
            with self.assertRaises(ReceiptError) as raised:
                L.authenticate_receipt("PRODUCTION", self.ac.receipt(), self.ac.trusted, self.ac.RUN)
            self.assertIn("approval commit", str(raised.exception))
            self.assertEqual(calls, [self.ac.IMPL])
            with mock.patch.object(L, "_CONFINED", [True]):                         # the evaluator child has no repository; the parent proved it
                L.authenticate_receipt("PRODUCTION", self.ac.receipt(), self.ac.trusted, self.ac.RUN)
            self.assertEqual(len(calls), 1)
        self.assertEqual(L.value_reads(), self.reads)

    def test_an_absent_or_unreadable_evidence_file_is_refused_never_parsed(self):
        trusted = dict(self.ac.trusted, owner_authorization_record_sha256="ABSENT")
        with self.assertRaises(L.IntegrityFailure):
            L._evidence_bytes(trusted, "owner_authorization")
        (self.ac.root / L.REPO_PATHS["owner_authorization"]).unlink()
        with self.assertRaises(L.IntegrityFailure):
            L._evidence_bytes(self.ac.trusted, "owner_authorization")

    def test_derive_trusted_reads_each_evidence_file_once_and_parses_the_same_bytes(self):
        earlier = "research/IR011-S4-readiness/final-controls/closure-001/final/amended-core-traceability-matrix-r7.json"   # committed, independent of the later evidence
        matrix = IR / earlier
        real, seen = Path.read_bytes, []

        def counting(path):
            if Path(path).name == matrix.name:
                seen.append(str(path))
            return real(path)
        with mock.patch.object(Path, "read_bytes", counting), mock.patch.object(L, "implementation_identity", lambda mode: "a" * 40), \
                mock.patch.object(L, "_implementation_matches", lambda bound, mode: True), mock.patch.dict(L.REPO_PATHS, {"traceability_matrix": earlier}):
            trusted = L.derive_trusted("PRODUCTION", L.production_roots(), locked=True, evidence="report", measure=False)
        self.assertEqual(len(seen), 1, "the matrix was read more than once")
        self.assertEqual(trusted["_evidence_bytes"]["traceability_matrix"], real(matrix))
        self.assertEqual(sha(trusted["_evidence_bytes"]["traceability_matrix"]), trusted["traceability_matrix_sha256"])
        self.assertEqual(trusted["_evidence"]["traceability_matrix"]["status"], "VALID")      # parsed from that snapshot
        self.assertNotIn("preflight", trusted["_evidence_bytes"])                              # absent evidence has no bytes
        self.assertEqual(L._mint("PRODUCTION", "S4-RUN-001", "0" * 64, trusted).trusted_sha256,
                         L._mint("PRODUCTION", "S4-RUN-001", "0" * 64, {k: v for k, v in trusted.items() if k != "_evidence_bytes"}).trusted_sha256)

    def test_the_snapshot_is_never_sent_to_the_confined_child(self):
        trusted = {**self.ac.trusted, "_evidence_bytes": {"owner_authorization": b"x"}}
        sent = s4_locked._json_safe({k: v for k, v in trusted.items() if k != "_evidence_bytes"})
        self.assertNotIn("_evidence_bytes", sent)


class CO1ApprovalProvenance(unittest.TestCase):
    """The owner record must be the file one separately reviewed approval commit added, unmodified, descending from the implementation commit."""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="co1prov-"))
        self.addCleanup(shutil.rmtree, self.base, True)
        self.repo, self.git, self.impl = make_git_repo(self.base)
        self.rel = L.REPO_PATHS["owner_authorization"]
        self.path = self.repo / self.rel
        self.raw = FC3TrustedEvidence.owner_md({"schema": s4_trust.OWNER_RECORD_SCHEMA, "implementation_commit": self.impl})
        patch = mock.patch.object(L, "IR", self.repo)
        patch.start()
        self.addCleanup(patch.stop)

    def approve(self, extra=None):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(self.raw)
        for rel, data in (extra or {}).items():
            (self.repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / rel).write_bytes(data)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "owner approval")
        return self.git("rev-parse", "HEAD").stdout.decode().strip()

    def provenance(self, raw=None, impl=None):
        return L._owner_record_provenance(raw if raw is not None else self.raw, {"implementation_commit": impl or self.impl})

    def test_the_record_introduced_by_one_approval_commit_is_accepted(self):
        approval = self.approve()
        self.assertEqual(self.provenance(), {"approval_commit": approval})
        self.assertEqual(self.provenance(self.raw.replace(b"\n", b"\r\n")), {"approval_commit": approval})   # checkout line endings do not matter

    def test_an_untracked_edited_amended_or_foreign_record_is_refused(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(self.raw)                                               # present on disk but never committed
        with self.assertRaises(s4_trust.TrustError):
            self.provenance()
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "owner approval")
        self.provenance()
        self.path.write_bytes(self.raw + b"edit\n")                                    # edited in the working tree after approval
        with self.assertRaises(s4_trust.TrustError):
            self.provenance(self.raw + b"edit\n")
        self.git("checkout", "--", self.rel)
        self.provenance()
        with self.assertRaises(s4_trust.TrustError):                                  # bytes that are not the approved blob
            self.provenance(self.raw + b"x")
        self.path.write_bytes(self.raw + b"amend\n")                                   # amended in a later commit: two commits touched it
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "amend the approved record")
        with self.assertRaises(s4_trust.TrustError):
            self.provenance(self.raw + b"amend\n")

    def test_an_approval_commit_that_also_changes_the_implementation_is_refused(self):
        self.approve(extra={"src/y.py": b"print(2)\n"})
        with self.assertRaises(s4_trust.TrustError):
            self.provenance()

    def test_a_record_binding_a_commit_that_the_approval_does_not_descend_from_is_refused(self):
        approval = self.approve()
        (self.repo / "src/z.py").write_bytes(b"print(3)\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "later implementation")
        later = self.git("rev-parse", "HEAD").stdout.decode().strip()
        self.assertNotEqual(approval, later)
        for bound in (later, "0" * 40, "not-a-commit"):
            with self.assertRaises(s4_trust.TrustError, msg=bound):
                self.provenance(impl=bound)


class CO1OperationsLock(unittest.TestCase):
    """AC-A1/AC-A3: refresh, preflight, launch and recovery exclude one another through one trusted kernel lock."""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="co1lock-"))
        self.addCleanup(shutil.rmtree, self.base, True)
        self.lock = self.base / "operations.lock"
        self.lock.write_bytes(b"")
        self.lock.chmod(0o644)

    def holder(self):
        code = ("import fcntl,sys,time; f=open(sys.argv[1]); fcntl.flock(f, fcntl.LOCK_EX); print('held', flush=True); "
                "sys.stdin.readline()")
        proc = subprocess.Popen([sys.executable, "-c", code, str(self.lock)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.assertEqual(proc.stdout.readline().strip(), "held")
        self.addCleanup(lambda: (proc.stdin.close(), proc.wait(10), proc.stdout.close()))
        return proc

    @needs_posix
    def test_a_second_operation_is_refused_while_the_lock_is_held_and_released_after(self):
        with s4_oplock.operations_lock("first", path=str(self.lock), require_root_owner=False):
            with self.assertRaises(s4_oplock.OperationsLockError):                    # another process cannot take it
                self._other_process_takes_it()
        with s4_oplock.operations_lock("after release", path=str(self.lock), require_root_owner=False):
            pass

    def _other_process_takes_it(self):
        code = ("import sys; sys.path[:0]=[sys.argv[2]]; from iracs import s4_oplock as o\n"
                "try:\n    with o.operations_lock('other', path=sys.argv[1], require_root_owner=False): print('GOT')\n"
                "except o.OperationsLockError as e: print('REFUSED', e)\n")
        out = subprocess.run([sys.executable, "-c", code, str(self.lock), str(IR / "src/python")], capture_output=True, text=True).stdout
        if out.startswith("REFUSED"):
            raise s4_oplock.OperationsLockError(out)
        self.fail(f"another process took the lock: {out}")

    @needs_posix
    def test_the_same_operation_may_nest_but_a_foreign_holder_refuses_it(self):
        with s4_oplock.operations_lock("outer", path=str(self.lock), require_root_owner=False):
            with s4_oplock.operations_lock("inner step of the same operation", path=str(self.lock), require_root_owner=False):
                pass
        self.holder()
        with self.assertRaises(s4_oplock.OperationsLockError) as raised:
            with s4_oplock.operations_lock("preflight", path=str(self.lock), require_root_owner=False):
                self.fail("entered while a foreign operation held the lock")
        self.assertIn("another operation", str(raised.exception))
        self.assertFalse(s4_oplock._HELD)

    @needs_posix
    def test_a_missing_foreign_group_writable_or_linked_lock_is_not_trusted(self):
        with self.assertRaises(s4_oplock.OperationsLockError):
            with s4_oplock.operations_lock("x", path=str(self.base / "absent.lock"), require_root_owner=False):
                pass
        self.lock.chmod(0o664)                                                       # writable by the group
        with self.assertRaises(s4_oplock.OperationsLockError):
            with s4_oplock.operations_lock("x", path=str(self.lock), require_root_owner=False):
                pass
        self.lock.chmod(0o644)
        with self.assertRaises(s4_oplock.OperationsLockError):                       # owned by this user, not root (the production rule)
            with s4_oplock.operations_lock("x", path=str(self.lock)):
                pass
        link = self.base / "link.lock"
        link.symlink_to(self.lock)
        with self.assertRaises(s4_oplock.OperationsLockError):
            with s4_oplock.operations_lock("x", path=str(link), require_root_owner=False):
                pass

    @needs_posix
    def test_launch_dry_launch_and_recovery_on_the_deployed_checkout_refuse_while_another_operation_holds_the_lock(self):
        self.holder()
        reads = L.value_reads()
        with mock.patch.object(s4_authorize, "_IN_ENTRY", [True]), mock.patch.object(L, "_is_deployed_checkout", return_value=True), mock.patch.object(s4_oplock, "LOCK_PATH", str(self.lock)), \
                mock.patch.object(s4_oplock, "REQUIRE_ROOT_OWNER", False), \
                mock.patch.object(L, "derive_trusted", side_effect=AssertionError("derived while another operation held the lock")), \
                mock.patch.object(L, "reserve_run", side_effect=AssertionError("reserved while another operation held the lock")), \
                mock.patch.object(L, "load_values", side_effect=AssertionError("value access")):
            for name, call in (("launch", lambda: L.launch("PRODUCTION", {}, "S4-RUN-001")),
                               ("dry launch", lambda: L.dry_launch("PRODUCTION", None, "S4-RUN-001")),
                               ("recovery", lambda: L.recover_interrupted(L.production_roots(), "S4-RUN-001", mode="PRODUCTION")),
                               ("receipt assembly", lambda: s4_authorize.assemble_authorized_receipt("S4-RUN-001")),
                               ("authorized launch", lambda: s4_authorize.launch_authorized("S4-RUN-001"))):
                with self.assertRaises(L.LaunchError, msg=name) as raised:
                    call()
                self.assertEqual(raised.exception.stage, "lock", name)
        self.assertEqual(L.value_reads(), reads)

    def test_a_development_tree_and_a_decoy_take_no_lock(self):
        with mock.patch.object(s4_oplock, "operations_lock", side_effect=AssertionError("lock requested")):
            with L._operation_lock("DECOY", "launch"):
                pass
            with mock.patch.object(L, "_is_deployed_checkout", return_value=False):
                with L._operation_lock("PRODUCTION", "launch"):
                    pass


class CO2PreflightAdmission(unittest.TestCase):
    """AC-A2: the registered run, the zero-activity boundary, the operator denial and the deployment identity are admission rules, and the producer
    cannot publish a report as admission evidence unless the launcher's own predicate accepts the completed bytes."""

    def setUp(self):
        self.ac = AC1ActivatedScoringGate()
        self.ac.setUp()
        self.addCleanup(self.ac.doCleanups)
        self.builder = self.ac.load_builder()
        self.fc = FC3TrustedEvidence()

    def verdict_inputs(self):
        report, trusted = self.fc.good_preflight()
        trusted = {**trusted, "execution_environment_sha256": report["bindings"]["execution_environment_sha256"], "execution_package_sha256": "f" * 64}
        return report, trusted

    def test_probe_two_a_report_for_another_run_with_computation_outside_the_dry_boundary_is_refused(self):
        report, trusted = self.fc.good_preflight()
        report["run_id_checked"] = "S4-RUN-999"
        report["boundary"]["bootstrap_run"] = True
        report["boundary"]["census_rerun"] = True
        with self.assertRaises(s4_trust.TrustError):                                     # the audit's invented report, refused after the repair
            self.fc.preflight_check(report, trusted)
        for name, change in (("run", lambda r: r.update(run_id_checked="S4-RUN-999")),
                             ("bootstrap", lambda r: r["boundary"].update(bootstrap_run=True)),
                             ("census", lambda r: r["boundary"].update(census_rerun=True))):
            report, trusted = self.fc.good_preflight()
            change(report)
            with self.assertRaises(s4_trust.TrustError, msg=name):
                self.fc.preflight_check(report, trusted)

    def test_the_producer_applies_the_launchers_admission_predicate_to_the_completed_bytes(self):
        report, trusted = self.verdict_inputs()
        self.assertIsNone(self.builder.admission_verdict(canonical(report), trusted))
        report["checks"]["deployment"]["denial"]["paths"][0]["denied"] = False
        refusal = self.builder.admission_verdict(canonical(report), trusted)
        self.assertIn("operator", refusal)
        report, trusted = self.verdict_inputs()
        report["run_id_checked"] = "S4-RUN-999"
        self.assertIn("registered run", self.builder.admission_verdict(canonical(report), trusted))

    def test_the_producers_deployment_pass_includes_the_operator_denial(self):
        import types
        fake_pwd = types.SimpleNamespace(getpwnam=lambda name: types.SimpleNamespace(pw_uid=1000, pw_gid=1000))
        roots = L.Roots(Path("/a"), Path("/b"), Path("/c"), None, Path("/d"))
        env = {"admission": "FIXED_ROOTS", "deployment": {"service_account": {"name": "iracs-s4"}}}
        for denied, expected in ((True, True), (False, False)):
            with mock.patch.dict(sys.modules, {"pwd": fake_pwd}), mock.patch.dict(os.environ, {"IRACS_OPERATOR": "gary"}), \
                    mock.patch("iracs.s4_deploy.denial_report", return_value={"all_denied": denied, "paths": []}):
                block = self.builder.deployment_block(roots, True, env)
            self.assertIs(block["operator_denied"], denied)
            self.assertIs(block["passed"], expected, "a PASS deployment block must include the operator denial")

    @needs_posix
    def test_the_service_authority_transfer_streams_only_a_private_regular_file_with_the_printed_digest(self):
        import io
        import types
        home = self.ac.root / "svc-home"
        home.mkdir(mode=0o700)
        body = b'{"status":"PASS"}\n'
        target = home / self.builder.PREFLIGHT_NAME
        target.write_bytes(body)
        target.chmod(0o600)

        def emit(expected):
            buffer = io.BytesIO()
            with mock.patch.object(self.builder, "service_home", return_value=home), \
                    mock.patch.object(self.builder.sys, "stdout", types.SimpleNamespace(buffer=buffer)):
                self.builder.emit_preflight(expected)
            return buffer.getvalue()
        self.assertEqual(emit(sha(body)), body)
        with self.assertRaises(SystemExit):
            emit("0" * 64)                                                               # not the digest the preflight printed
        with self.assertRaises(SystemExit):
            emit("not-a-digest")
        target.chmod(0o664)                                                              # writable by the group
        with self.assertRaises(SystemExit):
            emit(sha(body))
        target.chmod(0o600)
        os.link(target, home / "second-name")                                            # two names
        with self.assertRaises(SystemExit):
            emit(sha(body))
        os.unlink(home / "second-name")
        moved = home / "real.json"
        target.rename(moved)
        target.symlink_to(moved)                                                         # a link is never followed
        with self.assertRaises(SystemExit):
            emit(sha(body))
        target.unlink()
        with self.assertRaises(SystemExit):
            emit(sha(body))                                                              # missing

    def test_a_completed_report_that_the_launcher_would_refuse_is_kept_as_not_admission_and_never_published(self):
        import types
        home = self.ac.root / "svc-home"
        home.mkdir(mode=0o700)
        trusted = {**self.ac.trusted, "execution_environment_sha256": "e" * 64, "execution_package_sha256": "f" * 64, "_package_files": [],
                   "_evidence": {}, "value_contract": "x"}
        status = {"g1_lineage": {"status": "VALID"}}
        dry = {"value_files_read": 0, "evidence_status": status, "environment": {"admission": "FIXED_ROOTS"},
               "trusted_expectations": {}, "decision_inputs": {"evaluator_decision_phase_equals_the_authenticated_seal": True},
               "value_manifest": {"bytes_read": 0, "ordered_calendar": True}, "guard_projection": {"statuses": {"R0": ["ADEQUATE"]}}}
        probes = {"passed": True, "denied": 3, "unexpected_allowed": 0, "failed": 0, "decoy_only": True}
        deployment = {"passed": True, "operator_denied": True, "admission": "FIXED_ROOTS"}
        roots = L.Roots(Path("/a"), Path("/b"), Path("/c"), None, Path("/d"))
        import contextlib
        for verdict, published in ((None, True), ("a contradictory field", False)):
            run_home = home / ("ok" if published else "refused")
            run_home.mkdir()
            with mock.patch.object(self.builder.sys, "platform", "linux"), mock.patch.object(L, "_operation_lock", lambda *a: contextlib.nullcontext()), \
                    mock.patch.object(L, "dry_launch", return_value=dry), mock.patch.object(L, "derive_trusted", return_value=trusted), \
                    mock.patch.object(L, "_is_fixed", return_value=True), mock.patch.object(self.builder, "probes", return_value=probes), \
                    mock.patch.object(self.builder, "deployment_block", return_value=deployment), \
                    mock.patch.object(self.builder, "service_home", return_value=run_home), \
                    mock.patch.object(self.builder, "admission_verdict", return_value=verdict):
                if published:
                    out = self.builder.preflight(roots)
                    self.assertEqual(out["admission"], "FIXED_ROOTS")
                    self.assertTrue((run_home / self.builder.PREFLIGHT_NAME).is_file())
                else:
                    with self.assertRaises(SystemExit) as raised:
                        self.builder.preflight(roots)
                    self.assertIn("not admission evidence", str(raised.exception))
                    names = sorted(p.name for p in run_home.iterdir())
                    self.assertEqual(len(names), 1)
                    self.assertTrue(names[0].startswith("fixed-roots-preflight-NOT-ADMISSION-"), names)
                    self.assertFalse((run_home / self.builder.PREFLIGHT_NAME).exists())
        del types


class CO5ServiceEntry(unittest.TestCase):
    """AC-A5: the one restricted invocation. Pure checks on invented arguments; nothing is launched."""

    def setUp(self):
        self.spec = L.production_spec()
        account = self.spec["service_account"]
        self.good = dict(spec=self.spec, euid=account["uid"], egid=account["gid"], stdin_is_tty=False, isolated=True, realpath=lambda p: p,
                         entry_file=Path(self.spec["code"]) / "strategies/iracs/tools/s4_service_entry.py")
        self.env = {"HOME": account["home"], "PATH": "/usr/bin", "LANG": "C"}

    def check(self, argv=None, env=None, **over):
        args = {**self.good, **over}
        return s4_authorize.check_entry(argv or ["entry", "assemble", L.REGISTERED_RUN_ID], env if env is not None else self.env, **args)

    def test_exactly_one_command_for_the_registered_run_from_the_deployed_checkout_as_the_service_account_is_accepted(self):
        self.assertEqual(self.check(), ("assemble", "S4-RUN-001"))
        self.assertEqual(self.check(["entry", "launch", "S4-RUN-001"]), ("launch", "S4-RUN-001"))
        self.assertEqual(self.check(["entry", "bindings", "S4-RUN-001"]), ("bindings", "S4-RUN-001"))

    def test_every_other_invocation_is_refused(self):
        account = self.spec["service_account"]
        cases = {
            "no command": dict(argv=["entry"]), "unknown command": dict(argv=["entry", "reserve", "S4-RUN-001"]),
            "another run": dict(argv=["entry", "launch", "S4-RUN-002"]), "extra argument": dict(argv=["entry", "launch", "S4-RUN-001", "--roots=/x"]),
            "a roots argument": dict(argv=["entry", "launch", "/tmp/runs"]), "a receipt path": dict(argv=["entry", "launch", "S4-RUN-001", "/tmp/r.json"]),
            "root": dict(euid=0, egid=0), "another account": dict(euid=1000, egid=1000), "wrong group": dict(egid=1000),
            "not the deployed code": dict(entry_file=Path("/home/gary/repo/strategies/iracs/tools/s4_service_entry.py")),
            "a link into the code": dict(realpath=lambda p: Path("/elsewhere/s4_service_entry.py")),
            "a terminal": dict(stdin_is_tty=True), "not isolated": dict(isolated=False),
            "other home": dict(env={**self.env, "HOME": "/home/gary"}),
            "python path": dict(env={**self.env, "PYTHONPATH": "/tmp/evil"}), "python startup": dict(env={**self.env, "PYTHONSTARTUP": "/tmp/s.py"}),
            "loader": dict(env={**self.env, "LD_PRELOAD": "/tmp/x.so"}), "git config": dict(env={**self.env, "GIT_CONFIG_GLOBAL": "/tmp/g"}),
            "operator variable": dict(env={**self.env, "IRACS_OPERATOR": "gary"}), "roots variable": dict(env={**self.env, "IRACS_ROOTS": "/tmp"}),
        }
        for name, over in cases.items():
            with self.assertRaises(s4_authorize.AuthorizeError, msg=name):
                self.check(**over)
        self.assertEqual(account["name"], "iracs-s4")

    def test_the_production_helpers_refuse_direct_invocation_outside_the_entry(self):
        with mock.patch.object(L, "derive_trusted", side_effect=AssertionError("derived")), mock.patch.object(L, "launch", side_effect=AssertionError("launched")):
            for name, call in (("bindings", lambda: s4_authorize.report_bindings("S4-RUN-001")),
                               ("assemble", lambda: s4_authorize.assemble_authorized_receipt("S4-RUN-001")),
                               ("launch", lambda: s4_authorize.launch_authorized("S4-RUN-001"))):
                with self.assertRaises(s4_authorize.AuthorizeError, msg=name) as raised:
                    call()
                self.assertIn("restricted service entry", str(raised.exception))
        self.assertFalse(s4_authorize._IN_ENTRY[0])
        with mock.patch.object(s4_authorize, "assemble_authorized_receipt", lambda run: {"in_entry": s4_authorize._IN_ENTRY[0]}):
            self.assertTrue(s4_authorize.run_entry(["entry", "assemble", "S4-RUN-001"], self.env, **self.good)["in_entry"])
        self.assertFalse(s4_authorize._IN_ENTRY[0])                                       # reset even though the command raised or returned

    def test_the_entry_runs_the_one_command_and_reports_outcome_free_identities_only(self):
        seen = []
        with mock.patch.object(s4_authorize, "report_bindings", lambda run: seen.append(("bindings", run)) or {"bindings": {"k": "v"}}), \
                mock.patch.object(s4_authorize, "assemble_authorized_receipt", lambda run: seen.append(("assemble", run)) or {"receipt_sha256": "1" * 64}), \
                mock.patch.object(s4_authorize, "launch_authorized", lambda run: seen.append(("launch", run)) or
                                  {"run_dir": "/srv/iracs-s4/runs/S4-RUN-001", "seal": {"seal_identity_sha256": "2" * 64, "outcome": "SECRET"},
                                   "result": {"verdict": "SECRET"}}):
            first = s4_authorize.run_entry(["entry", "assemble", "S4-RUN-001"], self.env, **self.good)
            second = s4_authorize.run_entry(["entry", "launch", "S4-RUN-001"], self.env, **self.good)
            report = s4_authorize.run_entry(["entry", "bindings", "S4-RUN-001"], self.env, **self.good)
            with self.assertRaises(s4_authorize.AuthorizeError):
                s4_authorize.run_entry(["entry", "launch", "S4-RUN-009"], self.env, **self.good)
        self.assertEqual(seen, [("assemble", "S4-RUN-001"), ("launch", "S4-RUN-001"), ("bindings", "S4-RUN-001")])
        self.assertEqual(report, {"command": "bindings", "run_id": "S4-RUN-001", "bindings": {"k": "v"}})
        self.assertEqual(second, {"command": "launch", "run_id": "S4-RUN-001", "run_dir": "/srv/iracs-s4/runs/S4-RUN-001", "seal_identity_sha256": "2" * 64})
        self.assertNotIn("SECRET", json.dumps([first, second]))


class CO5SyntheticHandoff(unittest.TestCase):
    """AC-A5 and AC-A1 together, end to end on invented material: an approval commit, the record, independently derived expectations, the assembled
    canonical receipt, its private delivery to the service home, and the launcher's own receipt gate. The authorization is invented here and
    authorizes nothing: no deployment, no value file and no run exists."""

    RUN = "S4-RUN-001"

    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="co5-"))
        self.addCleanup(shutil.rmtree, self.base, True)
        self.repo, self.git, self.impl = make_git_repo(self.base)
        self.home = self.base / "home"
        self.home.mkdir(mode=0o700)
        self.reads = L.value_reads()
        for patch in (mock.patch.object(s4_authorize, "_IN_ENTRY", [True]), mock.patch.object(L, "IR", self.repo), mock.patch.object(L, "_implementation_matches", lambda bound, mode: bound == self.impl),
                      mock.patch.object(L, "reserve_run", side_effect=AssertionError("a run was reserved")),
                      mock.patch.object(L, "load_values", side_effect=AssertionError("a value file was read"))):
            patch.start()
            self.addCleanup(patch.stop)
        self.trusted = {key: f"{i + 1:064x}" for i, key in enumerate(L.BINDING_KEYS)}
        self.trusted.update(implementation_commit=self.impl, field_scope_sha256=L.FIELD_SCOPE_SHA256, _files={"owner_authorization": L.REPO_PATHS["owner_authorization"]})
        self.ok = lambda commit: commit == self.impl

    def fresh(self):
        """A new repository (new implementation commit) for a case that needs its own approval history."""
        def writable(func, path, _exc):
            os.chmod(path, 0o700)
            func(path)
        shutil.rmtree(self.repo, onerror=writable)
        for leftover in list(self.home.iterdir()):
            leftover.unlink()
        self.repo, self.git, self.impl = make_git_repo(self.base)
        self.trusted["implementation_commit"] = self.impl

    def approve(self, **over):
        bound = {k: self.trusted[k] for k in L.BINDING_KEYS if k != "owner_authorization_record_sha256"}
        record = {"schema": s4_trust.OWNER_RECORD_SCHEMA, "authority": "PROJECT_OWNER", "approval": "EXPLICIT_OWNER_WRITTEN_APPROVAL",
                  "run_id": self.RUN, "single_run": True, "grants": list(L.GRANTS), "field_scope_sha256": L.FIELD_SCOPE_SHA256, **bound}
        record.update(over)
        raw = FC3TrustedEvidence.owner_md(record)
        path = self.repo / L.REPO_PATHS["owner_authorization"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        self.trusted["owner_authorization_record_sha256"] = sha(raw)
        return raw

    def commit_approval(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "owner approval")

    def assemble(self, trusted=None, run=None):
        return s4_authorize.assemble_from_trusted(trusted or self.trusted, run or self.RUN, self.home, implementation_ok=self.ok)

    @needs_posix
    def test_the_complete_handoff_from_the_approval_commit_to_the_launchers_receipt_gate(self):
        self.approve()
        self.commit_approval()
        done = self.assemble()
        target = s4_authorize.receipt_path(self.home, self.RUN)
        self.assertEqual(done["receipt"], str(target))
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        receipt = s4_authorize.load_receipt(self.home, self.RUN)
        self.assertEqual((receipt["status"], receipt["run_id"], receipt["grants"]), ("AUTHORIZED", self.RUN, list(L.GRANTS)))
        self.assertEqual(receipt["authorization"]["authorization_record_sha256"], self.trusted["owner_authorization_record_sha256"])
        self.assertEqual(target.read_bytes(), canonical(receipt))
        gate = []

        def launcher(mode, receipt, run_id):
            gate.append(L.authenticate_receipt(mode, receipt, self.trusted, run_id, implementation_ok=self.ok))      # the launcher's real gate
            return {"run_dir": "invented", "seal": {"seal_identity_sha256": "9" * 64}}
        with mock.patch.object(L, "_is_deployed_checkout", return_value=False):
            out = s4_authorize.launch_authorized(self.RUN, launcher=launcher, home=self.home)
        self.assertEqual(out["run_dir"], "invented")
        self.assertEqual((gate[0].mode, gate[0].run_id), ("PRODUCTION", self.RUN))
        self.assertEqual(L.value_reads(), self.reads)

    def test_without_the_owners_record_or_with_an_unreviewed_one_nothing_is_assembled(self):
        absent = {**self.trusted, "owner_authorization_record_sha256": "ABSENT"}
        with self.assertRaises(s4_authorize.AuthorizeError):
            self.assemble(absent)
        self.approve()                                                                     # on disk, never committed: no approval commit
        with self.assertRaises(s4_authorize.AuthorizeError):
            self.assemble()
        self.commit_approval()
        self.assemble()
        self.assertEqual([p.name for p in self.home.iterdir()], [f"authorized-receipt-{self.RUN}.json"])
        self.assertEqual(L.value_reads(), self.reads)

    def test_a_record_for_another_run_scope_or_binding_and_an_unregistered_run_are_refused(self):
        cases = {"another run": {"run_id": "S4-RUN-002"}, "not single run": {"single_run": False}, "widened grants": {"grants": [*L.GRANTS, "ALL"]},
                 "another scope": {"field_scope_sha256": "0" * 64}, "not the owner": {"authority": "REVIEWER"},
                 "implied approval": {"approval": "IMPLIED"}, "another package": {"execution_package_sha256": "9" * 64},
                 "another matrix": {"traceability_matrix_sha256": "9" * 64}}
        for name, over in cases.items():
            self.fresh()
            self.approve(**over)
            self.commit_approval()
            with self.assertRaises(s4_authorize.AuthorizeError, msg=name):
                self.assemble()
            self.assertEqual(list(self.home.iterdir()), [], name)
        self.fresh()
        self.approve()
        self.commit_approval()
        self.assemble()                                                                    # the control: the same fixture, unaltered, is accepted
        with self.assertRaises(s4_authorize.AuthorizeError):
            self.assemble(run="S4-RUN-002")

    def test_a_record_whose_bytes_changed_after_the_expectations_were_derived_assembles_nothing(self):
        self.approve()
        self.commit_approval()
        path = self.repo / L.REPO_PATHS["owner_authorization"]
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaises(s4_authorize.AuthorizeError):
            self.assemble()
        self.assertEqual(list(self.home.iterdir()), [])

    @needs_posix
    def test_the_assembled_receipt_is_create_only_private_canonical_and_authenticated_on_load(self):
        self.approve()
        self.commit_approval()
        self.assemble()
        target = s4_authorize.receipt_path(self.home, self.RUN)
        before = target.read_bytes()
        with self.assertRaises(s4_authorize.AuthorizeError):
            self.assemble()                                                                # never replaced
        self.assertEqual(target.read_bytes(), before)
        receipt = json.loads(before)
        target.chmod(0o644)
        with self.assertRaises(s4_authorize.AuthorizeError):                              # readable by others
            s4_authorize.load_receipt(self.home, self.RUN)
        target.chmod(0o600)
        target.write_bytes(json.dumps(receipt, indent=2).encode())                         # not the canonical bytes
        with self.assertRaises(s4_authorize.AuthorizeError):
            s4_authorize.load_receipt(self.home, self.RUN)
        edited = json.loads(before)
        edited["bindings"]["preflight_sha256"] = "f" * 64                                  # canonical, but another binding: the gate refuses it
        edited["receipt_identity_sha256"] = receipt_identity({k: v for k, v in edited.items() if k != "receipt_identity_sha256"})
        target.write_bytes(canonical(edited))
        loaded = s4_authorize.load_receipt(self.home, self.RUN)
        with self.assertRaises(ReceiptError):
            L.authenticate_receipt("PRODUCTION", loaded, self.trusted, self.RUN, implementation_ok=self.ok)
        target.unlink()
        other = self.base / "elsewhere.json"
        other.write_bytes(before)
        other.chmod(0o600)
        target.symlink_to(other)                                                           # a link is never followed
        with self.assertRaises(s4_authorize.AuthorizeError):
            s4_authorize.load_receipt(self.home, self.RUN)
        self.assertEqual(L.value_reads(), self.reads)

    def test_the_bindings_report_lists_only_identities_and_the_statuses_of_the_evidence(self):
        self.approve()
        self.commit_approval()
        with mock.patch.object(L, "production_roots", return_value=L.Roots(Path("/r6"), Path("/v"), Path("/r"), None, Path("/w"))), \
                mock.patch.object(L, "_check_fixed_roots"), \
                mock.patch.object(L, "_load_context_and_trusted", return_value={**self.trusted, "_evidence": {"preflight": {"status": "ABSENT"}}}) as derived:
            out = s4_authorize.report_bindings(self.RUN)
        self.assertEqual(derived.call_args.kwargs.get("evidence"), "report")                  # reported, not enforced: usable before the record exists
        self.assertEqual(set(out["bindings"]), set(L.BINDING_KEYS))
        self.assertEqual(out["evidence_status"], {"preflight": "ABSENT"})
        self.assertEqual(out["grants"], list(L.GRANTS))
        with self.assertRaises(s4_authorize.AuthorizeError):
            s4_authorize.report_bindings("S4-RUN-002")
        self.assertEqual(L.value_reads(), self.reads)

    def test_the_launch_command_refuses_an_unregistered_run_before_it_looks_for_a_receipt(self):
        with self.assertRaises(s4_authorize.AuthorizeError):
            s4_authorize.launch_authorized("S4-RUN-002", launcher=lambda *a: self.fail("launched"), home=self.home)
        with self.assertRaises(s4_authorize.AuthorizeError):                              # no receipt exists yet
            s4_authorize.launch_authorized(self.RUN, launcher=lambda *a: self.fail("launched"), home=self.home)


# ---------------------------------------------------------------------------------------------------------------------------------
# Owner-side shell scripts, rehearsed as written on an invented tree (a non-root user, no real deployment, no value file). The scripts refuse the
# rehearsal settings as root, so the production path cannot be influenced by them.
# ---------------------------------------------------------------------------------------------------------------------------------
DEPLOY_DIR = IR / "research/IR011-S4-readiness/final-controls/closure-001/deployment"
needs_shell = unittest.skipUnless(sys.platform == "linux" and shutil.which("bash") and shutil.which("git") and shutil.which("flock"),
                                  "LINUX: bash, git and flock")


def hold_lock(testcase, lock: Path):
    code = "import fcntl,sys; f=open(sys.argv[1]); fcntl.flock(f, fcntl.LOCK_EX); print('held', flush=True); sys.stdin.readline()"
    proc = subprocess.Popen([sys.executable, "-c", code, str(lock)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    testcase.assertEqual(proc.stdout.readline().strip(), "held")
    testcase.addCleanup(lambda: (proc.stdin.close(), proc.wait(10), proc.stdout.close()))
    return proc


class ShellRehearsal(unittest.TestCase):
    """Common invented deployment: an owner clone with three commits, a deployed checkout at the first, the layout directories and a lock."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="co3-"))
        self.addCleanup(self.rmtree, self.root)
        (self.root / "tmp").mkdir()
        self.srv = self.root / "srv"
        self.src = self.root / "owner-clone"
        self.reports = 0
        self.lock = self.root / "operations.lock"
        self.make_source()
        self.make_deployment(self.c1)

    @staticmethod
    def rmtree(path):
        def writable(func, p, _exc):
            os.chmod(p, 0o700)
            func(p)
        shutil.rmtree(path, onerror=writable)

    def git(self, repo, *args):
        done = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false", *args],
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.strip()

    def commit(self, message, files):
        for rel, data in files.items():
            path = self.src / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.git(self.src, "add", "-A")
        self.git(self.src, "commit", "-q", "-m", message)
        return self.git(self.src, "rev-parse", "HEAD")

    def make_source(self):
        self.src.mkdir()
        self.git(self.src, "init", "-q")
        self.c1 = self.commit("c1", {"strategies/iracs/src/a.py": b"A = 1\n", "strategies/iracs/tools/b.py": b"B = 1\n", "docs/n.md": b"one\n"})
        self.c2 = self.commit("c2 documents only", {"docs/n.md": b"two\n"})
        self.c3 = self.commit("c3 implementation", {"strategies/iracs/src/a.py": b"A = 2\n"})

    def make_deployment(self, commit):
        self.srv.mkdir()
        subprocess.run(["git", "clone", "-q", "--no-local", "--no-hardlinks", str(self.src), str(self.srv / "code")], check=True, capture_output=True)
        self.git(self.srv / "code", "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", commit)
        self.git(self.srv / "code", "remote", "remove", "origin")
        for name in ("inputs/run006", "inputs/values", "runs", "work", "home"):
            (self.srv / name).mkdir(parents=True)
        for i in range(151):
            (self.srv / "inputs/run006" / f"f{i}").write_bytes(b"x")
        for i in range(148):
            (self.srv / "inputs/values" / f"v{i}").write_bytes(b"x")
        self.lock.write_bytes(b"")
        self.lock.chmod(0o644)
        os.chmod(self.srv / "code", 0o755)

    def head(self):
        return self.git(self.srv / "code", "rev-parse", "HEAD")

    def stub(self, name, body):
        path = self.root / name
        path.write_text(body)
        return path

    def run_script(self, script, *args, apply=False, tool=None, extra=None):
        self.reports += 1
        out = self.root / f"report-{self.reports}.txt"
        env = {"PATH": os.environ["PATH"], "IRACS_REHEARSAL_ROOT": str(self.root), "APPLY": "1" if apply else "0", **(extra or {})}
        if tool:
            env["IRACS_REHEARSAL_TOOL"] = str(tool)
        done = subprocess.run(["bash", str(DEPLOY_DIR / script), str(out), *map(str, args)], env=env, capture_output=True, text=True, timeout=300)
        text = out.read_text() if out.exists() else ""
        return done.returncode, text, done.stdout + done.stderr


@needs_shell
class CO3RefreshRehearsal(ShellRehearsal):
    """AC-A3: checked statuses, trusted source, controlled environment, shared lock, pre-mutation checks, staged swap, fail-closed rollback."""

    SCRIPT = "owner-refresh-code-r2.sh"
    PASS_TOOL = "#!/bin/bash\necho 'selftest ok'\nexit 0\n"

    def refresh(self, commit, *, apply=True, tool="pass", source=None):
        stub = self.stub("selftest.sh", self.PASS_TOOL if tool == "pass" else "#!/bin/bash\necho 'selftest FAILED'\nexit 1\n")
        return self.run_script(self.SCRIPT, commit, source or self.src, apply=apply, tool=stub)

    def refused_unchanged(self, rc, text, code=3, fragment=None):
        self.assertEqual(rc, code, text)
        self.assertEqual(self.head(), self.c1)
        self.assertFalse((self.srv / ".code-new").exists())
        self.assertEqual([p.name for p in self.root.glob("srv.*")], [])
        self.assertNotIn("RESULT: deployed checkout refreshed", text)
        if fragment:
            self.assertIn(fragment, text)

    def test_the_dry_run_checks_everything_and_changes_nothing(self):
        rc, text, _ = self.refresh(self.c2, apply=False)
        self.assertEqual(rc, 0, text)
        self.assertIn("RESULT: dry run passed; nothing changed", text)
        self.assertIn("IMPLEMENTATION PATHS CHANGED: no", text)
        self.assertIn("PASS current: working tree clean", text)
        self.assertEqual(self.head(), self.c1)
        self.assertEqual([p.name for p in self.root.glob("srv.*")], [])

    def test_a_refresh_stages_verifies_swaps_and_keeps_the_previous_tree(self):
        rc, text, _ = self.refresh(self.c3)
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.head(), self.c3)
        self.assertIn("IMPLEMENTATION PATHS CHANGED: yes", text)
        self.assertIn("RESULT: deployed checkout refreshed to", text)
        self.assertIn("DEPLOYMENT STATE: REFRESHED", text)
        previous = self.root / f"srv.previous-{self.c1[:12]}"
        self.assertEqual(self.git(previous, "rev-parse", "HEAD"), self.c1)
        self.assertEqual(sorted(p.name for p in self.srv.iterdir()), ["code", "home", "inputs", "runs", "work"])
        self.assertFalse(self.git(self.srv / "code", "remote"))                       # the deployed checkout records no source
        self.assertFalse(self.git(self.srv / "code", "status", "--porcelain"))
        with open(self.lock) as handle:                                                # the lock is released afterwards
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_every_precondition_refuses_before_anything_changes(self):
        code, srv = self.srv / "code", self.srv
        cases = [
            ("a dirty deployed tree", lambda: (code / "stray.txt").write_text("x"), lambda: (code / "stray.txt").unlink(), "working tree clean"),
            ("a non-empty work area", lambda: (srv / "work/leftover").write_text("x"), lambda: (srv / "work/leftover").unlink(), "work area empty"),
            ("a reserved run", lambda: (srv / "runs/.reserved-S4-RUN-001").write_text("x"), lambda: (srv / "runs/.reserved-S4-RUN-001").unlink(),
             "no run reserved or present"),
            ("an extra deployment entry", lambda: (srv / "extra").mkdir(), lambda: (srv / "extra").rmdir(), "deployment root holds only its layout"),
            ("a group-writable source", lambda: os.chmod(self.src, 0o775), lambda: os.chmod(self.src, 0o755), "writable by group or others"),
        ]
        for name, setup, undo, fragment in cases:
            with self.subTest(name):
                setup()
                rc, text, _ = self.refresh(self.c2)
                self.refused_unchanged(rc, text, fragment=fragment)
                undo()
        with self.subTest("a stale previous directory"):
            stale = self.root / f"srv.previous-{self.c1[:12]}"
            stale.mkdir()
            rc, text, _ = self.refresh(self.c2)
            self.assertEqual(rc, 3, text)
            self.assertEqual(self.head(), self.c1)
            self.assertIn("no earlier previous-code directory", text)
            stale.rmdir()

    def test_a_busy_operations_lock_refuses_the_refresh_and_nothing_overlaps(self):
        proc = hold_lock(self, self.lock)                                              # a preflight, launch or recovery is running
        rc, text, _ = self.refresh(self.c2)
        self.refused_unchanged(rc, text, fragment="holds the operations lock")
        proc.stdin.write("\n")
        proc.stdin.flush()
        proc.wait(10)
        rc, text, _ = self.refresh(self.c2)
        self.assertEqual(rc, 0, text)

    def test_bad_commits_and_sources_are_refused(self):
        for name, commit, fragment in (("not hex", "main", "not a 40-hex"), ("unknown", "0" * 40, "could not be fetched"),
                                       ("already deployed", self.c1, "already at")):
            with self.subTest(name):
                self.refused_unchanged(*self.refresh(commit)[:2], fragment=fragment)
        with self.subTest("source is a link"):
            link = self.root / "clone-link"
            link.symlink_to(self.src)
            self.refused_unchanged(*self.refresh(self.c2, source=link)[:2], fragment="not a real git clone")
        with self.subTest("source is not absolute"):
            self.refused_unchanged(*self.refresh(self.c2, source="owner-clone")[:2], fragment="not an absolute path")
        with self.subTest("the checkout never moves backward"):
            self.assertEqual(self.refresh(self.c2)[0], 0)
            rc, text, _ = self.refresh(self.c1)
            self.assertEqual(rc, 3, text)
            self.assertRegex(text, "not an ancestor|not in the target's history")
            self.assertEqual(self.head(), self.c2)

    def test_an_existing_report_is_never_overwritten(self):
        stub = self.stub("selftest.sh", self.PASS_TOOL)
        out = self.root / "fixed-report.txt"
        out.write_text("evidence")
        done = subprocess.run(["bash", str(DEPLOY_DIR / self.SCRIPT), str(out), self.c2, str(self.src)],
                              env={"PATH": os.environ["PATH"], "IRACS_REHEARSAL_ROOT": str(self.root), "IRACS_REHEARSAL_TOOL": str(stub)},
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 2)
        self.assertEqual(out.read_text(), "evidence")
        self.assertEqual(self.head(), self.c1)

    def test_a_failing_status_command_is_a_failure_not_an_empty_clean_result(self):
        (self.srv / "code/.git/index").write_bytes(b"not an index")                  # `git status` now fails: the old script read "no output" as clean
        rc, text, _ = self.refresh(self.c2)
        self.refused_unchanged(rc, text, fragment="FAIL current: working tree clean")
        self.assertNotIn("PASS current: working tree clean", text)

    def test_a_failed_self_test_rolls_back_to_the_verified_previous_tree(self):
        rc, text, _ = self.refresh(self.c2, tool="fail")
        self.assertEqual(rc, 3, text)
        self.assertEqual(self.head(), self.c1)                                         # restored
        self.assertIn(f"ROLLED BACK to {self.c1} and verified", text)
        self.assertIn("RESULT: REFRESH FAILED", text)
        self.assertNotIn("RESULT: deployed checkout refreshed", text)
        self.assertEqual(self.git(self.root / f"srv.failed-refresh-{self.c2[:12]}", "rev-parse", "HEAD"), self.c2)   # the failed tree is preserved
        self.assertEqual(sorted(p.name for p in self.srv.iterdir()), ["code", "home", "inputs", "runs", "work"])

    def test_a_staged_tree_that_breaks_an_invariant_never_reaches_the_live_path(self):
        (self.src / "strategies/iracs/src/link").symlink_to("a.py")
        self.git(self.src, "add", "-A")
        self.git(self.src, "commit", "-q", "-m", "c5 adds a symlink")
        c5 = self.git(self.src, "rev-parse", "HEAD")
        rc, text, _ = self.refresh(c5)
        self.assertEqual(rc, 3, text)
        self.assertIn("FAIL staged: no symlink", text)
        self.assertEqual(self.head(), self.c1)
        self.assertFalse((self.srv / ".code-new").exists())
        self.assertIn("the live checkout was not touched", text)


@needs_shell
class CO4PreflightRehearsal(ShellRehearsal):
    """AC-A4: service-authority transfer, strict validation, exclusive publication, and no success after a failed command or postcondition."""

    SCRIPT = "owner-run-fixed-roots-preflight-r2.sh"

    def report(self, **over):
        report = {"schema": "IRACS-IR011-S4-LOCKED-PREFLIGHT-1", "status": "PASS", "mode": "PRODUCTION", "admission": "FIXED_ROOTS",
                  "value_files_read": 0, "run_id_checked": "S4-RUN-001",
                  "boundary": {"value_files_opened": 0, "scoring_started": False, "outcomes_classified": False, "bootstrap_run": False, "census_rerun": False},
                  "bindings": {"implementation_commit": self.c1},
                  "checks": {k: {"passed": True} for k in ("trusted_expectations", "decision_inputs", "value_manifest", "guard_projection", "g1_lineage",
                                                           "confinement_probes", "environment", "package")}}
        report["checks"]["deployment"] = {"passed": True, "operator_denied": True, "admission": "FIXED_ROOTS",
                                          "denial": {"all_denied": True, "paths": [{"root": r, "denied": True} for r in ("run006", "values", "runs", "work")]}}
        report.update(over)
        return report

    def tool(self, mode="ok", report=None):
        body = json.dumps(report or self.report(), sort_keys=True, indent=1) + "\n"
        return self.stub("tool.py", f'''# stub of tools/s4_final_controls.py for the rehearsal; mentions admission_verdict so the script's presence check passes
import hashlib, json, os, sys
MODE = {mode!r}
BODY = {body!r}
home = os.environ["HOME"]
target = os.path.join(home, "fixed-roots-preflight.json")
if sys.argv[5] == "preflight":
    if MODE == "tool_fails":
        print("STOP: the locked preflight did not pass"); sys.exit(1)
    if MODE == "not_admission":
        open(os.path.join(home, "fixed-roots-preflight-NOT-ADMISSION-0123456789abcdef.json"), "w").write(BODY); print("STOP: not admission evidence"); sys.exit(1)
    open(target, "x").write(BODY)
    os.makedirs(os.path.join(home, "preflight-probes"), exist_ok=True)
    if MODE == "leaves_a_run":
        os.makedirs(os.path.join(os.path.dirname(home), "runs", ".reserved-S4-RUN-001"))
    print(json.dumps({{"admission": "FIXED_ROOTS", "preflight_sha256": hashlib.sha256(BODY.encode()).hexdigest()}}))
elif sys.argv[5] == "emit-preflight":
    if MODE == "emit_fails":
        sys.exit(1)
    data = open(target, "rb").read()
    sys.stdout.buffer.write(data + (b"x" if MODE == "digest_mismatch" else b""))
''')

    def preflight(self, *, apply=True, dest=None, tool=None, operator="nobody-else", commit=None):
        dest = dest or (self.root / "repo-copy" / "fixed-roots-preflight.json")
        dest.parent.mkdir(exist_ok=True)
        return self.run_script(self.SCRIPT, operator, commit or self.c1, dest, apply=apply, tool=tool or self.tool()), dest

    def setUp(self):
        super().setUp()
        import pwd
        self.me = pwd.getpwuid(os.getuid()).pw_name
        self.other = "daemon"                                                          # an existing account other than root and the service stand-in

    def test_the_dry_run_checks_the_preconditions_and_runs_nothing(self):
        self.lock.unlink()                                                             # /run is recreated empty after a reboot: the script recreates the lock
        (rc, text, _), dest = self.preflight(apply=False, operator=self.other)
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.lock.stat().st_mode & 0o777, 0o644)
        self.assertIn("RESULT: dry run passed", text)
        self.assertFalse(dest.exists())
        self.assertFalse((self.srv / "home/fixed-roots-preflight.json").exists())

    def test_a_valid_report_is_transferred_validated_and_published_exclusively(self):
        (rc, text, _), dest = self.preflight(operator=self.other)
        self.assertEqual(rc, 0, text)
        self.assertIn("RESULT: FIXED_ROOTS preflight produced, validated and published", text)
        self.assertIn("report is valid admission evidence", text)
        self.assertEqual(dest.read_bytes(), (self.srv / "home/fixed-roots-preflight.json").read_bytes())
        self.assertFalse((self.srv / "home/preflight-probes").exists())               # the probe scratch was removed and checked
        self.assertEqual(list((self.srv / "runs").iterdir()) + list((self.srv / "work").iterdir()), [])
        (rc, text, _), _ = self.preflight(operator=self.other, dest=dest)              # a second publication to the same path is refused
        self.assertNotEqual(rc, 0)
        self.assertNotIn("RESULT: FIXED_ROOTS preflight produced", text)

    def assert_failed_and_unpublished(self, rc, text, dest, fragment):
        self.assertEqual(rc, 3, text)
        self.assertIn(fragment, text)
        self.assertFalse(dest.exists(), "nothing may be published after a failure")
        self.assertNotIn("RESULT: FIXED_ROOTS preflight produced", text)

    def test_a_failed_preflight_command_is_never_reported_as_success(self):
        (rc, text, _), dest = self.preflight(operator=self.other, tool=self.tool("tool_fails"))
        self.assert_failed_and_unpublished(rc, text, dest, "the preflight failed (exit 1)")

    def test_a_report_the_tool_kept_as_not_admission_is_never_published(self):
        (rc, text, _), dest = self.preflight(operator=self.other, tool=self.tool("not_admission"))
        self.assert_failed_and_unpublished(rc, text, dest, "NOT-ADMISSION")
        self.assertTrue(list((self.srv / "home").glob("fixed-roots-preflight-NOT-ADMISSION-*")))      # preserved, not evidence

    def test_a_transfer_that_fails_or_changes_the_bytes_is_never_published(self):
        for mode, fragment in (("emit_fails", "could not hand over the report"), ("digest_mismatch", "do not have the digest")):
            with self.subTest(mode):
                (rc, text, _), dest = self.preflight(operator=self.other, tool=self.tool(mode))
                self.assert_failed_and_unpublished(rc, text, dest, fragment)
                (self.srv / "home/fixed-roots-preflight.json").unlink()
                shutil.rmtree(self.srv / "home/preflight-probes", ignore_errors=True)

    def test_a_report_that_is_not_valid_admission_evidence_is_refused_at_publication(self):
        bad = {"another run": self.report(run_id_checked="S4-RUN-999"), "another commit": self.report(bindings={"implementation_commit": self.c2}),
               "diagnostic admission": self.report(admission="DIAGNOSTIC_OVERRIDE"), "value read": self.report(value_files_read=1),
               "bootstrap": self.report(boundary={"value_files_opened": 0, "scoring_started": False, "outcomes_classified": False,
                                                  "bootstrap_run": True, "census_rerun": False}),
               "no denial": self.report(checks={**self.report()["checks"], "deployment": {"passed": True, "operator_denied": True}})}
        for name, report in bad.items():
            with self.subTest(name):
                (rc, text, _), dest = self.preflight(operator=self.other, tool=self.tool(report=report))
                self.assert_failed_and_unpublished(rc, text, dest, "not valid admission evidence")
                (self.srv / "home/fixed-roots-preflight.json").unlink()
                shutil.rmtree(self.srv / "home/preflight-probes", ignore_errors=True)

    def test_a_postcondition_failure_blocks_publication(self):
        (rc, text, _), dest = self.preflight(operator=self.other, tool=self.tool("leaves_a_run"))
        self.assert_failed_and_unpublished(rc, text, dest, "a postcondition failed")
        self.assertIn("FAIL runs and work are still empty", text)

    def test_a_destination_that_cannot_be_created_exclusively_is_a_failure(self):
        dest = self.root / "repo-copy" / "fixed-roots-preflight.json"
        dest.parent.mkdir()
        dest.parent.chmod(0o555)                                                       # the publication itself fails
        self.addCleanup(dest.parent.chmod, 0o755)
        (rc, text, _), _ = self.preflight(operator=self.other, dest=dest)
        self.assertEqual(rc, 3, text)
        self.assertIn("could not create", text)
        self.assertNotIn("RESULT: FIXED_ROOTS preflight produced", text)

    def test_every_precondition_refuses_before_the_service_account_runs_anything(self):
        marker = self.srv / "home/fixed-roots-preflight.json"
        cases = {
            "an operator that is the service stand-in": dict(operator=self.me), "an operator that does not exist": dict(operator="no-such-account-xyz"),
            "another commit": dict(commit=self.c2), "a malformed commit": dict(commit="HEAD"),
        }
        for name, kwargs in cases.items():
            with self.subTest(name):
                (rc, text, _), dest = self.preflight(**{"operator": self.other, **kwargs})
                self.assertEqual(rc, 3, text)
                self.assertFalse(marker.exists() or dest.exists())
        with self.subTest("an existing destination"):
            dest = self.root / "repo-copy" / "fixed-roots-preflight.json"
            dest.parent.mkdir(exist_ok=True)
            dest.write_text("evidence")
            (rc, text, _), _ = self.preflight(operator=self.other, dest=dest)
            self.assertEqual(rc, 3, text)
            self.assertEqual(dest.read_text(), "evidence")
        with self.subTest("a run exists"):
            (self.srv / "runs/leftover").write_text("x")
            (rc, text, _), dest = self.preflight(operator=self.other, dest=self.root / "repo-copy" / "other.json")
            self.assertEqual(rc, 3, text)
            self.assertFalse(marker.exists())
            (self.srv / "runs/leftover").unlink()
        with self.subTest("an earlier service report"):
            marker.write_text("x")
            (rc, text, _), dest = self.preflight(operator=self.other, dest=self.root / "repo-copy" / "third.json")
            self.assertEqual(rc, 3, text)
            self.assertEqual(marker.read_text(), "x")


@needs_shell
class CO5LaunchWrapperRehearsal(ShellRehearsal):
    """AC-A5: the owner-side restricted invocation starts the service entry with a minimal environment, no terminal and exactly two arguments."""

    SCRIPT = "owner-launch-s4.sh"

    def entry(self, mode="ok"):
        return self.stub("entry.py", f'''# stub of tools/s4_service_entry.py for the rehearsal
import json, os, sys
MODE = {mode!r}
home = os.environ["HOME"]
json.dump({{"env": sorted(os.environ), "argv": sys.argv[1:], "tty": os.isatty(0), "isolated": sys.flags.isolated, "cwd": os.getcwd()}},
          open(os.path.join(home, "entry-observed.json"), "w"))
if MODE == "refuses":
    print(json.dumps({{"status": "REFUSED", "stage": "evidence", "reason": "no owner record"}})); sys.exit(3)
if MODE == "refused_with_exit_zero":
    print(json.dumps({{"status": "REFUSED", "stage": "lock", "reason": "busy"}})); sys.exit(0)
if MODE == "wrong_command":
    print(json.dumps({{"status": "OK", "command": "other", "run_id": sys.argv[2]}})); sys.exit(0)
if sys.argv[1] == "assemble":
    open(os.path.join(home, "authorized-receipt-" + sys.argv[2] + ".json"), "x").write("{{}}")
print(json.dumps({{"status": "OK", "command": sys.argv[1], "run_id": sys.argv[2]}}))
''')

    def invoke(self, command, *, apply=True, mode="ok", extra=None, commit=None):
        return self.run_script(self.SCRIPT, command, commit or self.c1, apply=apply, tool=self.entry(mode), extra=extra)

    def observed(self):
        return json.loads((self.srv / "home/entry-observed.json").read_text())

    def test_assemble_starts_the_entry_with_exactly_the_minimal_invocation(self):
        rc, text, _ = self.invoke("assemble")
        self.assertEqual(rc, 0, text)
        self.assertIn("RESULT: assemble completed under the restricted entry", text)
        seen = self.observed()
        self.assertEqual(seen["argv"], ["assemble", "S4-RUN-001"])
        self.assertEqual(set(seen["env"]) - {"PWD", "SHLVL", "_", "OLDPWD"},
                         {"HOME", "PATH", "LANG", "LC_ALL", "PYTHONDONTWRITEBYTECODE", "PYTHONNOUSERSITE"})
        self.assertFalse(seen["tty"])
        self.assertEqual(seen["isolated"], 1)
        self.assertEqual(Path(seen["cwd"]).resolve(), (self.srv / "home").resolve())

    def test_bindings_needs_no_receipt_and_creates_nothing(self):
        rc, text, _ = self.invoke("bindings")
        self.assertEqual(rc, 0, text)
        self.assertIn("RESULT: bindings completed", text)
        self.assertEqual(self.observed()["argv"], ["bindings", "S4-RUN-001"])
        self.assertEqual([p.name for p in (self.srv / "home").iterdir()], ["entry-observed.json"])          # no receipt, no other file

    def test_launch_needs_a_receipt_and_a_second_deliberate_confirmation(self):
        rc, text, _ = self.invoke("launch", extra={"CONFIRM": "S4-RUN-001"})
        self.assertEqual(rc, 3, text)
        self.assertIn("the assembled receipt exists", text)                              # no receipt yet: refused before the entry starts
        self.assertFalse((self.srv / "home/entry-observed.json").exists())
        (self.srv / "home/authorized-receipt-S4-RUN-001.json").write_text("{}")
        rc, text, _ = self.invoke("launch")
        self.assertEqual(rc, 3, text)
        self.assertIn("needs CONFIRM=S4-RUN-001", text)
        self.assertFalse((self.srv / "home/entry-observed.json").exists())
        rc, text, _ = self.invoke("launch", extra={"CONFIRM": "S4-RUN-001"})
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.observed()["argv"], ["launch", "S4-RUN-001"])

    def test_a_refusing_or_inconsistent_entry_is_a_failure_and_the_dry_run_starts_nothing(self):
        for mode in ("refuses", "refused_with_exit_zero", "wrong_command"):
            with self.subTest(mode):
                rc, text, _ = self.invoke("assemble", mode=mode)
                self.assertEqual(rc, 3, text)
                self.assertNotIn("RESULT: assemble completed", text)
                (self.srv / "home/entry-observed.json").unlink()
                for leftover in (self.srv / "home").glob("authorized-receipt-*"):
                    leftover.unlink()
        (self.srv / "home/entry-observed.json").unlink(missing_ok=True)
        (self.srv / "home/authorized-receipt-S4-RUN-001.json").write_text("{}")
        rc, text, _ = self.invoke("launch", mode="refused_with_exit_zero", extra={"CONFIRM": "S4-RUN-001"})      # no later postcondition would hide it
        self.assertEqual(rc, 3, text)
        self.assertIn("the entry did not report OK", text)
        self.assertNotIn("RESULT: launch completed", text)
        (self.srv / "home/authorized-receipt-S4-RUN-001.json").unlink()
        (self.srv / "home/entry-observed.json").unlink()
        rc, text, _ = self.invoke("assemble", apply=False)
        self.assertEqual(rc, 0, text)
        self.assertFalse((self.srv / "home/entry-observed.json").exists())

    def test_a_bad_command_a_moved_checkout_or_a_non_empty_area_refuses_before_the_entry_starts(self):
        for name, args, setup in (("unknown command", ("reserve",), None), ("another commit", ("assemble",), dict(commit=self.c2)),
                                  ("a run area in use", ("assemble",), "run")):
            with self.subTest(name):
                if setup == "run":
                    (self.srv / "runs/x").write_text("x")
                rc, text, _ = self.invoke(*args, **(setup if isinstance(setup, dict) else {}))
                self.assertEqual(rc, 3, text)
                self.assertFalse((self.srv / "home/entry-observed.json").exists())
                if setup == "run":
                    (self.srv / "runs/x").unlink()


class AC5ImplementationBinding(unittest.TestCase):
    """AC-A5 binding repair (acceptance audit of e982225): the exact implementation commit the owner approved is the one the receipt carries and
    both authorization gates admit, in the documented runbook order: bindings at the preflight publication commit F, the owner's record in its own
    approval commit A. Real Git ancestry on an invented history with distinct commits I (implementation), F and A; no deployment, no value
    file, no run exists, and a reservation or a value read fails the test."""

    RUN = "S4-RUN-001"

    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="ac5b-"))
        self.addCleanup(shutil.rmtree, self.base, True)
        self.repo, self.git, self.impl = make_git_repo(self.base)
        self.home = self.base / "home"
        self.home.mkdir(mode=0o700)
        self.reads = L.value_reads()
        for patch in (mock.patch.object(s4_authorize, "_IN_ENTRY", [True]), mock.patch.object(L, "IR", self.repo),
                      mock.patch.object(L, "reserve_run", side_effect=AssertionError("a run was reserved")),
                      mock.patch.object(L, "load_values", side_effect=AssertionError("a value file was read"))):
            patch.start()
            self.addCleanup(patch.stop)

    def head(self):
        return self.git("rev-parse", "HEAD").stdout.decode().strip()

    def commit(self, name, text, message):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.head()

    def trusted_at(self, commit):
        trusted = {key: f"{i + 1:064x}" for i, key in enumerate(L.BINDING_KEYS)}
        trusted.update(implementation_commit=commit, field_scope_sha256=L.FIELD_SCOPE_SHA256,
                       _files={"owner_authorization": L.REPO_PATHS["owner_authorization"]})
        return trusted

    def sequence(self, change_implementation_after_bound=False, bound="F"):
        """The runbook sequence: bindings read at F, the record (naming ``bound``) added in the approval commit A. Returns F, A, the trusted
        expectations the launcher derives at A, and the record bytes."""
        if change_implementation_after_bound:
            self.commit("src/x.py", "print(2)\n", "a later implementation change")
        f = self.commit("preflight-publication.md", "Invented preflight publication.\n", "documents-only preflight publication F")
        at_f = self.trusted_at(f)
        named = {"F": f, "I": self.impl}[bound]
        record = {"schema": s4_trust.OWNER_RECORD_SCHEMA, "authority": "PROJECT_OWNER", "approval": "EXPLICIT_OWNER_WRITTEN_APPROVAL",
                  "run_id": self.RUN, "single_run": True, "grants": list(L.GRANTS), "field_scope_sha256": L.FIELD_SCOPE_SHA256,
                  **{k: at_f[k] for k in L.BINDING_KEYS if k != "owner_authorization_record_sha256"}, "implementation_commit": named}
        raw = FC3TrustedEvidence.owner_md(record)
        path = self.repo / L.REPO_PATHS["owner_authorization"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "separate owner approval A")
        a = self.head()
        trusted = {**at_f, "implementation_commit": a, "owner_authorization_record_sha256": sha(raw), "_evidence_bytes": {"owner_authorization": raw}}
        return f, a, trusted, raw

    def parent_gate(self, receipt, trusted):
        return L.authenticate_receipt("PRODUCTION", receipt, trusted, self.RUN)

    def child_gate(self, ctx, receipt, trusted, raw):
        """The confined evaluator: the work order the parent builds, carried as JSON, then the child's own gate over its staged copy of the record."""
        order = json.loads(json.dumps(s4_locked.work_order(self.base / "work", ctx, receipt, trusted)))
        stage = self.base / "stage"
        staged = stage / L.REPO_PATHS["owner_authorization"]
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        with mock.patch.object(L, "IR", stage), mock.patch.object(L, "_CONFINED", [True]):
            return order, s4_locked.child_gate(order, json.loads(json.dumps(receipt)), order["trusted"])

    def observe(self, **kwargs):
        """What each stage does with the documented sequence; nothing is asserted here (the reproduction script prints it)."""
        f, a, trusted, raw = self.sequence(**kwargs)
        seen = {"I": self.impl, "F": f, "A": a, "record_names": f}
        try:
            s4_authorize.assemble_from_trusted(trusted, self.RUN, self.home)
        except s4_authorize.AuthorizeError as exc:
            seen["assembly"] = f"REFUSED: {exc}"
            return seen, None
        receipt = json.loads(s4_authorize.receipt_path(self.home, self.RUN).read_bytes())
        seen["assembly"] = "WRITTEN"
        seen["receipt_binds"] = receipt["bindings"]["implementation_commit"]
        try:
            ctx = self.parent_gate(receipt, trusted)
            seen["parent_gate"] = "ADMITTED"
        except ReceiptError as exc:
            seen["parent_gate"] = f"REFUSED: {exc}"
            return seen, None
        try:
            order, _ = self.child_gate(ctx, receipt, trusted, raw)
            seen["work_order_binds"] = order["implementation_commit"]
            seen["confined_gate"] = "ADMITTED"
        except ReceiptError as exc:
            seen["confined_gate"] = f"REFUSED: {exc}"
        return seen, (receipt, ctx, trusted, raw)

    def test_the_documented_f_to_a_sequence_is_admitted_by_assembly_the_parent_and_the_confined_evaluator(self):
        seen, _ = self.observe()
        self.assertEqual(len({seen["I"], seen["F"], seen["A"]}), 3)
        self.assertEqual(seen["assembly"], "WRITTEN")
        self.assertEqual(seen["receipt_binds"], seen["F"])                       # the commit the owner approved, not the commit the launch runs at
        self.assertEqual(seen["parent_gate"], "ADMITTED")
        self.assertEqual(seen["work_order_binds"], seen["F"])
        self.assertEqual(seen["confined_gate"], "ADMITTED")
        self.assertEqual(L.value_reads(), self.reads)

    def test_a_record_naming_the_implementation_commit_itself_is_admitted_by_both_gates(self):
        seen, _ = self.observe(bound="I")
        self.assertEqual((seen["assembly"], seen["receipt_binds"], seen["parent_gate"], seen["work_order_binds"], seen["confined_gate"]),
                         ("WRITTEN", seen["I"], "ADMITTED", seen["I"], "ADMITTED"))

    def test_a_record_naming_a_commit_whose_implementation_has_changed_since_is_refused_at_assembly(self):
        seen, _ = self.observe(change_implementation_after_bound=True, bound="I")
        self.assertTrue(seen["assembly"].startswith("REFUSED"), seen)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_a_receipt_that_does_not_carry_the_commit_the_owner_named_is_refused_by_both_gates(self):
        seen, held = self.observe()
        receipt, ctx, trusted, raw = held
        for name, commit in (("the approval commit", seen["A"]), ("the implementation commit", seen["I"])):
            changed = json.loads(json.dumps(receipt))
            changed["bindings"]["implementation_commit"] = commit
            changed["receipt_identity_sha256"] = receipt_identity(changed)
            with self.subTest(name):
                with self.assertRaises(ReceiptError) as parent:
                    self.parent_gate(changed, trusted)
                self.assertIn("owner's record", str(parent.exception))
                with self.assertRaises(ReceiptError):
                    self.child_gate(ctx, changed, trusted, raw)
        self.assertEqual(L.value_reads(), self.reads)
