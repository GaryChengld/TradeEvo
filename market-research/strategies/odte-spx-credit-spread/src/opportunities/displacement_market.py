"""MR016 outcome-independent exposure comparisons and archived SPX path analysis."""

from collections import Counter, defaultdict
from itertools import product
from statistics import mean
import json
import numpy as np

from displacement_features import SIGN
from displacement_source import (DICT, FEATURE_RECEIPT, frozen, keyed, new_run, parents)
from feature_analysis.association import quantiles
from pattern_discovery.sources import decode_gzip
from pattern_discovery.stats import BlockSummary, chronology, holm
from phase1.data import BAR, clock
from run_mr013_market import artifact
from underlying_risk.source import fingerprints

HORIZONS = ("5", "10", "15", "30", "60", "90", "120", "deadline")
DISTANCES = (5, 10, 15, 20, 30)
PRIMARY = ("H01", "H02", "H03", "H04")
WAIT = ("5", "10", "15", "deceleration", "weakening", "participation")
SECONDARY = ("H01_15", "H01_5", "H01_10", "H01_20", "H01_45", "H03_RSI14", "divergence",
             "extension", "raw_decline", "H05", "H05_raw", "deceleration", "weakening", "participation",
             "deceleration+weakening", "deceleration+participation", "weakening+participation")


def dist(values):
    values = [v for v in values if v is not None]
    if not values:
        return {"n": 0}
    return quantiles(values) | {"mean": mean(values), "maximum": max(values), "minimum": min(values),
                                "p90": float(np.quantile(values, .90))}


def x(row, side, horizon=30):
    view = row["directions"][side]["returns"][str(horizon)]
    return view["adverse_bp"] if view else None


def weakness(row, side, period="6"):
    return row["momentum"][period][side]["weakening_15m"]


def flags(row, side):
    price = row["directions"][side]
    raw = row["participation"]["trends"]["raw"]
    momentum = weakness(row, side)
    oscillator = weakness(row, side, "14")
    return {"deceleration": price["state"] == "deceleration" if price["state"] != "unknown" else None,
            "weakening": momentum > 0 if momentum is not None else None,
            "H03_RSI14": oscillator > 0 if oscillator is not None else None,
            "participation": row["participation"]["decline"],
            "divergence": row["momentum"]["6"][side]["divergence"],
            "extension": price["extension"]["reduced"] if price["extension"] else None,
            "raw_decline": raw["change"] < 0 if raw else None,
            "H05": price["climax"]["response"] is not None if price["climax"]["response_observable"] else None,
            "H05_raw": price["climax"]["current"]}


def exposure(row, side, name, rsi_matched=False):
    value = x(row, side)
    if name == "H01" or name.startswith("H01_"):
        if name != "H01":
            value = x(row, side, int(name.split("_")[1]))
        return value >= 10 if value is not None and value >= 0 else None
    if value is None or value < 10:
        return None
    flag = flags(row, side)
    if name == "H02":
        state = row["directions"][side]["state"]
        return flag["deceleration"] if state in ("deceleration", "acceleration", "stable") else None
    if name == "H03":
        return flag["weakening"]
    if name == "H04":
        return None if rsi_matched and weakness(row, side) is None else flag["participation"]
    if "+" in name:
        options = [flag[key] for key in name.split("+")]
        return all(options) if None not in options else None
    return flag[name]


def parse_path(p, side):
    adverse, favorable = ("up", "down") if side == "CALL" else ("down", "up")
    terminal = SIGN[side] * p["close_return_bp"]
    return {"adverse_bp": p[adverse+"_bp"], "favorable_bp": p[favorable+"_bp"],
            "adverse_points": p[adverse+"_points"], "favorable_points": p[favorable+"_points"],
            "terminal_adverse_bp": terminal, "range_points": p["range_points"], "range_bp": p["range_bp"],
            "high": p["high"], "low": p["low"], "duration": p["duration"], "end_at": p["end_at"],
            "adverse_time_minutes": p["high_minutes"] if side == "CALL" else p["low_minutes"],
            "strict_exceedance": {str(n): p[adverse+"_points"] > n for n in DISTANCES},
            "terminal_type": ("strong_continuation" if terminal > 10 else "limited_continuation" if terminal > 2 else
                              "opposite" if terminal < -2 else "near_zero"),
            "wide_two_sided": p[adverse+"_bp"] > 10 and p[favorable+"_bp"] > 10}


