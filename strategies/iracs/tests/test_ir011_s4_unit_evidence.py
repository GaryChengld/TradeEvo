"""IR011 S4-readiness unit evidence (bounded, invented synthetic data; standard-library references only).

Closes traceability and independent-inference gaps for units that had no direct test: the coverage, outcome-discordance and SAFE-entry
floors and their order (PRM-COV, PRM-SAFEN, CR-F1, CR-F3, CR-F9), the verdict rules and multiplicity structure (CR-V4, CR-M1), the
order-statistic ranks (SM-13, CR-M2), and the identity hierarchy (SM-19, SM-21). The references below do not import the code under test:
they recompute from the registered text with fractions, integers and hashlib.
No historical artifact, no outcome file and no census output is read.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import random
import sys
import unittest
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "strategies/iracs/src/python")]

from iracs.seqdecision_evaluation import (PRIMARY_COMPARISONS, Comparison, DateResult, _floor_failures,  # noqa: E402
                                          date_level_metrics, verdict_from_intervals)
from iracs.seqdecision_resampler import (calendar_hash, interval_from_all_draws, order_statistic_rank,  # noqa: E402
                                         stream_identity)
from iracs.seqdecision_protocol import METHOD_ID, PROTOCOL_FAMILY  # noqa: E402
from decimal import Decimal  # noqa: E402
from iracs.s3_exact import ExactError, path_passes  # noqa: E402
from iracs.seqdecision_inputs import QUANTILE_LEVELS, ClockState  # noqa: E402
from iracs.seqdecision_policy import evolution_descriptor  # noqa: E402

GUARDS = {"R0": {f"{s}:H{h}": "ADEQUATE" for s in ("PCS", "CCS") for h in (15, 30, 60, 120)}}


def day_list(n):
    return tuple(f"2026-01-{i + 1:02d}" if i < 31 else f"2026-02-{i - 30:02d}" for i in range(n))


def rows(variant, days, enters, outcomes, clock):
    """enters: set of day indexes entered; outcomes: dict index -> outcome label."""
    out = []
    for i, d in enumerate(days):
        if i in enters:
            out.append(DateResult(d, variant, "ENTER", clock, "PCS", outcomes[i], "20"))
        else:
            out.append(DateResult(d, variant, "NO_TRADE", None, None, "NOT_ENTERED", None))
    return tuple(out)


class Floors(unittest.TestCase):
    """PRM-COV / CR-F1 (full-calendar coverage), CR-F3 (outcome discordance), PRM-SAFEN (SAFE entered dates), CR-F9 (order)."""

    def _coverage_case(self, k, b_variant):
        days = day_list(100)
        a = rows("V03", days, set(range(k)), {i: "SAFE" for i in range(k)}, "10:05")
        b = rows(b_variant, days, set(range(100)), {i: "UNSAFE" for i in range(100)}, "10:00")
        return Comparison("SYN-COV", "V03", b_variant, "F", True), a, b

    def test_coverage_floor_is_full_calendar_and_inclusive_at_exactly_015(self):
        cmp, a, b = self._coverage_case(15, "V01")
        self.assertEqual(date_level_metrics(a)["coverage"], Fraction(15, 100))
        self.assertEqual(_floor_failures(cmp, a, b, GUARDS), [])
        cmp, a, b = self._coverage_case(14, "V01")
        self.assertEqual(date_level_metrics(a)["coverage"], Fraction(14, 100))
        self.assertEqual(_floor_failures(cmp, a, b, GUARDS), ["INSUFFICIENT_SUPPORT"])

    def test_coverage_floor_applies_to_b_unless_b_is_p0_or_p1(self):
        days = day_list(100)
        low = rows("V04", days, set(range(14)), {i: "SAFE" for i in range(14)}, "10:00")
        a = rows("V03", days, set(range(40)), {i: "SAFE" for i in range(40)}, "10:05")
        failures = _floor_failures(Comparison("SYN-COVB", "V03", "V04", "F", True), a, low, GUARDS)
        self.assertEqual(failures.count("INSUFFICIENT_SUPPORT"), 1)  # B (P2) below the floor is counted
        v01 = rows("V01", days, set(range(14)), {i: "SAFE" for i in range(14)}, "10:00")
        self.assertEqual(_floor_failures(Comparison("SYN-COVP1", "V03", "V01", "F", True), a, v01, GUARDS), [])

    def _discordance_case(self, flipped):
        days = day_list(40)
        every = set(range(40))
        a_out = {i: ("SAFE" if i < 20 else "UNSAFE") for i in range(40)}
        b_out = {i: (("UNSAFE" if a_out[i] == "SAFE" else "SAFE") if i < flipped else a_out[i]) for i in range(40)}
        return (Comparison("SYN-DISC", "V03", "V04", "F", True), rows("V03", days, every, a_out, "10:05"),
                rows("V04", days, every, b_out, "10:00"))

    def test_outcome_discordance_floor_is_ten_and_inclusive(self):
        cmp, a, b = self._discordance_case(10)
        self.assertEqual(sum(x.class_vector != y.class_vector for x, y in zip(a, b)), 10)
        self.assertEqual(_floor_failures(cmp, a, b, GUARDS), [])
        cmp, a, b = self._discordance_case(9)
        self.assertEqual(sum(x.class_vector != y.class_vector for x, y in zip(a, b)), 9)
        self.assertEqual(_floor_failures(cmp, a, b, GUARDS), ["INSUFFICIENT_SUPPORT"])

    def test_decision_discordance_is_distinct_from_outcome_discordance_and_floor_is_fifteen(self):
        days = day_list(40)
        every = set(range(40))
        out = {i: ("SAFE" if i < 20 else "UNSAFE") for i in every}
        a = rows("V03", days, every, out, "10:05")
        flipped = {i: ("UNSAFE" if out[i] == "SAFE" else "SAFE") if i < 20 else out[i] for i in every}
        # identical decisions, different outcomes: decision discordance 0 fails the 15-date floor
        same_decisions = rows("V04", days, every, flipped, "10:05")
        self.assertEqual(sum(x.decision_tuple != y.decision_tuple for x, y in zip(a, same_decisions)), 0)
        self.assertIn("INSUFFICIENT_SUPPORT", _floor_failures(Comparison("SYN-DD", "V03", "V04", "F", True), a, same_decisions, GUARDS))
        # decisions differ on exactly 15 dates and 14 dates (clock differs only there)
        for differing, expected in ((15, []), (14, ["INSUFFICIENT_SUPPORT"])):
            clock = ["10:00" if i < differing else "10:05" for i in range(40)]
            b = tuple(DateResult(days[i], "V04", "ENTER", clock[i], "PCS", flipped[i], "20") for i in range(40))
            self.assertEqual(_floor_failures(Comparison("SYN-DD", "V03", "V04", "F", True), a, b, GUARDS), expected)

    def _safe_case(self, safe):
        days = day_list(40)
        enters = set(range(20))
        a_out = {i: ("SAFE" if i < safe else "UNSAFE") for i in enters}
        a = rows("V03", days, enters, a_out, "10:05")
        b = rows("V04", days, set(range(40)), {i: "UNSAFE" for i in range(40)}, "10:00")
        return Comparison("SYN-SAFEN", "V03", "V04", "F", True), a, b

    def test_safe_entered_dates_floor_is_ten_for_policy_a_and_inclusive(self):
        cmp, a, b = self._safe_case(10)
        self.assertEqual(_floor_failures(cmp, a, b, GUARDS), [])
        cmp, a, b = self._safe_case(9)
        self.assertEqual(_floor_failures(cmp, a, b, GUARDS), ["INSUFFICIENT_SUPPORT"])

    def test_failure_order_follows_the_registered_table_and_first_failure_is_primary(self):
        days = day_list(40)
        enters = set(range(20))
        a_out = {i: ("UNKNOWN" if i < 6 else ("SAFE" if i < 15 else "UNSAFE")) for i in enters}  # 9 SAFE, unknown share 0.30
        a = rows("V03", days, enters, a_out, "10:05")
        b = rows("V04", days, set(range(40)), {i: "UNSAFE" for i in range(40)}, "10:00")
        failures = _floor_failures(Comparison("SYN-ORD", "V03", "V04", "F", True), a, b, {"R0": {}})
        self.assertEqual(failures, ["INSUFFICIENT_SUPPORT", "UNKNOWN_OUTCOME_SENSITIVITY", "GUARD"])
        interval = {"status": "DEFINED", "interval": (Fraction(0), Fraction(0)), "draw_count": 10_000}
        intervals = {k: dict(interval) for k in ("sey_adverse", "uey_adverse", "sey_favourable", "uey_favourable")}
        self.assertEqual(verdict_from_intervals("F", intervals, failures),
                         {"verdict": "INCONCLUSIVE", "reason": "INSUFFICIENT_SUPPORT"})
        self.assertEqual(verdict_from_intervals("F", intervals, failures[1:])["reason"], "UNKNOWN_OUTCOME_SENSITIVITY")


# Independent reference for the verdict rules (comparison-registry section 5), written from the registered text.
def reference(kind, adv_sey_lo, adv_uey_hi, fav_sey_hi, fav_uey_lo):
    if kind == "I":
        passed = adv_sey_lo > Fraction(2, 100) and adv_uey_hi <= Fraction(1, 100)
        failed = fav_sey_hi < Fraction(2, 100) or fav_uey_lo > Fraction(1, 100)
    else:
        passed = adv_uey_hi <= Fraction(-2, 100) and adv_sey_lo >= Fraction(-3, 100)
        failed = fav_uey_lo > Fraction(-2, 100) or fav_sey_hi < Fraction(-3, 100)
    return passed, failed


def interval_set(adv_sey_lo, adv_uey_hi, fav_sey_hi, fav_uey_lo):
    def make(lo, hi):
        return {"status": "DEFINED", "interval": (lo, hi), "draw_count": 10_000}
    big = Fraction(10)
    return {"sey_adverse": make(adv_sey_lo, big), "uey_adverse": make(-big, adv_uey_hi),
            "sey_favourable": make(-big, fav_sey_hi), "uey_favourable": make(fav_uey_lo, big)}


class Verdicts(unittest.TestCase):
    GRID = [Fraction(n, 100) for n in range(-4, 4)]  # every boundary of the registered margins -3, -2, +1, +2 percent and neighbours

    def test_every_boundary_combination_matches_the_independent_reference_for_both_types(self):
        checked = {"PASS": 0, "FAIL": 0, "INCONCLUSIVE": 0, "BOTH": 0}
        for kind in ("I", "F"):
            for values in itertools.product(self.GRID, repeat=4):
                passed, failed = reference(kind, *values)
                intervals = interval_set(*values)
                if passed and failed:
                    with self.assertRaises(RuntimeError):
                        verdict_from_intervals(kind, intervals)
                    checked["BOTH"] += 1
                    continue
                result = verdict_from_intervals(kind, intervals)["verdict"]
                expected = "PASS" if passed else ("FAIL" if failed else "INCONCLUSIVE")
                self.assertEqual(result, expected, (kind, values))
                checked[expected] += 1
        self.assertGreater(checked["PASS"], 0)
        self.assertGreater(checked["FAIL"], 0)
        self.assertGreater(checked["INCONCLUSIVE"], 0)

    def test_pass_is_an_intersection_and_fail_is_a_union(self):
        # PASS needs both conditions: dropping either (Type F) is not a PASS
        both = interval_set(Fraction(-3, 100), Fraction(-2, 100), Fraction(0), Fraction(-5, 100))
        self.assertEqual(verdict_from_intervals("F", both)["verdict"], "PASS")
        no_unsafe = interval_set(Fraction(-3, 100), Fraction(-1, 100), Fraction(0), Fraction(-5, 100))
        no_safe = interval_set(Fraction(-4, 100), Fraction(-2, 100), Fraction(0), Fraction(-5, 100))
        self.assertNotEqual(verdict_from_intervals("F", no_unsafe)["verdict"], "PASS")
        self.assertNotEqual(verdict_from_intervals("F", no_safe)["verdict"], "PASS")
        # FAIL needs only one condition (CR-V4): LB(dUEY_fav) > -0.02, or UB(dSEY_fav) < -0.03; strictness at the boundary
        self.assertEqual(verdict_from_intervals("F", interval_set(Fraction(-1), Fraction(1), Fraction(0), Fraction(-2, 100) + Fraction(1, 1000)))["verdict"], "FAIL")
        self.assertNotEqual(verdict_from_intervals("F", interval_set(Fraction(-1), Fraction(1), Fraction(0), Fraction(-2, 100)))["verdict"], "FAIL")
        self.assertEqual(verdict_from_intervals("F", interval_set(Fraction(-1), Fraction(1), Fraction(-3, 100) - Fraction(1, 1000), Fraction(-1)))["verdict"], "FAIL")
        self.assertNotEqual(verdict_from_intervals("F", interval_set(Fraction(-1), Fraction(1), Fraction(-3, 100), Fraction(-1)))["verdict"], "FAIL")

    def test_multiplicity_arithmetic_of_the_registered_family(self):
        self.assertEqual(len(PRIMARY_COMPARISONS), 5)
        self.assertEqual(5 * Fraction(1, 100), Fraction(1, 20))      # PASS: m x tail = 0.05 (Bonferroni over the intersection test)
        self.assertEqual(5 * 2 * Fraction(1, 200), Fraction(1, 20))  # FAIL: two tests per comparison x five comparisons x tail 1/200
        self.assertEqual(5 * 2 * Fraction(1, 100), Fraction(1, 10))  # why 1/100 would not hold the FAIL family at 0.05
        # PASS and FAIL never both hold when the favourable draw values dominate the adverse ones draw by draw
        rng = random.Random(1101)
        for _ in range(2000):
            adverse = sorted(Fraction(rng.randint(-60, 60), 1000) for _ in range(2))
            bump = Fraction(rng.randint(0, 30), 1000)
            fav_sey = (adverse[0] + bump, adverse[1] + bump)           # favourable SEY >= adverse SEY
            fav_uey = (adverse[0] - bump, adverse[1] - bump)           # favourable UEY <= adverse UEY
            for kind in ("I", "F"):
                passed, failed = reference(kind, adverse[0], adverse[1], fav_sey[1], fav_uey[0])
                self.assertFalse(passed and failed)


class Ranks(unittest.TestCase):
    N = 10_000

    @staticmethod
    def ceil_div(a, b):
        return -((-a) // b)

    def test_ranks_equal_independent_integer_ceilings_and_the_registered_numbers(self):
        for numerator, denominator, lower, upper in ((1, 100, 101, 9900), (1, 200, 51, 9950), (25, 1000, 251, 9750)):
            independent = self.ceil_div(numerator * (self.N + 1), denominator)
            self.assertEqual(independent, lower)
            self.assertEqual(self.N + 1 - independent, upper)
            self.assertEqual(order_statistic_rank(numerator, denominator), lower)
            self.assertEqual(self.N + 1 - order_statistic_rank(numerator, denominator), upper)

    def test_bounds_select_exactly_the_registered_order_statistics_of_all_draws(self):
        draws = list(range(1, self.N + 1))
        random.Random(7).shuffle(draws)
        values = [Fraction(d) for d in draws]
        for lower, upper in ((101, 9900), (51, 9950), (251, 9750)):
            interval = interval_from_all_draws(values, lower, upper)
            self.assertEqual(interval["interval"], (Fraction(lower), Fraction(upper)))
        with self.assertRaises(ValueError):
            interval_from_all_draws(values[:-1], 101, 9900)  # no draw may be dropped
        self.assertEqual(interval_from_all_draws(values[:-1] + [None], 101, 9900)["status"], "UNDEFINED")


def clock_state(clock, q, spot, isd):
    return ClockState(day="2026-01-05", clock=clock, side="PCS", predictor="R0", session_valid=True, geometry_state="VALID",
                      spot=Decimal(spot), isd=Decimal(isd), estimate_status="ESTIMATED", estimate_reason=None, causal_available=True,
                      n=9, joint_pass_count=5, marginal_pass_counts={15: 5, 30: 5, 60: 5, 120: 5},
                      quantiles_bp={(QUANTILE_LEVELS[h], h): q[h] for h in (15, 30, 60, 120)}, selected_neighbors=(),
                      quantiles_complete=True)


class ExactArithmetic(unittest.TestCase):
    """SD-EVO-3 (exact ADR comparison) and SD-GATE-5 (exact gate indicator) against independent cross-multiplication."""

    def test_adr_non_deterioration_equals_the_independent_cross_product_for_random_exact_rationals(self):
        rng = random.Random(1103)
        seen = {True: 0, False: 0}
        for _ in range(1500):
            def rat():
                return Fraction(rng.randint(0, 40), rng.randint(1, 13))
            qt = {h: rat() for h in (15, 30, 60, 120)}
            qp = {h: (qt[h] if rng.random() < 0.3 else rat()) for h in qt}
            spot_t, spot_p = rng.choice(("5000", "5000.5", "4999.25")), rng.choice(("5000", "5000.5", "4999.25"))
            isd_t, isd_p = rng.choice(("20", "20.5", "25")), rng.choice(("20", "20.5", "25"))
            cur, prev = clock_state("10:05", qt, spot_t, isd_t), clock_state("10:00", qp, spot_p, isd_p)
            expected = all(qt[h] * Fraction(spot_t) * Fraction(isd_p) <= qp[h] * Fraction(spot_p) * Fraction(isd_t) for h in qt)
            got = evolution_descriptor(cur, prev, "A")
            self.assertEqual(got["admissible"], expected)
            self.assertEqual(evolution_descriptor(cur, prev, "U")["admissible"], all(qt[h] <= qp[h] for h in qt))
            seen[expected] += 1
        self.assertGreater(seen[True], 20)
        self.assertGreater(seen[False], 20)

    def test_adr_equality_is_non_deterioration_and_zero_quantiles_need_no_special_case(self):
        zero = {h: Fraction(0) for h in (15, 30, 60, 120)}
        self.assertTrue(evolution_descriptor(clock_state("10:05", zero, "5000", "20"), clock_state("10:00", zero, "5000", "20"), "A")["admissible"])
        pos = {h: Fraction(1, 3) for h in (15, 30, 60, 120)}
        self.assertFalse(evolution_descriptor(clock_state("10:05", pos, "5000", "20"), clock_state("10:00", zero, "5000", "20"), "A")["admissible"])
        self.assertTrue(evolution_descriptor(clock_state("10:05", zero, "5000", "20"), clock_state("10:00", pos, "5000", "20"), "A")["admissible"])

    def test_gate_indicator_is_exact_inclusive_and_never_a_float_or_a_rounded_division(self):
        rng = random.Random(1105)
        hits = {True: 0, False: 0}
        for _ in range(3000):
            mae = Fraction(rng.randint(0, 60), rng.randint(1, 11))
            anchor = Fraction(rng.randint(1, 9000), rng.randint(1, 7))
            spot = Fraction(rng.randint(1, 9000), rng.randint(1, 7))
            isd = Fraction(rng.randint(1, 40), rng.randint(1, 5))
            limit = Fraction(rng.choice((40, 50, 80, 100)), 100)
            expected = mae * spot <= limit * isd * anchor
            self.assertEqual(path_passes(mae, anchor, spot, isd, limit), expected)
            hits[expected] += 1
        self.assertGreater(hits[True], 100)
        self.assertGreater(hits[False], 100)
        # exact boundary equality passes; one unit beyond it does not
        self.assertTrue(path_passes(Fraction(8), Fraction(100), Fraction(100), Fraction(20), Fraction(40, 100)))
        self.assertFalse(path_passes(Fraction(8) + Fraction(1, 10 ** 40), Fraction(100), Fraction(100), Fraction(20), Fraction(40, 100)))
        with self.assertRaises(ExactError):
            path_passes(Fraction(1), Fraction(0), Fraction(1), Fraction(1), Fraction(1))  # anchor must be positive


class Registry(unittest.TestCase):
    def test_scmp1_is_promoted_to_pcmp5_and_is_not_a_separate_registered_identity(self):
        from iracs.seqdecision_evaluation import SECONDARY_COMPARISONS, _registered_comparison
        pcmp5 = _registered_comparison("PCMP5")
        self.assertEqual((pcmp5.a, pcmp5.b, pcmp5.kind, pcmp5.primary), ("V03", "V01", "F", True))
        self.assertNotIn("SCMP1", {c.id for c in SECONDARY_COMPARISONS})
        with self.assertRaises(ValueError):
            _registered_comparison("SCMP1")  # promoted: registered once, as PCMP5

    def test_independent_core_hash_of_both_revisions_equals_the_registered_values_and_a_receipt_bound_to_the_superseded_core_is_refused(self):
        import importlib.util
        from iracs import s4_preflight
        spec = importlib.util.spec_from_file_location("ir011_s4_readiness_tool", ROOT / "strategies/iracs/tools/ir011_s4_readiness.py")
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        base = ROOT / "strategies/iracs/research/IR011-S1-protocol-preparation"
        amended = tool.independent_core_hash(base / "amendment-001")
        superseded = tool.independent_core_hash(base)
        self.assertEqual(amended, "aa0a236aeda22070db5df548eb9ad00e55330cfd27aa9e1387efdd381beda200")
        self.assertEqual(superseded, "0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967")
        self.assertEqual(json.loads((base / "amendment-001/core-manifest.json").read_text())["protocol_core_hash"], amended)
        self.assertEqual(json.loads((base / "core-manifest.json").read_text())["protocol_core_hash"], superseded)
        self.assertIn("protocol_core_hash: differs from the expected identity",
                      s4_preflight.binding_mismatches({"protocol_core_hash": superseded}, {"protocol_core_hash": amended}))


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


class Identities(unittest.TestCase):
    CORE = "aa0a236aeda22070db5df548eb9ad00e55330cfd27aa9e1387efdd381beda200"
    CAL = day_list(30)

    def independent_stream(self, core, tier, comparison, population, calendar, block, draws=10_000):
        cal = hashlib.sha256(("\n".join(calendar) + "\n").encode("utf-8")).hexdigest()
        payload = {"family": "IRACS-SEQDECISION-0.1", "protocol_core_hash": core, "tier": tier, "comparison_id": comparison,
                   "population_id": population, "calendar_hash": cal, "block_length": block, "n_draws": draws,
                   "method_id": METHOD_ID}
        return hashlib.sha256(canonical(payload)).hexdigest()

    def test_stream_identity_equals_the_independent_sm18_recomputation(self):
        self.assertEqual(PROTOCOL_FAMILY, "IRACS-SEQDECISION-0.1")
        for tier in ("EXPLORATORY", "CONFIRMATORY", "SYNTHETIC"):
            sid, payload = stream_identity(self.CORE, tier, "PCMP1", "FULL", self.CAL, 5)
            self.assertEqual(sid, self.independent_stream(self.CORE, tier, "PCMP1", "FULL", self.CAL, 5))
            self.assertEqual(set(payload), {"family", "protocol_core_hash", "tier", "comparison_id", "population_id",
                                            "calendar_hash", "block_length", "n_draws", "method_id"})

    def test_exploratory_and_confirmatory_identities_differ_by_tier_and_calendar_hash_and_never_coincide(self):
        other = day_list(31)
        ids = {(t, c): stream_identity(self.CORE, t, "PCMP1", "FULL", c, 5)[0]
               for t in ("EXPLORATORY", "CONFIRMATORY", "SYNTHETIC") for c in (self.CAL, other)}
        self.assertEqual(len(set(ids.values())), 6)
        self.assertNotEqual(calendar_hash(self.CAL), calendar_hash(other))
        self.assertEqual(calendar_hash(self.CAL), hashlib.sha256(("\n".join(self.CAL) + "\n").encode()).hexdigest())

    def test_stream_binds_the_core_hash_but_not_derived_identities_and_an_amendment_changes_every_stream(self):
        sid, payload = stream_identity(self.CORE, "EXPLORATORY", "PCMP1", "FULL", self.CAL, 5)
        for forbidden in ("traceability_matrix_hash", "stream_registry_hash", "receipt_hash", "registration_hash", "implementation_commit"):
            self.assertNotIn(forbidden, payload)
        superseded = "0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967"
        for comparison, population, block in (("PCMP1", "FULL", 5), ("PCMP3", "COMMON_SUPPORT", 5), ("PCMP5", "FULL_BLOCK10_SENSITIVITY", 10)):
            a = stream_identity(self.CORE, "EXPLORATORY", comparison, population, self.CAL, block)[0]
            b = stream_identity(superseded, "EXPLORATORY", comparison, population, self.CAL, block)[0]
            self.assertNotEqual(a, b)

    def test_calendar_must_be_ordered_unique_and_nonempty(self):
        for bad in ((), ("2026-01-02", "2026-01-01"), ("2026-01-01", "2026-01-01")):
            with self.assertRaises(ValueError):
                calendar_hash(bad)


if __name__ == "__main__":
    unittest.main()
