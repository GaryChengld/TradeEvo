"""Outcome classification, date-level estimands, and registered comparisons.

This module receives sealed policy decisions. It is intentionally separate
from the outcome-blind policy implementation.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import re
from typing import Any, Iterable, Mapping

from .seqdecision_inputs import HORIZONS
from .seqdecision_policy import CLOCKS, VARIANT_BY_ID, Variant
from .seqdecision_protocol import canonical_json_bytes
from .seqdecision_resampler import (
    draw_indices, interval_from_all_draws, order_statistic_rank, stream_identity,
)


OUTCOME_LIMITS = {15: Decimal("0.40"), 30: Decimal("0.50"),
                  60: Decimal("0.80"), 120: Decimal("1.00")}
UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class DateResult:
    day: str
    variant_id: str
    action: str
    clock: str | None
    side: str | None
    outcome: str
    entry_isd: str | None
    reason: str | None = None

    @property
    def decision_tuple(self) -> tuple[str, str | None, str | None]:
        return self.action, self.clock, self.side

    @property
    def class_vector(self) -> tuple[int, int, int]:
        entered = self.action == "ENTER"
        return (int(entered and self.outcome == "SAFE"),
                int(entered and self.outcome == "UNSAFE"),
                int(entered and self.outcome == "UNKNOWN"))


def classify_outcome(entry_isd: Any, horizons: Mapping[int | str, Mapping[str, Any]] | None,
                    outcome_limits: Mapping[int | str, Any] | None = None) -> str:
    """Apply SD-OUT exactly; a partial threshold breach is enough for UNSAFE."""
    if horizons is None:
        return UNKNOWN
    if isinstance(entry_isd, float):
        raise TypeError("binary float is forbidden for entry ISD")
    isd = entry_isd if isinstance(entry_isd, Decimal) else Decimal(str(entry_isd))
    if not isd.is_finite() or isd <= 0:
        raise ValueError("entered candidate requires positive exact ISD")
    complete_all = True
    unsafe = False
    limits = OUTCOME_LIMITS if outcome_limits is None else {
        h: (value if isinstance(value, Decimal) else Decimal(str(value)))
        for h, value in outcome_limits.items()
    }
    for h in HORIZONS:
        row = horizons.get(h, horizons.get(f"H{h}"))
        if row is None:
            complete_all = False
            continue
        status = str(row.get("status", "MISSING")).upper()
        mae_value = row.get("observedMae", row.get("mae"))
        if status == "COMPLETE" and mae_value is None:
            complete_all = False
        if mae_value is not None:
            if isinstance(mae_value, float):
                raise TypeError("binary float is forbidden for outcome MAE")
            mae = mae_value if isinstance(mae_value, Decimal) else Decimal(str(mae_value))
            if not mae.is_finite() or mae < 0:
                raise ValueError("outcome MAE must be finite and nonnegative")
            if Fraction(mae) > Fraction(limits[h]) * Fraction(isd):
                unsafe = True
        if status != "COMPLETE":
            complete_all = False
    if unsafe:
        return "UNSAFE"
    if complete_all:
        return "SAFE"
    return UNKNOWN


def _canonical_decision_value(value: Any) -> Any:
    """Normalize nested decision data before hashing and publication.

    JSON object keys are strings. Explicit normalization prevents Python's
    integer-key ordering from producing bytes that change when the records are
    later serialized by the result writer.
    """
    if isinstance(value, Mapping):
        return {str(key): _canonical_decision_value(item)
                for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_canonical_decision_value(item) for item in value]
    if isinstance(value, Fraction):
        return f"{value.numerator}/{value.denominator}"
    if isinstance(value, Decimal):
        return str(value)
    return value


def decision_record_dict(decision: Any, supported: bool | None = None) -> dict[str, Any]:
    record = {
        "day": decision.day,
        "variant_id": decision.variant_id,
        "action": decision.action,
        "clock": decision.clock,
        "side": decision.side,
        "reason": decision.reason,
        "conflict_waits": decision.conflict_waits,
        "entry_isd": str(decision.entry_isd) if decision.entry_isd is not None else None,
        "trace": _canonical_decision_value(decision.trace),
        "evolution": _canonical_decision_value(decision.evolution),
    }
    if supported is not None:
        # Outcome-free per-date support flag (SD-EST-6); sealed with the decision so
        # an independent verifier derives every support population from sealed bytes.
        record["supported"] = bool(supported)
    return record


def seal_decisions(calendar: Iterable[str], decisions: Iterable[Any],
                   protocol_core_hash: str, registration_hash: str,
                   expected_variant_ids: Iterable[str] | None = None,
                   support_flags: Mapping[tuple[str, str], bool] | None = None) -> dict[str, Any]:
    dates = tuple(calendar)
    decisions = tuple(decisions)
    if support_flags is not None and {(d.day, d.variant_id) for d in decisions} != set(support_flags):
        raise ValueError("support flags must cover exactly the sealed variant/date records")
    rows = sorted((decision_record_dict(
                       d, None if support_flags is None else support_flags[(d.day, d.variant_id)])
                   for d in decisions),
                  key=lambda d: (d["day"], d["variant_id"]))
    variants = tuple(expected_variant_ids) if expected_variant_ids is not None else tuple(VARIANT_BY_ID)
    if len(set(variants)) != len(variants) or any(v not in VARIANT_BY_ID for v in variants):
        raise ValueError("decision seal variant set is not registered")
    expected = {(day, variant) for day in dates for variant in variants}
    actual = {(row["day"], row["variant_id"]) for row in rows}
    if len(actual) != len(rows) or actual != expected:
        raise ValueError("decision seal requires exactly one record per registered variant/date")
    body = {
        "schema": "IRACS-SEQDECISION-0.1-DECISION-SEAL-1",
        "phase": "DECISIONS_ONLY",
        "calendar": list(dates),
        "protocol_core_hash": protocol_core_hash,
        "registration_hash": registration_hash,
        "records": rows,
    }
    payload = canonical_json_bytes(body)
    return {"body": body, "payload_sha256": sha256(payload).hexdigest(),
            "payload_bytes": payload}


def verify_decision_seal(bundle: Mapping[str, Any], protocol_core_hash: str,
                         registration_hash: str) -> tuple[str, ...]:
    body = bundle.get("body")
    if not isinstance(body, Mapping) or body.get("phase") != "DECISIONS_ONLY":
        raise PermissionError("outcomes require a sealed decisions-only bundle")
    if body.get("protocol_core_hash") != protocol_core_hash or body.get("registration_hash") != registration_hash:
        raise PermissionError("decision seal identity mismatch")
    payload = canonical_json_bytes(body)
    if bundle.get("payload_bytes") != payload or bundle.get("payload_sha256") != sha256(payload).hexdigest():
        raise PermissionError("decision seal bytes or digest mismatch")
    return tuple(body["calendar"])


def join_outcomes(bundle: Mapping[str, Any], outcomes: Mapping[tuple[str, str, str], Any],
                  protocol_core_hash: str, registration_hash: str,
                  outcome_limits: Mapping[int | str, Any] | None = None) -> dict[str, tuple[DateResult, ...]]:
    """Verify the decision seal before the first outcome-map lookup."""
    calendar = verify_decision_seal(bundle, protocol_core_hash, registration_hash)
    records = bundle["body"]["records"]
    variant_ids = {row["variant_id"] for row in records}
    if not variant_ids.issubset(VARIANT_BY_ID):
        raise ValueError("decision bundle contains an unregistered variant")
    by_variant: dict[str, list[DateResult]] = {v: [] for v in variant_ids}
    for row in records:
        label = "NOT_ENTERED"
        if row["action"] == "ENTER":
            key = (row["day"], row["clock"], row["side"])
            label = classify_outcome(row["entry_isd"], outcomes.get(key), outcome_limits)
        by_variant[row["variant_id"]].append(DateResult(
            day=row["day"], variant_id=row["variant_id"], action=row["action"],
            clock=row["clock"], side=row["side"], outcome=label,
            entry_isd=row["entry_isd"], reason=row["reason"]))
    for variant, rows in by_variant.items():
        rows.sort(key=lambda row: calendar.index(row.day))
        if tuple(row.day for row in rows) != calendar:
            raise RuntimeError(f"decision dates incomplete for {variant}")
    return {key: tuple(value) for key, value in by_variant.items()}


def indicators(record: DateResult, treatment: str) -> tuple[int, int, int, int]:
    """Return the observed (E,S,U,K) vector; treatment is paired later."""
    entered = int(record.action == "ENTER")
    if not entered:
        return 0, 0, 0, 0
    if record.outcome == "SAFE":
        return 1, 1, 0, 0
    if record.outcome == "UNSAFE":
        return 1, 0, 1, 0
    if record.outcome != "UNKNOWN":
        raise ValueError("entered outcome must be SAFE, UNSAFE, or UNKNOWN")
    if treatment not in {"ADVERSE", "FAVOURABLE"}:
        raise ValueError("unknown-outcome treatment must be ADVERSE or FAVOURABLE")
    return 1, 0, 0, 1


def date_level_metrics(rows: Iterable[DateResult], treatment: str = "ADVERSE") -> dict[str, Fraction | None]:
    data = tuple(rows)
    if not data:
        raise ValueError("estimand population cannot be empty")
    if any(row.action == "NOT_EVALUABLE" for row in data):
        return {
            "status": "NOT_EVALUABLE", "reason": "STRUCTURAL_NOT_EVALUABLE",
            "date_count": len(data), "coverage": None, "sey": None, "uey": None,
            "unknown_yield": None, "conditional_breach": None,
            "sey_bounds": None, "uey_bounds": None, "conditional_bounds": None,
        }
    totals = [sum(indicators(row, treatment)[i] for row in data) for i in range(4)]
    n = len(data)
    coverage, safe, unsafe, unknown = (Fraction(v, n) for v in totals)
    conditional = Fraction(totals[2], totals[0]) if totals[0] else None
    return {"coverage": coverage, "sey": safe, "uey": unsafe,
            "unknown_yield": unknown, "conditional_breach": conditional,
            "sey_bounds": (Fraction(totals[1], n), Fraction(totals[1] + totals[3], n)),
            "uey_bounds": (Fraction(totals[2], n), Fraction(totals[2] + totals[3], n)),
            "conditional_bounds": ((Fraction(totals[2], totals[0]),
                                    Fraction(totals[2] + totals[3], totals[0])) if totals[0] else None)}


@dataclass(frozen=True)
class Comparison:
    id: str
    a: str
    b: str
    kind: str
    primary: bool


PRIMARY_COMPARISONS = (
    Comparison("PCMP1", "V03", "V11", "I", True),
    Comparison("PCMP2", "V06", "V03", "F", True),
    Comparison("PCMP3", "V17", "V03", "F", True),
    Comparison("PCMP4", "V21", "V03", "F", True),
    Comparison("PCMP5", "V03", "V01", "F", True),
)
SECONDARY_COMPARISONS = (
    Comparison("SCMP2", "V06", "V01", "F", False),
    Comparison("SCMP3", "V03", "V02", "F", False),
    Comparison("SCMP4", "V03", "V07", "I", False),
    Comparison("SCMP5", "V06", "V14", "I", False),
    Comparison("SCMP6", "V04", "V03", "F", False),
    Comparison("SCMP7", "V05", "V03", "F", False),
    Comparison("SCMP8a", "V18", "V03", "F", False),
    Comparison("SCMP8b", "V19", "V06", "F", False),
    Comparison("SCMP8c", "V22", "V06", "F", False),
    Comparison("SCMP9a", "V23", "V03", "F", False),
    Comparison("SCMP9b", "V24", "V06", "F", False),
    Comparison("SCMP9c", "V25", "V06", "F", False),
    Comparison("SCMP10a", "V15", "V03", "I", False),
    Comparison("SCMP10b", "V16", "V06", "I", False),
)


COMBINED_EFFECT_LABEL = "COMBINED_EFFECT_OPERATIONAL_AVAILABILITY_AND_DECISION_QUALITY"


def index_sequence_digest(indexes: Iterable[Iterable[int]]) -> str:
    """SHA-256 of the exact index sequences a comparison used (canonical JSON, one LF)."""
    return sha256(canonical_json_bytes([[int(i) for i in row] for row in indexes])).hexdigest()


def _registered_comparison(comparison_id: str) -> Comparison:
    for item in (*PRIMARY_COMPARISONS, *SECONDARY_COMPARISONS):
        if item.id == comparison_id:
            return item
    match = re.fullmatch(r"SCMP11-(V03|V06)-(PCS|CCS)", comparison_id)
    if match:
        return Comparison(comparison_id, match.group(1), "V01", "F", False)
    match = re.fullmatch(r"SCMP13-(PCMP[1-5])-(SUPPORTED_A|SUPPORTED_B|COMMON_SUPPORT)", comparison_id)
    if match:
        source = next(item for item in PRIMARY_COMPARISONS if item.id == match.group(1))
        return Comparison(comparison_id, source.a, source.b, source.kind, False)
    match = re.fullmatch(r"SCMP14-(PCMP[1-5])-MONTH-(0[1-9]|1[0-2])", comparison_id)
    if match:
        source = next(item for item in PRIMARY_COMPARISONS if item.id == match.group(1))
        return Comparison(comparison_id, source.a, source.b, source.kind, False)
    raise ValueError("comparison identity is not in the registered comparison registry")


def validate_comparison_identity(comparison: Comparison) -> None:
    if comparison != _registered_comparison(comparison.id):
        raise ValueError("comparison pair, type, or primary designation differs from registry")


def _rate_value(row: DateResult, metric: str, treatment: str,
                role: str = "A") -> Fraction:
    cov, safe, unsafe, unknown = indicators(row, treatment)
    values = {"coverage": cov, "sey": safe, "uey": unsafe, "unknown_yield": unknown}
    entered = row.action == "ENTER"
    if entered and row.outcome == "UNKNOWN":
        allocate_to_safe = (treatment == "ADVERSE" and role == "B") or (
            treatment == "FAVOURABLE" and role == "A")
        if metric == "sey":
            return Fraction(int(allocate_to_safe))
        if metric == "uey":
            return Fraction(int(not allocate_to_safe))
    return Fraction(values[metric])


def _paired_draw_values(rows_a: tuple[DateResult, ...], rows_b: tuple[DateResult, ...],
                        indexes: tuple[int, ...], population_mask: tuple[bool, ...]) -> dict[str, Fraction | None]:
    selected = [i for i in indexes if population_mask[i]]
    if not selected:
        return {"sey_adverse": None, "uey_adverse": None,
                "sey_favourable": None, "uey_favourable": None}
    denom = len(selected)
    out = {}
    for treatment, suffix in (("ADVERSE", "adverse"), ("FAVOURABLE", "favourable")):
        for metric in ("sey", "uey"):
            total_a = sum(_rate_value(rows_a[i], metric, treatment, "A") for i in selected)
            total_b = sum(_rate_value(rows_b[i], metric, treatment, "B") for i in selected)
            out[f"{metric}_{suffix}"] = (total_a - total_b) / denom
    return out


TIER_LABELS = {
    "SYNTHETIC": ("SYNTHETIC", "SYNTHETIC - INVENTED DATA - NO SCIENTIFIC CLAIM"),
    "EXPLORATORY": ("EXPLORATORY", "EXPLORATORY - NOT CONFIRMED"),  # comparison registry section 6
}
CONDITIONAL_DIAGNOSTIC_LABEL = "DIAGNOSTIC ONLY - NEVER A VERDICT CRITERION (SD-EST-3, SM-9)"
BLOCK10_ROLE = "BLOCK10_SENSITIVITY_ONLY_CANNOT_CHANGE_THE_BLOCK5_VERDICT"  # SM-16


def tier_labels(tier: str) -> tuple[str, str]:
    if tier not in TIER_LABELS:
        raise ValueError("unregistered tier")
    return TIER_LABELS[tier]


def _class_counts(rows: Iterable[DateResult]) -> tuple[int, int, int, int]:
    """(E, S, U, K) entered, safe, unsafe and unknown entered dates."""
    e = s = u = k = 0
    for row in rows:
        if row.action != "ENTER":
            continue
        e += 1
        s += row.outcome == "SAFE"
        u += row.outcome == "UNSAFE"
        k += row.outcome == "UNKNOWN"
    return e, s, u, k


def _conditional_draw_value(codes: tuple[int, ...], indexes: Iterable[int], population_mask: tuple[bool, ...]):
    """Conditional risk-breach rate of one policy in one draw, both unknown-outcome bounds (SD-EST-3/4).

    ``codes`` per date: 0 not entered, 1 SAFE, 2 UNSAFE, 3 UNKNOWN. Undefined (None, None) when the draw has no
    position in the population or no entered date among them (SM-9: ``sum E = 0``)."""
    e = u = k = 0
    for i in indexes:
        if not population_mask[i]:
            continue
        code = codes[i]
        if code:
            e += 1
            u += code == 2
            k += code == 3
    if not e:
        return None, None
    return Fraction(u, e), Fraction(u + k, e)


def _outcome_codes(rows: tuple[DateResult, ...]) -> tuple[int, ...]:
    return tuple(0 if r.action != "ENTER" else {"SAFE": 1, "UNSAFE": 2, "UNKNOWN": 3}[r.outcome] for r in rows)


def _population_policy_report(rows: tuple[DateResult, ...], mask: tuple[bool, ...]) -> dict[str, Any]:
    """TradeCoverage, SEY, UEY, unknown yield with bounds and the conditional rate with bounds, in the comparison population."""
    subset = tuple(row for row, keep in zip(rows, mask) if keep)
    if not subset:
        return {"status": "EMPTY", "date_count": 0}
    m = date_level_metrics(subset)
    e, s, u, k = _class_counts(subset)
    return {"status": "ASSESSABLE", "date_count": len(subset), "entered_dates": e, "safe_entries": s,
            "unsafe_entries": u, "unknown_entries": k,
            "coverage": m["coverage"], "sey": m["sey"], "uey": m["uey"], "unknown_yield": m["unknown_yield"],
            "sey_bounds": m["sey_bounds"], "uey_bounds": m["uey_bounds"],
            "conditional_breach_status": "DEFINED" if e else "UNDEFINED",
            "conditional_breach": m["conditional_breach"], "conditional_bounds": m["conditional_bounds"],
            "entry_clock_counts": {clock: sum(r.action == "ENTER" and r.clock == clock for r in subset) for clock in CLOCKS}}


def population_report(rows_a: tuple[DateResult, ...], rows_b: tuple[DateResult, ...],
                      mask: tuple[bool, ...]) -> dict[str, Any]:
    """Comparison-population report for both policies (comparison registry section 7)."""
    return {"date_count": sum(mask), "A": _population_policy_report(rows_a, mask),
            "B": _population_policy_report(rows_b, mask)}


def _point_delta(rows_a: tuple[DateResult, ...], rows_b: tuple[DateResult, ...],
                 mask: tuple[bool, ...], metric: str, treatment: str) -> Fraction | None:
    indexes = [i for i, keep in enumerate(mask) if keep]
    if not indexes:
        return None
    return sum((_rate_value(rows_a[i], metric, treatment, "A") -
                _rate_value(rows_b[i], metric, treatment, "B") for i in indexes), Fraction()) / len(indexes)


def _guard_ok(comparison: Comparison, guards: Mapping[str, Mapping[str, str]],
              required: str = "ADEQUATE") -> bool:
    if required != "ADEQUATE":
        raise ValueError("registered guard requirement must be exactly ADEQUATE")
    for variant_id in (comparison.a, comparison.b):
        predictor = VARIANT_BY_ID[variant_id].predictor
        if predictor is None:
            continue
        key = "REF-ALL" if predictor == "RALL" else predictor
        cells = guards.get(key, {})
        if len(cells) < 8 or any(cells.get(f"{side}:H{h}") != required
                                  for side in ("PCS", "CCS") for h in HORIZONS):
            return False
    return True


def _floor_failures(comparison: Comparison, rows_a: tuple[DateResult, ...],
                    rows_b: tuple[DateResult, ...], guards: Mapping[str, Mapping[str, str]],
                    floors: Mapping[str, Any] | None = None,
                    guard_required: str = "ADEQUATE") -> list[str]:
    from .seqdecision_policy import VARIANT_BY_ID
    floors = floors or {"coverage":"0.15", "decision_discordant_dates":15,
        "outcome_discordant_dates":10, "safe_entries_a":10, "unknown_share":"0.10"}
    if any(row.action == "NOT_EVALUABLE" for row in (*rows_a, *rows_b)):
        return ["NOT_EVALUABLE"]
    failures = []
    metrics_a, metrics_b = date_level_metrics(rows_a), date_level_metrics(rows_b)
    if metrics_a["coverage"] < Fraction(str(floors["coverage"])):
        failures.append("INSUFFICIENT_SUPPORT")
    if VARIANT_BY_ID[comparison.b].family not in {"P0", "P1"} and metrics_b["coverage"] < Fraction(str(floors["coverage"])):
        failures.append("INSUFFICIENT_SUPPORT")
    if sum(a.decision_tuple != b.decision_tuple for a, b in zip(rows_a, rows_b)) < int(floors["decision_discordant_dates"]):
        failures.append("INSUFFICIENT_SUPPORT")
    if sum(a.class_vector != b.class_vector for a, b in zip(rows_a, rows_b)) < int(floors["outcome_discordant_dates"]):
        failures.append("INSUFFICIENT_SUPPORT")
    safe_entered_a = sum(a.action == "ENTER" and a.outcome == "SAFE" for a in rows_a)
    if safe_entered_a < int(floors["safe_entries_a"]):
        failures.append("INSUFFICIENT_SUPPORT")
    for rows in (rows_a, rows_b):
        entered = sum(r.action == "ENTER" for r in rows)
        unknown = sum(r.action == "ENTER" and r.outcome == "UNKNOWN" for r in rows)
        if not entered or Fraction(unknown, entered) > Fraction(str(floors["unknown_share"])):
            failures.append("UNKNOWN_OUTCOME_SENSITIVITY")
            break
    if not _guard_ok(comparison, guards, guard_required):
        failures.append("GUARD")
    return failures


def verdict_from_intervals(kind: str, intervals: Mapping[str, Mapping[str, Any]],
                           failures: Iterable[str] = (), margins: Mapping[str, Any] | None = None,
                           favourable_pass_intervals: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, str | None]:
    """Apply the frozen Type I/Type F rules to exact order-statistic bounds."""
    failed = list(failures)
    if failed:
        return {"verdict": "INCONCLUSIVE", "reason": failed[0]}
    if any(intervals[name]["status"] != "DEFINED" for name in
           ("sey_adverse", "uey_adverse", "sey_favourable", "uey_favourable")):
        return {"verdict": "INCONCLUSIVE", "reason": "DEGENERATE"}
    adv_sey = intervals["sey_adverse"]["interval"]
    adv_uey = intervals["uey_adverse"]["interval"]
    fav_sey = intervals["sey_favourable"]["interval"]
    fav_uey = intervals["uey_favourable"]["interval"]
    pass_fav_sey = ((favourable_pass_intervals or {}).get("sey", {}).get("interval")
                    if favourable_pass_intervals else None) or fav_sey
    pass_fav_uey = ((favourable_pass_intervals or {}).get("uey", {}).get("interval")
                    if favourable_pass_intervals else None) or fav_uey
    margins = margins or {"type_i":{"safe_gain":"0.02","unsafe_noninferiority":"0.01"},
                          "type_f":{"unsafe_reduction":"-0.02","maximum_safe_loss":"0.03"}}
    if kind == "I":
        safe_gain = Fraction(str(margins["type_i"]["safe_gain"]))
        unsafe_cap = Fraction(str(margins["type_i"]["unsafe_noninferiority"]))
        passed = adv_sey[0] > safe_gain and adv_uey[1] <= unsafe_cap
        failed_rule = fav_sey[1] < safe_gain or fav_uey[0] > unsafe_cap
        favourable_pass = pass_fav_sey[0] > safe_gain and pass_fav_uey[1] <= unsafe_cap
    elif kind == "F":
        unsafe_reduction = Fraction(str(margins["type_f"]["unsafe_reduction"]))
        safe_loss = -Fraction(str(margins["type_f"]["maximum_safe_loss"]))
        passed = adv_uey[1] <= unsafe_reduction and adv_sey[0] >= safe_loss
        failed_rule = fav_uey[0] > unsafe_reduction or fav_sey[1] < safe_loss
        favourable_pass = pass_fav_uey[1] <= unsafe_reduction and pass_fav_sey[0] >= safe_loss
    else:
        raise ValueError("comparison type must be I or F")
    if passed and failed_rule:
        raise RuntimeError("registered verdict rules must not produce PASS and FAIL together")
    if passed:
        return {"verdict": "PASS", "reason": None}
    if failed_rule:
        return {"verdict": "FAIL", "reason": None}
    return {"verdict": "INCONCLUSIVE",
            "reason": "UNKNOWN_OUTCOME_SENSITIVITY" if favourable_pass else "PRECISION"}


def evaluate_comparison(comparison: Comparison, rows_by_variant: Mapping[str, tuple[DateResult, ...]],
                        calendar: tuple[str, ...], protocol_core_hash: str,
                        guards: Mapping[str, Mapping[str, str]], *, block_length: int = 5,
                        population_id: str = "FULL", population_mask: tuple[bool, ...] | None = None,
                        n_draws: int = 10_000,
                        pass_tail: tuple[int, int] = (1,100),
                        fail_tail: tuple[int, int] = (1,200),
                        secondary_tail: tuple[int, int] = (1,40),
                        support_floors: Mapping[str, Any] | None = None,
                        margins: Mapping[str, Any] | None = None,
                        guard_required: str = "ADEQUATE",
                        expected_stream_id: str | None = None,
                        precomputed_indexes: tuple[tuple[int, ...], ...] | None = None,
                        source_stream_id: str | None = None, tier: str = "SYNTHETIC") -> dict[str, Any]:
    validate_comparison_identity(comparison)
    a, b = rows_by_variant[comparison.a], rows_by_variant[comparison.b]
    if tuple(r.day for r in a) != calendar or tuple(r.day for r in b) != calendar:
        raise ValueError("comparison rows do not match the registered calendar")
    mask = population_mask or tuple(True for _ in calendar)
    if len(mask) != len(calendar):
        raise ValueError("population mask length mismatch")
    stream_id, stream_payload = stream_identity(
        protocol_core_hash, tier, comparison.id, population_id,
        calendar, block_length, n_draws)
    if expected_stream_id is None or stream_id != expected_stream_id:
        raise ValueError("recomputed stream identity does not match registered stream identity")
    if comparison.id.startswith("SCMP11-"):
        source_comparison = "PCMP5" if comparison.a == "V03" else "SCMP2"
        expected_source, _ = stream_identity(protocol_core_hash, tier, source_comparison,
                                             "FULL", calendar, block_length, n_draws)
        if source_stream_id != expected_source or precomputed_indexes is None:
            raise ValueError("side-restricted comparison must use its registered combined index stream")
        registered_indexes = draw_indices(len(calendar), block_length, expected_source, n_draws)
        if tuple(tuple(row) for row in precomputed_indexes) != registered_indexes:
            raise ValueError("precomputed side-restricted indices do not match the registered source stream")
    elif precomputed_indexes is not None or source_stream_id is not None:
        raise ValueError("precomputed source streams are permitted only for SCMP11")
    prefix, tier_line = tier_labels(tier)
    sensitivity = population_id == "FULL_BLOCK10_SENSITIVITY"
    labels = {"tier_label": tier_line}
    if sensitivity:
        labels["role"] = BLOCK10_ROLE
    not_evaluable = any(row.action == "NOT_EVALUABLE" for row in (*a, *b))
    if not_evaluable:
        base = {"comparison_id": comparison.id, "A": comparison.a, "B": comparison.b,
                "type": comparison.kind, "population_id": population_id,
                "status": "NOT_EVALUABLE", "reason": "STRUCTURAL_NOT_EVALUABLE",
                "stream_id": stream_id, "stream_payload": stream_payload,
                "index_sequence_source_stream_id": source_stream_id or stream_id,
                "index_sequence_sha256": None,
                "draw_count": 0, **labels}
        if comparison.primary:
            base.update({"label": "PRIMARY", "verdict": "NOT_EVALUABLE",
                         "verdict_label": _verdict_label(prefix, "NOT_EVALUABLE", sensitivity),
                         "result_label": COMBINED_EFFECT_LABEL})
        else:
            base.update({"label": "SECONDARY"})
        return base
    indexes = precomputed_indexes or draw_indices(len(calendar), block_length, stream_id, n_draws)
    if len(indexes) != n_draws or any(len(row) != len(calendar) for row in indexes):
        raise ValueError("registered index sequence dimensions mismatch")
    sample_values = {key: [] for key in ("sey_adverse", "uey_adverse", "sey_favourable", "uey_favourable")}
    codes = {"A": _outcome_codes(a), "B": _outcome_codes(b)}
    conditional = {(role, bound): [] for role in ("A", "B") for bound in ("lower", "upper")}
    undefined_population_draws = 0
    for draw in indexes:
        values = _paired_draw_values(a, b, draw, mask)
        undefined_population_draws += values["sey_adverse"] is None
        for key, value in values.items():
            sample_values[key].append(value)
        for role in ("A", "B"):
            lower, upper = _conditional_draw_value(codes[role], draw, mask)
            conditional[(role, "lower")].append(lower)
            conditional[(role, "upper")].append(upper)
    diag_lo = order_statistic_rank(*secondary_tail, n_draws)
    diag_hi = n_draws + 1 - diag_lo
    conditional_diagnostic = {
        "label": CONDITIONAL_DIAGNOSTIC_LABEL, "used_for_verdict": False, "ranks": [diag_lo, diag_hi],
        **{role: {"interval_unknown_not_breach": interval_from_all_draws(conditional[(role, "lower")], diag_lo, diag_hi),
                  "interval_unknown_as_breach": interval_from_all_draws(conditional[(role, "upper")], diag_lo, diag_hi),
                  "undefined_draws": sum(v is None for v in conditional[(role, "lower")])}
           for role in ("A", "B")}}
    reporting = {"population_report": population_report(a, b, mask),
                 "conditional_breach_diagnostic": conditional_diagnostic,
                 "undefined_population_draws": undefined_population_draws, **labels}
    if comparison.primary:
        pass_lo = order_statistic_rank(*pass_tail, n_draws)
        pass_hi = n_draws + 1 - pass_lo
        fail_lo = order_statistic_rank(*fail_tail, n_draws)
        fail_hi = n_draws + 1 - fail_lo
    else:
        pass_lo = order_statistic_rank(*secondary_tail, n_draws)
        pass_hi = n_draws + 1 - pass_lo
        fail_lo = fail_hi = 0
    intervals = {
        "sey_adverse": interval_from_all_draws(sample_values["sey_adverse"], pass_lo, pass_hi),
        "uey_adverse": interval_from_all_draws(sample_values["uey_adverse"], pass_lo, pass_hi),
        "sey_favourable": interval_from_all_draws(sample_values["sey_favourable"], fail_lo or pass_lo, fail_hi or pass_hi),
        "uey_favourable": interval_from_all_draws(sample_values["uey_favourable"], fail_lo or pass_lo, fail_hi or pass_hi),
    }
    favourable_pass_intervals = {
        "sey": interval_from_all_draws(sample_values["sey_favourable"], pass_lo, pass_hi),
        "uey": interval_from_all_draws(sample_values["uey_favourable"], pass_lo, pass_hi),
    }
    points = {
        "dSEY_adverse": _point_delta(a, b, mask, "sey", "ADVERSE"),
        "dUEY_adverse": _point_delta(a, b, mask, "uey", "ADVERSE"),
        "dSEY_favourable": _point_delta(a, b, mask, "sey", "FAVOURABLE"),
        "dUEY_favourable": _point_delta(a, b, mask, "uey", "FAVOURABLE"),
    }
    decision_discordant = sum(
        keep and ra.decision_tuple != rb.decision_tuple
        for keep, ra, rb in zip(mask, a, b))
    outcome_discordant = sum(
        keep and ra.class_vector != rb.class_vector
        for keep, ra, rb in zip(mask, a, b))
    if not comparison.primary:
        guard_ok = _guard_ok(comparison, guards, guard_required)
        degenerate = any(v["status"] == "UNDEFINED" for v in intervals.values())
        side_floor = (population_id.startswith("SIDE_") and
                      (sum(r.action == "ENTER" for r in a) < int((support_floors or {}).get("side_entries",12)) or
                       sum(r.action == "ENTER" for r in b) < int((support_floors or {}).get("side_entries",12))))
        # Comparison registry section 4: failed checks follow the table order
        # (guard, undefined statistic, side floor); the first is primary, all are listed.
        secondary_failures = [reason_name for failed, reason_name in (
            (not guard_ok, "GUARD"), (degenerate, "DEGENERATE"),
            (side_floor, "INSUFFICIENT_SUPPORT")) if failed]
        status = "INCONCLUSIVE" if secondary_failures else "ASSESSABLE"
        reason = secondary_failures[0] if secondary_failures else None
        return {"comparison_id": comparison.id, "A": comparison.a, "B": comparison.b,
                "type": comparison.kind, "label": "SECONDARY", "population_id": population_id,
                "status": status, "reason": reason, "all_failures": secondary_failures,
                "point_estimates": points, "intervals": intervals,
                "decision_discordant_dates": decision_discordant,
                "outcome_discordant_dates": outcome_discordant,
                "stream_id": stream_id, "stream_payload": stream_payload,
                "index_sequence_source_stream_id": source_stream_id or stream_id,
                "index_sequence_sha256": index_sequence_digest(indexes),
                "draw_count": len(indexes), **reporting}
    failures = _floor_failures(comparison, a, b, guards, support_floors, guard_required)
    if any(v["status"] == "UNDEFINED" for v in intervals.values()):
        failures.append("DEGENERATE")
    reason = failures[0] if failures else None
    disposition = verdict_from_intervals(comparison.kind, intervals, failures, margins,
                                         favourable_pass_intervals)
    verdict = disposition["verdict"]
    reason = disposition["reason"]
    return {"comparison_id": comparison.id, "A": comparison.a, "B": comparison.b,
            "type": comparison.kind, "label": "PRIMARY", "population_id": population_id,
            "point_estimates": points, "intervals": intervals,
            "decision_discordant_dates": decision_discordant,
            "outcome_discordant_dates": outcome_discordant,
            "verdict": verdict, "reason": reason, "all_failures": failures,
            "verdict_label": _verdict_label(prefix, verdict, sensitivity),
            "result_label": COMBINED_EFFECT_LABEL,
            "stream_id": stream_id, "stream_payload": stream_payload,
            "index_sequence_source_stream_id": source_stream_id or stream_id,
            "index_sequence_sha256": index_sequence_digest(indexes),
            "draw_count": len(indexes), **reporting}


def _verdict_label(prefix: str, verdict: str, sensitivity: bool) -> str:
    """``EXPLORATORY PASS`` and so on (comparison registry section 6); block-10 runs say that they are sensitivity only."""
    return f"{prefix} SENSITIVITY ONLY {verdict}" if sensitivity else f"{prefix} {verdict}"

