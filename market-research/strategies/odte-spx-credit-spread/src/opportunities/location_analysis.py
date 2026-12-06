"""MR021 post-freeze archived chronological outcome analysis."""
from collections import Counter, defaultdict
from math import fsum

from context_signals.source import market_inputs
from displacement_market import dist
from displacement_source import keyed
from location_admission import (CANDIDATE, MARKET_REL, MARKET_ROOT, PC_REL, SIDES, committed, frozen, publish,
                                run_manifest, sources, validate_census)
from location_diagnostics import atlas, cases, extrema, opportunity_analysis
from location_metrics import (book_row, correct_family, diff, frequency, paired, paired_prices, path_summary, performance,
                              share, summarize_pair, verdict)
from pattern_discovery.stats import BlockSummary, chronology
from practical_source import market_profile, rows
from unconstrained_source import verified


def linked(archive, cells, windows, zones):
    selected = {
        r["position"]["position_id"]:r for r in archive}
    wanted = {r["position"]["position_id"]:r["position"] for r in cells.values() if r["position"]}
    if len(archive)!=5195 or set(selected)!=set(wanted) or any(p!=selected[k]["position"] for k,p in wanted.items()):
        raise ValueError("PCV2 exact position reconciliation failed")
    favorable = {}
    for w in windows:
        if w["status"]!="favorable":
            continue
        for t in w["members"]:
            key = (w["day"],t,w["side"])
            if key in favorable or not cells[key]["position"]:
                raise ValueError("invalid favorable position membership")
            favorable[key] = w["window_id"]
    robust = {i:z for z in zones for i in z["members"]}
    expected = {"PUT":(128,1617,433,278,86),"CALL":(129,1184,515,265,48)}
    for side,want in expected.items():
        ws = [w for w in windows if w["side"]==side and w["status"]=="favorable"]
        got = (len({w["day"] for w in ws}),sum(w["marks"] for w in ws),len(ws),sum(w["marks"]>1 for w in ws),
               sum(z["stable"] for z in zones if z["side"]==side))
        if got!=want:
            raise ValueError(f"PCV2 opportunity census differs for {side}: {got}")
    labels = {}
    for key,c in cells.items():
        p = c["position"]
        if not p:
            continue
        i = p["position_id"]
        z = robust.get(i)
        labels[key] = {"position_id":i,"favorable":key in favorable,"window_id":favorable.get(key),"robust":z is not None,
                       "stable":z["stable"] if z else False,"zone_id":z["zone_id"] if z else None}
    return selected,labels


def opportunity_tape(archive_cells, labels):
    for row in archive_cells:
        key = row["day"],row["entry"],row["side"]
        if row["position_id"] != (labels[key]["position_id"] if key in labels else None):
            raise ValueError("opportunity cell and selection identity differ")


def census(decisions, episodes, templates, schedule):
    e = [r for r in decisions if r["role"]=="E"]
    summary = {}
    for s in SIDES:
        g = [r for r in e if r["side"]==s]
        ep = [r for r in episodes if r["side"]==s]
        tt = [r for r in templates if r["side"]==s]
        first = [r["first_support"] for r in schedule if r["role"]=="E" and r["side"]==s]
        summary[s] = {"known":sum(r["qualifies"] is not None for r in g),"true":sum(r["qualifies"] is True for r in g),
                      "true_feasible":sum(r["qualifies"] is True and r["position_id"] is not None for r in g),
                      "true_eligible":sum(r["qualifies"] is True and r["eligible"] for r in g),
                      "episodes":len(ep),"origin":dict(Counter(r["origin"] for r in ep)),
                      "admitted_episodes":sum(r["admitted"] is not None for r in ep),
                      "after_infeasible":sum(r.get("earlier_infeasible",0)>0 for r in ep),
                      "first_support_true":sum(bool(r and r["qualifies"] is True) for r in first),
                      "exclusions":dict(Counter(str(r["entry"]) for r in g if r["range_only_excluded"])),
                      "excluded_pc_v2_feasible":sum(r["range_only_excluded"] and r["position_id"] is not None for r in g),
                      "excluded_true_feasible":sum(r["range_only_excluded"] and r["qualifies"] is True and r["position_id"] is not None for r in g),
                      "causal_start_clock":dict(Counter(str(r["entry"]) for r in first if r)),
                      "first_support_inside_dates":[r["day"] for r in first if r and r["qualifies"] is True],
                      "template_no_admission":sum(r["status"]=="known_no_admission" and r["role"]=="B" and r["side"]==s
                                                  for r in schedule),
                      "template_support":dict(Counter(r["status"] for r in tt)),"template_donor_reuse":dict(
                          Counter(r["donor"]["day"] for r in tt if r["donor"])),
                      "template_concentration":dict(Counter(f'{r["donor"]["segment"]}/{r["donor"]["category"]}'
                                                          for r in tt if r["donor"])),
                      "reasons":dict(Counter(r["decision"] for r in g))}
    return summary


