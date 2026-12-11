"""Pure, outcome-blind IR011 policy and descriptor implementation."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from typing import Mapping

from .seqdecision_inputs import ClockState, HORIZONS, QUANTILE_LEVELS, EVOLUTION_UNAVAILABLE


LIMITS = {15: Decimal("0.40"), 30: Decimal("0.50"),
          60: Decimal("0.80"), 120: Decimal("1.00")}
CLOCKS = tuple(f"{h:02d}:{m:02d}" for h in (10, 11) for m in range(0, 60, 5))


@dataclass(frozen=True)
class Variant:
    id: str
    family: str
    predictor: str | None
    gate: str | None
    conflict: str | None = "C1"
    setting: str | int | None = None


VARIANTS = (
    Variant("V00", "P0", None, None, None),
    Variant("V01", "P1", None, None, None, "10:00"),
    Variant("V02", "P1", None, None, None, "11:00"),
    Variant("V03", "P2", "R0", "AD1"),
    Variant("V04", "P2", "R0", "AD2"),
    Variant("V05", "P2", "R0", "NS1"),
    Variant("V06", "P2", "R0", "NS2"),
    Variant("V07", "P2", "REF", "AD1"),
    Variant("V08", "P2", "REF", "AD2"),
    Variant("V09", "P2", "REF", "NS1"),
    Variant("V10", "P2", "REF", "NS2"),
    Variant("V11", "P2", "RALL", "AD1"),
    Variant("V12", "P2", "RALL", "AD2"),
    Variant("V13", "P2", "RALL", "NS1"),
    Variant("V14", "P2", "RALL", "NS2"),
    Variant("V15", "P2", "R0", "AD1", "C2"),
    Variant("V16", "P2", "R0", "NS2", "C2"),
    Variant("V17", "P3", "R0", "AD1", "C1", 2),
    Variant("V18", "P3", "R0", "AD1", "C1", 3),
    Variant("V19", "P3", "R0", "NS2", "C1", 2),
    Variant("V20", "P3", "R0", "NS2", "C1", 3),
    Variant("V21", "P4U", "R0", "AD1", "C1", 1),
    Variant("V22", "P4U", "R0", "NS2", "C1", 1),
    Variant("V23", "P4A", "R0", "AD1", "C1", 1),
    Variant("V24", "P4A", "R0", "NS2", "C1", 1),
    Variant("V25", "P4N", "R0", "NS2", "C1", 1),
)
VARIANT_BY_ID = {v.id: v for v in VARIANTS}
if len(VARIANTS) != 26 or len(VARIANT_BY_ID) != 26:
    raise RuntimeError("registered variant registry is not the exact 26 unique variants")


def required_passes(percent: int, n: int) -> int:
    if not isinstance(percent, int) or isinstance(percent, bool) or not 0 <= percent <= 100:
        raise ValueError("percent must be an integer from 0 to 100")
    if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
        raise ValueError("n must be a positive integer")
    return (percent * (n + 1) + 99) // 100


def gate_admissible(state: ClockState, gate: str) -> bool:
    if gate not in {"AD1", "AD2", "NS1", "NS2"}:
        raise ValueError(f"unknown registered gate: {gate}")
    if state.taxonomy_state is not None or state.n is None or state.joint_pass_count is None:
        return False
    if any(h not in state.marginal_pass_counts for h in HORIZONS):
        return False
    for horizon in HORIZONS:
        p = 90 if gate == "AD2" and horizon == 30 else QUANTILE_LEVELS[horizon]
        if state.marginal_pass_counts[horizon] < required_passes(p, state.n):
            return False
    if gate == "NS1" and state.joint_pass_count < (4 * state.n + 4) // 5:
        return False
    if gate == "NS2" and state.joint_pass_count < (9 * state.n + 9) // 10:
        return False
    return True


def _sign(value: Decimal) -> int:
    return (value > 0) - (value < 0)


def evolution_attribution(sq: int, sg: int) -> str:
    if sq == 0 and sg == 0:
        return "NONE"
    if sq != 0 and sg == 0:
        return "FORECAST"
    if sq == 0 and sg != 0:
        return "GEOMETRY"
    if sq == -sg:
        return "ALIGNED"
    return "OFFSETTING"


def evolution_descriptor(current: ClockState, previous: ClockState | None,
                         kind: str) -> dict:
    if kind not in {"U", "A", "N"}:
        raise ValueError("registered evolution kind must be U, A, or N")
    if previous is None or current.taxonomy_state is not None or previous.taxonomy_state is not None:
        return {"status": EVOLUTION_UNAVAILABLE, "admissible": False, "reason": EVOLUTION_UNAVAILABLE}
    if kind in {"U", "A"} and (not current.quantiles_complete or not previous.quantiles_complete):
        return {"status": "NOT_EVALUABLE", "admissible": False, "reason": "EXACT_QUANTILE_UNAVAILABLE"}

    path_class = None
    continuity = None
    overlap = None
    if kind == "N":
        cur = {p.key: p.input_digest for p in current.selected_neighbors}
        prev = {p.key: p.input_digest for p in previous.selected_neighbors}
        for key in set(cur) & set(prev):
            if cur[key] != prev[key]:
                raise ValueError("same path identity has conflicting inputDigest")
        overlap = len(set(cur) & set(prev))
        if current.n != previous.n:
            path_class = "SAMPLE_SIZE"
        elif set(cur) == set(prev):
            path_class = "SAME_PATHS"
        elif overlap:
            path_class = "PARTIAL_OVERLAP"
        else:
            path_class = "DISJOINT"
        denom = min(current.n or 0, previous.n or 0)
        continuity = Fraction(overlap, denom) if denom else None
        if current.n != previous.n:
            return {"status": EVOLUTION_UNAVAILABLE, "admissible": False,
                    "reason": EVOLUTION_UNAVAILABLE, "pathChangeClass": path_class,
                    "continuity": (f"{continuity.numerator}/{continuity.denominator}"
                                   if continuity is not None else None),
                    "overlap": overlap,
                    "pathIdentitiesCurrent": [
                        {"historical_date": p.historical_date,
                         "historical_clock": p.historical_clock,
                         "inputDigest": p.input_digest}
                        for p in sorted(current.selected_neighbors)],
                    "pathIdentitiesPrevious": [
                        {"historical_date": p.historical_date,
                         "historical_clock": p.historical_clock,
                         "inputDigest": p.input_digest}
                        for p in sorted(previous.selected_neighbors)]}

    by_horizon = {}
    holds = []
    for horizon in HORIZONS:
        level = QUANTILE_LEVELS[horizon]
        if kind in {"U", "A"}:
            qt_raw = current.quantiles_bp[(level, horizon)]
            qp_raw = previous.quantiles_bp[(level, horizon)]
            # Exact rationals (Amendment 001, SD-STA-1): a Decimal or Fraction converts without rounding.
            qt, qp = Fraction(qt_raw), Fraction(qp_raw)
            sq = _sign(qt - qp)
            sg_cross = (Fraction(current.isd) * Fraction(previous.spot) -
                        Fraction(previous.isd) * Fraction(current.spot))
            sg = (sg_cross > 0) - (sg_cross < 0)
            # Compare normalized ADR signs by cross multiplication; no rounded
            # division enters the registered decision or attribution.
            adr_cross = (Fraction(qt) * Fraction(current.spot) * Fraction(previous.isd) -
                         Fraction(qp) * Fraction(previous.spot) * Fraction(current.isd))
            sa = _sign(adr_cross)
            if kind == "U":
                holds.append(qt <= qp)
            else:
                holds.append(adr_cross <= 0)
            by_horizon[horizon] = {
                "sQ": sq, "sG": sg, "sA": sa,
                "attribution": evolution_attribution(sq, sg),
                "Q_current": str(qt_raw), "Q_previous": str(qp_raw),
                "ISDbp_current": str(current.isdbp), "ISDbp_previous": str(previous.isdbp),
                "ADR_cross_product": str(adr_cross),
            }
    if kind == "N":
        holds.append(current.joint_pass_count >= previous.joint_pass_count)
    return {"status": "AVAILABLE", "admissible": all(holds), "reason": None,
            "kind": kind, "horizons": by_horizon if kind != "N" else {},
            "pathChangeClass": path_class,
            "continuity": (f"{continuity.numerator}/{continuity.denominator}"
                           if continuity is not None else None),
            "overlap": overlap,
            "pathIdentitiesCurrent": [
                {"historical_date": p.historical_date,
                 "historical_clock": p.historical_clock,
                 "inputDigest": p.input_digest}
                for p in sorted(current.selected_neighbors)] if kind == "N" else [],
            "pathIdentitiesPrevious": [
                {"historical_date": p.historical_date,
                 "historical_clock": p.historical_clock,
                 "inputDigest": p.input_digest}
                for p in sorted(previous.selected_neighbors)] if kind == "N" else []}


@dataclass(frozen=True)
class DayInput:
    day: str
    calendar: tuple[str, ...]
    states: Mapping[tuple[str, str, str], ClockState]
    exact_quantile_capability: Mapping[str, bool] | None = None

    def state(self, clock: str, side: str, predictor: str) -> ClockState | None:
        return self.states.get((clock, side, predictor))


@dataclass(frozen=True)
class Decision:
    day: str
    variant_id: str
    action: str
    clock: str | None
    side: str | None
    reason: str | None
    conflict_waits: int
    trace: tuple[dict, ...]
    evolution: tuple[dict, ...]
    entry_isd: Decimal | None = None


def conflict_tiebreak(day: str, clock: str) -> str:
    from datetime import date, time
    date.fromisoformat(day)
    time.fromisoformat(clock)
    payload = f"IRACS-SEQDECISION-0.1|TIEBREAK|{day}|{clock}".encode("utf-8")
    return "PCS" if sha256(payload).digest()[-1] & 1 == 0 else "CCS"


def evaluate_variant(variant: Variant | str, day_input: DayInput,
                     forced_side: str | None = None) -> Decision:
    if forced_side not in {None, "PCS", "CCS"}:
        raise ValueError("forced side must be PCS, CCS, or None")
    if isinstance(variant, str):
        try:
            variant = VARIANT_BY_ID[variant]
        except KeyError as exc:
            raise ValueError("variant must come from the registered 26-variant registry") from exc
    if tuple(day_input.calendar) != tuple(sorted(day_input.calendar)) or day_input.day not in day_input.calendar:
        raise ValueError("day input must use its exact ordered registered calendar")
    if tuple(day_input.calendar) != tuple(sorted(set(day_input.calendar))):
        raise ValueError("calendar must contain unique ascending dates")
    capability = (day_input.exact_quantile_capability
                  if day_input.exact_quantile_capability is not None else {})
    if variant.family in {"P4U", "P4A"} and capability.get(variant.predictor or "R0", True) is False:
        return Decision(day_input.day, variant.id, "NOT_EVALUABLE", None, None,
                        "EXACT_QUANTILE_UNAVAILABLE", 0, (), ())
    if variant.family == "P0":
        return Decision(day_input.day, variant.id, "NO_TRADE", None, None, "P0_NEVER_ENTER", 0, (), ())

    # The outcome calendar is a sequence of sessions; policy evaluation is
    # over the separately registered intraday clock grid.
    clocks = CLOCKS
    if variant.family == "P1":
        fixed = str(variant.setting)
        if fixed not in clocks:
            raise ValueError("P1 fixed clock is absent from the registered calendar")
        valid = [side for side in ("PCS", "CCS")
                 if (forced_side is None or side == forced_side)
                 if any((s := day_input.state(fixed, side, m)) is not None and s.geometry_valid
                        for m in ("R0", "REF", "RALL"))]
        if not valid:
            return Decision(day_input.day, variant.id, "NO_TRADE", None, None,
                            "NO_VALID_GEOMETRY", 0, (), ())
        chosen = valid[0] if len(valid) == 1 else conflict_tiebreak(day_input.day, fixed)
        chosen_state = next(day_input.state(fixed, chosen, m) for m in ("R0", "REF", "RALL")
                            if (day_input.state(fixed, chosen, m) is not None and
                                day_input.state(fixed, chosen, m).geometry_valid))
        return Decision(day_input.day, variant.id, "ENTER", fixed, chosen, None, 0, (), (),
                        chosen_state.isd)

    if variant.predictor is None or variant.gate is None:
        raise ValueError("risk-based registered variant lacks predictor or gate")
    trace: list[dict] = []
    evolution_rows: list[dict] = []
    base_admission_history = {side: [] for side in ("PCS", "CCS")}
    conflicts = 0
    for index, clock in enumerate(clocks):
        eligible: list[str] = []
        for side in ("PCS", "CCS"):
            state = day_input.state(clock, side, variant.predictor)
            raw = bool(state and gate_admissible(state, variant.gate))
            allowed = raw
            reason = None if raw else (state.taxonomy_state if state else "DATA_MISSING_OR_CLOSED")
            if forced_side is not None and side != forced_side:
                allowed = False
                reason = "SIDE_RESTRICTED"
            descriptor = None
            recovered = raw and any(
                not was_admissible and any(base_admission_history[side][:gap_index])
                for gap_index, was_admissible in enumerate(base_admission_history[side]))
            if variant.family == "P3":
                k = int(variant.setting or 0)
                start = index - k + 1
                allowed = start >= 0 and all(
                    (prev_state := day_input.state(clocks[i], side, variant.predictor)) is not None and
                    gate_admissible(prev_state, variant.gate or "")
                    for i in range(start, index + 1))
                if not allowed:
                    reason = "PERSISTENCE_NOT_MET"
            elif variant.family in {"P4U", "P4A", "P4N"}:
                previous = day_input.state(clocks[index - 1], side, variant.predictor) if index > 0 else None
                kind = variant.family[-1]
                all_descriptors = {}
                for diagnostic_kind in ("U", "A", "N"):
                    diagnostic = evolution_descriptor(state, previous, diagnostic_kind) if state else {
                        "status": EVOLUTION_UNAVAILABLE, "admissible": False,
                        "reason": EVOLUTION_UNAVAILABLE}
                    all_descriptors[diagnostic_kind] = diagnostic
                    evolution_rows.append({"clock": clock, "side": side,
                                           "diagnostic_kind": diagnostic_kind, **diagnostic})
                descriptor = all_descriptors[kind]
                allowed = raw and descriptor.get("admissible", False)
                reason = None if allowed else descriptor.get("reason") or "EVOLUTION_NOT_MET"
            if forced_side is not None and side != forced_side:
                allowed = False
                reason = "SIDE_RESTRICTED"
            base_admission_history[side].append(raw)
            if allowed:
                eligible.append(side)
            trace.append({"clock": clock, "side": side, "base_admissible": raw,
                          "admissible": allowed, "reason": reason, "recovery": recovered})
        if len(eligible) == 1:
            chosen_state = day_input.state(clock, eligible[0], variant.predictor)
            return Decision(day_input.day, variant.id, "ENTER", clock, eligible[0], None,
                            conflicts, tuple(trace), tuple(evolution_rows),
                            chosen_state.isd if chosen_state else None)
        if len(eligible) == 2:
            if variant.conflict == "C2":
                chosen = conflict_tiebreak(day_input.day, clock)
                chosen_state = day_input.state(clock, chosen, variant.predictor)
                return Decision(day_input.day, variant.id, "ENTER", clock, chosen, None,
                                conflicts, tuple(trace), tuple(evolution_rows),
                                chosen_state.isd if chosen_state else None)
            conflicts += 1
    return Decision(day_input.day, variant.id, "NO_TRADE", None, None, "NO_ADMISSIBLE_ENTRY",
                    conflicts, tuple(trace), tuple(evolution_rows))


def decision_records(day_input: DayInput, variants: tuple[Variant, ...] = VARIANTS) -> tuple[Decision, ...]:
    result = tuple(evaluate_variant(variant, day_input) for variant in variants)
    if len(result) != len(variants) or len({d.variant_id for d in result}) != len(result):
        raise RuntimeError("one result per registered variant was not produced")
    if any(d.action == "ENTER" and (d.clock is None or d.side not in {"PCS", "CCS"}) for d in result):
        raise RuntimeError("entry record is incomplete")
    return result

