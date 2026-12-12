"""IR011-S4 Repair 001: executable evidence for Audit 001 findings A01-A08. Invented data and decoy roots only; no historical outcome access.

Each test class names the finding it answers. The decoy launch runs the real production launcher path end to end (separate-process pinned
verifier included) on invented data in the exact real formats.
"""
import ast
import copy
import json
import os
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
IR = ROOT / "strategies/iracs"
sys.path[:0] = [str(IR / "src/python"), str(HERE), str(ROOT)]

import s4_decoy_fixtures as D  # noqa: E402
import verify_ir011_synthetic_result as verifier  # noqa: E402
from iracs import s4_launcher as L  # noqa: E402
from iracs import s4_outcome_adapter as A  # noqa: E402
from iracs import seqdecision_evaluation as ev  # noqa: E402
from iracs.s3_broker import canonical  # noqa: E402
from iracs.s3_receipts import ReceiptError, receipt_identity  # noqa: E402
from iracs.seqdecision_engine import _jsonable, run_evaluation  # noqa: E402
from iracs.seqdecision_resampler import draw_indices, stream_identity  # noqa: E402

CORE = L.PRODUCTION_PINS["protocol_core_hash"]


def tmpdir():
    return tempfile.TemporaryDirectory(ignore_cleanup_errors=True)


def rows(variant, spec, days, clock="10:00"):
    """spec per date: N (no trade), S, U, K (entered SAFE/UNSAFE/UNKNOWN)."""
    out = []
    for day, code in zip(days, spec):
        if code == "N":
            out.append(ev.DateResult(day, variant, "NO_TRADE", None, None, "NOT_ENTERED", None))
        else:
            out.append(ev.DateResult(day, variant, "ENTER", clock, "PCS", {"S": "SAFE", "U": "UNSAFE", "K": "UNKNOWN"}[code], "20"))
    return tuple(out)


def verifier_rows(date_results):
    return [{"date": r.day, "decision": [r.action, r.clock, r.side], "outcome": r.outcome} for r in date_results]


def compare(comparison, a, b, days, guards, tier="SYNTHETIC", population_id="FULL", mask=None):
    sid = stream_identity(CORE, tier, comparison.id, population_id, days, 5)[0]
    return ev.evaluate_comparison(comparison, {comparison.a: a, comparison.b: b}, days, CORE, guards, expected_stream_id=sid,
                                  population_id=population_id, population_mask=mask, tier=tier), sid


GUARDS_OK = {m: {f"{s}:H{h}": "ADEQUATE" for s in ("PCS", "CCS") for h in (15, 30, 60, 120)} for m in ("R0", "REF", "REF-ALL")}
GUARDS_S4 = {**GUARDS_OK, "REF-ALL": {c: "NOT_RECORDED" for c in GUARDS_OK["R0"]}}
DAYS20 = tuple(f"2099-01-{d:02d}" for d in range(1, 21))


class A02ConditionalBreachAndPopulationReport(unittest.TestCase):
    """A02: SM-8/9 conditional intervals with finite and zero-entry draws, undefined handling, comparison-population report."""

    DAYS = ("2099-01-05", "2099-01-06", "2099-01-07", "2099-01-08", "2099-01-09")

    def test_conditional_interval_matches_the_independent_verifier_with_finite_and_zero_entry_draws(self):
        a = rows("V03", "N" * 15 + "SUNKS", DAYS20)  # 15 consecutive no-entry dates: some draws have sum E = 0 (undefined draws)
        b = rows("V02", "N" * 20, DAYS20)            # B never enters: conditional rate undefined in every draw
        out, sid = compare(ev.Comparison("SCMP3", "V03", "V02", "F", False), a, b, DAYS20, GUARDS_OK)
        got = _jsonable(out)
        indices = verifier.reference_indices(sid, len(DAYS20), 5)
        expected, empty = verifier.conditional_diagnostic(verifier_rows(a), verifier_rows(b), [True] * 20, indices, (251, 9750))
        self.assertEqual(got["conditional_breach_diagnostic"], expected)
        self.assertEqual(got["undefined_population_draws"], empty)
        self.assertEqual(got["conditional_breach_diagnostic"]["B"]["undefined_draws"], 10_000)
        self.assertEqual(got["conditional_breach_diagnostic"]["B"]["interval_unknown_as_breach"]["status"], "UNDEFINED")
        self.assertEqual(got["conditional_breach_diagnostic"]["A"]["interval_unknown_not_breach"]["draw_count"], 10_000)
        self.assertGreater(got["conditional_breach_diagnostic"]["A"]["undefined_draws"], 0)   # some draws pick only the N date
        self.assertFalse(got["conditional_breach_diagnostic"]["used_for_verdict"])

    def test_conditional_interval_is_defined_when_every_draw_has_an_entry(self):
        a = rows("V03", "SUSKS", self.DAYS)
        out, sid = compare(ev.Comparison("SCMP3", "V03", "V02", "F", False), a, rows("V02", "SSSSS", self.DAYS), self.DAYS, GUARDS_OK)
        diag = _jsonable(out)["conditional_breach_diagnostic"]["A"]
        self.assertEqual((diag["undefined_draws"], diag["interval_unknown_not_breach"]["status"]), (0, "DEFINED"))
        lo, hi = (Fraction(x) for x in diag["interval_unknown_as_breach"]["interval"])
        self.assertLessEqual(Fraction(diag["interval_unknown_not_breach"]["interval"][0]), lo)
        self.assertLessEqual(lo, hi)

    def test_conditional_diagnostic_never_changes_a_verdict(self):
        a = rows("V03", "SSSSSUSSSSSSSKSSSSSS", DAYS20)
        b = rows("V11", "USUSUSUSUSUSUSUSUSUS", DAYS20)
        comparison = ev.Comparison("PCMP1", "V03", "V11", "I", True)
        normal, _ = compare(comparison, a, b, DAYS20, GUARDS_OK)
        with mock.patch.object(ev, "_conditional_draw_value", return_value=(None, None)):
            blank, _ = compare(comparison, a, b, DAYS20, GUARDS_OK)
        for key in ("verdict", "reason", "all_failures", "intervals", "point_estimates"):
            self.assertEqual(normal[key], blank[key], key)
        self.assertNotEqual(normal["conditional_breach_diagnostic"], blank["conditional_breach_diagnostic"])

    def test_population_report_covers_both_policies_in_the_comparison_population(self):
        a = rows("V03", "SUNKSUNKSU" * 2, DAYS20)
        b = rows("V01", "SSSSSSSSSN" * 2, DAYS20)
        mask = tuple(i % 2 == 0 for i in range(20))
        out, _ = compare(ev.Comparison("SCMP13-PCMP5-SUPPORTED_A", "V03", "V01", "F", False), a, b, DAYS20, GUARDS_OK,
                         population_id="SUPPORTED_A", mask=mask)
        report = _jsonable(out)["population_report"]
        self.assertEqual(report["date_count"], 10)
        self.assertEqual(report, {"date_count": 10, "A": verifier.population_policy(verifier_rows(a), mask),
                                  "B": verifier.population_policy(verifier_rows(b), mask)})
        self.assertEqual(report["A"]["conditional_breach_status"], "DEFINED")
        empty = _jsonable(compare(ev.Comparison("SCMP13-PCMP5-SUPPORTED_A", "V03", "V01", "F", False), a, b, DAYS20, GUARDS_OK,
                                  population_id="SUPPORTED_A", mask=tuple(False for _ in range(20)))[0])
        self.assertEqual(empty["population_report"]["A"], {"status": "EMPTY", "date_count": 0})
        self.assertEqual((empty["reason"], empty["undefined_population_draws"]), ("DEGENERATE", 10_000))


