"""MR026 Stage A. Authenticate raw support and freeze exact common adjusted valuations."""
from collections import Counter, defaultdict
from math import isclose, isfinite
import json

from chronological_source import policy_archive, verify_manifest
from context_signals.source import market_inputs
from displacement_source import keyed
from location_admission import MARKET_REL, MARKET_ROOT, PC_REL, run_manifest, sources, validate_census
from location_analysis import linked, opportunity_tape
from location_metrics import validate_lifecycle
from morning.audit import SHARED_RESEARCH
from morning.replay import liquidation_time
from post_entry_source import pinned
from pricing_sensitivity_source import BASE, REL, SUPPORT_CODE, archive25, historical, registration, save
from practical_source import market_profile, rows
from run_mr013_market import artifact, digest
from unconstrained_source import prior_payoff, verified
from underlying_risk.source import fingerprints
from displacement_market import dist

SC = ("baseline","conservative")
SETTINGS = {"baseline":(1.,1.,.025,2.),"conservative":(.8,1.2,.05,4.)}


def phase_parameters():
    name = REL.rsplit("/studies/",1)[0]+"/config/phase-01.json"
    content = pinned(BASE,name)
    phase = json.loads(content)
    settings = {r["id"]:r for r in phase["scenarios"] if r["id"] in SC}
    if ({k:tuple(r[key] for key in ("entry_factor","exit_factor","slippage_points","round_trip_cost"))
         for k,r in settings.items()}!=SETTINGS or phase["contract_multiplier"]!=100):
        raise ValueError("authenticated original pricing convention differs")
    return phase,settings,digest(content)


def empty_validity(credit,width):
    return not (credit is not None and isfinite(credit) and 0<credit<width)


def contiguous(entry, deadline, end_a, end_b, common, raw):
    limit = min([deadline,*[t for t in (end_a,end_b) if t is not None]])
    tail = min(limit,max(common)) if common else None
    eligible = []
    missing = None
    reason = "no_common_adjusted_mark"
    if tail is not None:
        for t in range(entry+300,tail+1,300):
            if t not in common:
                missing,reason=t,"missing_intermediate_adjusted_mark" if eligible else "missing_first_adjusted_mark"
                break
            if t not in raw:
                missing,reason=t,"missing_raw_interval_inventory"
                break
            eligible.append(t)
        else:
            if not eligible:
                missing,reason=entry+300,"no_first_registered_mark"
            elif tail==deadline:
                reason = "inherited_deadline"
            elif tail==end_a and tail==end_b:
                reason = "both_original_exits"
            elif tail==end_a:
                reason = "original_baseline_exit"
            elif tail==end_b:
                reason = "original_conservative_exit"
            else:
                reason = "joint_adjusted_history_ended"
    return {"clock":eligible,"first":eligible[0] if eligible else None,"last":eligible[-1] if eligible else None,
            "duration":(eligible[-1]-entry)/60 if eligible else None,"first_missing":missing,"reason":reason,
            "bound":limit,"historical_common_end":max(common,default=None),"historical_common_first":min(common,default=None)}


def raw_inventory(raw,p,a,b,window):
    index = {}
    for r in raw:
        t,nominal,mid,lo,hi = r
        if t in index or t//300*300!=nominal or mid is None or (lo is None)!=(hi is None):
            raise ValueError("bad archived raw mark support schema")
        index[t] = (mid,lo,hi)
    if not index or next(iter(index))!=p["entry"] or not isclose(index[p["entry"]][0],p["raw_credit"],abs_tol=1e-9):
        raise ValueError("exact archived raw entry quote differs")
    return index,{"raw_count":len(index)-1,"first_raw_post":next((t for t in index if t>p["entry"]),None),
                  "last_raw":max(index),"raw_interval_marks":sum(r[1] is not None for t,r in index.items() if t>p["entry"]),
                  "raw_after_baseline":sum(t>a for t in index) if a is not None else None,
                  "raw_after_conservative":sum(t>b for t in index) if b is not None else None,
                  "raw_after_common":sum(t>window for t in index) if window is not None else None}


