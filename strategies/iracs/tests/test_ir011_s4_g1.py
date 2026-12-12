"""IR011-S4 G1: structural inspection of the outcome artifacts, the G1 receipt and the scoring gate. Synthetic data only."""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TOOLS = ROOT / "strategies/iracs/tools"
sys.path[:0] = [str(ROOT / "strategies/iracs/src/python"), str(TOOLS)]

from iracs.s3_broker import AccessDenied, Broker, manifest_identity  # noqa: E402
from iracs.s3_receipts import STRUCTURAL, ReceiptError, receipt_identity, validate_receipt  # noqa: E402
from iracs.s4_outcome_structure import StructuralLeak, assert_structural_only, inspect_day, inspect_outcome_structure  # noqa: E402
from iracs.s4_receipts import G1, require_scoring_authority, validate_g1_receipt  # noqa: E402
import s4_g1_build as build  # noqa: E402
from s4_g1_isolation_probe import synthetic_rows  # noqa: E402
from iracs.seqdecision_protocol import AMENDMENT_001_RELATIVE_DIR, load_and_validate_amendment_001  # noqa: E402

CONTRACT = "IRACS-DATA-0.2"
DAYS = ["2026-04-01", "2026-04-02"]
ENTERED = frozenset({("2026-04-01", "10:00", "PCS"), ("2026-04-02", "11:55", "CCS")})
INVENTED_VALUES = ("1.5", "0.5", "100.5")


def files(days=DAYS):
    return {d: synthetic_rows(d, CONTRACT) for d in days}


def mutate(raw: bytes, fn) -> bytes:
    rows = [json.loads(line) for line in raw.decode().splitlines()]
    fn(rows)
    return ("\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n").encode()