def stratified(books, history):
    result = []
    for (book,s),daily in books.items():
        groups = defaultdict(list)
        for r in daily:
            day = r["day"]
            for kind,label in (("period",chronology(day)),("month",day[:7]),("opening","complete" if history[day] else "incomplete")):
                groups[kind,label].append(r)
            if r["position"]:
                for kind,label in (("clock",str(r["feature"]["segment"])),("core","core" if r["feature"]["core"] else "late"),
                                   ("new_extreme",str(r["extreme"]["latest_bar_new_extreme"])),("taxonomy",r["taxonomy"])):
                    groups[kind,label].append(r)
                for k in ("updates15","updates30"):
                    groups[k,"zero" if r["extreme"][k]==0 else "one" if r["extreme"][k]==1 else "multiple"].append(r)
                groups["first_support_inside",str(r["first_support"]["qualifies"] is True)].append(r)
        for (kind,label),sample in sorted(groups.items()):
            result.append({"book":book,"scenario":s,"stratum":kind,"label":label,"payoff":performance(sample),
                           "risk15":path_summary([r["risk"].get("15") for r in sample])})
    return result


def scenario_summary(books):
    report,stream = {},[]
    for (book,s),daily in books.items():
        if s!="baseline":
            continue
        by = []
        for a,b in zip(daily,books[book,"conservative"],strict=True):
            if not a["position"]:
                continue
            if a["position"]!=b["position"]:
                raise ValueError("pricing scenario changed admission")
            x,y = a["outcome"],b["outcome"]
            delta = {k:diff(y[k],x[k]) for k in ("credit","planned_stop","planned_target","hold","net_credit_ratio","net_risk_ratio")}
            v = {"book":book,"day":a["day"],"position_id":a["position"]["position_id"],
                 "baseline_state":a["state"],"conservative_state":b["state"],"baseline_exit":x["exit_reason"],
                 "conservative_exit":y["exit_reason"],"payoff_delta":diff(b["pnl"],a["pnl"]),
                 "stop_delta":int(y["exit_reason"]=="stop_loss")-int(x["exit_reason"]=="stop_loss") if x["resolved"] and y["resolved"] else None}
            by.append(v|delta)
        report[book] = {"common":len(by),"transitions":dict(Counter(
            f'{r["baseline_exit"] or r["baseline_state"]} -> {r["conservative_exit"] or r["conservative_state"]}' for r in by)),
            **{k:dist([r[k] for r in by]) for k in
               ("credit","planned_stop","planned_target","hold","net_credit_ratio","net_risk_ratio","payoff_delta","stop_delta")}}
        stream.extend(by)
    return report,stream


