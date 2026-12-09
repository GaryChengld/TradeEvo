"""Independent synthetic-only oracle. Does not import the production evaluator."""
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

LEVELS = (80,90)
HORIZONS = ("H15","H30","H60","H120")
SIDES = ("CCS","PCS")
CELLS = [(s,h,p) for s in SIDES for h in HORIZONS for p in LEVELS]
PAIRS = {"C1":("R0","REF"),"C2":("R1","R0"),"C3":("R2","R1"),"C4":("REF","REF-ALL")}
ALL = ("REF","REF-ALL","R0","R1","R2")


def average(values):
    values = list(values)
    return math.fsum(values)/len(values)


def equal(official, expected):
    if expected is None:
        assert official is None
    elif isinstance(expected,float):
        assert math.isclose(float(official),expected,abs_tol=2e-12,rel_tol=2e-12),(official,expected)
    else:
        assert official==expected,(official,expected)


def draw_blocks(n,length,identity):
    seed = f"IRACS-VALIDATION-0.2|IRACS-IR009-20261209|{identity}|{n}|{length}|".encode()
    limit = n-length+1
    accepted = (1<<256)//limit*limit
    i = 0
    for _ in range(10000):
        blocks = []
        while len(blocks)*length<n:
            token = int(sha256(seed+i.to_bytes(8,"big")).hexdigest(),16)
            i += 1
            if token<accepted:
                blocks.append((token%limit,min(length,n-length*len(blocks))))
        yield blocks


def central(samples, lower, upper):
    sample = sorted(samples)
    return sample[math.floor(lower*(len(sample)-1))],sample[math.ceil(upper*(len(sample)-1))]


def population(data, models, minimum):
    forecasts,labels = data
    by_date = defaultdict(list)
    for day,minute in sorted(labels):
        observed = labels[day,minute]
        predicted = forecasts[day,minute]
        if (any(predicted[m,s]["state"]!="SUPPORTED" for m in models for s in SIDES)
                or any(observed[s]["horizons"][h]["state"]!="COMPLETE" for s in SIDES for h in HORIZONS)):
            continue
        by_date[day].append((predicted,observed))
    return {d:rows for d,rows in by_date.items() if len(rows)>=minimum}


def loss_matrix(pop, a, b, points=False):
    def loss(y,q,p):
        return (q-y)*(100-p)/100 if q>y else (y-q)*p/100
    matrix = []
    for rows in pop.values():
        cells = []
        for s,h,p in CELLS:
            means = []
            for model in (a,b):
                values = []
                for pred,obs in rows:
                    value = obs[s]["horizons"][h]
                    q = float(pred[model,s]["quantiles"][h][str(p)]["bp"])
                    y = float(value["bp"])
                    if points:
                        q *= float(obs[s]["anchor"])/10000
                        y = float(value["mae"])
                    values.append(loss(y,q,p))
                means.append(average(values))
            cells.append(tuple(means))
        matrix.append(cells)
    return matrix


def score(matrix):
    if not matrix:
        return None
    a = [math.fsum(row[i][0] for row in matrix) for i in range(len(CELLS))]
    b = [math.fsum(row[i][1] for row in matrix) for i in range(len(CELLS))]
    return None if 0 in b else average(1-x/y for x,y in zip(a,b))


def risk_bounds(data,identity,length,unadjusted):
    n = len(data)
    blocks = {(start,size):list(zip(*[
        (math.fsum(data[j][i][0] for j in range(start,start+size)),
         math.fsum(data[j][i][1] for j in range(start,start+size))) for i in range(len(CELLS))]))
        for start in range(n-length+1) for size in {length,n%length or length}}
    valid = []
    zero = 0
    for sample in draw_blocks(n,length,identity):
        groups = [blocks[span] for span in sample]
        sums = [[math.fsum(block[side][i] for block in groups) for i in range(len(CELLS))] for side in (0,1)]
        if 0 in sums[1]:
            zero += 1
        else:
            valid.append(average(1-a/b for a,b in zip(*sums)))
    alpha = Fraction(1,40) if unadjusted else Fraction(1,60)
    return None if zero else central(valid,alpha,1-alpha),zero


