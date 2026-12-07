"""One chronological E03 book, with strictly past daily labels as training."""
from collections import Counter, defaultdict
from fractions import Fraction
import gzip
import io
import json

from displacement_source import keyed
from location_formation_market import age_group
from practical_source import rows
from run_mr013_market import artifact, digest
from sequential_selection_source import ADMISSION_CODE, market_archives, registration, save
from underlying_risk.source import fingerprints

STATES = ("S0","S1","S2","S3","S4","S5")
AGES = dict(zip(("0","5","10-15","20-30","over_30"),STATES[:5],strict=True))
WARMUP = 20
ACCEPT = Fraction(1,2)
MIN_MARKS, MIN_DATES = 20,10


def state(mark):
    if mark["qualifies"] is not True:
        return None
    if mark["state"]=="left_censored":
        if mark["observable_age"] is not None:
            raise ValueError("censored causal age became known")
        return "S5"
    age=mark["observable_age"]
    if age is None or age<0 or age%5:
        raise ValueError("fresh-origin state requires exact elapsed clock")
    return AGES[age_group(age)]


def original_eligible(mark, previous):
    a = (mark["qualifies"],mark["support"],mark["episode"],mark["location"])
    b = (previous["qualifies"],previous["support"],previous["episode"],previous["location"])
    if a!=b or previous["eligible"] != (mark["support"] and bool(previous["position_id"])):
        raise ValueError("MR029 and frozen MR021 eligibility disagree")
    return previous["eligible"] and mark["qualifies"] is True


class PastLabels:
    """Release one ordered session after its complete decision ledger is sealed."""
    def __init__(self, encoded, dates, expected):
        self.reader = gzip.GzipFile(fileobj=io.BytesIO(encoded), mode="rb")
        self.dates = dates
        self.expected = expected
        self.offset=0

    def release(self, completed_day, next_day, sealed):
        order=self.offset
        if (order+1>=len(self.dates) or self.dates[order]!=completed_day or self.dates[order+1]!=next_day
                or len(sealed)!=24 or any(row["day"]!=completed_day for row in sealed)
                or {row["entry"] for row in sealed}!=self.expected[completed_day]):
            raise ValueError("historical labels can be released only after sealing a completed date")
        labels, keys = {},set()
        expected=self.expected[completed_day]
        for _ in range(2*len(expected)):
            r=json.loads(self.reader.readline())
            t,s = r["entry"],r["side"]
            if r["day"]!=completed_day or t not in expected or s not in ("PUT","CALL") or (t,s) in keys:
                raise ValueError("MR028 physical history tape order or identity differs")
            keys.add((t,s))
            if s=="CALL":
                value=r["label"]
                labels[t]=value["slr"] if value["complete"] else None
                if value["complete"] and type(labels[t]) is not bool:
                    raise ValueError("completed label has unknown SLR status")
        self.offset += 1
        return labels


def estimates(history):
    result = {}
    for k in STATES:
        g=history[k]
        n = sum(size for hits,size in g)
        p = sum((Fraction(hits,size) for hits,size in g),Fraction())/len(g) if n>=MIN_MARKS and len(g)>=MIN_DATES else None
        result[k] = n,len(g),p
    return result


def decide(mark, opportunity, saved, d, cutoff, cap, warmup):
    k = state(mark)
    n,dates,p = saved[k] if k else (0,0,None)
    eligible = original_eligible(mark,opportunity)
    allowed = False
    if warmup:
        reason="WARMUP"
    elif cap:
        reason="DAILY_CAP_CONSUMED"
    elif not eligible:
        reason="ORIGINAL_ELIGIBILITY_FAILURE"
    elif p is None:
        reason="INSUFFICIENT_STATE_SUPPORT"
    elif p>=ACCEPT:
        reason="ADMITTED"
        allowed=True
    else:
        reason="LOW_ESTIMATED_SLR_PROBABILITY"
    return {"day":d,"entry":mark["entry"],"location":mark["location"],"episode":mark["episode"],
            "age":mark["observable_age"],"state":k,"segment":mark["segment"],"core":mark["core"],
            "opening_complete":bool(mark["opening"]),"trailing_ranges":mark["ranges"],"eligible":eligible,
            "training_cutoff":cutoff,"state_observations":n,"state_dates":dates,"probability":float(p) if p is not None else None,
            "reason":reason,"cap_before":cap,"cap_after":cap or allowed,
            "candidate_position_id":opportunity["position_id"] if eligible else None,
            "admitted_id":opportunity["position_id"] if allowed else None}