def study(books, templates, dates, opening):
    result,paired_rows = {},[]
    blocks = BlockSummary(dates)
    keys = []
    for s in SIDES:
        e = CANDIDATE[s]
        for role in ("A","B"):
            control = s[0]+"-"+role
            keys.append((s,role))
            active = {d for d in dates if role=="A" or templates[d,s]["status"]=="supported"}
            reports = {}
            price = None
            for scenario in ("baseline","conservative"):
                x,y = ([r for r in books[b,scenario] if r["day"] in active] for b in (e,control))
                pp = [paired(a,b)|{"candidate":e,"control":role,"scenario":scenario,
                      "entry":a["admission"]["entry"] if a["admission"] else None,"book":e} for a,b in zip(x,y,strict=True)]
                paired_rows.extend(pp)
                reports[scenario] = summarize_pair(pp,blocks)
                report = reports[scenario]
                report["by_opening"] = {}
                for status,flag in (("complete",True),("incomplete",False)):
                    pg = [r for r in pp if opening[r["day"]]==flag]
                    report["by_opening"][status] = {
                        "days":len(pg),"known_daily":share(fsum(r["known_component"] for r in pg),len(pg)),
                        "payoff":summarize_pair(pg,blocks)["complete_case"]}
                if scenario=="baseline":
                    price = paired_prices(x,y,blocks,tail_ci=True)
                    price["opening"] = {}
                    for tag,flag in (("complete",True),("incomplete",False)):
                        a,b = ([r for r in seq if opening[r["day"]]==flag] for seq in (x,y))
                        price["opening"][tag]=paired_prices(a,b,blocks)["all"]["15"]
                    report["frequency"] = frequency(x,y)
            result[s,role] = reports | {"risk":price}
    correct_family([result[k]["baseline"]["complete_case"] for k in keys])
    correct_family([result[k]["risk"]["all"]["15"]["mean_delta"] for k in keys])
    gates = {}
    for s in SIDES:
        g=books[CANDIDATE[s],"baseline"]
        ps=[performance([r for r in g if chronology(r["day"])==p]) for p in sorted({chronology(d) for d in dates})]
        gates[s]=verdict(performance(g),ps,{ctrl:{"payoff":result[s,ctrl]["baseline"],"risk":result[s,ctrl]["risk"]["all"]["15"],
                                                "conservative":result[s,ctrl]["conservative"]} for ctrl in ("A","B")})
    return {s:{ctrl:result[s,ctrl] for ctrl in ("A","B")} for s in SIDES},gates,paired_rows


