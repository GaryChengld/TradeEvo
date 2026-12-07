"""Registered MR028 contrasts, using MR020 matching and inherited date blocks."""
from collections import Counter, defaultdict
from statistics import mean

from context_signals.market import reference
from displacement_market import dist
from location_metrics import estimate as directional_estimate
from multi_horizon_paths import PRIMARY, STAGES
from pattern_discovery.stats import holm
from risk_discovery_market import exposure, match

SIDE = dict(zip((f"C{n:02}" for n in range(1, 7)), ("PUT", "CALL", "PUT", "CALL", "CALL", "CALL"), strict=True))


def membership(row, condition):
    if condition in ("C01", "C02"):
        return exposure(row, SIDE[condition], "C02")
    if condition in ("C03", "C04"):
        return exposure(row, SIDE[condition], "C01")
    if condition == "C05":
        return row["signals"]["B"]
    if row["signals"]["E04"] is True:
        return True
    return False if reference(row, "B_without_ADD") is True else None


def range15(row):
    return row["ranges"]["15"]


def range30(row):
    return row["ranges"]["30"]


def return_sign(row):
    x = row["ret15"]
    return None if x is None else int(x > 0) - int(x < 0)


def selection(features, condition):
    applicable = [r for r in features if range15(r) is not None and range30(r) is not None]
    a = [r for r in applicable if membership(r, condition) is True]
    b = [r for r in applicable if membership(r, condition) is False]
    if condition in ("C05", "C06"):
        compatible = lambda x, y: return_sign(x) is not None and return_sign(x) == return_sign(y)
    else:
        compatible = None
    return a, b, match(a, b, (range30,) if condition == "C05" else (range15, range30), compatible)


def diff(links, fn, blocks, directional=False):
    groups = defaultdict(list)
    for a, b in links:
        x, y = fn(a), fn(b)
        if x is not None and y is not None:
            groups[a["day"]].append(float(x) - float(y))
    n = sum(map(len, groups.values()))
    if directional:
        value = directional_estimate(blocks, [{"day": d, "value": mean(v)} for d, v in groups.items()], "value", 1)
    else:
        value = blocks.evaluate(groups)
    return value | {"pairs": n, "pooled": sum(map(sum, groups.values())) / n if n else None}


def slr(row):
    return row["label"]["slr"] if row["label"]["complete"] else None


def raw(a, b, fn):
    def groups(rows):
        values = defaultdict(list)
        for r in rows:
            v = fn(r)
            if v is not None:
                values[r["day"]].append(v)
        return values
    x, y = groups(a), groups(b)
    days = sorted(x.keys() & y.keys())
    px, py = [v for g in x.values() for v in g], [v for g in y.values() for v in g]
    return {"equal_date_overlap": mean(mean(x[d])-mean(y[d]) for d in days) if days else None,
            "shared_dates": len(days), "exposed": len(px), "reference": len(py),
            "pooled": mean(px) - mean(py) if px and py else None}


def binning(value, edges):
    return str(sum(value >= x for x in edges)) if value is not None else "unknown"


def strata(feature):
    return {"month": feature["day"][:7], "segment": str(feature["segment"]),
            "core": "core" if feature["core"] else "extension",
            "opening": "complete" if feature["opening"] else "incomplete",
            "vix": binning(feature["vix_level"], (15, 25)),
            "range30": binning(range30(feature), (10, 20))}


def support_map(links, features, blocks):
    groups = defaultdict(list)
    for a, b in links:
        for name, value in strata(features[a["day"], a["entry"]]).items():
            groups[name, value].append((a, b))
    result = defaultdict(dict)
    for (name, value), rows in sorted(groups.items()):
        result[name][value] = diff(rows, slr, blocks)
    result["leave_month"] = {m: diff([(a, b) for a, b in links if a["day"][:7] != m], slr, blocks)
                             for m in sorted({d[:7] for d in blocks.dates})}
    return dict(result)


def adverse(row, h, metric="adverse"):
    result = row["paths"][h]
    return result[metric] if result else None


