"""Package C side-specific geometry and synthetic-only evaluation primitives.

No input discovery or pricing implementation is provided here. Geometry rows
must come from the existing Java pricer bridge; values and outcomes are supplied
only by explicitly authorized caller roles.
"""
from collections import defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import sha256
from statistics import fmean

from .artifacts import publish
from .data import decimal_text

LIMITS = {"H15": Decimal("0.40"), "H30": Decimal("0.50"),
          "H60": Decimal("0.80"), "H120": Decimal("1.00")}
HORIZONS = tuple(LIMITS)
PROTOCOL = "IRACS-VALIDATION-0.2"
SEED = "IRACS-IR009-20261209"
DRAWS = 10_000
PC_FAMILY_LOWER = Fraction(1, 80)
PC_FAMILY_UPPER = Fraction(79, 80)
MODEL_PAIRS = {"PC1": ("R0", "REF"), "PC2": ("R0", "REF-ALL"),
               "PC3": ("R0", "REF"), "PC4": ("R0", "REF-ALL")}
GEOMETRY_SCHEMA = "IRACS-CANDIDATE-GEOMETRY-0.1"
GEOMETRY_FIELDS = {"schema", "day", "minute", "side", "sessionEligibility", "state", "reason", "spot",
                   "shortStrike", "longStrike", "shortPremium", "longPremium", "rawNetCredit",
                   "normalizedCredit", "boundaryNormalization", "ISD", "targetDeviation",
                   "observationContract", "pricingConfigIdentity", "pricerIdentity"}
GEOMETRY_DECIMAL_FIELDS = ("spot", "shortStrike", "longStrike", "shortPremium", "longPremium",
                           "rawNetCredit", "normalizedCredit", "ISD", "targetDeviation")


def normalize_geometry_record(record):
    """Normalize exact decimal fields to the Java/Python C-S2 wire representation."""
    result = dict(record)
    for name in GEOMETRY_DECIMAL_FIELDS:
        if result.get(name) is not None:
            value = Decimal(result[name])
            if not value.is_finite():
                raise ValueError("nonfinite geometry decimal")
            result[name] = decimal_text(value)
    return result


def _fraction(value):
    """Convert a canonical finite decimal to its exact rational value."""
    return Fraction(Decimal(str(value)))


def _decimal_subtract(left, right):
    left, right = Decimal(left), Decimal(right)
    exponent = min(left.as_tuple().exponent, right.as_tuple().exponent)
    adjusted = max(left.adjusted() if left else 0, right.adjusted() if right else 0)
    with localcontext() as context:
        context.prec = max(28, adjusted - exponent + 2)
        return left - right


def _decimal_multiply(left, right):
    left, right = Decimal(left), Decimal(right)
    with localcontext() as context:
        context.prec = max(28, len(left.as_tuple().digits) + len(right.as_tuple().digits) + 2)
        return left * right


def _decimal_exact(value):
    """Convert a terminating rational to Decimal without context rounding."""
    value = Fraction(value)
    numerator, denominator = value.numerator, value.denominator
    twos = fives = 0
    while denominator % 2 == 0:
        denominator //= 2
        twos += 1
    while denominator % 5 == 0:
        denominator //= 5
        fives += 1
    if denominator != 1:
        raise ValueError("rational does not have a finite decimal representation")
    scale = max(twos, fives)
    coefficient = abs(numerator) * (2 ** (scale - twos)) * (5 ** (scale - fives))
    digits = tuple(int(character) for character in str(coefficient))
    return Decimal((1 if numerator < 0 else 0, digits, -scale))


def publish_geometry(root, records, *, lineage):
    """Publish outcome-blind candidate geometry through the IRACS immutable writer."""
    checked = []
    for record in records:
        record = normalize_geometry_record(record)
        if set(record) != GEOMETRY_FIELDS or record["schema"] != GEOMETRY_SCHEMA:
            raise ValueError("geometry schema mismatch or outcome field present")
        if record["side"] not in ("PCS", "CCS") or not (
                record["state"] in ("VALID", "INFEASIBLE", "UNKNOWN", "INVALID", "PRICING_ERROR") or
                (record["state"] is None and record["sessionEligibility"] == "INELIGIBLE_EARLY_CLOSE")):
            raise ValueError("invalid geometry state or side")
        checked.append(record)
    return publish(root, checked, schema=GEOMETRY_SCHEMA,
                   key_fields=("day", "minute", "side"), lineage=lineage)


