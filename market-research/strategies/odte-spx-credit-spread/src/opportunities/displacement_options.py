"""Link only previously archived MR015 and Policy D outcomes after the market freeze."""

from collections import Counter, defaultdict
from itertools import product
from statistics import mean
import json

from daily_structure_labels import archive_day, qualify, SIDES, SPREADS, BOTH
from displacement_features import SIGN
from displacement_market import bin_displacement, closest, dist, flags, risk_value, x
from displacement_source import (DICT, FEATURE_RECEIPT, MARKET_FINDINGS, MARKET_RECEIPT, frozen, keyed, new_run,
                                 parents)
from market_context.analysis import POLICY
from morning.audit import SHARED_RESEARCH, opened_file
from pattern_discovery.sources import decode_gzip
from pattern_discovery.stats import BlockSummary, chronology
from phase1.data import clock
from post_open.source import RUN_ID, read_bytes
from realistic_exit.source import OUTPUT as POLICY_ROOT
from run_mr009 import MANIFEST_HASHES, POLICY_RUN
from run_mr013_market import artifact, digest
from underlying_risk.source import fingerprints, git_blob

MR015 = "MR015-daily-opportunity-structure-discovery"
REFERENCE = "8ba74f7bbfc86da6c9462c73924e55be615b8777"
ARCHIVE_TAPES = ("candidate-labels.jsonl.gz","windows.jsonl.gz","original-policy-d-zones.jsonl.gz",
                 "representatives.jsonl.gz","daily-profiles.jsonl.gz")
CASE_METRICS = ("pnl","mae","entry_credit_points","holding_minutes","profitable","favorable","stop","target","losing")
COMBINATIONS = ("deceleration", "weakening", "participation", "deceleration+weakening",
                "deceleration+participation", "weakening+participation")


def archive(features, dates):
    parent_path = f"market-research/strategies/odte-spx-credit-spread/studies/{MR015}/discovery-receipt.json"
    receipt = json.loads(git_blob(REFERENCE,parent_path))
    if not RUN_ID.fullmatch(receipt["run_id"]):
        raise ValueError("invalid MR015 discovery run ID")
    parent = SHARED_RESEARCH/MR015/"runs"/receipt["run_id"]
    raw = read_bytes(parent/"manifest.json")
    manifest = json.loads(raw)
    if (digest(raw) != receipt["manifest_sha256"] or manifest["dates"] != dates or manifest["status"] != "completed"
            or manifest["outputs_sha256"] != receipt["outputs_sha256"]):
        raise ValueError("MR015 outcome receipt differs")
    archived = {name:decode_gzip(artifact(parent,manifest,name)) for name in ARCHIVE_TAPES}
    for name in ("atlas/index.html",):
        artifact(parent,manifest,name)
    cells, windows, zones, representatives, profiles = (archived[n] for n in ARCHIVE_TAPES)
    ids = keyed(cells,("candidate_id",))
    wh = keyed(windows,("window_id",))
    zh = keyed(zones,("zone_id",))
    table = keyed(cells,("day","entry","side","spread"))
    if not len(table) == 21312 or set(table) != {(*k,s,w) for k in features for s,w in product(SIDES,SPREADS)}:
        raise ValueError("MR015 candidate universe differs")
    if [r["session_date"] for r in profiles] != dates or sum(r["candidate_cells"] for r in profiles) != 21312:
        raise ValueError("MR015 daily population differs")
    for c in cells:
        f = features[c["day"],c["entry"]]
        w = wh[c["window_id"],]
        if c["policy"] != POLICY or c["pricing_clock"] != "0" or c["spot"] != f["spot"] or c["nominal"] != f["nominal"]:
            raise ValueError("candidate and causal tape disagree")
        if (c["candidate_id"] not in w["members"] or w["status"] != c["outcomes"]["baseline"]["status"]
                or (w["day"],w["side"],w["spread"]) != (c["day"],c["side"],c["spread"])):
            raise ValueError("changed MR015 window identity")
        if c["original_zone"]:
            zone = zh[c["original_zone"],]
            if c["candidate_id"] not in zone["candidate_ids"] or zone["stable"] != bool(c["outcomes"]["stable_robust"]):
                raise ValueError("changed inherited stable/isolated identity")
    if sum(len(w["members"]) for w in windows) != len(table) or any(
            r["candidate_id"] is not None and (r["candidate_id"],) not in ids for r in representatives):
        raise ValueError("incomplete outcome membership")
    original = POLICY_ROOT/"runs"/POLICY_RUN
    replay_bytes = read_bytes(original/"replay-manifest.json")
    replay = json.loads(replay_bytes)
    if (digest(replay_bytes) != MANIFEST_HASHES["mr006_s01"] or replay["study"] != "MR006-S01"
            or replay["status"] != "completed" or replay["opened_dates"] != dates or sorted(replay["dates"]) != dates):
        raise ValueError("original Policy D frozen manifest differs")
    by_day = defaultdict(list)
    for f in features.values():
        by_day[f["day"]].append(f)
    zone_ids = set()
    for day in dates:
        blob = read_bytes(opened_file(original,"replay-days",day,".jsonl.gz"))
        if digest(blob) != replay["dates"][day]["sha256"]:
            raise ValueError(f"original Policy D date differs: {day}")
        raw_day, = decode_gzip(blob)
        fresh, old_zones = archive_day(day,by_day[day],raw_day)
        for row in fresh:
            old = ids[row["candidate_id"],]
            if row != {k:v for k,v in old.items() if k != "window_id"}:
                raise ValueError(f"archived option mismatch {row['candidate_id']}")
        for zone in old_zones:
            if zone != zh[zone["zone_id"],]:
                raise ValueError("changed archived zone")
            zone_ids.add(zone["zone_id"])
    if zone_ids != {z["zone_id"] for z in zones}:
        raise ValueError("zone population mismatch")
    provenance = {"mr015_run":parent.name,"mr015_discovery_manifest":digest(raw),
                  "mr015_tapes":{name:manifest["outputs_sha256"][name] for name in ARCHIVE_TAPES},
                  "mr006_s01_manifest":digest(replay_bytes),"mr006_s01_run":POLICY_RUN,
                  "mr006_s01_dates":{d:replay["dates"][d]["sha256"] for d in dates}}
    return table, windows, zones, representatives, profiles, provenance


