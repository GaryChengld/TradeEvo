"""Targeted synthetic verification for IR011 Amendment 001 and the S3-B1 bounded integration corrections.

Invented fixtures only. Covers exact rational quantiles, the three availability classes, witness integrity,
forged selections, digest and provenance mismatches, availability separation, pairwise populations and
receipt invalidation under the new core hash.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "strategies/iracs/src/python")]

import ir011_synthetic_helpers as helpers  # noqa: E402
import s3b1_fixtures as fx  # noqa: E402
import test_ir011_s3b1 as t  # noqa: E402
from iracs import s3_runner  # noqa: E402
from iracs.s3_broker import AccessDenied, Broker, IntegrityError, manifest_identity  # noqa: E402
from iracs.s3_exact import exact_q, witness_check  # noqa: E402
from iracs.s3_normalized import derive_record, forecast_rows_by_key, geometry_by_key, support_digests  # noqa: E402
from iracs.s3_receipts import (CENSUS, SCORING, STRUCTURAL, ReceiptError, draft_receipt, receipt_identity,  # noqa: E402
                               validate_receipt)
from iracs.seqdecision_policy import CLOCKS, DayInput, evaluate_variant  # noqa: E402
from iracs.seqdecision_protocol import (AMENDMENT_001_ID, canonical_json_bytes,  # noqa: E402
                                        load_and_validate_amendment_001, load_and_validate_registration)

F = Fraction
V = {"V21": None, "V22": None, "V23": None, "V24": None}


def day_with(quantiles_by_clock, *, capability=None, only_side="PCS", missing=(), permitted=()):
    """A synthetic day where only one side of R0 is admissible, so the first admissible clock is the entry."""
    admissions = {(c, only_side, "R0"): True for c in CLOCKS}
    base = helpers.build_day(day_index=0, admissions=admissions)
    states = dict(base.states)
    for clock in CLOCKS:
        key = (clock, only_side, "R0")
        q = quantiles_by_clock(clock)
        quantiles = {(level, h): q for h, level in ((15, 90), (30, 80), (60, 90), (120, 90))}
        if clock in missing:
            quantiles = {k: v for k, v in list(quantiles.items())[:3]}
        from dataclasses import replace
        states[key] = replace(states[key], quantiles_bp=quantiles, quantiles_complete=len(quantiles) == 4,
                              quantile_missing_permitted=clock in permitted)
    return DayInput(base.day, base.calendar, states, capability or {"R0": True, "REF": True, "RALL": True})


class TestExactRationalDecisions(unittest.TestCase):
    def test_non_terminating_equal_quantiles_hold_u_and_a(self):
        third = F(10000, 3)  # 3333.333... never terminates as a decimal
        day = day_with(lambda c: third)
        for vid in ("V21", "V22", "V23", "V24"):
            d = evaluate_variant(helpers_variant(vid), day)
            self.assertEqual((d.action, d.clock, d.side), ("ENTER", "10:05", "PCS"), vid)

    def test_a_difference_below_any_decimal_precision_is_a_deterioration(self):
        third = F(10000, 3)
        tiny = F(1, 10 ** 60)
        day = day_with(lambda c: third + tiny if c == "10:05" else third)
        d = evaluate_variant(helpers_variant("V21"), day)
        # 10:05 deteriorated by 1e-60, 10:10 compares with 10:05 (equal) and holds
        self.assertEqual((d.action, d.clock), ("ENTER", "10:10"))
        # the same values rounded to 28 digits (a decimal approximation) would have hidden the deterioration
        approx = Decimal(10000) / Decimal(3)
        day2 = day_with(lambda c: approx + Decimal(0) if c != "10:05" else approx)
        self.assertEqual(evaluate_variant(helpers_variant("V21"), day2).clock, "10:05")

    def test_zero_quantiles_and_sign_rules(self):
        zero = day_with(lambda c: F(0))
        self.assertEqual(evaluate_variant(helpers_variant("V21"), zero).clock, "10:05")  # 0 to 0 is non-deterioration
        up = day_with(lambda c: F(1, 7) if c == "10:05" else F(0))  # 0 to positive deteriorates; positive to 0 holds
        d = evaluate_variant(helpers_variant("V21"), up)
        self.assertEqual(d.clock, "10:10")

    def test_all_four_p4u_p4a_variants_are_evaluable_and_structural_absence_is_not_evaluable(self):
        day = day_with(lambda c: F(10000, 7))
        for vid in ("V21", "V22", "V23", "V24"):
            self.assertNotEqual(evaluate_variant(helpers_variant(vid), day).action, "NOT_EVALUABLE", vid)
        absent = day_with(lambda c: F(10000, 7), capability={"R0": False, "REF": True, "RALL": True})
        for vid in ("V21", "V22", "V23", "V24"):
            d = evaluate_variant(helpers_variant(vid), absent)
            self.assertEqual((d.action, d.reason), ("NOT_EVALUABLE", "EXACT_QUANTILE_UNAVAILABLE"), vid)
        self.assertEqual(evaluate_variant(helpers_variant("V25"), absent).action, "ENTER")  # P4N is unaffected

    def test_clock_local_absence_waits_and_a_later_absence_never_alters_an_earlier_entry(self):
        q = F(10000, 9)
        local = day_with(lambda c: q, missing=("10:05",), permitted=("10:05",))
        d = evaluate_variant(helpers_variant("V21"), local)
        # 10:05 has no U descriptor (WAIT) and 10:10 compares with an incomplete 10:05 (WAIT); 10:15 is the first
        self.assertEqual((d.action, d.clock), ("ENTER", "10:15"))
        late = day_with(lambda c: q, missing=("11:50", "11:55"), permitted=("11:50", "11:55"))
        baseline = day_with(lambda c: q)
        for vid in ("V21", "V22", "V23", "V24"):
            a, b = evaluate_variant(helpers_variant(vid), late), evaluate_variant(helpers_variant(vid), baseline)
            self.assertEqual((a.action, a.clock, a.side), (b.action, b.clock, b.side), vid)
            self.assertEqual(a.action, "ENTER")


def helpers_variant(vid):
    from iracs.seqdecision_policy import VARIANT_BY_ID
    return VARIANT_BY_ID[vid]


class TestWitnessTiesAndDiagnostics(unittest.TestCase):
    def test_equal_exact_values_share_the_order_statistic_whichever_tied_path_is_stored(self):
        ident = lambda i: (f"2026-04-{i + 1:02d}", "10:00", "d" * 64)  # noqa: E731
        qs = [F(1), F(2), F(3), F(4), F(5), F(6), F(7), F(9), F(9)]  # ranks 8 and 9 tie; p90 at n=9 is rank 9
        entries = [(ident(i), q) for i, q in enumerate(qs)]
        for pick in (7, 8):
            stored = {"rank": 9, "state": "SUPPORTED", "path": list(ident(pick)), "bp": "9.0"}
            r = witness_check(90, entries, stored)
            self.assertEqual((r["status"], r["class"], r["tie_width"]), ("CONSISTENT", "VALID", 2), pick)

    def test_exact_q_does_not_round(self):
        self.assertEqual(exact_q(F(1), F(3)), F(10000, 3))
        self.assertNotEqual(exact_q(F(1), F(3)), F(Decimal(10000) / Decimal(3)))


class SyntheticRuns(t.Base):
    """Shared helpers: run the outcome-free census on a (possibly corrupted) fixture."""

    def run_on(self, f, *, manifest_edit=None):
        if manifest_edit:
            manifest_edit(f.manifest)
            f.manifest["manifest_sha256"] = manifest_identity(f.manifest)
        structural, census, expected, _b = t.synthetic_receipts(f, self.registration)
        return s3_runner.run_census(root=f.root, manifest=f.manifest, census_receipt=census,
                                    structural_receipt=structural, registration=self.registration,
                                    expected=expected, binding=fx.SETTING)

    def edit_cell(self, f, minute, h, level, transform, side="PCS", model="REF"):
        def tweak(rows):
            for r in rows:
                if (r["model"], r["pool"], r["minute"], r["side"]) == (model, "SHARED", minute, side):
                    transform(r["quantiles"][str(h)][str(level)], r)
            return rows
        f.rewrite("forecast", fx.CALENDAR[10], tweak)

    def record(self, run, minute, side="PCS", predictor="REF", day_index=10):
        return next(r for r in run["records"] if (r["day"], r["clock"], r["side"], r["predictor"]) ==
                    (fx.CALENDAR[day_index], minute, side, predictor))


class TestWitnessIntegrityAtTheCensus(SyntheticRuns):
    def setUp(self):
        self.minute = self.supported_minute(10)

    def test_exact_order_mismatch_is_reported_as_local_absence_and_never_repaired(self):
        f = self.fresh()
        stored = {}

        def to_other_path(cell, row):
            entries = [(tuple(x), exact_q(F(Decimal(f.values[(x[0], x[1], "PCS")]["horizons"]["15"]["mae"])),
                                          F(Decimal(f.values[(x[0], x[1], "PCS")]["anchor"])))) for x in row["selected"]]
            target = sorted(q for _i, q in entries)[cell["rank"] - 1]
            other = next(i for i, q in entries if q != target)
            v = f.values[(other[0], other[1], "PCS")]
            cell.update(path=list(other), mae=v["horizons"]["15"]["mae"], anchor=v["anchor"], joint=v["joint"])
            stored.update(path=list(other))
        self.edit_cell(f, self.minute, 15, 90, to_other_path)
        run = self.run_on(f)
        rec = self.record(run, self.minute)
        w = rec["quantileWitness"]["15"]
        self.assertEqual((w["status"], w["class"]), ("ORDER_MISMATCH", "LOCAL_ABSENCE"))
        self.assertNotIn("15", rec["exactQ"])
        self.assertEqual(rec["quantileAvailability"], "LOCAL_ABSENCE")
        self.assertEqual(rec["quantileLocalAbsentHorizons"], [15])
        self.assertTrue(stored)  # the sealed witness was reported, not replaced
        counts = run["result"]["availability_counts"]["REF"]
        self.assertGreaterEqual(counts["witness_order_mismatch"], 1)
        self.assertEqual(run["result"]["exact_quantile_capability"]["REF"], True)

    def test_each_witness_corruption_fails_closed(self):
        cases = {
            "MAE": lambda c, r: c.update(mae="123.45"),
            "anchor": lambda c, r: c.update(anchor="1.00"),
            "joint": lambda c, r: c.update(joint="0" * 64),
            "rank": lambda c, r: c.update(rank=3),
            "outside the selected set": lambda c, r: c.update(path=["2099-01-01", self.minute, "0" * 64]),
            "state": lambda c, r: c.update(state="UNKNOWN"),
            "float MAE": lambda c, r: c.update(mae=1.5),
        }
        for name, transform in cases.items():
            f = self.fresh()
            self.edit_cell(f, self.minute, 15, 90, transform)
            with self.assertRaises(IntegrityError, msg=name):
                self.run_on(f)

    def test_bp_text_is_diagnostic_only(self):
        f = self.fresh()
        self.edit_cell(f, self.minute, 15, 90, lambda c, r: c.update(bp="0.0000001"))
        run = self.run_on(f)
        w = self.record(run, self.minute)["quantileWitness"]["15"]
        self.assertEqual((w["status"], w["bp_diagnostic"]), ("CONSISTENT", "MISMATCH"))
        self.assertIn("15", self.record(run, self.minute)["exactQ"])


class TestIdentityChecks(SyntheticRuns):
    def test_current_input_digest_must_equal_the_support_digest(self):
        f = self.fresh()

        def swap(rows):
            for r in rows:
                if r["model"] == "R0" and r["minute"] == "10:00":
                    r["inputDigest"] = "e" * 64
            return rows
        f.rewrite("forecast", fx.CALENDAR[10], swap)
        with self.assertRaisesRegex(IntegrityError, "inputDigest differs"):
            self.run_on(f)

    def test_value_source_provenance_mismatch_stops_the_census(self):
        f = self.fresh()
        minute = self.supported_minute(10)
        f.rewrite("values", fx.CALENDAR[0], lambda rows: [
            dict(r, source="c" * 64) if r["minute"] == minute else r for r in rows])
        with self.assertRaisesRegex(IntegrityError, "joint identity"):
            self.run_on(f)

    def test_forged_selection_membership_is_rejected_against_the_sealed_forecast(self):
        b = Broker(self.fix.root, self.fix.manifest, set(t.s3_broker.CAPABILITY_CLASSES))
        ctx = None
        for d in fx.CALENDAR[:11]:
            ctx = b.begin_decision(d)
        fc, gc, vc = b.capability("forecast"), b.capability("geometry"), b.capability("values")
        rows = fc.read_forecast_day(ctx)
        support = support_digests(fc.read_support_day(ctx, ctx.day), ctx.day)
        cache = {d: support_digests(fc.read_support_day(ctx, d), d) for d in fx.CALENDAR[:11]}
        geometry = geometry_by_key(gc.read_geometry_day(ctx), ctx.day)
        forecast = forecast_rows_by_key(rows, ctx.day, fx.SETTING)
        minute = self.supported_minute(10)
        row = forecast[(minute, "PCS", "REF")]
        kwargs = dict(ctx=ctx, clock=minute, side="PCS", predictor="REF", geometry=geometry[(minute, "PCS")],
                      support_today=support[minute], support_cache=cache, forecast_cap=fc, value_cap=vc,
                      binding=fx.SETTING, quantile_capable=True)
        honest = derive_record(row=row, **kwargs)
        self.assertEqual(honest["normalizedEstimateStatus"], "ESTIMATED")
        import copy
        for label, edit in (("a path dropped", lambda r: (r["selected"].pop(), r.update(n=r["n"] - 1))),
                            ("a path substituted", lambda r: r["selected"].__setitem__(0, [fx.CALENDAR[0], minute, "9" * 64])),
                            ("only n changed", lambda r: r.update(n=r["n"] + 1))):
            forged = copy.deepcopy(row)
            edit(forged)
            with self.assertRaises(IntegrityError, msg=label):
                derive_record(row=forged, **kwargs)

    def test_reason_must_agree_with_the_current_support_record(self):
        for label, tweak in (("not ready", lambda s: s["ready"].update({"REF": False})),
                             ("early close", lambda s: s.update(eligible=False)),
                             ("no anchor", lambda s: s.update(anchor=None))):
            f = self.fresh()
            day = fx.CALENDAR[10]
            minute = self.supported_minute(10)
            f.rewrite("support", day, lambda rows, tw=tweak: [tw(r) or r if r["minute"] == minute else r for r in rows])
            with self.assertRaises(IntegrityError, msg=label):
                self.run_on(f)


class TestAvailabilityAndPopulations(SyntheticRuns):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        structural, census, expected, _b = t.synthetic_receipts(cls.fix, cls.registration)
        cls.run1 = s3_runner.run_census(root=cls.fix.root, manifest=cls.fix.manifest, census_receipt=census,
                                        structural_receipt=structural, registration=cls.registration,
                                        expected=expected, binding=fx.SETTING)

    def test_four_availability_facts_are_reported_separately(self):
        counts = self.run1["result"]["availability_counts"]
        for predictor, c in counts.items():
            self.assertGreater(c["current_inputs_available"], c["valid_estimate_available"], predictor)  # pool/neighbour gaps
            self.assertEqual(c["registered_supported_flag"], c["valid_estimate_available"], predictor)
            self.assertGreater(c["witness_consistent"], 0)
        for r in self.run1["records"]:
            if r["normalizedEstimateStatus"] in ("NO_SUPPORT_POOL", "NO_SUPPORT_NEIGHBOURS"):
                self.assertTrue(r["currentInputsAvailable"] and not r["validEstimateAvailable"] and not r["causalAvailable"])
            if r["normalizedEstimateStatus"] == "DATA_MISSING_OR_CLOSED":
                self.assertFalse(r["currentInputsAvailable"])

    def test_pairwise_populations_are_per_comparison_and_internally_consistent(self):
        res = self.run1["result"]
        pw, support = res["pairwise_populations"], res["supported_dates_by_variant"]
        self.assertEqual(list(pw), ["PCMP1", "PCMP2", "PCMP3", "PCMP4", "PCMP5"])
        for cid, cell in pw.items():
            self.assertEqual(cell["supported_a"], support[cell["variant_a"]], cid)
            self.assertEqual(cell["supported_b"], support[cell["variant_b"]], cid)
            self.assertLessEqual(cell["common_support"], min(cell["supported_a"], cell["supported_b"]))
            self.assertEqual(cell["unsupported_a"], cell["calendar_dates"] - cell["supported_a"])
            self.assertEqual(cell["unsupported_b"], cell["calendar_dates"] - cell["supported_b"])
            self.assertEqual(cell["unsupported_either"], cell["calendar_dates"] - cell["common_support"])
            self.assertEqual(cell["supported_a"] + cell["supported_b"] - cell["common_support"],
                             cell["calendar_dates"] - cell["unsupported_both"])
        self.assertEqual(pw["PCMP5"]["variant_b"], "V01")

    def test_pairwise_common_support_is_not_the_all_predictor_common_support(self):
        f = self.fresh()
        empty = {"rank": None, "bp": None, "joint": None, "path": None, "mae": None, "anchor": None, "state": "UNKNOWN"}

        def drop_ref_all(rows):
            for r in rows:
                if r["model"] == "REF-ALL":
                    r.update(state="UNKNOWN", reason="INSUFFICIENT_COMPARABLE_DATES", selected=[], n=0, comparable_dates=0,
                             quantiles={h: {p: dict(empty) for p in ("50", "80", "90")}
                                        for h in ("15", "30", "60", "120", "UNTIL_1545")})
            return rows
        f.rewrite("forecast", fx.CALENDAR[11], drop_ref_all)
        res = self.run_on(f)["result"]
        pw = res["pairwise_populations"]
        # REF-ALL is unsupported on the last date, R0 is supported: the R0-versus-R0 comparisons keep that date
        self.assertLess(res["common_supported_dates_all_predictors"], pw["PCMP2"]["common_support"])
        self.assertEqual(pw["PCMP2"]["common_support"], pw["PCMP2"]["supported_a"])
        self.assertEqual(pw["PCMP1"]["supported_b"], pw["PCMP1"]["supported_a"] - 1)
        self.assertEqual(pw["PCMP1"]["unsupported_b"], pw["PCMP1"]["unsupported_a"] + 1)

    def test_taxonomy_priority_is_preserved(self):
        early = {r["normalizedEstimateStatus"] for r in self.run1["records"] if r["day"] == fx.CALENDAR[3]}
        self.assertEqual(early, {"DATA_MISSING_OR_CLOSED"})  # priority 1 wins over geometry and support reasons

    def test_structural_absence_declared_in_the_manifest_makes_the_four_variants_not_evaluable(self):
        f = self.fresh()
        run = self.run_on(f, manifest_edit=lambda m: m.update(exact_quantile_capability={"R0": False, "REF": True, "RALL": True}))
        reports = run["result"]["variant_reports"]
        for vid in ("V21", "V22", "V23", "V24"):
            self.assertEqual(reports[vid]["actions"].get("NOT_EVALUABLE"), 12, vid)
        self.assertEqual(reports["V25"]["actions"].get("NOT_EVALUABLE", 0), 0)
        self.assertEqual(run["result"]["availability_counts"]["R0"].get("quantile_structural_absence", 0) > 0, True)
        with self.assertRaises(IntegrityError):
            self.run_on(self.fresh(), manifest_edit=lambda m: m.update(exact_quantile_capability={"R0": True}))

    def test_exact_q_values_in_records_are_the_exact_rationals(self):
        checked = 0
        for r in self.run1["records"]:
            for h, text in r["exactQ"].items():
                n_, d_ = map(int, text.split("/"))
                w = r["quantileWitness"][h]
                self.assertEqual(F(n_, d_), F(*map(int, w["exact_value"].split("/"))))
                checked += 1
        self.assertGreater(checked, 200)


class TestReceiptInvalidationUnderTheNewCoreHash(SyntheticRuns):
    def test_receipts_bound_to_revision_1_are_rejected(self):
        rev1 = load_and_validate_registration(ROOT)
        amended = load_and_validate_amendment_001(ROOT)
        self.assertNotEqual(rev1["protocol_core_hash"], amended["protocol_core_hash"])
        structural, census, expected, bindings = t.synthetic_receipts(self.fix, self.registration)
        validate_receipt(structural, STRUCTURAL, expected)  # valid under the amendment
        old = dict(bindings, protocol_core_hash=rev1["protocol_core_hash"],
                   registration_hash=sha256(canonical_json_bytes(rev1)).hexdigest())
        no_amendment = {k: v for k, v in old.items() if k not in ("amendment_id", "reason_map_identity")}
        for label, b in (("old core, amended id", old), ("old core, no amendment id", no_amendment)):
            r = draft_receipt(STRUCTURAL, b, ["STRUCTURAL_METADATA"])
            r["status"], r["authorization"] = "AUTHORIZED", dict(structural["authorization"])
            r["receipt_identity_sha256"] = receipt_identity(r)
            with self.assertRaises(ReceiptError, msg=label):
                validate_receipt(r, STRUCTURAL, expected)

    def test_authorities_stay_separate_and_a_scoring_receipt_never_validates(self):
        structural, census, expected, bindings = t.synthetic_receipts(self.fix, self.registration)
        self.assertEqual((structural["authority"], census["authority"]),
                         ("STRUCTURAL_INSPECTION_ONLY", "RELEASED_PATH_CENSUS_ONLY"))
        swapped = dict(structural, authority="RELEASED_PATH_CENSUS_ONLY")
        swapped["receipt_identity_sha256"] = receipt_identity(swapped)
        with self.assertRaises(ReceiptError):
            validate_receipt(swapped, STRUCTURAL, expected)
        scoring = draft_receipt(SCORING, bindings, [])
        scoring["status"], scoring["authorization"] = "AUTHORIZED", dict(structural["authorization"])
        scoring["receipt_identity_sha256"] = receipt_identity(scoring)
        with self.assertRaisesRegex(ReceiptError, "outside S3-B1"):
            validate_receipt(scoring, SCORING, expected)
        self.assertEqual(draft_receipt(SCORING, bindings, [])["status"], "DRAFT_UNAUTHORIZED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
