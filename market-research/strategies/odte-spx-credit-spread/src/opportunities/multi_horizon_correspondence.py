"""MR028 Stage B. Join frozen market labels to original PCV2 identities and outcomes."""
from collections import Counter, defaultdict
import json
from statistics import mean

from context_signals.source import market_inputs
from displacement_market import dist
from displacement_source import keyed
from location_admission import PC_REL, sources, validate_census
from location_analysis import linked, opportunity_tape
from location_metrics import validate_lifecycle
from multi_horizon_atlas import render
from multi_horizon_matches import SIDE, diff, slr, support_map
from multi_horizon_source import freeze, receipt, save
from pattern_discovery.stats import BlockSummary
from post_entry_lifecycle import SCENARIOS
from pricing_sensitivity_source import archive25
from pricing_sensitivity_support import prior_hashes
from practical_source import rows
from risk_discovery_market import SIDES
from run_mr013_market import artifact
from unconstrained_source import verified
from underlying_risk.source import fingerprints

CODE = ("multi_horizon_correspondence.py", "multi_horizon_atlas.py")


def economics(group, scenario, blocks):
    values = [r["pricing"][scenario] for r in group]
    known = [p for p in values if p["resolved"]]
    wins = [p["pnl"] for p in known if p["pnl"] > 0]
    losses = [p["pnl"] for p in known if p["pnl"] < 0]
    by_day = defaultdict(list)
    for r in group:
        p = r["pricing"][scenario]
        if p["resolved"]:
            by_day[r["day"]].append(p["pnl"])
    return {"selected": len(group), "resolved": len(known), "unresolved": len(group)-len(known),
            "expectancy_date": blocks.evaluate(by_day), "pooled": mean(p["pnl"] for p in known) if known else None,
            "win_rate": len(wins)/len(known) if known else None, "average_win": mean(wins) if wins else None,
            "average_loss": mean(losses) if losses else None,
            "exit": dict(Counter(p["exit_reason"] for p in known)),
            "stop_rate": sum(p["exit_reason"] == "stop_loss" for p in known)/len(known) if known else None,
            "target_rate": sum(p["exit_reason"] == "profit_target" for p in known)/len(known) if known else None,
            "hold": dist([p["hold"] for p in known]), "stop_overshoot": dist([p["stop_overshoot"] for p in known]),
            "mae": dist([p["exit_event"]["mae_dollars"] for p in known]),
            "mfe": dist([p["exit_event"]["mfe_dollars"] for p in known]),
            "initial_distance": dist([r["position"]["distance"] for r in group]),
            "stops_after_15": sum(p["exit_reason"] == "stop_loss" and p["hold"] > 15 for p in known),
            "stop_without_touch": sum(p["exit_reason"] == "stop_loss" and p["exit_strike_order"] == "no_touch"
                                      for p in known)}


def summarize(group, blocks):
    paired = [r for r in group if all(r["pricing"][s]["resolved"] for s in SCENARIOS)]
    diffs = defaultdict(list)
    for r in paired:
        diffs[r["day"]].append(r["pricing"]["conservative"]["pnl"]-r["pricing"]["baseline"]["pnl"])
    return {"selected": len(group), "favorable": sum(r["opportunity"]["favorable"] for r in group),
            "robust": sum(r["opportunity"]["robust"] for r in group),
            "stable": sum(r["opportunity"]["stable"] for r in group),
            "paired_scenarios": len(paired), "conservative_minus_baseline": blocks.evaluate(diffs),
            "relative_buffer": dist([r["relative_buffer"] for r in group]),
            **{s: economics(group, s, blocks) for s in SCENARIOS}}


def representative(risk, both, daily, projection):
    answer = {}
    def earliest(k, eligible):
        row = min(eligible, key=lambda r: (r["day"], r.get("entry", 0), r.get("side", ""), r.get("id", "")), default=None)
        answer[k] = {i: row[i] for i in ("day", "entry", "side", "id") if i in row} if row else None
    for i in range(1, 6):
        earliest(f"path P{i}", (r for r in risk if r["label"]["category"] == f"P{i}"))
    for k in ("put_only", "call_only", "both"):
        earliest(k, (r for r in both if r["category"] == k))
    earliest("no SLR morning", (d for d in daily if not any(d[s]["marks"] for s in SIDES)))
    earliest("SLR with Baseline loss", (r for r in projection if r["label"]["slr"] is True
             and r["pricing"]["baseline"]["resolved"] and r["pricing"]["baseline"]["pnl"] < 0))
    earliest("non-SLR with Baseline gain", (r for r in projection if r["label"]["complete"] and not r["label"]["slr"]
             and r["pricing"]["baseline"]["resolved"] and r["pricing"]["baseline"]["pnl"] > 0))
    return answer


