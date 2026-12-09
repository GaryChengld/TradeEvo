"""Confined evaluation of one sealed IR010 condition."""
from fractions import Fraction
from pathlib import Path
import sys

from .artifacts import canonical, sha, strict_json
from .census_contract import digest
from .evaluation import MODEL_PAIRS, evaluate, inference, losses, paired, population, strata
from .evaluation_worker import serialize
from .sandbox import restrict
from .worker import denial_probes


def counts(population):
    july = sum(7<=int(day[5:7])<=9 for day in population)
    october = sum(int(day[5:7])>=10 for day in population)
    return {"dates":len(population),"clocks":sum(map(len,population.values())),
            "july_dates":july,"october_dates":october,"floor_met":len(population)>=60 and min(july,october)>=20}


def protocol(payload):
    rows = payload["forecasts"]
    realized = payload["labels"]
    paths = {(r["day"],r["minute"],r["side"]):r for r in realized}
    if len(paths)!=len(realized):
        raise ValueError("duplicate joint path")
    opening = {(day,minute):value for day,minute,value in payload["opening"]}
    if len(opening)!=len(payload["opening"]):
        raise ValueError("duplicate cohort key")
    all_models = ("REF","REF-ALL","R0","R1","R2")
    families = {mode:counts(population(rows,paths,all_models,minimum))
                for mode,minimum in (("six_clock",6),("any_clock",1))}
    comparisons = {}
    for name,(a,b) in MODEL_PAIRS.items():
        primary = evaluate(rows,realized,name,opening=payload["opening"])
        any_clock = population(rows,paths,(a,b),1)
        dates = list(losses(any_clock,a,b).values())
        estimate = paired(dates)
        identity = f'{name}/{rows[0]["profile"]}/{rows[0]["limit"]}/1'
        comparison = counts(any_clock)
        band = inference(dates,identity,5,Fraction(1,40),Fraction(39,40)) if estimate is not None else None
        comparisons[name] = {"six_clock":primary,
                             "any_clock":{**comparison,"estimate":estimate,"bootstrap":band,"status":"DESCRIPTIVE",
                                          "strata":strata(any_clock,opening,a,b)}}
    return {"seal":payload["seal"],"condition":payload["condition"],"all":families,"comparisons":comparisons}


def run(source, output, expected, probes):
    source,output = Path(source),Path(output)
    restrict([source],output)
    payload = source.read_bytes()
    if sha(payload)!=expected:
        raise ValueError("sealed evaluation input digest differs")
    request = strict_json(payload)
    if (set(request)!={"schema","seal","condition","forecasts","labels","opening"}
            or request["schema"]!="IRACS-IR010-EVAL-INPUT-0.1"):
        raise ValueError("unexpected protocol envelope")
    digest(request["seal"])
    with (output/"protocol.jsonl").open("xb") as stream:
        stream.write(canonical(serialize(protocol(request))))
    print(denial_probes(probes))


if __name__=="__main__":
    run(sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4:])