class OutcomeStructure(unittest.TestCase):
    def test_valid_synthetic_ledger_has_no_findings_and_emits_no_value(self):
        report = inspect_outcome_structure(files(), DAYS, ENTERED, CONTRACT)
        self.assertEqual(report["findings"], [])
        self.assertTrue(report["entered_key_join_coverage_complete"])
        self.assertEqual((report["entered_keys_total"], report["rows_total"]), (2, 96))
        text = json.dumps(report)
        for value in INVENTED_VALUES:
            self.assertNotIn(f'"{value}"', text)
        self.assertFalse(report["outcome_values_emitted"])
        self.assertFalse(report["evaluator_or_classifier_invoked"])

    def test_report_carries_no_per_state_count_or_classification(self):
        text = json.dumps(inspect_outcome_structure(files(), DAYS, ENTERED, CONTRACT)).lower()
        for forbidden in ("safe", "unsafe", "sey", "uey", "verdict", "bootstrap", "complete_count", "partial_count"):
            self.assertNotIn(forbidden, text)

    def test_value_present_in_the_wrong_state_is_a_presence_finding(self):
        def bad(rows):
            rows[0]["horizons"]["H60"]["mae"] = "2.0"  # PARTIAL must carry no mae
        raw = {**files(), DAYS[0]: mutate(files()[DAYS[0]], bad)}
        report = inspect_outcome_structure(raw, DAYS, ENTERED, CONTRACT)
        self.assertFalse(report["outcome_field_presence_and_syntax"]["mae_present_iff_complete"])
        self.assertTrue(any("mae_present_iff_complete" in f for f in report["findings"]))
        self.assertNotIn("2.0", json.dumps(report))

    def test_binary_float_and_non_decimal_text_are_flagged_without_echoing_them(self):
        def bad(rows):
            rows[0]["horizons"]["H15"]["observedMae"] = 1.25
            rows[1]["horizons"]["H15"]["mae"] = "1,5e3"
        report = inspect_outcome_structure({**files(), DAYS[0]: mutate(files()[DAYS[0]], bad)}, DAYS, ENTERED, CONTRACT)
        self.assertFalse(report["outcome_field_presence_and_syntax"]["no_binary_float_in_any_outcome_field"])
        self.assertFalse(report["outcome_field_presence_and_syntax"]["outcome_text_is_exact_decimal_syntax"])
        self.assertNotIn("1.25", json.dumps(report))
        self.assertNotIn("1,5e3", json.dumps(report))

    def test_missing_entered_key_row_breaks_join_coverage(self):
        def drop(rows):
            rows[:] = [r for r in rows if not (r["minute"] == 600 and r["side"] == "PCS")]
        report = inspect_outcome_structure({**files(), DAYS[0]: mutate(files()[DAYS[0]], drop)}, DAYS, ENTERED, CONTRACT)
        self.assertFalse(report["entered_key_join_coverage_complete"])
        self.assertFalse(report["checks"]["key_grid_equals_24_clocks_x_2_sides"])

    def test_wrong_contract_extra_field_and_unpaired_joint_are_findings(self):
        def bad(rows):
            rows[0]["contract"] = "OTHER"
            rows[2]["extra"] = 1
            rows[5]["joint"] = "f" * 64
        report = inspect_outcome_structure({**files(), DAYS[0]: mutate(files()[DAYS[0]], bad)}, DAYS, ENTERED, CONTRACT)
        for flag in ("contract_equals_support_contract", "all_rows_have_the_expected_field_set", "joint_is_sha256_and_equal_across_the_two_sides"):
            self.assertFalse(report["checks"][flag], flag)

    def test_producer_contract_names_are_checked(self):
        def renamed(rows):
            for r in rows:
                r["horizons"]["15"] = r["horizons"].pop("H15")
                r["schema"] = "OTHER"
                for cell in r["horizons"].values():
                    cell["status"] = cell.pop("state")
        report = inspect_outcome_structure({**files(), DAYS[0]: mutate(files()[DAYS[0]], renamed)}, DAYS, ENTERED, CONTRACT)
        for flag in ("horizon_keys_are_the_producer_set", "row_schema_is_the_producer_schema", "cells_use_state_not_status"):
            self.assertFalse(report["checks"][flag], flag)

    def test_uncovered_calendar_date_is_a_finding(self):
        report = inspect_outcome_structure({DAYS[0]: files()[DAYS[0]]}, DAYS, ENTERED, CONTRACT)
        self.assertTrue(any("no value records file" in f for f in report["findings"]))

    def test_whitelist_rejects_leaks(self):
        for leak in ("1.5", 1.5, b"x", {"k": "12"}, ["-3.25"], {"a b!": 1}):
            with self.assertRaises(StructuralLeak, msg=repr(leak)):
                assert_structural_only({"x": leak})
        assert_structural_only({"x": ["COMPLETE", True, None, 3, "2026-04-01", "10:00"]})

    def test_per_day_inspection_never_returns_a_value_field(self):
        day = inspect_day(DAYS[0], files()[DAYS[0]], ENTERED, CONTRACT)
        self.assertNotIn("observedMae", json.dumps({k: v for k, v in day.items() if k not in ("cell_field_names", "outcome_field_type_classes", "outcome_field_presence_and_syntax")}))


