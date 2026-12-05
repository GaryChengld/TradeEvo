"""Analyze opportunity formation and failure after the completed pricing replay."""

import argparse
from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid4
from xml.etree import ElementTree

from feature_analysis.association import quantiles
from feature_analysis.inputs import segment
from pattern_discovery.sources import dataset, jsonlines
from pattern_discovery.stats import holm
from phase1.data import clock
from phase1.pricing import git
from phase1.reporting import write_json
from post_open.source import RUN_ID, read_bytes, read_json
from run_morning import REPO
from signal_experiments.metrics import Blocks
from signal_experiments.source import stream
from summarize_morning import csv_rows
from formation_diagnosis import audit, charts, confirmation, describe, friction_report, structure
from formation_diagnosis.source import OUTPUT, REFERENCE, artifact, fingerprints, group_dates, previous
from pattern_discovery.pricing_clock import market_grid

SOURCES = ("source.py","audit.py","charts.py","confirmation.py","describe.py","friction_report.py","structure.py","friction.py")


def observed_only(contexts, future, blocks):
    rows = []
    for side in ("PUT","CALL"):
        for name in structure.SEQUENCES:
            for h in map(str,structure.HORIZONS):
                groups = defaultdict(lambda: [[],[]])
                unknown, missing = 0,0
                for (day,t), payload in contexts.items():
                    flag = payload["families"][name]
                    path = future[day,t].get(h)
                    unknown += flag is None
                    missing += path is None
                    if flag is not None and path:
                        groups[day,segment(t)][0 if flag else 1].append(structure.signed(path,side))
                effects = {}
                for field in ("signed_return_bp","adverse_bp","favorable_bp"):
                    days = defaultdict(list)
                    for (day,_),(a,b) in groups.items():
                        if a and b:
                            days[day].append(sum(r[field] for r in a)/len(a)-sum(r[field] for r in b)/len(b))
                    effects[field] = blocks.paired({d:sum(v)/len(v) for d,v in days.items()})
                rows.append({"side":side,"event":name,"horizon":h,"scheduled":len(contexts),"unknown_tag":unknown,
                             "missing_horizon":missing,"tagged":sum(len(a) for a,_ in groups.values()),
                             "reference":sum(len(b) for _,b in groups.values()),
                             **effects["signed_return_bp"],"outcomes":effects})
    holm([r for r in rows if r["horizon"]=="30"])
    return rows


def friction_inputs(ident, mr005):
    if not RUN_ID.fullmatch(ident):
        raise ValueError("expected a completed MR006 friction run ID")
    root = OUTPUT/"runs"/ident
    path = root/"friction-manifest.json"
    raw = read_bytes(path)
    m = read_json(path)
    if m["stage"]!="friction" or m["status"]!="completed" or m["run_id"]!=ident or m["mr005"]!=mr005["run_id"]:
        raise ValueError("invalid approved friction result")
    return root,m,sha256(raw).hexdigest()


