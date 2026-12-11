"""Repair 002-B end-to-end, corruption and reporting tests.

Fixture artifacts (all invented) come from ``run_ir011_repair002b_fixture.py``. Set
``IR011_REPAIR002B_ARTIFACTS`` to a directory holding ``main/`` and ``small/`` outputs to reuse
them; otherwise each fixture is generated once per test process in a temporary directory.
The independent verifier (``verify_ir011_synthetic_result.py``) imports no ``iracs`` module and
is run as a separate process for the end-to-end checks.
"""

from __future__ import annotations

import copy
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PY = sys.executable

import verify_ir011_synthetic_result as verifier  # noqa: E402
from iracs.seqdecision_config import load_engine_config  # noqa: E402
from iracs.seqdecision_engine import _jsonable, make_synthetic_receipt, variant_supported  # noqa: E402
from iracs.seqdecision_evaluation import (  # noqa: E402
    DateResult, PRIMARY_COMPARISONS, evaluate_comparison, seal_decisions,
)
from iracs.seqdecision_resampler import stream_identity  # noqa: E402
from iracs.seqdecision_policy import VARIANTS, evaluate_variant  # noqa: E402
from iracs.seqdecision_protocol import load_and_validate_registration  # noqa: E402
import ir011_repair002b_fixtures as fixtures  # noqa: E402

_CACHE: dict[str, Path] = {}
_TMP: list[tempfile.TemporaryDirectory] = []


def artifacts(which: str) -> Path:
    if which in _CACHE:
        return _CACHE[which]
    base = os.environ.get("IR011_REPAIR002B_ARTIFACTS")
    if base and (Path(base) / which / "synthetic-result.json").exists():
        _CACHE[which] = Path(base) / which
        return _CACHE[which]
    tmp = tempfile.TemporaryDirectory()
    _TMP.append(tmp)
    out = Path(tmp.name) / which
    subprocess.run([PY, "-I", "-B", "-X", "utf8", str(HERE / "run_ir011_repair002b_fixture.py"), which, str(out)],
                   check=True, capture_output=True, text=True)
    _CACHE[which] = out
    return out


def load(which: str):
    folder = artifacts(which)
    read = lambda name: json.loads((folder / name).read_bytes().decode("utf-8"))  # noqa: E731
    return (read("synthetic-result.json"), read("verifier-outcomes.json"),
            read("verifier-inputs.json"), read("synthetic-s2-receipt.json"))


def run_verifier_process(which: str) -> dict:
    folder = artifacts(which)
    proc = subprocess.run(
        [PY, "-I", "-B", "-X", "utf8", str(HERE / "verify_ir011_synthetic_result.py"),
         str(folder / "synthetic-result.json"), "--outcomes", str(folder / "verifier-outcomes.json"),
         "--inputs", str(folder / "verifier-inputs.json"), "--receipt", str(folder / "synthetic-s2-receipt.json")],
        check=True, capture_output=True, text=True)
    return json.loads(proc.stdout)


def reseal(result: dict) -> None:
    """Recompute the decision seal after a record edit, as a forger would."""
    body = {"schema": "IRACS-SEQDECISION-0.1-DECISION-SEAL-1", "phase": "DECISIONS_ONLY",
            "calendar": result["calendar"], "protocol_core_hash": result["protocol_core_hash"],
            "registration_hash": result["registration_hash"], "records": result["decision_records"]}
    result["decision_seal_sha256"] = verifier.sha(verifier.canon(body))


