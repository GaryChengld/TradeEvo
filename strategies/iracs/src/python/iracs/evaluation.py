"""Frozen IR009 scoring of immutable predictions, exercised on synthetic data."""
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from statistics import fmean

from .risk_values import SIDES, bp
from .support import HORIZONS

PROTOCOL = "IRACS-VALIDATION-0.2"
SEED = "IRACS-IR009-20261209"
DRAWS = 10000
PRIMARY_HORIZONS = HORIZONS[:4]
CELLS = tuple((s,h,p) for s in SIDES for h in PRIMARY_HORIZONS for p in (80,90))
MODEL_PAIRS = {"C1": ("R0","REF"), "C2": ("R1","R0"), "C3": ("R2","R1"), "C4": ("REF","REF-ALL")}
LOWER = Fraction(1,60)
UPPER = 1-LOWER


def draw_indices(n, block, identity, draws=DRAWS):
    if not 1 <= block <= n:
        raise ValueError("invalid bootstrap length")
    stream = f"{PROTOCOL}|{SEED}|{identity}|{n}|{block}|".encode("ascii")
    counter = 0
    choices = n-block+1
    end = 2**256 - 2**256 % choices
    for _ in range(draws):
        indexes = []
        while len(indexes) < n:
            value = int.from_bytes(sha256(stream+counter.to_bytes(8,"big")).digest(),"big")
            counter += 1
            if value < end:
                start = value % choices
                indexes.extend(range(start,start+block))
        yield indexes[:n]


