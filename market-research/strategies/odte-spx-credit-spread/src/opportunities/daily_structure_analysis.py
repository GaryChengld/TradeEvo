"""Same-day comparisons and session-weighted summaries for MR015."""

from collections import Counter, defaultdict
from itertools import product
from statistics import mean

from feature_analysis.association import quantiles
from pattern_discovery.stats import BlockSummary, chronology, holm, share
from underlying_risk.market import HORIZON_KEYS

from daily_structure_features import INPUTS, SHAPES
from daily_structure_labels import BOTH, SIDES, SPREADS, qualify

KEYS = ("stabilization", "signed_return_30m", "signed_add_15m", "vix_change_15m")
PRACTICAL = dict(zip(KEYS, (.10, 5, 100, .20), strict=True))
OR_DEPENDENT = {"returned_inside", "outside_established", "retest", "repeated_transitions", "outside_then_consolidation"}
EXTRA = ("return_5m_bp", "range_15m_bp", "efficiency_15m", "vwap_distance_bp", "vwap_slope_bp",
         "add_level", "tick_level", "vix_level", "tick_change_15m", "add_change_30m", "vix_change_30m")


def point(row, features):
    return features[row["day"], row["entry"]]


def value(row, feature, side):
    direction = 1 if side == "PUT" else -1
    if feature in SHAPES:
        return int(feature in row["structures"]) if supported_tag(row, feature) else None
    if feature == "stabilization":
        return row[feature]
    if feature == "signed_return_30m":
        ret = row["price"]["30"]
        return direction*ret["return"]["bp"] if ret else None
    if feature == "signed_add_15m":
        base = row["indicators"]["add"]["change_15m"]
        return direction*base if base is not None else None
    if feature == "or_age_seconds":
        return row[feature]
    if feature in INPUTS:
        return row["indicators"][feature]["level"]
    if any(feature.startswith(k+"_") for k in INPUTS):
        name, key = feature.split("_", 1)
        return row["indicators"][name][key]
    return row[feature]


def supported_tag(row, name):
    if name in OR_DEPENDENT and row["opening"] is None:
        return False
    if name in ("stabilize_up", "stabilize_down", "move_then_stabilize"):
        return row["stabilization"] is not None
    return row["pattern"] != "missing_history" or name in OR_DEPENDENT


def cost(left, right, layer, feature):
    if left["segment"] != right["segment"]:
        return None
    result = abs(left["entry"]-right["entry"])/900
    omit = set()
    if feature in ("stabilization", "signed_return_30m") or (feature in SHAPES and feature not in OR_DEPENDENT):
        omit.update(("return_5m_bp", "range_15m_bp", "efficiency_15m"))
    if feature in ("vwap_slope_bp", "vwap_distance_bp"):
        omit.add("vwap_distance_bp")
    if feature in ("return_5m_bp", "range_15m_bp", "efficiency_15m"):
        omit.add(feature)
    checks = [("return_5m_bp", 10), ("range_15m_bp", 12), ("vwap_distance_bp", 15)]
    if layer == "D":
        checks.append(("efficiency_15m", .6))
        if (feature not in OR_DEPENDENT and feature != "or_age_seconds" and left["or_state"] is not None
                and right["or_state"] != left["or_state"]):
            return None
    for k, scale in checks:
        if k in omit:
            continue
        a, b = left[k], right[k]
        if a is None or b is None or abs(a-b) > scale:
            return None
        result += abs(a-b)/scale
    return result


def references(exposure, negative, features, feature, layer):
    selected = []
    left = point(exposure, features)
    for candidate in negative:
        right = point(candidate, features)
        measure = value(right, feature, exposure["side"]) if feature else True
        if measure is None:
            continue
        if layer == "B" and right["segment"] != left["segment"]:
            continue
        distance = cost(left, right, layer, feature) if layer in ("C","D") else 0
        if distance is not None:
            selected.append((distance, candidate["entry"], candidate, measure))
    if layer in ("C", "D") and selected:
        return [min(selected, key=lambda r: r[:2])]
    return selected