class TestRepair002BCorruption(unittest.TestCase):
    """R1: every corruption below must be rejected by the independent verifier (small fixture)."""

    @classmethod
    def setUpClass(cls):
        cls.result, cls.outcomes, cls.inputs, cls.receipt = load("small")

    def fresh(self):
        return copy.deepcopy(self.result)

    def verify(self, result, *, bootstrap=False, only=None, receipt=True, inputs=True):
        return verifier.verify_object(
            result, outcomes=self.outcomes, inputs=self.inputs if inputs else None,
            receipt=self.receipt if receipt else None, skip_bootstrap=not bootstrap and only is None,
            only_comparisons=only)

    def rejected(self, result, pattern, **kwargs):
        with self.assertRaisesRegex(verifier.VerificationError, pattern):
            self.verify(result, **kwargs)

    # -- baseline -----------------------------------------------------------------------------
    def test_baseline_passes_without_bootstrap_and_with_one_comparison(self):
        summary = self.verify(self.fresh())
        self.assertEqual(summary["status"], "PASS")
        self.assertIn("bootstrap comparisons skipped by request", summary["checks_not_performed"])
        one = self.verify(self.fresh(), only={"PCMP1", "SCMP11-V03-PCS", "SCMP14-PCMP1-MONTH-03"})
        self.assertEqual(one["status"], "PASS")

    # -- decision seal and join (AF-01 counterexamples) -----------------------------------------
    def test_seal_corruption_without_resealing(self):
        bad = self.fresh()
        bad["decision_records"][0]["action"] = "CORRUPT"
        self.rejected(bad, "seal")

    def test_resealed_entry_isd_edit_is_caught_by_the_input_geometry_cross_check(self):
        bad = self.fresh()
        record = next(r for r in bad["decision_records"] if r["variant_id"] == "V03" and r["action"] == "ENTER")
        record["entry_isd"] = "123.5"
        reseal(bad)
        self.rejected(bad, "entry ISD does not match the input geometry|date result differs")

    def test_resealed_record_that_skips_the_only_admissible_clock_is_rejected(self):
        bad = self.fresh()
        record = next(r for r in bad["decision_records"] if r["family"] == "P2" and r["action"] == "ENTER"
                      ) if any("family" in r for r in bad["decision_records"]) else next(
            r for r in bad["decision_records"] if r["variant_id"] == "V03" and r["action"] == "ENTER")
        record["action"] = "NO_TRADE"
        record["clock"] = record["side"] = record["entry_isd"] = None
        reseal(bad)
        self.rejected(bad, "records|join")

    def test_resealed_variant_substitution_and_missing_record(self):
        bad = self.fresh()
        bad["decision_records"][3]["variant_id"] = "V25"
        reseal(bad)
        self.rejected(bad, "membership")
        bad = self.fresh()
        bad["decision_records"].pop()
        bad["decision_record_count"] -= 1
        reseal(bad)
        self.rejected(bad, "membership")

    def test_calendar_substitution_is_rejected(self):
        bad = self.fresh()
        bad["calendar"] = bad["calendar"][:-1]
        self.rejected(bad, "membership|inputs|calendar")
        bad = self.fresh()
        bad["calendar"] = list(reversed(bad["calendar"]))
        self.rejected(bad, "calendar")

    def test_date_result_outcome_label_substitution_is_rejected(self):
        bad = self.fresh()
        row = next(r for r in bad["date_results"]["V03"] if r["outcome"] == "SAFE")
        row["outcome"] = "UNSAFE"
        self.rejected(bad, "join")
        bad = self.fresh()
        row = next(r for r in bad["date_results"]["V03"] if r["decision"][0] == "NO_TRADE")
        row["outcome"] = "SAFE"
        self.rejected(bad, "join")

    def test_outcome_export_substitution_is_caught_by_independent_classification(self):
        outcomes = copy.deepcopy(self.outcomes)
        self.assertTrue(outcomes["records"])
        for record in outcomes["records"]:
            for value in record["horizons"].values():
                if value.get("observedMae") is not None:
                    value["observedMae"] = "9999"
        with self.assertRaisesRegex(verifier.VerificationError, "join"):
            verifier.verify_object(self.fresh(), outcomes=outcomes, inputs=self.inputs, receipt=self.receipt,
                                   skip_bootstrap=True)

    # -- identity, guards, support ----------------------------------------------------------------
    def test_core_registration_schema_and_scope_corruption(self):
        for field, value, pattern in (
                ("protocol_core_hash", "0" * 64, "identity"), ("registration_hash", "1" * 64, "identity"),
                ("schema", "IRACS-SEQDECISION-0.1-RESULT-1", "identity"), ("data_tier", "RESEARCH", "identity"),
                ("historical_access", True, "identity"), ("historical_scoring", True, "identity")):
            bad = self.fresh()
            bad[field] = value
            self.rejected(bad, pattern)

    def test_guard_status_upgrade_is_rejected(self):
        bad = self.fresh()
        for key in bad["guard_statuses"]["REF"]:
            bad["guard_statuses"]["REF"][key] = "ADEQUATE"
        self.rejected(bad, "guard")

    def test_support_flag_and_mask_substitution(self):
        bad = self.fresh()
        record = next(r for r in bad["decision_records"] if r["variant_id"] == "V11")
        record["supported"] = not record["supported"]
        reseal(bad)
        self.rejected(bad, "support")
        bad = self.fresh()
        flags = bad["support_population_flags"]
        name = next(iter(flags))
        inner = flags[name]
        if isinstance(inner, dict):
            key = next(iter(inner))
            inner[key] = [not x for x in inner[key]] if isinstance(inner[key], list) else inner[key]
        else:
            flags[name] = [not x for x in inner]
        self.rejected(bad, "support")

    # -- comparison inventory and identities --------------------------------------------------------
    def test_variable_monthly_inventory_and_registered_inventory_substitution(self):
        bad = self.fresh()
        bad["secondary_comparisons"].pop("SCMP14-PCMP2-MONTH-03")
        self.rejected(bad, "inventory", bootstrap=True)
        bad = self.fresh()
        bad["secondary_comparisons"]["SCMP14-PCMP1-MONTH-05"] = copy.deepcopy(
            bad["secondary_comparisons"]["SCMP14-PCMP1-MONTH-03"])
        self.rejected(bad, "inventory", bootstrap=True)
        bad = self.fresh()
        bad["secondary_comparisons"].pop("SCMP2")
        self.rejected(bad, "inventory", bootstrap=True)
        bad = self.fresh()
        bad["primary_comparisons"].pop("PCMP3")
        self.rejected(bad, "inventory", bootstrap=True)

    def test_registered_comparison_identity_override_is_rejected(self):
        for field, value in (("A", "V07"), ("B", "V07"), ("type", "I" if self.result["primary_comparisons"]["PCMP5"]["type"] == "F" else "F"),
                             ("population_id", "COMMON_SUPPORT"), ("label", "SECONDARY")):
            bad = self.fresh()
            bad["primary_comparisons"]["PCMP5"][field] = value
            with self.assertRaises(verifier.VerificationError):
                self.verify(bad, only={"PCMP5"})

    def test_stream_identity_and_source_stream_substitution(self):
        bad = self.fresh()
        bad["primary_comparisons"]["PCMP1"]["stream_id"] = "0" * 64
        self.rejected(bad, "stream", only={"PCMP1"})
        bad = self.fresh()
        # side-restricted V03 run claiming PCMP5's draws is registered; claiming SCMP2's is a source swap
        bad["secondary_comparisons"]["SCMP11-V03-PCS"]["index_sequence_source_stream_id"] = \
            self.result["secondary_comparisons"]["SCMP2"]["stream_id"]
        self.rejected(bad, "stream", only={"SCMP11-V03-PCS"})
        bad = self.fresh()
        bad["secondary_comparisons"]["SCMP11-V06-PCS"]["index_sequence_sha256"] = \
            self.result["secondary_comparisons"]["SCMP11-V03-PCS"]["index_sequence_sha256"]
        self.rejected(bad, "indices", only={"SCMP11-V06-PCS"})
        receipt = copy.deepcopy(self.receipt)
        key = next(iter(receipt["stream_registry"]))
        receipt["stream_registry"][key] = "f" * 64
        with self.assertRaisesRegex(verifier.VerificationError, "stream"):
            verifier.verify_object(self.fresh(), outcomes=self.outcomes, inputs=self.inputs, receipt=receipt,
                                   only_comparisons={key.split("|")[0]})

    def test_side_restricted_row_substitution(self):
        bad = self.fresh()
        rows = bad["side_restricted_date_results"]["V03:PCS"]["V03"]
        entered = next(r for r in rows if r["decision"][0] == "ENTER" and r["decision"][2] == "PCS")
        entered["decision"][2] = "CCS"
        self.rejected(bad, "join", only={"SCMP11-V03-PCS"})

    # -- point estimates, intervals, ranks, verdicts, floors -----------------------------------------------
    def test_point_interval_draw_rank_verdict_and_floor_corruption(self):
        defined = next((cid, name) for cid, value in self.result["secondary_comparisons"].items()
                       for name, iv in value["intervals"].items()
                       if iv.get("interval") and iv["interval"][0] != iv["interval"][1])
        cases = []
        bad = self.fresh()
        bad["primary_comparisons"]["PCMP1"]["point_estimates"]["dSEY_adverse"] = "9/9"
        cases.append((bad, "point", "PCMP1"))
        bad = self.fresh()
        interval = bad["secondary_comparisons"][defined[0]]["intervals"][defined[1]]["interval"]
        interval[0] = interval[1]
        cases.append((bad, "interval", defined[0]))
        bad = self.fresh()
        bad["secondary_comparisons"]["SCMP2"]["draw_count"] = 9999
        cases.append((bad, "comparison|interval", "SCMP2"))
        bad = self.fresh()
        bad["primary_comparisons"]["PCMP1"]["verdict"] = "PASS"
        cases.append((bad, "verdict", "PCMP1"))
        bad = self.fresh()
        bad["primary_comparisons"]["PCMP1"]["all_failures"] = []
        cases.append((bad, "floors", "PCMP1"))
        bad = self.fresh()
        bad["primary_comparisons"]["PCMP1"]["decision_discordant_dates"] += 1
        cases.append((bad, "floors", "PCMP1"))
        bad = self.fresh()
        bad["primary_comparisons"]["PCMP1"]["result_label"] = "DECISION_QUALITY_ONLY"
        cases.append((bad, "report", "PCMP1"))
        for bad, pattern, cid in cases:
            with self.subTest(comparison=cid, pattern=pattern):
                self.rejected(bad, pattern, only={cid})

    def test_block10_sensitivity_flag_corruption(self):
        bad = self.fresh()
        bad["primary_comparisons"]["PCMP1"]["block10_sensitivity"] = "BLOCK_SENSITIVE"
        self.rejected(bad, "verdict", bootstrap=True)

    # -- NOT_EVALUABLE ----------------------------------------------------------------------------------
    def test_structural_not_evaluable_handling_is_enforced(self):
        self.assertEqual(self.result["primary_comparisons"]["PCMP4"]["verdict"], "NOT_EVALUABLE")
        bad = self.fresh()
        bad["primary_comparisons"]["PCMP4"]["verdict"] = "INCONCLUSIVE"
        with self.assertRaises(verifier.VerificationError):
            self.verify(bad, only={"PCMP4"})
        bad = self.fresh()
        row = next(r for r in bad["decision_records"] if r["variant_id"] == "V21")
        row["action"] = "NO_TRADE"
        row["reason"] = "NO_ADMISSIBLE_CLOCK"
        reseal(bad)
        self.rejected(bad, "records")  # NOT_EVALUABLE on some dates only
        bad = self.fresh()
        bad["structurally_not_evaluable"] = []
        self.rejected(bad, "estimand")
        bad = self.fresh()
        bad["date_level_estimands"]["V21"]["status"] = "ASSESSABLE"
        self.rejected(bad, "estimand")
        bad = self.fresh()
        row = next(r for r in bad["decision_records"] if r["variant_id"] == "V25")
        row["reason"] = "STRUCTURAL_NOT_EVALUABLE"
        row["action"] = "NOT_EVALUABLE"
        row["clock"] = row["side"] = row["entry_isd"] = None
        reseal(bad)
        self.rejected(bad, "records")  # V25 is never structurally NOT_EVALUABLE

    # -- R11 report corruption --------------------------------------------------------------------------
    def test_report_section_corruption(self):
        mutations = (
            ("c1_conflict_wait_aggregates", "report"), ("taxonomy_state_counts", "report"),
            ("structural_not_evaluable_reporting", "report"), ("evolution_diagnostics", "report"),
            ("availability_decomposition", "availability"), ("primary_result_label", "report"),
        )
        for key, pattern in mutations:
            bad = self.fresh()
            value = bad[key]
            if isinstance(value, dict) and value:
                first = next(iter(value))
                inner = value[first]
                if isinstance(inner, dict) and inner:
                    ik = next(iter(inner))
                    inner[ik] = "CORRUPT"
                else:
                    value[first] = "CORRUPT"
            else:
                bad[key] = "CORRUPT"
            with self.subTest(section=key):
                self.rejected(bad, pattern)