def run():
    # The immutable outcome-blind receipt is checked before any future-dependent file is opened.
    a, am, freeze = frozen()
    m, mm, s, sm, _ = sources()
    dates = am["dates"]
    if am["inputs"] != {n:rec["outputs_sha256"][n] for n,rec in
                       (("causal.jsonl.gz",mm),("construction.jsonl.gz",sm))}:
        raise ValueError("admission inputs differ from authenticated archive")
    features = rows(m,mm,"causal.jsonl.gz")
    cells = keyed(rows(s,sm,"construction.jsonl.gz"),("day","entry","side"))
    ft,counts = validate_census(dates,features,cells)
    risk = keyed(rows(m,mm,"risk.jsonl.gz"),("day","entry","side"))
    if set(risk)!=set(cells):
        raise ValueError("MR020 risk and construction identities differ")
    p,pm = verified(committed(PC_REL+"/revaluation-receipt.json"),"revaluation")
    if pm["dates"]!=dates:
        raise ValueError("archived PCV2 payoff calendar differs")
    windows = rows(p,pm,"opportunity-windows.jsonl.gz")
    zones = rows(p,pm,"robust-zones.jsonl.gz")
    positions,labels = linked(rows(p,pm,"positions.jsonl.gz"),cells,windows,zones)
    opportunity_tape(rows(p,pm,"opportunity-cells.jsonl.gz"),labels)
    h,hm = run_manifest(MARKET_ROOT,committed(MARKET_REL+"/joined-receipt.json"),"joined")
    stop_archive = {(r["id"],r["scenario"]):r for r in rows(h,hm,"stop-buffer.jsonl.gz")}
    authorized,audit = market_inputs()
    if authorized!=dates:
        raise ValueError("market profile scope differs")
    fday = defaultdict(list)
    for f in features:
        fday[f["day"]].append(f)
    history = {d:bool(fday[d][0]["opening"]) for d in dates}
    market = {d:market_profile(d,audit)[0] for d in dates}
    extremes = {}
    for d in dates:
        extremes.update(extrema(market[d],fday[d],SIDES))
    schedules = rows(a,am,"schedule.jsonl.gz")
    decisions = rows(a,am,"decisions.jsonl.gz")
    episodes = rows(a,am,"episodes.jsonl.gz")
    templates = rows(a,am,"templates.jsonl.gz")
    template = keyed(templates,("day","side"))
    stream, stops = [], []
    books = defaultdict(list)
    for row in schedules:
        admission = row["admission"]
        for scenario in ("baseline","conservative"):
            if admission:
                key = (row["day"],admission["entry"],row["side"])
                result = positions[admission["position_id"]]
                position = result["position"]
                frame = result["pricing"][scenario]
                if position!=cells[key]["position"] or (scenario=="conservative" and
                   (frame["assessment_status"]!="entry_ineligible")!=position["conservative_eligible"]):
                    raise ValueError("admitted lifecycle differs from frozen construction")
                record = book_row(row,scenario,position,frame,ft[key[:2]],risk[key],labels[key],extremes[key])
                if frame["exit_reason"] in ("stop_loss","profit_target"):
                    mark=stop_archive[position["position_id"],scenario]
                    if mark["reason"]!=frame["exit_reason"] or mark["exit"]!=frame["exit_event"]["exit_second"]:
                        raise ValueError("MR020 authenticated stop-buffer mark differs")
                    stops.append(mark|{"book":row["book"],"planned_gross_stop":frame["planned_stop"],
                                      "gross":frame["gross"],"net":frame["pnl"]})
            else:
                record = book_row(row,scenario)
            stream.append(record)
            books[row["book"],scenario].append(record)
    if len(stream)!=1776 or len(books)!=12 or any([r["day"] for r in g]!=dates for g in books.values()):
        raise ValueError("completed schedule size or identity differs")
    baseline = {b:g for (b,k),g in books.items() if k=="baseline"}
    opp,opp_rows,later = opportunity_analysis(baseline,decisions,template,windows,zones,ft,positions,risk,labels)
    pairs,gates,daily_pairs = study(books,template,dates,history)
    scenarios,scenario_rows = scenario_summary(books)
    represent = cases(baseline,daily_pairs,later,episodes,{(r["book"],r["day"]):r for r in stream if r["scenario"]=="conservative"})
    perf = {b:{k:performance(g if b[2]!="B" else [r for r in g if template[r["day"],r["side"]]["status"]=="supported"])
               | {"full_148":performance(g),"all_path":{h:path_summary([r["risk"].get(h) for r in g])
                                                         for h in ("5","10","15","30","60","90","120","deadline")}}
               for (b0,k),g in books.items() if b0==b} for b in sorted(baseline)}
    summary = {"source":{"sessions":len(dates),"market":len(ft),"construction":len(cells),"selected":counts,
                         "opening_complete":sum(history.values()),"logical_days":len(schedules),"scenario_days":len(stream)},
               "admission":census(decisions,episodes,templates,schedules),"books":perf,"comparisons":pairs,"gates":gates,
               "opportunities":opp,"scenarios":scenarios,
               "early":{b:{"dates":len(g),"cap_only":sum(r["cap_only"] for r in g),"same_episode":sum(r["same_episode"] for r in g),
                           "new_episode":sum(r["new_episode"] for r in g),"previous_state":dict(Counter(r["prior_lifecycle"] for r in g)),
                           "elapsed":dist([r["minutes"] for r in g])} for b in CANDIDATE.values()
                        for g in [[r for r in later if r["book"]==b]]}}
    required = {"market_risk":mm["outputs_sha256"]["risk.jsonl.gz"],
                "pcv2":{n:pm["outputs_sha256"][n] for n in ("positions.jsonl.gz","opportunity-cells.jsonl.gz",
                                                           "opportunity-windows.jsonl.gz","robust-zones.jsonl.gz")},
                "stops":hm["outputs_sha256"]["stop-buffer.jsonl.gz"],"profiles":{d:audit[d]["daily_sha256"] for d in dates}}
    return publish("analysis",{"admission_commit":freeze,"admission_hashes":am["outputs_sha256"],"inputs":required},
        {"results.json":summary,"strata.json":stratified(books,history),"cases.json":represent},
        {"books.jsonl.gz":stream,"paired-days.jsonl.gz":daily_pairs,"opportunities.jsonl.gz":opp_rows,
         "later-opportunities.jsonl.gz":later,"scenario-transitions.jsonl.gz":scenario_rows,"stop-buffer.jsonl.gz":stops,
         "extremes.jsonl.gz":[{"day":d,"entry":t,"side":s,**q} for (d,t,s),q in sorted(extremes.items())]},
         lambda root:atlas(root, dates, market, fday, decisions, stream, templates, opp_rows, risk, cells, zones, represent))


if __name__ == "__main__":
    run()