def choose_geometry(side, spot, short_legs, width=Decimal("10"), target=Decimal("1.10")):
    """Select nearest premium among Java-priced eligible short strikes.

    Each leg has `strike` and `price` as canonical decimal strings. The caller
    supplies all grid candidates from the Java pricing bridge.
    """
    spot, width, target = Decimal(str(spot)), Decimal(str(width)), Decimal(str(target))
    if side not in ("PCS", "CCS") or spot <= 0 or width <= 0:
        return {"state": "INVALID", "reason": "BAD_INPUT"}
    legs = []
    for leg in short_legs:
        strike, price = Decimal(leg["strike"]), Decimal(leg["price"])
        if not strike.is_finite() or not price.is_finite() or price < 0:
            return {"state": "PRICING_ERROR", "reason": "INVALID_LEG"}
        distance = _fraction(spot) - _fraction(strike) if side == "PCS" else _fraction(strike) - _fraction(spot)
        if distance > 0:
            legs.append((strike, price, distance))
    if not legs:
        return {"state": "INFEASIBLE", "reason": "EMPTY_UNIVERSE"}
    prices = [x[1] for x in legs]
    if min(prices) > target or max(prices) < target:
        return {"state": "INFEASIBLE", "reason": "NOT_BRACKETED"}
    # Decimal distance comparison is exact. Tie-break is farther OTM.
    strike, price, distance = min(legs, key=lambda x: (abs(_fraction(x[1]) - _fraction(target)), -x[2]))
    long_strike = _decimal_exact(_fraction(strike) - _fraction(width) if side == "PCS"
                                 else _fraction(strike) + _fraction(width))
    long_leg = next((x for x in legs if _fraction(x[0]) == _fraction(long_strike)), None)
    if long_leg is None:
        return {"state": "PRICING_ERROR", "reason": "LONG_LEG_UNAVAILABLE"}
    long_price = long_leg[1]
    raw_credit = _decimal_subtract(price, long_price)
    distance = _decimal_exact(distance)
    tolerance = Decimal("1e-12")
    if price <= 0:
        return {"state": "INVALID", "reason": "BAD_GEOMETRY"}
    if abs(raw_credit) <= tolerance:
        normalized, normalization = Decimal(0), "NONE" if raw_credit == 0 else "TO_ZERO"
    elif abs(_fraction(raw_credit) - _fraction(width)) <= _fraction(tolerance):
        normalized, normalization = width, "NONE" if raw_credit == width else "TO_WIDTH"
    elif _fraction(raw_credit) < -_fraction(tolerance) or \
            _fraction(raw_credit) > _fraction(width) + _fraction(tolerance):
        return {"state": "INVALID", "reason": "RAW_SPREAD_OUT_OF_RANGE"}
    else:
        normalized, normalization = raw_credit, "NONE"
    if normalized <= 0 or normalized >= width:
        return {"state": "INVALID", "reason": "BAD_GEOMETRY", "side": side,
                "shortStrike": str(strike), "longStrike": str(long_strike),
                "shortPremium": str(price), "longPremium": str(long_price),
                "rawNetCredit": str(raw_credit), "normalizedCredit": str(normalized),
                "boundaryNormalization": normalization, "ISD": str(distance),
            "targetDeviation": str(_decimal_subtract(price, target))}
    return {"state": "VALID", "side": side, "shortStrike": str(strike),
            "longStrike": str(long_strike), "shortPremium": str(price),
            "longPremium": str(long_price), "rawNetCredit": str(raw_credit),
            "normalizedCredit": str(normalized), "boundaryNormalization": normalization,
            "ISD": str(distance), "targetDeviation": str(price - target)}


def absolute_limits(isd):
    """Return absolute point limits only; this function does not infer breaches."""
    distance = Decimal(str(isd))
    if distance <= 0:
        raise ValueError("ISD must be positive")
    return {h: str(_decimal_multiply(distance, limit)) for h, limit in LIMITS.items()}


def common_population(geometry, forecasts, labels, *, side, models, complete=True, min_clocks=6):
    """Build a single-side common population, then apply that side's date floor.

    Keys are (date, minute, side). Opposite-side rows cannot lend eligibility.
    `labels` may be omitted by passing None when computing prediction-only support.
    """
    keys = set(geometry)
    if forecasts is None:
        return sorted(k for k in keys if k[2] == side and geometry[k]["state"] == "VALID")
    selected = []
    for key in sorted(keys):
        if key[2] != side or geometry[key]["state"] != "VALID":
            continue
        if any((model, *key) not in forecasts or forecasts[(model, *key)]["state"] != "SUPPORTED"
               for model in models):
            continue
        if complete:
            if labels is None or key not in labels:
                continue
            if any(labels[key]["horizons"][h]["state"] != "COMPLETE" for h in HORIZONS):
                continue
        selected.append(key)
    per_date = defaultdict(list)
    for key in selected:
        per_date[key[0]].append(key)
    eligible_dates = {day for day, rows in per_date.items() if len(rows) >= min_clocks}
    return [key for key in selected if key[0] in eligible_dates]


def reconcile_populations(scheduled, geometry, forecasts, labels, *, side,
                          models=("R0", "REF", "REF-ALL"), comparison=("R0", "REF")):
    """Return G0-G5 key sets and counts without altering the frozen key space."""
    g0 = {tuple(key) for key in scheduled if key[2] == side}
    g1 = {key for key in g0 if key in geometry and geometry[key].get("state") == "VALID"}
    g2 = {key for key in g1 if any((model, *key) in forecasts and
                                   forecasts[(model, *key)].get("state") == "SUPPORTED"
                                   for model in models)}
    common_pair = {key for key in g1 if all((model, *key) in forecasts and
                                            forecasts[(model, *key)].get("state") == "SUPPORTED"
                                            for model in comparison)}
    all_model = {key for key in g1 if all((model, *key) in forecasts and
                                          forecasts[(model, *key)].get("state") == "SUPPORTED"
                                          for model in models)}
    complete = {key for key in common_pair if key in labels and all(
        labels[key]["horizons"][h].get("state") == "COMPLETE" for h in HORIZONS)}
    g3 = {key for key in g2 if key in labels}
    g4 = complete
    g5 = {key for key in all_model if key in labels and all(
        labels[key]["horizons"][h].get("state") == "COMPLETE" for h in HORIZONS)}
    def six_clock_filter(keys):
        by_date = defaultdict(list)
        for key in keys:
            by_date[key[0]].append(key)
        eligible = {day for day, rows in by_date.items() if len({key[1] for key in rows}) >= 6}
        return {key for key in keys if key[0] in eligible}
    g4, g5 = six_clock_filter(g4), six_clock_filter(g5)
    result = {}
    for name, keys in (("G0", g0), ("G1", g1), ("G2", g2), ("G3", g3), ("G4", g4), ("G5", g5)):
        result[name] = {"keys": tuple(sorted(keys)), "count": len(keys),
                        "dates": len({key[0] for key in keys})}
    return result