VERDICT_N = 80
VERDICT_CALENDAR = tuple((datetime.date(2026, 4, 1) + datetime.timedelta(days=i)).isoformat()
                         for i in range(VERDICT_N))


def designed_rows(a_codes: str, b_codes: str, a_variant: str, b_variant: str, calendar=VERDICT_CALENDAR):
    """Rows from codes: S/U/K = entry with SAFE/UNSAFE/UNKNOWN outcome, '-' = no trade."""
    names = {"S": "SAFE", "U": "UNSAFE", "K": "UNKNOWN"}

    def build(variant, codes):
        return tuple(DateResult(day, variant, "NO_TRADE", None, None, "NOT_ENTERED", None) if code == "-"
                     else DateResult(day, variant, "ENTER", "10:00", "PCS", names[code], "20")
                     for day, code in zip(calendar, codes))
    return build(a_variant, a_codes), build(b_variant, b_codes)


def interleaved_codes(first_kind: str, second_kind: str):
    unsafe = [i for i in range(VERDICT_N) if i % 8 == 0]   # ten unsafe dates for B
    dark = [i for i in range(VERDICT_N) if i % 4 == 1]     # twenty dates where B does not enter
    a, b = ["S"] * VERDICT_N, ["S"] * VERDICT_N
    for rank, i in enumerate(unsafe):
        b[i] = "U"
        a[i] = first_kind if rank < 5 else second_kind
    for i in dark:
        b[i] = "-"
    return "".join(a), "".join(b)