def enrich(cells, features, paths):
    for key, r in cells.items():
        f = features[key[:2]]
        p = risk_value(paths,f,r["side"])
        sign = SIGN[r["side"]]
        credit_dist = sign * (r["short"] - f["spot"]) if None not in (f["spot"],r["short"]) else None
        yield r | {"adverse_displacement_30":x(f,r["side"]),"features":flags(f,r["side"]),
                   "price_state":f["directions"][r["side"]]["state"],"segment":f["segment"],"core":f["core"],
                   "vix":f["context"]["indicators"]["vix"]["level"],"complete_or":bool(f["context"]["opening"]),
                   "minutes_to_deadline":(clock("15:00")-r["entry"])/60,
                   "short_distance_points":credit_dist,"observed_30_adverse_bp":p["adverse_bp"] if p else None,
                   "observed_30_terminal_adverse_bp":p["terminal_adverse_bp"] if p else None,
                   "short_penetration_by_horizon":{h:(SIGN[r["side"]]*(b["high" if SIGN[r["side"]]>0 else "low"]-r["short"])>0)
                                                 if r["short"] is not None else None
                                                 for h,b in paths[key[:3]]["paths"].items()}}


def scalar(r, scenario, key):
    if key in ("robust","stable_robust"):
        return r["outcomes"][key]
    if key in CASE_METRICS:
        return r["outcomes"][scenario][key]
    if key == "short_penetration_30":
        value = r["short_penetration_by_horizon"].get("30")
        return int(value) if value is not None else None
    return r[key]