def limited_result(blocks, contributions):
    result = blocks.evaluate(contributions)
    if result["sessions"] < 2:
        result.update(ci_low=None, ci_high=None, p_normal_block=None)
    return result


def comparisons(cells, windows, features, dates):
    indexed = {r["candidate_id"]: r for r in cells}
    groups = defaultdict(list)
    for r in cells:
        if qualify(r, "unfavorable"):
            groups[r["day"], r["side"], r["spread"]].append(r)
    first = {w["members"][0] for w in windows if w["status"] == "unfavorable"}
    exposures = [indexed[w["members"][0]] for w in windows if w["status"] == "favorable"]
    blocks = BlockSummary(dates)
    results, matched_tape, hard = [], [], []
    for entry in exposures:
        key = entry["day"], entry["side"], entry["spread"]
        matched = references(entry, groups[key], features, None, "C")
        if matched:
            distance, _, peer, _ = matched[0]
            a, b = (point(r, features) for r in (entry, peer))
            hard.append({"day": entry["day"], "side": entry["side"], "spread": entry["spread"],
                         "candidate": entry["candidate_id"], "reference": peer["candidate_id"], "distance": distance,
                         "clock_delta_seconds": b["entry"]-a["entry"],
                         "feature_differences": {k: a[k]-b[k] for k in ("return_5m_bp", "range_15m_bp", "vwap_distance_bp")},
                         "baseline_pnl_difference": entry["outcomes"]["baseline"]["pnl"]-peer["outcomes"]["baseline"]["pnl"]})
    for side, spread in product(SIDES, SPREADS):
        focal = [r for r in exposures if (r["side"],r["spread"]) == (side,spread)]
        scopes = ("primary", "core") if spread == "d10w10" else ("primary",)
        for scope in scopes:
            cohort = [r for r in focal if scope == "primary" or point(r, features)["core"]]
            for name in (*KEYS, *EXTRA, *SHAPES) if spread == "d10w10" and scope == "primary" else KEYS:
                for layer in ("A","B","C","D") if spread == "d10w10" and scope == "primary" else ("C",):
                    contributions = defaultdict(list)
                    reference_counts = Counter()
                    complete = 0
                    for entry in cohort:
                        observed = value(point(entry, features), name, side)
                        if observed is None:
                            continue
                        complete += 1
                        key = entry["day"], side, spread
                        pool = [r for r in groups[key] if (scope == "primary" or point(r, features)["core"])
                                and (layer != "D" or r["candidate_id"] in first)]
                        peers = references(entry, pool, features, name, layer)
                        if not peers:
                            continue
                        effect = observed - mean(v for _,_,_,v in peers)
                        contributions[entry["day"]].append(effect)
                        for _,_,r,_ in peers:
                            reference_counts[r["candidate_id"]] += 1
                        if spread=="d10w10" and scope=="primary" and name in KEYS and layer in ("C","D"):
                            matched_tape.append({"day": entry["day"], "side": side, "feature": name, "layer": layer,
                                                 "candidate": entry["candidate_id"],
                                                 "references": [r["candidate_id"] for _,_,r,_ in peers], "contrast": effect})
                    matched = sum(map(len, contributions.values()))
                    results.append({"side":side,"spread":spread,"feature":name,"layer":layer,"scope":scope,
                                    "scheduled_exposed_windows":len(cohort), "complete_exposed":complete,
                                    "matched_exposed":matched, "matching_losses":complete-matched,
                                    "reference_uses":sum(reference_counts.values()),"distinct_references":len(reference_counts),
                                    "max_reference_uses":max(reference_counts.values(),default=0),
                                    **limited_result(blocks, contributions)})
    main = [r for r in results if r["spread"]=="d10w10" and r["feature"] in KEYS and r["scope"]=="primary" and r["layer"]=="C"]
    p = [{"p_normal_block": r["p_normal_block"] if r["p_normal_block"] is not None else 1} for r in main]
    holm(p)
    for record, test in zip(main,p,strict=True):
        record["holm_p"] = test["holm_p"]
        record["practical"] = PRACTICAL[record["feature"]]
        record["verdict"] = verdict(record)
    return results, main, matched_tape, hard