def prior_hashes(dates,bm):
    orig = bm["inputs"]["prior"]
    prefix = REL.rsplit("/",1)[0]
    p17 = historical(prefix+"/MR017-put-displacement-chronological/payoff-receipt.json")
    _,m17 = verify_manifest(p17,"archived_payoffs")
    if m17["dates"]!=dates or p17["manifest_sha256"]!=orig["MR017"] or policy_archive(dates)[2]!=orig["MR006-S01"]:
        raise ValueError("original MR006-S01/MR017 lineage differs")
    auth = {"MR006-S01":orig["MR006-S01"],"MR017":p17["manifest_sha256"]}
    for study,receipt,stage,artifact_name in (
        ("MR018-put-timing-payoff-diagnosis","diagnosis-receipt.json","diagnosis","accounting.json"),
        ("MR021-session-location-chronological","analysis-receipt.json","analysis","books.jsonl.gz"),
        ("MR023-price-movement-development","analysis-receipt.json","complete","results.json"),
        ("MR024-call-displacement-chronological","analysis-receipt.json","analysis","books.jsonl.gz")):
        rec = historical(prefix+"/"+study+"/"+receipt)
        base,m = run_manifest(SHARED_RESEARCH/study/"runs",rec,stage)
        key = study[:5]
        if rec["manifest_sha256"]!=orig[key]:
            raise ValueError("prior archive receipt differs")
        artifact(base,m,artifact_name)
        auth[key]=rec["manifest_sha256"]
    return auth


