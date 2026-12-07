"""MR029 market-only formation, with pairs finalized before reading outcomes."""
from collections import Counter, defaultdict
import json

from displacement_market import dist
from displacement_source import keyed
from location_formation_episodes import SIDE, episode_formation, prepare, window_relation
from location_formation_source import CODE, allocate, from_receipt, market_archive, pin, save
from multi_horizon_matches import adverse, diff, slr, support_map, tails
from multi_horizon_paths import LIMITS, PRIMARY, STAGES, describe, windows
from pattern_discovery.stats import BlockSummary
from practical_source import rows
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import fingerprints


def age_group(age):
    if age is None:
        return "unknown"
    return "0" if age == 0 else "5" if age == 5 else "10-15" if age <= 15 else "20-30" if age <= 30 else "over_30"


def descriptor(g):
    return {"age": dist([r["observable_age"] for r in g]), "observed_run_minutes": dist([r["observed_elapsed"] for r in g]),
            "consecutive": dist([r["consecutive"] for r in g]), "location": dist([r["location"] for r in g]),
            "location_change": dist([r["location_change"] for r in g]),
            "prior_episodes": dist([r["prior_episodes"] for r in g]), "clock": dist([r["entry"] for r in g]),
            "segment": dict(Counter(r["segment"] for r in g)),
            "trailing_ranges": {h: dist([r["ranges"][h] for r in g]) for h in ("15", "30")}}


def characterize(group, risk):
    rr = [risk[r["day"], r["entry"]] for r in group]
    supported = [r for r in rr if r["label"]["complete"]]
    return {"marks": len(group), "episodes": len({r["episode"] for r in group}),
            "dates": len({r["day"] for r in group}), "complete": len(supported),
            "slr": sum(r["label"]["slr"] for r in supported),
            "delayed": sum(r["label"]["delayed"] is True for r in supported),
            "early_safe": sum(r["label"]["early_safe"] for r in supported),
            "paths": {h: dist([adverse(r, h) for r in supported]) for h in PRIMARY},
            "increments": {f"{a}_{b}": dist([r["label"]["incremental_peaks"][f"{a}_{b}"] for r in supported])
                           for a,b in STAGES},
            "tail_rates": {h: {f"over{n}": sum(adverse(r, h) > n for r in supported)/len(supported)
                               if supported else None for n in (10,20,30)} for h in ("60","120")},
            "descriptors": descriptor(group)}


def assess(pairs, index, risk, blocks):
    valid, same_segment, support = [], [], []
    supported_archive = []
    for p in pairs:
        if p["status"] != "paired":
            continue
        d = p["day"]
        later, origin = (risk[d, p[k]] for k in ("later", "origin"))
        known = later["label"]["complete"] and origin["label"]["complete"]
        supported_archive.append({"day": d, "episode": p["episode"], "origin": p["origin"], "later": p["later"],
                                  "future_supported": known,
                                  "origin_category": origin["label"]["category"],
                                  "later_category": later["label"]["category"]})
        if known:
            valid.append((later, origin))
            support.append(index[d, p["origin"]])
            if p["same_segment"]:
                same_segment.append((later, origin))
    primary = diff(valid, slr, blocks, True)
    tail = {h: tails(valid, h, blocks) for h in ("60", "120")}
    def lower(x, maximum):
        return x is not None and x < maximum

    gates = {"pairs": primary["pairs"] >= 50, "dates": primary["sessions"] >= 30,
             "gain": primary["mean"] is not None and primary["mean"] >= .10,
             "interval": primary["ci_low"] is not None and primary["ci_low"] > 0,
             "directional_p": lower(primary["directional_p"], .05),
             "positive_in_two_periods": sum(r["mean"] > 0 for r in primary["chronology"].values()) >= 2,
             "p95_60": lower(tail["60"]["p95"], 5), "p95_120": lower(tail["120"]["p95"], 5),
             "over30_120": lower(tail["120"]["over"]["30"]["mean"], .05)}
    result = {"primary": primary, "gates": gates, "passes": all(gates.values()),
              "same_clock_segment": diff(same_segment, slr, blocks),
              "later_clock_stability": support_map(valid, index, blocks),
              "origin_clock_stability": support_map([(later | {"entry": origin["entry"]}, origin) for later, origin in valid], index, blocks),
              "origin_clock_stability_orientation": "later minus origin",
              "delayed_unconditional": diff(valid, lambda r:r["label"]["delayed_unconditional"], blocks),
              "delayed_both_early_safe": diff(valid, lambda r:r["label"]["delayed"], blocks),
              "adverse": {h: diff(valid, lambda r:adverse(r, h), blocks) for h in PRIMARY},
              "increments": {f"{a}_{b}": diff(valid, lambda r:r["label"]["incremental_peaks"][f"{a}_{b}"], blocks)
                             for a,b in STAGES},
              "tails": tail, "causal_exclusions": dict(Counter(p["status"] for p in pairs)),
              "future_unsupported": sum(not p["future_supported"] for p in supported_archive),
              "origin_population": characterize([r for r in index.values() if r["state"] == "fresh_origin"], risk),
              "paired_survivor_origins": characterize(support, risk),
              "paired_survivor_later": characterize([index[x["day"], x["entry"]] for x,_ in valid], risk)}
    return result, supported_archive