def risk_tape(source, all_paths):
    if source.keys() != all_paths.keys():
        raise ValueError("market forward identity differs")
    for key, row in source.items():
        paths = all_paths[key]["paths"]
        if any(p["spot"] != row["spot"] or p["end_at"] <= row["entry"] or
               h == "deadline" and p["end_at"] >= clock("15:00") for h, p in paths.items()):
            raise ValueError("market forward spot or clock differs")
        for side in SIGN:
            yield {"day": key[0], "entry": key[1], "side": side,
                   "paths": {h: parse_path(p, side) for h, p in paths.items()}}


def risk_value(paths, row, side, horizon="30"):
    return paths[row["day"], row["entry"], side]["paths"].get(horizon)


def markets(rows, paths, side, horizon):
    observations = [(r["day"], p) for r in rows if (p := risk_value(paths, r, side, horizon))]
    fields = ("adverse_bp", "favorable_bp", "adverse_points", "favorable_points",
              "terminal_adverse_bp", "range_points", "range_bp", "duration")
    by_date = defaultdict(list)
    for day, p in observations:
        by_date[day].append(p)
    metrics = {}
    for name in fields:
        all_values = [p[name] for _, p in observations]
        date_stats = [mean(p[name] for p in ps) for ps in by_date.values()]
        metrics[name] = {"mark_weighted": dist(all_values), "equal_date": dist(date_stats)}
        if date_stats and name in ("adverse_bp", "adverse_points"):
            metrics[name]["equal_date_tail"] = {f"p{q}": mean(float(np.quantile([p[name] for p in ps], q / 100))
                                                              for ps in by_date.values()) for q in (50,75,90,95)}
    return {"selected": len(rows), "supported_dates": len(by_date), "marks": len(observations),
            "exceedance_equal_date": {str(n): mean(mean(p["strict_exceedance"][str(n)] for p in ps)
                                                   for ps in by_date.values()) if by_date else None for n in DISTANCES},
            "terminal_types": dict(Counter(p["terminal_type"] for _, p in observations)),
            "wide_two_sided_marks": sum(p["wide_two_sided"] for _, p in observations), **metrics}


def calipers(name, strict, rsi_matched):
    pairs = [("entry", 600 if strict else 1200), ("range", 5 if strict else 10)]
    if name != "H01":
        pairs.append(("displacement", 5 if strict else 10))
    if name in ("H03", "H04"):
        pairs.append(("velocity_delta", .25))
    if name == "H04" and rsi_matched:
        pairs.append(("rsi", 15))
    return pairs


def context(r, side):
    return {"entry": r["entry"], "range": r["range_15m_bp"], "displacement": x(r, side),
            "velocity_delta": r["directions"][side]["velocity_delta"], "rsi": weakness(r, side)}


def closest(a, candidates, limits):
    ranks = []
    for key, b in candidates:
        differences = [abs(a[k] - b[k]) if None not in (a[k], b[k]) else float("inf") for k, _ in limits]
        if all(d <= maximum for d, (_, maximum) in zip(differences, limits)):
            ranks.append((sum(d/maximum for d, (_, maximum) in zip(differences, limits)), key))
    return min(ranks) if ranks else None


def match(groups, side, name, strict=False, rsi_matched=False):
    controls = defaultdict(list)
    limits = calipers(name, strict, rsi_matched)
    for r in groups[False]:
        controls[r["day"]].append((r["entry"], context(r, side)))
    for r in groups[True]:
        hit = closest(context(r, side), controls[r["day"]], limits)
        if hit:
            yield {"day": r["day"], "entry": r["entry"], "reference": hit[1], "distance": hit[0],
                   "side": side, "hypothesis": name, "layer": "D" if strict else "C_rsi" if rsi_matched else "C"}


def group_rows(rows, side, name, rsi_matched=False):
    groups = defaultdict(list)
    for row in rows:
        state = exposure(row, side, name, rsi_matched)
        if state is not None:
            groups[state].append(row)
    return {True: groups[True], False: groups[False]}


