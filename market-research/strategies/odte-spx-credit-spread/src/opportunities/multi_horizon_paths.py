"""MR028 retrospective path labels and morning opportunity structures."""
from collections import defaultdict
from itertools import groupby

from phase1.data import BAR

PRIMARY = ("15", "30", "60", "120")
LIMITS = dict(zip(PRIMARY, (5, 10, 15, 20), strict=True))
STAGES = tuple(zip(PRIMARY, PRIMARY[1:]))


def recurrence(steps):
    """Require an observed close reset and a separate later excursion bar."""
    expanded = reset = False
    for _, adverse, close in steps:
        if adverse > 10:
            if reset:
                return True
            expanded = True
        if expanded and close <= 5:
            reset = True
    return False


def describe(paths):
    values = {h: paths[h]["adverse"] if paths[h] else None for h in PRIMARY}
    ordered = [v for v in values.values() if v is not None]
    if any(v < 0 for v in ordered) or ordered != sorted(ordered):
        raise ValueError("MR020 adverse excursions must be nonnegative and nondecreasing")
    complete = len(ordered) == len(PRIMARY)
    failures = [h for h, value in values.items() if value is not None and value > LIMITS[h]]
    slr = False if failures else True if complete else None
    early = values["15"] is not None and values["15"] <= 5
    delayed = not slr if complete and early else None
    terminal = paths["120"]["terminal"] if paths["120"] else None
    repeated = recurrence(paths["120"]["steps"]) if paths["120"] else None
    recovered = values["30"] > 10 and terminal <= 5 if values["30"] is not None and terminal is not None else None
    persistent = values["60"] > 15 and terminal > 10 if values["60"] is not None and terminal is not None else None
    flags = (slr, delayed, repeated, recovered, persistent)
    category = next((f"P{n}" for n, flag in enumerate(flags, 1) if flag), "P6") if complete else "P7"
    first = min((paths[h]["first"][str(LIMITS[h])] for h in failures), default=None)
    increases = {}
    for a, b in STAGES:
        x, y = values[a], values[b]
        increases[f"{a}_{b}"] = y - x if x is not None and y is not None else None
    return {"complete": complete, "slr": slr, "early_safe": early if values["15"] is not None else None,
            "delayed": delayed, "delayed_unconditional": bool(delayed) if complete else None,
            "failure_horizon": failures[0] if failures else None, "first_violation": first,
            "incremental_peaks": increases, "later_anchor": {f"{a}_{b}": None for a, b in STAGES}, "category": category,
            "flags": dict(zip(("slr", "delayed", "repeated", "recovered", "persistent"), flags, strict=True))}


def windows(risk):
    for (day, side), items in groupby(sorted(risk, key=lambda r: (r["day"], r["side"], r["entry"])),
                                      key=lambda r: (r["day"], r["side"])):
        marks = {r["entry"]: r["label"]["slr"] if r["label"]["complete"] else None for r in items}
        active = [t for t, v in marks.items() if v is True]
        for _, group in groupby(enumerate(active), lambda q: q[1] - BAR*q[0]):
            times = [t for _, t in group]
            start, stop = times[0], times[-1]
            yield {"day": day, "side": side, "start": start, "end": stop, "marks": len(times),
                   "duration": (stop-start)/60, "stable": len(times) >= 3,
                   "left_censored": marks.get(start-BAR) is None,
                   "right_censored": marks.get(stop+BAR) is None,
                   "clock": "core" if stop < 39600 else "extension" if start >= 39600 else "crosses_11"}


def shared(risk):
    grouped = defaultdict(dict)
    for r in risk:
        grouped[r["day"], r["entry"]][r["side"]] = r
    for (day, at), rows in grouped.items():
        p, c = (rows[s] for s in ("PUT", "CALL"))
        pair = p["label"], c["label"]
        category = "unsupported"
        if all(x["complete"] for x in pair):
            category = {(True, True): "both", (True, False): "put_only",
                        (False, True): "call_only", (False, False): "neither"}[tuple(x["slr"] for x in pair)]
        gaps = {h: p["paths"][h]["adverse"] - c["paths"][h]["adverse"]
                if p["paths"][h] and c["paths"][h] else None for h in PRIMARY}
        yield {"day": day, "entry": at, "category": category, "put_minus_call": gaps}