def weighting(rows, scenario, key):
    groups, windows = defaultdict(list), defaultdict(list)
    for row in rows:
        v = scalar(row,scenario,key)
        if v is not None:
            groups[row["day"]].append(v)
            windows[row["window_id"]].append(v)
    if not groups:
        return {"n":0, "dates":0, "mark_weighted":None,"equal_date":None,"window_weighted":None}
    values = [x for rs in groups.values() for x in rs]
    by_date = {d:mean(v) for d,v in groups.items()}
    mark, date = mean(values), mean(by_date.values())
    daily_total = sum(by_date.values())
    leave = [(daily_total-v)/(len(by_date)-1) for v in by_date.values()] if len(by_date)>1 else []
    ranked = sorted((sum(v),d) for d,v in groups.items())
    return {"n":len(values),"dates":len(by_date),"mark_weighted":mark,"equal_date":date,
            "window_weighted":mean(mean(v) for v in windows.values()),"weighting_sign_reversal":mark*date<0,
            "date_summary":dist(list(by_date.values())),
            "leave_one_date_out":[min(leave),max(leave)] if leave else None,
            "largest_positive_date":ranked[-1] if ranked[-1][0]>0 else None,
            "largest_negative_date":ranked[0] if ranked[0][0]<0 else None,
            "top_positive_date_sums":{str(n):sum(v for v,_ in ranked[-n:] if v>0) for n in (1,3,5)},
            "top_negative_date_sums":{str(n):sum(v for v,_ in ranked[:n] if v<0) for n in (1,3,5)},
            "chronology":{p:{"dates":len(v),"mean":mean(v)} for p in dict.fromkeys(chronology(d) for d in by_date)
                          for v in [[v for d,v in by_date.items() if chronology(d)==p]]}}


def cohort_metrics(rows, compact=False):
    output = {}
    primary = ("favorable","profitable","pnl","robust","stable_robust","mae","entry_credit_points","holding_minutes",
               "short_distance_points","observed_30_adverse_bp","vix","stop","target")
    measures = CASE_METRICS+("robust","stable_robust","short_distance_points","observed_30_adverse_bp",
                             "observed_30_terminal_adverse_bp","short_penetration_30","vix","minutes_to_deadline")
    for scenario in BOTH:
        assessed = [r for r in rows if r["outcomes"][scenario]["assessable"]]
        pair = [r for r in rows if r["outcomes"]["paired"]]
        names = primary if compact else measures
        output[scenario] = {"assessed":len(assessed),"paired_assessed":len(pair),
                            "unresolved":sum(not r["outcomes"][scenario]["valid_exit"] for r in rows),
                            "dates_favorable":len({r["day"] for r in assessed if r["outcomes"][scenario]["favorable"]}),
                            "favorable_windows":len({r["window_id"] for r in assessed if r["outcomes"][scenario]["favorable"]}),
                            "exit_reasons":dict(Counter(r["outcomes"][scenario]["reason"] or "missing" for r in rows)),
                            "weights":{name:weighting(rows,scenario,name) for name in names},
                            "paired_weights":{k:weighting(pair,scenario,k) for k in ("pnl","favorable")}}
        if not compact:
            output[scenario]["distributions"]={k:dist([scalar(r,scenario,k) for r in rows]) for k in measures}
            output[scenario]["distributions"]["loss_only"]=dist([v for r in rows if (v:=scalar(r,scenario,"pnl"))
                                                                   is not None and v<0])
    return {"cells":len(rows),"dates":len({r["day"] for r in rows}),**output}


def contrast(pairs, scenario, metric, blocks):
    groups=defaultdict(list)
    refs=Counter()
    for a,b in pairs:
        v,w=scalar(a,scenario,metric),scalar(b,scenario,metric)
        if None not in (v,w):
            groups[a["day"]].append(v-w)
            refs[b["candidate_id"]]+=1
    effects=[v for vs in groups.values() for v in vs]
    result=blocks.evaluate(groups)
    return result | {"pairs":len(effects),"ref_count":len(refs),"ref_max_reuse":max(refs.values(),default=0),
                    "candidate_weighted":mean(effects) if effects else None,
                    "fraction_dates_positive":mean(mean(v)>0 for v in groups.values()) if groups else None,
                    "direction_reversal":bool(effects and mean(effects)*result["mean"]<0)}


def segment_contrast(cells, scenario, metric, blocks):
    data=defaultdict(lambda:([],[]))
    for r in cells:
        v=scalar(r,scenario,metric)
        disp=r["adverse_displacement_30"]
        if v is not None and disp is not None and disp>=0:
            data[r["day"],r["segment"]][disp<10].append(v)
    groups=defaultdict(list)
    for (day,_),(a,b) in data.items():
        if a and b:
            groups[day].append(mean(a)-mean(b))
    return blocks.evaluate(groups) | {"supported_strata":sum(map(len,groups.values()))}


