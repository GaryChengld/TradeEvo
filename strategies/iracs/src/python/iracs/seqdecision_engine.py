"""Synthetic-only S2 orchestration; no filesystem data adapters or real inputs."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from typing import Any, Iterable, Mapping

from .seqdecision_config import validate_engine_config
from .seqdecision_evaluation import (
    PRIMARY_COMPARISONS, SECONDARY_COMPARISONS, Comparison, DateResult,
    classify_outcome, date_level_metrics, evaluate_comparison, join_outcomes, seal_decisions,
)
from .seqdecision_inputs import ClockState
from .seqdecision_policy import CLOCKS, VARIANT_BY_ID, VARIANTS, DayInput, evaluate_variant
from .seqdecision_protocol import validate_synthetic_receipt


def make_synthetic_receipt(registration: Mapping[str, Any]) -> dict[str, Any]:
    from hashlib import sha256
    from .seqdecision_protocol import canonical_json_bytes
    return {
        "schema": "IRACS-SEQDECISION-0.1-SYNTHETIC-RECEIPT-1",
        "receipt_class": "SYNTHETIC_S2",
        "data_tier": "SYNTHETIC",
        "scope": "S2_SYNTHETIC_IMPLEMENTATION_AND_VERIFICATION",
        "protocol_core_hash": registration["protocol_core_hash"],
        "registration_hash": sha256(canonical_json_bytes(registration)).hexdigest(),
        "historical_access": False,
        "scoring_tier": "SYNTHETIC_ONLY",
        "owner_authorized": True,
        "authorization_source": "registered owner instruction, S2 synthetic scope",
    }


def structural_preflight(day_inputs: Iterable[DayInput], config: Mapping[str, Any],
                         registration: Mapping[str, Any], receipt: Mapping[str, Any]) -> dict[str, Any]:
    """Validate only synthetic identities and schemas; this function has no outcomes argument."""
    cfg = validate_engine_config(config, registration)
    validate_synthetic_receipt(receipt, registration)
    data = tuple(day_inputs)
    if not data:
        raise ValueError("synthetic preflight requires at least one invented date")
    calendar = data[0].calendar
    if calendar != tuple(sorted(set(calendar))) or any(item.calendar != calendar for item in data):
        raise ValueError("synthetic dates must share one unique ascending calendar")
    if tuple(item.day for item in data) != calendar:
        raise ValueError("day inputs must appear once in exact calendar order")
    expected = {(clock, side, model) for clock in CLOCKS for side in ("PCS", "CCS")
                for model in ("R0", "REF", "RALL")}
    record_count = 0
    taxonomy_counts: dict[str, int] = {}
    for day_input in data:
        if set(day_input.states) != expected:
            raise ValueError(f"synthetic state grid is incomplete for {day_input.day}")
        for key, state in day_input.states.items():
            if (key != (state.clock, state.side, state.predictor) or state.day != day_input.day or
                    state.clock not in CLOCKS or state.side not in {"PCS", "CCS"}):
                raise ValueError("state key/date/clock/side identity mismatch")
            record_count += 1
            status = state.taxonomy_state or "AVAILABLE"
            taxonomy_counts[status] = taxonomy_counts.get(status, 0) + 1
    return {
        "status": "PASS",
        "tier": "SYNTHETIC",
        "protocol_core_hash": cfg["protocol_core_hash"],
        "registration_hash": cfg["registration_hash"],
        "calendar_dates": len(calendar),
        "state_records": record_count,
        "expected_state_records": len(calendar) * len(expected),
        "taxonomy_counts": dict(sorted(taxonomy_counts.items())),
        "outcome_fields_opened": False,
        "scoring_started": False,
        "result_artifacts_created": False,
    }


def _exact_fraction(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, Fraction):
        return f"{value.numerator}/{value.denominator}"
    return str(value)


def _jsonable(value: Any) -> Any:
    if isinstance(value, Fraction):
        return _exact_fraction(value)
    if isinstance(value, tuple):
        return [_jsonable(x) for x in value]
    if isinstance(value, list):
        return [_jsonable(x) for x in value]
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    return value


def _support_mask(comparison: Comparison, day_inputs: tuple[DayInput, ...], kind: str) -> tuple[bool, ...]:
    def supported(variant_id: str, day_input: DayInput) -> bool:
        variant = VARIANT_BY_ID[variant_id]
        if variant.predictor is None:
            return any(s.geometry_valid for (clock, _side, _model), s in day_input.states.items()
                       if clock in CLOCKS)
        return any(state.causal_available and state.geometry_valid
                   for (clock, _side, model), state in day_input.states.items()
                   if clock in CLOCKS and model == variant.predictor)
    a_supported = tuple(supported(comparison.a, d) for d in day_inputs)
    b_supported = tuple(supported(comparison.b, d) for d in day_inputs)
    if kind == "A":
        return a_supported
    if kind == "B":
        return b_supported
    if kind == "COMMON":
        return tuple(a and b for a, b in zip(a_supported, b_supported))
    raise ValueError("unknown support population")


def _hindsight_diagnostic(day_inputs: tuple[DayInput, ...], outcomes: Mapping,
                          outcome_limits: Mapping[int | str, Any],
                          rows_by_variant: Mapping[str, tuple[DateResult, ...]]) -> dict[str, Any]:
    """Outcome-dependent diagnostic run only after the decisions-only seal."""
    dates = {}
    for variant_id, rows in rows_by_variant.items():
        missed = []
        for row, day_input in zip(rows, day_inputs):
            if row.action != "NO_TRADE":
                continue
            safe_candidates = []
            for clock in CLOCKS:
                for side in ("PCS", "CCS"):
                    geometry = [state for (c, s, _), state in day_input.states.items()
                                if c == clock and s == side and state.geometry_valid]
                    if not geometry:
                        continue
                    state = geometry[0]
                    label = classify_outcome(state.isd, outcomes.get((row.day, clock, side)), outcome_limits)
                    if label == "SAFE":
                        safe_candidates.append((clock, side))
            missed.append({"date": row.day, "safe_geometry_candidates": len(safe_candidates),
                           "earliest_safe_clock": safe_candidates[0][0] if safe_candidates else None})
        dates[variant_id] = missed
    return {"label": "NON-EXECUTABLE", "used_for_policy_or_verdict": False,
            "description": "Synthetic hindsight diagnostic only; never a decision input.",
            "by_variant": dates}


def run_synthetic(
    day_inputs: Iterable[DayInput],
    outcomes: Mapping[tuple[str, str, str], Any],
    config: Mapping[str, Any],
    registration: Mapping[str, Any],
    receipt: Mapping[str, Any],
    guard_statuses: Mapping[str, Mapping[str, str]],
) -> dict[str, Any]:
    """Run the shared evaluator only on invented inputs under an S2 receipt."""
    data = tuple(day_inputs)
    cfg = validate_engine_config(config, registration)
    preflight = structural_preflight(data, cfg, registration, receipt)
    variants = tuple(VARIANT_BY_ID[variant_id] for variant_id in cfg["variant_ids"])
    outcome_limits = {int(h): value for h, value in cfg["risk_limits"].items()}
    pass_tail = tuple(int(x) for x in cfg["pass_tail"].split("/"))
    fail_tail = tuple(int(x) for x in cfg["fail_tail"].split("/"))
    secondary_tail = tuple(int(x) for x in cfg["secondary_two_sided_tail"].split("/"))
    margins = {"type_i": cfg["primary_type_i_margins"],
               "type_f": cfg["primary_type_f_margins"]}
    eval_settings = {
        "n_draws": cfg["bootstrap_draws"], "pass_tail": pass_tail,
        "fail_tail": fail_tail, "secondary_tail": secondary_tail,
        "support_floors": cfg["support_floors"], "margins": margins,
        "guard_required": cfg["guard_status_required"],
    }
    calendar = data[0].calendar
    decisions = []
    for item in data:
        for variant in variants:
            decisions.append(evaluate_variant(variant, item))
    decision_bundle = seal_decisions(
        calendar, decisions, registration["protocol_core_hash"],
        receipt["registration_hash"],
    )
    rows_by_variant = join_outcomes(
        decision_bundle, outcomes, registration["protocol_core_hash"],
        receipt["registration_hash"], outcome_limits,
    )
    primary = {
        comparison.id: evaluate_comparison(
            comparison, rows_by_variant, calendar, registration["protocol_core_hash"],
            guard_statuses, block_length=cfg["block_lengths"]["primary"],
            population_id="FULL", **eval_settings)
        for comparison in PRIMARY_COMPARISONS
    }
    primary_block10 = {
        comparison.id: evaluate_comparison(
            comparison, rows_by_variant, calendar, registration["protocol_core_hash"],
            guard_statuses, block_length=cfg["block_lengths"]["sensitivity"],
            population_id="FULL_BLOCK10_SENSITIVITY", **eval_settings)
        for comparison in PRIMARY_COMPARISONS
    }
    for comparison in PRIMARY_COMPARISONS:
        verdict5 = primary[comparison.id].get("verdict")
        verdict10 = primary_block10[comparison.id].get("verdict")
        primary[comparison.id]["block10_sensitivity"] = (
            "BLOCK_SENSITIVE" if verdict5 != verdict10 else "NOT_BLOCK_SENSITIVE")
    secondary = {}
    for comparison in SECONDARY_COMPARISONS:
        secondary[comparison.id] = evaluate_comparison(
            comparison, rows_by_variant, calendar, registration["protocol_core_hash"],
            guard_statuses, block_length=cfg["block_lengths"]["primary"],
            population_id="FULL", **eval_settings)

    # Side-restricted analyses are derived runs; they do not expand the 26 variants.
    for variant_id in ("V03", "V06"):
        variant = VARIANT_BY_ID[variant_id]
        for side in ("PCS", "CCS"):
            restricted = [evaluate_variant(variant, item, forced_side=side) for item in data]
            p1 = [evaluate_variant(VARIANT_BY_ID["V01"], item, forced_side=side) for item in data]
            combined = [*restricted, *p1]
            bundle = seal_decisions(
                calendar, combined, registration["protocol_core_hash"], receipt["registration_hash"],
                expected_variant_ids=(variant_id, "V01"))
            derived_rows = join_outcomes(bundle, outcomes, registration["protocol_core_hash"],
                                         receipt["registration_hash"], outcome_limits)
            comp = Comparison(f"SCMP11-{variant_id}-{side}", variant_id, "V01", "F", False)
            secondary[comp.id] = evaluate_comparison(
                comp, derived_rows, calendar, registration["protocol_core_hash"],
                guard_statuses, block_length=cfg["block_lengths"]["primary"],
                population_id=f"SIDE_{side}", **eval_settings)

    # Required supported and common-support views for every primary comparison.
    for comparison in PRIMARY_COMPARISONS:
        for pop_id, mask_kind in (("SUPPORTED_A", "A"), ("SUPPORTED_B", "B"),
                                  ("COMMON_SUPPORT", "COMMON")):
            secondary[f"SCMP13-{comparison.id}-{pop_id}"] = evaluate_comparison(
                Comparison(f"SCMP13-{comparison.id}-{pop_id}", comparison.a,
                           comparison.b, comparison.kind, False),
                rows_by_variant, calendar, registration["protocol_core_hash"], guard_statuses,
                block_length=cfg["block_lengths"]["primary"], population_id=pop_id,
                population_mask=_support_mask(comparison, data, mask_kind), **eval_settings)
    # Registered month splits are descriptive only.
    for comparison in PRIMARY_COMPARISONS:
        for month in sorted({day[5:7] for day in calendar}):
            mask = tuple(day[5:7] == month for day in calendar)
            if any(mask):
                secondary[f"SCMP14-{comparison.id}-MONTH-{month}"] = evaluate_comparison(
                    Comparison(f"SCMP14-{comparison.id}-MONTH-{month}", comparison.a,
                               comparison.b, comparison.kind, False),
                    rows_by_variant, calendar, registration["protocol_core_hash"], guard_statuses,
                    block_length=cfg["block_lengths"]["primary"], population_id=f"MONTH_{month}",
                    population_mask=mask, **eval_settings)
    estimands = {variant: {
        "adverse": _jsonable(date_level_metrics(rows, "ADVERSE")),
        "favourable": _jsonable(date_level_metrics(rows, "FAVOURABLE")),
        "safe_entries": sum(r.action == "ENTER" and r.outcome == "SAFE" for r in rows),
        "unsafe_entries": sum(r.action == "ENTER" and r.outcome == "UNSAFE" for r in rows),
        "unknown_entries": sum(r.action == "ENTER" and r.outcome == "UNKNOWN" for r in rows),
        "date_count": len(rows),
    } for variant, rows in rows_by_variant.items()}
    decision_records = decision_bundle["body"]["records"]
    clock_distribution = {variant: {
        clock: sum(row.action == "ENTER" and row.clock == clock for row in rows)
        for clock in CLOCKS
    } for variant, rows in rows_by_variant.items()}
    taxonomy_counts: dict[str, dict[str, int]] = {}
    for variant in variants:
        counts: dict[str, int] = {}
        for decision in decision_records:
            if decision["variant_id"] == variant.id:
                reason = decision["reason"] or ("ENTER" if decision["action"] == "ENTER" else decision["action"])
                counts[reason] = counts.get(reason, 0) + 1
        taxonomy_counts[variant.id] = dict(sorted(counts.items()))
    support_populations = {comparison.id: {
        "supported_A": sum(_support_mask(comparison, data, "A")),
        "supported_B": sum(_support_mask(comparison, data, "B")),
        "common_support": sum(_support_mask(comparison, data, "COMMON")),
        "full_calendar": len(calendar),
    } for comparison in PRIMARY_COMPARISONS}
    date_results = {variant: [{
        "date": row.day, "decision": row.decision_tuple, "outcome": row.outcome,
        "entry_isd": row.entry_isd, "reason": row.reason,
    } for row in rows] for variant, rows in rows_by_variant.items()}
    return _jsonable({
        "schema": "IRACS-SEQDECISION-0.1-SYNTHETIC-RESULT-1",
        "data_tier": "SYNTHETIC",
        "protocol_core_hash": registration["protocol_core_hash"],
        "registration_hash": receipt["registration_hash"],
        "calendar": list(calendar),
        "preflight": preflight,
        "decision_seal_sha256": decision_bundle["payload_sha256"],
        "decision_record_count": len(decision_bundle["body"]["records"]),
        "decision_records": decision_records,
        "date_results": date_results,
        "date_level_estimands": estimands,
        "entry_clock_distribution": clock_distribution,
        "taxonomy_reason_counts": taxonomy_counts,
        "support_population_counts": support_populations,
        "non_executable_hindsight_diagnostic": _hindsight_diagnostic(data, outcomes,
                                                                      outcome_limits, rows_by_variant),
        "primary_comparisons": _jsonable(primary),
        "primary_block10_sensitivity": _jsonable(primary_block10),
        "secondary_comparisons": _jsonable(secondary),
        "guard_statuses": {k: dict(v) for k, v in guard_statuses.items()},
        "delay5": "NOT_ASSESSABLE",
        "configuration_robustness": "NOT_ASSESSABLE",
        "historical_access": False,
        "historical_scoring": False,
    })

