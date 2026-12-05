"""Replay the committed MR006-S01 exit study on previously opened generated sessions."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid4

from formation_diagnosis.source import artifact, group_dates
from pattern_discovery.sources import jsonlines
from phase1.pricing import Calculator, git
from phase1.reporting import write_json
from post_open.source import read_bytes
from run_morning import REPO
from signal_experiments.source import stream
from realistic_exit.policy import Policy
from realistic_exit.replay import interpret
from realistic_exit.source import OUTPUT, PREREG, frozen, hashes, parent_input

FILES = ("source.py","policy.py","valuation.py","replay.py")


def worker(args):
    date,profile,rows,features,old,settings,parent,study,policies,calc,out = args
    keys = ("variant","side","spread","policy","clock","pricing","cap")
    archived = defaultdict(list)
    for r in old:
        archived[tuple(r[k] for k in keys)].append(r)
    records, counts = interpret(date,profile,rows,features,settings,parent,study,policies,calc,archived)
    file = out/(date+".jsonl.gz")
    jsonlines(file,[records])
    return date,{"sha256":sha256(read_bytes(file)).hexdigest(),**counts,
                 **{name:len(v) for name,v in records.items()}}


def run(days,workers):
    study,prereg = frozen()
    cfg,source,parent,audit,_,patterns,mr005,prior_hash = parent_input()
    if OUTPUT.resolve()!=OUTPUT or git(REPO,"merge-base",study["reference"],"HEAD")!=study["reference"]:
        raise ValueError("expected the authorized output directory and branch revision")
    dates = sorted(set(days)) if days else parent["days"]
    if not set(dates).issubset(parent["days"]):
        raise ValueError("date outside the opened archive")
    archive = group_dates(artifact(mr005,"trade-ledger.jsonl.gz"))
    policies = [Policy(*p) for p in study["policies"]]
    now = datetime.now(timezone.utc)
    ident = now.strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10]
    out = OUTPUT/"runs"/ident
    destination = out/"replay-days"
    destination.mkdir(parents=True)
    src = hashes(__file__,FILES)
    m = {"status":"started","study":"MR006-S01","run_id":ident,"reference":study["reference"],
         "preregistration_commit":PREREG,"preregistration_sha256":prereg,"source_sha256":src,
         "opened_dates":dates,"mr005":mr005["run_id"],"mr005_sha256":prior_hash,
         "created_utc":now.isoformat()}
    file = out/"replay-manifest.json"
    write_json(file,m)
    print(f"MR006-S01 replay {ident} {out}",flush=True)
    try:
        calc = Calculator(REPO,out/"java-classes")
        if calc.fingerprints!=parent["calculator"]["fingerprints"]:
            raise ValueError("production calculator differs from the approved source")
        m["calculator"] = {"revision":calc.revision,"fingerprints":calc.fingerprints,"java":calc.java_version,
                           "dependencies":calc.dependency_fingerprints}
        jobs = ((date,profile,rows,features,archive[date],cfg,parent["pricing_config"],study,policies,calc,destination)
                for date,profile,rows,_,features in stream(source,parent,audit,patterns,cfg,dates))
        verified = {}
        with ProcessPoolExecutor(max_workers=workers) as executor:
            for date,result in executor.map(worker,jobs):
                verified[date] = result
                if len(verified)%20==0 or len(verified)==len(dates):
                    print(f"{len(verified)}/{len(dates)} approved dates repriced and reconciled",flush=True)
        if hashes(__file__,FILES)!=src or frozen()[1]!=prereg or parent_input()[-1]!=prior_hash:
            raise ValueError("source or registered parameters changed during the replay")
        m.update(status="completed",dates=verified)
    except BaseException as error:
        m.update(status="failed",error=str(error))
        raise
    finally:
        m["finished_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(file,m)
    print(f"Completed MR006-S01 replay {ident}",flush=True)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--day",action="append")
    cli.add_argument("--workers",type=int,default=5,choices=range(1,9))
    arg = cli.parse_args()
    run(arg.day,arg.workers)