def nslr_record(path_ledger, spot, isd, *, vector_version, support_identity,
                value_identity, expected_path_identities=None):
    """Calculate exact joint/marginal NSLR and retain selected-path provenance."""
    paths = list(path_ledger)
    identities = [path["pathIdentity"] for path in paths]
    if (not identities or len(set(identities)) != len(identities) or
            (expected_path_identities is not None and identities != list(expected_path_identities))):
        raise ValueError("selected path identity/order mismatch")
    counts = {h: 0 for h in HORIZONS}
    for path in paths:
        for horizon in HORIZONS:
            if _fraction(path["horizons"][horizon]["mae"]) * _fraction(spot) <= \
                    _fraction(LIMITS[horizon]) * _fraction(isd) * _fraction(path["anchor"]):
                counts[horizon] += 1
    joint = nslr(paths, spot, isd, expected_n=len(paths))
    return {"J": joint["J"], "n": joint["n"], "probability": joint["probability"],
            "marginalPassingCounts": counts, "vectorVersion": vector_version,
            "orderedPathIdentities": identities, "supportArtifactIdentity": support_identity,
            "valueArtifactIdentity": value_identity}


def outcome_completeness(path, isd):
    """Classify complete/partial-proven/unknown and produce conservative event bounds."""
    event = realized_event(path, isd)
    states = [path["horizons"][h]["state"] for h in HORIZONS]
    if all(state == "COMPLETE" for state in states):
        classification = "COMPLETE_TRUE" if event else "COMPLETE_FALSE"
    elif event is False:
        classification = "PARTIAL_PROVEN_FALSE"
    else:
        classification = "UNKNOWN"
    return {"event": event, "classification": classification,
            "completeHorizons": sum(state == "COMPLETE" for state in states),
            "partialHorizons": sum(state != "COMPLETE" for state in states),
            "successBound": (int(event is True), int(event is not False))}


def support_disposition(keys, *, minimum_dates=60, late_minimum=20, events=None,
                        event_floor=15):
    """Local disposition; failures do not raise and must not stop other cells."""
    dates = sorted({k[0] for k in keys})
    jul_sep = sum("2026-07-01" <= d <= "2026-09-30" for d in dates)
    oct_nov = sum("2026-10-01" <= d <= "2026-11-30" for d in dates)
    reasons = []
    if len(dates) < minimum_dates:
        reasons.append("INSUFFICIENT_TOTAL_DATES")
    if jul_sep < late_minimum:
        reasons.append("INSUFFICIENT_JUL_SEP_DATES")
    if oct_nov < late_minimum:
        reasons.append("INSUFFICIENT_OCT_NOV_DATES")
    if events is not None:
        by_event_date = defaultdict(list)
        for identity, values in events.items():
            day = identity[0] if isinstance(identity, (list, tuple)) else identity
            by_event_date[day].extend(values if isinstance(values, (list, tuple, set)) else (values,))
        false_dates = sum(any(value is False for value in values) for values in by_event_date.values())
        true_dates = sum(any(value is True for value in values) for values in by_event_date.values())
        if false_dates < event_floor or true_dates < event_floor:
            reasons.append("INSUFFICIENT_EVENTS")
    return {"status": "INCONCLUSIVE" if reasons else "ASSESSABLE",
            "reasons": reasons, "dates": len(dates), "julSepDates": jul_sep,
            "octNovDates": oct_nov}


def adr_quantile(q_bp, spot, isd):
    q, s, d = Decimal(str(q_bp)), Decimal(str(spot)), Decimal(str(isd))
    if d <= 0:
        raise ValueError("ISD must be positive")
    return q * s / Decimal(10000) / d


def pinball_loss(observed, estimate, level):
    """Binary64 scoring convention inherited from IR010; input units must match."""
    probability = level / 100.0
    residual = float(observed) - float(estimate)
    return residual * (probability if residual >= 0 else probability - 1.0)


def adr_cell_pairs(keys, forecasts, labels, geometry, *, challenger, reference):
    """Produce per-date 8-cell ADR P80/P90 loss pairs for one side's common keys."""
    grouped = defaultdict(lambda: [[] for _ in range(8)])
    cell_index = {(h, p): i for i, (h, p) in enumerate(
        (pair for h in HORIZONS for pair in ((h, 80), (h, 90))))}
    for key in keys:
        day, minute, side = key
        candidate_geometry = geometry[key]
        isd = Decimal(candidate_geometry["ISD"])
        path = labels[key]
        for horizon in HORIZONS:
            actual = Decimal(path["horizons"][horizon]["mae"]) / isd
            for level in (80, 90):
                pairs = []
                for model in (challenger, reference):
                    q_bp = forecasts[(model, *key)]["quantiles"][horizon][str(level)]["bp"]
                    estimate = adr_quantile(q_bp, path["anchor"], isd)
                    pairs.append(pinball_loss(actual, estimate, level))
                grouped[day][cell_index[(horizon, level)]].append(tuple(pairs))
    return {day: [(fmean(pair[0] for pair in clocks), fmean(pair[1] for pair in clocks))
                  for clocks in cells] for day, cells in grouped.items()}