# name -> (A codes, B codes, expected verdict, expected reason)
VERDICT_DESIGNS = {
    "PASS": ("S-" * 40, "SU" * 40, "PASS", None),
    "FAIL": ("S-" * 20 + "-U" * 20, "SU" * 40, "FAIL", None),
    "INCONCLUSIVE_PRECISION": (*interleaved_codes("-", "U"), "INCONCLUSIVE", "PRECISION"),
    "INCONCLUSIVE_UNKNOWN_SENSITIVITY": (*interleaved_codes("K", "-"), "INCONCLUSIVE",
                                         "UNKNOWN_OUTCOME_SENSITIVITY"),
}


class TestRepair002BVerdictBranches(unittest.TestCase):
    """Designed rows: production verdicts equal the verifier's independent recomputation, branch by branch."""

    @classmethod
    def setUpClass(cls):
        cls.registration = load_and_validate_registration(ROOT)
        cls.core = cls.registration["protocol_core_hash"]
        cls.config = load_engine_config(ROOT)
        cls.guards = fixtures.registered_guard_statuses()
        variants = verifier.parse_variants(ROOT)
        cls.ctx = verifier.Context(
            {"calendar": list(VERDICT_CALENDAR), "protocol_core_hash": cls.core, "guard_statuses": cls.guards},
            variants, verifier.parse_constants(ROOT),
            verifier.parse_comparison_inventory(variants, list(VERDICT_CALENDAR), ROOT), None, None)

    def production(self, comparison, a_rows, b_rows, calendar=VERDICT_CALENDAR):
        expected_id, _ = stream_identity(self.core, "SYNTHETIC", comparison.id, "FULL", calendar, 5, 10_000)
        cfg = self.config
        return evaluate_comparison(
            comparison, {comparison.a: a_rows, comparison.b: b_rows}, calendar, self.core, self.guards,
            block_length=5, population_id="FULL", expected_stream_id=expected_id,
            support_floors=cfg["support_floors"],
            margins={"type_i": cfg["primary_type_i_margins"], "type_f": cfg["primary_type_f_margins"]})

    def independent(self, comparison_id, a_rows, b_rows):
        def convert(rows):
            return [{"date": r.day, "decision": [r.action, r.clock, r.side], "entry_isd": r.entry_isd,
                     "outcome": r.outcome, "reason": r.reason} for r in rows]
        spec = self.ctx.inventory["primary"][comparison_id]
        return verifier.recompute_comparison(self.ctx, comparison_id, spec, "FULL", 5, convert(a_rows),
                                             convert(b_rows), [True] * VERDICT_N)[0]

    def test_pass_fail_and_both_inconclusive_reasons_match_the_independent_verifier(self):
        comparison = PRIMARY_COMPARISONS[4]  # PCMP5: V03 vs V01, Type F, no REF predictor involved
        self.assertEqual((comparison.id, comparison.kind), ("PCMP5", "F"))
        seen = {}
        for name, (a_codes, b_codes, verdict, reason) in VERDICT_DESIGNS.items():
            with self.subTest(design=name):
                a_rows, b_rows = designed_rows(a_codes, b_codes, "V03", "V01")
                actual = self.production(comparison, a_rows, b_rows)
                self.assertEqual((actual["verdict"], actual["reason"]), (verdict, reason))
                self.assertEqual(actual["draw_count"], 10_000)
                expected = self.independent("PCMP5", a_rows, b_rows)
                verifier._compare(expected, _jsonable(actual), "PCMP5")  # raises on any field difference
                seen[name] = (actual["verdict"], actual["reason"])
        self.assertEqual(len(set(seen.values())), 4)

    def test_guard_precedes_a_pass_shaped_result_and_unresolved_ref_never_passes(self):
        comparison = PRIMARY_COMPARISONS[0]  # PCMP1: V03 vs V11 uses the REF-ALL predictor (NOT_RECORDED guard)
        a_rows, b_rows = designed_rows("S-" * 40, "SU" * 40, "V03", "V11")
        actual = self.production(comparison, a_rows, b_rows)
        self.assertEqual(actual["verdict"], "INCONCLUSIVE")
        self.assertEqual(actual["reason"], "GUARD")
        verifier._compare(self.independent("PCMP1", a_rows, b_rows), _jsonable(actual), "PCMP1")

    def test_safe_yield_loss_margin_decides_between_pass_and_not_pass_without_rounding(self):
        """Type F loses no SAFE yield with 0 dropped safe entries (PASS) but fails the ES bound with 40 dropped."""
        n = 100
        calendar = tuple((datetime.date(2026, 4, 1) + datetime.timedelta(days=i)).isoformat() for i in range(n))
        for lost, expect_pass in ((0, True), (40, False)):
            b = ["S", "U"] * 50
            a = ["S", "-"] * 50
            for i in [j for j, code in enumerate(a) if code == "S"][:lost]:
                a[i] = "-"
            a_rows, b_rows = designed_rows("".join(a), "".join(b), "V03", "V01", calendar)
            res = self.production(PRIMARY_COMPARISONS[4], a_rows, b_rows, calendar)
            self.assertEqual(res["verdict"] == "PASS", expect_pass, (lost, res["verdict"], res["reason"]))


