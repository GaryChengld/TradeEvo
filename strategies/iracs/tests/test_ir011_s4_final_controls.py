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
        report = {"schema": s4_trust.PREFLIGHT_SCHEMA, "status": "PASS", "mode": "PRODUCTION", "value_files_read": 0,
                  "scoring_execution_enabled": L.SCORING_EXECUTION_ENABLED,
                  "boundary": {"value_files_opened": 0, "outcomes_classified": False, "scoring_started": False},
                  "admission": "FIXED_ROOTS", "checks": {s: {"passed": True} for s in steps},
                  "bindings": {**trusted, "execution_environment_sha256": "e" * 64, "execution_package_sha256": "f" * 64}}
        report["checks"]["confinement_probes"].update(decoy_only=True, unexpected_allowed=0, denied=40, failed=0)
        report["checks"]["environment"]["measured"] = {"admission": "FIXED_ROOTS"}
        report["checks"]["deployment"]["operator_denied"] = True
        return report, trusted

    def preflight_check(self, report, trusted, **over):
        args = dict(trusted_public=trusted, environment_sha256="e" * 64, package_sha256="f" * 64,
                    scoring_execution_enabled=L.SCORING_EXECUTION_ENABLED)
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
        self.patches = [mock.patch.object(L, "_implementation_matches", lambda bound, mode: bound == self.IMPL)]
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