def run():
    spec = pin()
    a, am, dates, ancestry = market_archive()
    features = rows(a, am, "causal.jsonl.gz")
    mr20, m20 = from_receipt("MR020-adverse-movement-risk-discovery", "market-freeze.json")
    old = keyed(rows(mr20, m20, "causal.jsonl.gz"))
    if len(old) != len(features) or any(any(f[k] != ref[k] for k in ref) for f in features
                                      for ref in [old[f["day"], f["entry"]]]):
        raise ValueError("MR028 causal features differ from their MR020 source")
    causal, episodes, pairs = prepare(features, dates)
    root = allocate()
    prepared = {}
    for name, g in (("causal-episodes.jsonl.gz", causal), ("pre-outcome-pairs.jsonl.gz", pairs)):
        tape(root / name, g)
        prepared[name] = digest((root / name).read_bytes())

    raw_risk = [r for r in rows(a, am, "future-risk.jsonl.gz") if r["side"] == SIDE]
    risk = keyed(raw_risk)
    index = keyed(causal)
    if risk.keys() != index.keys():
        raise ValueError("MR028 exact Call horizon identities differ")
    for r in raw_risk:
        label = describe(r["paths"])
        if any(r["label"][key] != v for key,v in label.items() if key != "later_anchor"):
            raise ValueError("MR028 endpoint or path label differs")
    wc = [w for w in rows(a, am, "slr-windows.jsonl.gz") if w["side"] == SIDE]
    census = (sum(r["label"]["slr"] is True for r in raw_risk), len(wc),
              sum(w["marks"]>1 for w in wc), sum(w["stable"] for w in wc), len({w["day"] for w in wc}))
    if wc != list(windows(raw_risk)) or census != (1363, 470, 293, 192, 143):
        raise ValueError("MR028 original Call SLR catalog differs")
    comp = json.loads(artifact(a, am, "primary.json"))["C02"]
    if comp["E01"]["pairs"] != 237 or comp["E01"]["sessions"] != 81 or not comp["passes"]:
        raise ValueError("MR028 frozen parent Call Location evidence differs")
    formation, transitions = episode_formation(episodes,causal,risk)
    links = [window_relation(w,index) for w in wc]
    summary, observed_pairs = assess(pairs,index,risk,BlockSummary(dates))
    qual = [r for r in causal if r["qualifies"]]
    strata = {k: characterize([r for r in qual if pred(r)],risk) for k,pred in (
        ("all", lambda r:True), ("fresh_origin", lambda r:r["state"]=="fresh_origin"),
        ("established", lambda r:r["state"]=="established"),
        ("left_censored",lambda r:r["state"]=="left_censored"))}
    by_age = {k: characterize([r for r in qual if age_group(r["observable_age"])==k],risk)
              for k in ("0", "5", "10-15", "20-30", "over_30", "unknown")}
    conditional = {k: descriptor([r for r in qual if risk[r["day"],r["entry"]]["label"]["category"]==k])
                   for k in ("P1","P2")}
    formation_summary = {"states": strata, "age": by_age, "early_safe_P1_P2": conditional,
                         "formation": dict(Counter(e["formation"] for e in formation)),
                         "first_slr_true_age": dist([e["first_slr_true_age"] for e in formation]),
                         "intermittent": sum(e["intermittent"] for e in formation),
                         "termination": dict(Counter(e["termination"] for e in formation)),
                         "observed_duration": dist([e["duration_minutes"] for e in formation]),
                         "slr_windows": dict(Counter(w["relation"] for w in links)),
                         "stable_slr_windows": dict(Counter(w["relation"] for w in links if w["stable"])),
                         "adjacent_transitions": transitions}
    source = {"dates": len(dates), "marks": len(causal), "qualified": len(qual), "episodes": len(episodes),
              "fresh": sum(not e["left_censored"] for e in episodes),
              "left_censored": sum(e["left_censored"] for e in episodes), "parent_manifests": ancestry,
              "complete_opening":71,"incomplete_opening":77,
              "MR028_run": a.name, "MR028_market_hashes": am["outputs_sha256"],
              "MR028_call_catalog": {"marks":census[0], "windows":census[1], "multimark":census[2],
                                     "stable":census[3], "dates":census[4]}, "MR028_C02": comp}
    save(root, "market", {"dates":dates, "code":fingerprints(CODE), "option_outcomes_accessed":False,
                          "prepared":prepared, "registered_hashes":spec},
         {"source-reconciliation.json":source, "primary.json":summary, "formation-summary.json":formation_summary},
         {"episode-formation.jsonl.gz":formation, "pair-outcomes.jsonl.gz":observed_pairs,
          "slr-window-correspondence.jsonl.gz":links,
          "opportunity-formation.jsonl.gz":[{"day":r["day"],"entry":r["entry"],"side":SIDE,
               "label":r["label"],"paths":{h:{k: r["paths"][h][k] for k in ("adverse","terminal","recovery","peak_at")}
                                          if r["paths"][h] else None for h in PRIMARY}} for r in raw_risk]},
         prepared=prepared)


if __name__ == "__main__":
    run()