def run():
    registration()
    ma,mam,ar,arm = archive25()
    dates = mam["dates"]
    m,mm,s,sm,_ = sources()
    cells = keyed(rows(s,sm,"construction.jsonl.gz"),("day","entry","side"))
    ft,census = validate_census(dates,rows(m,mm,"causal.jsonl.gz"),cells)
    if not (mm["dates"]==sm["dates"]==dates) or sm["outputs_sha256"]["construction.jsonl.gz"]!=mam["inputs"]["construction"]:
        raise ValueError("archived selection linkage differs")
    pc,pm = verified(historical(PC_REL+"/revaluation-receipt.json"),"revaluation")
    if pm["dates"]!=dates or pm["outputs_sha256"]!=arm["inputs"]["valuation"]:
        raise ValueError("PCV2 valuation integrity differs")
    windows = rows(pc,pm,"opportunity-windows.jsonl.gz")
    zones = rows(pc,pm,"robust-zones.jsonl.gz")
    selected,labels = linked(rows(pc,pm,"positions.jsonl.gz"),cells,windows,zones)
    opportunity_tape(rows(pc,pm,"opportunity-cells.jsonl.gz"),labels)
    p19,pm19,_ = prior_payoff()
    prev = {r["position_id"]:r["marks"] for r in rows(p19,pm19,"model-valuation-paths.jsonl.gz")}
    fresh = {r["position_id"]:r["marks"] for r in rows(pc,pm,"new-valuation-paths.jsonl.gz")}
    a25 = {r["id"]:r for r in rows(ma,mam,"positions.jsonl.gz")}
    r25 = keyed(rows(ar,arm,"lifecycles.jsonl.gz"),("id","scenario"))
    if len(r25)!=10390 or a25.keys()!=selected.keys():
        raise ValueError("original lifecycle population differs")
    common25 = defaultdict(dict)
    for r in rows(ar,arm,"common-mark-margin.jsonl.gz"):
        if r["at"] in common25[r["id"]]:
            raise ValueError("duplicate exact common mark")
        common25[r["id"]][r["at"]] = r
    originals = rows(ar,arm,"scenario-transitions.jsonl.gz")
    if len({r["id"] for r in originals})!=5195 or sum(r["accounting"] is not None for r in originals)!=5123:
        raise ValueError("original scenario transition census differs")
    original_map = {r["id"]:r for r in originals}
    ar20,m20 = run_manifest(MARKET_ROOT,historical(MARKET_REL+"/joined-receipt.json"),"joined")
    if m20["outputs_sha256"]["stop-buffer.jsonl.gz"]!=arm["inputs"]["stop_mark_archive"]:
        raise ValueError("original adjusted stop-buffer source differs")
    archived = {(r["id"],r["scenario"]):r for r in rows(ar20,m20,"stop-buffer.jsonl.gz")}
    phase,settings,confighash = phase_parameters()
    opened,audit = market_inputs()
    if opened!=dates or any(audit[d]["daily_sha256"]!=mam["inputs"]["profiles"][d] for d in dates):
        raise ValueError("authorized source dates or observed day identity differs")
    deadlines = {}
    for d in dates:
        _,info = market_profile(d,audit)
        h = info["session_close_et"]
        close = 3600*int(h[:2])+60*int(h[3:5])
        deadlines[d] = liquidation_time(min(54000,close),phase["indicator_capture_delay_seconds"])
    ancestry = prior_hashes(dates,arm)
    pos,cover,marks = [],[],[]
    totals = Counter()
    for id_,record in selected.items():
        p = record["position"]
        d,t,side = p["day"],p["entry"],p["side"]
        key = {"id":id_,"day":d,"entry":t,"side":side}
        if a25[id_]["position"]!=p or not 36000<=t<43200:
            raise ValueError("position identity or morning scope differs")
        life = {k:r25[id_,k] for k in SC}
        frames = {k:v["outcome"] for k,v in life.items()}
        traces = {k:dict(v["headroom"]) for k,v in life.items()}
        for k,f in frames.items():
            validate_lifecycle(p,f,k)
            if f!=record["pricing"][k] or f["explicit_fee"]!=settings[k]["round_trip_cost"]:
                raise ValueError("original scenario or fee identity differs")
            source = archived.get((id_,k))
            head = {q["at"]:q["debit_buffer"] for q in source["marks"]} if source else {}
            if f["resolved"]:
                end = life[k]["end"]
                expected = 2*f["credit"]-f["exit_event"]["debit_points"]
                if end in head and not isclose(head[end],expected,abs_tol=1e-9):
                    raise ValueError("original archived adjusted debit differed at exit")
                head[end] = expected
            if head!=traces[k] and (set(head)!=set(traces[k]) or any(
                    not isclose(head[t0],traces[k][t0],abs_tol=1e-9) for t0 in head)):
                raise ValueError("MR025 adjusted debit support differs from inherited original marks")
            totals["stops"]+=int(life[k]["status"]=="stop_loss")
        if (original_map[id_]["baseline"],original_map[id_]["conservative"])!=tuple(life[k]["status"] for k in SC):
            raise ValueError("MR025 original scenario transition identity differs")
        common = set(traces["baseline"])&set(traces["conservative"])
        original = common25[id_]
        if common!=original.keys():
            raise ValueError("MR025 common valuation clocks differ")
        ae,be = (life[k]["end"] for k in SC)
        rawpath = prev[record["value_source_position"]] if record["value_source_position"] else fresh[id_]
        raw,caps = raw_inventory(rawpath,p,ae,be,max(common,default=None))
        valid = {k:not empty_validity(frames[k]["credit"],p["width"]) and
                 frames[k]["assessment_status"]!="entry_ineligible" for k in SC}
        support = contiguous(t,deadlines[d],ae,be,common,raw)
        cover.append(key | support | caps | {"deadline":deadlines[d],"original_exits":[ae,be],
                      "paired_valid_credit":all(valid.values()),"common_count":len(common),
                      "adjusted_observation_clock":{k:sorted(traces[k]) for k in SC},
                      "adjusted_counts":{k:len(traces[k]) for k in SC},
                      "original_tentative_exit":{k:(frames[k]["exit_event"] or {}).get("exit_second") if
                                                 not frames[k]["resolved"] else None for k in SC}})
        prim = set(support["clock"])
        for stamp,Row in sorted(original.items()):
            src = raw.get(stamp)
            genuine = {k:frames[k]["exit_event"]["debit_points"] if life[k]["end"]==stamp else None for k in SC}
            if (2*frames["baseline"]["credit"]-traces["baseline"][stamp]!=Row["debit_baseline"]
                or 2*frames["conservative"]["credit"]-traces["conservative"][stamp]!=Row["debit_conservative"]):
                raise ValueError("MR025 exact recovered adjusted debit differs")
            marks.append(Row | {"primary":stamp in prim,"raw_support":src,
                                "exact_exit_debit":genuine})
        pos.append(key | {"position":p,"context":ft[d,t],"pcv1_common":a25[id_]["pcv1_common"],
                          "original":{k:{"status":life[k]["status"],"end":life[k]["end"],"outcome":frames[k]} for k in SC},
                          "valid_credit":valid,"opportunity":labels[d,t,side]})
    if totals["stops"]!=4577:
        raise ValueError("original archived stop count differs")
    if Counter(r["side"] for r in marks)!=Counter(PUT=29677,CALL=18429):
        raise ValueError("original MR025 common mark count differs")
    summary = {"sessions":148,"entry_marks":3552,"attempts":7104,"complete_opening":71,"incomplete_opening":77,
               "selected":census,"original_lifecycles":len(r25),"jointly_resolved":5123,"original_stops":4577,
               "favorable_windows":dict(Counter(r["side"] for r in windows if r["status"]=="favorable")),
               "stable_windows":dict(Counter(r["side"] for r in zones if r["stable"])),"settings":settings,"sides":{}}
    for side,n in census.items():
        records = [r for r in cover if r["side"]==side]
        g = [r for r in records if r["common_count"]]
        q = [r for r in records if r["clock"]]
        summary["sides"][side] = {"positions":n,"paired_credit":sum(r["paired_valid_credit"] for r in records),
            "exact_common_positions":len(g),"common_marks":sum(r["common_count"] for r in g),
            "contiguous_positions":len(q),"contiguous_marks":sum(len(r["clock"]) for r in q),
            "prefix_full_horizon":{str(h):sum(r["duration"]>=h for r in q) for h in (5,10,15,30,60,90,120)},
            "boundary_reasons":dict(Counter(r["reason"] for r in records)),
            "contiguous_duration":dist([r["duration"] for r in q]),
            "first_common_clock":dist([r["historical_common_first"] for r in g]),
            "last_common_clock":dist([r["historical_common_end"] for r in g]),
            "raw_interval_marks":sum(r["raw_interval_marks"] for r in records),
            "raw_after_baseline_positions":sum((r["raw_after_baseline"] or 0)>0 for r in records),
            "raw_after_conservative_positions":sum((r["raw_after_conservative"] or 0)>0 for r in records)}
    if any(summary["sides"][s]["exact_common_positions"]!=n for s,n in (("PUT",2633),("CALL",2257))):
        raise ValueError("original MR025 common position count differs")
    meta = {"dates":dates,"component_outcomes_calculated":False,"code":fingerprints(SUPPORT_CODE),
            "sources":{"phase":confighash,"selection":sm["outputs_sha256"]["construction.jsonl.gz"],
                       "pcv2_valuation":pm["outputs_sha256"],"pcv1_raw":pm19["outputs_sha256"]["model-valuation-paths.jsonl.gz"],
                       "mr025_market":mam["outputs_sha256"],"mr025_completed":arm["outputs_sha256"],
                       "historical_books":ancestry}}
    save("support",meta,{"support-summary.json":summary},{"positions.jsonl.gz":pos,"support-windows.jsonl.gz":cover,
                 "exact-common-marks.jsonl.gz":marks})


if __name__=="__main__":
    run()