class OutcomeAdapter(unittest.TestCase):
    """SD-SCO-2: synthetic rows only. classify_outcome is run on invented values to prove the rename, never on real data."""

    def rows(self, day, mutate_fn=None):
        rows = [json.loads(line) for line in synthetic_rows(day, CONTRACT).decode().splitlines()]
        if mutate_fn:
            mutate_fn(rows)
        return rows

    def test_adapter_makes_producer_cells_reach_the_classifier_label_contract(self):
        from decimal import Decimal
        from iracs.s4_outcome_adapter import outcomes_from_rows
        from iracs.seqdecision_evaluation import classify_outcome
        rows = self.rows(DAYS[0], lambda rs: [c.update(mae="0.10", observedMae="0.10") for r in rs for c in r["horizons"].values() if c["state"] == "COMPLETE"])
        for r in rows:  # make every gate horizon COMPLETE so a SAFE path exists
            for h in ("H15", "H30", "H60", "H120"):
                r["horizons"][h].update(state="COMPLETE", observedMae="0.10", mae="0.10", bp="0.01", timeToMae=5)
        raw_cells = {row["horizons"] and (DAYS[0], f"{row['minute'] // 60:02d}:{row['minute'] % 60:02d}", row["side"]): row["horizons"] for row in rows}
        key = (DAYS[0], "10:00", "PCS")
        self.assertEqual(classify_outcome(Decimal("100"), raw_cells[key]), "UNKNOWN")  # without the adapter `state` is not seen
        outcomes = outcomes_from_rows(rows, DAYS[0])
        self.assertEqual(classify_outcome(Decimal("100"), outcomes[key]), "SAFE")
        self.assertEqual(classify_outcome(Decimal("0.10"), outcomes[key]), "UNSAFE")  # 0.10 > 0.40 * 0.10

    def test_adapter_passes_only_gate_horizons_and_fails_closed(self):
        from iracs.s4_outcome_adapter import OutcomeContractError, cell_for_classifier, outcomes_from_rows
        out = outcomes_from_rows(self.rows(DAYS[0]), DAYS[0])
        self.assertEqual(len(out), 48)
        self.assertEqual(set(next(iter(out.values()))), {"H15", "H30", "H60", "H120"})
        bad_cases = ({"state": "MISSING", "observedMae": None, "mae": None}, {"status": "COMPLETE", "state": "COMPLETE"},
                     {"state": "COMPLETE", "observedMae": 1.5, "mae": "1.5"}, {"nostate": 1})
        for cell in bad_cases:
            with self.assertRaises(OutcomeContractError):
                cell_for_classifier(cell)
        with self.assertRaises(OutcomeContractError):
            outcomes_from_rows(self.rows(DAYS[0]) + self.rows(DAYS[0])[:1], DAYS[0])
        with self.assertRaises(OutcomeContractError):
            outcomes_from_rows(self.rows(DAYS[0]), DAYS[1])

    def test_adapter_is_not_imported_by_the_structural_path(self):
        import ast
        tree = ast.parse((ROOT / "strategies/iracs/src/python/iracs/s4_outcome_structure.py").read_text(encoding="utf-8"))
        imported = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        self.assertEqual({m.split(".")[0] for m in imported} - {"__future__", "json", "re", "collections", "typing"}, set())