def window_linkage(windows, reps, lookup):
    for w in windows:
        first = lookup[w["members"][0],]
        rep = lookup[w["representative"],]
        yield {"window":w,"first_features":{k:first[k] for k in ("adverse_displacement_30","features","price_state")},
               "representative_features":{k:rep[k] for k in ("adverse_displacement_30","features","price_state")}}
    for r in reps:
        if r["candidate_id"] is None:
            continue
        c=lookup[r["candidate_id"],]
        yield {"representative":r,"features":c["features"],"adverse_displacement_30":c["adverse_displacement_30"],
               "price_state":c["price_state"]}


def option_groups(rows, w_lookup, blocks):
    for side,spread in product(SIDES,SPREADS):
        group=[r for r in rows if (r["side"],r["spread"])==(side,spread)]
        categories=defaultdict(list)
        for r in group:
            key=r["candidate_id"]
            window=w_lookup[r["window_id"],]
            d=r["adverse_displacement_30"]
            d_bin=bin_displacement(d)
            labels=["all","state:"+r["price_state"],"disp:"+d_bin,"time:"+str(r["segment"])]
            labels.append("complete_or" if r["complete_or"] else "incomplete_or")
            labels.append("core" if r["core"] else "late_morning")
            if r["entry"] < clock("10:15"):
                labels.append("early_10_15")
            if window["members"][0]==key and window["status"]!="unassessable":
                labels+=["window_start","window_start:"+window["status"]]
            if window["multi_mark"] and window["representative"]==key:
                labels.append("multi_representative")
            for name in ("stable_robust","isolated_robust","baseline_only","favorable","unfavorable",
                         "profitable","losing","stop","unassessable"):
                if qualify(r,name):
                    labels.append(name)
            for name in (*COMBINATIONS,"H05","divergence","extension","raw_decline"):
                state=exposure_name(r,name)
                if state is not None:
                    labels.append(name+":"+str(state))
                    labels.append(name+":common_base")
            for label in labels:
                categories[label].append(r)
        for name,cells in categories.items():
            out={"cohort":name,"side":side,"spread":spread,"metrics":cohort_metrics(cells,compact=name!="all")}
            if name in ("all","window_start","window_start:favorable","window_start:unfavorable","multi_representative",
                        "stable_robust","baseline_only","early_10_15"):
                gt=[r for r in cells if r["adverse_displacement_30"] is not None and r["adverse_displacement_30"]>=10]
                ref=[r for r in cells if r["adverse_displacement_30"] is not None and 0<=r["adverse_displacement_30"]<10]
                out["displacement"]={"exposed":cohort_metrics(gt,True),"reference":cohort_metrics(ref,True),
                     "baseline_same_date_time":{k:segment_contrast(cells,"baseline",k,blocks)
                                                for k in ("pnl","favorable","observed_30_adverse_bp")}}
            yield out


def exposure_name(r,name):
    d = r["adverse_displacement_30"]
    values=[r["features"][k] for k in name.split("+")]
    return all(values) if d is not None and d>=10 and None not in values else None


def mechanism(cells, links, blocks):
    all_pairs, adjusted = [], defaultdict(list)
    for l in links:
        if l["hypothesis"]!="H01" or l["layer"]!="C":
            continue
        for spread in SPREADS:
            key=l["day"],l["entry"],l["side"],spread
            all_pairs.append((cells[key],cells[key[0],l["reference"],key[2],key[3]]))
    by_context=defaultdict(list)
    exposures=[]
    for r in cells.values():
        d=r["adverse_displacement_30"]
        if d is None or d<0:
            continue
        if d>=10:
            exposures.append(r)
        else:
            by_context[r["day"],r["segment"],r["side"],r["spread"]].append(r)

    def coords(r, scenario):
        return {"time":r["entry"],"distance":r["short_distance_points"],"vix":r["vix"],
                "credit":r["outcomes"][scenario]["entry_credit_points"]}

    for scenario,r in product(BOTH,exposures):
        g=by_context[r["day"],r["segment"],r["side"],r["spread"]]
        lookup={q["entry"]:q for q in g}
        for tag, limits in (("same_clock",[("time",1800)]),
                            ("clock_distance",[("time",1800),("distance",2.5)]),
                            ("clock_distance_credit_vix",[("time",1800),("distance",2.5),("credit",.25),("vix",2)])):
            hit=closest(coords(r,scenario),[(q["entry"],coords(q,scenario)) for q in g],limits)
            if hit:
                adjusted[scenario,tag].append((r,lookup[hit[1]]))
    measures=("favorable","pnl","mae","stop","target","short_distance_points","entry_credit_points","minutes_to_deadline",
              "observed_30_adverse_bp","vix","short_penetration_30")
    for side,spread,scenario,tag in product(SIDES,SPREADS,BOTH,("price_context","same_clock","clock_distance",
                                                               "clock_distance_credit_vix")):
        rs=all_pairs if tag=="price_context" else adjusted[scenario,tag]
        pairs=[(a,b) for a,b in rs if (a["side"],a["spread"])==(side,spread)]
        estimates={m:contrast(pairs,scenario,m,blocks) for m in measures}
        yield {"side":side,"spread":spread,"scenario":scenario,"layer":tag,"exact_pairs":len(pairs),
               "both_resolved_pairs":sum(a["outcomes"][scenario]["valid_exit"] and b["outcomes"][scenario]["valid_exit"]
                                         for a,b in pairs),
               "estimates":estimates,"links":[(a["candidate_id"],b["candidate_id"]) for a,b in pairs]}


