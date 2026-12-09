"""Package B joint underlying paths and quantiles, for synthetic verification."""
from decimal import Decimal, localcontext
from fractions import Fraction

from .artifacts import canonical, sha
from .calendar import CLOCKS
from .census_contract import digest
from .data import decimal_text
from .release import validate_support
from .support import HORIZONS, build, project, read_validity

VALUES = "IRACS-RISK-VALUES-0.1"
PREDICTION = "IRACS-PREDICTION-0.1"
SIDES = ("CCS", "PCS")
LEVELS = (50, 80, 90)


def bp(value, anchor):
    return (float(value) / float(anchor)) * 10000


def difference(a, b):
    with localcontext() as context:
        context.prec = max(a.adjusted(), b.adjusted()) - min(a.as_tuple().exponent, b.as_tuple().exponent) + 3
        return a - b


def labels(prefix, source_identity):
    digest(source_identity)
    day = prefix.session.day
    validity = read_validity(project(prefix), (day,))
    for minute in CLOCKS:
        support = build(validity, minute)
        slot = prefix.bars.get(minute)
        anchor = slot.accepted[3] if slot and support["anchor_valid"] else None
        joint = sha(canonical([VALUES, day, minute, prefix.version, source_identity]))
        for side in SIDES:
            horizons = {}
            for h, end in zip(HORIZONS, (minute+15, minute+30, minute+60, minute+120, 945)):
                flag = support["horizons"][h]
                status = flag["state"]
                effective = status in ("COMPLETE", "PARTIAL")
                points = [(t, prefix.bars[t].accepted[1 if side == "CCS" else 2])
                          for t in range(minute+5, end+1, 5) if effective and t not in flag["missing"]]
                peak = None
                peak_time = None
                if points:
                    peak_time, extreme = (max if side == "CCS" else min)(points, key=lambda entry: entry[1])
                    peak = max(Decimal(0), difference(extreme, anchor) if side == "CCS" else difference(anchor, extreme))
                exact = peak if status == "COMPLETE" else None
                horizons[h] = {"state": status, "end": end if status != "NOT_APPLICABLE" else None,
                               "missing": flag["missing"] if status != "NOT_APPLICABLE" else [],
                               "expected": flag["expected"] if status != "NOT_APPLICABLE" else 0,
                               "valid": flag["valid"] if status != "NOT_APPLICABLE" else 0,
                               "observedMae": decimal_text(peak) if peak is not None else None,
                               "mae": decimal_text(exact) if exact is not None else None,
                               "bp": repr(bp(exact, anchor)) if exact is not None else None,
                               "timeToMae": peak_time-minute if exact else None}
            yield {"schema": VALUES, "day": day, "minute": minute, "side": side, "joint": joint,
                   "contract": prefix.version, "source": source_identity,
                   "anchor": decimal_text(anchor) if anchor is not None else None,
                   "anchor_status": slot.status if slot else "BAR_MISSING", "horizons": horizons}


def validate_values(rows, support, day, contract):
    validate_support(support, day, contract)
    keys = [(m, side) for m in CLOCKS for side in SIDES]
    if [(r["minute"], r["side"]) for r in rows] != keys:
        raise ValueError("wrong joint risk path grid")
    for index, (pcs, ccs, flags) in enumerate(zip(rows[::2], rows[1::2], support, strict=True)):
        minute = CLOCKS[index]
        joined = {r["joint"] for r in (pcs, ccs)}
        if len(joined) != 1 or pcs["anchor"] != ccs["anchor"] or pcs["source"] != ccs["source"]:
            raise ValueError("directional path identity differs")
        for row in (pcs, ccs):
            if (set(row) != {"schema","day","minute","side","joint","contract","source","anchor","anchor_status","horizons"}
                    or row["schema"] != VALUES or row["day"] != day or row["contract"] != contract
                    or (row["anchor"] is not None) != flags["anchor_valid"]
                    or set(row["horizons"]) != set(HORIZONS)
                    or row["joint"] != sha(canonical([VALUES, day, minute, contract, digest(row["source"])]))):
                raise ValueError("invalid risk path provenance")
            previous = Fraction(0)
            for h in HORIZONS:
                cell, flag = row["horizons"][h], flags["horizons"][h]
                state = cell["state"]
                if (state != flag["state"] or
                        (cell["mae"] is not None) != (state == "COMPLETE") or
                        (cell["observedMae"] is not None) != (state in ("COMPLETE", "PARTIAL")) or
                        (cell["bp"] is not None) != (state == "COMPLETE")):
                    raise ValueError("risk path disagrees with authenticated support")
                if state != "NOT_APPLICABLE" and any(cell[k] != flag[k] for k in ("expected","valid","missing")):
                    raise ValueError("slot accounting differs")
                if cell["observedMae"] is not None:
                    magnitude = Fraction(cell["observedMae"])
                    if magnitude < previous:
                        raise ValueError("nonmonotone observed MAE")
                    previous = magnitude
                if state == "COMPLETE" and (cell["observedMae"] != cell["mae"] or
                                             repr(bp(cell["mae"],row["anchor"])) != cell["bp"]):
                    raise ValueError("wrong risk representation")


def rank(level, n):
    if level not in LEVELS or n < 0:
        raise ValueError("invalid quantile request")
    return (level*(n+1)+99)//100


def predict(availability, earlier):
    for mark in availability:
        day = mark["day"]
        for decision in mark["availability"]:
            selections = [entry[:3] for entry in decision["selected"]]
            if (any(d >= day for d, _, _ in selections) or len({d for d, _, _ in selections}) != len(selections)
                    or (decision["state"] == "SUPPORTED") != bool(selections)):
                raise ValueError("invalid selected path set")
            n = len(selections)
            for side in SIDES:
                chosen = [earlier[(d, minute, side)] for d, minute, _ in selections]
                if any(any(path["horizons"][h]["state"] != "COMPLETE" for h in HORIZONS[:4]) for path in chosen):
                    raise ValueError("selected path unavailable")
                quantiles = {}
                previous = [0.0] * len(LEVELS)
                for h in HORIZONS:
                    ready = n and all(row["horizons"][h]["state"] == "COMPLETE" for row in chosen)
                    ranked = sorted(enumerate(chosen), key=lambda x: float(x[1]["horizons"][h]["bp"])) if ready else []
                    levels = {}
                    for i, p in enumerate(LEVELS):
                        k = rank(p, n)
                        if k <= len(ranked):
                            j, path = ranked[k-1]
                            value = path["horizons"][h]["bp"]
                            if float(value) < previous[i]:
                                raise ValueError("nonmonotone quantile over horizons")
                            previous[i] = float(value)
                            levels[str(p)] = {"rank": k, "bp": value, "joint": path["joint"],
                                              "path": selections[j], "mae": path["horizons"][h]["mae"],
                                              "anchor": path["anchor"], "state": "SUPPORTED"}
                        else:
                            levels[str(p)] = {"rank": k if n else None, "bp": None, "joint": None,
                                              "path": None, "mae": None, "anchor": None, "state": "UNKNOWN"}
                    quantiles[h] = levels
                yield {"schema": PREDICTION, "day": day, "minute": mark["minute"], "side": side,
                       "inputDigest": mark["inputDigest"], "n": n, "selected": selections,
                       "quantiles": quantiles, **{k: decision[k] for k in
                           ("model","pool","profile","limit","state","reason","comparable_dates")}}
