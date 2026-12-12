"""IR011-S4 Final Execution Controls closure (audit FC-A1 to FC-A5): exact evidence admission, actual deployment binding, completion
verification, interruption and recovery, and the deployment access boundary.

Invented data only. Nothing here reads a historical value file. Classes marked LINUX run the real Landlock and seccomp confinement and the
supervision machinery on native ext4 (WSL2) and are skipped elsewhere. The audit's counterexamples (audit-001/probe.py) are reproduced here as
regression tests that must now be REFUSED. The stand-in deployment tests exercise every ownership, mode, ancestor, alias, mount, ACL, input and
work-area rule on the real filesystem; separation between two accounts is demonstrated only after the owner provisions the account.
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import signal
import stat
import subprocess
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
import s4_deploy_fixtures as DF  # noqa: E402
import s4_locked_fixtures as F  # noqa: E402
from iracs import s4_deploy, s4_fsafe, s4_launcher as L, s4_locked, s4_trust  # noqa: E402
from iracs.s3_broker import canonical  # noqa: E402
from iracs.s3_receipts import receipt_identity  # noqa: E402
from test_ir011_s4_final_controls import HEAD_OK, synthetic_matrix  # noqa: E402
from test_ir011_s4_repair001 import DecoyCase  # noqa: E402

LOCKED = F.locked_tests_available()
needs_linux = unittest.skipUnless(LOCKED, "LINUX: needs Linux x86-64, Landlock ABI 3 and a native ext4 test directory")
SECRET = "SECRET-OUTCOME-VALUE-48151623"


def sha(data: bytes) -> str:
    import hashlib
    return hashlib.sha256(data).hexdigest()


# ===================================================================================================================== FC-A1 exact evidence admission
class CL1ExactEvidenceAdmission(unittest.TestCase):
    """The matrix is the reviewed one: rows, requirements, deferrals, cited tests, carried evidence and recorded runs are fixed identities."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tree = Path(self._tmp.name)
        self.raw, self.pins, self.reviewed = synthetic_matrix(self.tree)

    def tearDown(self):
        self._tmp.cleanup()

    def check(self, matrix=None, reviewed=None, ok=HEAD_OK, tree=None):
        raw = canonical(matrix) if matrix is not None else self.raw
        return s4_trust.validate_matrix(raw, ir=tree or self.tree, pins=self.pins, reviewed=reviewed or self.reviewed, implementation_ok=ok)

    def mutated(self, change):
        matrix = json.loads(self.raw)
        change(matrix)
        return matrix

    def test_the_reviewed_matrix_is_accepted(self):
        self.assertEqual(self.check()["reviewed_rows"], 3)

    def test_removing_a_required_row_and_lowering_its_counters_is_refused(self):
        """The audit counterexample: the matrix defined its own denominator, so omitting a row and lowering the counts still passed."""
        def drop(matrix):
            matrix["units"] = [u for u in matrix["units"] if u["unit"] != "U2"]
            matrix["coverage"].update(rows=2, require_code_and_test_mapping=1, code_and_test_mapped_with_passed_tests=1,
                                      require_independent_inference_verification=1, independent_inference_verified=1)
        with self.assertRaises(s4_trust.TrustError) as caught:
            self.check(self.mutated(drop))
        self.assertIn("missing ['U2']", str(caught.exception))

    def test_an_unreviewed_extra_row_is_refused(self):
        def add(matrix):
            matrix["units"].append({**matrix["units"][0], "unit": "U9"})
        with self.assertRaises(s4_trust.TrustError) as caught:
            self.check(self.mutated(add))
        self.assertIn("unreviewed ['U9']", str(caught.exception))

    def test_a_row_whose_requirements_deferral_cited_tests_or_basis_changed_is_refused(self):
        edits = {
            "requirement dropped": lambda m: m["units"][0]["requires"].update(independent_inference_verification=False),
            "deferral added": lambda m: m["units"][1]["state"].update(deferred_not_verified=True),
            "cited test removed": lambda m: m["units"][0].update(test_refs=[]),
            "assertion evidence removed": lambda m: m["units"][0]["assertion_evidence"].update(independent=[]),
            "clause text changed": lambda m: m["units"][0].update(clause_text_sha256="0" * 64),
            "independent basis changed": lambda m: m["units"][0].update(independent_basis="CARRIED_FROM_REVISION_3 (invented)"),
            "row renamed": lambda m: m["units"][0].update(unit="U1-renamed"),
        }
        for name, change in edits.items():
            with self.subTest(name):
                with self.assertRaises(s4_trust.TrustError):
                    self.check(self.mutated(change))

    def test_the_counts_come_from_the_reviewed_inventory_not_from_the_matrix(self):
        reviewed = copy.deepcopy(self.reviewed)
        reviewed["counts"]["mapping_required"] += 1
        with self.assertRaises(s4_trust.TrustError):
            self.check(reviewed=reviewed)

    def test_a_cited_record_that_is_not_in_the_reviewed_set_is_refused(self):
        records = self.tree / "research/IR011-S4-readiness/final-controls/closure-001/test-records"
        # an unreviewed extra record (another module), a duplicate, a missing one and a wrong platform
        extra = json.loads((records / "record-linux.json").read_bytes())
        extra["modules"] = ["other_module"]
        (records / "record-other.json").write_bytes(canonical(extra))
        matrix = json.loads(self.raw)
        matrix["test_records"].append({"platform": "linux", "sha256": sha(canonical(extra)), "totals": extra["totals"]})
        with self.assertRaises(s4_trust.TrustError) as caught:
            self.check(matrix)
        self.assertIn("unreviewed", str(caught.exception))
        duplicate = json.loads(self.raw)
        duplicate["test_records"].append(duplicate["test_records"][0])
        with self.assertRaises(s4_trust.TrustError):
            self.check(duplicate)
        missing = json.loads(self.raw)
        missing["test_records"] = missing["test_records"][:1]
        with self.assertRaises(s4_trust.TrustError):
            self.check(missing)

    def test_a_record_taken_at_an_unreviewed_commit_or_with_a_modified_tree_is_refused(self):
        with self.assertRaises(s4_trust.TrustError):
            self.check(ok=lambda commit: False)                                   # the launcher says the paths changed since that commit
        records = self.tree / "research/IR011-S4-readiness/final-controls/closure-001/test-records"
        for name, change in (("modified tree", lambda r: r.update(implementation_paths_modified_since_head=True)),
                             ("no module", lambda r: r.update(modules=[])), ("two modules", lambda r: r.update(modules=["t", "u"]))):
            with self.subTest(name):
                tree = self.tree / name.replace(" ", "-")
                raw, pins, reviewed = synthetic_matrix(tree)
                path = tree / "research/IR011-S4-readiness/final-controls/closure-001/test-records/record-linux.json"
                record = json.loads(path.read_bytes())
                change(record)
                data = canonical(record)
                path.write_bytes(data)
                matrix = json.loads(raw)
                matrix["test_records"][1]["sha256"] = sha(data)
                with self.assertRaises(s4_trust.TrustError):
                    s4_trust.validate_matrix(canonical(matrix), ir=tree, pins=pins, reviewed=reviewed, implementation_ok=HEAD_OK)
        del records

    def test_carried_independent_evidence_is_reconciled_with_the_accepted_earlier_matrix(self):
        tree = self.tree / "carry"
        raw, pins, reviewed = synthetic_matrix(tree)
        matrix = json.loads(raw)
        carried = "CARRIED_FROM_REVISION_3 (invented)"
        matrix["units"][0]["independent_basis"] = carried
        old = {"units": [{k: matrix["units"][0][k] for k in ("unit", "clause_text_sha256", "independent_basis")}
                         | {"state": {"independent_inference_verified": True}, "independent_implementation_test": None, "s2_final_disposition": None}]}
        accepted = tree / "accepted.json"
        accepted.write_bytes(canonical(old))
        reviewed = s4_trust.reviewed_from_matrix(matrix, accepted_matrix={"path": "accepted.json", "sha256": sha(accepted.read_bytes())},
                                                 assertion_evidence=reviewed["assertion_evidence"], required_modules=reviewed["required_test_modules"])
        matrix["units"][0].setdefault("independent_implementation_test", None)
        matrix["units"][0].setdefault("s2_final_disposition", None)
        s4_trust.validate_matrix(canonical(matrix), ir=tree, pins=pins, reviewed=reviewed, implementation_ok=HEAD_OK)
        for name, change in (("another clause text", lambda d: d["units"][0].update(clause_text_sha256="0" * 64)),
                             ("not verified there", lambda d: d["units"][0]["state"].update(independent_inference_verified=False)),
                             ("not in the accepted matrix", lambda d: d.update(units=[]))):
            with self.subTest(name):
                doc = copy.deepcopy(old)
                change(doc)
                accepted.write_bytes(canonical(doc))
                with self.assertRaises(s4_trust.TrustError):
                    s4_trust.validate_matrix(canonical(matrix), ir=tree, pins=pins,
                                             reviewed=dict(reviewed, carry_forward={"path": "accepted.json", "sha256": sha(accepted.read_bytes())}),
                                             implementation_ok=HEAD_OK)
        accepted.write_bytes(canonical(old) + b" ")                               # the accepted matrix itself must be the pinned bytes
        with self.assertRaises(s4_trust.TrustError):
            s4_trust.validate_matrix(canonical(matrix), ir=tree, pins=pins, reviewed=reviewed, implementation_ok=HEAD_OK)

    def test_the_reviewed_inventory_is_pinned_by_the_launcher(self):
        reviewed = s4_trust.load_reviewed(IR, L.REVIEWED_EVIDENCE_PATH, L.REVIEWED_EVIDENCE_SHA256)
        self.assertEqual(reviewed["counts"]["rows"], 197)
        self.assertEqual(reviewed["counts"]["independent_required"], 77)
        with self.assertRaises(s4_trust.TrustError):
            s4_trust.load_reviewed(IR, L.REVIEWED_EVIDENCE_PATH, "0" * 64)

    def test_every_test_the_reviewed_inventory_cites_exists_in_the_tests_directory(self):
        reviewed = s4_trust.load_reviewed(IR, L.REVIEWED_EVIDENCE_PATH, L.REVIEWED_EVIDENCE_SHA256)
        missing = []
        for row in reviewed["rows"]:
            for ref in set(row["tests"]) | set(row["direct"]) | set(row["independent"]):
                parts = ref.split("::")
                path = IR / "tests" / parts[0]
                text = path.read_text(encoding="utf-8") if path.is_file() else ""
                if f"def {parts[-1]}(" not in text:
                    missing.append(ref)
        self.assertEqual(missing, [])
        modules = {m for ms in reviewed["required_test_modules"].values() for m in ms}
        for module in modules:
            self.assertTrue((IR / "tests" / f"{module}.py").is_file(), module)