def continuous_options(rows,blocks):
    """Per-session descriptive slope per 10 adverse bp on resolved support."""
    for side,spread,scenario,metric in product(SIDES,SPREADS,BOTH,("favorable","pnl")):
        groups=defaultdict(list)
        for r in rows:
            if (r["side"],r["spread"])!=(side,spread):
                continue
            value=scalar(r,scenario,metric)
            disp=r["adverse_displacement_30"]
            if None not in (value,disp):
                groups[r["day"]].append((disp,value))
        slopes={}
        for day,points in groups.items():
            xx,yy=zip(*points)
            cx,cy=mean(xx),mean(yy)
            denom=sum((v-cx)**2 for v in xx)
            if denom:
                slopes[day]=[10*sum((u-cx)*(v-cy) for u,v in points)/denom]
        yield {"side":side,"spread":spread,"scenario":scenario,"metric":metric,"estimate":blocks.evaluate(slopes)}


def incremental_payoff(links,cells,blocks):
    groups=defaultdict(list)
    for link in links:
        if link["hypothesis"]=="H01" or link["layer"] not in ("C","C_rsi"):
            continue
        for spread in SPREADS:
            a=(link["day"],link["entry"],link["side"],spread)
            b=(link["day"],link["reference"],link["side"],spread)
            groups[link["hypothesis"],link["side"],spread].append((cells[a],cells[b]))
    for (name,side,spread),pairs in sorted(groups.items()):
        yield {"hypothesis":name,"side":side,"spread":spread,"matched":len(pairs),
               "contrasts":{p:{k:contrast(pairs,p,k,blocks) for k in
                               ("favorable","pnl","mae","observed_30_adverse_bp","entry_credit_points")} for p in BOTH}}


def difference(a,b):
    return b-a if None not in (a,b) else None


def option_timing(timings, cells):
    for t, spread, scenario in product(timings, SPREADS, BOTH):
        day, orig, side, peer = (t[k] for k in ("day","origin","side","peer"))
        a=cells[day,orig,side,spread]
        b=cells[day,peer,side,spread] if t["market_status"]=="observed" else None
        av=a["outcomes"][scenario]
        bv=b["outcomes"][scenario] if b else {}
        status=t["market_status"]
        if b:
            status="resolved" if av["valid_exit"] and bv["valid_exit"] else "unresolved"
        def risk(l,r):
            return difference(t[l]["adverse_bp"],t[r]["adverse_bp"]) if t.get(l) and t.get(r) else None
        yield {"day":day,"side":side,"origin":orig,"peer":peer,"spread":spread,"scenario":scenario,"method":t["method"],
               "status":status,"market_status":t["market_status"],"origin_id":a["candidate_id"],
               "peer_id":b["candidate_id"] if b else None,"origin_left_censored":t["left_censored"],
               "elapsed_minutes":t.get("elapsed"),"spot_delta":t.get("spot_difference"),
               "strike_delta":difference(a["short"],b["short"]) if b else None,
               "distance_delta":difference(a["short_distance_points"],b["short_distance_points"]) if b else None,
               "credit_delta":difference(av["entry_credit_points"],bv.get("entry_credit_points")),
               "remaining_delta":difference(a["minutes_to_deadline"],b["minutes_to_deadline"]) if b else None,
               "pnl_delta":difference(av["pnl"],bv.get("pnl")),"mae_delta":difference(av["mae"],bv.get("mae")),
               "origin_pnl":av["pnl"],"peer_pnl":bv.get("pnl"),"origin_stop":av["stop"],"peer_stop":bv.get("stop"),
               "origin_target":av["target"],"peer_target":bv.get("target"),
               "origin_favorable":av["favorable"],"peer_favorable":bv.get("favorable"),
               "origin_robust":a["outcomes"]["robust"],"peer_robust":b["outcomes"]["robust"] if b else None,
               "fixed_30m_risk_delta":risk("origin_30","peer_30"),
               "deadline_risk_delta":risk("origin_deadline","peer_deadline"),
               "origin_deadline_minutes":t["origin_deadline"]["duration"] if t.get("origin_deadline") else None,
               "peer_deadline_minutes":t["peer_deadline"]["duration"] if t.get("peer_deadline") else None,
               "shared_minutes":t["shared"]["duration_minutes"] if t.get("shared") else None,
               "shared_risk_delta":difference(t["shared"]["early_anchor_bp"],t["shared"]["late_anchor_bp"])
               if t.get("shared") else None}


