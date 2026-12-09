"""Complete isolated Package B walk-forward using invented prices only."""
import argparse
from datetime import date, timedelta
from pathlib import Path
import sys

from iracs.artifacts import canonical, sha
from iracs.calendar import CLOCKS, Session
from iracs.census_contract import AVAILABILITY, delay_configuration
from iracs.data import PRIMARY, validate
from iracs.features import build
from iracs.pipeline import decide_session
from iracs.provision import _run_role, run_support
from iracs.release import Journal
from iracs.risk_values import labels
from iracs.runtime import preflight
from iracs.storage_recovery import native_storage
from iracs.support import project
from iracs.value_release import ValueJournal
from synthetic_census import observations


def walk(root):
    preflight()
    native_storage(Path("/home/gary/iracs-data"))
    if root.parent != Path("/home/gary/iracs-data/work"):
        raise ValueError("synthetic run requires persistent private scratch storage")
    root.mkdir(mode=0o700)
    dates = tuple((date(2000,7,1)+timedelta(days=i+30*(i>=62))).isoformat() for i in range(66))
    support = Journal(root/"support", dates, delay_configuration(), PRIMARY, sha(b"synthetic-value-walk-0.1"))
    values = ValueJournal(root/"value",support)
    roles = root/"roles"
    decoys = [root/x for x in ("current-values","future-values","risk-archive-decoy")]
    for p in decoys:
        p.write_text("invented decoy")
    forecast = []
    realized = []
    opening = []
    quantiles = 0
    for i,day in enumerate(dates):
        rows,vix = observations(i)
        session = Session(day)
        aid, availability = decide_session(support,day,[build(validate(session,m,rows,vix)) for m in CLOCKS],roles)
        dec = values.prediction(day,availability,aid,roles,probes=decoys if i in (0,65) else ())
        if i in (0,65):
            values = ValueJournal(root/"value",support)
            assert values.prediction(day,availability,aid,roles) == dec
        end = validate(session,session.close,rows,vix)
        projected = canonical(project(end))
        path = root/(day+".json")
        path.write_bytes(projected)
        support.open_support(day,lambda:run_support(root,path.name,dates,{path.name:sha(projected)},day,roles)[1])
        assert values.open(day,lambda:labels(end,sha(canonical(rows))))
        if i == 65:
            def forbidden():
                raise AssertionError("committed value OPEN must be reused")
            values.open(day,forbidden)
        support.release(day)
        tip = values.release(day)
        if i >= 60:
            prior = values.receipt(day,"DECIDE")[1]["payload"]["predictions"]
            predictions = values.artifact(day,"predictions",prior)
            opening.extend([day, mark["minute"], mark["opening_complete"]] for mark in
                           support._artifact(day,"availability",availability,AVAILABILITY))
            forecast.extend(p for p in predictions if p["pool"]=="SHARED")
            realized.extend(values.artifact(day,"values",values.receipt(day,"OPEN")[1]["payload"]["values"]))
            quantiles += sum(p["quantiles"]["H120"]["90"]["state"]=="SUPPORTED" for p in predictions)
    assert quantiles
    env = {"schema":"IRACS-EVAL-INPUT-0.1","tip":tip,"comparison":"C1","forecasts":forecast,"labels":realized,
           "opening":opening}
    _, outcomes = _run_role("iracs.evaluation_worker",env,[],roles,"evaluation.jsonl",decoys)
    assert outcomes[0]["result"]["status"]=="INCONCLUSIVE"
    result = {"value_tip":tip,"support_tip":support._receipt(dates[-1],"RELEASE")[0],
              "evaluation":sha(canonical(outcomes)),"quantiles":quantiles,"dates":len(dates)}
    (root/"reproduction.json").write_bytes(canonical(result))
    print(canonical(result).decode().strip(),flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    walk(parser.parse_args().root)
