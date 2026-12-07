"""MR026 completed archive-only component comparisons and market correspondence."""
from collections import Counter, defaultdict
import json
from math import fsum, isclose

from context_signals.source import market_inputs
from location_metrics import diff
from mechanism_paths import vix
from pattern_discovery.stats import BlockSummary
from post_entry_lifecycle import stop_class
from post_entry_market import geometry_path
from pricing_sensitivity_atlas import render
from pricing_sensitivity_engine import MAP, PAIRS, economics_difference, evaluate, event_value, factorial, mark_pattern, mechanical, parity
from pricing_sensitivity_metrics import (SIDES, attribution, attribution_summary, comparison, economics, horizontal,
                                        incidence, series, stat, summarize)
from pricing_sensitivity_source import archive25, frozen, save
from practical_source import market_profile, rows
from risk_discovery_market import SIGN, completed_range, path
from run_mr013_market import artifact
from underlying_risk.source import fingerprints

CODE = ("pricing_sensitivity_analysis.py","pricing_sensitivity_engine.py","pricing_sensitivity_metrics.py","pricing_sensitivity_atlas.py")


def subgroup(p):
    f = p["context"]
    a = p["position"]
    def binning(x,bands):
        return str(sum(x>=b for b in bands)) if x is not None else "unknown"
    span = f["ranges"]["30"]
    hold = p["original"]["baseline"]["outcome"]["hold"]
    return {"credit_baseline":binning(a["baseline_credit"],(1.05,1.15)),
            "credit_conservative":binning(a["conservative_credit"],(.8,.9)),
            "distance":binning(a["distance"],(30,45)),
            "relative_buffer":binning(a["distance"]/span if span else None,(1,2)),
            "range30":binning(span,(10,20)),
            "VIX":binning(f["vix_level"],(15,25)),
            "segment":str(f["segment"]),"core":"core" if f["core"] else "extension",
            "opening":"complete" if f["opening"] else "incomplete",
            "construction":"PCV1_common" if p["pcv1_common"] else "PCV2_new",
            "original_hold":("through_30" if hold<=30 else "through_60" if hold<=60 else "after_60") if hold is not None else "unknown"}