def timing_summary(rows,blocks):
    parts=defaultdict(list)
    for r in rows:
        parts[r["side"],r["spread"],r["scenario"],r["method"]].append(r)
    fields=("spot_delta","strike_delta","distance_delta","credit_delta","remaining_delta","pnl_delta","mae_delta",
            "fixed_30m_risk_delta","deadline_risk_delta","shared_risk_delta","shared_minutes",
            "origin_deadline_minutes","peer_deadline_minutes")
    for (side,spread,scenario,method),records in sorted(parts.items()):
        summary={}
        for k in fields:
            daily=defaultdict(list)
            for r in records:
                if r[k] is not None:
                    daily[r["day"]].append(r[k])
            summary[k]={"interval":blocks.evaluate(daily),"distribution":dist([r[k] for r in records])}
        yield {"side":side,"spread":spread,"scenario":scenario,"method":method,"origins":len(records),
               "distinct_origin_dates":len({r["day"] for r in records}),"status":dict(Counter(r["status"] for r in records)),
               "retained_favorable":sum(r["origin_favorable"]==r["peer_favorable"]==1 for r in records),
               "retained_robust":sum(r["origin_robust"]==r["peer_robust"]==1 for r in records),
               "paired_favorable":sum(None not in (r["origin_favorable"],r["peer_favorable"]) for r in records),
               **{k:dist([r[k] for r in records]) for k in ("origin_stop","peer_stop","origin_target","peer_target")},
               "deltas":summary}


def option_cases(cells, diagnostics, matches):
    chosen={}
    for side in SIDES:
        seq=[r for r in cells.values() if r["side"]==side and r["spread"]=="d10w10"]
        predicates={"deceleration_loss":lambda r:r["features"]["deceleration"] is True and qualify(r,"losing"),
                    "favorable_without_confirmation":lambda r:qualify(r,"favorable") and
                    all(r["features"][k] is False for k in ("deceleration","weakening","participation","H05"))}
        for name,predicate in predicates.items():
            r=min((c for c in seq if predicate(c)),key=lambda c:(c["day"],c["entry"]),default=None)
            chosen[f"{side}_{name}"]=[r["candidate_id"]] if r else None
        group=[r for r in diagnostics if r["side"]==side and r["spread"]=="d10w10" and r["scenario"]=="baseline"
               and r["method"].isdigit() and r["pnl_delta"] is not None]
        for name,sign in (("waiting_improves",1),("waiting_worsens",-1)):
            r=min((r for r in group if sign*r["pnl_delta"]>0),
                  key=lambda r:(-sign*r["pnl_delta"],r["day"],r["origin"],r["peer"]),default=None)
            chosen[f"{side}_{name}"]=[r["origin_id"],r["peer_id"]] if r else None
        pool=[(m,cells[m["day"],m["entry"],side,"d10w10"],cells[m["day"],m["reference"],side,"d10w10"])
              for m in matches if m["side"]==side and m["hypothesis"]=="H01" and m["layer"]=="C"]
        hits=[(m,a,b) for m,a,b in pool if qualify(a,"assessed") and qualify(b,"assessed")
              and qualify(a,"favorable")!=qualify(b,"favorable")]
        hit=min(hits,key=lambda mb:(mb[0]["distance"],mb[0]["day"],mb[0]["entry"]),default=None)
        chosen[side+"_opposed_matched"]=[c["candidate_id"] for c in hit[1:]] if hit else None
    return chosen


