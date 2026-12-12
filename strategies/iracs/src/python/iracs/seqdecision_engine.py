"""Synthetic-only S2 orchestration; no filesystem data adapters or real inputs."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from typing import Any, Callable, Iterable, Mapping

from .seqdecision_config import validate_engine_config
from .seqdecision_evaluation import (
    COMBINED_EFFECT_LABEL, PRIMARY_COMPARISONS, SECONDARY_COMPARISONS, Comparison, DateResult,
    classify_outcome, date_level_metrics, evaluate_comparison, join_outcomes, seal_decisions, tier_labels,
)
from .seqdecision_inputs import ClockState, HORIZONS, QUANTILE_LEVELS
from .seqdecision_policy import CLOCKS, VARIANT_BY_ID, VARIANTS, DayInput, evaluate_variant
from .seqdecision_protocol import validate_synthetic_receipt
from .seqdecision_resampler import draw_indices, stream_identity


def stream_registry_key(comparison_id: str, population_id: str, block_length: int,
                        n_draws: int = 10_000) -> str:
    return f"{comparison_id}|{population_id}|{block_length}|{n_draws}"


def build_stream_registry(protocol_core_hash: str, calendar: tuple[str, ...], tier: str = "SYNTHETIC") -> dict[str, str]:
    streams: dict[str, str] = {}

    def add(comparison_id: str, population_id: str, block_length: int) -> None:
        sid, _ = stream_identity(protocol_core_hash, tier, comparison_id,
                                 population_id, calendar, block_length, 10_000)
        streams[stream_registry_key(comparison_id, population_id, block_length)] = sid

    for comparison in PRIMARY_COMPARISONS:
        add(comparison.id, "FULL", 5)
        add(comparison.id, "FULL_BLOCK10_SENSITIVITY", 10)
        for population in ("SUPPORTED_A", "SUPPORTED_B", "COMMON_SUPPORT"):
            add(f"SCMP13-{comparison.id}-{population}", population, 5)
        for month in sorted({day[5:7] for day in calendar}):
            add(f"SCMP14-{comparison.id}-MONTH-{month}", f"MONTH_{month}", 5)
    for comparison in SECONDARY_COMPARISONS:
        add(comparison.id, "FULL", 5)
    for variant_id in ("V03", "V06"):
        source_comparison = "PCMP5" if variant_id == "V03" else "SCMP2"
        for side in ("PCS", "CCS"):
            add(f"SCMP11-{variant_id}-{side}", f"SIDE_{side}", 5)
    return streams


def make_synthetic_receipt(registration: Mapping[str, Any],
                           calendar: tuple[str, ...] | None = None) -> dict[str, Any]:
    from hashlib import sha256
    from .seqdecision_protocol import canonical_json_bytes
    receipt = {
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
    if calendar is not None:
        receipt["stream_registry"] = build_stream_registry(
            registration["protocol_core_hash"], tuple(calendar))
    return receipt


def structural_preflight(day_inputs: Iterable[DayInput], config: Mapping[str, Any],
                         registration: Mapping[str, Any], receipt: Mapping[str, Any]) -> dict[str, Any]:
    """Validate only synthetic identities and schemas; this function has no outcomes argument."""
    cfg = validate_engine_config(config, registration)
    validate_synthetic_receipt(receipt, registration)
    return preflight_day_inputs(tuple(day_inputs), cfg, receipt.get("stream_registry"), "SYNTHETIC")


def preflight_day_inputs(data: tuple[DayInput, ...], cfg: Mapping[str, Any], stream_registry: Mapping[str, str] | None,
                         tier: str) -> dict[str, Any]:
    """Structural grid, identity and quantile-schema checks. No outcomes argument. Shared by the synthetic S2 path and the S4 path."""
    if not data:
        raise ValueError("synthetic preflight requires at least one invented date")
    calendar = data[0].calendar
    if calendar != tuple(sorted(set(calendar))) or any(item.calendar != calendar for item in data):
        raise ValueError("synthetic dates must share one unique ascending calendar")
    if tuple(item.day for item in data) != calendar:
        raise ValueError("day inputs must appear once in exact calendar order")
    expected_stream_registry = build_stream_registry(cfg["protocol_core_hash"], calendar, tier)
    if stream_registry != expected_stream_registry:
        raise ValueError("receipt stream registry is absent or does not match recomputed identities")
    expected = {(clock, side, model) for clock in CLOCKS for side in ("PCS", "CCS")
                for model in ("R0", "REF", "RALL")}
    record_count = 0
    taxonomy_counts: dict[str, int] = {}
    capability_by_predictor = None
    for day_input in data:
        if set(day_input.states) != expected:
            raise ValueError(f"synthetic state grid is incomplete for {day_input.day}")
        capability = (day_input.exact_quantile_capability if day_input.exact_quantile_capability is not None
                      else {"R0": True, "REF": True, "RALL": True})
        if set(capability) != {"R0", "REF", "RALL"} or any(type(value) is not bool for value in capability.values()):
            raise ValueError("exact-quantile artifact capability must declare each registered predictor")
        if capability_by_predictor is None:
            capability_by_predictor = dict(capability)
        elif capability_by_predictor != capability:
            raise ValueError("exact-quantile artifact capability changes within the synthetic bundle")
        for key, state in day_input.states.items():
            if (key != (state.clock, state.side, state.predictor) or state.day != day_input.day or
                    state.clock not in CLOCKS or state.side not in {"PCS", "CCS"}):
                raise ValueError("state key/date/clock/side identity mismatch")
            record_count += 1
            capable = capability[state.predictor]
            registered_quantiles = {(level, h) for h in HORIZONS for level in (80, 90)}
            if (type(state.quantiles_complete) is not bool or
                    type(state.quantile_missing_permitted) is not bool or
                    not set(state.quantiles_bp).issubset(registered_quantiles) or
                    any(not (isinstance(value, Fraction) or (isinstance(value, Decimal) and value.is_finite()))
                        or value < 0 for value in state.quantiles_bp.values())):
                raise ValueError("quantile records violate the exact-decimal or exact-rational schema")
            required_quantiles = {(QUANTILE_LEVELS[h], h) for h in HORIZONS}
            if state.quantiles_complete != required_quantiles.issubset(state.quantiles_bp):
                raise ValueError("quantile completeness flag disagrees with record fields")
            if not capable and state.quantiles_bp:
                raise ValueError("quantile records conflict with declared structural capability")
            if state.estimate_status == "ESTIMATED":
                if capable and not state.quantiles_complete and not state.quantile_missing_permitted:
                    raise ValueError("estimated record violates exact-quantile completeness contract")
            status = state.taxonomy_state or "AVAILABLE"
            taxonomy_counts[status] = taxonomy_counts.get(status, 0) + 1
    return {
        "status": "PASS",
        "tier": tier,
        "protocol_core_hash": cfg["protocol_core_hash"],
        "registration_hash": cfg["registration_hash"],
        "calendar_dates": len(calendar),
        "state_records": record_count,
        "expected_state_records": len(calendar) * len(expected),
        "taxonomy_counts": dict(sorted(taxonomy_counts.items())),
        "exact_quantile_capability": capability_by_predictor,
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


def variant_supported(variant_id: str, day_input: DayInput) -> bool:
    """Outcome-free per-date support flag of one variant (SD-EST-6, SD-EST-7)."""
    variant = VARIANT_BY_ID[variant_id]
    if variant.predictor is None:
        if variant.family != "P1":
            return False
        fixed_clock = str(variant.setting)
        return any(state.geometry_valid
                   for (clock, _side, _model), state in day_input.states.items()
                   if clock == fixed_clock)
    return any(state.causal_available and state.geometry_valid
               for (clock, _side, model), state in day_input.states.items()
               if clock in CLOCKS and model == variant.predictor)


def _support_mask(comparison: Comparison, day_inputs: tuple[DayInput, ...], kind: str) -> tuple[bool, ...]:
    supported = variant_supported
    a_supported = tuple(supported(comparison.a, d) for d in day_inputs)
    b_supported = tuple(supported(comparison.b, d) for d in day_inputs)
    if kind == "A":
        return a_supported
    if kind == "B":
        return b_supported
    if kind == "COMMON":
        return tuple(a and b for a, b in zip(a_supported, b_supported))
    raise ValueError("unknown support population")


def _availability_decomposition(comparison: Comparison, day_inputs: tuple[DayInput, ...],
                                rows_by_variant: Mapping[str, tuple[DateResult, ...]]) -> dict[str, Any]:
    support_a = _support_mask(comparison, day_inputs, "A")
    support_b = _support_mask(comparison, day_inputs, "B")
    common = tuple(a and b for a, b in zip(support_a, support_b))
    groups = {
        "A_UNSUPPORTED": tuple(not value for value in support_a),
        "B_UNSUPPORTED": tuple(not value for value in support_b),
        "COMMON_SUPPORT": common,
    }
    summary = {}
    for group_name, mask in groups.items():
        count = sum(mask)
        per_policy = {}
        for variant_id in (comparison.a, comparison.b):
            rows = rows_by_variant[variant_id]
            subset = tuple(row for row, keep in zip(rows, mask) if keep)
            metrics = date_level_metrics(subset) if subset else None
            per_policy[variant_id] = {
                "status": metrics.get("status", "ASSESSABLE") if metrics else "EMPTY",
                "reason": metrics.get("reason") if metrics else None,
                "date_count": len(subset),
                "coverage": _jsonable(metrics["coverage"]) if metrics else None,
                "sey": _jsonable(metrics["sey"]) if metrics else None,
                "uey": _jsonable(metrics["uey"]) if metrics else None,
                "unknown_yield": _jsonable(metrics["unknown_yield"]) if metrics else None,
                "conditional_breach": _jsonable(metrics["conditional_breach"]) if metrics else None,
            }
        summary[group_name] = {
            "count": count,
            "share": _exact_fraction(Fraction(count, len(day_inputs))),
            "outcome_free_mask": True,
            "policy_metrics": per_policy,
        }
    return summary


def _standalone_estimand_report(rows: tuple[DateResult, ...]) -> dict[str, Any]:
    adverse = date_level_metrics(rows, "ADVERSE")
    if adverse.get("status") == "NOT_EVALUABLE":
        return {
            "status": "NOT_EVALUABLE", "reason": "STRUCTURAL_NOT_EVALUABLE",
            "adverse": _jsonable(adverse),
            "favourable": _jsonable(date_level_metrics(rows, "FAVOURABLE")),
            "safe_entries": None, "unsafe_entries": None, "unknown_entries": None,
            "date_count": len(rows),
        }
    return {
        "status": "ASSESSABLE", "adverse": _jsonable(adverse),
        "favourable": _jsonable(date_level_metrics(rows, "FAVOURABLE")),
        "safe_entries": sum(r.action == "ENTER" and r.outcome == "SAFE" for r in rows),
        "unsafe_entries": sum(r.action == "ENTER" and r.outcome == "UNSAFE" for r in rows),
        "unknown_entries": sum(r.action == "ENTER" and r.outcome == "UNKNOWN" for r in rows),
        "date_count": len(rows),
    }


def _entry_clock_distribution(rows: tuple[DateResult, ...]) -> dict[str, Any]:
    if any(row.action == "NOT_EVALUABLE" for row in rows):
        return {"status": "NOT_EVALUABLE", "reason": "STRUCTURAL_NOT_EVALUABLE", "counts": None}
    return {"status": "ASSESSABLE", "counts": {
        clock: sum(row.action == "ENTER" and row.clock == clock for row in rows)
        for clock in CLOCKS}}


HINDSIGHT_DESCRIPTION = {
    "SYNTHETIC": "Synthetic hindsight diagnostic only; never a decision input.",
    "EXPLORATORY": ("Historical exploratory hindsight diagnostic over the registered full candidate grid (SD-HIND-1/2): NON-EXECUTABLE, computed "
                    "after the decision seal, never a decision input, parameter or variant selection, or acceptance criterion."),
}


def _hindsight_diagnostic(day_inputs: tuple[DayInput, ...], outcomes: Mapping,
                          outcome_limits: Mapping[int | str, Any],
                          rows_by_variant: Mapping[str, tuple[DateResult, ...]], tier: str = "SYNTHETIC") -> dict[str, Any]:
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
    summary = {
        variant_id: {
            "no_trade_dates": len(missed),
            "dates_with_safe_geometry_candidate": sum(m["safe_geometry_candidates"] > 0 for m in missed),
            "total_safe_geometry_candidates": sum(m["safe_geometry_candidates"] for m in missed),
        } for variant_id, missed in dates.items()}
    return {"label": "NON-EXECUTABLE", "used_for_policy_or_verdict": False,
            "description": HINDSIGHT_DESCRIPTION[tier], "tier_label": tier_labels(tier)[1],
            "summary_by_variant": summary,
            "by_variant": dates}


UNTIL_1545_LABEL = "DIAGNOSTIC ONLY - UNTIL_1545 NEVER ENTERS A GATE, LABEL OR VERDICT"


def _until_1545_diagnostic(rows_by_variant: Mapping[str, tuple[DateResult, ...]],
                           cells: Mapping[tuple[str, str, str], Mapping[str, Any]] | None) -> dict[str, Any]:
    """Registered fifth-horizon retention (verification-and-traceability section 4 item 2): per variant, the lifecycle state of the
    UNTIL_1545 cell of each entered date. No value is compared with a limit and nothing is classified."""
    if cells is None:
        return {"label": UNTIL_1545_LABEL, "used_for_gates_labels_or_verdicts": False, "status": "NOT_SUPPLIED"}
    by_variant = {}
    for variant_id, rows in sorted(rows_by_variant.items()):
        counts: dict[str, int] = {}
        entered = 0
        for row in rows:
            if row.action != "ENTER":
                continue
            entered += 1
            cell = cells.get((row.day, row.clock, row.side))
            _tally(counts, cell["state"] if cell is not None else "ABSENT")
        by_variant[variant_id] = {"entered_dates": entered, "state_counts": _sorted_counts(counts)}
    return {"label": UNTIL_1545_LABEL, "used_for_gates_labels_or_verdicts": False, "status": "REPORTED", "by_variant": by_variant}


def _tally(counter: dict[str, int], key: Any) -> None:
    counter[str(key)] = counter.get(str(key), 0) + 1


def _sorted_counts(counter: Mapping[str, int]) -> dict[str, int]:
    return {key: counter[key] for key in sorted(counter)}


def _evolution_diagnostics(decision_records: list[dict]) -> dict[str, Any]:
    """Complete SD-EVO-5 summaries, aggregated separately per descriptor kind.

    Every P4 variant stores U, A and N rows at each evaluated clock, so each
    kind is summarised on its own (summing kinds would count a horizon twice).
    """
    diagnostics = {}
    for variant in VARIANTS:
        if variant.family not in {"P4U", "P4A", "P4N"}:
            continue
        records = [row for row in decision_records if row["variant_id"] == variant.id]
        by_kind: dict[str, Any] = {}
        for kind in ("U", "A", "N"):
            status_counts: dict[str, int] = {}
            reason_counts: dict[str, int] = {}
            admissible = 0
            rows_seen = 0
            attribution: dict[str, dict[str, int]] = {}
            pair_counts: dict[str, dict[str, int]] = {}
            adr_sign_counts: dict[str, dict[str, int]] = {}
            path_classes: dict[str, int] = {}
            continuity = []
            for record in records:
                for item in record["evolution"]:
                    if item.get("diagnostic_kind") != kind:
                        continue
                    rows_seen += 1
                    _tally(status_counts, item.get("status"))
                    if item.get("reason"):
                        _tally(reason_counts, item["reason"])
                    admissible += bool(item.get("admissible"))
                    if kind == "N" and item.get("pathChangeClass"):
                        _tally(path_classes, item["pathChangeClass"])
                        continuity.append({"date": record["day"], "clock": item["clock"],
                                           "side": item["side"], "fraction": item.get("continuity"),
                                           "overlap": item.get("overlap")})
                    for horizon, values in item.get("horizons", {}).items():
                        _tally(attribution.setdefault(str(horizon), {}), values["attribution"])
                        _tally(pair_counts.setdefault(str(horizon), {}),
                               f"sQ={values['sQ']},sG={values['sG']}")
                        _tally(adr_sign_counts.setdefault(str(horizon), {}), f"sA={values['sA']}")
            summary: dict[str, Any] = {
                "rows": rows_seen, "status_counts": _sorted_counts(status_counts),
                "reason_counts": _sorted_counts(reason_counts), "admissible_rows": admissible,
            }
            if kind == "N":
                summary.update({"nslr_path_change_class_counts": _sorted_counts(path_classes),
                                "nslr_continuity": continuity})
            else:
                summary.update({
                    "horizon_sign_attribution_counts": {h: _sorted_counts(v) for h, v in sorted(attribution.items())},
                    "forecast_geometry_sign_pair_counts": {h: _sorted_counts(v) for h, v in sorted(pair_counts.items())},
                    "adr_sign_counts": {h: _sorted_counts(v) for h, v in sorted(adr_sign_counts.items())},
                })
            by_kind[kind] = summary
        recoveries = [{"date": record["day"], "clock": item["clock"], "side": item["side"]}
                      for record in records for item in record["trace"] if item.get("recovery")]
        not_evaluable_dates = sum(record["action"] == "NOT_EVALUABLE" for record in records)
        diagnostics[variant.id] = {
            "family": variant.family,
            "status": ("NOT_EVALUABLE" if records and not_evaluable_dates == len(records)
                       else "EVALUATED"),
            "dates": len(records), "not_evaluable_dates": not_evaluable_dates,
            "by_kind": by_kind,
            "recovery_events": recoveries,
            "recovery_event_count": len(recoveries),
            "full_path_identities_in_decision_records": True,
        }
    return diagnostics


GUARD_SOURCE_REGISTER = {
    "R0": ("Sealed IR010-D02 independent-reproduction result, "
           "comparisons.C1.six_clock.calibration.R0.90, authenticated by the C-S4 receipt; "
           "documented aggregate P90 coverage 90.683% ADEQUATE, eight cells PASS."),
    "REF": ("Same D02 source. Aggregate P90 coverage 90.611% ADEQUATE; the eight side x "
            "horizon cells were not reviewed, so per-cell status is UNRESOLVED."),
    "REF-ALL": ("No official IR010 calibration record found; status NOT_RECORDED "
                "(owner decision F-05)."),
}
GUARD_LIMITATIONS = (
    "Guard statuses are caller-supplied S2 inputs. S2 reads no real guard evidence.",
    "A synthetic fixture cannot upgrade a guard status; UNRESOLVED and NOT_RECORDED are never ADEQUATE.",
    "The D02 source speaks only to the IR010 C1 six-clock PRIMARY B/1.00 validation population, "
    "not the 24-clock policy population.",
    "Real guard evidence is read and checked at the S3 structural preflight.",
)


def _guard_evidence(guard_statuses: Mapping[str, Mapping[str, str]],
                    provenance: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """S2 text for synthetic runs; for the S4 path, the authenticated sealed D02 projection the launcher bound (A08)."""
    if provenance is not None:
        return {"statuses": {key: dict(value) for key, value in guard_statuses.items()},
                "projection": dict(provenance), "synthetic_fixture_upgrade_permitted": False}
    return {
        "statuses": {key: dict(value) for key, value in guard_statuses.items()},
        "registered_sources": dict(GUARD_SOURCE_REGISTER),
        "limitations": list(GUARD_LIMITATIONS),
        "synthetic_fixture_upgrade_permitted": False,
    }


def _conflict_wait_aggregates(decision_records: list[dict]) -> dict[str, Any]:
    """Aggregate C1 same-clock conflict WAIT counts per variant (comparison registry section 7)."""
    out = {}
    for variant in VARIANTS:
        records = [row for row in decision_records if row["variant_id"] == variant.id]
        histogram: dict[str, int] = {}
        for record in records:
            _tally(histogram, record["conflict_waits"])
        waits = [row["conflict_waits"] for row in records]
        out[variant.id] = {
            "conflict_rule": variant.conflict,
            "dates": len(records),
            "total_waits": sum(waits),
            "dates_with_wait": sum(value > 0 for value in waits),
            "entered_after_wait": sum(row["conflict_waits"] > 0 and row["action"] == "ENTER"
                                      for row in records),
            "no_entry_after_wait": sum(row["conflict_waits"] > 0 and row["action"] != "ENTER"
                                       for row in records),
            "wait_count_histogram": _sorted_counts(histogram),
        }
    return out


def _taxonomy_state_counts(day_inputs: tuple[DayInput, ...]) -> dict[str, Any]:
    """Outcome-free state counts by predictor, in the registered taxonomy priority."""
    by_predictor: dict[str, dict[str, int]] = {}
    for item in day_inputs:
        for (_clock, _side, predictor), state in item.states.items():
            _tally(by_predictor.setdefault(predictor, {}), state.taxonomy_state or "AVAILABLE")
    total: dict[str, int] = {}
    for counts in by_predictor.values():
        for key, value in counts.items():
            total[key] = total.get(key, 0) + value
    return {"by_predictor": {k: _sorted_counts(v) for k, v in sorted(by_predictor.items())},
            "total": _sorted_counts(total)}


def _structural_not_evaluable_reporting(decision_records: list[dict],
                                        comparisons: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    variants: dict[str, Any] = {}
    for row in decision_records:
        if row["action"] == "NOT_EVALUABLE":
            entry = variants.setdefault(row["variant_id"], {"dates": [], "reasons": {}})
            entry["dates"].append(row["day"])
            _tally(entry["reasons"], row["reason"])
    for entry in variants.values():
        entry["date_count"] = len(entry["dates"])
        entry["reasons"] = _sorted_counts(entry["reasons"])
    return {"variants": dict(sorted(variants.items())),
            "affected_comparison_ids": sorted(c["comparison_id"] for c in comparisons
                                              if c.get("status") == "NOT_EVALUABLE"),
            "treated_as_NO_TRADE": False}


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
    return run_evaluation(data, outcomes, cfg, registration, receipt["registration_hash"], receipt["stream_registry"],
                          guard_statuses, preflight=preflight, tier="SYNTHETIC", schema="IRACS-SEQDECISION-0.1-SYNTHETIC-RESULT-2",
                          data_tier="SYNTHETIC", historical=False)


def seal_decision_phase(data: tuple[DayInput, ...], cfg: Mapping[str, Any], registration: Mapping[str, Any],
                        registration_hash: str) -> dict[str, Any]:
    """Outcome-free decision phase of the shared evaluator: every registered variant on every date, sealed with its support flag.
    The S4 launcher's dry launch calls exactly this function to prove decision equality with the authenticated RUN-006 seal."""
    variants = tuple(VARIANT_BY_ID[variant_id] for variant_id in cfg["variant_ids"])
    decisions = [evaluate_variant(variant, item) for item in data for variant in variants]
    support_flags = {(item.day, variant.id): variant_supported(variant.id, item) for item in data for variant in variants}
    return seal_decisions(data[0].calendar, decisions, registration["protocol_core_hash"], registration_hash,
                          support_flags=support_flags)