def calibration(pop,model,identity,level):
    by_cell = {}
    nominal = []
    for s in SIDES:
        for h in HORIZONS:
            days = []
            for rows in pop.values():
                events = []
                for pred,obs in rows:
                    forecast = pred[model,s]
                    q = forecast["quantiles"][h][str(level)]
                    y = obs[s]["horizons"][h]
                    first = Fraction(y["mae"])*Fraction(q["anchor"])
                    second = Fraction(q["mae"])*Fraction(obs[s]["anchor"])
                    inc,strict = first<=second,first<second
                    difference = max(0,float(y["bp"])-float(q["bp"]))
                    wrong = (inc,strict)!=(float(y["bp"])<=float(q["bp"]),float(y["bp"])<float(q["bp"]))
                    events.append((inc,strict,wrong,difference,
                                   difference/float(q["bp"]) if float(q["bp"]) else None))
                    nominal.append(q["rank"]/(forecast["n"]+1))
                days.append(events)
            by_cell[s,h] = days
    def summarize(events, identity):
        if len(events)<5:
            return {"status":"INSUFFICIENT_SUPPORT","dates":len(events)}
        inclusives = [average(event[0] for event in day) for day in events]
        strict = average(average(event[1] for event in day) for day in events)
        score = average(inclusives)
        if min(inclusives)==max(inclusives):
            band = score,score
        else:
            n = len(inclusives)
            group_sums = {(start,length):math.fsum(inclusives[start:start+length])
                          for start in range(n-4) for length in {5,n%5 or 5}}
            boot = [math.fsum(group_sums[k] for k in sample)/n for sample in draw_blocks(n,5,identity)]
            band = central(boot,Fraction(1,40),Fraction(39,40))
        floor = average(nominal)-.05
        status = ("UNDERSTATED" if band[1]<floor else "SUSPECTED" if score<floor else
                  "OVERSTATED" if band[0]>floor+.10 else "ADEQUATE")
        lost = [[r[3] for r in day if not r[0]] for day in events]
        relative = [[r[4] for r in day if not r[0] and r[4] is not None] for day in events]
        return {"status":status,"dates":len(events),"inclusive":score,"strict":strict,"interval":band,
                "exceedance_count":sum(map(len,lost)),"relative_exceedance_count":sum(map(len,relative)),
                "exceedance_bp":average(average(d) for d in lost if d) if any(lost) else None,
                "relative_exceedance":average(average(d) for d in relative if d) if any(relative) else None,
                "boundary_disagreements":sum(r[2] for day in events for r in day)}
    aggregate = [sum(bucket,[]) for bucket in zip(*by_cell.values())]
    return {"aggregate":summarize(aggregate,identity+"/ALL"),
            "cells":{s+"_"+h:summarize(rows,identity+"/"+s+"/"+h) for (s,h),rows in by_cell.items()}}


def compare_values(observed,expected):
    if isinstance(expected,dict):
        for key,value in expected.items():
            compare_values(observed[key],value)
    elif isinstance(expected,(list,tuple)):
        for official,independent in zip(observed,expected,strict=True):
            compare_values(official,independent)
    else:
        equal(observed,expected)


def verdict(name, population, point, bands, tail, controls):
    if name=="C4":
        return "DESCRIPTIVE",None
    if min(population[1:])<20 or population[0]<60:
        return "INCONCLUSIVE","INSUFFICIENT_SUPPORT"
    if point is None:
        return "INCONCLUSIVE","DEGENERATE_REFERENCE"
    if bands[5] is None:
        return "INCONCLUSIVE","DEGENERATE_RESAMPLES"
    lo,hi = bands[5]
    if hi<0:
        return "FAIL","HARM"
    a,b = tail
    if (point>=.02 and lo>0 and bands[10] and bands[10][0]>0 and
            all(x is not None and x>0 for x in controls) and a["status"]!="UNDERSTATED"
            and a["inclusive"]>=b["inclusive"]-.03):
        return "PASS",None
    return ("FAIL","NO_PRACTICAL_BENEFIT") if hi<.02 else ("INCONCLUSIVE","GUARD_OR_PRECISION")