# ===================================================================================================================== FC-A2 actual deployment binding
class CL2DeploymentBinding(unittest.TestCase):
    """The deployment (account and layout) is a registered, measured and bound precondition; override runs are never admission evidence."""

    def test_the_registered_production_roots_name_the_dedicated_account_and_the_fixed_layout(self):
        spec = L.production_spec()
        self.assertEqual(spec["schema"], s4_deploy.SCHEMA)
        self.assertEqual(spec["service_account"]["shell"], "/usr/sbin/nologin")
        self.assertGreaterEqual(spec["service_account"]["uid"], 1000)
        roots = L.production_roots()
        self.assertEqual((roots.run006.as_posix(), roots.values.as_posix(), roots.runs.as_posix(), roots.work.as_posix()),
                         tuple(spec[k] for k in ("run006", "values", "runs", "work")))
        self.assertTrue(L._is_fixed(roots))
        self.assertFalse(L._is_fixed(L.Roots(run006=Path("/mnt/c/anything"), values=roots.values, runs=roots.runs, work=roots.work)))

    def test_a_changed_roots_configuration_is_refused(self):
        real = json.loads((IR / L.REPO_PATHS["production_roots"]).read_bytes())
        edits = {
            "root account": lambda d: d["service_account"].update(uid=0, gid=0),
            "interactive shell": lambda d: d["service_account"].update(shell="/bin/bash"),
            "path outside the root": lambda d: d.update(runs="/home/gary/runs"),
            "dotdot": lambda d: d.update(work="/srv/iracs-s4/../work"),
            "same directory twice": lambda d: d.update(work=d["runs"]),
            "another filesystem": lambda d: d.update(filesystem="ntfs"),
            "extra key": lambda d: d.update(extra=1),
            "layout owner": lambda d: d["layout"]["runs"].update(owner="nobody"),
        }
        for name, change in edits.items():
            with self.subTest(name):
                doc = copy.deepcopy(real)
                change(doc)
                with self.assertRaises(s4_deploy.DeploymentError):
                    s4_deploy.load_spec(json.dumps(doc).encode())

    def test_the_environment_identity_binds_the_admission_and_the_measured_deployment(self):
        base = {"schema": "x", "kernel": "k"}
        fixed = s4_trust.environment_identity({**base, "admission": "FIXED_ROOTS", "deployment": {"a": 1}})
        self.assertNotEqual(fixed, s4_trust.environment_identity({**base, "admission": "DIAGNOSTIC_OVERRIDE", "deployment": None}))
        self.assertNotEqual(fixed, s4_trust.environment_identity({**base, "admission": "FIXED_ROOTS", "deployment": {"a": 2}}))

    def test_production_admission_refuses_an_account_other_than_the_service_account(self):
        roots = L.production_roots()
        with mock.patch.object(L, "implementation_identity", return_value=L._git("rev-parse", "HEAD")):
            with self.assertRaises(L.LaunchError) as caught:
                L.derive_trusted("PRODUCTION", roots, evidence="report")
        self.assertEqual(caught.exception.stage, "environment")
        # from any checkout other than the deployed immutable one, or from any account but the service account, the launch is refused
        self.assertTrue(any(text in str(caught.exception) for text in ("deployment admission refused", "not the immutable deployed checkout")),
                        str(caught.exception))

    def test_the_accepted_g1_result_is_pinned_by_its_bytes_and_its_exact_check_set(self):
        census = json.loads((IR / L.REPO_PATHS["census_manifest"]).read_bytes())
        inventory = L.value_inventory(census, tuple(census["calendar"]))
        paths = {"g1_dir": "research/IR011-S4-readiness/g1-outcome-structural/r2", "g1_result": "run-002/outcome-structural-result.json"}
        self.assertEqual(s4_trust.validate_g1_lineage(IR, pins=L.PRODUCTION_PINS, inventory=inventory, paths=paths)["findings"], 0)
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            shutil.copytree(IR / "research/IR011-S4-readiness/g1-outcome-structural", tree / "research/IR011-S4-readiness/g1-outcome-structural")
            result = tree / "research/IR011-S4-readiness/g1-outcome-structural/r2/run-002/outcome-structural-result.json"
            original = result.read_bytes()
            result.write_bytes(original + b"\n")                                  # same meaning, different bytes
            with self.assertRaises(s4_trust.TrustError) as caught:
                s4_trust.validate_g1_lineage(tree, pins=L.PRODUCTION_PINS, inventory=inventory, paths=paths)
            self.assertIn("accepted RUN-002", str(caught.exception))
            data = json.loads(original)
            data["inspection"]["checks"].pop(next(iter(data["inspection"]["checks"])))
            result.write_bytes(canonical(data))
            loose = {k: v for k, v in L.PRODUCTION_PINS.items() if k != "g1_result_sha256"}     # only the check-set pin remains
            with self.assertRaises(s4_trust.TrustError) as caught:
                s4_trust.validate_g1_lineage(tree, pins=loose, inventory=inventory, paths=paths)
            self.assertIn("exactly the accepted check set", str(caught.exception))
            data = json.loads(original)
            data["inspection"]["checks"]["an_extra_check"] = True
            result.write_bytes(canonical(data))
            with self.assertRaises(s4_trust.TrustError):
                s4_trust.validate_g1_lineage(tree, pins=loose, inventory=inventory, paths=paths)

    def test_the_audit_preflight_counterexample_is_refused(self):
        """An altered fixed-roots identity, a diagnostic override and a missing deployment block each fail admission."""
        from test_ir011_s4_final_controls import FC3TrustedEvidence
        case = FC3TrustedEvidence("test_a_failed_incomplete_or_unbound_preflight_is_refused")
        report, trusted = case.good_preflight()
        case.preflight_check(report, trusted)
        for name, change in (("roots", lambda r: r["bindings"].update(execution_roots_sha256="0" * 64)),
                             ("override", lambda r: r.update(admission="DIAGNOSTIC_OVERRIDE")),
                             ("deployment", lambda r: r["checks"].pop("deployment")),
                             ("environment admission", lambda r: r["checks"]["environment"]["measured"].update(admission="DIAGNOSTIC_OVERRIDE"))):
            report, trusted = case.good_preflight()
            change(report)
            with self.assertRaises(s4_trust.TrustError, msg=name):
                case.preflight_check(report, trusted)

    def test_the_owner_record_must_name_every_bound_identity_including_the_roots(self):
        from test_ir011_s4_final_controls import FC3TrustedEvidence
        case = FC3TrustedEvidence("test_an_owner_record_naming_this_run_and_the_derived_bindings_is_accepted")
        record, trusted = case.good_owner()
        keys = tuple(k for k in trusted)
        for key in keys:
            partial = {k: v for k, v in record.items() if k != key}
            with self.assertRaises(s4_trust.TrustError, msg=key):
                s4_trust.validate_owner_authorization(case.owner_md(partial), trusted=trusted, run_id="S4-RUN-001", field_scope_sha256=L.FIELD_SCOPE_SHA256,
                                                      grants=list(L.GRANTS), implementation_ok=lambda c: True, bound_keys=keys)