def run_evaluation(
    data: tuple[DayInput, ...],
    outcomes: Mapping[tuple[str, str, str], Any],
    cfg: Mapping[str, Any],
    registration: Mapping[str, Any],
    registration_hash: str,
    stream_registry: Mapping[str, str],
    guard_statuses: Mapping[str, Mapping[str, str]],
    *, preflight: Mapping[str, Any], tier: str, schema: str, data_tier: str, historical: bool,
    extra: Mapping[str, Any] | None = None, launch_context: Any = None,
    decision_gate: Callable[[Mapping[str, Any]], None] | None = None,
    until_1545_cells: Mapping[tuple[str, str, str], Mapping[str, Any]] | None = None,
    guard_provenance: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The one shared evaluator body. Synthetic S2 runs and the S4 launcher both call it; only the labels differ.

    It is pure: it opens no file. ``historical=True`` is accepted only with a context minted by ``s4_launcher`` after the receipt gate
    (A01). ``decision_gate`` sees the sealed decisions before the first outcome lookup and may stop the run (A03). ``until_1545_cells``
    reaches only the separate diagnostic section; ``outcomes`` (gate horizons) is the only input of labels, gates and verdicts (A07).
    """
    if historical:
        from .s4_launcher import require_launch_context
        require_launch_context(launch_context, "PRODUCTION")
    elif launch_context is not None:
        from .s4_launcher import require_launch_context
        require_launch_context(launch_context, "DECOY")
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
        "guard_required": cfg["guard_status_required"], "tier": tier,
    }
    calendar = data[0].calendar
    decision_bundle = seal_decision_phase(data, cfg, registration, registration_hash)
    if decision_gate is not None:
        decision_gate(decision_bundle)  # raises before any outcome lookup if the decisions differ from the authenticated seal
    rows_by_variant = join_outcomes(
        decision_bundle, outcomes, registration["protocol_core_hash"],
        registration_hash, outcome_limits,
    )
    primary = {
        comparison.id: evaluate_comparison(
            comparison, rows_by_variant, calendar, registration["protocol_core_hash"],
            guard_statuses, block_length=cfg["block_lengths"]["primary"],
            population_id="FULL", expected_stream_id=stream_registry[
                stream_registry_key(comparison.id, "FULL", cfg["block_lengths"]["primary"])], **eval_settings)
        for comparison in PRIMARY_COMPARISONS
    }
    primary_block10 = {
        comparison.id: evaluate_comparison(
            comparison, rows_by_variant, calendar, registration["protocol_core_hash"],
            guard_statuses, block_length=cfg["block_lengths"]["sensitivity"],
            population_id="FULL_BLOCK10_SENSITIVITY", expected_stream_id=stream_registry[
                stream_registry_key(comparison.id, "FULL_BLOCK10_SENSITIVITY", cfg["block_lengths"]["sensitivity"])], **eval_settings)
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
            population_id="FULL", expected_stream_id=stream_registry[
                stream_registry_key(comparison.id, "FULL", cfg["block_lengths"]["primary"])], **eval_settings)

    # Side-restricted analyses are derived runs; they do not expand the 26 variants.
    side_restricted_date_results = {}
    side_restricted_decision_seals = {}
    for variant_id in ("V03", "V06"):
        variant = VARIANT_BY_ID[variant_id]
        for side in ("PCS", "CCS"):
            restricted = [evaluate_variant(variant, item, forced_side=side) for item in data]
            p1 = [evaluate_variant(VARIANT_BY_ID["V01"], item, forced_side=side) for item in data]
            combined = [*restricted, *p1]
            bundle = seal_decisions(
                calendar, combined, registration["protocol_core_hash"], registration_hash,
                expected_variant_ids=(variant_id, "V01"))
            derived_rows = join_outcomes(bundle, outcomes, registration["protocol_core_hash"],
                                         registration_hash, outcome_limits)
            side_restricted_decision_seals[f"{variant_id}:{side}"] = bundle["payload_sha256"]
            side_restricted_date_results[f"{variant_id}:{side}"] = {
                key: [{"date": row.day, "decision": row.decision_tuple,
                       "outcome": row.outcome, "entry_isd": row.entry_isd,
                       "reason": row.reason} for row in values]
                for key, values in derived_rows.items()}
            comp = Comparison(f"SCMP11-{variant_id}-{side}", variant_id, "V01", "F", False)
            source_comparison = "PCMP5" if variant_id == "V03" else "SCMP2"
            source_stream_id = stream_registry[stream_registry_key(
                source_comparison, "FULL", cfg["block_lengths"]["primary"])]
            shared_indexes = draw_indices(len(calendar), cfg["block_lengths"]["primary"],
                                          source_stream_id, cfg["bootstrap_draws"])
            secondary[comp.id] = evaluate_comparison(
                comp, derived_rows, calendar, registration["protocol_core_hash"],
                guard_statuses, block_length=cfg["block_lengths"]["primary"],
                population_id=f"SIDE_{side}", expected_stream_id=stream_registry[
                    stream_registry_key(comp.id, f"SIDE_{side}", cfg["block_lengths"]["primary"])],
                precomputed_indexes=shared_indexes, source_stream_id=source_stream_id, **eval_settings)

    # Required supported and common-support views for every primary comparison.
    for comparison in PRIMARY_COMPARISONS:
        for pop_id, mask_kind in (("SUPPORTED_A", "A"), ("SUPPORTED_B", "B"),
                                  ("COMMON_SUPPORT", "COMMON")):
            secondary[f"SCMP13-{comparison.id}-{pop_id}"] = evaluate_comparison(
                Comparison(f"SCMP13-{comparison.id}-{pop_id}", comparison.a,
                           comparison.b, comparison.kind, False),
                rows_by_variant, calendar, registration["protocol_core_hash"], guard_statuses,
                block_length=cfg["block_lengths"]["primary"], population_id=pop_id,
                population_mask=_support_mask(comparison, data, mask_kind),
                expected_stream_id=stream_registry[stream_registry_key(
                    f"SCMP13-{comparison.id}-{pop_id}", pop_id, cfg["block_lengths"]["primary"])],
                **eval_settings)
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
                    population_mask=mask,
                    expected_stream_id=stream_registry[stream_registry_key(
                        f"SCMP14-{comparison.id}-MONTH-{month}", f"MONTH_{month}",
                        cfg["block_lengths"]["primary"])], **eval_settings)
    estimands = {variant: _standalone_estimand_report(rows)
                 for variant, rows in rows_by_variant.items()}
    decision_records = decision_bundle["body"]["records"]
    clock_distribution = {variant: _entry_clock_distribution(rows)
                          for variant, rows in rows_by_variant.items()}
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
    support_flags = {comparison.id: {
        "dates": list(calendar),
        "supported_A": list(_support_mask(comparison, data, "A")),
        "supported_B": list(_support_mask(comparison, data, "B")),
        "common_support": list(_support_mask(comparison, data, "COMMON")),
    } for comparison in PRIMARY_COMPARISONS}
    availability_decomposition = {comparison.id:
        _availability_decomposition(comparison, data, rows_by_variant)
        for comparison in PRIMARY_COMPARISONS}
    date_results = {variant: [{
        "date": row.day, "decision": row.decision_tuple, "outcome": row.outcome,
        "entry_isd": row.entry_isd, "reason": row.reason,
    } for row in rows] for variant, rows in rows_by_variant.items()}
    all_comparisons = [*primary.values(), *primary_block10.values(), *secondary.values()]
    return _jsonable({
        "schema": schema,
        "data_tier": data_tier,
        "protocol_core_hash": registration["protocol_core_hash"],
        "registration_hash": registration_hash,
        "calendar": list(calendar),
        "preflight": preflight,
        "decision_seal_sha256": decision_bundle["payload_sha256"],
        "decision_record_count": len(decision_bundle["body"]["records"]),
        "decision_records": decision_records,
        "structurally_not_evaluable": {
            variant: [row["day"] for row in decision_records
                      if row["variant_id"] == variant and row["action"] == "NOT_EVALUABLE"]
            for variant in (v.id for v in variants)
        },
        "date_results": date_results,
        "side_restricted_date_results": side_restricted_date_results,
        "side_restricted_decision_seals": side_restricted_decision_seals,
        "date_level_estimands": estimands,
        "entry_clock_distribution": clock_distribution,
        "taxonomy_reason_counts": taxonomy_counts,
        "taxonomy_state_counts": _taxonomy_state_counts(data),
        "c1_conflict_wait_aggregates": _conflict_wait_aggregates(decision_records),
        "structural_not_evaluable_reporting": _structural_not_evaluable_reporting(
            decision_records, all_comparisons),
        "primary_result_label": COMBINED_EFFECT_LABEL,
        "evolution_diagnostics": _evolution_diagnostics(decision_records),
        "support_population_counts": support_populations,
        "support_population_flags": support_flags,
        "availability_decomposition": availability_decomposition,
        "non_executable_hindsight_diagnostic": _hindsight_diagnostic(data, outcomes,
                                                                      outcome_limits, rows_by_variant, tier),
        "until_1545_diagnostic": _until_1545_diagnostic(rows_by_variant, until_1545_cells),
        "primary_comparisons": _jsonable(primary),
        "primary_block10_sensitivity": _jsonable(primary_block10),
        "secondary_comparisons": _jsonable(secondary),
        "guard_statuses": {k: dict(v) for k, v in guard_statuses.items()},
        "guard_evidence": _guard_evidence(guard_statuses, guard_provenance),
        "tier_label": tier_labels(tier)[1],
        "delay5": "NOT_ASSESSABLE",
        "configuration_robustness": "NOT_ASSESSABLE",
        "historical_access": historical,
        "historical_scoring": historical,
        **dict(extra or {}),
    })