class G1Receipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest = {"inventory": {"values": {"a/records.jsonl": {"bytes": 1, "day": DAYS[0], "role": "records", "sha256": "1" * 64}}},
                    "calendar": DAYS[:1], "manifest_sha256": "2" * 64}
        amend = load_and_validate_amendment_001(ROOT)
        reg = (ROOT / AMENDMENT_001_RELATIVE_DIR / "registration_record.sha256").read_text().strip()
        env = {"name": "test", "os_isolation_tested": True}
        cls.receipt, cls.expected = build.make_receipt(manifest, [[DAYS[0], "10:00", "PCS"]], "a" * 40, env, "3" * 64, amend, reg, DAYS[:1])

    def fresh(self):
        return copy.deepcopy(self.receipt)

    def reseal(self, receipt):
        receipt["receipt_identity_sha256"] = receipt_identity(receipt)
        return receipt

    def test_well_formed_receipt_validates_and_grants_only_structure(self):
        self.assertEqual(validate_g1_receipt(self.receipt, self.expected), frozenset({"OUTCOME_STRUCTURE_READ"}))
        self.assertIsNone(self.receipt["authorization"]["signature"])
        self.assertIsNone(self.receipt["authorization"]["authorized_at_utc"])

    def test_invented_signature_or_time_is_refused(self):
        for key, value in (("signature", "sig"), ("authorized_at_utc", "2026-12-11T10:00:00Z")):
            r = self.fresh()
            r["authorization"][key] = value
            with self.assertRaises(ReceiptError):
                validate_g1_receipt(self.reseal(r), self.expected)

    def test_value_grants_and_identity_tampering_are_refused(self):
        for grants in (["OUTCOME_STRUCTURE_READ", "OUTCOME_VALUES"], ["RELEASED_HISTORICAL_PATH_VALUES"], ["SCIENTIFIC_SCORING"], []):
            r = self.fresh()
            r["grants"] = grants
            with self.assertRaises(ReceiptError):
                validate_g1_receipt(self.reseal(r), self.expected)
        r = self.fresh()
        r["grants"].append("OUTCOME_VALUES")  # not resealed: identity must also fail
        with self.assertRaises(ReceiptError):
            validate_g1_receipt(r, self.expected)

    def test_expected_identity_mismatch_and_scope_binding_are_refused(self):
        for name in self.expected:
            bad = {**self.expected, name: "9" * 64}
            with self.assertRaises(ReceiptError, msg=name):
                validate_g1_receipt(self.receipt, bad)
        r = self.fresh()
        r["access"]["artifact_scope"]["manifest_sha256"] = "9" * 64
        with self.assertRaises(ReceiptError):
            validate_g1_receipt(self.reseal(r), self.expected)
        r = self.fresh()
        r["access"]["prohibited_fields"] = r["access"]["prohibited_fields"][:-1]
        with self.assertRaises(ReceiptError):
            validate_g1_receipt(self.reseal(r), self.expected)

    def test_a_g1_receipt_carries_no_other_authority(self):
        with self.assertRaises(ReceiptError):
            validate_receipt(self.receipt, STRUCTURAL, self.expected)  # not a structural receipt
        with self.assertRaises(ReceiptError):
            require_scoring_authority(self.receipt, self.expected)  # no scoring authority under a structural G1 receipt
        self.assertEqual(self.receipt["class"], G1)

    def test_structural_broker_still_refuses_value_files(self):
        manifest = {"schema": "x", "roots": {"values": "v"}, "inventory": {"values": {"r.jsonl": {"bytes": 1, "day": DAYS[0], "role": "records", "sha256": "1" * 64}}},
                    "calendar": DAYS[:1], "tier": "SYNTHETIC", "manifest_sha256": "0" * 64,
                    "scope": "STRUCTURAL_INSPECTION_NON_VALUE_ARTIFACTS_ONLY"}
        manifest.pop("manifest_sha256")
        manifest["manifest_sha256"] = manifest_identity(manifest)
        with self.assertRaises(AccessDenied):
            Broker(Path("."), manifest, {"STRUCTURAL_METADATA", "STRUCTURAL_FIELDS"})

    def test_g1_launcher_and_inspector_load_no_evaluator_or_scoring_module(self):
        code = ("import sys;sys.path[:0]=[%r,%r];import iracs.s4_outcome_structure,iracs.s4_receipts;"
                "bad=[m for m in ('iracs.seqdecision_evaluation','iracs.seqdecision_engine','iracs.s4_runner') if m in sys.modules];"
                "print(bad)" % (str(ROOT / 'strategies/iracs/src/python'), str(TOOLS)))
        out = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, cwd=str(ROOT))
        self.assertEqual(out.stdout.strip(), "[]", out.stderr[-400:])


@unittest.skipUnless(sys.platform.startswith("linux"), "the launcher imports the Linux sandbox")
class Launcher(unittest.TestCase):
    def test_git_gate_refuses_dirty_changed_unregistered_or_unpushed_state(self):
        import s4_g1_structural_run as run
        receipt = {"bindings": {"implementation_commit": "a" * 40}}
        calls = []

        def fake(dirty="", changed="", fail_ls=False):
            def git(*args):
                calls.append(args[0])
                if args[0] == "status":
                    return dirty
                if args[0] == "diff":
                    return changed
                if args[0] == "ls-files" and fail_ls:
                    raise subprocess.CalledProcessError(1, "git")
                return "b" * 40
            return git
        original = run.git
        try:
            for kwargs in ({"dirty": " M x"}, {"changed": "strategies/iracs/src/x.py"}, {"fail_ls": True}):
                run.git = fake(**kwargs)
                with self.assertRaises((SystemExit, subprocess.CalledProcessError)):
                    run.git_gate(receipt, ["p"], "origin/none")
        finally:
            run.git = original


if __name__ == "__main__":
    unittest.main()
