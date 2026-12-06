"""Exact lineage, inherited valuation and market-risk calculations for PCV2."""

from collections import defaultdict
from pathlib import Path

from chronological_source import SCENARIOS, market_outcomes
from context_signals.source import frozen_market
from displacement_features import exact
from displacement_source import keyed
from pattern_discovery.pricing_clock import delayed_marks, qualify
from phase1.data import clock
from phase1.pricing import Calculator
from practical_selection import pricing_settings
from practical_source import REPO, archived_books, calculator_identity, entry_inputs, market_profile, rows
from practical_valuation import POLICY, context, equal, horizon, horizons, lifecycle, valuations
from unconstrained_source import prior_payoff


def ratio(numerator,denominator):
    return numerator/denominator if denominator is not None and denominator>0 else None


def context_with_buffers(f,original,grid,p,close):
    result=context(f,original)
    trail=exact(grid,f["nominal"],30,f["entry"])
    if bool(trail)!=bool(f["spx"]["30"]):
        raise ValueError("MR016 range availability disagrees with 30-minute causal tape")
    bars=[r["candle"] for r in trail[1:]] if trail else []
    range30=max(r["high"] for r in bars)-min(r["low"] for r in bars) if bars else None
    result.update(range30=range30,expected_move=f["expected_move_points"],
                  remaining_expiry_minutes=(close-f["entry"])/60)
    if p:
        result.update(relative_buffer=ratio(p["distance"],range30),
                      expected_move_buffer=ratio(p["distance"],f["expected_move_points"]))
    return result


def same_geometry(new,old):
    fields=("day","entry","nominal","side","width","spot","short","long","distance","raw_credit",
            "baseline_credit","conservative_credit","conservative_eligible","pricing_clock","policy","pricer_version","vix")
    return all(new[k]==old[k] for k in fields)


def reused(p,parent,grid,cfg):
    original=parent["position"]
    if not same_geometry(p,original):
        raise ValueError("G01 geometry or pricing lineage differs")
    frames={}
    for scenario in SCENARIOS:
        v=parent["pricing"][scenario]
        if v["candidate_id"]!=original["position_id"]+"/"+scenario or v["credit"]!=p[scenario+"_credit"]:
            raise ValueError("G01 scenario identity differs")
        mark=v["exit_event"]
        holding=horizon(grid,p,mark["exit_second"],cfg["risk_distances"]) if mark else None
        if v["holding_market"] and (not holding or not equal(v["holding_market"]["adverse_points"],holding["adverse_points"])):
            raise ValueError("G01 holding path disagrees with historical market archive")
        frames[scenario]=v|{"candidate_id":p["position_id"]+"/"+scenario,"holding_market":holding,
                           "reused_candidate_id":v["candidate_id"]}
    return frames


def check_recalculation(p,expected,old_path,new_path,grid,close,phase,cfg,settings):
    if len(old_path)!=len(new_path) or any(not equal(a,b) for u,v in zip(old_path,new_path,strict=True)
                                           for a,b in zip(u,v,strict=True)):
        raise ValueError("sample G01 raw valuation mark mismatch")
    checked=[]
    for scenario in SCENARIOS:
        current=lifecycle(new_path,p,scenario,settings[scenario],phase,close,grid,cfg)
        previous=expected["pricing"][scenario]
        for k in current:
            if k not in ("candidate_id","holding_market","exit_event") and not equal(current[k],previous[k]):
                raise ValueError(f"G01 scenario lifecycle sample mismatch at {k}")
        a,b=current["exit_event"],previous["exit_event"]
        if bool(a)!=bool(b) or a and (a.keys()!=b.keys() or any(not equal(a[k],b[k]) for k in a)):
            raise ValueError("G01 sampled inherited exit mismatch")
        checked.append({"day":p["day"],"entry":p["entry"],"side":p["side"],"scenario":scenario,
                        "new":p["position_id"],"reused":expected["position"]["position_id"],
                        "raw_marks":len(new_path)})
    return checked


def sample_reused(census):
    sample=[]
    for side in ("PUT","CALL"):
        g=sorted((r for r in census if r["side"]==side and r["transition"]=="G01"),key=lambda r:(r["day"],r["entry"]))
        sample+=g[:8]
    if len(sample)!=16:
        raise ValueError("unchanged-position parity sample cannot be formed")
    return sample