def layer_b(groups, paths, side, h, blocks):
    strata = defaultdict(lambda: defaultdict(list))
    for group, rows in groups.items():
        for r in rows:
            p = risk_value(paths, r, side, h)
            if p:
                strata[r["day"], r["segment"]][group].append(p["adverse_bp"])
    daily = defaultdict(list)
    pairs = 0
    for (day, _), record in strata.items():
        if record[True] and record[False]:
            daily[day].append(mean(record[True]) - mean(record[False]))
            pairs += len(record[True])
    return blocks.evaluate(daily) | {"supported_strata": sum(map(len, daily.values())), "exposed_marks_on_support": pairs}


def matched_summary(links, paths, blocks, exposed, references, h="30"):
    daily = defaultdict(list)
    tail = defaultdict(lambda: ([], []))
    reused = Counter()
    n = 0
    for r in links:
        day, side = r["day"], r["side"]
        a = paths[day, r["entry"], side]["paths"].get(h)
        b = paths[day, r["reference"], side]["paths"].get(h)
        if a and b:
            daily[day].append(a["adverse_bp"] - b["adverse_bp"])
            tail[day][0].append(a["adverse_bp"])
            tail[day][1].append(b["adverse_bp"])
            reused[day, r["reference"]] += 1
            n += 1
    return blocks.evaluate(daily) | {"matched_before_outcomes": len(links), "usable_pairs": n,
                                    "exposed": len(exposed), "references": len(references),
                                    "no_match": len(exposed)-len(links), "missing_outcome_pairs": len(links)-n,
                                    "distinct_references": len(reused), "maximum_reference_reuse": max(reused.values(), default=0),
                                    "candidate_weighted_bp": mean(d for values in daily.values() for d in values) if n else None,
                                    "p95_equal_date_difference": mean(float(np.quantile(a,.95)-np.quantile(b,.95))
                                                                      for a,b in tail.values()) if n else None}


def verdict(row):
    if row["sessions"] < 20 or row["usable_pairs"] < 30:
        return "insufficient support"
    estimate, lo, hi = (row[k] for k in ("mean", "ci_low", "ci_high"))
    if estimate <= -5 and hi < 0 and row["holm_p"] <= .05:
        return ("contradictory tail finding" if row["p95_equal_date_difference"] >= 5
                else "supported exploratory reduction")
    if estimate >= 5 and lo > 0 and row["holm_p"] <= .05:
        return "contradictory finding: increased risk"
    if -5 < lo <= hi < 5:
        return "not practically supported"
    return "inconclusive"


def bin_displacement(v):
    if v is None:
        return "unknown"
    if v < -20:
        return "lt-20"
    if v < -10:
        return "-20_to_lt-10"
    if v < 0:
        return "-10_to_lt0"
    if v == 0:
        return "zero"
    if v < 10:
        return "gt0_to_lt10"
    return "10_to_20" if v <= 20 else "gt20"


def slope_by_date(rows, paths, side, blocks):
    grouped = defaultdict(list)
    for r in rows:
        value, future = x(r, side), risk_value(paths, r, side)
        if value is not None and future:
            grouped[r["day"]].append((value, future["adverse_bp"]))
    results = {}
    for day, points in grouped.items():
        xs, ys = zip(*points)
        center, y_center = mean(xs), mean(ys)
        denominator = sum((n-center)**2 for n in xs)
        if denominator:
            results[day] = [10 * sum((a-center)*(b-y_center) for a,b in points)/denominator]
    return blocks.evaluate(results)