def nslr_probability(path_ledger, spot, isd):
    """Alias emphasizing that probability is derived from the selected risk paths."""
    return nslr(path_ledger, spot, isd)


def nslr_brier_cell_pairs(keys, probabilities, labels, geometry, *, challenger, reference):
    """Return complete-outcome, candidate-geometry-target Brier pairs by date."""
    by_date = defaultdict(list)
    for key in keys:
        path = labels[key]
        if any(path["horizons"][h]["state"] != "COMPLETE" for h in HORIZONS):
            continue
        target = realized_event(path, geometry[key]["ISD"])
        if target is None:
            raise ValueError("complete joint path did not classify")
        values = []
        for model in (challenger, reference):
            probability = probabilities[(model, *key)]
            score = brier(probability, target)
            if score is None:
                raise ValueError("complete target produced unknown Brier score")
            values.append(score)
        by_date[key[0]].append(tuple(values))
    return {day: [(sum((x[0] for x in rows), Fraction(0)) / len(rows),
                   sum((x[1] for x in rows), Fraction(0)) / len(rows))]
            for day, rows in by_date.items() if rows}


def p90_coverage_by_cell(keys, forecasts, labels, *, model):
    """IR010-compatible exact coverage/status by horizon plus equal-cell aggregate for one side."""
    grouped = defaultdict(lambda: defaultdict(list))
    aggregate = defaultdict(list)
    nominal_values = defaultdict(list)
    aggregate_nominal = []
    boundary_disagreements = 0
    for key in keys:
        path = labels[key]
        day, minute, side = key
        spot = Decimal(path["anchor"])
        for horizon in HORIZONS:
            row = path["horizons"][horizon]
            if row["state"] != "COMPLETE":
                continue
            forecast = forecasts[(model, *key)]
            q = forecast["quantiles"][horizon]["90"]
            observed, ranked_anchor = Decimal(row["mae"]), Decimal(q["anchor"])
            ranked_mae = Decimal(q["mae"])
            inclusive = _fraction(observed) * _fraction(ranked_anchor) <= _fraction(ranked_mae) * _fraction(spot)
            strict = _fraction(observed) * _fraction(ranked_anchor) < _fraction(ranked_mae) * _fraction(spot)
            # The float/displayed-bp comparison is audit-only; exact products control.
            bp_observed = float(row["bp"])
            bp_estimate = float(q["bp"])
            boundary_disagreements += int((inclusive, strict) !=
                                          (bp_observed <= bp_estimate, bp_observed < bp_estimate))
            error = max(0.0, bp_observed - bp_estimate)
            relative = error / bp_estimate if not inclusive and bp_estimate != 0 else None
            event = (inclusive, strict, (inclusive, strict) !=
                     (bp_observed <= bp_estimate, bp_observed < bp_estimate), error, relative)
            grouped[horizon][day].append(event)
            aggregate[day].append(event)
            rank_nominal = float(q["rank"]) / (int(forecast["n"]) + 1)
            nominal_values[horizon].append(rank_nominal)
            aggregate_nominal.append(rank_nominal)
    from .evaluation import coverage_row
    result = {}
    for horizon, dates in grouped.items():
        result[horizon] = coverage_row(dates, f"PKC|{model}|{horizon}", fmean(nominal_values[horizon]))
    combined = coverage_row(aggregate, f"PKC|{model}|ALL", fmean(aggregate_nominal)) if aggregate else None
    return {"aggregate": combined, "cells": result, "boundaryDisagreements": boundary_disagreements}


def nslr(paths, spot, isd, *, expected_n=None):
    """Exact cross-product NSLR count; preserve probability as numerator/denominator."""
    spot, isd = Decimal(str(spot)), Decimal(str(isd))
    if not paths or (expected_n is not None and len(paths) != expected_n):
        raise ValueError("selected path population mismatch")
    passed = 0
    for path in paths:
        anchor = Decimal(str(path["anchor"]))
        ok = all(_fraction(path["horizons"][h]["mae"]) * _fraction(spot) <=
                 _fraction(LIMITS[h]) * _fraction(isd) * _fraction(anchor) for h in HORIZONS)
        passed += int(ok)
    return {"J": passed, "n": len(paths), "probability": {"numerator": passed, "denominator": len(paths)}}


def realized_event(path, isd):
    """TRUE/FALSE/UNKNOWN for the candidate's own four-horizon outcome."""
    distance = Decimal(str(isd))
    proven_false = False
    all_complete = True
    for horizon, limit in LIMITS.items():
        row = path["horizons"][horizon]
        if row["state"] == "COMPLETE":
            if _fraction(row["mae"]) > _fraction(limit) * _fraction(distance):
                proven_false = True
        else:
            all_complete = False
            if row.get("observedMae") is not None and _fraction(row["observedMae"]) > \
                    _fraction(limit) * _fraction(distance):
                proven_false = True
    if proven_false:
        return False
    return True if all_complete else None