class A07LabelsAndFifthHorizon(unittest.TestCase):
    """A07: EXPLORATORY labels, sensitivity-only block-10 role, historical hindsight wording, UNTIL_1545 outside gates and labels."""

    def test_exploratory_verdict_label_and_tier_line(self):
        a, b = rows("V03", "S" * 20, DAYS20), rows("V11", "U" * 20, DAYS20)
        out, _ = compare(ev.Comparison("PCMP1", "V03", "V11", "I", True), a, b, DAYS20, GUARDS_S4, tier="EXPLORATORY")
        self.assertEqual(out["tier_label"], "EXPLORATORY - NOT CONFIRMED")
        self.assertEqual(out["verdict_label"], f"EXPLORATORY {out['verdict']}")
        sens, _ = compare(ev.Comparison("PCMP1", "V03", "V11", "I", True), a, b, DAYS20, GUARDS_S4, tier="EXPLORATORY",
                          population_id="FULL_BLOCK10_SENSITIVITY")
        self.assertEqual(sens["role"], ev.BLOCK10_ROLE)
        self.assertTrue(sens["verdict_label"].startswith("EXPLORATORY SENSITIVITY ONLY "))
        syn, _ = compare(ev.Comparison("PCMP1", "V03", "V11", "I", True), a, b, DAYS20, GUARDS_S4)
        self.assertEqual(syn["tier_label"], "SYNTHETIC - INVENTED DATA - NO SCIENTIFIC CLAIM")

    def test_until_1545_changes_nothing_that_reaches_a_gate_or_label(self):
        day_rows = D.value_rows("2099-02-02")
        A.validate_value_rows(day_rows, "2099-02-02", D.CONTRACT)
        gate, diag = A.split_day(day_rows, "2099-02-02")
        altered = copy.deepcopy(day_rows)
        for row in altered:
            cell = row["horizons"]["UNTIL_1545"]
            cell.update(observedMae=str(int(Fraction(cell["observedMae"])) + 999), mae=None, bp=None, timeToMae=None,
                        missing=[cell["end"]], valid=cell["expected"] - 1, state="PARTIAL")
        A.validate_value_rows(altered, "2099-02-02", D.CONTRACT)
        gate2, diag2 = A.split_day(altered, "2099-02-02")
        self.assertEqual(gate, gate2)
        self.assertNotEqual(diag, diag2)
        self.assertTrue(all(set(cells) == set(A.GATE_KEYS) for cells in gate.values()))

    def test_until_1545_reaches_only_the_diagnostic_section_of_the_evaluator(self):
        tree = ast.parse((IR / "src/python/iracs/seqdecision_engine.py").read_text(encoding="utf-8"))
        uses = [n for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == "until_1545_cells" and isinstance(n.ctx, ast.Load)]
        self.assertEqual(len(uses), 1)
        call = next(n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_until_1545_diagnostic")
        self.assertIn("until_1545_cells", [getattr(a, "id", None) for a in call.args])

    def test_historical_hindsight_and_guard_wording(self):
        from iracs import seqdecision_engine as eng
        self.assertNotIn("Synthetic", eng.HINDSIGHT_DESCRIPTION["EXPLORATORY"])
        self.assertIn("NON-EXECUTABLE", eng.HINDSIGHT_DESCRIPTION["EXPLORATORY"])
        provenance = {"sha256": "x"}
        self.assertEqual(eng._guard_evidence(GUARDS_S4, provenance)["projection"], provenance)
        self.assertNotIn("registered_sources", eng._guard_evidence(GUARDS_S4, provenance))


class A08GuardPrecedence(unittest.TestCase):
    """A08: GUARD retained among the failed checks; the first reason follows the registered order."""

    def test_pcmp1_keeps_guard_and_an_earlier_floor_takes_the_first_reason(self):
        b = rows("V11", "USUSUSUSUSUSUSUSUSUS", DAYS20)
        low = rows("V03", "SNNNNNNNNNNNNNNNNNNN", DAYS20)            # coverage below 0.15: INSUFFICIENT_SUPPORT precedes GUARD
        out, _ = compare(ev.Comparison("PCMP1", "V03", "V11", "I", True), low, b, DAYS20, GUARDS_S4, tier="EXPLORATORY")
        self.assertEqual(out["reason"], "INSUFFICIENT_SUPPORT")
        self.assertIn("GUARD", out["all_failures"])
        self.assertEqual(out["all_failures"][-1], "GUARD")

    def test_pcmp1_guard_is_the_first_reason_when_no_earlier_check_fails(self):
        a = rows("V03", "SSSSSSSSSSSSSSSSSSSS", DAYS20)
        b = rows("V11", "UUUUUUUUUUUUUUUUUUUN", DAYS20, clock="10:30")
        out, _ = compare(ev.Comparison("PCMP1", "V03", "V11", "I", True), a, b, DAYS20, GUARDS_S4, tier="EXPLORATORY")
        self.assertEqual((out["verdict"], out["reason"], out["all_failures"]), ("INCONCLUSIVE", "GUARD", ["GUARD"]))
        ok, _ = compare(ev.Comparison("PCMP1", "V03", "V11", "I", True), a, b, DAYS20, GUARDS_OK, tier="EXPLORATORY")
        self.assertNotIn("GUARD", ok["all_failures"])

    def test_unknown_share_precedes_guard(self):
        a = rows("V03", "SSSSSSSSSSKKKSSSSSSS", DAYS20)
        b = rows("V11", "UUUUUUUUUUUUUUUUUUUN", DAYS20, clock="10:30")
        out, _ = compare(ev.Comparison("PCMP1", "V03", "V11", "I", True), a, b, DAYS20, GUARDS_S4, tier="EXPLORATORY")
        self.assertEqual(out["all_failures"], ["UNKNOWN_OUTCOME_SENSITIVITY", "GUARD"])

    def test_scmp5_is_guard_limited_and_guard_precedes_degenerate(self):
        a = rows("V06", "SUSUSUSUSUSUSUSUSUSU", DAYS20)
        out, _ = compare(ev.Comparison("SCMP5", "V06", "V14", "I", False), a, rows("V14", "N" * 20, DAYS20), DAYS20, GUARDS_S4,
                         tier="EXPLORATORY")
        self.assertEqual((out["status"], out["reason"]), ("INCONCLUSIVE", "GUARD"))

    def test_guard_projection_requires_the_exact_owner_accepted_cells(self):
        trusted = {"_files": {"guard_projection": L.REPO_PATHS["guard_projection"]},
                   "guard_projection_sha256": L.PRODUCTION_PINS["guard_projection_sha256"]}
        statuses, provenance = L.authenticate_guard_projection(trusted)
        self.assertEqual({m: set(c.values()) for m, c in statuses.items()},
                         {"R0": {"ADEQUATE"}, "REF": {"ADEQUATE"}, "REF-ALL": {"NOT_RECORDED"}})
        self.assertEqual(set(statuses["REF"]), {f"{s}:H{h}" for s in ("PCS", "CCS") for h in (15, 30, 60, 120)})
        self.assertIn("six-clock", provenance["limitation"].lower())
        projection = json.loads((IR / L.REPO_PATHS["guard_projection"]).read_bytes())
        with tmpdir() as tmp:
            for mutate in (lambda p: p["models"]["REF"]["cells"].update(PCS_H15="UNRESOLVED"),
                           lambda p: p["models"]["R0"]["cells"].pop("CCS_H120"),
                           lambda p: p["models"].pop("REF-ALL")):
                bad = copy.deepcopy(projection)
                mutate(bad)
                path = Path(tmp) / "projection.json"
                path.write_bytes(canonical(bad))
                import hashlib
                with self.assertRaises(L.IntegrityFailure):
                    L.authenticate_guard_projection({"_files": {"guard_projection": str(path)},
                                                     "guard_projection_sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
            with self.assertRaises(L.IntegrityFailure):  # an unpinned projection is refused even if well formed
                L.authenticate_guard_projection({"_files": {"guard_projection": L.REPO_PATHS["guard_projection"]},
                                                 "guard_projection_sha256": "0" * 64})


class A04AdapterIntegrity(unittest.TestCase):
    """A04: producer contract, provenance, grid and COMPLETE consistency are integrity failures, not UNKNOWN."""

    DAY = "2099-03-03"

    def setUp(self):
        self.rows = D.value_rows(self.DAY)
        A.validate_value_rows(self.rows, self.DAY, D.CONTRACT)

    def refuse(self, mutate):
        bad = copy.deepcopy(self.rows)
        mutate(bad)
        with self.assertRaises(A.OutcomeContractError):
            A.validate_value_rows(bad, self.DAY, D.CONTRACT)

    def complete_cell(self, rows):
        return next(r["horizons"]["H15"] for r in rows if r["horizons"]["H15"]["state"] == "COMPLETE")

    def test_malformed_complete_cell_with_unequal_observed_and_exact_mae_is_refused(self):
        self.refuse(lambda r: self.complete_cell(r).update(observedMae="0.01"))
        with self.assertRaises(A.OutcomeContractError):
            A.cell_for_classifier({"state": "COMPLETE", "mae": "4", "observedMae": "3"})   # the audit probe's label-flipping cell

    def test_producer_schema_contract_provenance_and_grid_are_enforced(self):
        self.refuse(lambda r: r[0].update(contract="IRACS-DATA-0.1"))
        self.refuse(lambda r: r[0].update(schema="X"))
        self.refuse(lambda r: r[0].update(joint="0" * 64))
        self.refuse(lambda r: r[1].update(anchor="1.5"))             # twin anchor differs
        self.refuse(lambda r: r.pop(7))                              # a missing grid row
        self.refuse(lambda r: r.insert(0, r.pop(1)))                 # producer side order
        self.refuse(lambda r: r[0]["horizons"].pop("UNTIL_1545"))    # full horizon set required
        self.refuse(lambda r: r[0].update(extra=1))
        self.refuse(lambda r: r[0]["horizons"]["H30"].update(expected=99))
        self.refuse(lambda r: r[0]["horizons"]["H30"].update(end=1))
        self.refuse(lambda r: r[0]["horizons"]["H60"].update(observedMae="0"))   # nonmonotone observed MAE
        self.refuse(lambda r: self.complete_cell(r).update(bp="1.0"))
        self.refuse(lambda r: self.complete_cell(r).update(observedMae="1e2", mae="1e2"))
        self.refuse(lambda r: r[0]["horizons"]["H15"].update(state="UNKNOWN"))

    def test_partial_without_breach_is_a_legitimate_unknown_and_partial_breach_is_unsafe(self):
        partial = {"state": "PARTIAL", "observedMae": "1", "mae": None}
        complete = {"state": "COMPLETE", "observedMae": "1", "mae": "1"}
        horizons = {h: A.cell_for_classifier(complete) for h in A.GATE_KEYS}
        self.assertEqual(ev.classify_outcome("20", horizons), "SAFE")
        horizons["H120"] = A.cell_for_classifier(partial)
        self.assertEqual(ev.classify_outcome("20", horizons), "UNKNOWN")
        horizons["H120"] = A.cell_for_classifier({"state": "PARTIAL", "observedMae": "25", "mae": None})
        self.assertEqual(ev.classify_outcome("20", horizons), "UNSAFE")


class A04Containment(unittest.TestCase):
    def test_traversal_absolute_backslash_and_malformed_paths_are_refused_without_opening(self):
        with tmpdir() as tmp:
            root = Path(tmp)
            (root / "a").mkdir()
            (root / "a" / "f.jsonl").write_bytes(b"x")
            self.assertEqual(L._contained(root, "a/f.jsonl")[1].st_size, 1)
            for rel in ("../a/f.jsonl", "/a/f.jsonl", "a\\f.jsonl", "C:/a", "a//f.jsonl", "a/./f.jsonl", "", "a/f.jsonl/.."):
                with self.assertRaises(L.IntegrityFailure, msg=rel):
                    L._contained(root, rel)

    def test_symbolic_links_are_refused(self):
        with tmpdir() as tmp:
            root = Path(tmp)
            (root / "real").write_bytes(b"x")
            try:
                os.symlink(root / "real", root / "link")
            except (OSError, NotImplementedError):
                self.skipTest("symbolic links need a privilege on this host")
            with self.assertRaises(L.IntegrityFailure):
                L._contained(root, "link")


class DecoyCase(unittest.TestCase):
    """Fresh decoy root per test (about seven seconds) so file mutations never leak between tests."""

    def setUp(self):
        self._tmp = tmpdir()
        self.decoy = D.DecoyRoot(Path(self._tmp.name) / "decoy")
        self.reads = L.value_reads()

    def tearDown(self):
        D.make_writable(Path(self._tmp.name))
        self._tmp.cleanup()

    def assertRefusedWithoutValueReads(self, receipt, run_id="S4-RUN-001", mode="DECOY", exc=(ReceiptError, L.LaunchError)):
        with self.assertRaises(exc) as caught:
            L.launch(mode, receipt, run_id, self.decoy.roots)
        self.assertEqual(L.value_reads(), self.reads, "a value file was read")
        self.assertFalse((self.decoy.roots.runs / run_id).exists(), "a completed run directory exists")
        if self.decoy.roots.runs.exists():                      # authenticate first, mutate later: a refusal leaves no trace and spends no run id
            self.assertEqual(L._reservation_conflicts(self.decoy.roots.runs, run_id), [], "a refused launch reserved or failed the run id")
        return caught.exception


class A01A03ReceiptAndTrust(DecoyCase):
    """A01/A03: one authenticated launcher; trusted expectations independent of the receipt; refusal before any value read."""

    def test_every_binding_mismatch_is_refused_before_any_value_read(self):
        for i, (key, bad) in enumerate((("stream_registry_hash", "1" * 64), ("traceability_matrix_sha256", "2" * 64), ("implementation_commit", "0" * 40),
                         ("calendar_hash", "3" * 64), ("guard_projection_sha256", "4" * 64), ("census_decision_seal_sha256", "5" * 64),
                         ("config_sha256", "6" * 64), ("verifier_sha256", "7" * 64), ("scoring_manifest_sha256", "8" * 64))):
            run_id = f"S4-RUN-{100 + i:03d}"
            receipt = self.decoy.receipt(run_id, **{key: bad})
            err = self.assertRefusedWithoutValueReads(receipt, run_id)
            self.assertIsInstance(err, ReceiptError, key)
            self.assertFalse((self.decoy.roots.runs / f"{run_id}.FAILED").exists())    # refused before any output exists

    def test_receipt_structure_class_identity_authorization_and_run_id_are_enforced(self):
        good = self.decoy.receipt("S4-RUN-002")
        cases = {
            "class": dict(good, **{"class": L.RECEIPT_CLASS["PRODUCTION"]}),
            "identity": dict(good, status="AUTHORIZED", receipt_identity_sha256="0" * 64),
            "status": self.decoy.receipt("S4-RUN-002", status="DRAFT_UNAUTHORIZED"),
            "authorization": self.decoy.receipt("S4-RUN-002", authorization={"authorized": True}),
            "run_id": self.decoy.receipt("S4-RUN-003"),
            "grants": self.decoy.receipt("S4-RUN-002", grants=["ALL"]),
            "field_scope": self.decoy.receipt("S4-RUN-002", field_scope={**L.FIELD_SCOPE, "gate_horizons": [*L.FIELD_SCOPE["gate_horizons"], "UNTIL_1545"]}),
        }
        trusted = L.derive_trusted("DECOY", self.decoy.roots)
        for name, receipt in cases.items():
            with self.assertRaises(ReceiptError, msg=name):
                L.authenticate_receipt("DECOY", receipt, trusted, "S4-RUN-002")
        L.authenticate_receipt("DECOY", good, trusted, "S4-RUN-002")

    def test_production_mode_refuses_every_receipt_and_reads_nothing(self):
        decoy_receipt = self.decoy.receipt("S4-RUN-004")
        production_looking = dict(decoy_receipt, **{"class": L.RECEIPT_CLASS["PRODUCTION"]})
        production_looking["receipt_identity_sha256"] = receipt_identity(production_looking)
        draft = json.loads((IR / "research/IR011-S4-readiness/final/draft-scoring-receipt-v5-unauthorized.json").read_bytes())
        roots = L.Roots(run006=self.decoy.roots.run006, values=self.decoy.roots.values, runs=self.decoy.roots.runs)
        with mock.patch.object(L, "implementation_identity", return_value=L._git("rev-parse", "HEAD")):       # a development tree is dirty
            trusted = L.derive_trusted("PRODUCTION", roots, evidence="report", measure=False)    # expectations only; never launches
        for i, receipt in enumerate((decoy_receipt, production_looking, draft, {})):
            run_id = f"S4-RUN-0{50 + i}"
            with self.assertRaises(ReceiptError):                  # the receipt gate itself refuses every one
                L.authenticate_receipt("PRODUCTION", receipt, trusted, run_id)
            with self.assertRaises((ReceiptError, L.LaunchError)):  # and the launcher takes no caller roots, verifier or confinement option
                L.launch("PRODUCTION", receipt, run_id, roots)
            self.assertEqual(L.value_reads(), self.reads)
        with self.assertRaises(L.LaunchError):
            L.launch("PRODUCTION", draft, "S4-RUN-060", None, verify=lambda *a: {})
        with self.assertRaises(L.LaunchError):
            L.launch("PRODUCTION", draft, "S4-RUN-061", None, confinement="NONE")
        self.assertTrue(L.SCORING_EXECUTION_ENABLED)      # activation change 001: enabled in code, still refusing every receipt above (no owner record)

    def test_trusted_expectations_do_not_come_from_the_receipt(self):
        trusted = L.derive_trusted("DECOY", self.decoy.roots)
        forged = self.decoy.receipt("S4-RUN-005", stream_registry_hash="9" * 64)
        self.assertNotEqual(L.derive_trusted("DECOY", self.decoy.roots)["stream_registry_hash"], forged["bindings"]["stream_registry_hash"])
        self.assertEqual(trusted["stream_registry_hash"], self.decoy.spec["pins"]["stream_registry_hash"])
        # a decoy registry that is not the recomputation of the registered streams is refused even when pinned
        registry = json.loads((self.decoy.base / "registry.json").read_bytes())
        first = sorted(registry["streams"])[0]
        registry["streams"][first] = "f" * 64
        self.decoy.write("registry.json", canonical(registry))
        import hashlib
        self.decoy.spec["pins"]["stream_registry_hash"] = hashlib.sha256(canonical(registry)).hexdigest()
        self.decoy.refresh_pins()
        with self.assertRaises(L.LaunchError):
            L.derive_trusted("DECOY", self.decoy.roots)

    def test_decoy_mode_refuses_production_identities_and_roots_outside_the_decoy(self):
        self.decoy.spec["pins"]["calendar_hash"] = L.PRODUCTION_PINS["calendar_hash"]
        self.decoy.refresh_pins()
        with self.assertRaises(L.LaunchError):
            L.derive_trusted("DECOY", self.decoy.roots)
        with tmpdir() as other:
            roots = L.Roots(run006=Path(other), values=self.decoy.roots.values, runs=self.decoy.roots.runs, decoy=self.decoy.base)
            with self.assertRaises(L.LaunchError):
                L.derive_trusted("DECOY", roots)

    def test_the_evaluator_refuses_historical_labels_without_a_minted_production_context(self):
        forged = L.LaunchContext("PRODUCTION", "S4-RUN-001", "a" * 64, "b" * 64, "c" * 64)
        for ctx in (None, forged, L._mint("DECOY", "S4-RUN-001", "a" * 64, {"x": 1})):
            with self.assertRaises(ReceiptError):
                run_evaluation((), {}, {}, {}, "", {}, {}, preflight={}, tier="EXPLORATORY", schema="", data_tier="", historical=True,
                               launch_context=ctx)
        from iracs import s4_runner
        self.assertFalse(any(hasattr(s4_runner, n) for n in ("Authority", "execute_authorized", "run_scoring", "publish_result")))


class A03A04DecisionAndValueAuthentication(DecoyCase):
    """A03/A04: authenticated decision inputs, decision equality gate, manifest equality, lengths, hashes and grid before scoring."""

    def relaunch(self, run_id="S4-RUN-010"):
        return self.assertRefusedWithoutValueReads(self.decoy.receipt(run_id), run_id)

    def test_dry_launch_stops_before_the_first_value_read(self):
        report = L.dry_launch("DECOY", self.decoy.receipt("S4-RUN-011"), "S4-RUN-011", self.decoy.roots)
        self.assertEqual((report["value_files_read"], report["stopped"], report["receipt"]), (0, "BEFORE_THE_FIRST_VALUE_READ", "ACCEPTED"))
        self.assertTrue(report["decision_inputs"]["evaluator_decision_phase_equals_the_authenticated_seal"])
        self.assertEqual(L.value_reads(), self.reads)

    def test_a_changed_worker_file_is_refused(self):
        path = next((self.decoy.roots.run006 / "workers").glob("worker-*/day-*.json"))
        path.write_bytes(path.read_bytes().replace(b'"day"', b'"day" ', 1))
        self.relaunch()

    def test_sealed_decision_divergence_is_refused_by_the_equality_gate(self):
        seal_path = self.decoy.roots.run006 / "decision-seal.json"
        seal = json.loads(seal_path.read_bytes())
        record = next(r for r in seal["records"] if r["action"] == "NO_TRADE")
        record["action"] = "ENTER"
        seal_path.write_bytes(json.dumps(seal).encode())
        result_path = self.decoy.roots.run006 / "census-result.json"
        result = json.loads(result_path.read_bytes())
        import hashlib
        result["decision_seal_sha256"] = hashlib.sha256(seal_path.read_bytes()).hexdigest()
        result_path.write_bytes(json.dumps(result).encode())
        self.decoy.write_run_inventory()
        self.decoy.spec["pins"].update(census_decision_seal_sha256=result["decision_seal_sha256"],
                                       run006_inventory_sha256=hashlib.sha256((self.decoy.roots.run006 / "inventory.sha256").read_bytes()).hexdigest())
        self.decoy.refresh_pins()
        err = self.relaunch()
        self.assertEqual(err.stage, "decision_gate")

    def test_missing_and_resized_value_files_are_refused_before_reading(self):
        entry = json.loads((self.decoy.base / "scoring-manifest.json").read_bytes())["outcome_inputs"]["files"][3]
        path = self.decoy.roots.values / entry["path"]
        path.write_bytes(path.read_bytes() + b"\n")
        self.assertEqual(self.relaunch("S4-RUN-012").stage, "length")
        path.unlink()
        self.assertEqual(self.relaunch("S4-RUN-013").stage, "containment")

    def test_a_manifest_that_differs_from_the_sealed_inventory_is_refused(self):
        manifest = json.loads((self.decoy.base / "scoring-manifest.json").read_bytes())
        manifest["outcome_inputs"]["files"][0]["path"] = "../escape/records.jsonl"
        self.decoy.write("scoring-manifest.json", canonical(manifest))
        receipt = self.decoy.receipt("S4-RUN-014")     # the receipt binds the changed manifest; the inventory still refuses it
        err = self.assertRefusedWithoutValueReads(receipt, "S4-RUN-014")
        self.assertEqual(err.stage, "manifest")

    def test_a_changed_value_file_of_the_same_length_fails_its_hash_and_is_never_parsed(self):
        entry = json.loads((self.decoy.base / "scoring-manifest.json").read_bytes())["outcome_inputs"]["files"][5]
        path = self.decoy.roots.values / entry["path"]
        data = bytearray(path.read_bytes())
        data[-3] = ord("7") if data[-3] != ord("7") else ord("8")
        path.write_bytes(bytes(data))
        with mock.patch.object(L, "validate_value_rows") as parsed:
            with self.assertRaises(L.IntegrityFailure) as caught:
                L.launch("DECOY", self.decoy.receipt("S4-RUN-015"), "S4-RUN-015", self.decoy.roots)
        self.assertEqual(caught.exception.stage, "hash")
        self.assertEqual(parsed.call_count, 5)                     # files 0-4 validated, file 5 refused before parsing
        self.assertFalse((self.decoy.roots.runs / "S4-RUN-015").exists())

    def test_a_malformed_complete_cell_in_an_authenticated_file_stops_the_run_as_an_integrity_failure(self):
        census = json.loads((self.decoy.base / "census-manifest.json").read_bytes())
        rel = sorted(census["inventory"]["values"])[0]
        rows = [json.loads(line) for line in (self.decoy.roots.values / rel).read_text().splitlines()]
        cell = next(r["horizons"]["H15"] for r in rows if r["horizons"]["H15"]["state"] == "COMPLETE")
        cell["observedMae"] = "0.01" if cell["mae"] != "0.01" else "0.02"
        data = D.jsonl(rows)
        (self.decoy.roots.values / rel).write_bytes(data)
        import hashlib
        census["inventory"]["values"][rel].update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        self.decoy.write("census-manifest.json", canonical(census))
        inventory = L.value_inventory(census, self.decoy.calendar)
        self.decoy.write("scoring-manifest.json", canonical({"outcome_inputs": {"files": inventory}, "status": "DECOY"}))
        self.decoy.spec["pins"]["value_inventory_sha256"] = hashlib.sha256(canonical(inventory)).hexdigest()
        self.decoy.refresh_pins()
        with self.assertRaises(L.IntegrityFailure) as caught:
            L.launch("DECOY", self.decoy.receipt("S4-RUN-016"), "S4-RUN-016", self.decoy.roots)
        self.assertEqual(caught.exception.stage, "values")
        failure = json.loads((self.decoy.roots.runs / "S4-RUN-016.FAILED" / "FAILURE.json").read_bytes())
        self.assertFalse(failure["completed"])
        self.assertFalse((self.decoy.roots.runs / "S4-RUN-016").exists())


class A06PublicationAndVerification(DecoyCase):
    """A06: one run per id, private staging, separate-process pinned verification, completion seal only after PASS."""

    def setUp(self):
        super().setUp()
        self.trusted = L._load_context_and_trusted("DECOY", self.decoy.roots)
        self.receipt = self.decoy.receipt("S4-RUN-020")
        self.ctx = L._mint("DECOY", "S4-RUN-020", self.receipt["receipt_identity_sha256"], self.trusted)
        result = {"run_id": "S4-RUN-020", "launch_mode": "DECOY", "schema": L.RESULT_SCHEMA, "data_tier": L.DATA_TIER["DECOY"],
                  "scoring_receipt_identity_sha256": self.receipt["receipt_identity_sha256"], "receipt_bindings": self.receipt["bindings"],
                  "sealed_decision_reuse": {"decisions_equal_sealed": True, "records": self.trusted["decision_record_count"],
                                            "dates": len(self.trusted["_calendar"])}, "invented": True}
        self.files = {"result.json": canonical(result), "verifier-outcomes.json": b'{"invented":true}\n',
                      "verifier-inputs.json": b'{"invented":true}\n', "receipt.json": canonical(self.receipt)}
        L.reserve_run(self.decoy.roots.runs, "S4-RUN-020")

    def stub(self, status="PASS", sha=None, exit_code=0, limitations=None, crash=False):
        def verify(staging, mode, trusted, roots):
            if crash:
                raise RuntimeError("verifier process interrupted")
            digest = sha or L._sha((staging / "result.json").read_bytes())
            return {"exit_code": exit_code, "report": {"status": status, "result_sha256": digest,
                                                       "checks_performed": {c: 1 for c in L.REQUIRED_VERIFIER_CHECKS},
                                                       "checks_not_performed": L.STANDING_VERIFIER_LIMITATIONS if limitations is None else limitations}}
        return verify

    def assertFailedWithoutSeal(self, verify):
        with self.assertRaises(L.LaunchError):
            L.publish_and_verify(self.ctx, self.decoy.roots, self.trusted, self.receipt, self.files, verify)
        failed = self.decoy.roots.runs / "S4-RUN-020.FAILED"
        self.assertTrue((failed / "FAILURE.json").is_file())
        self.assertTrue((failed / "result.json").is_file())        # failure evidence preserved
        self.assertFalse((failed / "COMPLETION-SEAL.json").exists())
        self.assertFalse((self.decoy.roots.runs / "S4-RUN-020").exists())

    def test_verifier_rejection_keeps_evidence_without_a_completion_seal(self):
        self.assertFailedWithoutSeal(self.stub(status="FAIL", exit_code=1))

    def test_result_identity_mismatch_is_a_failure(self):
        self.assertFailedWithoutSeal(self.stub(sha="0" * 64))

    def test_a_verification_with_an_omitted_check_is_a_failure(self):
        self.assertFailedWithoutSeal(self.stub(limitations=[*L.STANDING_VERIFIER_LIMITATIONS, "bootstrap comparisons skipped by request"]))

    def test_an_interrupted_verifier_is_a_failure(self):
        self.assertFailedWithoutSeal(self.stub(crash=True))

    def test_pass_publishes_an_authenticated_completion_seal(self):
        out = L.publish_and_verify(self.ctx, self.decoy.roots, self.trusted, self.receipt, self.files, self.stub())
        seal = L.verify_completed_run(Path(out["run_dir"]), trusted=self.trusted, run_id="S4-RUN-020", mode="DECOY",
                                      expected_seal_sha256=out["completion"]["seal_identity_sha256"])
        self.assertEqual(seal["result_sha256"], L._sha(self.files["result.json"]))
        self.assertFalse(any(p.name.startswith(".staging") for p in self.decoy.roots.runs.iterdir()))
        D.make_writable(Path(out["run_dir"]))
        (Path(out["run_dir"]) / "result.json").write_bytes(b'{"invented":false}\n')
        with self.assertRaises(L.IntegrityFailure):
            L.verify_completed_run(Path(out["run_dir"]), trusted=self.trusted, run_id="S4-RUN-020", mode="DECOY",
                                   expected_seal_sha256=out["completion"]["seal_identity_sha256"])

    def test_run_id_collisions_and_interrupted_staging_are_refused(self):
        with self.assertRaises(L.LaunchError):
            L.reserve_run(self.decoy.roots.runs, "S4-RUN-020")                       # reserved
        (self.decoy.roots.runs / ".staging-S4-RUN-021").mkdir()                       # a crash left private staging behind
        with self.assertRaises(L.LaunchError):
            L.reserve_run(self.decoy.roots.runs, "S4-RUN-021")
        (self.decoy.roots.runs / "S4-RUN-022.FAILED").mkdir()
        with self.assertRaises(L.LaunchError):
            L.reserve_run(self.decoy.roots.runs, "S4-RUN-022")
        with self.assertRaises(L.LaunchError):
            L.reserve_run(self.decoy.roots.runs, "RUN-1")


class EndToEndDecoyLaunch(unittest.TestCase):
    """The complete production launcher path on decoy roots, with the real separate-process pinned verifier (about 100 seconds)."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tmpdir()
        cls.decoy = D.DecoyRoot(Path(cls._tmp.name) / "decoy")
        cls.reads = L.value_reads()
        cls.out = L.launch("DECOY", cls.decoy.receipt("S4-RUN-001"), "S4-RUN-001", cls.decoy.roots)
        cls.run_dir = Path(cls.out["run_dir"])
        cls.result = json.loads((cls.run_dir / "result.json").read_bytes())

    @classmethod
    def tearDownClass(cls):
        D.make_writable(Path(cls._tmp.name))
        cls._tmp.cleanup()

    def test_published_run_is_sealed_after_a_full_separate_process_pass(self):
        trusted = L._load_context_and_trusted("DECOY", self.decoy.roots)
        seal = L.verify_completed_run(self.run_dir, trusted=trusted, run_id="S4-RUN-001", mode="DECOY",
                                      expected_seal_sha256=self.out["completion"]["seal_identity_sha256"])
        report = json.loads((self.run_dir / "verification-report.json").read_bytes())
        self.assertEqual((report["exit_code"], report["report"]["status"]), (0, "PASS"))
        self.assertEqual(report["report"]["checks_not_performed"], L.STANDING_VERIFIER_LIMITATIONS)
        performed = report["report"]["checks_performed"]
        for check in ("production_bindings_recomputed", "sealed_census_decisions_compared", "conditional_diagnostics_recomputed",
                      "until_1545_variants_recomputed", "hindsight_variants_recomputed", "receipt_stream_ids_checked",
                      "bootstrap_comparisons_recomputed", "bootstrap_draws_recomputed", "comparison_inventory_checked", "stream_ids_recomputed"):
            self.assertGreater(performed.get(check, 0), 0, check)
        self.assertEqual(seal["result_sha256"], report["report"]["result_sha256"])

    def test_decoy_values_were_read_exactly_once_each(self):
        self.assertEqual(L.value_reads() - self.reads, len(self.decoy.calendar))

    def test_decoy_result_is_labelled_exploratory_and_never_historical(self):
        r = self.result
        self.assertEqual((r["data_tier"], r["historical_access"], r["tier_label"]),
                         ("DECOY_INVENTED_NOT_HISTORICAL", False, "EXPLORATORY - NOT CONFIRMED"))
        self.assertTrue(all(c["verdict_label"].startswith("EXPLORATORY ") for c in r["primary_comparisons"].values()))
        self.assertTrue(all(c["role"] == ev.BLOCK10_ROLE for c in r["primary_block10_sensitivity"].values()))
        self.assertEqual(r["guard_evidence"]["projection"]["sha256"], L.PRODUCTION_PINS["guard_projection_sha256"])
        self.assertEqual(r["until_1545_diagnostic"]["status"], "REPORTED")
        outcomes = {x["outcome"] for v in r["date_results"].values() for x in v}
        self.assertTrue({"SAFE", "UNSAFE"} <= outcomes)
        pcmp1 = r["primary_comparisons"]["PCMP1"]
        self.assertIn("GUARD", pcmp1["all_failures"])

    def test_every_comparison_carries_the_population_report_and_conditional_diagnostic(self):
        for group in ("primary_comparisons", "primary_block10_sensitivity", "secondary_comparisons"):
            for cid, c in self.result[group].items():
                if c.get("status") == "NOT_EVALUABLE":
                    continue
                self.assertIn("population_report", c, cid)
                self.assertFalse(c["conditional_breach_diagnostic"]["used_for_verdict"], cid)

    def test_the_same_run_id_cannot_be_launched_again(self):
        with self.assertRaises(L.LaunchError):
            L.launch("DECOY", self.decoy.receipt("S4-RUN-001"), "S4-RUN-001", self.decoy.roots)

    def test_the_independent_verifier_rejects_a_tampered_published_result(self):
        result = copy.deepcopy(self.result)
        result["secondary_comparisons"]["SCMP3"]["conditional_breach_diagnostic"]["A"]["undefined_draws"] += 1
        kwargs = dict(outcomes=json.loads((self.run_dir / "verifier-outcomes.json").read_bytes()),
                      inputs=json.loads((self.run_dir / "verifier-inputs.json").read_bytes()),
                      receipt=json.loads((self.run_dir / "receipt.json").read_bytes()), root=ROOT, profile="DECOY",
                      registry=json.loads((self.decoy.base / "registry.json").read_bytes()),
                      projection_bytes=(IR / L.REPO_PATHS["guard_projection"]).read_bytes(),
                      sealed_decisions_bytes=(self.decoy.roots.run006 / "decision-seal.json").read_bytes())
        with self.assertRaises(verifier.VerificationError):
            verifier.verify_object(result, **kwargs)
        limited = dict(kwargs, registry=None)
        with self.assertRaises(verifier.VerificationError):
            verifier.verify_object(copy.deepcopy(self.result), **limited)
        with self.assertRaises(verifier.VerificationError):
            verifier.verify_object(copy.deepcopy(self.result), **dict(kwargs, profile="EXPLORATORY"))


if __name__ == "__main__":
    unittest.main()