class TestRepair002BEndToEnd(unittest.TestCase):
    """Production run on invented fixtures, verified by a separate verifier process."""

    def test_small_fixture_structural_not_evaluable_branch_end_to_end(self):
        result, outcomes, inputs, receipt = load("small")
        self.assertEqual(result["data_tier"], "SYNTHETIC")
        self.assertEqual(len(result["calendar"]), 12)
        self.assertEqual(result["decision_record_count"], 12 * 26)
        self.assertEqual([v for v, dates in result["structurally_not_evaluable"].items() if dates],
                         ["V21", "V22", "V23", "V24"])
        self.assertEqual(len(result["secondary_comparisons"]), 43)
        self.assertEqual(result["primary_comparisons"]["PCMP4"]["verdict"], "NOT_EVALUABLE")
        self.assertEqual(result["primary_block10_sensitivity"]["PCMP4"]["verdict"], "NOT_EVALUABLE")
        for pid in ("PCMP1", "PCMP2", "PCMP3", "PCMP5"):
            self.assertEqual(result["primary_comparisons"][pid]["draw_count"], 10_000)
            self.assertNotEqual(result["primary_comparisons"][pid]["verdict"], "NOT_EVALUABLE")
        self.assertEqual(result["primary_comparisons"]["PCMP4"]["reason"], "STRUCTURAL_NOT_EVALUABLE")
        self.assertNotEqual(result["date_level_estimands"]["V25"]["status"], "NOT_EVALUABLE")
        summary = run_verifier_process("small")
        self.assertEqual(summary["status"], "PASS")
        self.assertEqual(summary["comparisons"]["not_evaluable"], 10)
        self.assertEqual(summary["comparisons"]["estimable"], 43)
        self.assertEqual(summary["checks_performed"]["bootstrap_draws_recomputed"], 430_000)
        self.assertEqual(summary["decision_seal_sha256"], result["decision_seal_sha256"])
        self.assertEqual(summary["result_sha256"], verifier.sha((artifacts("small") / "synthetic-result.json").read_bytes()))

    def test_main_fixture_evaluable_branch_end_to_end(self):
        result, outcomes, inputs, receipt = load("main")
        calendar = result["calendar"]
        self.assertEqual(len(calendar), 28)
        self.assertEqual(sorted({d[5:7] for d in calendar}), ["04", "05", "06"])
        self.assertEqual(result["decision_record_count"], 28 * 26)
        self.assertEqual({r["variant_id"] for r in result["decision_records"]}, {f"V{i:02d}" for i in range(26)})
        self.assertFalse([v for v, dates in result["structurally_not_evaluable"].items() if dates])
        self.assertEqual(len(result["secondary_comparisons"]), 48)  # 38 registered rows with 5 monthly x 3 months
        self.assertEqual(sorted(result["primary_comparisons"]), [f"PCMP{i}" for i in range(1, 6)])
        self.assertEqual(sorted(result["primary_block10_sensitivity"]), [f"PCMP{i}" for i in range(1, 6)])
        every = {**result["primary_comparisons"], **result["primary_block10_sensitivity"],
                 **result["secondary_comparisons"]}
        for cid, comp in every.items():
            self.assertEqual(comp["draw_count"], 10_000, cid)  # every registered draw retained
        self.assertNotEqual(result["primary_comparisons"]["PCMP4"]["verdict"], "NOT_EVALUABLE")
        months = {cid.split("-")[-1] for cid in result["secondary_comparisons"] if cid.startswith("SCMP14")}
        self.assertEqual(months, {"04", "05", "06"})
        self.assertEqual({cid.rsplit("-", 2)[0] for cid in result["secondary_comparisons"]
                          if cid.startswith("SCMP14")}, {"SCMP14-PCMP%d" % i for i in range(1, 6)})
        self.assertIn("UNKNOWN", {r["outcome"] for rows in result["date_results"].values() for r in rows})
        self.assertTrue(any(r["conflict_waits"] > 0 for r in result["decision_records"]))
        c2_entries = [r for r in result["decision_records"] if r["variant_id"] in {v.id for v in VARIANTS if v.conflict == "C2"}
                      and r["action"] == "ENTER"]
        self.assertTrue(c2_entries)
        resolved_ties = [r for r in c2_entries
                         if sum(t["admissible"] for t in r["trace"] if t["clock"] == r["clock"]) == 2]
        self.assertTrue(resolved_ties, "no C2 entry resolved a both-sides-admissible clock by tie-break")
        for record in resolved_ties:
            self.assertEqual(record["side"], verifier.independent_tiebreak(record["day"], record["clock"]))
        self.assertTrue(any(r["conflict_waits"] > 0 and r["variant_id"] not in
                            {v.id for v in VARIANTS if v.conflict == "C2"} for r in result["decision_records"]))
        summary = run_verifier_process("main")
        self.assertEqual(summary["status"], "PASS")
        self.assertEqual(summary["decision_seal_sha256"], result["decision_seal_sha256"])
        self.assertEqual(summary["checks_performed"]["bootstrap_comparisons_recomputed"],
                         summary["comparisons"]["estimable"])
        self.assertEqual(summary["comparisons"]["not_evaluable"], 0)
        self.assertEqual(summary["checks_performed"]["decision_seal_recomputed"], 1)

    def test_main_fixture_decision_phase_is_deterministic_and_matches_the_sealed_identity(self):
        result, *_ = load("main")
        registration = load_and_validate_registration(ROOT)
        receipt = make_synthetic_receipt(registration, fixtures.MAIN_CALENDAR)
        digests = []
        for _ in range(2):
            days = fixtures.build_days("main", fixtures.MAIN_CALENDAR, r0_exact_quantiles=True)
            decisions = [evaluate_variant(v, item) for item in days for v in VARIANTS]
            support = {(item.day, v.id): variant_supported(v.id, item) for item in days for v in VARIANTS}
            bundle = seal_decisions(tuple(fixtures.MAIN_CALENDAR), decisions, registration["protocol_core_hash"],
                                    receipt["registration_hash"], support_flags=support)
            digests.append(bundle["payload_sha256"])
        self.assertEqual(digests[0], digests[1])
        self.assertEqual(digests[0], result["decision_seal_sha256"])

    def test_small_fixture_repeated_run_is_byte_identical(self):
        folder = artifacts("small")
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([PY, "-I", "-B", "-X", "utf8", str(HERE / "run_ir011_repair002b_fixture.py"),
                            "small", tmp], check=True, capture_output=True, text=True)
            for name in ("synthetic-result.json", "synthetic-s2-receipt.json", "verifier-inputs.json",
                         "verifier-outcomes.json"):
                self.assertEqual((Path(tmp) / name).read_bytes(), (folder / name).read_bytes(), name)

    def test_af14_secondary_failure_reason_precedence_matches_the_registry_order(self):
        order = ["GUARD", "DEGENERATE", "INSUFFICIENT_SUPPORT"]
        multi = 0
        for which in ("small", "main"):
            result, *_ = load(which)
            for cid, comp in result["secondary_comparisons"].items():
                if comp.get("status") == "NOT_EVALUABLE":
                    self.assertNotIn("all_failures", comp)
                    continue
                failures = comp["all_failures"]
                self.assertEqual(failures, [x for x in order if x in failures], (which, cid))
                self.assertEqual(comp["reason"], failures[0] if failures else None, (which, cid))
                multi += len(failures) > 1
        self.assertGreater(multi, 0, "no fixture secondary comparison exercised two simultaneous failures")

    def test_r11_reporting_content_on_both_fixtures(self):
        for which in ("small", "main"):
            with self.subTest(fixture=which):
                result, outcomes, inputs, receipt = load(which)
                label = "COMBINED_EFFECT_OPERATIONAL_AVAILABILITY_AND_DECISION_QUALITY"
                self.assertEqual(result["primary_result_label"], label)
                self.assertTrue(all(c["result_label"] == label for c in result["primary_comparisons"].values()))
                evidence = result["guard_evidence"]
                self.assertTrue(evidence)
                self.assertEqual(result["guard_statuses"]["REF"]["PCS:H15"], "UNRESOLVED")
                self.assertEqual(result["guard_statuses"]["REF-ALL"]["PCS:H15"], "NOT_RECORDED")
                self.assertEqual(result["guard_statuses"]["R0"]["PCS:H15"], "ADEQUATE")
                text = json.dumps(evidence)
                self.assertIn("limitation", text.lower())
                self.assertTrue(result["c1_conflict_wait_aggregates"])
                self.assertTrue(result["taxonomy_state_counts"])
                self.assertEqual(set(result["evolution_diagnostics"]), {"V21", "V22", "V23", "V24", "V25"})
                for vid, diag in result["evolution_diagnostics"].items():
                    self.assertIn("by_kind", diag)
                    self.assertIn("recovery_event_count", diag)
                    self.assertIn("status", diag)
                self.assertEqual(set(result["availability_decomposition"]), {f"PCMP{i}" for i in range(1, 6)})
                hindsight = result["non_executable_hindsight_diagnostic"]
                self.assertIn("NON-EXECUTABLE", json.dumps(hindsight).upper().replace("_", "-"))
                self.assertTrue(result["structural_not_evaluable_reporting"] is not None)
                self.assertEqual(result["delay5"], "NOT_ASSESSABLE")
                self.assertEqual(result["configuration_robustness"], "NOT_ASSESSABLE")


if __name__ == "__main__":
    unittest.main()