def brier(probability, event):
    if event is None:
        return None
    p = Fraction(probability["numerator"], probability["denominator"])
    y = Fraction(int(event), 1)
    return (p - y) ** 2


def date_auc(rows):
    """Pairwise ROC AUC with midrank ties; omit dates lacking either class."""
    positives = [Fraction(x[0]) for x in rows if x[1] is True]
    negatives = [Fraction(x[0]) for x in rows if x[1] is False]
    if not positives or not negatives:
        return None
    wins = sum(Fraction(1) if p > n else Fraction(1, 2) if p == n else Fraction(0)
               for p in positives for n in negatives)
    return wins / (len(positives) * len(negatives))


def date_weighted_auc(by_date):
    values = [date_auc(by_date[d]) for d in sorted(by_date)]
    included = [x for x in values if x is not None]
    return (sum(included, Fraction(0)) / len(included) if included else None,
            sum(x is not None for x in values), len(values))


def auc_discrimination_status(interval):
    """One-sided 97.5% lower-bound rule; absent/degenerate intervals stay inconclusive."""
    if interval is None:
        return "INCONCLUSIVE"
    return "DISCRIMINATION_SUPPORTED" if interval[0] > Fraction(1, 2) else "NOT_DEMONSTRATED"


def equal_date_brier(by_date):
    """Equal clocks within date, then equal weight per eligible date."""
    date_scores = {}
    for day, rows in by_date.items():
        values = [brier(row[0], row[1]) for row in rows]
        values = [x for x in values if x is not None]
        if values:
            date_scores[day] = sum(values, Fraction(0)) / len(values)
    return (sum(date_scores.values(), Fraction(0)) / len(date_scores) if date_scores else None,
            date_scores)


def auc_interval(by_date, *, identity, block=5, draws=DRAWS):
    """Date-block bootstrap for equal-date AUC; any degenerate draw voids interval."""
    dates = sorted(by_date)
    if len(dates) < block:
        return {"status": "INCONCLUSIVE", "reason": "INSUFFICIENT_SUPPORT", "interval": None}

    def estimate(indices):
        values = [date_auc(by_date[dates[i]]) for i in indices]
        values = [x for x in values if x is not None]
        return fmean(float(x) for x in values) if values else None

    point = estimate(list(range(len(dates))))
    if point is None:
        return {"status": "INCONCLUSIVE", "reason": "NO_ESTIMABLE_DATE_AUC", "interval": None}
    values, degenerate = [], 0
    for indexes in draw_indices(len(dates), block, identity, draws):
        value = estimate(indexes)
        if value is None:
            degenerate += 1
        else:
            values.append(value)
    return {"status": "ASSESSABLE" if not degenerate else "INCONCLUSIVE",
            "reason": None if not degenerate else "DEGENERATE_RESAMPLES", "estimate": point,
            "interval": None if degenerate else
            (percentile(sorted(values), Fraction(1, 40)), percentile(sorted(values), Fraction(39, 40), upper=True)),
            "degenerateDraws": degenerate, "identity": identity, "dates": len(dates)}


def bootstrap_mean(date_values, *, identity, block=5, draws=DRAWS,
                  lower=Fraction(1, 40), upper=Fraction(39, 40)):
    """Date moving-block interval for a scalar date-level diagnostic."""
    dates = sorted(date_values)
    if len(dates) < block:
        return {"status": "INCONCLUSIVE", "reason": "INSUFFICIENT_SUPPORT", "estimate": None,
                "interval": None, "dates": len(dates)}
    point = fmean(float(date_values[d]) for d in dates)
    estimates = [fmean(float(date_values[dates[i]]) for i in indices)
                 for indices in draw_indices(len(dates), block, identity, draws)]
    return {"status": "ASSESSABLE", "reason": None, "estimate": point,
            "interval": (percentile(sorted(estimates), lower), percentile(sorted(estimates), upper, upper=True)),
            "dates": len(dates), "identity": identity, "degenerateDraws": 0}


def calibration_in_large(probabilities_by_date, events_by_date, *, identity, block=5, draws=DRAWS):
    """Equal-date mean forecast probability minus event rate; complete labels only."""
    date_delta, counts = {}, {"complete": 0, "unknown": 0}
    for day in sorted(set(probabilities_by_date) & set(events_by_date)):
        p = [Fraction(x["numerator"], x["denominator"]) for x in probabilities_by_date[day]]
        if len(p) != len(events_by_date[day]):
            raise ValueError("calibration probability/event alignment mismatch")
        common = [(probability, event) for probability, event in zip(p, events_by_date[day], strict=True)
                  if event is not None]
        known_p = [probability for probability, _ in common]
        y = [event for _, event in common]
        counts["complete"] += len(y)
        counts["unknown"] += len(events_by_date[day]) - len(y)
        if y:
            date_delta[day] = (fmean(float(value) for value in known_p) -
                               fmean(float(int(event)) for event in y))
    if not date_delta:
        return {"status": "INCONCLUSIVE", "reason": "NO_COMPLETE_OUTCOMES", "counts": counts,
                "estimate": None, "interval": None}
    result = bootstrap_mean(date_delta, identity=identity, block=block, draws=draws)
    interval = result["interval"]
    if interval is None:
        calibration_status = "INCONCLUSIVE"
    elif interval[0] > Fraction(5, 100):
        calibration_status = "OVERCONFIDENT"
    elif interval[1] < Fraction(-5, 100):
        calibration_status = "CONSERVATIVE"
    elif interval[0] >= Fraction(-5, 100) and interval[1] <= Fraction(5, 100):
        calibration_status = "ADEQUATE"
    else:
        calibration_status = "INCONCLUSIVE"
    return result | {"counts": counts, "calibrationStatus": calibration_status}