def book_links(archived, manifest, selection, features, windows):
    authored = rows(archived, manifest, "frozen-book-identities.jsonl.gz")
    original = json.loads(artifact(archived, manifest, "frozen-books-summary.json"))
    by_id = {r["id"]: r for r in selection.values()}
    wk = defaultdict(list)
    grouped = defaultdict(list)
    for w in windows:
        wk[w["day"], w["side"]].append(w)
    for row in authored:
        source = row["population"]
        if source not in ("MR019-S01", "MR021", "MR024"):
            continue
        identity = row.get("position_id") if source == "MR019-S01" else row["id"]
        if identity is None:
            continue
        scenario = row["scenario"]
        r = by_id[identity]
        if ((row["day"], row["entry"]) != (r["day"], r["entry"]) or
                (row.get("daily_pnl") if source == "MR019-S01" else row.get("pnl")) != r["pricing"][scenario]["pnl"]):
            raise ValueError("archived frozen book identity differs")
        later = [w["start"] for w in wk[r["day"], r["side"]] if w["start"] > r["entry"]]
        f = features[r["day"], r["entry"]]
        grouped[source + "/" + row["book"] + "/" + scenario].append(
            {k: r[k] for k in ("id", "day", "entry", "side", "label")} |
            {"pnl": r["pricing"][scenario]["pnl"], "slr_windows_starting_later": later,
             "causal_location": f["location"], "displacement_30": f["dynamics"][r["side"]]["displacement_30"],
             "B": f["signals"]["B"], "E04": f["signals"]["E04"]})
    summary = {}
    for k, g in sorted(grouped.items()):
        summary[k] = {"admitted": len(g), "complete": sum(r["label"]["complete"] for r in g),
                      "early_safe_supported": sum(r["label"]["delayed"] is not None for r in g),
                      "slr": sum(r["label"]["slr"] is True for r in g),
                      "delayed": sum(r["label"]["delayed"] is True for r in g),
                      "with_later_window": sum(bool(r["slr_windows_starting_later"]) for r in g),
                      "non_slr_with_later_window": sum(bool(r["slr_windows_starting_later"]) and
                          r["label"]["complete"] and not r["label"]["slr"] for r in g),
                      "categories": dict(Counter(r["label"]["category"] for r in g)),
                      "original": original[k]}
    return summary, [r | {"book": k} for k, g in sorted(grouped.items()) for r in g]


def run():
    market, mm, commit = freeze()
    dates = mm["dates"]
    feat = rows(market, mm, "causal.jsonl.gz")
    risk = rows(market, mm, "future-risk.jsonl.gz")
    both = rows(market, mm, "asymmetry.jsonl.gz")
    daily = rows(market, mm, "daily-opportunities.jsonl.gz")
    windows = rows(market, mm, "slr-windows.jsonl.gz")
    pairs = rows(market, mm, "matches.jsonl.gz")
    features = keyed(feat)
    ri = keyed(risk, ("day", "entry", "side"))
    _, _, src, manifest, _ = sources()
    construction = keyed(rows(src, manifest, "construction.jsonl.gz"), ("day", "entry", "side"))
    _, census = validate_census(dates, feat, construction)
    pc_study = PC_REL.rsplit("/", 1)[-1]
    pc, pm = verified(receipt(pc_study, "revaluation-receipt.json"), "revaluation")
    _, _, prior, pa = archive25()
    parents = prior_hashes(dates, pa)
    if pm["dates"] != dates or pm["outputs_sha256"] != pa["inputs"]["valuation"]:
        raise ValueError("MR025 original valuation attribution differs")
    life = keyed(rows(prior, pa, "lifecycles.jsonl.gz"), ("id", "scenario"))
    archive, labels = linked(rows(pc, pm, "positions.jsonl.gz"), construction,
                             rows(pc, pm, "opportunity-windows.jsonl.gz"), rows(pc, pm, "robust-zones.jsonl.gz"))
    opportunity_tape(rows(pc, pm, "opportunity-cells.jsonl.gz"), labels)
    selected = {}
    for identity, r in archive.items():
        p = r["position"]
        day, t, side = key = (p["day"], p["entry"], p["side"])
        for scenario, price in r["pricing"].items():
            validate_lifecycle(p, price, scenario)
            if price != life[identity, scenario]["outcome"]:
                raise ValueError("original MR025 PCV2 outcome differs")
        span = features[day, t]["ranges"]["30"]
        selected[key] = {"id": identity, "day": day, "entry": t, "side": side, "position": p,
                         "label": ri[key]["label"], "pricing": r["pricing"], "opportunity": labels[key],
                         "pcv1_common": r["value_source_position"] is not None,
                         "relative_buffer": p["distance"]/span if span else None}
    blocks = BlockSummary(dates)
    groups = defaultdict(list)
    for r in selected.values():
        groups[r["side"], r["label"]["category"]].append(r)
    availability = Counter((r["side"], r["label"]["category"]) for r in risk)
    summary = {s: {f"P{i}": summarize(groups[s, f"P{i}"], blocks) |
                   {"scheduled": availability[s, f"P{i}"]} for i in range(1, 8)} for s in SIDES}
    contrasts = {}
    for c, side in SIDE.items():
        support = [(selected[p["day"], p["exposed"], side], selected[p["day"], p["reference"], side])
                   for p in pairs if p["condition"] == c and (p["day"], p["exposed"], side) in selected and
                   (p["day"], p["reference"], side) in selected]
        complete = [(a, b) for a, b in support if a["label"]["complete"] and b["label"]["complete"]]
        contrasts[c] = {"slr": diff(support, slr, blocks), "stability": support_map(complete, features, blocks),
                        "payoff": {s: diff(support, lambda r: r["pricing"][s]["pnl"], blocks) for s in SCENARIOS},
                        "PCV1_common_both": diff([(a, b) for a, b in complete if a["pcv1_common"] and b["pcv1_common"]], slr, blocks)}
    books, links = book_links(prior, pa, selected, features, windows)
    cases = representative(risk, both, daily, selected.values())
    opened, audit = market_inputs()
    if opened != dates:
        raise ValueError("atlas calendar differs")
    save("correspondence", {"dates": dates, "market_freeze_commit": commit,
                           "market_hashes": mm["outputs_sha256"], "code": fingerprints(CODE),
                           "parents": parents, "pcv2_manifest_outputs": pm["outputs_sha256"]},
         {"correspondence.json": {"selected": census, "category_economics": summary, "matched": contrasts},
          "frozen-books.json": books, "cases.json": cases},
         {"pcv2-links.jsonl.gz": selected.values(), "frozen-book-links.jsonl.gz": links},
         lambda root: render(root, dates, audit, feat, ri, windows, selected, cases))


if __name__ == "__main__":
    run()