def chronological(dates, grouped, old, labels):
    history = {s:[] for s in STATES}
    decisions, schedule, snapshot, training = [],[],[],[]
    for i,d in enumerate(dates):
        cutoff=dates[i-1] if i else None
        table=estimates(history)
        for k,(n,count,p) in table.items():
            snapshot.append({"day":d,"cutoff":cutoff,"state":k,"observations":n,"dates":count,
                             "probability":float(p) if p is not None else None,"warmup":i<WARMUP})
        daily=[]
        cap=False
        for f in grouped[d]:
            r=decide(f,old[d,f["entry"]],table,d,cutoff,cap,i<WARMUP)
            daily.append(r)
            cap=r["cap_after"]
        if len(daily)!=24:
            raise ValueError("unexpected number of daily observations")
        decision=next((r for r in daily if r["admitted_id"] is not None),None)
        schedule.append({"day":d,"book":"E03","side":"CALL","role":"E","admission":(
            {"day":d,"entry":decision["entry"],"position_id":decision["admitted_id"],"state":decision["state"],
             "probability":decision["probability"]} if decision else None),
            "status":"warmup" if i<WARMUP else "admitted" if decision else "known_no_admission"})
        decisions.extend(daily)
        if i+1==len(dates):
            continue  # The final date cannot train any authorized decision.
        out=labels.release(d,dates[i+1],daily)
        by_state=defaultdict(list)
        for r in daily:
            outcome=out[r["entry"]]
            if r["eligible"] and outcome is not None:
                by_state[r["state"]].append(outcome)
        for k,yes in sorted(by_state.items()):
            n,hits=len(yes),sum(yes)
            history[k].append((hits,n))
            training.append({"day":d,"released_for":dates[i+1],"state":k,"observations":n,"slr":hits})
    return decisions,schedule,snapshot,training


def run():
    registration()
    dates,(a,am),(b,bm),(c,cm)=market_archives()
    features=rows(b,bm,"causal-episodes.jsonl.gz")
    original=keyed([r for r in rows(c,cm,"decisions.jsonl.gz") if r["book"]=="C-E02"])
    grouped=defaultdict(list)
    for f in features:
        grouped[f["day"]].append(f)
    if sorted(grouped)!=dates or len(features)!=3552 or len(original)!=3552:
        raise ValueError("MR030 exact authorized mark calendar differs")
    for d,g in grouped.items():
        g.sort(key=lambda r:r["entry"])
        if len(g)!=24 or any(not 36000<=r["entry"]<43200 for r in g):
            raise ValueError("MR030 original morning scope differs")
    encoded=artifact(a,am,"future-risk.jsonl.gz")
    # authenticate compressed bytes as opaque data. PastLabels is the sole decoder.
    stream=PastLabels(encoded,dates,{d:{r["entry"] for r in grouped[d]} for d in dates})
    decisions,admissions,table,training=chronological(dates,grouped,original,stream)
    if sum(r["eligible"] for r in decisions)!=796 or stream.offset!=147:
        raise ValueError("original qualified Call eligibility or cutoff differs")
    source={"sessions":len(dates),"marks":len(decisions),"eligible_ignored_original_cap":796,
            "warmup":WARMUP,"last_historical_outcome_release":dates[146],"admissions":sum(bool(r["admission"]) for r in admissions),
            "eval_reasons":dict(Counter(r["reason"] for r in decisions if r["reason"]!="WARMUP")),
            "sources":{"MR029_causal":bm["outputs_sha256"]["causal-episodes.jsonl.gz"],
                       "MR021_decisions":cm["outputs_sha256"]["decisions.jsonl.gz"],"MR028_history":digest(encoded)}}
    save("admission",{"dates":dates,"evaluation_dates":dates[WARMUP:],"code":fingerprints(ADMISSION_CODE),
                      "option_outcomes_accessed":False,"current_day_evaluation_accessed":False},
         {"source-reconciliation.json":source},
         {"decisions.jsonl.gz":decisions,"admissions.jsonl.gz":admissions,"historical-state-estimation.jsonl.gz":table,
          "released-daily-rates.jsonl.gz":training})


if __name__=="__main__":
    run()