def formation_availability(cells, windows):
    starts={w["members"][0] for w in windows if w["status"]=="favorable"}
    result=[]
    for side,spread,tag in product(SIDES,SPREADS,("all_favorable","early_favorable","favorable_start","stable_robust","baseline_only")):
        group=[r for r in cells if r["side"]==side and r["spread"]==spread and (
            qualify(r, "favorable") and (tag=="all_favorable" or tag=="early_favorable" and r["entry"]<clock("10:15"))
            or tag=="favorable_start" and r["candidate_id"] in starts
            or tag in ("stable_robust","baseline_only") and qualify(r,tag))]
        fields=("deceleration","weakening","participation","divergence","H05")
        result.append({"side":side,"spread":spread,"cohort":tag,"count":len(group),"dates":len({r["day"] for r in group}),
                       "states":dict(Counter(r["price_state"] for r in group)),
                       "displacement":dist([r["adverse_displacement_30"] for r in group]),
                       "features":{k:{state:sum(r["features"][k] is v for r in group)
                                      for state,v in (("yes",True),("no",False),("unknown",None))} for k in fields}})
    return result


def run():
    mr, manifest, freeze = frozen(MARKET_RECEIPT,"market_only",(MARKET_FINDINGS,))
    fr, fm, feature_freeze = frozen(FEATURE_RECEIPT,"features",(DICT,))
    if manifest["feature_freeze"]!=feature_freeze or manifest["dates"]!=fm["dates"]:
        raise ValueError("market and feature certificates disagree")
    def market_rows(name):
        return decode_gzip(artifact(mr,manifest,name))
    features=keyed(decode_gzip(artifact(fr,fm,"causal-features.jsonl.gz")))
    paths=keyed(market_rows("market-risk.jsonl.gz"),("day","entry","side"))
    matches=market_rows("market-matches.jsonl.gz")
    timings=market_rows("market-timing.jsonl.gz")
    dates=manifest["dates"]

    # This is the first branch that opens an outcome artifact.
    original,windows,zones,reps,profiles,provenance=archive(features, dates)
    blocks=BlockSummary(dates)
    joined=list(enrich(original,features,paths))
    cells=keyed(joined,("day","entry","side","spread"))
    ids=keyed(joined,("candidate_id",))
    wh=keyed(windows,("window_id",))
    linked=list(window_linkage(windows,reps,ids))
    diagnostic=list(option_timing(timings,cells))
    cases=option_cases(cells,diagnostic,matches)
    market_cases=json.loads(artifact(mr,manifest,"market-cases.json"))
    _,_,_,parent_rows=parents()
    atlas=parent_rows("atlas-observations.jsonl.gz")
    from displacement_atlas import render
    tables={"opportunity-groups.json":list(option_groups(joined,wh,blocks)),
            "payoff-contrasts.json":list(mechanism(cells,matches,blocks)),
            "payoff-continuous.json":list(continuous_options(joined,blocks)),
            "incremental-payoff.json":list(incremental_payoff(matches,cells,blocks)),
            "formation-availability.json":formation_availability(joined,windows),
            "timing-summary.json":list(timing_summary(diagnostic,blocks)),
            "cases.json":{"observed_market":market_cases,"retrospective_option":cases}}
    state={"dates":dates,"market_freeze":freeze,"market_run":mr.name,"feature_freeze":feature_freeze,
           "market_manifest_sha256":digest(read_bytes(mr/"manifest.json")),
           "marks":len(features),"candidate_cells":len(cells),"zones":len(zones),"windows":len(windows),
           "source_sha256":fingerprints(("displacement_options.py","displacement_atlas.py","daily_structure_labels.py",
                                         "run_mr014_options.py","run_mr013_options.py","market_context/analysis.py")),
           "option_outcomes_accessed":provenance}
    tapes={"associated-candidates.jsonl.gz":joined,"window-linkage.jsonl.gz":linked,
           "confirmation-diagnostics.jsonl.gz":diagnostic,"inherited-zone-identities.jsonl.gz":zones}
    assets=lambda root:render(root,features,atlas,windows,joined,paths,market_cases,cases,provenance["mr015_run"])
    return new_run("opportunity_payoff",state,tables,tapes,assets)


if __name__ == "__main__":
    print(run())