def verdict(r):
    if r["sessions"]<20 or r["matched_exposed"]<30:
        return "insufficient_support"
    effect = r["mean"]
    limit = r["practical"]
    stable = sum(c["sessions"]>=5 and c["mean"]*effect>0 for c in r["chronology"].values()) >= 2
    if abs(effect)>=limit and r["holm_p"]<.05 and stable:
        return "separates_exploratorily"
    if r["ci_low"]>-limit and r["ci_high"]<limit:
        return "no_practical_separation"
    return "inconclusive"


def conditional(rows, selector):
    vals = [(r["day"], v) for r in rows if (v := selector(r)) is not None]
    daily = defaultdict(list)
    for day, v in vals:
        daily[day].append(v)
    equal = [mean(v) for v in daily.values()]
    raw = [v for _,v in vals]
    return {"marks":len(vals),"dates":len(daily),"candidate_weighted":mean(raw) if raw else None,
            "equal_date":mean(equal) if equal else None, "distribution":quantiles(raw), "by_date":daily}


def marginal(rows, selector):
    return {k:v for k,v in conditional(rows,selector).items() if k!="by_date"}


def joint_metrics(group):
    out = {}
    for pricing in BOTH:
        for key in ("pnl","profitable","favorable","stop","target","mae","holding_minutes","entry_credit_points"):
            def get(r, pricing=pricing, key=key):
                return r["outcomes"][pricing][key]
            out[f"{pricing}_{key}"] = marginal(group,get)
        out[f"{pricing}_paired_pnl"] = marginal(group,lambda r: r["outcomes"][pricing]["pnl"] if r["outcomes"]["paired"] else None)
        out[f"{pricing}_paired_favorable"] = marginal(group,lambda r: r["outcomes"][pricing]["favorable"] if r["outcomes"]["paired"] else None)
    for q in ("robust","stable_robust","isolated_robust"):
        out[q] = marginal(group,lambda r: r["outcomes"][q])
    return out


def decomposition(stats, reference, blocks):
    by_date = stats["by_date"]
    other = reference["by_date"]
    contrasts = {d:[mean(v)-mean(other[d])] for d,v in by_date.items() if d in other}
    a,b = stats["candidate_weighted"], stats["equal_date"]
    sums = {d:sum(v) for d,v in by_date.items()}
    positive = sorted((v for v in sums.values() if v>0),reverse=True)
    negative = sorted(v for v in sums.values() if v<0)
    total,count = sum(sums.values()),stats["marks"]
    leave_one = [(total-sums[d])/(count-len(v)) for d,v in by_date.items() if count>len(v)]
    return {"weighting_reversal": a is not None and b is not None and a*b<0,
            "contrast":limited_result(blocks,contrasts),
            "positive_contrast_fraction": share(sum(x[0]>0 for x in contrasts.values()),len(contrasts)),
            "positive_contribution": {str(n):sum(positive[:n]) for n in (1,3,5)},
            "negative_contribution": {str(n):sum(negative[:n]) for n in (1,3,5)},
            "top5_share_positive":share(sum(positive[:5]),sum(positive)),
            "leave_one_range": [min(leave_one),max(leave_one)] if leave_one else None,
            "chronological_equal_date": {period:{"dates":len(group),"mean":mean(group)} for period in
                                         dict.fromkeys(chronology(d) for d in by_date)
                                         for group in [[mean(v) for d,v in by_date.items() if chronology(d)==period]]},
            "first_assessed_date":min(by_date, default=None)}


