"""Build MR006-S01 summaries from the validated generated replay."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid4
from xml.etree import ElementTree

from pattern_discovery.sources import dataset
from phase1.data import clock
from phase1.reporting import write_json
from post_open.source import RUN_ID, read_bytes, read_json
from signal_experiments.metrics import Blocks, signal_summary
from summarize_morning import csv_rows
from realistic_exit.book_report import summarize
from realistic_exit.charts import gallery
from realistic_exit.opportunities import accumulate, summarize_changes, tally_days
from realistic_exit.source import OUTPUT, PREREG, frozen, hashes, parent_input

MODULES = ("source.py","opportunities.py","book_report.py","charts.py")


def trim(outcome):
    return {k:outcome[k] for k in ("net_pnl_dollars","exit_second","reason","mae_dollars","mfe_dollars","hold_minutes")} if outcome else None


def run(ident):
    if not RUN_ID.fullmatch(ident):
        raise ValueError("expected a replay run ID")
    root = OUTPUT/"runs"/ident
    manifest = root/"replay-manifest.json"
    input_hash = sha256(read_bytes(manifest)).hexdigest()
    replay = read_json(manifest)
    cfg, spec = frozen()
    settings,_,parent,_,_,_,_,old_hash = parent_input()
    dates = replay["opened_dates"]
    if (replay["status"]!="completed" or replay["run_id"]!=ident or replay["study"]!="MR006-S01"
            or replay["preregistration_commit"]!=PREREG or replay["preregistration_sha256"]!=spec
            or replay["mr005_sha256"]!=old_hash or not set(dates).issubset(parent["days"])):
        raise ValueError("expected a fingerprinted replay of approved opened dates")
    now = datetime.now(timezone.utc)
    run_id = now.strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10]
    out = root/"analysis"/run_id
    out.mkdir(parents=True)
    src = hashes(__file__,MODULES)
    state = {"status":"started","study":"MR006-S01","run_id":ident,"analysis":run_id,
             "opened_dates":dates,"replay_sha256":input_hash,"source_sha256":src,
             "preregistration_commit":PREREG}
    file = out/"manifest.json"
    write_json(file,state)
    print(f"MR006-S01 analysis {run_id} {out}",flush=True)
    try:
        opportunity, signal, books, trades, anchored = [],[],[],[],[]
        changes, comparators, event_values = defaultdict(Counter),defaultdict(Counter),defaultdict(list)
        for i, day in enumerate(dates,1):
            data,hash_ = dataset(root/"replay-days"/(day+".jsonl.gz"))
            if hash_!=replay["dates"][day]["sha256"] or len(data)!=1:
                raise ValueError("replay day failed checksum")
            d = data[0]
            accumulate(d["candidates"],d["zones"],cfg,event_values,changes,comparators)
            opportunity.extend(d["opportunity_days"])
            signal.extend(d["signal_days"])
            books.extend(d["book_days"])
            for t in d["trade_records"]:
                reduced = {k:t[k] for k in ("day","variant","side","spread","policy_key","clock","pricing","cap",
                                           "entry","resolved","risk")}
                trades.append({**reduced,"outcome":trim(t["outcome"]),"gamma":t.get("gamma",{})})
            for r in d["same_entries"]:
                r["old_event"] = {"net_pnl_dollars":r["old_event"]["net_pnl_dollars"]} if r["old_event"] else None
                r["event"] = trim(r["event"])
                anchored.append(r)
            if i%25==0 or i==len(dates):
                print(f"{i}/{len(dates)} approved dates aggregated",flush=True)
        blocks = Blocks(dates)
        opportunity_stats = tally_days(opportunity)
        turnover,comparer,distributions = summarize_changes(changes,comparators,event_values)
        del event_values
        stats = []
        for tag, *_ in cfg["policies"]:
            stats += [{"policy_key":tag,**r} for r in signal_summary([v for v in signal if v["policy_key"]==tag],blocks)]
        del signal
        result,risk,fixed,fixed_delta,changes = summarize(books,trades,anchored,blocks,settings,clock(cfg["core_end"]))
        payload = (("opportunity-availability",opportunity_stats),("opportunity-turnover",turnover),
                   ("candidate-payoffs",distributions),("strict-stop-audit",comparer),("signal-identification",stats),
                   ("chronological-books",result),("afternoon-risk",risk),("fixed-entry",fixed),
                   ("fixed-entry-contrasts",fixed_delta),("chronological-contrasts",changes),
                   ("opportunity-dates",opportunity))
        for name, values in payload:
            csv_rows(out,name+".csv",values)
        fig = out/"charts"
        fig.mkdir()
        gallery(fig,books,opportunity_stats)
        for p in fig.glob("*.svg"):
            ElementTree.parse(p)
        if src!=hashes(__file__,MODULES) or sha256(read_bytes(manifest)).hexdigest()!=input_hash:
            raise ValueError("source or replay changed during aggregation")
        state.update(status="completed",book_rows=len(result),charts=len(list(fig.glob("*.svg"))),
                     outputs_sha256={p.relative_to(out).as_posix():sha256(read_bytes(p)).hexdigest()
                                     for p in out.rglob("*") if p.is_file() and p!=file})
    except BaseException as error:
        state.update(status="failed",error=str(error))
        raise
    finally:
        state["finished_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(file,state)
    print(f"Completed MR006-S01 analysis {run_id}",flush=True)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("replay")
    run(cli.parse_args().replay)