def interval(sorted_values, lo, hi):
    top = len(sorted_values)-1
    lower, upper = lo * top, hi * top
    return sorted_values[lower.numerator//lower.denominator], sorted_values[-(-upper.numerator//upper.denominator)]


def pinball(y,q,p):
    residual = y-q
    return residual * (p/100 if residual >= 0 else p/100-1)


def theta(sums):
    if any(reference == 0 for _,reference in sums):
        return None
    return fmean((reference-challenger)/reference for challenger,reference in sums)


def paired(date_cells):
    return theta([(sum(row[i][0] for row in date_cells),sum(row[i][1] for row in date_cells))
                  for i in range(len(CELLS))]) if date_cells else None


def inference(date_cells, identity, block, lo=LOWER, hi=UPPER):
    if len(date_cells) < block:
        return {"interval":None,"degenerate":0,"reason":"INSUFFICIENT_SUPPORT"}
    n = len(date_cells)
    # Consecutive moving blocks. Truncation of the final block may select a
    # shorter prefix, so precompute that prefix with the same addition order.
    tail = n % block or block
    totals = {(start,length): [(sum(row[i][0] for row in date_cells[start:start+length]),
                               sum(row[i][1] for row in date_cells[start:start+length])) for i in range(len(CELLS))]
              for length in {tail,block} for start in range(n-block+1)}
    valid = []
    zero = 0
    for indices in draw_indices(n,block,identity):
        segments = [totals[(indices[i],min(block,n-i))] for i in range(0,n,block)]
        value = theta([(sum(row[i][0] for row in segments),sum(row[i][1] for row in segments))
                       for i in range(len(CELLS))])
        if value is None:
            zero += 1
        else:
            valid.append(value)
    return {"interval":None if zero else interval(sorted(valid),lo,hi), "degenerate":zero,
            "reason":"DEGENERATE_RESAMPLES" if zero else None}


def coverage_value(observed, spot, estimate):
    # Fraction products are exact, even beyond the ambient Decimal precision.
    left = Fraction(observed)*Fraction(estimate["anchor"])
    right = Fraction(estimate["mae"])*Fraction(spot)
    inclusive,strict = left <= right,left < right
    measured,predicted = bp(observed,spot),float(estimate["bp"])
    disagreement = (inclusive,strict) != (measured <= predicted, measured < predicted)
    return inclusive,strict,disagreement


def coverage_row(by_date, identity, nominal=28/31):
    dates = sorted(by_date)
    inclusive = [fmean(r[0] for r in by_date[d]) for d in dates]
    strict = [fmean(r[1] for r in by_date[d]) for d in dates]
    if len(dates) < 5:
        return {"status":"INSUFFICIENT_SUPPORT","dates":len(dates)}
    band = interval(sorted(fmean(inclusive[i] for i in indexes)
                           for indexes in draw_indices(len(dates),5,identity)),Fraction(1,40),Fraction(39,40))
    score = fmean(inclusive)
    status = ("UNDERSTATED" if band[1] < nominal-0.05 else "SUSPECTED" if score < nominal-0.05
              else "OVERSTATED" if band[0] > nominal+0.05 else "ADEQUATE")
    excess = [[r[3] for r in by_date[d] if not r[0]] for d in dates]
    relative = [[r[4] for r in by_date[d] if not r[0] and r[4] is not None] for d in dates]
    return {"status":status,"dates":len(dates),"inclusive":score,"strict":fmean(strict),"interval":band,
            "deficit":0.9-score,"exceedance_count":sum(map(len,excess)),
            "relative_exceedance_count":sum(map(len,relative)),
            "exceedance_bp":fmean(fmean(m) for m in excess if m) if any(excess) else None,
            "relative_exceedance":fmean(fmean(m) for m in relative if m) if any(relative) else None,
            "boundary_disagreements":sum(r[2] for d in dates for r in by_date[d])}


def verdict(total, july, october, estimate, limits, *, points=None, theta_j=None, theta_o=None,
            theta_all=None, lower10=None, tail_a=None, tail_b=None):
    if total < 60 or july < 20 or october < 20:
        return "INCONCLUSIVE","INSUFFICIENT_SUPPORT"
    if estimate is None:
        return "INCONCLUSIVE","DEGENERATE_REFERENCE"
    if limits is None:
        return "INCONCLUSIVE","DEGENERATE_RESAMPLES"
    lower,upper = limits
    if upper < 0:
        return "FAIL","HARM"
    tail = (tail_a and tail_b and tail_a.get("status") != "UNDERSTATED" and
            "inclusive" in tail_a and "inclusive" in tail_b and tail_a["inclusive"] >= tail_b["inclusive"]-0.03)
    guards = (lower,points,theta_j,theta_o,theta_all,lower10)
    if all(g is not None and g > 0 for g in guards) and estimate >= 0.02 and tail:
        return "PASS",None
    if upper < 0.02:
        return "FAIL","NO_PRACTICAL_BENEFIT"
    return "INCONCLUSIVE","GUARD_OR_PRECISION"


def population(rows, labels, models, minimum):
    marks = defaultdict(dict)
    for row in rows:
        if row["model"] not in models:
            continue
        mark = marks[row["day"],row["minute"]]
        key = row["model"],row["side"]
        if key in mark:
            raise ValueError("duplicate evaluation key")
        mark[key] = row
    expected = {(m,s) for m in models for s in SIDES}
    by_date = defaultdict(list)
    for (day,minute), forecasts in sorted(marks.items()):
        if set(forecasts) != expected:
            raise ValueError("incomplete scheduled prediction grid")
        paths = {s: labels[day,minute,s] for s in SIDES}
        if len({r["joint"] for r in paths.values()}) != 1:
            raise ValueError("inconsistent realized joint identity")
        if all(r["state"] == "SUPPORTED" for r in forecasts.values()) and all(
                row["horizons"][h]["state"] == "COMPLETE" for row in paths.values() for h in PRIMARY_HORIZONS):
            by_date[day].append((forecasts,paths))
    return {d: items for d,items in by_date.items() if len(items) >= minimum}


def losses(pop, a, b, points=False):
    result = {}
    for day,marks in pop.items():
        cells = []
        for side,horizon,level in CELLS:
            pair = [[],[]]
            for predictions,labels in marks:
                label = labels[side]
                spot = float(label["anchor"])
                value = float(label["horizons"][horizon]["mae" if points else "bp"])
                for i,model in enumerate((a,b)):
                    q = float(predictions[model,side]["quantiles"][horizon][str(level)]["bp"])
                    pair[i].append(pinball(value,q*spot/10000 if points else q,level))
            cells.append(tuple(fmean(x) for x in pair))
        result[day] = cells
    return result


def calibrate(pop, model, level, identity):
    diagnostics = {}
    aggregate = defaultdict(list)
    nominal = []
    for side in SIDES:
        for horizon in PRIMARY_HORIZONS:
            by_date = defaultdict(list)
            for day,rows in pop.items():
                for predictions,labels in rows:
                    forecast = predictions[model,side]
                    q = forecast["quantiles"][horizon][str(level)]
                    path = labels[side]
                    y = path["horizons"][horizon]
                    inc,strict,mismatch = coverage_value(y["mae"],path["anchor"],q)
                    error = max(0.0,float(y["bp"])-float(q["bp"]))
                    event = inc,strict,mismatch,error,error/float(q["bp"]) if float(q["bp"]) else None
                    by_date[day].append(event)
                    aggregate[day].append(event)
                    nominal.append(q["rank"]/(forecast["n"]+1))
            if by_date:
                diagnostics[side+"_"+horizon] = coverage_row(by_date,identity+"/"+side+"/"+horizon,fmean(nominal))
    return {"aggregate":coverage_row(aggregate,identity+"/ALL",fmean(nominal) if nominal else 0.9),
            "cells":diagnostics}


def sensitivity_status(primary, sensitivity, supported):
    if not supported:
        return "INSUFFICIENT_SUPPORT"
    if primary is None or sensitivity is None:
        return "UNAVAILABLE"
    if primary == 0 or sensitivity == 0 or (primary > 0) != (sensitivity > 0) or (
            (primary >= 0.02) != (sensitivity >= 0.02)):
        return "CONFIGURATION-SENSITIVE"
    return "CONFIGURATION-ROBUST"


def diagnostics(rows, labels, models, opening):
    availability = Counter()
    support = defaultdict(lambda: defaultdict(Counter))
    directional = defaultdict(lambda: defaultdict(Counter))
    dates = defaultdict(set)
    for row in rows:
        model, side, day, minute = (row[k] for k in ("model","side","day","minute"))
        if model not in models:
            continue
        label = labels[day,minute,side]
        if side == SIDES[0]:
            availability[model,"SCHEDULED"] += 1
            if row["state"] == "SUPPORTED":
                availability[model,"SUPPORTED"] += 1
                dates[model].add(day)
                if all(label["horizons"][h]["state"] == "COMPLETE" for h in PRIMARY_HORIZONS):
                    availability[model,"COMPLETE_REALIZED"] += 1
            else:
                availability[model,row["state"]+"/"+row["reason"]] += 1
        if row["state"] != "SUPPORTED":
            continue
        for h in HORIZONS:
            realized = label["horizons"][h]
            for p in (50,80,90):
                q = row["quantiles"][h][str(p)]
                if q["state"] != "SUPPORTED":
                    continue
                key = f"{model}/{side}/{h}/{p}"
                acc = support[key][day]
                state = realized["state"]
                acc[state] += 1
                if state == "COMPLETE":
                    inclusive, strict, _ = coverage_value(realized["mae"],label["anchor"],q)
                    acc["COVERED"] += inclusive
                    acc["STRICT"] += strict
                elif state == "PARTIAL" and not coverage_value(realized["observedMae"],label["anchor"],q)[0]:
                    acc["PROVEN_PARTIAL_EXCEEDANCE"] += 1
    bounds = {}
    for key, groups in support.items():
        lower, upper, strict_lower, strict_upper = [], [], [], []
        total = Counter()
        for counts in groups.values():
            total.update(counts)
            uncertain = counts["PARTIAL"]+counts["UNKNOWN"]-counts["PROVEN_PARTIAL_EXCEEDANCE"]
            known = counts["COMPLETE"]
            n = known+counts["PARTIAL"]+counts["UNKNOWN"]
            if n:
                lower.append(counts["COVERED"]/n)
                upper.append((counts["COVERED"]+uncertain)/n)
                strict_lower.append(counts["STRICT"]/n)
                strict_upper.append((counts["STRICT"]+uncertain)/n)
        bounds[key] = {"counts":dict(total),"inclusive_bound":[fmean(lower),fmean(upper)] if lower else None,
                       "strict_bound":[fmean(strict_lower),fmean(strict_upper)] if strict_lower else None}
    for model in models:
        for day, items in population(rows,labels,(model,),1).items():
            for forecasts, paths in items:
                for h in PRIMARY_HORIZONS:
                    observed = Fraction(paths["PCS"]["horizons"][h]["mae"])-Fraction(paths["CCS"]["horizons"][h]["mae"])
                    for p in (50,80,90):
                        left = forecasts[model,"PCS"]["quantiles"][h][str(p)]
                        right = forecasts[model,"CCS"]["quantiles"][h][str(p)]
                        diff = float(left["bp"])-float(right["bp"])
                        counts = directional[f"{model}/{h}/{p}"][day]
                        counts["TIE" if observed == 0 or diff == 0 else
                               "AGREES" if (observed > 0) == (diff > 0) else "DISAGREES"] += 1
    directions = {}
    for key, days in directional.items():
        weighted = [c["AGREES"]/(c["AGREES"]+c["DISAGREES"]) for c in days.values()
                    if c["AGREES"]+c["DISAGREES"]]
        summary = Counter()
        for counts in days.values():
            summary.update(counts)
        band = (interval(sorted(fmean(weighted[i] for i in indexes)
                                for indexes in draw_indices(len(weighted),5,"direction/"+key)),
                         Fraction(1,40),Fraction(39,40)) if len(weighted) >= 5 else None)
        directions[key] = {"count":dict(summary),"agreement":fmean(weighted) if weighted else None,"interval":band}
    return {"availability":{model:{k:n for (m,k),n in availability.items() if m==model}
                           | {"SUPPORTED_DATES":len(dates[model])} for model in models},
            "bounds":bounds,"directional":directions,"opening_record_count":len(opening)}


def strata(pair, opening, a, b):
    groups = defaultdict(lambda: defaultdict(list))
    for day, items in pair.items():
        month = int(day[5:7])
        period = "APR_JUN" if month <= 6 else "JUL_SEP" if month <= 9 else "OCT_NOV"
        for forecasts, paths in items:
            minute = paths[SIDES[0]]["minute"]
            state = opening.get((day,minute))
            cohort = "COMPLETE" if state is True else "INCOMPLETE" if state is False else "UNAVAILABLE"
            for key in (day[:7],period,period+"/"+cohort):
                groups[key][day].append((forecasts,paths))
    return {key:{"dates":len(group),"clocks":sum(map(len,group.values())),
                 "estimate":paired(list(losses(group,a,b).values()))} for key,group in groups.items()}


def evaluate(rows, labels, comparison, minimum=6, opening=()):
    if not rows or len({(r["pool"],r["profile"],r["limit"]) for r in rows}) != 1 or rows[0]["pool"] != "SHARED":
        raise ValueError("evaluation requires one frozen SHARED condition")
    a,b = MODEL_PAIRS[comparison]
    indexed = {(r["day"],r["minute"],r["side"]): r for r in labels}
    if len(indexed) != len(labels):
        raise ValueError("duplicate realized path")
    labels = indexed
    cohorts = {(day,minute):state for day,minute,state in opening}
    if len(cohorts) != len(opening):
        raise ValueError("duplicate opening-history key")
    pair = population(rows,labels,(a,b),minimum)
    common = population(rows,labels,("REF","REF-ALL","R0","R1","R2"),minimum)
    metric = losses(pair,a,b)
    dates = sorted(metric)
    jul = [metric[d] for d in dates if 7 <= int(d[5:7]) <= 9]
    oct_ = [metric[d] for d in dates if int(d[5:7]) >= 10]
    values = [metric[d] for d in dates]
    estimate = paired(values)
    points = paired(list(losses(pair,a,b,True).values()))
    all_estimate = paired(list(losses(common,a,b).values()))
    late_results = paired(jul),paired(oct_)
    prefix = f'{comparison}/{rows[0]["profile"]}/{rows[0]["limit"]}/{minimum}'
    enough = len(dates)>=60 and len(jul)>=20 and len(oct_)>=20
    quantiles = (LOWER,UPPER) if comparison != "C4" else (Fraction(1,40),Fraction(39,40))
    boot = {block:inference(values,prefix,block,*quantiles) for block in (5,10)} if enough and estimate is not None else {}
    calibration = {model:{str(p):calibrate(pair,model,p,prefix+"/"+model+"/"+str(p)) for p in (50,80,90)}
                   for model in (a,b)}
    lower10 = boot[10]["interval"][0] if boot and boot[10]["interval"] else None
    status, reason = verdict(len(dates),len(jul),len(oct_),estimate,boot[5]["interval"] if boot else None,points=points,
                             theta_j=late_results[0],theta_o=late_results[1],theta_all=all_estimate,lower10=lower10,
                             tail_a=calibration[a]["90"]["aggregate"],tail_b=calibration[b]["90"]["aggregate"])
    return {"status":status if comparison!="C4" else "DESCRIPTIVE","reason":reason if comparison!="C4" else None,
            "dates":len(dates),"clocks":sum(map(len,pair.values())),"july_dates":len(jul),"october_dates":len(oct_),
            "estimate":estimate,"points":points,"all":all_estimate,"period_estimates":late_results,
            "bootstrap":boot,"calibration":calibration,"strata":strata(pair,cohorts,a,b),
            **diagnostics(rows,labels,(a,b),cohorts)}