def calculate(census,selection,cfg,phase,temp):
    dates,audit,features,entries,source,_,_=entry_inputs()
    root,parent,pm=prior_payoff()
    if (dates!=parent["dates"] or dates!=selection["dates"] or source["market_profiles"]!=
            selection["pcv1_lineage"]["original_input_hashes"]["market_profiles"]):
        raise ValueError("authenticated opened schedule or market inputs differ")
    parent_value={
        r["position"]["position_id"]:r for r in rows(root,parent,"revalued-positions.jsonl.gz")}
    if len(parent_value)!=5339:
        raise ValueError("parent valuation identities differ")
    samples=sample_reused(census)
    specimen_ids={r["pcv1"]["position_id"] for r in samples}
    archived_paths={r["position_id"]:r["marks"] for r in rows(root,parent,"model-valuation-paths.jsonl.gz")
                    if r["position_id"] in specimen_ids}
    if set(archived_paths)!=specimen_ids:
        raise ValueError("parent raw path sample is incomplete")
    old_cells=keyed([r for r in rows(root,parent,"practical-opportunity-cells.jsonl.gz") if r["width"]==10],
                    ("day","entry","side"))
    old_windows=[r for r in rows(root,parent,"practical-windows.jsonl.gz") if r["width"]==10]
    prior_fixed=keyed(rows(root,parent,"fixed-replay.jsonl.gz"),("day","book","configuration","scenario"))
    old_books,book_receipt=archived_books()
    if len(prior_fixed)!=2664 or len(old_books)!=2664 or old_books.keys()!=entries.keys():
        raise ValueError("old replay identity changed")
    for k,v in entries.items():
        if old_books[k]["admission"]!=v["admission"]:
            raise ValueError("MR017 original admission mismatch")
    fr,fm,fc=market_outcomes()
    forward=keyed(rows(fr,fm,"market-risk.jsonl.gz"),("day","entry","side"))
    cr,cm,cc=frozen_market()
    original=keyed([r|{"day":g["day"]} for g in rows(cr,cm,"market-days.jsonl.gz") for r in g["points"]],
                   ("day","entry"))
    if len(forward)!=7104 or original.keys()!=features.keys() or dates!=fm["dates"] or dates!=cm["dates"]:
        raise ValueError("frozen direction and context market keys differ")
    calculator=Calculator(REPO,Path(temp)/"classes")
    settings=pricing_settings(phase)
    opened=clock(phase["session_open"])
    delay=phase["indicator_capture_delay_seconds"]
    ident=calculator_identity(calculator)
    if ident!=parent["calculator"] or ident!=selection["pcv1_lineage"]["calculator"] or ident["git_version"]!=(
            "e3d817e652adf6fd55bff1ca8b357188e6ae7c1c"):
        raise ValueError("PCV2 pricer source, settings or runtime differ")
    checks=[]
    by_date=defaultdict(list)
    for r in samples:
        by_date[r["day"]].append(r)
    for day,items in sorted(by_date.items()):
        grid,info=market_profile(day,audit)
        close=clock(info["session_close_et"])
        marks,_=delayed_marks(grid,0,delay,POLICY.proxy(close,delay))
        paths=valuations(grid,marks,[r["position"] for r in items],calculator,opened,close)
        for r in items:
            p=r["position"]
            pid=r["pcv1"]["position_id"]
            checks.extend(check_recalculation(p,parent_value[pid],archived_paths[pid],paths[p["position_id"]],
                                              grid,close,phase,cfg,settings))
    if len(checks)!=32:
        raise ValueError("G01 dual-scenario sample did not reconcile")
    print("Passed 32 unchanged-strike scenario/path checks",flush=True)
    by_date.clear()
    for r in census:
        by_date[r["day"]].append(r)
    new_value={}
    new_paths=[]
    records=[]
    for index,day in enumerate(dates,1):
        grid,info=market_profile(day,audit)
        close=clock(info["session_close_et"])
        g=by_date[day]
        subset=[r["position"] for r in g if r["transition"] in ("G02","G03")]
        marks,_=delayed_marks(grid,0,delay,POLICY.proxy(close,delay))
        fresh=valuations(grid,marks,subset,calculator,opened,close)
        context_cache={}
        for r in g:
            at,side,p,prev=(r[k] for k in ("entry","side","position","pcv1"))
            if at not in context_cache:
                context_cache[at]=context_with_buffers(features[day,at],original[day,at],grid,None,close)
            contextual=context_cache[at].copy()
            if p:
                contextual.update(relative_buffer=ratio(p["distance"],contextual["range30"]),
                                  expected_move_buffer=ratio(p["distance"],contextual["expected_move"]))
            item=r|{"context":contextual,"result":None}
            old_row=old_cells[day,at,side]
            if bool(prev)!=bool(old_row["position_id"]) or prev and prev["position_id"]!=old_row["position_id"]:
                raise ValueError("parent opportunity cell and quote IDs differ")
            item["previous_result"]=parent_value[prev["position_id"]] if prev else None
            if p:
                pid=p["position_id"]
                src=prev["position_id"] if prev and r["transition"]=="G01" else None
                if src:
                    pricing=reused(p,parent_value[src],grid,cfg)
                else:
                    path=fresh[pid]
                    pricing={s:lifecycle(path,p,s,settings[s],phase,close,grid,cfg) for s in SCENARIOS}
                    new_paths.append({"position_id":pid,"marks":path})
                item["result"]={"position":p,"pricing":pricing,"risk":horizons(grid,p,forward[day,at,side],cfg),
                                "class":qualify(pricing["baseline"]["status"],pricing["conservative"]["status"]),
                                "value_source_position":src}
                new_value[pid]=item["result"]
            records.append(item)
        if index%40==0:
            print(f"Linked and evaluated {index} of {len(dates)} sessions",flush=True)
    provenance={"MR019_payoff":pm["manifest_sha256"],"MR017_payoff":book_receipt["manifest_sha256"],
                "MR016_paths":fm["outputs_sha256"]["market-risk.jsonl.gz"],"MR016_freeze":fc,
                "MR010":cm["outputs_sha256"]["market-days.jsonl.gz"],"MR010_freeze":cc,
                "entry_inputs":source,"calculator":ident}
    return records,new_value,new_paths,checks,old_cells,old_windows,prior_fixed,old_books,parent_value,dates,audit,features,provenance
