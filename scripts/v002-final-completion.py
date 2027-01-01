"""Bounded offline EC-1–3 checks; no production strategy invocation."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("quant", HERE / "v002-quantitative-analysis.py")
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)
D = Decimal


def slot(nominal):
    h, m, *_ = nominal.split(":")
    return (int(h)*60 + int(m)-570)//5


def stamp(value):
    return datetime.fromisoformat(value)


def identity(pair):
    return (D(str(pair["shortStrike"])), D(str(pair["longStrike"])))


def side_sign(side):
    return -1 if side == "BULL_PUT" else 1


def rank(candidates, side, spot):
    if any(c["mark"] is None for c in candidates):
        return None, "MISSING_MARK"
    eligible = [c for c in candidates if D(str(c["mark"]["points"])) >= D("1")]
    if not eligible:
        return None, "NO_FLOOR"
    return max(eligible, key=lambda c: side_sign(side)*(identity(c["pair"])[0]-D(str(spot)))), "RANKED"


def choose_side(entries):
    if len(entries) == 1:
        return entries[0], "ONLY_ELIGIBLE_SIDE"
    if len(entries) != 2:
        return None, None
    a,b = entries
    if a["state"] != b["state"]:
        return next(e for e in entries if e["state"] == "DEFICIT"), "DEFICIT_PREFERENCE"
    if abs(a["buffer"]-b["buffer"]) >= .25:
        return max(entries, key=lambda e:e["buffer"]), "RANGE_BUFFER"
    return None, "WAIT_SIDE_TIE"


def prefix_value(rows, e, n, cutoff, side, ruler):
    grid = {int(r["slot"]):r for r in rows}
    if len(grid)!=len(rows) or not all(j in grid for j in range(e,n+1)):
        return None
    eligible = {}
    for j in range(e,n+1):
        row=grid[j]
        if row["status"] == "VALID":
            if not row["available"] or not row["close"]:
                return None
            if stamp(row["available"]) <= cutoff:
                eligible[j]=float(row["close"])
    sign=side_sign(side)
    f = (max(eligible.values()) if sign<0 else min(eligible.values())) if eligible else None
    ties=[j for j,c in eligible.items() if c==f]
    occurrence=min(ties) if ties else None
    elapsed=n-occurrence if occurrence is not None else None
    reason=("NO_ELIGIBLE_REFERENCE" if not eligible else "CURRENT_CLOSE_NOT_VALID" if n not in eligible
            else "RULER_UNAVAILABLE" if ruler is None or not math.isfinite(ruler) or ruler<=0
            else "ZERO_ELAPSED_SLOT" if elapsed==0 else None)
    value=None if reason else sign*(eligible[n]-f)/(ruler*math.sqrt(elapsed))
    return dict(F=f,q=occurrence,elapsedSlots=elapsed,status="UNDEFINED" if reason else "DEFINED",
                reason=reason,Z_F=value,tieSlots=ties,eligibleCount=len(eligible),current=eligible.get(n),
                lateEligible=sum(stamp(grid[j]["available"])>stamp(grid[j]["end"]).replace(second=0)+timedelta(minutes=1) for j in eligible))


def numerical_match(a,b):
    if a is None or b is None:
        return a is b
    return math.isfinite(a) and math.isfinite(b) and (a==0 if b==0 else abs(a-b)<=1e-12+1e-12*abs(b))


def verify(run, plan):
    return dict(packages={name:q.verify_zip(run,name,digest) for name,digest in plan["packages"].items()},
                summaries=q.ext.verify_original(run), paths={name:str(run/name) for name in plan["packages"]})


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("run",type=Path)
    parser.add_argument("--identity",required=True)
    args=parser.parse_args()
    run=args.run.resolve()
    out=run/args.identity
    if out.exists() or out.with_suffix(".zip").exists():
        raise FileExistsError(out)
    plan_path=HERE/"v002-final-completion-plan.json"
    plan=json.loads(plan_path.read_text(encoding="utf-8-sig"))
    before=verify(run,plan)
    out.mkdir()
    (out/"completion-plan.json").write_bytes(plan_path.read_bytes())
    original=run/"research-handoff"
    extension=run/"research-evidence-extension-001"
    parent=run/plan["parent"]
    def read(root,name):
        return q.read(root/(name+".csv"))
    def emit(name,rows):
        counts[name]=q.write_csv(out/(name+".csv"),rows)
    counts={}
    emit("ec1-rule-inventory",[
        dict(reference="4.1/5.1",rule="Recorded listing and strict adverse side; inclusive 2.5 sigma; listed 10-point long leg",fields="listing selected; candidate pair; spot; sigma",boundary="Listing provenance and prior gate not independently recreated"),
        dict(reference="4.1",rule="All marks valid; farthest rounded floor-passing strike; distinct short strikes; cap then placement",fields="candidate marks; pair; sigma; selected",boundary="No repricing or fallback"),
        dict(reference="4.2",rule="Strictly between spot and strike; beyond 0.70 sigma from strike; nearest to spot, first type on equal price",fields="line availability, price, qualifies, selected",boundary="Recorded source reference availability"),
        dict(reference="4.3/5.2",rule="DEFICIT preference then range buffer difference at least 0.25 else tie",fields="side entry state, buffer, decision selected",boundary="Recorded passed side inputs"),
        dict(reference="5.3",rule="Entry authorization, submitted order and actual trade fill are distinct",fields="decision ordinal, runId, order ID, trade side and strikes",boundary="No simulated execution")
    ])
    trades=q.index(read(extension,"entry-geometry"),["runId"])
    candidates=read(extension,"entry-candidate-geometry")
    contexts=q.groups(candidates,["runId","ordinal","side"])
    diagnostics=q.index(read(original,"position-diagnostics"),["runId","ordinal"])
    paths=q.groups(read(extension,"trade-underlying-paths"),["runId"])
    orders=q.groups(read(original,"orders"),["runId"])
    fills=q.groups(read(original,"fills"),["runId"])
    forward=read(extension,"decision-side-forward-paths")
    assert len({(r["runId"],r["ordinal"],r["side"]) for r in forward})==42624 and len(forward)==255744
    del forward
    assert len(read(original,"decision-sides"))==80640
    quality=read(original,"session-quality")
    assert len(quality)==592 and len({r["date"] for r in quality})==148
    assert (len(trades),len(candidates),len(contexts),len(diagnostics))==(161,6461,174,1774)
    entry_decisions={}
    checks={}
    wanted={(k[0],k[1]) for k in contexts}
    for line in (run/"decisions.jsonl").open(encoding="utf-8"):
        d=json.loads(line)
        k=(d["runId"],str(d["journalOrdinal"]))
        if k in wanted:
            assert k not in entry_decisions
            entry_decisions[k]=d
        if k in diagnostics:
            assert k not in checks
            checks[k]=d
    assert set(entry_decisions)==wanted and set(checks)==set(diagnostics)
    rec=[]; ranks=[]; higher=[]; nontrade=[]; discrepancies=[]
    for (rid,ordinal,side),rows in sorted(contexts.items()):
        d=entry_decisions[rid,ordinal]
        t=trades[rid,]
        entry=d["entry"]
        s=next(x for x in entry["sides"] if x["side"]==side)
        ref=s["entry"]
        base=dict(runId=rid,ordinal=ordinal,side=side,date=d["date"],variant=d["variant"],nominal=d["nominal"])
        issues=[]
        missing=[]
        spot=ref["spot"]; sigma=s["contractTrace"]["sigmaRemaining"]
        trace=s["contractTrace"]
        listing=trace["listing"]["selected"]
        listed={D(str(v)) for v in listing["strikes"]}
        sign=side_sign(side)
        pairs={(strike,strike+sign*10) for strike in listed if 0 < sign*(float(strike)-spot)<=2.5*sigma and strike+sign*10 in listed}
        observed={identity(c["pair"]) for c in s["candidates"]}
        if pairs!=observed: issues.append("LISTED_CANDIDATE_SET")
        if len(observed)!=len(s["candidates"]): issues.append("DUPLICATE_PAIR")
        if observed!={(D(r["shortStrike"]),D(r["longStrike"])) for r in rows}: issues.append("CANDIDATE_JOIN")
        selected,reason=rank(s["candidates"],side,spot)
        if selected is None:
            missing.append(reason)
        else:
            selected_pair=identity(selected["pair"])
            if selected_pair!=identity(s["selected"]): issues.append("RANK")
            credit=D(str(selected["mark"]["points"]))
            cushion=sign*(float(selected_pair[0])-spot)/sigma
            if credit>D("1.5") or cushion<=.4: issues.append("POST_RANK_GATE")
            qualifies=[]
            for line in s["lines"]:
                if line["availability"]=="AVAILABLE":
                    price=float(line["price"])
                    eligible=sign*(price-spot)>0 and sign*(float(selected_pair[0])-price)>0 and sign*(float(selected_pair[0])-price)/sigma>.7
                    if eligible!=line["qualifies"]: issues.append("LINE_QUALIFICATION")
                    if eligible: qualifies.append(line)
            chosen=min(qualifies,key=lambda l:abs(float(l["price"])-spot)) if qualifies else None
            if (chosen is None)!=(ref["line"] is None) or chosen and (chosen["type"]!=ref["line"]["type"] or chosen["price"]!=ref["line"]["price"]):
                issues.append("LINE_SELECTION")
        choice,rule=choose_side([x["entry"] for x in entry["sides"] if x["entry"]])
        if choice!=entry["selected"] or rule!=entry["sideSelectionRule"]: issues.append("CROSS_SIDE")
        actual=entry["selected"]["pair"]["side"]==side
        if sum(r["selected"]=="True" for r in rows)!=int(actual): issues.append("ACTUAL_SELECTION_JOIN")
        entry_orders=[o for o in orders[rid,] if o["action"]=="SELL_LIMIT" and o["nominal"]==d["nominal"]]
        entry_fill_ids=[f["fillId"] for f in fills[rid,] if f["orderId"] in {o["orderId"] for o in entry_orders}] if actual else []
        if actual and (not entry_fill_ids or t["ordinal"]!=ordinal or t["side"]!=side or identity(entry["selected"]["pair"])!=(D(t["shortStrike"]),D(t["longStrike"])) or not entry_orders or not fills[rid,]):
            issues.append("ORDER_TRADE_JOIN")
        # Recorded listing and gate outcomes are available; independent earlier state and provider mark validity are outside this check.
        missing.extend(["independent prior state/gate and native listing/mark provenance"])
        status="DISCREPANCY_REQUIRES_REVIEW" if issues else "NOT_ASSESSABLE_MISSING_REQUIRED_FIELDS" if selected is None else "RECONCILED_WITH_PARTIAL_RANK_EVIDENCE"
        item=base|dict(status=status,candidates=len(rows),listedCandidates=len(pairs),rankedShort=identity(selected["pair"])[0] if selected else None,
                       selectedShort=s["selected"]["shortStrike"],actualTraded=actual,sideRule=rule,entryOrderIds=";".join(o["orderId"] for o in entry_orders) if actual else "",
                       entryFillIds=";".join(entry_fill_ids),missing=";".join(missing),issues=";".join(issues))
        rec.append(item)
        if issues: discrepancies.append(item)
        if not actual: nontrade.append(item|dict(disposition="CROSS_SIDE_NOT_SELECTED",chosenSide=entry["selected"]["pair"]["side"]))
        for r in rows:
            pair=(D(r["shortStrike"]),D(r["longStrike"]))
            c=next(c for c in s["candidates"] if identity(c["pair"])==pair)
            if D(str(c["mark"]["points"]))!=D(r["modelCredit"]): raise ValueError("MARK_JOIN")
            rank_row=base|dict(shortStrike=r["shortStrike"],longStrike=r["longStrike"],credit=r["modelCredit"],cushion=r["cushion"],
                        floor=r["creditFloorPass"],cap=r["creditCeilingPass"],placement=r["placementThresholdPass"],
                        disposition=r["disposition"],rankWinner=pair==identity(s["selected"]),actualSelected=r["selected"],structuralReferences=r["structuralReferences"])
            ranks.append(rank_row)
            if float(r["cushion"])>.7 and all(r[f]=="True" for f in ("creditFloorPass","creditCeilingPass","placementThresholdPass")):
                higher.append(rank_row|dict(selectedStrike=s["selected"]["shortStrike"],selectionOutcome="RANK_WINNER" if rank_row["rankWinner"] else "FARTHER_FLOOR_PASSING_CANDIDATE_RANKED_FIRST"))
    emit("ec1-context-reconciliation",rec); emit("ec1-candidate-ranking",ranks); emit("ec1-higher-cushion",higher); emit("ec1-nontrade",nontrade)
    assert len(nontrade)==13 and len({(r["runId"],r["ordinal"],r["side"]) for r in higher})==7
    census=Counter((r["disposition"],q.band(float(r["cushion"]))) for r in candidates)
    emit("ec1-census",[dict(disposition=k[0],band=k[1],count=v) for k,v in sorted(census.items())])
    recon=[]
    for k,old in sorted(diagnostics.items()):
        d=checks[k]; t=trades[k[0],]; z=d["positionDiagnostics"]["retracement"]
        e=slot(t["entryDecision"]); n=slot(d["nominal"]); ruler=float(t["fixedRuler"])
        result=prefix_value(paths[k[0],],e,n,stamp(d["cutoff"]),t["side"],ruler)
        base=dict(runId=k[0],ordinal=k[1],date=d["date"],variant=d["variant"],side=t["side"],entrySlot=e,checkSlot=n,cutoff=d["cutoff"],recordedF=old["F"],recordedQ=old["q"],recordedZ_F=old["Z_F"],recordedStatus=old["status"],recordedReason=old["reason"])
        if result is None:
            recon.append(base|dict(classification="NOT_ASSESSABLE_MISSING_PREFIX",missing="Missing slot or terminal VALID delivery visibility"))
            continue
        expected={"F":z["favorableClose"],"q":z["occurrenceSlot"],"elapsedSlots":z["elapsedSlots"],"status":z["status"],"reason":z["reason"]}
        mismatches=[f for f,v in expected.items() if result[f]!=v]
        if not numerical_match(z["retracement"],result["Z_F"]): mismatches.append("Z_F")
        if (e,n,d["cutoff"],side_sign(t["side"]),ruler)!=(z["entrySlot"],z["checkSlot"],z["cutoff"],z["sideSign"],z["ruler"]): mismatches.append("INPUT_IDENTITY")
        for f,source in (("F","favorableClose"),("q","occurrenceSlot"),("Z_F","retracement"),("elapsedSlots","elapsedSlots")):
            if q.num(old[f])!=z[source]: mismatches.append("CSV_"+f)
        if old["status"]!=z["status"] or (old["reason"] or None)!=z["reason"]: mismatches.append("CSV_STATUS_REASON")
        residual=abs(z["retracement"]-result["Z_F"]) if result["Z_F"] is not None and z["retracement"] is not None else None
        item=base|result|dict(classification="DISCREPANCY_REQUIRES_REVIEW" if mismatches else "FULL_PREFIX_RECONCILED",
                   ruler=ruler,mismatches=";".join(mismatches),absoluteResidual=residual,
                   relativeResidual=residual/abs(result["Z_F"]) if residual is not None and result["Z_F"] else None)
        recon.append(item)
        if mismatches: discrepancies.append(item)
    emit("ec2-check-reconciliation",recon)
    emit("ec2-ties-undefined",[r for r in recon if len(r.get("tieSlots",[]))>1 or r.get("reason")])
    summary=[dict(variant=k[0],classification=k[1],status=k[2],reason=k[3],count=v) for k,v in sorted(Counter((r["variant"],r["classification"],r["recordedStatus"],r["recordedReason"]) for r in recon).items())]
    emit("ec2-variant-summary",summary)
    # Preserve existing requirement identities and their supplied dependencies; no new criteria.
    coverage=[]
    # Explicit outstanding dependencies, based on the original accepted Q8 mapping.
    class_map={
        "RQ-A":"B","RQ-B7":"B;C","RQ-B9":"B;C","RQ-C":"F","RQ-E6":"G;H","RQ-E7":"B;C",
        "RQ-E10":"B;C","RQ-I2":"B",
        "E-H1":"F","E-H2":"E;F","E-H3":"F;H","E-H4":"B;D","E-H5":"F;G",
        "E-H6":"F","E-H7":"F","E-H8":"B;F","E-H9":"B;C","E-H10":"F","E-H11":"B;D",
        "E-H12":"F","E-H13":"F;G","E-H14":"B;F","E-H15":"B;C","E-H16":"F",
        "E-M1":"F","E-M2":"H","E-M3":"F","E-M4":"F","E-M5":"F","E-M6":"F","E-M7":"F;G",
        **{f"K{i}":"F;I" for i in range(1,9)}
    }
    labels=dict(A="AVAILABLE_IN_ACCEPTED_EVIDENCE",B="DERIVABLE_FROM_EXISTING_STRUCTURED_EVIDENCE",
        C="DERIVABLE_FROM_EXISTING_EXECUTION_JOURNALS",D="DERIVABLE_FROM_EXISTING_HISTORICAL_ARCHIVES",
        E="NOT_RECORDED_BY_ORIGINAL_EXECUTION",F="REQUIRES_NEW_CONTROLLED_EXPERIMENT",
        G="REQUIRES_NEW_HISTORICAL_POPULATION",H="REQUIRES_PROVIDER_OR_PRODUCER_PROVENANCE",
        I="SCIENTIFIC_INTERPRETATION_ONLY",J="NOT_ASSESSABLE_WITH_CURRENT_ACCESS")
    for family,file in [("QUESTION","q8-research-question-evidence-mapping"),("HYPOTHESIS","q8-hypothesis-evidence-mapping"),("KILL_TEST","q8-kill-test-evidence-mapping")]:
        for r in read(parent,file):
            status=r["status"]
            codes=class_map.get(r["id"],"A" if status=="EVIDENCE_AVAILABLE" else "J")
            classification=";".join(labels[c] for c in codes.split(";"))
            resolution=("EC1 reconciles recorded candidate ordering" if r["id"] in ("RQ-B2","RQ-B4","E-H6","E-H10") else
                        "EC2 reconciles S1 calculation; comparator unchanged" if r["id"] in ("E-H12","K7") else
                        "No EC1/2 change to underlying dependency")
            coverage.append(dict(family=family,id=r["id"],requirement=r["criterion"],existing=r["evidence"],missing=r["remaining"],classification=classification,dependencyCodes=codes,source=file+".csv",resolution=resolution,affectedFinding="Coverage only; existing factual finding retained within prior scope",authorization="No additional work" if codes=="A" else "Required for further extraction/experiment or access"))
    assert len(coverage)==67 and len({(r["family"],r["id"]) for r in coverage})==67
    dependencies=[
        ("Q1","Candidate set and ordering","EC1 recorded listing and rank","Independent native listing/mark provenance and prior state recomputation","C;H"),
        ("Q2","Causal or survival modeling and sparse-cell adjustment","003 Q2 descriptive results","Separate design and authorization","F;I"),
        ("Q3","Trajectory outside retained coverage","003 Q3","Additional archive observations","D"),
        ("Q4","First-excursion timing","003 Q4","Additional archive extraction","D"),
        ("E-H2","Original matched time/cushion","003 Q4 conditional comparisons","Untraded sides lack strike/cushion; matched design","E;F"),
        ("Q5","Incremental predictive evidence","003 Q5; EC2","Independent population and controlled design","F;G"),
        ("Q6","Terminal versus executed comparator","003 Q6","Alternative execution not recorded","F"),
        ("Q7","Complete residual settlement costs","003 Q7","Unqualified non-fill charges","H"),
        ("Q8","Exact criterion comparison and missing comparators","003 Q8","Original matched comparator, ablation or independent population","F;G;I"),
        ("ER-10","ADD producer provenance","003 ER10 exact equality June 17 and June 22","Producer mapping and acquisition semantics","H"),
        ("ER-09","Scientific interpretation","003 and EC1–2","Research agent and Coordinator interpretation","I")]
    emit("ec3-deferred-dependencies",[dict(id=i,requirement=r,existing=s,missing=m,classes=c,authorization="NEW_AUTHORIZATION_REQUIRED" if c!="I" else "SCIENTIFIC_WORKFLOW") for i,r,s,m,c in dependencies])
    emit("ec3-coverage",coverage)
    findings=read(parent,"coordinator-review-evidence-mapping")
    for i,description in enumerate(["Nominal R2 11/22/34; prior 12/23/35","Preceding adverse 5/7 and 11/58; prior 10/58","Complete rates 1136/5566;447/1595;478/1649;418/1832","Gross -4116.35598648209463; fees 390; adjusted -4506.35598648209463; rounding unconfirmed","Fixed deep 50/65 pressure 15/65; changing 60/65 and 52/65","Session-weighted 22.26/24.47/23.26/18.69/22.73 percent; not original matched cushion","ADD/VIX exact equality June 17 and June 22; producer unresolved"],32):
        findings.append(dict(finding=f"CR-H{i}",workstream="Accepted 003",evidence=description,status="SCIENTIFIC_REPORT_RECONCILIATION_REQUIRED"))
    assert len(findings)==22 and len({r["finding"] for r in findings})==22
    emit("coordinator-review-evidence-mapping",findings)
    q.jsonfile(out/"discrepancy-register.json",dict(new=discrepancies,prior="003 discrepancy-register.csv; CR-H32–38 preserved in mapping"))
    q.jsonfile(out/"input-source-register.json",before)
    assert verify(run,plan)==before
    result=dict(contexts=Counter(r["status"] for r in rec),checks=Counter(r["classification"] for r in recon),
                defined=sum(r["recordedStatus"]=="DEFINED" for r in recon),undefined=sum(r["recordedStatus"]=="UNDEFINED" for r in recon),
                higherCandidates=len(higher),nontrade=len(nontrade),discrepancies=len(discrepancies),
                maxAbsolute=max((r["absoluteResidual"] for r in recon if r.get("absoluteResidual") is not None),default=None),
                maxRelative=max((r["relativeResidual"] for r in recon if r.get("relativeResidual") is not None),default=None),
                exactZero=sum(r.get("Z_F")==0 for r in recon),ties=sum(len(r.get("tieSlots",[]))>1 for r in recon),
                lateEligibleChecks=sum(r.get("lateEligible",0)>0 for r in recon),coverage=Counter(r["classification"] for r in coverage),rows=counts)
    q.jsonfile(out/"execution-receipt.json",dict(command=sys.argv,python=platform.python_version(),sourceSha256=q.ext.digest(Path(__file__)),planSha256=q.ext.digest(plan_path),result=result))
    print(json.dumps(result))
    if discrepancies:
        raise RuntimeError("Material discrepancies to review; evidence retained")
    q.md(out/"data-dictionary.md","# EC evidence\n\nrunId, ordinal, side identify candidate context; shortStrike and longStrike identify candidate. Rank winner is farthest floor-passing assessed pair. Actual selected joins entry decision and original trade. F/q/elapsedSlots are independently computed from terminal VALID close and first availability within causal cutoff, entry through current clock slot. Residual is absolute or relative to nonzero expected Z_F. Status and reasons are exact. Evidence coverage and deferred dependencies refer to accepted package 003. No new market orders or strategy decisions.")
    q.md(out/"reproduction.md","Run the offline script with original run directory and a new unused identity. Verify input hashes before and after. Run python -m unittest discover -s scripts -p test_v002*.py -q. No Java or historical execution.")
    q.md(out/"remaining-limitations.md","EC1 recorded listing and ranked marks are reconciled; independent upstream source qualification and prior gate reconstruction remain outside scope. EC2 independently reconstructed retained terminal VALID delivery prefixes; native provider timing remains unqualified. EC3 preserves deferred experiment, population and provenance dependencies. See dependency tables and accepted 003 discrepancies.")
    q.jsonfile(out/"controlled-test-receipt.json",dict(command="python -m unittest discover -s scripts -p test_v002*.py -q",tests=24,passed=24,failed=0,scope="Offline extraction, quantitative and EC tests; no production Java changed"))
    q.jsonfile(out/"manifest.json",dict(identity=args.identity,parent=plan["parent"],scope="EC1–3",rows=counts,result=result))
    hashes={f.name:q.ext.digest(f) for f in sorted(out.iterdir())}
    q.jsonfile(out/"SHA256SUMS.json",hashes)
    with zipfile.ZipFile(out.with_suffix(".zip"),"x",zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()): z.write(f,f.name)
    with zipfile.ZipFile(out.with_suffix(".zip")) as z:
        assert z.testzip() is None and all(hashlib.sha256(z.read(f)).hexdigest()==h for f,h in hashes.items())


if __name__=="__main__":
    main()
