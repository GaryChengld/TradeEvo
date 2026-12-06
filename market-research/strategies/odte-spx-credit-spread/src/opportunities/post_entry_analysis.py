"""MR025 Stage B–D archived stop, warning and predecessor analysis."""
from collections import Counter
import json

from chronological_source import market_features

from context_signals.source import market_inputs
from displacement_source import keyed
from location_admission import MARKET_REL, MARKET_ROOT, PC_REL, run_manifest, sources
from location_analysis import linked, opportunity_tape
from pattern_discovery.stats import BlockSummary
from post_entry_atlas import render
from post_entry_books import prior
from post_entry_lifecycle import SCENARIOS, cash_components, lifecycle, margin_components, recovery
from post_entry_source import REL, BASE, frozen, historical, pinned, save
from post_entry_summaries import buffer_summary, cases, cohorts, scenarios
from post_entry_warning import analyze, warnings
from practical_source import market_profile, rows
from run_mr013_market import artifact
from unconstrained_source import verified
from underlying_risk.source import fingerprints

CODE = ("post_entry_analysis.py","post_entry_lifecycle.py","post_entry_warning.py","post_entry_summaries.py",
        "post_entry_books.py","post_entry_atlas.py")


def exact_index(a,m,f):
    return {r["id"]:r for r in rows(a,m,f)}