def taxonomy(cells, windows, features, observed, dates):
    lookup = {r["candidate_id"]:r for r in cells}
    blocks = BlockSummary(dates)
    for side,spread in product(SIDES,SPREADS):
        sample = [r for r in cells if (r["side"],r["spread"])==(side,spread) and qualify(r,"assessed")]
        scoped_windows = [w for w in windows if (w["side"],w["spread"])==(side,spread) and w["status"]!="unassessable"]
        for tag in ("all", *SHAPES):
            supported = [r for r in sample if tag=="all" or supported_tag(point(r,features),tag)]
            group = [r for r in supported if tag=="all" or tag in point(r,features)["structures"]]
            ids = {r["candidate_id"] for r in group}
            other = [r for r in supported if r["candidate_id"] not in ids]
            tagged_windows = [w for w in scoped_windows if w["members"][0] in ids]
            types = {}
            for kind in ("favorable","unfavorable","contains_stable","baseline_only","contains_isolated"):
                selected = [w for w in tagged_windows if kind in (w["status"],w["favorable_subtype"])]
                vals = [mean(v) for w in selected for v in [
                        [lookup[key]["outcomes"]["baseline"]["pnl"] for key in w["members"]
                         if lookup[key]["outcomes"]["baseline"]["pnl"] is not None]] if v]
                types[kind] = {"windows":len(selected), "dates":len({w["day"] for w in selected}),
                               "window_weighted_mean_pnl": mean(vals) if vals else None}
            by_pricing = {}
            for price in BOTH:
                selector = lambda r: r["outcomes"][price]["pnl"]
                values = conditional(group,selector)
                ref = conditional(other,selector)
                by_pricing[price] = decomposition(values,ref,blocks)
            favorable = conditional(group,lambda r: r["outcomes"]["baseline"]["favorable"])
            ref_fav = conditional(other,lambda r: r["outcomes"]["baseline"]["favorable"])
            yield {"side":side,"spread":spread,"structure":tag,"eligible_assessed":len(supported),
                   "marks":len(group),"dates":len({r["day"] for r in group}),"windows":types,
                   "contrasts":by_pricing,"favorable_contrast":decomposition(favorable,ref_fav,blocks),
                   "observed_adverse_30m":marginal(group,lambda r: risk_value(r,observed,"30","adverse_bp")),
                   "outcomes":joint_metrics(group)}


def risk(row,path):
    put = row["side"]=="PUT"
    adverse,favorable = ("down","up") if put else ("up","down")
    strike = row["short"]
    return {"adverse_bp":path[f"{adverse}_bp"],"adverse_points":path[f"{adverse}_points"],
            "favorable_bp":path[f"{favorable}_bp"],"favorable_points":path[f"{favorable}_points"],
            "signed_return_bp":path["close_return_bp"]*(1 if put else -1),"duration":path["duration"],
            "range_bp":path["range_bp"],"range_points":path["range_points"],
            "short_strike_penetration": (path["low"]<strike if put else path["high"]>strike) if strike is not None else None,
            **{f"gt_{p}_points":path[f"{adverse}_points"]>p for p in (5,10,15,20,30)}}


def risk_value(row,obs,h,k):
    p = obs[row["day"],row["entry"]].get(h)
    return risk(row,p)[k] if p else None


def risk_tables(cells, observed, windows):
    is_start = {w["members"][0] for w in windows}
    for side,spread in product(SIDES,SPREADS):
        subset = [r for r in cells if (r["side"],r["spread"])==(side,spread)]
        for cohort in ("favorable","unfavorable","robust","stable_robust","isolated_robust","baseline_only","profitable","losing","stop","unassessable"):
            group = [r for r in subset if qualify(r,cohort)]
            for unit in ("candidate","window_start") if cohort in ("favorable","unfavorable") else ("candidate",):
                focal = group if unit=="candidate" else [r for r in group if r["candidate_id"] in is_start]
                for h in HORIZON_KEYS:
                    scored = [r | {"risk":risk(r,p)} for r in focal if (p:=observed[r["day"],r["entry"]].get(h))]
                    cols = {k:marginal(scored,lambda r:r["risk"][k]) for k in scored[0]["risk"]} if scored else {}
                    yield {"side":side,"spread":spread,"population":cohort,"unit":unit,"horizon":h,
                           "scheduled":len(focal),"assessed":len(scored),"dates":len({r["day"] for r in scored}),"risk":cols}


