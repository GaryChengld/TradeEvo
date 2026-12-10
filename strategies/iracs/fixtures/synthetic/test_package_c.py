"""Synthetic-only C-S1 contract and independent verification fixtures."""
import unittest
import tempfile
import json
from pathlib import Path
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction

from iracs.package_c import (
    absolute_limits, adr_cell_pairs, adr_quantile, auc_discrimination_status, auc_interval, brier_bounds_by_date,
    calibration_in_large, choose_geometry, common_population, date_auc, date_weighted_auc,
    draw_indices, equal_date_brier, local_verdict,
    nslr, nslr_brier_cell_pairs, paired_relative_pinball, paired_two_side_relative_pinball,
    paired_two_side_brier, p90_coverage_by_cell, p90_guard, percentile, publish_geometry,
    realized_event, reliability_table, sensitivity_status, success_rate_bounds,
    outcome_completeness, reconcile_populations, nslr_record,
    support_disposition,
)
from iracs.package_c_reference import (auc_block_interval, calibration_block_interval,
                                       local_decision, paired_reduction, resamples,
                                       sensitivity_label)
from iracs.artifacts import read_verified


class PackageCSyntheticTest(unittest.TestCase):
    def test_reconciled_g_populations_and_local_path_provenance(self):
        day = "2026-07-01"
        keys = [(day, minute, "PCS") for minute in range(570, 576)]
        geometry = {key: {"state": "VALID", "ISD": "10"} for key in keys}
        forecasts = {(model, *key): {"state": "SUPPORTED"}
                     for model in ("R0", "REF", "REF-ALL") for key in keys}
        labels = {key: {"horizons": {h: {"state": "COMPLETE", "mae": "1"}
                                     for h in ("H15", "H30", "H60", "H120")}}
                  for key in keys}
        populations = reconcile_populations(keys, geometry, forecasts, labels, side="PCS")
        self.assertEqual([populations[g]["count"] for g in ("G0", "G1", "G2", "G3", "G4", "G5")],
                         [6, 6, 6, 6, 6, 6])
        paths = [{"pathIdentity": f"path-{i}", "anchor": "5000",
                  "horizons": {h: {"mae": "1"} for h in ("H15", "H30", "H60", "H120")}}
                 for i in range(2)]
        record = nslr_record(paths, "5000", "10", vector_version="IRACS-RLV-0.1",
                             support_identity="a" * 64, value_identity="b" * 64,
                             expected_path_identities=["path-0", "path-1"])
        self.assertEqual(record["J"], 2)
        self.assertEqual(record["marginalPassingCounts"], {"H15": 2, "H30": 2, "H60": 2, "H120": 2})
        self.assertEqual(record["orderedPathIdentities"], ["path-0", "path-1"])
        self.assertEqual(outcome_completeness(labels[keys[0]], "10")["classification"], "COMPLETE_TRUE")

    def test_combined_side_pc_estimand_uses_joint_date_stream(self):
        dates = [f"2026-07-{day:02d}" for day in range(1, 13)]
        sides = {}
        for side, factor in (("PCS", 1), ("CCS", 2)):
            sides[side] = {
                day: [(Fraction((i + 1) * factor, 100), Fraction((i + 2) * factor, 100))]
                for i, day in enumerate(dates)
            }
        # Side-specific eligibility is retained, while dates in both series use
        # one shared resample stream so same-date dependence is preserved.
        sides["PCS"].pop(dates[-1])
        result = paired_two_side_relative_pinball(
            sides, identity="PKC|SYNTHETIC|PC1|COMBINED", block=5, draws=80)
        calendar = sorted(set(sides["PCS"]) | set(sides["CCS"]))
        expected = []
        for indexes in draw_indices(len(calendar), 5,
                                    "PKC|SYNTHETIC|PC1|COMBINED|JOINT_PCS_CCS", 80):
            counts = {}
            for index in indexes:
                counts[calendar[index]] = counts.get(calendar[index], 0) + 1
            per_side = []
            for side, rows in sides.items():
                challenger = sum(float(rows[d][0][0]) * counts.get(d, 0) for d in rows)
                reference = sum(float(rows[d][0][1]) * counts.get(d, 0) for d in rows)
                per_side.append((reference - challenger) / reference)
            expected.append(sum(per_side) / 2)
        expected.sort()
        self.assertEqual(result["interval"], (expected[0], expected[-1]))
        self.assertEqual(result["sideDates"], {"PCS": 11, "CCS": 12})
        self.assertEqual(result["status"], "ASSESSABLE")

    def test_combined_pc3_pc4_brier_uses_joint_date_stream(self):
        dates = [f"2026-07-{day:02d}" for day in range(1, 13)]
        sides = {"PCS": {d: (Fraction(2 + i, 100), Fraction(3 + i, 100))
                          for i, d in enumerate(dates)},
                 "CCS": {d: (Fraction(3 + i, 120), Fraction(5 + i, 120))
                          for i, d in enumerate(dates)}}
        sides["CCS"].pop(dates[-1])
        result = paired_two_side_brier(sides, identity="PKC|SYNTHETIC|PC3", block=5, draws=80)
        self.assertEqual(result["sideDates"], {"PCS": 12, "CCS": 11})
        self.assertEqual(result["status"], "ASSESSABLE")
        self.assertEqual(result["identity"], "PKC|SYNTHETIC|PC3|JOINT_PCS_CCS")

    def test_shared_geometry_selector_protocol_fixture(self):
        fixture = json.loads((Path(__file__).parent / "package-c-geometry-protocol.json").read_text())
        self.assertEqual(fixture["schema"], "IRACS-GEOMETRY-SELECTOR-FIXTURE-0.1")
        from iracs.package_c import normalize_geometry_record
        for case in fixture["cases"]:
            actual = choose_geometry(case["side"], fixture["spot"], case["legs"])
            normalized = normalize_geometry_record({"state": actual["state"], "side": actual["side"],
                **{key: actual.get(key) for key in case["expected"] if key not in ("state", "side")}})
            self.assertEqual(normalized, case["expected"])

    def test_geometry_selects_exact_nearest_and_tie_breaks_farther_otm(self):
        legs = [
            {"strike": "4995", "price": "1.00"},
            {"strike": "4990", "price": "1.20"},
            {"strike": "4985", "price": "1.20"},
            {"strike": "4980", "price": "0.80"},
            {"strike": "4975", "price": "0.20"},
        ]
        result = choose_geometry("PCS", "5000", legs)
        self.assertEqual(result["state"], "VALID")
        self.assertEqual(result["shortStrike"], "4985")
        self.assertEqual(result["longStrike"], "4975")
        self.assertEqual(result["ISD"], "15")
        self.assertEqual(result["rawNetCredit"], "1.00")
        self.assertEqual(result["normalizedCredit"], "1.00")
        self.assertEqual(result["boundaryNormalization"], "NONE")

    def test_not_bracketed_and_bad_side_are_explicit(self):
        legs = [{"strike": "4995", "price": "0.50"}]
        self.assertEqual(choose_geometry("PCS", "5000", legs)["reason"], "NOT_BRACKETED")
        self.assertEqual(choose_geometry("PUT", "5000", legs)["state"], "INVALID")

    def test_ir003_credit_boundary_normalization_does_not_make_zero_credit_valid(self):
        near_zero = [{"strike": "4990", "price": "1.10"},
                     {"strike": "4985", "price": "0.90"},
                     {"strike": "4980", "price": "1.1000000000005"}]
        result = choose_geometry("PCS", "5000", near_zero)
        self.assertEqual(result["state"], "INVALID")
        self.assertEqual(result["reason"], "BAD_GEOMETRY")
        self.assertEqual(result["rawNetCredit"], "-5E-13")
        self.assertEqual(result["normalizedCredit"], "0")
        self.assertEqual(result["boundaryNormalization"], "TO_ZERO")

    def test_absolute_risk_limits_do_not_infer_breach_rates(self):
        self.assertEqual(absolute_limits("10"),
                         {"H15": "4.00", "H30": "5.00", "H60": "8.00", "H120": "10.00"})

    def test_side_specific_six_clock_population_cannot_borrow_opposite_side(self):
        days = ["2026-07-%02d" % i for i in range(1, 9)]
        geometry, forecasts, labels = {}, {}, {}
        models = ("R0", "REF")
        for day in days:
            for minute in range(600, 635, 5):
                for side in ("PCS", "CCS"):
                    key = (day, minute, side)
                    geometry[key] = {"state": "VALID"}
                    labels[key] = {"horizons": {h: {"state": "COMPLETE"} for h in ("H15", "H30", "H60", "H120")}}
                    for model in models:
                        forecasts[(model, *key)] = {"state": "SUPPORTED"}
        # Last side's last six clocks; opposite side remains fully present.
        for minute in range(600, 630, 5):
            geometry[(days[0], minute, "PCS")] = {"state": "UNKNOWN"}
        pcs = common_population(geometry, forecasts, labels, side="PCS", models=models)
        ccs = common_population(geometry, forecasts, labels, side="CCS", models=models)
        self.assertNotIn(days[0], {x[0] for x in pcs})
        self.assertIn(days[0], {x[0] for x in ccs})
        # Six clocks, not the other's clocks, qualify each date.
        self.assertEqual(len(pcs), 7 * 7)
        self.assertEqual(len(ccs), 8 * 7)

    def test_six_clock_cutoff_is_inclusive(self):
        geometry, forecasts, labels = {}, {}, {}
        models = ("R0", "REF")
        day = "2026-07-15"
        keys = [(day, minute, "CCS") for minute in range(600, 630, 5)]
        for key in keys:
            geometry[key] = {"state": "VALID"}
            labels[key] = {"horizons": {h: {"state": "COMPLETE"} for h in ("H15", "H30", "H60", "H120")}}
            for model in models:
                forecasts[(model, *key)] = {"state": "SUPPORTED"}
        self.assertEqual(len(common_population(geometry, forecasts, labels, side="CCS", models=models)), 6)
        geometry[keys[-1]] = {"state": "UNKNOWN"}
        self.assertEqual(common_population(geometry, forecasts, labels, side="CCS", models=models), [])

    def test_support_shortfall_is_local_inconclusive_not_exception(self):
        result = support_disposition([("2026-07-01", 600, "PCS")])
        self.assertEqual(result["status"], "INCONCLUSIVE")
        verdict = local_verdict(result, Fraction(1, 10), (Fraction(1, 20), Fraction(1, 5)), family="PC1")
        self.assertEqual(verdict[0], "INCONCLUSIVE")

    def test_exact_date_and_event_support_floors(self):
        dates = []
        for start in (date(2026, 4, 1), date(2026, 7, 1), date(2026, 10, 1)):
            dates.extend((start + timedelta(days=i)).isoformat() for i in range(20))
        keys = [(day, 600, "CCS") for day in dates]
        events = {day: [True if i < 15 else False] for i, day in enumerate(dates[:30])}
        result = support_disposition(keys, events=events)
        self.assertEqual(result["status"], "ASSESSABLE")
        self.assertEqual((result["dates"], result["julSepDates"], result["octNovDates"]), (60, 20, 20))
        # Repeated clocks cannot satisfy a distinct event-date floor.
        repeated_clock_events = {
            ("2026-07-01", minute): True for minute in range(600, 700, 5)
        } | {
            ("2026-07-02", minute): False for minute in range(600, 700, 5)
        }
        repeated = support_disposition(keys, events=repeated_clock_events)
        self.assertIn("INSUFFICIENT_EVENTS", repeated["reasons"])

    def test_primary_verdict_boundaries_are_local_and_frozen(self):
        support = {"status": "ASSESSABLE", "reasons": []}
        accepted = local_verdict(support, Fraction(1, 40), (Fraction(1, 100), Fraction(1, 10)),
                                 family="PC1", points_estimate=Fraction(1, 100),
                                 july=Fraction(1, 100), october=Fraction(1, 100),
                                 all_model=Fraction(1, 100), block10_lower=Fraction(1, 100))
        harm = local_verdict(support, Fraction(-1, 100), (Fraction(-1, 10), Fraction(-1, 100)),
                             family="PC3")
        insufficient_guards = local_verdict(support, Fraction(3, 100), (Fraction(1, 100), Fraction(1, 10)),
                                            family="PC1", points_estimate=Fraction(1, 100),
                                            july=Fraction(1, 100), october=Fraction(1, 100),
                                            all_model=Fraction(1, 100), block10_lower=Fraction(1, 100),
                                            p90_guard_status="BLOCK")
        self.assertEqual(accepted[0], "PASS")
        self.assertEqual(harm, ("FAIL", ("HARM",)))
        self.assertEqual(insufficient_guards[0], "INCONCLUSIVE")
        self.assertEqual(local_decision("ASSESSABLE", 0.025, (0.01, 0.10), "PC1",
                                        july=0.01, october=0.01, all_model=0.01,
                                        block10_lower=0.01, points_estimate=0.01), "PASS")
        self.assertEqual(local_decision("ASSESSABLE", -0.01, (-0.10, -0.01), "PC3"), "FAIL")
        self.assertEqual(local_decision("INCONCLUSIVE", 0.04, (0.01, 0.10), "PC1"), "INCONCLUSIVE")

    def test_exact_adr_nslr_and_partial_proven_failure(self):
        self.assertEqual(adr_quantile("100", "5000", "10"), Decimal("5"))
        path = {"anchor": "5000", "horizons": {
            h: {"state": "COMPLETE", "mae": "0"} for h in ("H15", "H30", "H60", "H120")}}
        paths = [path, path]
        result = nslr(paths, "5000", "10", expected_n=2)
        self.assertEqual(result["probability"], {"numerator": 2, "denominator": 2})
        self.assertIs(realized_event(path, "10"), True)
        partial = {"anchor": "5000", "horizons": dict(path["horizons"])}
        partial["horizons"]["H15"] = {"state": "PARTIAL", "observedMae": "4.01"}
        self.assertIs(realized_event(partial, "10"), False)
        partial["horizons"]["H15"] = {"state": "PARTIAL", "observedMae": "4.00"}
        self.assertIsNone(realized_event(partial, "10"))
        # Values beyond the ambient Decimal context still obey the exact inclusive limit.
        just_over = {"anchor": "5000", "horizons": dict(path["horizons"])}
        just_over["horizons"]["H15"] = {
            "state": "COMPLETE", "mae": "4.0000000000000000000000000000000000000001"
        }
        self.assertEqual(nslr([just_over], "5000", "10")["J"], 0)
        self.assertIs(realized_event(just_over, "10"), False)
        self.assertEqual(nslr(paths, "5000", "10"),
                         dict(zip(("J", "n"), (2, 2))) | {"probability": {"numerator": 2, "denominator": 2}})
        from iracs.package_c_reference import joint_path_count
        self.assertEqual(joint_path_count(paths, "5000", "10"), (2, 2))
        self.assertEqual(joint_path_count([just_over], "5000", "10"), (0, 1))

    def test_equal_date_auc_midrank_and_brier_weighting(self):
        self.assertEqual(date_auc([(Fraction(1, 2), True), (Fraction(1, 2), False)]), Fraction(1, 2))
        from iracs.package_c_reference import auc_per_day
        auc_rows = [(Fraction(1, 2), True), (Fraction(1, 2), False)]
        self.assertEqual(date_auc(auc_rows), auc_per_day(auc_rows))
        by_date = {"d1": [(Fraction(9, 10), True), (Fraction(1, 10), False)],
                   "d2": [(Fraction(1, 2), True)]}
        self.assertEqual(date_weighted_auc(by_date), (Fraction(1), 1, 2))
        brier_score, date_scores = equal_date_brier({
            "d1": [({"numerator": 1, "denominator": 2}, True)],
            "d2": [({"numerator": 0, "denominator": 1}, False)]})
        self.assertEqual(brier_score, Fraction(1, 8))
        self.assertEqual(len(date_scores), 2)

    def test_calibration_unknown_bounds_and_reliability_bands(self):
        probabilities = {"d1": [{"numerator": 1, "denominator": 2},
                                 {"numerator": 9, "denominator": 10}],
                         "d2": [{"numerator": 0, "denominator": 1}]}
        events = {"d1": [True, None], "d2": [False]}
        rates = success_rate_bounds(events)
        self.assertEqual((rates["lower"], rates["upper"]), (Fraction(1, 4), Fraction(1, 2)))
        bounds = brier_bounds_by_date(probabilities, events)
        self.assertLess(bounds["lower"], bounds["upper"])
        self.assertEqual((bounds["complete"], bounds["unknown"]), (2, 1))
        calibration = calibration_in_large(probabilities, events, identity="PKC|SYNTHETIC|CAL|PCS|5",
                                           block=2, draws=25)
        self.assertEqual(calibration["status"], "ASSESSABLE")
        self.assertEqual(calibration["calibrationStatus"], "CONSERVATIVE")
        independent_calibration = calibration_block_interval(
            probabilities, events, "PKC|SYNTHETIC|CAL|PCS|5", 2, 25)
        self.assertEqual(calibration["estimate"], independent_calibration["estimate"])
        self.assertEqual(calibration["interval"], independent_calibration["interval"])
        self.assertEqual(calibration["counts"]["complete"], independent_calibration["complete"])
        self.assertEqual(calibration["counts"]["unknown"], independent_calibration["unknown"])
        table = reliability_table([("d1", {"numerator": 1, "denominator": 2}, True),
                                   ("d2", {"numerator": 1, "denominator": 1}, None)])
        self.assertEqual(table[1]["count"], 1)
        self.assertEqual(table[-1]["unknown"], 1)
        self.assertEqual(table[-1]["distinctDates"], 1)
        self.assertEqual(auc_discrimination_status((Fraction(3, 5), Fraction(4, 5))),
                         "DISCRIMINATION_SUPPORTED")
        self.assertEqual(auc_discrimination_status(None), "INCONCLUSIVE")
        multi_day_auc = {f"a{i:02}": [(Fraction(9, 10), True), (Fraction(1, 10), False)]
                         for i in range(12)}
        evaluated_auc = auc_interval(multi_day_auc, identity="PKC|SYNTHETIC|AUC|5", draws=50)
        oracle_auc = auc_block_interval(multi_day_auc, "PKC|SYNTHETIC|AUC|5", 5, 50)
        self.assertEqual(evaluated_auc["estimate"], oracle_auc["estimate"])
        self.assertEqual(evaluated_auc["interval"], oracle_auc["interval"])
        self.assertEqual(evaluated_auc["degenerateDraws"], oracle_auc["degenerate"])

    def test_adr_and_nslr_comparisons_use_side_specific_common_keys(self):
        key = ("2026-07-01", 600, "PCS")
        geometry = {key: {"state": "VALID", "ISD": "10"}}
        labels = {key: {"anchor": "5000", "horizons": {
            h: {"state": "COMPLETE", "mae": "0", "bp": "0"}
            for h in ("H15", "H30", "H60", "H120")}}}
        forecasts = {}
        for model, value in (("R0", "1"), ("REF", "2")):
            forecasts[(model, *key)] = {"state": "SUPPORTED", "quantiles": {
                h: {str(level): {"bp": value} for level in (80, 90)}
                for h in ("H15", "H30", "H60", "H120")}}
        losses = adr_cell_pairs([key], forecasts, labels, geometry, challenger="R0", reference="REF")
        self.assertEqual(len(losses[key[0]]), 8)
        self.assertTrue(all(candidate < reference for candidate, reference in losses[key[0]]))
        probabilities = {("R0", *key): {"numerator": 1, "denominator": 2},
                         ("REF", *key): {"numerator": 0, "denominator": 1}}
        brier_pairs = nslr_brier_cell_pairs([key], probabilities, labels, geometry,
                                            challenger="R0", reference="REF")
        self.assertLess(brier_pairs[key[0]][0][0], brier_pairs[key[0]][0][1])

    def test_frozen_resample_stream_matches_independent_oracle(self):
        identity = "PKC|PRIMARY|PC1|PCS|ADR|H15-P80|5"
        left = list(draw_indices(23, 5, identity, 75))
        right = list(resamples(23, 5, identity, 75))
        self.assertEqual(left, right)
        self.assertEqual(left, list(draw_indices(23, 5, identity, 75)))

    def test_paired_loss_independent_reproduction_and_degenerate_draws(self):
        start = date(2026, 4, 1)
        observations = {}
        for i in range(23):
            day = (start + timedelta(days=i)).isoformat()
            # Fixed positive reference scale; challenger has a known lower loss.
            observations[day] = [(Fraction(i % 4 + 1, 10), Fraction(i % 4 + 2, 10))]
        identity = "PKC|PRIMARY|PC1|PCS|ADR|H15-P80|5"
        actual = paired_relative_pinball(observations, identity=identity, block=5, draws=200)
        independent = paired_reduction(observations, identity, 5, 200)
        self.assertEqual(actual["estimate"], independent["estimate"])
        self.assertEqual(actual["interval"], independent["interval"])
        self.assertEqual(actual["degenerateDraws"], independent["degenerate"])
        zero = {day: [(Fraction(1), Fraction(0))] for day in observations}
        self.assertEqual(paired_relative_pinball(zero, identity=identity, draws=10)["reason"],
                         "DEGENERATE_REFERENCE")

    def test_pc1_pc4_family_interval_uses_one_over_80_bonferroni_tails(self):
        start = date(2026, 4, 1)
        observations = {}
        for i in range(23):
            day = (start + timedelta(days=i)).isoformat()
            observations[day] = [(Fraction(i + 1, 20), Fraction(i + 2, 20))]
        identity = "PKC|PRIMARY|PC1|PCS|ADR|H15-P80|5"
        actual = paired_relative_pinball(observations, identity=identity, block=5, draws=200)
        samples = []
        days = sorted(observations)
        for indexes in draw_indices(len(days), 5, identity, 200):
            c = sum(float(observations[days[index]][0][0]) for index in indexes)
            r = sum(float(observations[days[index]][0][1]) for index in indexes)
            samples.append((r - c) / r)
        ordered = sorted(samples)
        self.assertEqual(actual["interval"],
                         (percentile(ordered, Fraction(1, 80)),
                          percentile(ordered, Fraction(79, 80), upper=True)))
        independent = paired_reduction(observations, identity, 5, 200)
        self.assertEqual(actual["interval"], independent["interval"])

    def test_auc_bootstrap_preserves_degenerate_draws(self):
        by_date = {f"d{i:02}": ([(Fraction(9, 10), True), (Fraction(1, 10), False)]
                                 if i == 0 else [(Fraction(1), True)]) for i in range(12)}
        result = auc_interval(by_date, identity="PKC|PRIMARY|PC3|PCS|AUC|5", draws=500)
        self.assertEqual(result["status"], "INCONCLUSIVE")
        self.assertEqual(result["reason"], "DEGENERATE_RESAMPLES")
        self.assertIsNone(result["interval"])
        self.assertGreater(result["degenerateDraws"], 0)

    def test_p90_guard_and_sensitivity_labels_are_frozen(self):
        self.assertEqual(p90_guard("UNDERSTATED", 0.90, 0.90)["status"], "BLOCK")
        self.assertEqual(p90_guard("SUSPECTED", 0.90, 0.90)["status"], "WARNING")
        self.assertEqual(p90_guard("ADEQUATE", 0.86, 0.90)["status"], "BLOCK")
        self.assertEqual(p90_guard("INSUFFICIENT_SUPPORT", None, 0.90)["status"], "INCONCLUSIVE")
        self.assertEqual(sensitivity_status(Fraction(3, 100), Fraction(4, 100), True),
                         "CONFIGURATION-ROBUST")
        self.assertEqual(sensitivity_status(Fraction(3, 100), Fraction(1, 100), True),
                         "CONFIGURATION-SENSITIVE")
        self.assertEqual(sensitivity_status(Fraction(3, 100), None, True), "UNAVAILABLE")
        self.assertEqual(sensitivity_status(Fraction(3, 100), Fraction(4, 100), False),
                         "INSUFFICIENT_SUPPORT")
        self.assertEqual(sensitivity_label(Fraction(3, 100), Fraction(4, 100), True),
                         "CONFIGURATION-ROBUST")
        self.assertEqual(sensitivity_label(Fraction(3, 100), Fraction(1, 100), True),
                         "CONFIGURATION-SENSITIVE")
        self.assertEqual(sensitivity_label(Fraction(3, 100), None, True), "UNAVAILABLE")

    def test_p90_coverage_uses_exact_inclusive_and_strict_boundary(self):
        keys, forecasts, labels = [], {}, {}
        for index in range(5):
            key = (f"2026-07-0{index + 1}", 600, "PCS")
            keys.append(key)
            labels[key] = {"anchor": "5000", "horizons": {
                h: {"state": "COMPLETE", "mae": "1", "bp": "2.0"}
                for h in ("H15", "H30", "H60", "H120")}}
            forecasts[("R0", *key)] = {"n": 30, "quantiles": {
                h: {"90": {"rank": 28, "anchor": "5000", "mae": "1", "bp": "2.0"}}
                for h in ("H15", "H30", "H60", "H120")}}
        result = p90_coverage_by_cell(keys, forecasts, labels, model="R0")
        self.assertEqual(result["aggregate"]["inclusive"], 1.0)
        self.assertEqual(result["aggregate"]["strict"], 0.0)
        self.assertEqual(result["boundaryDisagreements"], 0)

    def test_synthetic_geometry_publication_uses_existing_immutable_writer(self):
        with tempfile.TemporaryDirectory(prefix="iracs-pkc-synthetic-") as root:
            row = {"schema": "IRACS-CANDIDATE-GEOMETRY-0.1", "day": "SYNTHETIC-01", "minute": 600,
                   "side": "PCS", "sessionEligibility": "ELIGIBLE", "state": "VALID", "reason": "OK", "spot": "5000",
                   "shortStrike": "4990", "longStrike": "4980", "shortPremium": "1.2",
                   "longPremium": "0.2", "rawNetCredit": "1", "normalizedCredit": "1",
                   "boundaryNormalization": "NONE", "ISD": "10", "targetDeviation": "0.1",
                   "observationContract": "SYNTHETIC", "pricingConfigIdentity": "SYNTHETIC-CONFIG",
                   "pricerIdentity": "EXISTING-JAVA-PRICER"}
            identity = publish_geometry(root, [row], lineage="SYNTHETIC-ONLY")
            _, rows = read_verified(root, identity, row["schema"], key_fields=("day", "minute", "side"))
            self.assertEqual(rows, [row])
            with self.assertRaisesRegex(ValueError, "outcome field"):
                publish_geometry(root, [row | {"mae": "5"}], lineage="SYNTHETIC-ONLY")


if __name__ == "__main__":
    unittest.main()
