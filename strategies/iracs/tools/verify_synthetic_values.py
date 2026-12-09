"""Independently reconstruct the synthetic run's label and prediction hashes."""
from datetime import date
from decimal import Decimal
from fractions import Fraction
import json
from pathlib import Path
import sys

from synthetic_census import observations
from iracs.artifacts import canonical, sha

HORIZONS = ("H15","H30","H60","H120","UNTIL_1545")
SIDES = ("CCS","PCS")


def text(number):
    return format(number.normalize(),"f") if number is not None else None


def independent_paths(day,index):
    source,_ = observations(index)
    by_minute = {int(r["time"][:2])*60+int(r["time"][3:])+5:r for r in source}
    source_id = sha(canonical(source))
    for start in range(600,720,5):
        spot = by_minute.get(start,{}).get("c")
        for side in SIDES:
            fields = {}
            for h,end in zip(HORIZONS,(start+15,start+30,start+60,start+120,945)):
                wanted = range(start+5,end+1,5)
                missing = [m for m in wanted if m not in by_minute]
                seen = [m for m in wanted if m in by_minute]
                if spot is None or not seen:
                    state,magnitude,minute = "UNKNOWN",None,None
                else:
                    state = "PARTIAL" if missing else "COMPLETE"
                    displacement = [max(0,by_minute[m]["h"]-spot if side=="CCS" else spot-by_minute[m]["l"])
                                    for m in seen]
                    magnitude = max(displacement)
                    minute = seen[displacement.index(magnitude)]
                exact = magnitude if state == "COMPLETE" else None
                fields[h] = {"state":state,"end":end,"missing":missing,"expected":len(wanted),"valid":len(seen),
                             "observedMae":text(Decimal(magnitude)) if magnitude is not None else None,
                             "mae":text(Decimal(exact)) if exact is not None else None,
                             "bp":repr((exact/spot)*10000) if exact is not None else None,
                             "timeToMae":minute-start if exact else None}
            yield {"schema":"IRACS-RISK-VALUES-0.1","day":day,"minute":start,"side":side,
                   "joint":sha(canonical(["IRACS-RISK-VALUES-0.1",day,start,"IRACS-DATA-0.2",source_id])),
                   "contract":"IRACS-DATA-0.2","source":source_id,"anchor":str(spot) if spot is not None else None,
                   "anchor_status":"AVAILABLE" if spot is not None else "BAR_MISSING","horizons":fields}


def independent_predictions(marks, past):
    for mark in marks:
        for d in mark["availability"]:
            keys = [x[:3] for x in d["selected"]]
            for side in SIDES:
                estimates = {}
                for h in HORIZONS:
                    rows = [past[(day,minute,side)] for day,minute,_ in keys]
                    order = (sorted(range(len(rows)),key=lambda i: (float(rows[i]["horizons"][h]["bp"]),i))
                             if all(r["horizons"][h]["state"]=="COMPLETE" for r in rows) else [])
                    entries = {}
                    for p in (50,80,90):
                        index = next((k for k in range(1,len(keys)+2)
                                      if Fraction(k,len(keys)+1)>=Fraction(p,100)),len(keys)+1)
                        e = {"rank":index if keys else None,"path":None,"joint":None,"bp":None,"mae":None,
                             "anchor":None,"state":"UNKNOWN"}
                        if index <= len(order):
                            j = order[index-1]
                            selected = rows[j]
                            e.update(path=keys[j],joint=selected["joint"],anchor=selected["anchor"],state="SUPPORTED",
                                     bp=selected["horizons"][h]["bp"],mae=selected["horizons"][h]["mae"])
                        entries[str(p)] = e
                    estimates[h] = entries
                yield {"schema":"IRACS-PREDICTION-0.1","day":mark["day"],"minute":mark["minute"],"side":side,
                       "inputDigest":mark["inputDigest"],"n":len(keys),"selected":keys,"quantiles":estimates,
                       **{k:d[k] for k in ("model","pool","profile","limit","state","reason","comparable_dates")}}


def one(directory):
    (target,) = [p for p in directory.iterdir() if not p.name.startswith(".quarantine-")]
    return target


def read(directory):
    artifact = one(directory)
    manifest = (artifact/"manifest.json").read_bytes()
    payload = (artifact/"records.jsonl").read_bytes()
    assert artifact.name==sha(manifest) and json.loads(manifest)["rowsSha256"]==sha(payload)
    return artifact.name,payload


def verify(root):
    if root.parent != Path("/home/gary/iracs-data/work") or not root.name.startswith("ir009-package-b-synthetic-"):
        raise ValueError("synthetic ledger only")
    support, values = one(root/"support"),one(root/"value")
    days = sorted(p.name for p in support.iterdir())
    assert len(days)==66 and all(date.fromisoformat(d).year==2000 for d in days)
    past = {}
    tip = None
    enough = 0
    for i,day in enumerate(days):
        paths = list(independent_paths(day,i))
        _, label_bytes = read(values/day/"values")
        assert sha(label_bytes)==sha(b"".join(canonical(r) for r in paths))
        _, mark_bytes = read(support/day/"availability")
        rows = sorted(independent_predictions([json.loads(r) for r in mark_bytes.splitlines()],past),
                      key=lambda r:tuple(r[k] for k in ("day","minute","side","model","pool","profile","limit")))
        prediction_id, prediction_bytes = read(values/day/"predictions")
        assert sha(prediction_bytes)==sha(b"".join(canonical(r) for r in rows))
        decide, receipt = read(values/day/"DECIDE")
        assert json.loads(receipt)["parent"]==tip and json.loads(receipt)["payload"]["predictions"]==prediction_id
        opened, receipt = read(values/day/"OPEN")
        assert json.loads(receipt)["parent"]==decide
        tip, receipt = read(values/day/"RELEASE")
        assert json.loads(receipt)["parent"]==opened
        enough += bool(any(r["state"]=="SUPPORTED" for r in rows))
        past.update({(r["day"],r["minute"],r["side"]):r for r in paths})
    metadata = json.loads((root/"reproduction.json").read_bytes())
    assert tip==metadata["value_tip"] and 0<enough<60
    (evaluation,) = root.glob("roles/iracs-role-*/output/evaluation.jsonl")
    payload = evaluation.read_bytes()
    report = json.loads(payload)
    evaluation_hash = sha(canonical([report]))
    assert evaluation_hash==metadata["evaluation"]
    result = report["result"]
    # Independently verify the verdict from the date support ceiling.
    assert result["dates"]<=enough and result["dates"]<60
    verdict = ("INCONCLUSIVE","INSUFFICIENT_SUPPORT")
    assert (result["status"],result["reason"])==verdict
    print(canonical({"label_artifacts":len(days),"prediction_artifacts":len(days),"tip":tip,
                     "days_with_any_quantiles":enough,"verdict":verdict,"evaluation":evaluation_hash}).decode().strip())


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