def times(cells, windows,features,obs):
    starts = {w["members"][0] for w in windows if w["status"]=="favorable"}
    first = {}
    for r in sorted(cells,key=lambda r:r["entry"]):
        if qualify(r,"favorable"):
            first.setdefault((r["day"],r["side"],r["spread"]),r["candidate_id"])
    for side,spread in product(SIDES,SPREADS):
        rows = [r for r in cells if (r["side"],r["spread"])==(side,spread)]
        segments = sorted({point(r,features)["segment"] for r in rows})
        for segment in ("all","core",*segments):
            selection = [r for r in rows if segment=="all" or
                         (point(r,features)["core"] if segment=="core" else point(r,features)["segment"]==segment)]
            favorites = [r for r in selection if qualify(r,"favorable")]
            stable = [r for r in selection if qualify(r,"stable_robust")]
            start = [r for r in selection if r["candidate_id"] in starts]
            yield {"side":side,"spread":spread,"segment":segment,"scheduled":len(selection),
                   "assessed":sum(qualify(r,"assessed") for r in selection),"scheduled_dates":len({r["day"] for r in selection}),
                   "favorable_marks":len(favorites),"favorable_dates":len({r["day"] for r in favorites}),
                   "stable_dates":len({r["day"] for r in stable}),"favorable_window_starts":len(start),
                   "first_favorable_dates":sum(r["candidate_id"]==first[r["day"],side,spread] for r in favorites),
                   "structures":dict(Counter(tag for r in start for tag in point(r,features)["structures"])),
                   "return_30m_before":marginal(start,lambda r:value(point(r,features),"signed_return_30m",side)),
                   "observed_adverse_30m":marginal(start,lambda r:risk_value(r,obs,"30","adverse_bp")),
                   "outcomes":joint_metrics(selection)}


def path_tables(windows,reps,by_id,features,ordered):
    groups=defaultdict(list)
    for w in windows:
        if w["status"]=="unassessable":
            continue
        for typ, k in (("start",w["members"][0]),("midpoint",w["representative"])):
            groups[w["spread"],w["side"],f"{w['status']}_{typ}"].append(by_id[k])
        if w["status"]=="favorable":
            groups[w["spread"],w["side"],w["favorable_subtype"]].append(by_id[w["members"][0]])
            if w["multi_mark"]:
                groups[w["spread"],w["side"],"favorable_multi_start"].append(by_id[w["members"][0]])
    for r in reps:
        if r["candidate_id"]:
            groups[r["spread"],r["side"],r["ranking"]].append(by_id[r["candidate_id"]])
    for (spread,side,group), sample in sorted(groups.items()):
        obs = [r | {"path":ordered[r["day"],r["entry"]]} for r in sample]
        ordered_summary = []
        for lag in range(-45,1,5):
            index=(lag+45)//5
            stats={}
            for unit in ("points","bp","scale_units"):
                values = conditional(obs,lambda r: r["path"]["observations"][index][unit])
                stats[unit] = {"candidate_distribution":values["distribution"],
                               "equal_date_distribution":quantiles([mean(v) for v in values["by_date"].values()])}
            ordered_summary.append({"offset_minutes":lag,**stats})
        yield {"spread":spread,"side":side,"population":group,"scheduled":len(sample),"dates":len({r["day"] for r in sample}),
               "aligned_paths":ordered_summary,"example_overlay_ids":[r["candidate_id"] for r in sample[:50]],
               "features":{name:marginal(sample,lambda r:value(point(r,features),name,side)) for name in (*KEYS,*EXTRA)}}