# ===================================================================================================================== FC-A3 completion verification
class CL3CompletionVerification(DecoyCase):
    """A published run is accepted only against expectations the checker derived, a full trusted receipt, the pinned verifier's check inventory
    and completion evidence from outside the run directory. Every reproduced audit counterexample is rejected."""

    RUN = "S4-RUN-050"

    def setUp(self):
        super().setUp()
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

    def tearDown(self):
        L.release_live(self.RUN)
        super().tearDown()

    def verify_stub(self, counters=True):
        def verify(staging, mode, trusted, roots):
            report = {"status": "PASS", "result_sha256": L._sha((staging / "result.json").read_bytes()),
                      "checks_not_performed": L.STANDING_VERIFIER_LIMITATIONS}
            if counters:
                report["checks_performed"] = {c: 3 for c in L.REQUIRED_VERIFIER_CHECKS}
            return {"exit_code": 0, "report": report}
        return verify

    def publish(self):
        out = L.publish_and_verify(self.ctx, self.decoy.roots, self.trusted, self.receipt, self.files, self.verify_stub())
        return Path(out["run_dir"]), out["completion"]["seal_identity_sha256"]

    def audit(self, run_dir, expected, **kw):
        return L.verify_completed_run(run_dir, trusted=self.trusted, run_id=self.RUN, mode="DECOY", confinement="NONE", expected_seal_sha256=expected, **kw)

    def reseal(self, run_dir, name, mutate_seal=None, mutate_file=None):
        """A self-consistent forgery: a published run with one file or one seal field changed, every digest and the seal identity recomputed."""
        files = {p.name: p.read_bytes() for p in run_dir.iterdir()}
        seal = json.loads(files.pop("COMPLETION-SEAL.json"))
        if mutate_file:
            for fname, change in mutate_file.items():
                doc = json.loads(files[fname])
                change(doc)
                files[fname] = canonical(doc)
        body = {k: v for k, v in seal.items() if k != "seal_identity_sha256"}
        body["files"] = {n: L._sha(files[n]) for n in L.SEALED_FILES}
        body["result_sha256"], body["verification_report_sha256"] = body["files"]["result.json"], body["files"]["verification-report.json"]
        if mutate_seal:
            mutate_seal(body)
        target = self.decoy.roots.runs.parent / "forged" / name / self.RUN
        target.mkdir(parents=True)
        for fname, data in files.items():
            (target / fname).write_bytes(data)
        identity = L._sha(canonical(body))
        (target / "COMPLETION-SEAL.json").write_bytes(canonical({**body, "seal_identity_sha256": identity}))
        for fname in os.listdir(target):
            os.chmod(target / fname, 0o400)
        os.chmod(target, 0o500)
        return target, identity

    def test_a_seal_that_is_self_consistent_but_wrong_in_any_field_is_rejected(self):
        """The audit probe: an exact-set invented run with inconsistent seal fields was accepted."""
        run_dir, expected = self.publish()
        self.audit(run_dir, expected)
        cases = {
            "receipt identity": lambda b: b.update(receipt_identity_sha256="0" * 64),
            "bindings digest": lambda b: b.update(bindings_sha256="0" * 64),
            "implementation commit": lambda b: b.update(implementation_commit="0" * 40),
            "verifier": lambda b: b.update(verifier_sha256="0" * 64),
            "package": lambda b: b.update(execution_package_sha256="0" * 64),
            "environment": lambda b: b.update(execution_environment_sha256="0" * 64),
            "scoring manifest": lambda b: b.update(scoring_manifest_sha256="0" * 64),
            "confinement": lambda b: b.update(confinement="LOCKED"),
            "protected list": lambda b: b.update(protected_files=[]),
            "restricted list": lambda b: b.update(restricted_files=[]),
            "file classes": lambda b: b.update(file_classes={**b["file_classes"], "verifier-outcomes.json": "OWNER_REVIEW_PUBLISHABLE"}),
            "unknown extra field": lambda b: b.update(note="added"),
            "missing field": lambda b: b.pop("restricted_files"),
            "verification status": lambda b: b.update(verification_status="NOT_PASS"),
        }
        for name, change in cases.items():
            with self.subTest(name):
                forged, identity = self.reseal(run_dir, name.replace(" ", "-"), mutate_seal=change)
                with self.assertRaises(L.IntegrityFailure):
                    self.audit(forged, identity)                                  # even when the forger also records its own seal digest

    def test_an_incomplete_receipt_or_a_report_without_the_verifier_check_counters_is_rejected(self):
        run_dir, _ = self.publish()
        receipt_edits = {
            "no authorization": lambda d: d.update(authorization=None),
            "other role": lambda d: d["authorization"].update(role="REVIEWER"),
            "grants": lambda d: d.update(grants=[]),
            "field scope": lambda d: d.update(field_scope={**d["field_scope"], "rows": "WIDER"}),
            "not authorized": lambda d: d.update(status="DRAFT_UNAUTHORIZED"),
            "other authorization record": lambda d: d["authorization"].update(authorization_record_sha256="0" * 64),
        }
        for name, change in receipt_edits.items():
            def edit(doc, change=change):
                change(doc)
                doc["receipt_identity_sha256"] = receipt_identity(doc)
            forged, identity = self.reseal(run_dir, "r-" + name.replace(" ", "-"), mutate_file={"receipt.json": edit})
            with self.subTest(name), self.assertRaises(L.IntegrityFailure):
                self.audit(forged, identity)
        for name, change in (("no counters", lambda d: d["report"].pop("checks_performed")),
                             ("a zero counter", lambda d: d["report"]["checks_performed"].update(bootstrap_draws_recomputed=0)),
                             ("a missing counter", lambda d: d["report"]["checks_performed"].pop("stream_ids_recomputed")),
                             ("a boolean counter", lambda d: d["report"]["checks_performed"].update(stream_ids_recomputed=True))):
            forged, identity = self.reseal(run_dir, "c-" + name.replace(" ", "-"), mutate_file={"verification-report.json": change})
            with self.subTest(name), self.assertRaises(L.IntegrityFailure):
                self.audit(forged, identity)

    def test_a_publish_whose_verifier_shows_no_check_counters_does_not_complete(self):
        with self.assertRaises(L.IntegrityFailure):
            L.publish_and_verify(self.ctx, self.decoy.roots, self.trusted, self.receipt, self.files, self.verify_stub(counters=False))
        self.assertEqual(L.run_phase(self.decoy.roots.runs, self.RUN), "FAILED")

    def test_completion_needs_evidence_from_outside_the_run_directory_or_an_independent_verification(self):
        run_dir, expected = self.publish()
        with self.assertRaises(L.IntegrityFailure) as caught:
            L.verify_completed_run(run_dir, trusted=self.trusted, run_id=self.RUN, mode="DECOY")
        self.assertIn("no trusted completion evidence", str(caught.exception))
        with self.assertRaises(L.IntegrityFailure):
            self.audit(run_dir, "0" * 64)                                        # not the digest the owner recorded
        self.audit(run_dir, expected)
        ledger = json.loads((self.decoy.roots.runs / f".completion-{self.RUN}.json").read_bytes())
        self.assertEqual((ledger["seal_identity_sha256"], L.run_phase(self.decoy.roots.runs, self.RUN)), (expected, "COMPLETE"))

    def test_the_pinned_verifier_can_be_rerun_independently_before_the_run_is_accepted(self):
        out = L.launch("DECOY", self.decoy.receipt("S4-RUN-051"), "S4-RUN-051", self.decoy.roots)
        run_dir = Path(out["run_dir"])
        trusted = L._load_context_and_trusted("DECOY", self.decoy.roots)
        seal = L.verify_completed_run(run_dir, trusted=trusted, run_id="S4-RUN-051", mode="DECOY", confinement="NONE", reverify=self.decoy.roots)
        self.assertEqual(seal["verification_status"], "PASS")
        D.make_writable(run_dir)
        report = json.loads((run_dir / "verification-report.json").read_bytes())
        report["report"]["checks_performed"]["stream_ids_recomputed"] += 1                     # a report the verifier would not reproduce
        (run_dir / "verification-report.json").write_bytes(canonical(report))
        with self.assertRaises(L.IntegrityFailure):
            L.verify_completed_run(run_dir, trusted=trusted, run_id="S4-RUN-051", mode="DECOY", confinement="NONE", reverify=self.decoy.roots,
                                   require_sealed_modes=False)

    def test_production_demands_locked_confinement_on_every_surface(self):
        run_dir, expected = self.publish()
        files = {p.name: p.read_bytes() for p in run_dir.iterdir() if p.name != "COMPLETION-SEAL.json"}
        with self.assertRaises(L.IntegrityFailure) as caught:
            L.cross_check_run(files, self.trusted, self.RUN, "PRODUCTION", "NONE")
        self.assertIn("LOCKED", str(caught.exception))
        with self.assertRaises(L.IntegrityFailure):
            L.cross_check_run(files, self.trusted, self.RUN, "PRODUCTION", None)             # a decoy receipt is not a production receipt either
        locked_trust = dict(self.trusted, _locked=True)
        with self.assertRaises(L.IntegrityFailure):
            L.cross_check_run(files, locked_trust, self.RUN, "DECOY", "NONE")

    @unittest.skipIf(sys.platform == "win32", "POSIX permission bits and descriptors")
    def test_a_run_that_is_not_sealed_on_disk_or_is_swapped_for_a_link_is_not_accepted(self):
        run_dir, expected = self.publish()
        os.chmod(run_dir, 0o700)
        with self.assertRaises(L.IntegrityFailure):
            self.audit(run_dir, expected)                                         # a writable directory is not a sealed run
        self.audit(run_dir, expected, require_sealed_modes=False)
        os.chmod(run_dir, 0o500)
        link = run_dir.parent / "linked" / self.RUN
        link.parent.mkdir()
        os.symlink(run_dir, link)
        with self.assertRaises(L.IntegrityFailure):
            self.audit(link, expected)                                            # the directory is opened without following a link
        os.chmod(run_dir, 0o700)
        os.chmod(run_dir / "result.json", 0o600)
        alias = run_dir / "result.json"
        extra = self.decoy.roots.runs.parent / "alias-target"
        os.link(alias, extra)                                                     # a second name for a sealed file
        with self.assertRaises(L.IntegrityFailure):
            self.audit(run_dir, expected, require_sealed_modes=False)

    def test_the_child_of_a_verification_failure_is_reduced_to_a_digest_in_the_published_report(self):
        failing = L.parse_verifier_output(1, "", f"Traceback ... observedMae {SECRET} ...")
        self.assertEqual(failing["report"]["status"], "FAIL")
        self.assertNotIn(SECRET, json.dumps(failing["report"]))
        self.assertIn(SECRET, failing["_diagnostic"]["stderr"])
        failing = L.parse_verifier_output(1, json.dumps({"status": "FAIL", "error": f"cell {SECRET} differs"}), "")
        self.assertNotIn(SECRET, json.dumps(failing["report"]))
        passing = L.parse_verifier_output(0, json.dumps({"status": "PASS", "x": 1}), "")
        self.assertEqual(passing, {"exit_code": 0, "report": {"status": "PASS", "x": 1}})
        self.assertNotIn("_diagnostic", passing)

    def test_the_audit_probe_modules_documented_in_the_audit_are_now_rejected(self):
        """probe.py: MATRIX / PREFLIGHT / RECOVERY / SEAL negatives. Matrix and preflight are covered above; the invented seal is covered by
        test_a_seal_that_is_self_consistent_but_wrong_in_any_field_is_rejected; the recovery case is covered by the lifecycle tests."""
        run_dir, expected = self.publish()
        forged, identity = self.reseal(run_dir, "probe", mutate_seal=lambda b: b.update(receipt_identity_sha256="0" * 64, bindings_sha256="0" * 64,
                                                                                        implementation_commit="0" * 40, protected_files=[]))
        with self.assertRaises(L.IntegrityFailure):
            self.audit(forged, identity)