def success_rate_bounds(events_by_date):
    """Equal-date known success lower/upper bounds; unknown outcomes remain in denominator."""
    lower, upper, complete, unknown = [], [], 0, 0
    for events in events_by_date.values():
        if not events:
            continue
        true_n = sum(event is True for event in events)
        false_n = sum(event is False for event in events)
        unknown_n = sum(event is None for event in events)
        n = len(events)
        complete += true_n + false_n
        unknown += unknown_n
        lower.append(Fraction(true_n, n))
        upper.append(Fraction(true_n + unknown_n, n))
    return {"lower": sum(lower, Fraction(0)) / len(lower) if lower else None,
            "upper": sum(upper, Fraction(0)) / len(upper) if upper else None,
            "dates": len(lower), "complete": complete, "unknown": unknown}


def brier_bounds(probability, event):
    """Exact binary-outcome Brier bounds; partial-proven FALSE remains exact."""
    p = Fraction(probability["numerator"], probability["denominator"])
    if event is not None:
        exact = brier(probability, event)
        return exact, exact
    a, b = p ** 2, (1 - p) ** 2
    return min(a, b), max(a, b)


def brier_bounds_by_date(probabilities_by_date, events_by_date):
    """Equal-date lower/upper Brier bounds with all unknowns retained."""
    lows, highs, complete, unknown = [], [], 0, 0
    for day in sorted(set(probabilities_by_date) & set(events_by_date)):
        pairs = [brier_bounds(p, y) for p, y in zip(probabilities_by_date[day], events_by_date[day], strict=True)]
        if pairs:
            lows.append(sum((x[0] for x in pairs), Fraction(0)) / len(pairs))
            highs.append(sum((x[1] for x in pairs), Fraction(0)) / len(pairs))
            complete += sum(y is not None for y in events_by_date[day])
            unknown += sum(y is None for y in events_by_date[day])
    return {"lower": sum(lows, Fraction(0)) / len(lows) if lows else None,
            "upper": sum(highs, Fraction(0)) / len(highs) if highs else None,
            "dates": len(lows), "complete": complete, "unknown": unknown}


def reliability_table(records):
    """Fixed NSLR bands; outcome counts and rates are descriptive, never tuned."""
    bands = ((Fraction(0), Fraction(1, 2)), (Fraction(1, 2), Fraction(7, 10)),
             (Fraction(7, 10), Fraction(85, 100)), (Fraction(85, 100), Fraction(95, 100)),
             (Fraction(95, 100), Fraction(1)))
    rows = []
    for low, high in bands:
        selected = [(day, probability, event) for day, probability, event in records
                    if low <= Fraction(probability["numerator"], probability["denominator"]) < high or
                    (high == 1 and Fraction(probability["numerator"], probability["denominator"]) == 1)]
        known = [event for _, _, event in selected if event is not None]
        rows.append({"band": (str(low), str(high)), "count": len(selected),
                     "complete": len(known), "unknown": len(selected) - len(known),
                     "observedRate": Fraction(sum(int(x) for x in known), len(known)) if known else None,
                     "distinctDates": len({day for day, _, _ in selected})})
    return rows


def draw_indices(n, block, identity, draws=DRAWS):
    """Exact IR009 non-circular moving-block resample stream."""
    if not 1 <= block <= n:
        raise ValueError("invalid bootstrap length")
    stream = f"{PROTOCOL}|{SEED}|{identity}|{n}|{block}|".encode("ascii")
    counter, choices = 0, n - block + 1
    end = 2**256 - (2**256 % choices)
    for _ in range(draws):
        indexes = []
        while len(indexes) < n:
            value = int.from_bytes(sha256(stream + counter.to_bytes(8, "big")).digest(), "big")
            counter += 1
            if value < end:
                start = value % choices
                indexes.extend(range(start, start + block))
        yield indexes[:n]