def run():
    a,am,freeze = frozen()
    dates = am["dates"]
    m,mm,s,sm,_ = sources()
    if mm["dates"]!=dates or sm["dates"]!=dates or am["inputs"]["construction"]!=sm["outputs_sha256"]["construction.jsonl.gz"]:
        raise ValueError("MR025 market freeze source differs from exact construction")
    pc,pm = verified(historical(PC_REL+"/revaluation-receipt.json"),"revaluation")
    if pm["dates"]!=dates:
        raise ValueError("authentic PCV2 calendar differs")
    cells = keyed(rows(s,sm,"construction.jsonl.gz"),("day","entry","side"))
    windows = rows(pc,pm,"opportunity-windows.jsonl.gz")
    zones = rows(pc,pm,"robust-zones.jsonl.gz")
    selected,labels = linked(rows(pc,pm,"positions.jsonl.gz"),cells,windows,zones)
    opportunity_tape(rows(pc,pm,"opportunity-cells.jsonl.gz"),labels)
    mr20,mm20 = run_manifest(MARKET_ROOT,historical(MARKET_REL+"/joined-receipt.json"),"joined")
    stop_sources = {(x["id"],x["scenario"]):x for x in rows(mr20,mm20,"stop-buffer.jsonl.gz")}
    positions = exact_index(a,am,"positions.jsonl.gz")
    fixed = exact_index(a,am,"fixed-risk.jsonl.gz")
    geometry = exact_index(a,am,"dynamic-buffer.jsonl.gz")
    landmark = exact_index(a,am,"causal-landmarks.jsonl.gz")
    state = rows(a,am,"buffer-states.jsonl.gz")
    if any(g.keys()!=selected.keys() for g in (positions,fixed,geometry,landmark)):
        raise ValueError("MR025 position identity census differs")
    authorized,audit = market_inputs()
    if authorized!=dates or any(audit[d]["daily_sha256"]!=am["inputs"]["profiles"][d] for d in dates):
        raise ValueError("MR025 exact profile identity differs")
    grids = {d:market_profile(d,audit)[0] for d in dates}
    lr,ss,rr,ww,tt,cc = [],[],[],[],[],[]
    for id_,r in positions.items():
        p = r["position"]
        archive = selected[id_]
        if p!=archive["position"] or p["position_id"]!=id_:
            raise ValueError("MR025 joined geometry differs")
        grid,d = grids[p["day"]],r["day"]
        trace = geometry[id_]
        lifecycles,stops = lifecycle(p,archive,stop_sources,grid,trace["steps"])
        mark = fixed[id_]["paths"]
        label = labels[d,p["entry"],p["side"]]
        for q in lifecycles.values():
            q.update(last_spx_observed=trace["last_supported"],opportunity=label)
            lr.append(q)
        for q in stops:
            q["deadline_minutes"]=(r["deadline"]-q["stop"])/60 if r["deadline"] else None
            ss.append(q)
            rr.append({k:q[k] for k in ("id","day","entry","side","scenario","stop")} |
                      {"paths":recovery(p,q,mark,grid,r["deadline"])})
        f = r["entry_feature"]
        ww.extend(warnings(p,mark,landmark[id_]["marks"],lifecycles,grid,r["deadline"],f["segment"],bool(f["opening"])))
        a1,b1 = (lifecycles[k] for k in SCENARIOS)
        x,y = a1["outcome"],b1["outcome"]
        money = cash_components(x,y) if x["resolved"] and y["resolved"] else None
        identity = {k:r[k] for k in ("id","day","entry","side")}
        raw_a,raw_b = (stop_sources.get((id_,s),{}).get("raw_exit_debit") for s in SCENARIOS)
        if money and raw_a is not None and raw_b is not None:
            money["raw_exit_difference"]=(raw_a-raw_b)*100
            money["exit_adjustments_difference"]=money["exit_debit"]-money["raw_exit_difference"]
        if money:
            money["baseline_entry_adjustment"]=100*(p["raw_credit"]-x["credit"])
            money["conservative_entry_adjustment"]=100*(p["raw_credit"]-y["credit"])
        tt.append(identity | {"baseline":a1["status"],"conservative":b1["status"],"accounting":money,
              "baseline_pnl":x["pnl"],"conservative_pnl":y["pnl"],
              "stop_threshold_delta":2*(y["credit"]-x["credit"]),"distance":p["distance"],
              "raw_credit":p["raw_credit"],"credit_baseline":x["credit"],"credit_conservative":y["credit"],
              "risk15":(mark["15"] or {}).get("adverse"),"risk30":(mark["30"] or {}).get("adverse"),
              "risk60":(mark["60"] or {}).get("adverse"),"exit_baseline":a1["end"],"exit_conservative":b1["end"]})
        heads_a,heads_b = dict(a1["headroom"]),dict(b1["headroom"])
        for t in sorted(heads_a.keys() & heads_b.keys()):
            if any(g["end"] is not None and t>g["end"] for g in (a1,b1)):
                raise ValueError("common-mark valuation after archived lifecycle")
            cc.append(identity | {"at":t,"baseline_headroom":heads_a[t],"conservative_headroom":heads_b[t]}
                      | margin_components(x["credit"],y["credit"],heads_a[t],heads_b[t]))
    mr16, m16, _ = market_features()
    mr16_context = keyed(rows(mr16,m16,"causal-features.jsonl.gz"),("day","entry"))
    contexts = []
    for r in positions.values():
        f = r["entry_feature"]
        source = mr16_context[r["day"],r["entry"]]
        if source["spot"]!=f["spot"]:
            raise ValueError("causal historical context spot differs")
        contexts.append({k:r[k] for k in ("day","entry","side","id")} |
            {"opening_range":f["opening"],"location":f["location"],"vwap":f.get("vwap"),
             "VIX":f["vix_level"],"ADD":f.get("add_level"),"TICK":f.get("tick_level"),"Gamma":f.get("gamma"),
             "MR016_rsi":source["momentum"],"MR016_relative_volume":source["participation"]["relative"]})
    life_idx = {(r["id"],r["scenario"]):r for r in lr}
    stop_idx = {(r["id"],r["scenario"]):r for r in ss}
    recoveries = {(r["id"],r["scenario"]):r for r in rr}
    if len(lr)!=10390 or len(life_idx)!=10390 or len(tt)!=5195 or len(ww)!=51950:
        raise ValueError("MR025 lifecycle and landmark inventory differs")
    source_stops = {k for k,r in stop_sources.items() if r["reason"]=="stop_loss"}
    if source_stops!=stop_idx.keys() or len(ss)!=len(source_stops):
        raise ValueError("original stops did not reconcile exactly")
    blocks = BlockSummary(dates)
    economic,compete,stability = cohorts(lr,ss,positions,fixed,recoveries,ww,blocks)
    warning,matched = analyze(ww,blocks)
    transitions = scenarios(tt,cc,blocks)
    dynamics = buffer_summary(state,fixed)
    views,pairs,books,parents = prior(dates,pc,pm,positions,life_idx,fixed,stop_idx)
    sample = cases(positions,fixed,lr,ss,rr,cc,tt,ww)
    config_path = REL.split("/studies/")[0]+"/config/phase-01.json"
    inherited = json.loads(pinned(BASE,config_path))
    pricing = [x for x in inherited["scenarios"] if x["id"] in SCENARIOS]
    summary = {"inherited_pricing_scenarios":pricing,"market":json.loads(artifact(a,am,"market-summary.json")),"scenario_states":{s:dict(Counter(
        f"{r['side']}/{r['status']}" for r in lr if r["scenario"]==s)) for s in SCENARIOS},
        "jointly_resolved":sum(r["accounting"] is not None for r in tt),
        "opportunity":{"favorable_windows":dict(Counter(w["side"] for w in windows if w["status"]=="favorable")),
                       "stable_windows":dict(Counter(z["side"] for z in zones if z["stable"])),
                       "favorable_positions":dict(Counter(s for (d,t,s),l in labels.items() if l["favorable"]))},
        "primary_warnings":{k:v["primary"] for k,v in warning.items() if v.get("primary")},
        "chronological_mr024":pairs}
    meta = {"dates":dates,"market_commit":freeze,"market_hashes":am["outputs_sha256"],"code":fingerprints(CODE),
            "inputs":{"valuation":pm["outputs_sha256"],"stop_mark_archive":mm20["outputs_sha256"]["stop-buffer.jsonl.gz"],
                      "mr020_market":mm["outputs_sha256"],"mr016_entry_context":m16["outputs_sha256"]["causal-features.jsonl.gz"],
                      "prior":parents}}
    save("analysis",meta,{"results.json":summary,"lifecycle-summary.json":economic,"risk-sets-and-competing.json":compete,
                         "chronology.json":stability,"scenario-summary.json":transitions,"dynamic-summary.json":dynamics,
                         "warning-summary.json":warning,"frozen-books-summary.json":views,"cases.json":sample},
         {"lifecycles.jsonl.gz":lr,"stops-and-overshoot.jsonl.gz":ss,"post-stop-recovery.jsonl.gz":rr,
          "scenario-transitions.jsonl.gz":tt,"common-mark-margin.jsonl.gz":cc,
          "warning-observations.jsonl.gz":ww,"warning-compatible-pairs.jsonl.gz":matched,
          "frozen-book-identities.jsonl.gz":books,"entry-context.jsonl.gz":contexts},
         lambda root:render(root,dates,grids,positions,fixed,geometry,life_idx,recoveries,sample,warning=ww))


if __name__=="__main__":
    run()