def audit(payload, report):
    forecasts,labels = defaultdict(dict),defaultdict(dict)
    for row in payload["forecasts"]:
        forecasts[row["day"],row["minute"]][row["model"],row["side"]] = row
    for row in payload["labels"]:
        labels[row["day"],row["minute"]][row["side"]] = row
    data = forecasts,labels
    compare = {}
    for name,(a,b) in PAIRS.items():
        for key,minimum in (("six_clock",6),("any_clock",1)):
            observed = report["comparisons"][name][key]
            pop = population(data,(a,b),minimum)
            matrix = loss_matrix(pop,a,b)
            score_value = score(matrix)
            july = {day:rows for day,rows in pop.items() if 7<=int(day[5:7])<=9}
            octo = {day:rows for day,rows in pop.items() if int(day[5:7])>=10}
            assert len(pop)>=60 and min(len(july),len(octo))>=20
            compare_values(observed,{"dates":len(pop),"clocks":sum(map(len,pop.values())),
                                     "july_dates":len(july),"october_dates":len(octo),"estimate":score_value})
            identity = f'{name}/B/{payload["forecasts"][0]["limit"]}/{minimum}'
            if key=="any_clock":
                band,zero = risk_bounds(matrix,identity,5,True) if score_value is not None else (None,0)
                if score_value is not None:
                    compare_values(observed["bootstrap"],{"interval":band,"degenerate":zero})
                continue
            bounds = {}
            if score_value is not None:
                for block in (5,10):
                    band,zero = risk_bounds(matrix,identity,block,name=="C4")
                    compare_values(observed["bootstrap"][str(block)],{"interval":band,"degenerate":zero})
                    bounds[block] = band
            tail = []
            for model in (a,b):
                for level in (50,80,90):
                    independent = calibration(pop,model,identity+f"/{model}/{level}",level)
                    compare_values(observed["calibration"][model][str(level)],independent)
                    if level==90:
                        tail.append(independent["aggregate"])
            points = score(loss_matrix(pop,a,b,True))
            theta_j,theta_o = score(loss_matrix(july,a,b)),score(loss_matrix(octo,a,b))
            theta_all = score(loss_matrix(population(data,ALL,6),a,b))
            compare_values(observed,{"points":points,"period_estimates":[theta_j,theta_o],"all":theta_all})
            status,reason = verdict(name,[len(pop),len(july),len(octo)],score_value,bounds,tail,
                                    [points,theta_j,theta_o,theta_all])
            compare_values(observed,{"status":status,"reason":reason})
            compare[name] = (score_value,status,reason)
    for key,minimum in (("six_clock",6),("any_clock",1)):
        pop = population(data,ALL,minimum)
        compare_values(report["all"][key],{"dates":len(pop),"clocks":sum(map(len,pop.values()))})
    return compare


def verify(root):
    if root.parent!=Path("/home/gary/iracs-data/work") or not root.name.startswith("ir010-synthetic-"):
        raise ValueError("independent oracle is synthetic only")
    proof = json.loads((root/"verification.json").read_bytes())
    finished = json.loads((root/"evaluation"/proof["report"]/"records.jsonl").read_bytes())
    observed = {}
    for output in sorted(root.glob("roles/iracs-role-*/output/protocol.jsonl")):
        payload = json.loads((output.parents[1]/"input.json").read_bytes())
        assert all(row["day"].startswith("2001-") for row in payload["forecasts"])
        condition = payload["condition"]
        assert condition not in observed
        observed[condition] = audit(payload,finished["conditions"][condition])
        print(condition,observed[condition],flush=True)
    base = observed.pop("PRIMARY_1.00")
    for condition,cases in observed.items():
        for comparison,(estimate,_,reason) in cases.items():
            prior = base[comparison][0]
            if reason=="INSUFFICIENT_SUPPORT":
                expected = reason
            elif prior is None or estimate is None or reason in ("DEGENERATE_REFERENCE","DEGENERATE_RESAMPLES"):
                expected = "UNAVAILABLE"
            elif ((prior*estimate<=0) or (min(prior,estimate)<.02<=max(prior,estimate))):
                expected = "CONFIGURATION-SENSITIVE"
            else:
                expected = "CONFIGURATION-ROBUST"
            equal(finished["sensitivity"][condition][comparison],expected)
    assert len(observed)==3
    print("Independent protocol reproduction passed for all four conditions.",flush=True)


if __name__=="__main__":
    verify(Path(sys.argv[1]))
