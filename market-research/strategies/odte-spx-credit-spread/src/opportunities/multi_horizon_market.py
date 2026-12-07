"""MR028 market-only entry point. No archived option or book outcomes are read."""
from collections import Counter, defaultdict
import json
from statistics import mean

from chronological_source import market_features
from context_signals.source import frozen_market
from displacement_market import HORIZONS, dist
from displacement_source import keyed
from multi_horizon_matches import estimates
from multi_horizon_paths import PRIMARY, STAGES, describe, shared, windows
from multi_horizon_source import MARKET_CODE, parents, receipt, registration, save
from pattern_discovery.stats import BlockSummary
from practical_source import market_profile, rows
from risk_discovery_market import SIDES, SIGN, authenticate, market, path
from run_mr013_market import artifact
from underlying_risk.source import fingerprints


def reanchor(paths, grid, side, label):
    for a, b in STAGES:
        x, y = paths[a], paths[b]
        start = x["end"] if x else None
        if start is not None and y is not None:
            spot = grid[start // 300 * 300]["candle"]["spx"]
            later = path(grid, start, y["end"], spot, side)
            if later is None:
                raise ValueError("contiguous longer path lacks its later-anchor segment")
            label["later_anchor"][f"{a}_{b}"] = later["adverse"]
    return label


def profiles(features, risk, ws, both, dates):
    summary = {}
    index = keyed(features)
    for side in SIDES:
        g = [r for r in risk if r["side"] == side]
        known = [r for r in g if r["label"]["complete"]]
        low = [r for r in known if r["label"]["slr"]]
        delayed = [r for r in known if r["label"]["delayed"]]
        safe = sum(r["label"]["early_safe"] for r in known)
        win = [w for w in ws if w["side"] == side]
        by_day = Counter(r["day"] for r in low)
        by_clock = {}
        for value in sorted({f["segment"] for f in features}):
            seg = [r for r in known if index[r["day"], r["entry"]]["segment"] == value]
            by_clock[str(value)] = {"n": len(seg), "slr": sum(r["label"]["slr"] for r in seg)}
        summary[side] = {"scheduled": len(g), "supported": {h: sum(bool(r["paths"][h]) for r in g) for h in HORIZONS},
                         "complete": len(known), "complete_dates": len({r["day"] for r in known}),
                         "slr": len(low), "slr_dates": len(by_day), "no_slr_dates": len(dates)-len(by_day),
                         "slr_zero_multi_date_hist": dict(sorted(Counter(by_day[d] for d in dates).items())),
                         "slr_by_segment": by_clock,
                         "known_failures_incomplete": sum(not r["label"]["complete"] and r["label"]["slr"] is False for r in g),
                         "early_safe": safe, "delayed": len(delayed),
                         "delayed_horizon": dict(Counter(r["label"]["failure_horizon"] for r in delayed)),
                         "delayed_additional": dist([r["paths"]["120"]["adverse"]-r["paths"]["15"]["adverse"] for r in delayed]),
                         "delayed_terminal": dist([r["paths"]["120"]["terminal"] for r in delayed]),
                         "delayed_recovery": dist([r["paths"]["120"]["recovery"] for r in delayed]),
                         "delayed_minutes_to_peak": dist([(r["paths"]["120"]["peak_at"]-r["entry"])/60 for r in delayed]),
                         "categories": dict(Counter(r["label"]["category"] for r in g)),
                         "windows": len(win), "multi": sum(w["marks"] > 1 for w in win),
                         "stable": sum(w["stable"] for w in win), "window_clock": dict(Counter(w["clock"] for w in win)),
                         "window_marks": dict(sorted(Counter(w["marks"] for w in win).items())),
                         "left_censored": sum(w["left_censored"] for w in win),
                         "right_censored": sum(w["right_censored"] for w in win),
                         "windows_gap_minutes": dist([v for d in dates for v in window_gaps([w for w in win if w["day"] == d])]),
                         "opening": {k: {"supported": len(leg), "slr": sum(r["label"]["slr"] for r in leg)}
                                     for k, flag in (("complete", True), ("incomplete", False))
                                     for leg in [[r for r in known if bool(index[r["day"], r["entry"]]["opening"]) == flag]]},
                         "risk_bands": risk_bands(known),
                         "category_context": {f"P{i}": context([index[r["day"],r["entry"]] for r in g
                                            if r["label"]["category"] == f"P{i}"]) for i in range(1, 8)}}
    summary["shared"] = {"states": dict(Counter(r["category"] for r in both)),
                         "put_minus_call": {h: dist([r["put_minus_call"][h] for r in both]) for h in PRIMARY},
                         "directional_context": {k: context([index[r["day"],r["entry"]] for r in both if r["category"] == k])
                                                 for k in ("both", "put_only", "call_only", "neither", "unsupported")}}
    return summary


def context(group):
    measures = {"location": lambda f: f["location"], "range15": lambda f: f["ranges"]["15"],
                "range30": lambda f: f["ranges"]["30"],
                "range_expansion15": lambda f: f["ranges"]["15"]-f["prior15"]
                if f["ranges"]["15"] is not None and f["prior15"] is not None else None,
                "opening_range_high": lambda f: (f["opening"] or {}).get("high"),
                "opening_range_low": lambda f: (f["opening"] or {}).get("low"),
                "vwap_distance": lambda f: f["vwap_distance"],
                "vix": lambda f: f["vix_level"], "add": lambda f: f["add"], "tick": lambda f: f["tick"],
                "rsi6": lambda f: f["rsi"].get("6"), "rsi14": lambda f: f["rsi"].get("14"),
                "spy_volume": lambda f: f["volume"]["raw"], "relative_volume": lambda f: f["volume"]["relative"]}
    for side in SIDES:
        measures[side + "_displacement30"] = lambda f, s=side: f["dynamics"][s]["displacement_30"]
    return {"n": len(group), "consolidation": dict(Counter(str(f["signals"]["B"]) for f in group)),
            "opening_range_state": dict(Counter(str(f["or_state"]) for f in group)),
            "gamma_state": dict(Counter(str(f["gamma"]["state"]) for f in group)),
            **{k: dist([fn(f) for f in group]) for k, fn in measures.items()}}


def risk_bands(known):
    groups = defaultdict(list)
    for r in known:
        value = r["paths"]["15"]["adverse"]
        groups[sum(value > b for b in (5, 10, 20))].append(r)
    return {str(n): {"n": len(group),
                     "adverse": {h: dist([r["paths"][h]["adverse"] for r in group]) for h in PRIMARY},
                     "terminal": {h: dist([r["paths"][h]["terminal"] for r in group]) for h in PRIMARY},
                     "incremental": {f"{a}_{b}": dist([r["label"]["incremental_peaks"][f"{a}_{b}"] for r in group])
                                     for a, b in STAGES}} for n, group in sorted(groups.items())}


def window_gaps(group):
    return [(b["start"]-a["end"])/60 for a, b in zip(group, group[1:])]


def daily(dates, ws, both):
    wday = defaultdict(list)
    bday = defaultdict(list)
    for w in ws:
        wday[w["day"]].append(w)
    for r in both:
        bday[r["day"]].append(r)
    for day in dates:
        marks = bday[day]
        out = {}
        for side in SIDES:
            group = [w for w in wday[day] if w["side"] == side]
            out[side] = {"windows": len(group), "marks": sum(w["marks"] for w in group),
                         "first": group[0]["start"] if group else None,
                         "first_stable": next((w["start"] for w in group if w["stable"]), None),
                         "gaps_minutes": window_gaps(group)}
        switches = {}
        for h in PRIMARY:
            gaps = [r["put_minus_call"][h] for r in marks]
            switches[h] = sum(x*y < 0 for x, y in zip(gaps, gaps[1:]) if x is not None and y is not None)
        yield {"day": day, **out, "overlap_marks": sum(r["category"] == "both" for r in marks),
               "first_put_minus_call_minutes": (out["PUT"]["first"]-out["CALL"]["first"])/60
               if all(out[s]["first"] is not None for s in SIDES) else None,
               "adjacent_direction_switches": switches}


def run():
    registration()
    dates, audit, features, risk, lineage = market()
    parent = receipt("MR020-adverse-movement-risk-discovery", "market-freeze.json")
    prior, pm = authenticate(parent, "market")
    previous_f = rows(prior, pm, "causal.jsonl.gz")
    previous_r = rows(prior, pm, "risk.jsonl.gz")
    if previous_r != risk or previous_f != features or pm["source"] != lineage or dates != pm["dates"]:
        raise ValueError("full MR020 causal or path parity differs")
    ancestry = parents(dates)
    prior_reports = json.loads(artifact(prior, pm, "primary.json"))
    parent_effects = {r["side"] + "/" + r["contrast"]:
                      {h: r["horizons"][h]["mean"] for h in PRIMARY}
                      for r in prior_reports if r["contrast"] in ("C01", "C02")}
    mr10, m10, _ = frozen_market()
    signals = keyed([r | {"day": a["day"]} for a in rows(mr10, m10, "market-days.jsonl.gz") for r in a["points"]])
    mr16, m16, _ = market_features()
    original = keyed(rows(mr16, m16, "causal-features.jsonl.gz"))
    for f in features:
        k = (f["day"], f["entry"])
        m, o = signals[k], original[k]
        if (m["nominal"], m["spot"], m["pattern"]) != (f["nominal"], f["spot"], f["pattern"]):
            raise ValueError("MR010 exact market feature identity differs")
        f.update(signals=m["signals"], ret15=m["ret15"],
                 rsi={k: v["value"] for k, v in o["momentum"].items()},
                 volume={k: o["participation"][k] for k in ("raw", "relative")})
    grouped = defaultdict(list)
    for r in risk:
        grouped[r["day"]].append(r)
    for day in dates:
        grid, _ = market_profile(day, audit)
        for r in grouped[day]:
            r["label"] = reanchor(r["paths"], grid, r["side"], describe(r["paths"]))
    ws, both = list(windows(risk)), list(shared(risk))
    day = list(daily(dates, ws, both))
    summary = profiles(features, risk, ws, both, dates)
    summary["shared"].update({"date_both_directions": sum(all(d[s]["marks"] for s in SIDES) for d in day),
                              "date_put_only": sum(d["PUT"]["marks"] > 0 and d["CALL"]["marks"] == 0 for d in day),
                              "date_call_only": sum(d["CALL"]["marks"] > 0 and d["PUT"]["marks"] == 0 for d in day),
                              "date_neither": sum(not any(d[s]["marks"] for s in SIDES) for d in day),
                              "minutes_first_put_minus_call": dist([d["first_put_minus_call_minutes"] for d in day]),
                              "dates_with_adjacent_direction_switch":
                                  {h: sum(d["adjacent_direction_switches"][h] > 0 for d in day) for h in PRIMARY}})
    result, pairs = estimates(features, keyed(risk, ("day", "entry", "side")), BlockSummary(dates))
    source = {"sessions": len(dates), "marks": len(features), "side_marks": len(risk),
              "complete_opening": len({f["day"] for f in features if f["opening"]}),
              "incomplete_opening": len(dates)-len({f["day"] for f in features if f["opening"]}),
              "market_profile_lineage": lineage, "parents": ancestry,
              "MR020_causal_parity": len(previous_f), "MR020_path_parity": len(previous_r),
              "MR020_parent_effects": parent_effects}
    save("market", {"dates": dates, "option_outcomes_accessed": False, "code": fingerprints(MARKET_CODE)},
         {"source-reconciliation.json": source, "market-summary.json": summary, "primary.json": result},
         {"causal.jsonl.gz": features, "future-risk.jsonl.gz": risk, "matches.jsonl.gz": pairs,
          "asymmetry.jsonl.gz": both, "slr-windows.jsonl.gz": ws, "daily-opportunities.jsonl.gz": day})


if __name__ == "__main__":
    run()