def comparisons(rows, paths, blocks):
    primary, secondary, links, bins = [], [], [], []
    for side, name in product(SIGN, PRIMARY):
        g = group_rows(rows, side, name, name == "H04")
        direct = list(match(g, side, name, rsi_matched=name == "H04"))
        stricter = list(match(g, side, name, strict=True, rsi_matched=name == "H04"))
        links += direct + stricter
        result = {"hypothesis": name, "side": side, **matched_summary(direct, paths, blocks, g[True], g[False]),
                  "B": layer_b(g, paths, side, "30", blocks),
                  "D": matched_summary(stricter, paths, blocks, g[True], g[False]),
                  "A_by_horizon": {h: {str(f): markets(rr, paths, side, h) for f, rr in g.items()} for h in HORIZONS},
                  "missing_or_outside": len(rows)-sum(map(len,g.values()))}
        if name == "H04":
            broad = group_rows(rows, side, name)
            control = list(match(broad, side, name))
            result["price_only_sensitivity"] = matched_summary(control, paths, blocks, broad[True], broad[False])
            links += [row | {"layer": "C_price_only"} for row in control]
        primary.append(result)
    for r in primary:
        r["registered_p"] = r["p_normal_block"] if r["p_normal_block"] is not None else 1.0
    holm(primary, "registered_p")
    for r in primary:
        r["verdict"] = verdict(r)
    for side, name in product(SIGN, SECONDARY):
        g = group_rows(rows, side, name)
        base = g[True] + g[False]
        secondary.append({"name": name, "side": side, "counts": {str(k): len(v) for k,v in g.items()},
                          "unknown_or_outside": len(rows)-len(base),
                          "dates": len({r["day"] for r in g[True]}),
                          "B": layer_b(g, paths, side, "30", blocks),
                          "A": {str(k): markets(v, paths, side, "30") for k,v in g.items()},
                          "same_support_displacement_only": markets(base, paths, side, "30")})
    for side in SIGN:
        groups = defaultdict(list)
        for row in rows:
            groups[bin_displacement(x(row,side))].append(row)
        for bucket, group in groups.items():
            bins.append({"side": side, "bucket": bucket,
                         "risk_by_horizon": {h: markets(group,paths,side,h) for h in HORIZONS}})
    state_tables = []
    for side in SIGN:
        for subset_name, subset in (("all",rows),("core",[r for r in rows if r["core"]]),
                                    ("complete_or",[r for r in rows if r["context"]["opening"]]),
                                    ("incomplete_or",[r for r in rows if not r["context"]["opening"]])):
            groups = defaultdict(list)
            for r in subset:
                groups[r["directions"][side]["state"]].append(r)
            for state, group in sorted(groups.items()):
                state_tables.append({"side":side,"scope":subset_name,"state":state,
                                     "risk_30m":markets(group,paths,side,"30"),
                                     "period_counts":dict(Counter(chronology(r["day"]) for r in group)),
                                     "vix_level":dist([r["context"]["indicators"]["vix"]["level"] for r in group]),
                                     "displacement_30":dist([x(r,side) for r in group]),
                                     "velocity_delta":dist([r["directions"][side]["velocity_delta"] for r in group])})
    return primary, secondary, links, bins, state_tables


def shared(early, late, candle_rows, side):
    terminal = early["nominal"] + 6 * BAR
    if early["spot"] is None or late["spot"] is None:
        return None
    candles = [candle_rows.get(t) for t in range(late["nominal"] + BAR, terminal + BAR, BAR)]
    if not candles or any(not r or not r["candle"] for r in candles):
        return None
    high = max(late["spot"], *(r["candle"]["high"] for r in candles))
    low = min(late["spot"], *(r["candle"]["low"] for r in candles))
    def adverse(spot):
        return max(0, high-spot if side == "CALL" else spot-low)/spot*10000
    return {"early_anchor_bp": adverse(early["spot"]), "late_anchor_bp": adverse(late["spot"]),
            "duration_minutes": (candles[-1]["at"]-late["entry"])/60,
            "start_at": late["entry"], "end_at": candles[-1]["at"]}


