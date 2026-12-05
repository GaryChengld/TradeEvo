"""MR017 single-position chronological admissions supplied only entry data."""

from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product

from chronological_source import (BOOKS, POLICY, SCENARIOS, SIDES, SPREADS, market_features, policy_archive,
                                  quote_projection, replay_day, result_run, parents)
from displacement_source import keyed
from pattern_discovery.sources import decode_gzip
from phase1.data import BAR, clock
from run_mr013_market import artifact
from signal_experiments.engine import is_executable
from underlying_risk.source import fingerprints

CODE=("chronological_source.py","chronological_entries.py","signal_experiments/engine.py","displacement_source.py")
START, CORE, END = map(clock,("10:00","11:00","12:00"))
SEGMENTS=tuple(map(clock,("10:00","10:15","10:30","10:45","11:00","11:30","12:00")))


def clock_bucket(t):
    return next(a for a,b in zip(SEGMENTS,SEGMENTS[1:]) if a<=t<b)


def range_bucket(value):
    return None if value is None else ("lt10" if value<10 else "10_to_lt20" if value<20 else "ge20")


def displacement(f, path):
    trail=path["observations"][-7:]
    now=f["entry"]
    if len(trail)!=7 or [r["nominal"] for r in trail]!=list(range(f["nominal"]-6*BAR,f["nominal"]+BAR,BAR)):
        raise ValueError("scheduled trailing history is not seven exact slots")
    complete=all(p["candle"] is not None and p["available_at"] is not None and p["available_at"]<=now for p in trail)
    original=f["directions"]["PUT"]["returns"]["30"]
    if complete!=bool(original):
        raise ValueError("MR016 30-minute availability differs")
    if not complete:
        return None
    first,last=trail[0]["candle"]["spx"],trail[-1]["candle"]["spx"]
    if trail[-1]["available_at"]!=now or last!=f["spot"]:
        raise ValueError("decision preceding-price anchor differs")
    value=(first-last)/last*10_000
    if value!=original["adverse_bp"] or value!=-original["mr015_favorable_bp"]:
        raise ValueError("MR016 adverse direction differs")
    return value


def signal_tape(features,paths):
    episode=0
    previous=None
    for f in features:
        t=f["entry"]
        if not START<=t<END:
            raise ValueError("out-of-scope decision mark")
        val=displacement(f,paths[f["day"],t])
        active=None if val is None else val>=10
        origin=active is True and previous is not True
        if origin:
            episode+=1
        yield {"day":f["day"],"entry":t,"nominal":f["nominal"],"spot":f["spot"],"displacement_30_bp":val,
               "qualified":active,"origin":origin,"left_censored":origin and previous is None,
               "episode":episode if active else None,"segment":clock_bucket(t),
               "range_15_bp":f["range_15m_bp"],"range_bucket":range_bucket(f["range_15m_bp"]),
               "history_status":"known" if val is not None else "unavailable"}
        previous=active


def reference_template(day, prior):
    if len(prior)<20:
        return {"reason":"warmup","source_day":None}
    n=int.from_bytes(sha256(("MR017-B-20261205|"+day).encode()).digest()[:8],"big")%20
    date,past=prior[-20:][n]
    if past is None or past["range_bucket"] is None:
        return {"reason":"no_supported_template_origin","source_day":date}
    return {"reason":"armed","source_day":date,"nominal":past["nominal"],"segment":past["segment"],
            "range_bucket":past["range_bucket"]}


def ready(row,book,template):
    if book=="E01":
        return row["origin"]
    if row["qualified"] is None:
        return False
    if book=="A":
        return True
    return (template["reason"]=="armed" and template["segment"]==row["segment"]
            and template["nominal"]<=row["nominal"] and template["range_bucket"]==row["range_bucket"])


def eligibility(quote,pricing):
    if any(v is None for v in (quote["spot"],quote["short"],quote["long"],quote["clocks"]["0"]["vix"])):
        return "candidate_unavailable"
    if not is_executable(quote,"0",pricing):
        return "candidate_rejected"
    return "eligible"