def tails(links, h, blocks):
    a, b = (dist([adverse(pair[i], h) for pair in links if all(adverse(r, h) is not None for r in pair)]) for i in (0, 1))
    rates = {}
    for threshold in (10, 20, 30):
        rates[str(threshold)] = diff(links, lambda r: int(adverse(r, h) > threshold)
                                     if adverse(r, h) is not None else None, blocks)
    return {"exposed": a, "reference": b, "over": rates,
            **{k: a[k] - b[k] if k in a and k in b else None for k in ("p90", "p95")}}


def gates(result):
    e = result["E01"]
    long = result["E06_common"]
    def below(value, bound):
        return value is not None and value < bound

    return {"pairs": e["pairs"] >= 50, "dates": e["sessions"] >= 30,
            "gain": e["mean"] is not None and e["mean"] >= .10,
            "interval": e["ci_low"] is not None and e["ci_low"] > 0,
            "holm": e["holm_p"] < .05,
            "chronology": sum(p["mean"] > 0 for p in e["chronology"].values()) >= 2,
            "tail_p95_60": below(long["60"]["p95"], 5),
            "tail_p95_120": below(long["120"]["p95"], 5),
            "tail_strict_over30_120": below(long["120"]["over"]["30"]["mean"], .05)}


def estimates(features, index, blocks):
    reports, ledger = {}, []
    feat = {(r["day"], r["entry"]): r for r in features}
    for condition, side in SIDE.items():
        a, b, pairs = selection(features, condition)
        links, unique = [], {}
        balance = defaultdict(list)
        for p in pairs:
            day, t, u = (p[k] for k in ("day", "exposed", "reference"))
            x, y = index[day, t, side], index[day, u, side]
            links.append((x, y))
            unique.setdefault((day, u), (x, y))
            support = x["label"]["complete"] and y["label"]["complete"]
            for h in ("15", "30"):
                balance[h].append(feat[day, t]["ranges"][h] - feat[day, u]["ranges"][h])
            ledger.append(p | {"condition": condition, "side": side, "paired_complete": support})
        common = [(x, y) for x, y in links if x["label"]["complete"] and y["label"]["complete"]]
        references = Counter((y["day"], y["entry"]) for _, y in common)
        raw_lists = [[index[r["day"], r["entry"], side] for r in group] for group in (a, b)]
        primary = diff(links, slr, blocks, True)
        primary["holm_input"] = primary["directional_p"] if primary["directional_p"] is not None else 1.
        row = {"side": side, "eligible_exposed": len(a), "eligible_reference": len(b),
               "matched": len(pairs), "unmatched": len(a) - len(pairs),
               "range_balance": {h: dist(v) for h, v in balance.items()},
               "unique_references": len(references), "reference_reuse": len(common)-len(references),
               "max_reference_use": max(references.values(), default=0),
               "raw_E01": raw(*raw_lists, slr), "E01": primary,
               "E02": diff(links, lambda r: r["label"]["delayed_unconditional"], blocks),
               "E03": diff(links, lambda r: r["label"]["delayed"], blocks),
               "E04": {h: {m: diff(links, lambda r: adverse(r, h, m), blocks)
                            for m in ("adverse", "adverse_bp", "terminal")} for h in PRIMARY},
               "E05": {f"{x}_{y}": diff(links, lambda r: r["label"]["incremental_peaks"][f"{x}_{y}"], blocks)
                       for x, y in STAGES},
               "E06": {h: tails(links, h, blocks) for h in PRIMARY},
               "E06_common": {h: tails(common, h, blocks) for h in ("60", "120")},
               "stability": support_map(common, feat, blocks),
               "unique_reference_sensitivity": diff(unique.values(), slr, blocks)}
        reports[condition] = row
    holm([r["E01"] for r in reports.values()], "holm_input")
    for row in reports.values():
        row["gates"] = gates(row)
        row["passes"] = all(row["gates"].values())
    return reports, ledger