def percentile(sorted_values, probability, *, upper=False):
    rank = probability * (len(sorted_values) - 1)
    index = (-(-rank.numerator // rank.denominator) if upper else
             rank.numerator // rank.denominator)
    return sorted_values[index]


def paired_relative_pinball(by_date_cells, *, identity, block=5, draws=DRAWS):
    """Equal-date/equal-cell relative pinball reduction, preserving degenerate draws.

    Each date maps to a sequence of (challenger loss, reference loss) pairs.
    Every resample recomputes each reference-cell mean using the sampled dates.
    """
    dates = sorted(by_date_cells)
    if len(dates) < block:
        return {"status": "INCONCLUSIVE", "reason": "INSUFFICIENT_SUPPORT", "interval": None}
    width = len(by_date_cells[dates[0]])
    if any(len(by_date_cells[d]) != width for d in dates):
        raise ValueError("cell count mismatch")

    def estimate_totals(cell_totals):
        cells = []
        for challenger, reference in cell_totals:
            if reference == 0:
                return None
            cells.append((reference - challenger) / reference)
        return fmean(cells)

    # Match IR009's binary64 operation order: aggregate date rows by cell,
    # then calculate the equal-cell mean of relative reductions.
    point_totals = [(sum(float(by_date_cells[day][cell][0]) for day in dates),
                     sum(float(by_date_cells[day][cell][1]) for day in dates))
                    for cell in range(width)]
    point = estimate_totals(point_totals)
    if point is None:
        return {"status": "INCONCLUSIVE", "reason": "DEGENERATE_REFERENCE", "estimate": None,
                "interval": None, "degenerateDraws": 0}
    n = len(dates)
    tail = n % block or block
    totals = {(start, length): [
        (sum(float(by_date_cells[dates[index]][cell][0]) for index in range(start, start + length)),
         sum(float(by_date_cells[dates[index]][cell][1]) for index in range(start, start + length)))
        for cell in range(width)]
        for length in {tail, block} for start in range(n - block + 1)}
    values, degenerate = [], 0
    for indexes in draw_indices(n, block, identity, draws):
        segments = [totals[(indexes[i], min(block, n - i))] for i in range(0, n, block)]
        combined = [(sum(segment[cell][0] for segment in segments),
                     sum(segment[cell][1] for segment in segments)) for cell in range(width)]
        value = estimate_totals(combined)
        if value is None:
            degenerate += 1
        else:
            values.append(value)
    return {"status": "ASSESSABLE" if not degenerate else "INCONCLUSIVE",
            "reason": None if not degenerate else "DEGENERATE_RESAMPLES", "estimate": point,
            "interval": (None if degenerate else
                         (percentile(sorted(values), PC_FAMILY_LOWER),
                          percentile(sorted(values), PC_FAMILY_UPPER, upper=True))),
            "degenerateDraws": degenerate, "identity": identity, "dates": len(dates)}


def paired_two_side_relative_pinball(side_date_cells, *, identity, block=5, draws=DRAWS):
    """Equal-side PC1/PC2 estimand with a joint date-block stream.

    ``side_date_cells`` maps PCS/CCS to their own date -> cells input. A single
    block stream is drawn over the union calendar. Each side uses multiplicity
    counts only for dates in its own support. This retains paired PCS/CCS
    dependence on dates shared by both sides while allowing side-specific
    support, as required by the C-S3 integration.
    """
    if set(side_date_cells) != {"PCS", "CCS"}:
        raise ValueError("combined PC estimand requires PCS and CCS")
    dates_by_side = {side: sorted(rows) for side, rows in side_date_cells.items()}
    if any(not dates for dates in dates_by_side.values()):
        return {"status": "INCONCLUSIVE", "reason": "INSUFFICIENT_SIDE_SUPPORT",
                "estimate": None, "interval": None, "degenerateDraws": 0,
                "sideDates": {side: len(dates) for side, dates in dates_by_side.items()}}
    calendar = sorted(set(dates_by_side["PCS"]) | set(dates_by_side["CCS"]))
    if len(calendar) < block:
        return {"status": "INCONCLUSIVE", "reason": "INSUFFICIENT_SUPPORT", "interval": None,
                "dates": len(calendar)}
    widths = {side: len(next(iter(side_date_cells[side].values()))) for side in ("PCS", "CCS")}
    if any(not rows or any(len(cells) != widths[side] for cells in rows.values())
           for side, rows in side_date_cells.items()):
        raise ValueError("empty side or cell count mismatch")

    def estimate(side, counts):
        rows = side_date_cells[side]
        totals = [(sum(float(rows[d][cell][0]) * counts.get(d, 0) for d in rows),
                   sum(float(rows[d][cell][1]) * counts.get(d, 0) for d in rows))
                  for cell in range(widths[side])]
        if any(reference == 0 for _challenger, reference in totals):
            return None
        return fmean((reference - challenger) / reference for challenger, reference in totals)

    unit = {d: 1 for d in calendar}
    points = {side: estimate(side, unit) for side in ("PCS", "CCS")}
    if any(value is None for value in points.values()):
        return {"status": "INCONCLUSIVE", "reason": "DEGENERATE_REFERENCE", "estimate": None,
                "interval": None, "degenerateDraws": 0, "dates": len(calendar)}
    point = fmean(points.values())
    values, degenerate = [], 0
    stream_identity = f"{identity}|JOINT_PCS_CCS"
    for indexes in draw_indices(len(calendar), block, stream_identity, draws):
        counts = defaultdict(int)
        for index in indexes:
            counts[calendar[index]] += 1
        side_estimates = [estimate(side, counts) for side in ("PCS", "CCS")]
        if any(value is None for value in side_estimates):
            degenerate += 1
        else:
            values.append(fmean(side_estimates))
    return {"status": "ASSESSABLE" if not degenerate else "INCONCLUSIVE",
            "reason": None if not degenerate else "DEGENERATE_RESAMPLES", "estimate": point,
            "sideEstimates": points,
            "interval": None if degenerate else
            (percentile(sorted(values), PC_FAMILY_LOWER),
             percentile(sorted(values), PC_FAMILY_UPPER, upper=True)),
            "degenerateDraws": degenerate, "identity": stream_identity,
            "dates": len(calendar), "sideDates": {s: len(dates_by_side[s]) for s in dates_by_side}}


def paired_two_side_brier(side_date_pairs, *, identity, block=5, draws=DRAWS):
    """Equal-side paired Brier improvement with a shared PCS/CCS date stream.

    Each side maps dates to (challenger, reference) date means. Side-specific
    supports are respected while shared dates receive the same block weights.
    """
    if set(side_date_pairs) != {"PCS", "CCS"}:
        raise ValueError("combined Brier estimand requires PCS and CCS")
    if any(not rows for rows in side_date_pairs.values()):
        return {"status": "INCONCLUSIVE", "reason": "INSUFFICIENT_SIDE_SUPPORT",
                "estimate": None, "interval": None, "degenerateDraws": 0,
                "sideDates": {side: len(rows) for side, rows in side_date_pairs.items()}}
    calendar = sorted(set().union(*(set(rows) for rows in side_date_pairs.values())))
    if len(calendar) < block:
        return {"status": "INCONCLUSIVE", "reason": "INSUFFICIENT_SUPPORT", "estimate": None,
                "interval": None, "dates": len(calendar)}

    def estimate(side, counts):
        rows = side_date_pairs[side]
        n = sum(counts.get(day, 0) for day in rows)
        if n == 0:
            return None
        challenger = sum(float(rows[day][0]) * counts.get(day, 0) for day in rows)
        reference = sum(float(rows[day][1]) * counts.get(day, 0) for day in rows)
        if reference == 0:
            return None
        return (reference - challenger) / reference

    unit = {day: 1 for day in calendar}
    points = {side: estimate(side, unit) for side in ("PCS", "CCS")}
    if any(value is None for value in points.values()):
        return {"status": "INCONCLUSIVE", "reason": "DEGENERATE_REFERENCE", "estimate": None,
                "interval": None, "degenerateDraws": 0, "dates": len(calendar)}
    values, degenerate = [], 0
    stream_identity = f"{identity}|JOINT_PCS_CCS"
    for indexes in draw_indices(len(calendar), block, stream_identity, draws):
        counts = defaultdict(int)
        for index in indexes:
            counts[calendar[index]] += 1
        estimates = [estimate(side, counts) for side in ("PCS", "CCS")]
        if any(value is None for value in estimates):
            degenerate += 1
        else:
            values.append(fmean(estimates))
    return {"status": "ASSESSABLE" if not degenerate else "INCONCLUSIVE",
            "reason": None if not degenerate else "DEGENERATE_RESAMPLES",
            "estimate": fmean(points.values()), "sideEstimates": points,
            "interval": None if degenerate else
            (percentile(sorted(values), PC_FAMILY_LOWER),
             percentile(sorted(values), PC_FAMILY_UPPER, upper=True)),
            "degenerateDraws": degenerate, "identity": stream_identity,
            "dates": len(calendar),
            "sideDates": {side: len(rows) for side, rows in side_date_pairs.items()}}


def p90_guard(challenger_status, challenger_coverage, reference_coverage):
    """IR010 guard: UNDERSTATED or >3pp coverage deficit blocks PASS.

    SUSPECTED is retained as a warning label, not upgraded to ADEQUATE.
    """
    if challenger_status is None or challenger_coverage is None or reference_coverage is None or \
            challenger_status in ("INSUFFICIENT_SUPPORT", "INCONCLUSIVE"):
        return {"status": "INCONCLUSIVE", "reason": "INSUFFICIENT_GUARD_SUPPORT"}
    if challenger_status == "UNDERSTATED":
        return {"status": "BLOCK", "reason": "P90_UNDERSTATED"}
    if challenger_coverage < reference_coverage - 0.03:
        return {"status": "BLOCK", "reason": "P90_COVERAGE_GAP"}
    if challenger_status == "SUSPECTED":
        return {"status": "WARNING", "reason": "P90_SUSPECTED"}
    return {"status": "PASS", "reason": None}


def sensitivity_status(primary, sensitivity, supported):
    if not supported:
        return "INSUFFICIENT_SUPPORT"
    if primary is None or sensitivity is None:
        return "UNAVAILABLE"
    threshold = Fraction(2, 100)
    if primary == 0 or sensitivity == 0 or (primary > 0) != (sensitivity > 0) or (
            (primary >= threshold) != (sensitivity >= threshold)):
        return "CONFIGURATION-SENSITIVE"
    return "CONFIGURATION-ROBUST"


def local_verdict(support, estimate, interval, *, family, july=None, october=None,
                  all_model=None, block10_lower=None, points_estimate=None,
                  p90_guard_status="PASS"):
    """Local comparison verdict; never raises or globally stops other analyses."""
    if support["status"] != "ASSESSABLE":
        return "INCONCLUSIVE", tuple(support["reasons"])
    if estimate is None or interval is None:
        return "INCONCLUSIVE", ("UNAVAILABLE_INFERENCE",)
    lower, upper = interval
    if upper < 0:
        return "FAIL", ("HARM",)
    if p90_guard_status == "INCONCLUSIVE":
        return "INCONCLUSIVE", ("P90_GUARD_SUPPORT",)
    guards = (july, october, all_model, block10_lower)
    points_ok = family in ("PC1", "PC2") and points_estimate is not None and points_estimate > 0
    points_guard = points_ok if family in ("PC1", "PC2") else True
    if lower > 0 and estimate >= Fraction(2, 100) and all(x is not None and x > 0 for x in guards) \
            and points_guard and p90_guard_status not in ("BLOCK",):
        return "PASS", ()
    if upper < Fraction(2, 100):
        return "FAIL", ("NO_PRACTICAL_BENEFIT",)
    return "INCONCLUSIVE", ("GUARD_OR_PRECISION",)
