"""Independent, deliberately simple Package C statistical oracle.

Used only by synthetic verification. It does not import Package C evaluator
functions or read repository data/artifacts.
"""
from fractions import Fraction
from hashlib import sha256
from decimal import Decimal
from statistics import fmean
from statistics import fmean

PREFIX = "IRACS-VALIDATION-0.2|IRACS-IR009-20261209|"


def resamples(n, length, identity, count):
    m = n - length + 1
    ceiling = (1 << 256) - ((1 << 256) % m)
    counter = 0
    for _ in range(count):
        picked = []
        while len(picked) < n:
            text = f"{PREFIX}{identity}|{n}|{length}|".encode("ascii")
            raw = sha256(text + counter.to_bytes(8, "big")).digest()
            counter += 1
            candidate = int.from_bytes(raw, "big", signed=False)
            if candidate < ceiling:
                start = candidate % m
                picked.extend(start + offset for offset in range(length))
        yield picked[:n]


def order_stat(values, numerator, denominator, upper=False):
    ordered = sorted(values)
    product = numerator * (len(ordered) - 1)
    floor_rank = product // denominator
    rank = (floor_rank + (product % denominator != 0)) if upper else floor_rank
    return ordered[rank]


def auc_block_interval(data, identity, length, count):
    """Independent date-weighted AUC and block interval, retaining degenerate draws."""
    days = sorted(data)

    def estimate(indices):
        values = [auc_per_day(data[days[index]]) for index in indices]
        values = [float(value) for value in values if value is not None]
        return fmean(values) if values else None

    point = estimate(range(len(days)))
    samples, degenerate = [], 0
    for indices in resamples(len(days), length, identity, count):
        value = estimate(indices)
        if value is None:
            degenerate += 1
        else:
            samples.append(value)
    return {"estimate": point, "interval": None if degenerate else
            (order_stat(samples, 1, 40), order_stat(samples, 39, 40, True)), "degenerate": degenerate}


def calibration_block_interval(probabilities, events, identity, length, count):
    """Independent equal-date calibration-in-large calculation and block interval."""
    days, deltas, complete, unknown = [], [], 0, 0
    for day in sorted(set(probabilities) & set(events)):
        paired = list(zip(probabilities[day], events[day], strict=True))
        known = [(float(Fraction(p["numerator"], p["denominator"])), int(event))
                 for p, event in paired if event is not None]
        complete += len(known)
        unknown += len(paired) - len(known)
        if known:
            days.append(day)
            deltas.append(fmean(p for p, _ in known) - fmean(float(event) for _, event in known))
    if not days:
        return {"estimate": None, "interval": None, "complete": complete, "unknown": unknown}
    estimate = fmean(deltas)
    samples = [fmean(deltas[index] for index in indexes)
               for indexes in resamples(len(days), length, identity, count)]
    return {"estimate": estimate,
            "interval": (order_stat(samples, 1, 40), order_stat(samples, 39, 40, True)),
            "complete": complete, "unknown": unknown}


def local_decision(support_status, estimate, interval, family, *, july=None, october=None,
                   all_model=None, block10_lower=None, points_estimate=None, p90="PASS"):
    """Small independent implementation of the frozen local progression gate."""
    if support_status != "ASSESSABLE" or estimate is None or interval is None:
        return "INCONCLUSIVE"
    lower, upper = interval
    if upper < 0:
        return "FAIL"
    if p90 == "INCONCLUSIVE":
        return "INCONCLUSIVE"
    guards = (july, october, all_model, block10_lower)
    points_ok = family in ("PC1", "PC2") and points_estimate is not None and points_estimate > 0
    if lower > 0 and estimate >= 0.02 and all(x is not None and x > 0 for x in guards) and \
            (family not in ("PC1", "PC2") or points_ok) and p90 not in ("BLOCK",):
        return "PASS"
    if upper < 0.02:
        return "FAIL"
    return "INCONCLUSIVE"


def sensitivity_label(primary, sensitivity, supported):
    if not supported:
        return "INSUFFICIENT_SUPPORT"
    if primary is None or sensitivity is None:
        return "UNAVAILABLE"
    if primary == 0 or sensitivity == 0 or (primary > 0) != (sensitivity > 0) or \
            ((primary >= Fraction(2, 100)) != (sensitivity >= Fraction(2, 100))):
        return "CONFIGURATION-SENSITIVE"
    return "CONFIGURATION-ROBUST"


def paired_reduction(data, identity, length, count):
    days = sorted(data)
    cell_count = len(data[days[0]])

    def calculate(cell_totals):
        reductions = []
        for challenger, reference in cell_totals:
            if reference == 0.0:
                return None
            reductions.append((reference - challenger) / reference)
        return fmean(reductions)

    point_totals = [(sum(float(data[day][cell][0]) for day in days),
                     sum(float(data[day][cell][1]) for day in days))
                    for cell in range(cell_count)]
    estimate = calculate(point_totals)
    if estimate is None:
        return {"estimate": None, "interval": None, "degenerate": 0}
    n = len(days)
    tail = n % length or length
    segments_by_start_length = {
        (start, segment_length): [
            (sum(float(data[days[index]][cell][0]) for index in range(start, start + segment_length)),
             sum(float(data[days[index]][cell][1]) for index in range(start, start + segment_length)))
            for cell in range(cell_count)]
        for segment_length in {tail, length} for start in range(n - length + 1)
    }
    sampled, bad = [], 0
    for indices in resamples(len(days), length, identity, count):
        segments = [segments_by_start_length[(indices[pos], min(length, n - pos))]
                    for pos in range(0, n, length)]
        totals = [(sum(segment[cell][0] for segment in segments),
                   sum(segment[cell][1] for segment in segments)) for cell in range(cell_count)]
        result = calculate(totals)
        if result is None:
            bad += 1
        else:
            sampled.append(result)
    return {"estimate": estimate,
            "interval": None if bad else (order_stat(sampled, 1, 60), order_stat(sampled, 59, 60, True)),
            "degenerate": bad}


def joint_path_count(paths, spot, isd):
    bounds = {"H15": Decimal("0.40"), "H30": Decimal("0.50"),
              "H60": Decimal("0.80"), "H120": Decimal("1.00")}
    current_spot, distance = Fraction(Decimal(str(spot))), Fraction(Decimal(str(isd)))
    passed = 0
    for path in paths:
        historical_spot = Fraction(Decimal(path["anchor"]))
        if all(Fraction(Decimal(path["horizons"][name]["mae"])) * current_spot <=
               Fraction(threshold) * distance * historical_spot for name, threshold in bounds.items()):
            passed += 1
    return passed, len(paths)


def auc_per_day(rows):
    positives = [Fraction(score) for score, label in rows if label]
    negatives = [Fraction(score) for score, label in rows if not label]
    if len(positives) == 0 or len(negatives) == 0:
        return None
    wins = Fraction(0)
    for positive in positives:
        for negative in negatives:
            wins += 1 if positive > negative else Fraction(1, 2) if positive == negative else 0
    return wins / (len(positives) * len(negatives))