def trigger_market(p,r,grid,deadline):
    at = r["event"]
    holding = geometry_path(grid,p,at)
    prior = r["previous"]
    bar = grid.get(at//300*300)
    close = bar["candle"]["spx"] if bar and bar["at"]==at and bar["candle"] else None
    before = grid.get(prior//300*300) if prior is not None else None
    before_close = before["candle"]["spx"] if before and before["at"]==prior and before["candle"] else None
    sign,k = SIGN[p["side"]],p["short"]
    result = {q:holding[q] if holding else None for q in
              ("adverse","favorable","terminal","minimum_clearance","peak_consumption","close_clearance","touch_at","penetration_at")}
    archive_geometry = {"short_touch_at":holding["touch_at"],"short_cross_at":holding["penetration_at"],
                        "terminal_clearance_points":holding["close_clearance"]} if holding else None
    result |= {"geometry":stop_class(archive_geometry,at),"net_consumption":sign*(close-p["spot"])/p["distance"] if close else None,
               "spx_change_since_previous":diff(close,before_close),"vix":vix(grid,at),
               "range15":completed_range(grid,at//300*300,15,at),"time_to_deadline":(deadline-at)/60.}
    post = {}
    for h in (5,15,30,60,"deadline"):
        end = deadline if h=="deadline" else at+60*h
        f = path(grid,at,end,close,p["side"]) if close is not None and at<end<=deadline else None
        if f:
            sign = SIGN[p["side"]]
            best = "low" if sign==1 else "high"
            worst = "high" if sign==1 else "low"
            candles = [grid[x[0]//300*300]["candle"] for x in f["steps"]]
            resumed = [sign*(b[worst]-k) for b in candles]
            post[str(h)] = {q:f[q] for q in ("adverse","favorable","terminal","duration","end")} | {
                "close_recovered_to_entry":any(sign*(b["spx"]-p["spot"])<=0 for b in candles),
                "ohlc_recovered_to_entry":any(sign*(b[best]-p["spot"])<=0 for b in candles),
                "short_touch":any(x>=0 for x in resumed),"short_penetration":any(x>0 for x in resumed)}
        else:
            post[str(h)]=None
    return result,post


def projection(stops):
    groups = defaultdict(list)
    for r in stops:
        groups[r["side"],r["scenario"]].append(r)
        if r["scenario"]!="S00":
            groups[r["side"],r["scenario"]+"/"+r["position_crossing"]].append(r)
    out = {}
    for (s,scenario),g in sorted(groups.items()):
        fields = ("adverse","minimum_clearance","peak_consumption","close_clearance","net_consumption","spx_change_since_previous",
                  "vix","range15","time_to_deadline")
        out[f"{s}/{scenario}"] = {"stops":len(g), "geometry":dict(Counter(x["observed"]["geometry"] for x in g)),
            "metrics":{k:series(x["observed"].get(k) for x in g) for k in fields},
            "overshoot":series(x["overshoot"] for x in g),"previous_margin":series(x["previous_margin"] for x in g),
            "later":{h:{"support":len(q),"greater_10":sum(x["adverse"]>10 for x in q),
                         "recovered_at_close":sum(x["close_recovered_to_entry"] for x in q),
                         "adverse":series(x["adverse"] for x in q)}
                      for h in ("5","15","30","60","deadline") for q in
                      [[r["post"][h] for r in g if r["post"][h] is not None]]}}
    return out


def book_projections(r25,m25,index,blocks):
    links = rows(r25,m25,"frozen-book-identities.jsonl.gz")
    old = json.loads(artifact(r25,m25,"frozen-books-summary.json"))
    grouped,records = defaultdict(dict),[]
    for r in links:
        source = r["population"]
        if source not in ("MR019-S01","MR021","MR024"):
            continue
        id_ = r.get("position_id") if source=="MR019-S01" else r["id"]
        if id_ is None:
            continue
        if id_ not in index or (r["day"],r["entry"])!=(index[id_]["day"],index[id_]["entry"]):
            raise ValueError("MR025 exact frozen chronological entry identity differs")
        pos = index[id_]
        expected = r.get("daily_pnl") if source=="MR019-S01" else r.get("pnl")
        if expected!=pos["original_payoff"][r["scenario"]]:
            raise ValueError("original prior book economics differ")
        k = source+"/"+r["book"]
        grouped[k][id_] = pos
        records.append({"population":source,"book":r["book"],"scenario":r["scenario"],"id":id_,
                        "day":pos["day"],"entry":pos["entry"],"side":pos["side"],"original_pnl":expected})
    source_e01 = [r for r in records if r["population"]=="MR024" and r["book"]=="E01" and r["scenario"]=="baseline"]
    if len(source_e01)!=123 or sum(x["original_pnl"] is not None for x in source_e01)!=122:
        raise ValueError("original MR024 E01 exact lifecycle census differs")
    summary = {}
    for name,rs in sorted(grouped.items()):
        allrows = list(rs.values())
        summary[name] = {"identities":len(rs),"window_duration":series(r["window_duration"] for r in allrows),
                         "paired_known_30":comparison(allrows,"lifecycle/30/stop",blocks),
                         "crossing_15":comparison(allrows,"crossing/15/stop",blocks),
                         "resolved":{n:economics([r["life"][n] for r in allrows]) for n in MAP},
                         "original_baseline":old[name+"/baseline"],"original_conservative":old[name+"/conservative"],
                         "original_stop_attribution":attribution_summary(allrows),
                         "complete_four":sum(r["complete"] for r in allrows),
                         "resolved_deltas":{b:stat(allrows,lambda r:r["life"][b]["net"]-r["life"]["S00"]["net"]
                          if r["life"][b]["net"] is not None and r["life"]["S00"]["net"] is not None else None,blocks)
                                            for b in ("S01","S02","S03")}}
    return summary,records


def chosen_cases(g,stops):
    result = []
    def add(label,group,rank=lambda r:0):
        rs = list(group)
        x = min(rs,key=lambda r:(rank(r),r["day"],r.get("at",r["entry"]),r["entry"],r["id"]),default=None)
        result.append({"label":label,"support":len(rs),"identity":{k:x[k] for k in ("id","day","entry","side","scenario","at")
                                                                  if k in x} if x else None})
    for label,k in (("Credit-only additional stop","credit_only"),("Debit-only additional stop","debit_only"),
                    ("Either component sufficient","either"),("Both components required","both_required")):
        add(label,(r|{"at":r["life"]["S03"]["event"]} for r in g if r["lifecycle_crossing_class"]==k))
    for label,sc in (("Credit-only earlier stop","S01"),("Debit-only earlier stop","S02")):
        add(label,(r|{"at":r["cross"][sc]["stop"]} for r in g if r["cross"][sc]["stop"] is not None and
                   r["cross"]["S00"]["stop"] is not None and r["cross"][sc]["stop"]<r["cross"]["S00"]["stop"]))
    add("No component changes first exit",(r for r in g if r["complete"] and len({(v["status"],v["event"]) for v in r["life"].values()})==1))
    for label,sc in (("Lower credit delays target","S01"),("Higher debit delays target","S02")):
        add(label,(r for r in g if r["cross"]["S00"]["target"] is not None and r["cross"][sc]["target"] is not None and
                   r["cross"]["S00"]["target"]<r["cross"][sc]["target"]))
    add("Component changes target to stop",(r for r in g if r["life"]["S00"]["status"]=="profit_target" and
                                           any(r["life"][s]["status"]=="stop_loss" for s in ("S01","S02","S03"))))
    add("Target before later mechanical stop",(r for r in g if any(v["status"]=="profit_target" and r["cross"][s]["stop"] is not None and
                                                                         v["event"]<r["cross"][s]["stop"] for s,v in r["life"].items())))
    add("Mixed scenario unresolved at support boundary",(r for r in g if r["mixed_unresolved"]))
    add("Baseline exit before Conservative stop can be compared",(r for r in g if r["original_attribution"]["earlier_baseline_exit"]))
    add("Conservative exits before Baseline lifecycle ends",(r for r in g if None not in r["original_exit_clocks"] and
                                                              r["original_exit_clocks"][1]<r["original_exit_clocks"][0]))
    def nonlinear(r):
        f = factorial(r["endpoints"]["lifecycle/30/stop"])
        return f and abs(f["interaction"])==1
    add("Additive margin with nonlinear lifecycle interaction",(r for r in g if nonlinear(r)))
    add("Substantial economic difference on identical geometry",(r for r in g if r["life"]["S00"]["net"] is not None and
        r["life"]["S03"]["net"] is not None and abs(r["life"]["S03"]["net"]-r["life"]["S00"]["net"])>=100),
        lambda r:-abs(r["life"]["S03"]["net"]-r["life"]["S00"]["net"]))
    add("Largest archived-mark synthetic stop overshoot",stops,lambda r:-r["overshoot"])
    add("Earlier stop with lower overshoot",(r for r in g if r["life"]["S00"]["status"]=="stop_loss" and any(
        r["life"][n]["status"]=="stop_loss" and r["life"][n]["event"]<r["life"]["S00"]["event"] and
        r["life"][n]["overshoot"]<r["life"]["S00"]["overshoot"] for n in ("S01","S02","S03"))))
    credit = [r for r in stops if r["scenario"]=="S01" and r["credit_induced"] and r["post"]["30"]]
    add("Credit-induced stop followed by further adversity",(r for r in credit if r["post"]["30"]["adverse"]>10))
    add("Credit-induced stop followed by entry recovery",(r for r in credit if r["post"]["30"]["close_recovered_to_entry"]))
    add("Incomplete opening history",(r for r in g if r["strata"]["opening"]=="incomplete"))
    add("Unsupported or missing valuation history",(r for r in g if not r["window_duration"]))
    return result


def run():
    a,am,freeze = frozen()
    ma,mam,r25,m25 = archive25()
    if am["sources"]["mr025_completed"]!=m25["outputs_sha256"] or am["sources"]["mr025_market"]!=mam["outputs_sha256"]:
        raise ValueError("MR026 support freeze from a different MR025 archive")
    dates = am["dates"]
    days,audit = market_inputs()
    if days!=dates or any(audit[d]["daily_sha256"]!=mam["inputs"]["profiles"][d] for d in days):
        raise ValueError("authorized observed path profiles differ")
    grids = {d:market_profile(d,audit)[0] for d in days}
    settings = json.loads(artifact(a,am,"support-summary.json"))["settings"]
    positions = {r["id"]:r for r in rows(a,am,"positions.jsonl.gz")}
    windows = {r["id"]:r for r in rows(a,am,"support-windows.jsonl.gz")}
    mt = defaultdict(list)
    for r in rows(a,am,"exact-common-marks.jsonl.gz"):
        mt[r["id"]].append(r)
    fixed = {r["id"]:r for r in rows(ma,mam,"fixed-risk.jsonl.gz")}
    if not (len(positions)==5195 and positions.keys()==fixed.keys()==windows.keys()):
        raise ValueError("MR026 exact selected identity census differs")
    book_members = {r.get("id",r.get("position_id")) for r in rows(r25,m25,"frozen-book-identities.jsonl.gz")
                    if r["population"] in ("MR019-S01","MR021","MR024")}
    integrated,resolved_rows,arithmetic,stops,econ = [],[],[],[],[]
    for id_,pos in positions.items():
        w = windows[id_]
        p = pos["position"]
        marks = mt[id_]
        prefix = [r for r in marks if r["primary"]]
        if [r["at"] for r in prefix]!=w["clock"]:
            raise ValueError("component observation escaped the frozen clock")
        spec,cross,life,holding = evaluate(pos,w,prefix,settings)
        check = parity(pos,w,life)
        ident = {k:pos[k] for k in ("day","entry","side","id")}
        active = {n:{x[0] for x in holding[n]} for n in MAP}
        cm = [ident | {"at":r["at"],"primary":r["primary"],"debit_baseline":r["debit_baseline"],
                         "debit_conservative":r["debit_conservative"],
                         "alive_before":{n:r["at"] in active[n] for n in MAP} if r["primary"] else None}
                      | mechanical(r,spec) for r in marks]
        arithmetic.extend(cm)
        pc,orig = attribution(pos,w,cross,life,cm)
        actual_stop_clock = life["S03"]["event"] if life["S03"]["status"]=="stop_loss" else None
        actual_class = mark_pattern([event_value(life[n],p["entry"],actual_stop_clock,"stop","lifecycle") for n in MAP]
                                  ) if actual_stop_clock is not None else "unsupported"
        row = ident | {"window_duration":w["duration"],"common_count":w["common_count"],"paired_credit":w["paired_valid_credit"],
                       "width":p["width"],"distance":p["distance"],"risk15":(fixed[id_]["paths"]["15"] or {}).get("adverse"),
                       "original_baseline":pos["original"]["baseline"]["status"],
                       "original_conservative":pos["original"]["conservative"]["status"],
                       "original_exit_clocks":w["original_exits"],
                       "original_payoff":{n:r["outcome"]["pnl"] for n,r in pos["original"].items()},
                       "original_joint":all(r["outcome"]["resolved"] for r in pos["original"].values()),
                       "complete":all(r["event"] is not None for r in life.values()),
                       "mixed_unresolved":any(life[n]["event"] is None for n in ("S01","S02")),
                       "frozen_book":id_ in book_members,"opportunity":pos["opportunity"],"strata":subgroup(pos),
                       "cross":cross,"life":life,"parity":check,"position_crossing":pc,"original_attribution":orig,
                       "lifecycle_crossing_class":actual_class,
                       "endpoints":horizontal(pos,cross,life,w)}
        integrated.append(row)
        for scenario,l in life.items():
            resolved_rows.append(ident | {"scenario":scenario,"credit_source":spec[scenario]["credit_source"],
                                          "debit_source":spec[scenario]["debit_source"],
                                          "original_parity":check.get(scenario)} | l)
            if l["status"]=="stop_loss":
                observed,post = trigger_market(p,l,grids[p["day"]],w["deadline"])
                stops.append(ident | {"scenario":scenario,"at":l["event"],"overshoot":l["overshoot"],
                    "prior":l["previous"],"previous_margin":l["previous_margin"],"position_crossing":pc["by_clock"],
                    "credit_induced":scenario=="S01" and event_value(life["S00"],p["entry"],l["event"],"stop","lifecycle") is False,
                    "observed":observed,"post":post})
        for start,end in PAIRS:
            delta = economics_difference(life[start],life[end])
            if delta is not None:
                econ.append(ident | {"reference":start,"scenario":end,"reference_clock":life[start]["event"],
                                     "scenario_clock":life[end]["event"]} | delta)
    if len(arithmetic)!=48106 or len(resolved_rows)!=20780:
        raise ValueError("full MR026 source or scenario census differs")
    blocks = BlockSummary(dates)
    em = json.loads(artifact(r25,m25,"scenario-summary.json"))
    side_results = {}
    for side in SIDES:
        subset = [r for r in integrated if r["side"]==side]
        marks = [r for r in arithmetic if r["side"]==side]
        side_results[side] = summarize(subset,marks,blocks)
        actual = side_results[side]["arithmetic"]["same_mark"]
        ref = em[side]["common_mark_components_equal_date"]
        for kk,old in (("credit_component","threshold_component"),("debit_component","delta_debit"),("combined","delta_margin")):
            if not isclose(actual[kk]["mean"],ref[old]["mean"],abs_tol=1e-9,rel_tol=0):
                raise ValueError("MR025 equal-date within-position arithmetic did not reproduce")
    index = {r["id"]:r for r in integrated}
    prior,book_rows = book_projections(r25,m25,index,blocks)
    cases = chosen_cases(integrated,stops)
    result = {"support":json.loads(artifact(a,am,"support-summary.json")),"side":side_results,
              "sample_count":len(cases),"synthetic_scenario_records":len(resolved_rows),
              "extra_outcome_archive_created":False,"original_mr024":prior["MR024/E01"]}
    meta = {"dates":dates,"support_commit":freeze,"support_hashes":am["outputs_sha256"],"code":fingerprints(CODE),
            "sources":am["sources"],"original_frozen_book_tape":m25["outputs_sha256"]["frozen-book-identities.jsonl.gz"]}
    market_correspondence = projection(stops)
    original_stops = json.loads(artifact(r25,m25,"lifecycle-summary.json"))
    market_correspondence["original_archived_stops"] = {k:v["stops"] for k,v in original_stops.items()}
    save("analysis",meta,{"results.json":result,"market-correspondence.json":market_correspondence,
                         "frozen-books-summary.json":prior,"cases.json":cases},
         {"same-mark-components.jsonl.gz":arithmetic,"position-crossings-and-horizons.jsonl.gz":integrated,
          "synthetic-lifecycles.jsonl.gz":resolved_rows,"paired-payoff-accounting.jsonl.gz":econ,
          "underlying-stop-correspondence.jsonl.gz":stops,"frozen-book-links.jsonl.gz":book_rows},
          lambda root:render(root,dates,grids,positions,windows,index,arithmetic,stops,cases))


if __name__=="__main__":
    run()