# ===================================================================================================================== FC-A4 lifecycle (no process needed)
class CL4RunPhases(unittest.TestCase):
    """Every interruption point has a name; the failure writer never fails a sealed run; the reservation always survives."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.runs = Path(self._tmp.name) / "runs"
        self.runs.mkdir()

    def tearDown(self):
        for run in list(L._LIVE):
            L.release_live(run)
        D.make_writable(Path(self._tmp.name))
        self._tmp.cleanup()

    def test_each_interruption_point_has_its_own_phase(self):
        run = "S4-RUN-060"
        self.assertEqual(L.run_phase(self.runs, run), "UNUSED")
        L.reserve_run(self.runs, run)
        self.assertEqual((L.run_phase(self.runs, run), L.run_state(self.runs, run)), ("RESERVED", "INTERRUPTED_RESERVED"))
        (self.runs / f".staging-{run}").mkdir()
        self.assertEqual(L.run_phase(self.runs, run), "STAGED")
        os.rename(self.runs / f".staging-{run}", self.runs / run)
        self.assertEqual((L.run_phase(self.runs, run), L.run_state(self.runs, run)), ("POST_RENAME_PRE_SEAL", "INCOMPLETE_NO_COMPLETION_MARKER"))
        (self.runs / run / "COMPLETION-SEAL.json").write_bytes(b"{}")
        self.assertEqual((L.run_phase(self.runs, run), L.run_state(self.runs, run)), ("SEALED_UNVERIFIED", "COMPLETE_CANDIDATE"))
        (self.runs / f".completion-{run}.json").write_bytes(b"{}")
        self.assertEqual(L.run_phase(self.runs, run), "COMPLETE")
        shutil_run = "S4-RUN-061"
        L.reserve_run(self.runs, shutil_run)
        (self.runs / f"{shutil_run}.FAILED").mkdir()
        self.assertEqual(L.run_phase(self.runs, shutil_run), "FAILED")

    def test_an_error_after_the_seal_never_fails_or_renames_a_sealed_run(self):
        run = "S4-RUN-062"
        (self.runs / run).mkdir()
        (self.runs / run / "COMPLETION-SEAL.json").write_bytes(b"{}")
        L._record_failure(self.runs, run, "DECOY", RuntimeError(f"late error quoting {SECRET}"))
        self.assertFalse((self.runs / f"{run}.FAILED").exists())
        note = (self.runs / f".post-seal-note-{run}.json").read_text()
        self.assertNotIn(SECRET, note)
        self.assertEqual(L.run_phase(self.runs, run), "SEALED_UNVERIFIED")                    # still only a candidate until it verifies

    def test_a_failure_before_the_seal_preserves_a_final_directory_and_withholds_arbitrary_error_text(self):
        run = "S4-RUN-063"
        (self.runs / run).mkdir(mode=0o700)
        (self.runs / run / "result.json").write_bytes(b"{}")
        L._record_failure(self.runs, run, "DECOY", ValueError(f"row quotes {SECRET}"))
        self.assertTrue((self.runs / f"{run}.FAILED" / "result.json").is_file())             # post-rename evidence is kept under the failure name
        self.assertFalse((self.runs / run).exists())
        text = (self.runs / f"{run}.FAILED" / "FAILURE.json").read_text()
        self.assertNotIn(SECRET, text)
        self.assertIn("message withheld", text)
        self.assertEqual(L.run_phase(self.runs, run), "FAILED")


# ===================================================================================================================== FC-A4 supervised recovery (LINUX, native ext4)
@needs_linux
class CL4SupervisedRecovery(unittest.TestCase):
    """Recovery states exercised on native ext4: reserved, staged, post-rename pre-seal, sealed-unverified; children proved stopped first."""

    def setUp(self):
        self.base = F.fresh_dir("cl4")
        self.decoy = D.DecoyRoot(self.base / "decoy")
        self.runs = self.decoy.roots.runs

    def tearDown(self):
        for run in list(L._LIVE):
            L.release_live(run)
        F.remove_tree(self.base)

    def interrupted(self, run, phase):
        """Reproduce the on-disk state of an interruption at ``phase`` (the launcher died, so its liveness lock is gone)."""
        L.reserve_run(self.runs, run)
        L.release_live(run)
        if phase in ("STAGED", "POST_RENAME_PRE_SEAL"):
            staging = self.runs / f".staging-{run}"
            staging.mkdir(mode=0o700)
            for name, data in (("result.json", b'{"invented":1}\n'), ("verifier-outcomes.json", b'{"invented-outcome-decoy":1}\n')):
                (staging / name).write_bytes(data)
                os.chmod(staging / name, 0o400)
            work = self.decoy.roots.work / run
            (work / "values").mkdir(parents=True, mode=0o700)
            (work / "values/staged-copy.jsonl").write_bytes(b"INVENTED-STAGED-VALUE-COPY\n")
            os.chmod(work / "values/staged-copy.jsonl", 0o400)
            os.chmod(work / "values", 0o500)
            if phase == "POST_RENAME_PRE_SEAL":
                os.rename(staging, self.runs / run)

    def test_reserved_staged_and_post_rename_pre_seal_runs_are_preserved_and_the_work_area_removed(self):
        for number, phase in ((70, "RESERVED"), (71, "STAGED"), (72, "POST_RENAME_PRE_SEAL")):
            run = f"S4-RUN-0{number}"
            with self.subTest(phase):
                self.interrupted(run, phase)
                self.assertEqual(L.run_phase(self.runs, run), phase)
                out = L.recover_interrupted(self.decoy.roots, run)
                self.assertEqual((out["phase_found"], out["state"], out["phase_after"]), (phase, "FAILED", "FAILED"))
                failed = self.runs / f"{run}.FAILED"
                failure = json.loads((failed / "FAILURE.json").read_bytes())
                self.assertEqual((failure["completed"], failure["stage"]), (False, f"INTERRUPTED_RECOVERED_{phase}"))
                self.assertTrue((self.runs / f".reserved-{run}").exists())                      # the reservation survives
                self.assertFalse((self.runs / run).exists())
                self.assertFalse(any((failed / n).exists() for n in ("COMPLETION-SEAL.json", "verification-report.json")))
                if phase != "RESERVED":
                    self.assertTrue((failed / "verifier-outcomes.json").is_file())             # protected export preserved
                    self.assertEqual(os.stat(failed).st_mode & 0o077, 0)                       # and private
                self.assertFalse((self.decoy.roots.work / run).exists())                       # the staged value copies are gone
                with self.assertRaises(L.LaunchError):
                    L.recover_interrupted(self.decoy.roots, run)                                # one recovery; never repeated or retried
                with self.assertRaises(L.LaunchError):
                    L.reserve_run(self.runs, run)                                               # the run id stays spent

    def test_recovery_refuses_a_run_whose_launcher_is_still_alive_and_touches_nothing(self):
        run = "S4-RUN-073"
        L.reserve_run(self.runs, run)                                                           # this process holds the liveness lock
        (self.runs / f".staging-{run}").mkdir(mode=0o700)
        before = sorted(p.name for p in self.runs.iterdir())
        with self.assertRaises(L.LaunchError) as caught:
            L.recover_interrupted(self.decoy.roots, run)
        self.assertIn("still alive", str(caught.exception))
        self.assertEqual(sorted(p.name for p in self.runs.iterdir()), before)
        # a second process holding the lock is equally refused (flock is per open file description)
        L.release_live(run)
        holder = subprocess.Popen([sys.executable, "-c", "import fcntl,os,sys,time;fd=os.open(sys.argv[1],os.O_RDONLY);fcntl.flock(fd,fcntl.LOCK_EX);"
                                   "print('held',flush=True);time.sleep(600)", str(self.runs / f".reserved-{run}")], stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(holder.stdout.readline().strip(), "held")
            with self.assertRaises(L.LaunchError):
                L.recover_interrupted(self.decoy.roots, run)
        finally:
            holder.kill()
            holder.wait()
        L.recover_interrupted(self.decoy.roots, run)                                          # the holder is gone: recovery proceeds

    def test_a_surviving_child_of_the_run_is_killed_and_proved_gone_before_protected_work_is_removed(self):
        run = "S4-RUN-074"
        self.interrupted(run, "STAGED")
        order = self.decoy.roots.work / run / "orders"
        order.mkdir(mode=0o700)
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)", str(order / "evaluator.json")], start_new_session=True)
        try:
            self.assertTrue(s4_locked.scan_children(str(self.decoy.roots.work / run) + "/"))
            out = L.recover_interrupted(self.decoy.roots, run)
            self.assertEqual([c["result"] for c in out["children_stopped"]], ["KILLED_AND_GONE"])
            child.wait(timeout=10)
            self.assertEqual(s4_locked.scan_children(str(self.decoy.roots.work / run) + "/"), [])
            self.assertFalse((self.decoy.roots.work / run).exists())
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()

    def test_protected_work_is_left_untouched_when_a_child_cannot_be_proved_stopped(self):
        run = "S4-RUN-075"
        self.interrupted(run, "STAGED")
        fake = [{"pid": 2 ** 22 + 7, "pgrp": 1, "session": 1, "state": "S"}]
        original = s4_locked.stop_and_prove_children
        with mock.patch.object(s4_locked, "scan_children", return_value=fake), mock.patch.object(os, "kill"), \
                mock.patch.object(s4_locked, "stop_and_prove_children", side_effect=lambda work: original(work, timeout=0.3)):
            with self.assertRaises(L.LaunchError) as caught:
                L.recover_interrupted(self.decoy.roots, run)
        self.assertIn("still alive", str(caught.exception))
        self.assertTrue((self.decoy.roots.work / run / "values/staged-copy.jsonl").exists())       # nothing removed or moved
        self.assertTrue((self.runs / f".staging-{run}").is_dir())
        self.assertFalse((self.runs / f"{run}.FAILED").exists())

    def test_completed_failed_and_unused_runs_are_not_recoverable(self):
        for phase, run in (("UNUSED", "S4-RUN-076"), ("FAILED", "S4-RUN-077")):
            if phase == "FAILED":
                L.reserve_run(self.runs, run)
                L.release_live(run)
                (self.runs / f"{run}.FAILED").mkdir()
            with self.assertRaises(L.LaunchError):
                L.recover_interrupted(self.decoy.roots, run)

    def test_evaluator_failure_output_goes_only_to_protected_diagnostics(self):
        run = "S4-RUN-078"
        receipt = self.decoy.receipt(run, locked=True)
        real = s4_locked.run_child

        def failing(role, run_work, order, timeout, **kw):
            if role == "evaluator":
                return subprocess.CompletedProcess([], 1, f"stdout {SECRET}", f"Traceback: mae={SECRET} is not valid")
            return real(role, run_work, order, timeout, **kw)
        with mock.patch.object(s4_locked, "run_child", failing):
            with self.assertRaises(L.LaunchError) as caught:
                L.launch("DECOY", receipt, run, self.decoy.roots, confinement="LOCKED")
        self.assertNotIn(SECRET, str(caught.exception))
        failed = self.runs / f"{run}.FAILED"
        self.assertNotIn(SECRET, (failed / "FAILURE.json").read_text())
        diagnostics = list((failed / "diagnostics").iterdir())
        self.assertEqual(len(diagnostics), 1)
        self.assertEqual(stat.S_IMODE(diagnostics[0].stat().st_mode), 0o400)
        self.assertEqual(stat.S_IMODE((failed / "diagnostics").stat().st_mode), 0o700)
        self.assertIn(SECRET, diagnostics[0].read_text())                                      # kept, privately, for the owner
        self.assertEqual(L.run_phase(self.runs, run), "FAILED")
        self.assertFalse((self.decoy.roots.work / run).exists())

    def test_verifier_failure_output_is_withheld_from_the_failed_runs_report(self):
        run = "S4-RUN-079"
        receipt = self.decoy.receipt(run, locked=True)
        real = s4_locked.run_child

        def failing(role, run_work, order, timeout, **kw):
            if role == "verifier":
                return subprocess.CompletedProcess([], 1, json.dumps({"status": "FAIL", "error": f"cell {SECRET} differs"}), f"trace {SECRET}")
            return real(role, run_work, order, timeout, **kw)
        with mock.patch.object(s4_locked, "run_child", failing):
            with self.assertRaises(L.LaunchError):
                L.launch("DECOY", receipt, run, self.decoy.roots, confinement="LOCKED")
        failed = self.runs / f"{run}.FAILED"
        self.assertNotIn(SECRET, (failed / "verification-report.json").read_text())
        self.assertNotIn(SECRET, (failed / "FAILURE.json").read_text())
        self.assertTrue(any(SECRET in p.read_text() for p in (failed / "diagnostics").iterdir()))


@needs_linux
class CL4SealedStateRecovery(unittest.TestCase):
    """A real locked decoy launch (about two minutes) whose completion is then interrupted at each late point."""

    @classmethod
    def setUpClass(cls):
        cls.base = F.fresh_dir("cl4s")
        cls.decoy = D.DecoyRoot(cls.base / "decoy")
        cls.runs = cls.decoy.roots.runs
        cls.run_id = "S4-RUN-080"
        cls.out = L.launch("DECOY", cls.decoy.receipt(cls.run_id, locked=True), cls.run_id, cls.decoy.roots, confinement="LOCKED")
        cls.seal = cls.out["seal"]["seal_identity_sha256"]

    @classmethod
    def tearDownClass(cls):
        F.remove_tree(cls.base)

    def test_a_published_run_has_a_ledger_outside_the_run_directory_and_audits_clean_with_its_digest(self):
        self.assertEqual(L.run_phase(self.runs, self.run_id), "COMPLETE")
        ledger = json.loads((self.runs / f".completion-{self.run_id}.json").read_bytes())
        self.assertEqual(ledger["seal_identity_sha256"], self.seal)
        self.assertEqual(self.out["completion"], ledger)
        trusted = L._load_context_and_trusted("DECOY", self.decoy.roots, locked=True)
        L.verify_completed_run(self.runs / self.run_id, trusted=trusted, run_id=self.run_id, mode="DECOY", confinement="LOCKED",
                               expected_seal_sha256=self.seal, reverify=self.decoy.roots)

    def test_a_seal_without_the_completion_ledger_is_finished_only_after_independent_verification(self):
        """Killed after the seal: finished (not failed) when the run verifies; a failure written after a successful seal does not erase it."""
        run = "S4-RUN-081"
        out = L.launch("DECOY", self.decoy.receipt(run, locked=True), run, self.decoy.roots, confinement="LOCKED")
        ledger = self.runs / f".completion-{run}.json"
        os.chmod(self.runs, 0o700)
        os.unlink(ledger)                                                                      # the interruption point: sealed, no completion evidence yet
        run_dir = self.runs / run
        os.chmod(run_dir, 0o700)                                                               # ... and not yet read-only
        for name in L.MANDATORY_FILES:
            os.chmod(run_dir / name, 0o600)
        self.assertEqual(L.run_phase(self.runs, run), "SEALED_UNVERIFIED")
        done = L.recover_interrupted(self.decoy.roots, run)
        self.assertEqual((done["phase_found"], done["sealed_run"], done["phase_after"]), ("SEALED_UNVERIFIED", "VERIFIED_AND_FINISHED", "COMPLETE"))
        self.assertEqual(stat.S_IMODE(run_dir.stat().st_mode), 0o500)
        self.assertEqual(json.loads(ledger.read_bytes())["seal_identity_sha256"], out["seal"]["seal_identity_sha256"])
        self.assertFalse((self.runs / f"{run}.FAILED").exists())

    def test_a_seal_that_does_not_verify_is_quarantined_never_completed(self):
        run = "S4-RUN-082"
        L.launch("DECOY", self.decoy.receipt(run, locked=True), run, self.decoy.roots, confinement="LOCKED")
        os.unlink(self.runs / f".completion-{run}.json")
        run_dir = self.runs / run
        os.chmod(run_dir, 0o700)
        os.chmod(run_dir / "result.json", 0o600)
        (run_dir / "result.json").write_bytes((run_dir / "result.json").read_bytes() + b" ")      # changed after the seal
        done = L.recover_interrupted(self.decoy.roots, run)
        self.assertEqual((done["sealed_run"], done["phase_after"]), ("QUARANTINED_NOT_VERIFIED", "FAILED"))
        failure = json.loads((self.runs / f"{run}.FAILED" / "FAILURE.json").read_bytes())
        self.assertEqual((failure["completed"], failure["stage"]), (False, "SEAL_NOT_VERIFIED"))
        self.assertTrue((self.runs / f"{run}.FAILED" / "COMPLETION-SEAL.json").is_file())          # preserved unchanged for the owner
        self.assertFalse((self.runs / f".completion-{run}.json").exists())


# ===================================================================================================================== FC-A4 killed launch with real children (LINUX)
@needs_linux
class CL4KilledLaunch(unittest.TestCase):
    """The launcher process is killed while the confined evaluator runs. No test helper kills a child: the kernel (parent-death signal) and
    the supervisor do, and recovery proves it."""

    def setUp(self):
        self.base = F.fresh_dir("cl4k")
        self.decoy = D.DecoyRoot(self.base / "decoy")

    def tearDown(self):
        F.remove_tree(self.base)

    def start(self, run):
        proc = F.launch_in_subprocess(self.decoy.roots, self.decoy.receipt(run, locked=True), run, self.base)
        order = self.decoy.roots.work / run / "orders" / "evaluator.json"
        deadline = time.time() + 600
        while not order.exists():
            if proc.poll() is not None or time.time() > deadline:
                self.fail(f"the launch ended before the evaluator started: {proc.communicate()[1][-600:]}")
            time.sleep(0.2)
        return proc

    def gone(self, run, seconds=15):
        needle = str(self.decoy.roots.work / run) + "/"
        deadline = time.time() + seconds
        while s4_locked.scan_children(needle) and time.time() < deadline:
            time.sleep(0.1)
        return s4_locked.scan_children(needle) == []

    def test_killing_the_launcher_stops_the_confined_children_without_any_helper(self):
        run = "S4-RUN-090"
        proc = self.start(run)
        self.assertTrue(s4_locked.scan_children(str(self.decoy.roots.work / run) + "/"), "the evaluator was running")
        os.kill(proc.pid, signal.SIGKILL)                                                        # the parent only; no group kill, no fixture cleanup
        proc.wait()
        self.assertTrue(self.gone(run), "a confined child outlived its killed launcher")
        self.assertEqual(L.run_phase(self.decoy.roots.runs, run), "STAGED" if (self.decoy.roots.runs / f".staging-{run}").exists() else "RESERVED")
        out = L.recover_interrupted(self.decoy.roots, run)
        self.assertEqual((out["state"], out["work_area_removed"]), ("FAILED", True))
        self.assertEqual(s4_locked.scan_children(str(self.decoy.roots.work / run) + "/"), [])
        with self.assertRaises(L.LaunchError):
            L.launch("DECOY", self.decoy.receipt(run, locked=True), run, self.decoy.roots, confinement="LOCKED")      # no automatic retry

    def test_terminating_the_launcher_stops_both_roles_writes_the_failure_and_removes_the_work_area_without_any_helper(self):
        run = "S4-RUN-091"
        proc = self.start(run)
        os.kill(proc.pid, signal.SIGTERM)
        proc.wait(timeout=180)
        self.assertTrue(self.gone(run, 5))
        runs = self.decoy.roots.runs
        failure = json.loads((runs / f"{run}.FAILED" / "FAILURE.json").read_bytes())
        self.assertEqual((failure["completed"], failure["error_type"]), (False, "KeyboardInterrupt"))
        self.assertFalse((self.decoy.roots.work / run).exists())
        self.assertEqual(L.run_phase(runs, run), "FAILED")
        self.assertTrue((runs / f".reserved-{run}").exists())


# ===================================================================================================================== FC-A5 deployment boundary
@needs_linux
class CL5DeploymentBoundary(unittest.TestCase):
    """The stand-in deployment: the registered layout and modes on the real ext4 filesystem, then every way of breaking the boundary."""

    def setUp(self):
        self.base = F.fresh_dir("cl5")
        self.spec = DF.build_standin(self.base)
        self.kw = DF.standin_kwargs()

    def tearDown(self):
        DF.remove_standin(self.base)

    def measure(self, **over):
        return s4_deploy.measure_deployment(self.spec, **{**self.kw, **over})

    def refused(self, fragment=None, **over):
        with self.assertRaises(s4_deploy.DeploymentError) as caught:
            self.measure(**over)
        if fragment:
            self.assertIn(fragment, str(caught.exception))

    def test_the_registered_layout_with_exact_modes_is_admitted_and_its_measurement_is_stable(self):
        first = self.measure()
        self.assertEqual(first["layout"]["runs"]["mode"], 0o700)
        self.assertEqual(first["layout"]["values"]["mode"], 0o750)
        self.assertEqual(first["inputs"]["values"]["files"], 1)
        self.assertEqual(first, self.measure())
        self.assertEqual(s4_trust.environment_identity({"d": first}), s4_trust.environment_identity({"d": self.measure()}))
        self.assertTrue(all("device" not in row for row in first["layout"].values()))

    def test_the_interactive_operator_account_is_refused_by_identity(self):
        with self.assertRaises(s4_deploy.DeploymentError) as caught:
            s4_deploy.measure_deployment(L.production_spec(), **{**self.kw, "check_identity": True})
        self.assertIn("dedicated service account", str(caught.exception))

    def test_a_denied_principal_reaches_nothing_and_group_membership_would_reach_the_inputs(self):
        runs, work, run006, values = (Path(self.spec[k]) for k in ("runs", "work", "run006", "values"))
        stranger = {"uid": 424242, "gid": 424242}
        for path in (runs, work, run006, values):
            row = s4_deploy.operator_denied(path, stranger["uid"], stranger["gid"])
            self.assertTrue(row["denied"], str(path))
        service_gid = os.getegid()
        member = s4_deploy.principal_access(os.lstat(values), 424242, {424242, service_gid})
        self.assertTrue(member["read"] and member["search"] and not member["write"])
        self.assertFalse(any(s4_deploy.principal_access(os.lstat(runs), 424242, {424242, service_gid}).values()))     # runs and work stay private
        owner = s4_deploy.principal_access(os.lstat(runs), os.geteuid(), {os.getegid()})
        self.assertTrue(owner["read"] and owner["write"] and owner["search"])
        report = s4_deploy.denial_report(self.spec, 424242, 424242)
        self.assertTrue(report["all_denied"])

    def test_any_group_or_world_access_bit_on_a_private_root_is_refused(self):
        for bit in (0o010, 0o040, 0o001, 0o004, 0o020, 0o002):
            for key in ("runs", "work"):
                with self.subTest(key=key, bit=bit):
                    os.chmod(self.spec[key], 0o700 | bit)
                    self.refused(f"mode {0o700 | bit:04o}")
                    os.chmod(self.spec[key], 0o700)
        for key in ("run006", "values"):
            os.chmod(self.spec[key], 0o755)
            self.refused()
            os.chmod(self.spec[key], 0o750)
        self.measure()

    def test_a_writable_ancestor_an_alias_a_link_or_a_bind_mount_is_refused(self):
        root = Path(self.spec["deployment_root"])
        os.chmod(root.parent, 0o775)
        self.refused("writable by a group")
        os.chmod(root.parent, 0o700)
        runs = Path(self.spec["runs"])
        moved = runs.with_name("runs-real")
        os.rename(runs, moved)
        os.symlink(moved, runs)
        self.refused()
        os.unlink(runs)
        os.rename(moved, runs)
        with mock.patch.object(s4_deploy, "_mounts", return_value=s4_deploy._mounts() + [(str(runs / "bind"), "ext4", "rw")]):
            self.refused("separate mount")
        with mock.patch.object(s4_deploy, "_mount_of", return_value=(str(root), "tmpfs", "rw")):
            self.refused("native ext4")
        self.measure()

    def test_an_acl_a_foreign_owner_or_an_extra_group_member_is_refused(self):
        with mock.patch.object(s4_deploy, "_acl_present", return_value=True):
            self.refused("POSIX ACL")
        self.refused("owned by", root_uid=os.geteuid() + 1)
        with mock.patch.object(s4_deploy.grp, "getgrgid", return_value=mock.Mock(gr_mem=["gary"])), \
                mock.patch.object(s4_deploy, "_identity", wraps=s4_deploy._identity):
            with self.assertRaises(s4_deploy.DeploymentError):
                s4_deploy._identity(dict(self.spec, service_account=dict(self.spec["service_account"], name="someone-else")))

    def test_sealed_inputs_must_be_root_owned_unwritable_single_name_regular_files(self):
        values = Path(self.spec["values"])
        target = values / "ledger" / "decoy-input.json"
        os.chmod(target, 0o640)
        self.refused("0440")
        os.chmod(target, 0o440)
        os.link(target, self.base / "second-name")
        self.refused("one name")
        os.unlink(self.base / "second-name")
        os.chmod(values / "ledger", 0o750)
        os.symlink(target, values / "ledger" / "alias")
        os.chmod(values / "ledger", 0o550)
        self.refused("symbolic link")
        os.chmod(values / "ledger", 0o750)
        os.unlink(values / "ledger" / "alias")
        os.chmod(values / "ledger", 0o550)
        (Path(self.spec["run006"]).parent / "stray").mkdir()
        self.refused("other than run006 and values")
        (Path(self.spec["run006"]).parent / "stray").rmdir()
        self.measure()

    def test_a_work_area_with_leftover_work_or_a_root_with_extra_entries_is_refused(self):
        (Path(self.spec["work"]) / "S4-RUN-001").mkdir()
        self.refused("work area is not empty")
        (Path(self.spec["work"]) / "S4-RUN-001").rmdir()
        (Path(self.spec["deployment_root"]) / "scratch").mkdir()
        self.refused("entries other than its layout")

    def test_the_code_and_the_sealed_inputs_are_not_writable_by_the_service_account(self):
        os.chmod(self.spec["code"], 0o755)
        self.refused("mode 0755")
        os.chmod(self.spec["code"], 0o555)
        self.measure()

    def test_the_strict_private_root_check_refuses_group_and_other_read_and_search_bits(self):
        path = self.base / "private"
        path.mkdir(mode=0o700)
        s4_fsafe.check_private_root(path)
        for mode in (0o750, 0o705, 0o770, 0o701, 0o710):
            os.chmod(path, mode)
            with self.assertRaises(OSError, msg=oct(mode)):
                s4_fsafe.check_private_root(path)

    def test_every_run_file_has_an_explicit_retention_class_and_the_two_exports_are_classified(self):
        self.assertEqual(set(L.FILE_CLASSES), set(L.MANDATORY_FILES))
        self.assertEqual(L.FILE_CLASSES["verifier-outcomes.json"], "PROTECTED_OUTCOME_NEVER_EXPORTED")
        self.assertEqual(L.FILE_CLASSES["verifier-inputs.json"], "RESTRICTED_OUTCOME_FREE_PRIVATE")
        self.assertEqual(L.PROTECTED_FILES, ("verifier-outcomes.json",))
        self.assertEqual(L.RESTRICTED_FILES, ("verifier-inputs.json",))
        self.assertTrue(set(L.PROTECTED_FILES) | set(L.RESTRICTED_FILES) <= set(L.MANDATORY_FILES))
        policy = (IR / "research/IR011-S4-readiness/final-controls/closure-001/protected-exports-retention.md").read_text(encoding="utf-8")
        for name in L.MANDATORY_FILES:
            self.assertIn(name, policy, name)
        self.assertIn("PROTECTED_OUTCOME_NEVER_EXPORTED", policy)
        self.assertIn("RESTRICTED_OUTCOME_FREE_PRIVATE", policy)

    def test_the_published_run_directory_is_private_and_its_seal_names_the_retention_classes(self):
        # a published decoy run (unlocked, fast) on this filesystem: directory 0500, files 0400, classes in the seal and the manifest
        decoy = D.DecoyRoot(self.base / "decoy")
        out = L.launch("DECOY", decoy.receipt("S4-RUN-001"), "S4-RUN-001", decoy.roots)
        run_dir = Path(out["run_dir"])
        self.assertEqual(stat.S_IMODE(run_dir.stat().st_mode), 0o500)
        for name in L.MANDATORY_FILES:
            self.assertEqual(stat.S_IMODE((run_dir / name).stat().st_mode), 0o400, name)
        seal = json.loads((run_dir / "COMPLETION-SEAL.json").read_bytes())
        manifest = json.loads((run_dir / "launch-manifest.json").read_bytes())
        for doc in (seal, manifest):
            self.assertEqual(doc["file_classes"], L.FILE_CLASSES)
            self.assertEqual((doc["protected_files"], doc["restricted_files"]), (list(L.PROTECTED_FILES), list(L.RESTRICTED_FILES)))
        D.make_writable(run_dir.parent)


class CL5StaticBoundary(unittest.TestCase):
    """Parts of the boundary that need no Linux filesystem."""

    def test_the_provisioning_and_probe_scripts_exist_and_state_the_owner_side_commands(self):
        deploy = IR / "tools/deploy"
        for name in ("provision-s4-account.sh", "s4-operator-denial-probe.sh", "s4-service-selftest.sh"):
            text = (deploy / name).read_text(encoding="utf-8")
            self.assertTrue(text.startswith("#!/usr/bin/env bash"), name)
            self.assertIn("pipefail", text, name)
            self.assertIn("set -", text, name)
        provision = (deploy / "provision-s4-account.sh").read_text(encoding="utf-8")
        for fragment in ("useradd", "--uid 62411", "/usr/sbin/nologin", "passwd -l", "safe.directory", "install -d -o root -g root -m 0755",
                         "-m 0700", "id -nG", "refuses to run unless"):
            self.assertIn(fragment, provision)
        self.assertIn("DRY_RUN", provision)                                  # nothing changes unless the owner sets APPLY=1

    def test_the_deployment_documents_name_the_dedicated_account_and_every_owner_side_command(self):
        text = (IR / "research/IR011-S4-readiness/final-controls/closure-001/deployment-runbook.md").read_text(encoding="utf-8")
        for fragment in ("iracs-s4", "62411", "/srv/iracs-s4", "sudo -u iracs-s4", "no interactive shell", "OWNER-SIDE", "denied principal"):
            self.assertIn(fragment, text)


if __name__ == "__main__":
    unittest.main()