def run(ident):
    config, clock_root, parent, audit_manifest, parent_zones, patterns, mr005 = previous()
    out_root, friction, prior_hash = friction_inputs(ident,mr005)
    if git(REPO,"merge-base",REFERENCE,"HEAD") != REFERENCE:
        raise ValueError("unexpected branch base")
    dates = friction["dates"]
    if not set(dates).issubset(parent["days"]):
        raise ValueError("expected approved opened dates")
    src = fingerprints(__file__,SOURCES)
    alerts = group_dates(artifact(mr005,"raw-alerts.jsonl.gz"))
    ledger = group_dates(artifact(mr005,"trade-ledger.jsonl.gz"))
    attempts = group_dates(r for r in artifact(mr005,"attempt-ledger.jsonl.gz") if not r["variant"].startswith("T-"))
    zones = group_dates({**r,"day":r["date"]} for r in parent_zones)
    now = datetime.now(timezone.utc)
    analysis = now.strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10]
    out = out_root/"diagnosis"/analysis
    out.mkdir(parents=True)
    m = {"stage":"diagnosis","status":"started","run_id":ident,"diagnosis":analysis,"dates":dates,
         "source_sha256":src,"friction_sha256":prior_hash,"created":now.isoformat()}
    path = out/"manifest.json"
    write_json(path,m)
    print(f"MR006 diagnosis {analysis} {out}",flush=True)
    try:
        contexts, forwards, curves, sequences, underlying, market = {},{},{},[],[],{}
        catch, slots, pop, confirmed, failures, friction_trades, friction_days, fixed = [],[],[],[],[],[],[],[]
        for day, profile, rows, index, features in stream(clock_root,parent,audit_manifest,patterns,config,dates):
            grid = market_grid(profile["observations"])
            ctx, fwd = structure.context_and_paths(grid,features)
            market[day] = [(r["at"],r["candle"]) for r in grid.values() if r["at"]<46800]
            contexts.update({(day,t):v for t,v in ctx.items()})
            forwards.update({(day,t):v for t,v in fwd.items()})
            for t in sorted(ctx):
                sequences.append({"day":day,"entry":t,**ctx[t]})
                underlying.extend({"day":day,"entry":t,"side":side,
                      "horizons":{h:structure.signed(v,side) for h,v in fwd[t].items()}} for side in ("PUT","CALL"))
            records, directional = audit.capture(day,rows,alerts[day],attempts[day],ledger[day],features,zones[day],config)
            catch.extend(records)
            slots.extend(directional)
            pop.extend(audit.population_rows(rows,ledger[day]))
            confirmed.extend(confirmation.observations(day,alerts[day],ctx,fwd,index,config))
            failures.extend(audit.failure_details(ledger[day],grid,ctx,parent["pricing_config"]))
            stored, checksum = dataset(out_root/"friction-days"/(day+".jsonl.gz"))
            if checksum!=friction["files"][day]["sha256"] or len(stored)!=1:
                raise ValueError("friction artifacts changed")
            records = stored[0]
            friction_trades.extend(records["trades"])
            friction_days.extend(records["books"])
            fixed.extend(records["fixed"])
            for r in records["curves"]:
                curves[day,r["entry"],r["side"]] = r["marks"]
            if len(market)%25==0 or len(market)==len(dates):
                print(f"{len(market)}/{len(dates)} opened dates diagnosed",flush=True)
        blocks = Blocks(dates)
        print("Reconciling coverage, sequence effects, payoff and pricing components",flush=True)
        captures = audit.summarize_capture(catch,slots)
        if len(dates)==148:
            for side in ("PUT","CALL"):
                exp = "E01" if side=="CALL" else "E02"
                expected = 1987 if side=="CALL" else 2153
                check = next(r for r in captures if r["variant"]==exp and r["clock"]=="0" and r["pricing"]=="baseline"
                             and r["cap"]==1 and r["scope"]=="primary" and r["unit"]=="exact_cell" and r["spread"] is None)
                if check["robust_universe"]!=expected:
                    raise ValueError("frozen MR005 robust universe was not reproduced")
        formation = describe.formation(pop,contexts,forwards,blocks)
        underlying_effects = observed_only(contexts,forwards,blocks)
        decomposition, interactions = friction_report.summarize(friction_days,friction_trades,fixed,blocks)
        for name,table in (("opportunity-capture",captures),("payoff-and-exits",describe.payoff(failures)),
                           ("formation",formation),("observed-structure-effects",underlying_effects),
                           ("population-and-forward-outcomes",describe.market_summary(pop,contexts,forwards)),
                           ("confirmation",confirmation.summary(confirmed,blocks)),
                           ("friction-components",decomposition),("friction-interactions",interactions)):
            csv_rows(out,name+".csv",table)
        for name,table in (("exact-opportunity-audit",catch),("directional-opportunity-audit",slots),
                           ("candidate-populations",pop),("causal-structure-sequences",sequences),
                           ("observed-directional-horizons",underlying),("confirmation-cells",confirmed),
                           ("archived-trade-diagnosis",failures)):
            jsonlines(out/(name+".jsonl.gz"),table)
        examples = charts.select([r for day in dates for r in ledger[day]],catch,pop,confirmed,contexts,config)
        write_json(out/"cases.json",examples)
        figures = out/"charts"
        figures.mkdir()
        for key,example in examples.items():
            if example is None:
                continue
            day = example["day"]
            sub = {t:item for (d,t),item in contexts.items() if d==day}
            vals = {(t,side):v for (d,t,side),v in curves.items() if d==day}
            chart = figures/(key+".svg")
            charts.render(chart,key,example,market[day],sub,zones[day],vals)
            ElementTree.parse(chart)
        if src!=fingerprints(__file__,SOURCES) or prior_hash!=friction_inputs(ident,mr005)[-1]:
            raise ValueError("diagnosis source or prior artifacts changed")
        m.update(status="completed",candidates=len(pop),captures=len(catch),directional=len(slots),
                 trades=len(failures),formations=len(sequences),confirmation_cells=len(confirmed),
                 charts=sum(v is not None for v in examples.values()),
                 outputs_sha256={p.relative_to(out).as_posix():sha256(read_bytes(p)).hexdigest()
                                 for p in out.rglob("*") if p.is_file() and p!=path})
    except BaseException as exc:
        m.update(status="failed",error=str(exc))
        raise
    finally:
        m["finished_utc"]=datetime.now(timezone.utc).isoformat()
        write_json(path,m)
    print(f"Completed MR006 diagnosis {analysis} with {m['charts']} case charts",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("friction_run")
    run(parser.parse_args().friction_run)