def walk(day,signals,quotes,book,spread,pricing,template):
    decisions=[]
    chosen=None
    first_eligible=None
    for row in signals:
        t=row["entry"]
        key=(day,t,"PUT",spread)
        quote=quotes[key]
        status=eligibility(quote,pricing)
        if status=="eligible" and row["qualified"] is not None and first_eligible is None:
            first_eligible=t
        if not ready(row,book,template):
            continue
        decision="daily_cap" if chosen else "admitted" if status=="eligible" else status
        decisions.append({"entry":t,"nominal":row["nominal"],"candidate_id":quote["candidate_id"],
                          "candidate_status":status,"decision":decision,"episode":row["episode"]})
        if decision=="admitted":
            chosen={**{k:quote[k] for k in ("candidate_id","spot","short","long","width","policy")},
                    "entry":t,"nominal":row["nominal"],"entry_credit_points":quote["clocks"]["0"][pricing]["credit_points"],
                    "quote_status":status}
    return {"schema_version":"1.0.0","day":day,"book":book,"spread":spread,"pricing":pricing,"policy":POLICY,
            "pricing_clock":"0","first_history_timestamp":next((r["entry"] for r in signals if r["qualified"] is not None),None),
            "first_eligible_timestamp":first_eligible,"feature_marks":sum(r["qualified"] is not None for r in signals),
            "template":template if book=="B" else None,"attempts":decisions,"admission":chosen,
            "admission_status":"admitted" if chosen else "known_no_trade",
            "no_trade_reason":None if chosen else template["reason"] if book=="B" and template["reason"]!="armed" else
                              "no_signal" if not decisions else "no_eligible_signal"}


def verify_keys(quotes,features):
    if set(quotes)!={(*k,s,w) for k in features for s,w in product(SIDES,SPREADS)}:
        raise ValueError("unexpected archive candidate universe")
    if len({q["candidate_id"] for q in quotes.values()})!=21312:
        raise ValueError("duplicate candidate IDs")
    for key,q in quotes.items():
        f=features[key[:2]]
        if q["policy"]!=POLICY or q["spot"]!=f["spot"] or q["entry_second"]//BAR*BAR!=f["nominal"]:
            raise ValueError("entry quote feature identity differs")


def run():
    fr,fm,feature_freeze=market_features()
    parent,pm,mr015_freeze,rows=parents()
    feature=keyed(decode_gzip(artifact(fr,fm,"causal-features.jsonl.gz")))
    paths=keyed(rows("pre-entry-paths.jsonl.gz"))
    dates=fm["dates"]
    if len(dates)!=148 or len(feature)!=3552 or feature.keys()!=paths.keys() or pm["dates"]!=dates:
        raise ValueError("market tape census differs")
    policy,manifest,policy_hash=policy_archive(dates)
    quotes={}
    stage_signal=[]
    admissions=[]
    prior=[]
    counts=[]
    by_date=defaultdict(list)
    for f in feature.values():
        by_date[f["day"]].append(f)
    for i,day in enumerate(dates,1):
        blob=replay_day(policy,manifest,day)
        day_quotes=keyed(list(quote_projection(blob)),("date","entry_second","side","spread"))
        if len(day_quotes)!=144:
            raise ValueError(f"Policy D decision cells missing {day}")
        quotes.update(day_quotes)
        signals=list(signal_tape(sorted(by_date[day],key=lambda r:r["entry"]),paths))
        template=reference_template(day,prior)
        for book,spread,pricing in product(BOOKS,SPREADS,SCENARIOS):
            admissions.append(walk(day,signals,day_quotes,book,spread,pricing,template))
        first=next((r for r in signals if r["origin"]),None)
        prior.append((day,first))
        stage_signal+=signals
        counts.append({"day":day,"scheduled":len(signals),"history":sum(r["qualified"] is not None for r in signals),
                       "qualified":sum(r["qualified"] is True for r in signals),"origins":sum(r["origin"] for r in signals),
                       "left_censored":sum(r["left_censored"] for r in signals),"template":template})
        if i%50==0 or i==len(dates):
            print(f"Authenticated outcome-free quotes on {i}/148 dates",flush=True)
    verify_keys(quotes,feature)
    known=Counter(r["entry"] for r in stage_signal if r["qualified"] is not None)
    if sum(known.values())!=3327 or [known[t] for t in (36010,36310,36610)]!=[0,71,148]:
        raise ValueError("MR016 availability census differs")
    evidence={"dates":dates,"feature_freeze":feature_freeze,"mr015_feature_freeze":mr015_freeze,
              "feature_manifest":fm["outputs_sha256"]["causal-features.jsonl.gz"],
              "mr015_ordered_path":pm["outputs_sha256"]["pre-entry-paths.jsonl.gz"],
              "mr006_s01_run":policy.name,"mr006_s01_manifest_sha256":policy_hash,
              "mr006_s01_dates":{d:manifest["dates"][d]["sha256"] for d in dates},
              "candidate_identities":len(quotes),"admission_outcome_fields_loaded":[],
              "source_sha256":fingerprints(CODE)}
    return result_run("causal_admissions",evidence,{"daily-entry-counts.json":counts,"feature-clock-support.json":dict(known)},
                      {"market-signals.jsonl.gz":stage_signal,"entry-quotes.jsonl.gz":list(quotes.values()),
                       "book-admissions.jsonl.gz":admissions})


if __name__=="__main__":
    print(run())