def timing(rows, paths, atlas):
    by_clock = keyed(rows, ("day","nominal"))
    for row, side in product(rows, SIGN):
        day, t = row["day"], row["nominal"]
        prev = by_clock.get((day,t-BAR))
        before = x(prev,side) if prev else None
        current = x(row,side)
        if current is None or current < 10 or before is not None and before >= 10:
            continue
        candidates = [by_clock.get((day,t+i*BAR)) for i in (1,2,3)]
        for scheme in WAIT:
            peer = None
            if scheme.isdigit():
                peer = candidates[int(scheme)//5-1]
                state = ("outside_entry_window" if t+int(scheme)*60 >= clock("12:00") else
                         "observed" if peer and peer["spot"] is not None else "missing_observations")
            else:
                state = "no_confirmation"
                for i,candidate in enumerate(candidates,1):
                    if t+i*BAR >= clock("12:00"):
                        state = "outside_entry_window"
                        break
                    descriptor = flags(candidate,side)[scheme] if candidate else None
                    if descriptor is None:
                        state = "missing_observations"
                        break
                    if descriptor:
                        peer, state = candidate, "observed"
                        break
            result = {"day":day,"side":side,"origin":row["entry"],"method":scheme,"market_status":state,
                      "left_censored":before is None,"peer":peer["entry"] if peer else None}
            if peer and state == "observed":
                result |= {"elapsed":(peer["entry"]-row["entry"])/60,"spot_difference":peer["spot"]-row["spot"],
                           "origin_30":risk_value(paths,row,side),"peer_30":risk_value(paths,peer,side),
                           "origin_deadline":risk_value(paths,row,side,"deadline"),
                           "peer_deadline":risk_value(paths,peer,side,"deadline"),
                           "shared":shared(row,peer,atlas[day],side)}
            yield result


def market_case_selection(rows, paths, timings):
    cases = {}
    for side in SIGN:
        for state in ("acceleration","deceleration"):
            r = min((r for r in rows if r["directions"][side]["state"] == state),
                    key=lambda r:(-x(r,side),r["day"],r["entry"]), default=None)
            cases[side+"_"+state] = (r["day"],r["entry"],side) if r else None
        for flag in ("divergence","participation","H05","H05_raw"):
            records = [r for r in rows if flags(r,side)[flag] is True and risk_value(paths,r,side)]
            ranks = (("first",lambda r:0),) if flag=="divergence" else (
                ("low",lambda r:risk_value(paths,r,side)["adverse_bp"]),
                ("high",lambda r:-risk_value(paths,r,side)["adverse_bp"]))
            for tag, key in ranks:
                r = min(records,key=lambda r:(key(r),r["day"],r["entry"]),default=None)
                cases[f"{side}_{flag}_{tag}"]=(r["day"],r["entry"],side) if r else None
    r = next((r for r in timings if r["market_status"]=="no_confirmation"),None)
    cases["no_confirmation"] = (r["day"],r["origin"],r["side"]) if r else None
    r = next(r for r in rows if r["entry"] < clock("10:15") and r["momentum"]["6"]["value"] is None)
    cases["early_warmup"]=(r["day"],r["entry"],None)
    return cases


def run():
    root, manifest, freeze = frozen(FEATURE_RECEIPT, "features", (DICT,))
    parent, parent_manifest, _, parent_rows = parents()
    if parent.name != manifest["parents"]["mr015_market_run"]:
        raise ValueError("market parent changed")
    rows = decode_gzip(artifact(root,manifest,"causal-features.jsonl.gz"))
    raw_paths = keyed(parent_rows("observed-forward-paths.jsonl.gz"))
    tape_rows = list(risk_tape(keyed(rows),raw_paths))
    path_index = keyed(tape_rows,("day","entry","side"))
    atlas = {r["day"]:{m["nominal"]:m for m in r["observations"]} for r in parent_rows("atlas-observations.jsonl.gz")}
    blocks = BlockSummary(manifest["dates"])
    a,b,links,bins,states = comparisons(rows,path_index,blocks)
    timing_rows = list(timing(rows,path_index,atlas))
    cases = market_case_selection(rows,path_index,timing_rows)
    coverage = {h:sum(h in r["paths"] for r in tape_rows)//2 for h in HORIZONS}
    tables = {"market-primary.json":a,"market-secondary.json":b,"market-bins.json":bins,"market-states.json":states,
              "market-cases.json":cases,"market-path-coverage.json":coverage,
              "market-continuous.json":{s:slope_by_date(rows,path_index,s,blocks) for s in SIGN}}
    info = {"dates":manifest["dates"],"marks":len(rows),"feature_freeze":freeze,"feature_run":root.name,
            "inputs_sha256":{"features":manifest["outputs_sha256"]["causal-features.jsonl.gz"],
                             "observed_forward":parent_manifest["outputs_sha256"]["observed-forward-paths.jsonl.gz"],
                             "shared_path_observations":parent_manifest["outputs_sha256"]["atlas-observations.jsonl.gz"]},
            "source_sha256":fingerprints(("displacement_market.py","displacement_source.py","displacement_features.py",
                                         "pattern_discovery/stats.py","feature_analysis/association.py")),
            "option_outcomes_accessed":[]}
    return new_run("market_only",info,tables,{"market-risk.jsonl.gz":tape_rows,
                   "market-matches.jsonl.gz":links,"market-timing.jsonl.gz":timing_rows})


if __name__ == "__main__":
    print(run())
