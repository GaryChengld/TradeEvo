"""MR023 causal completed movement, exact shared paths, and pair construction."""
from collections import defaultdict
from math import isclose

from displacement_features import exact
from momentum_market import SIDES, SIGN, match
from location_admission import location, signal

LEVELS = (0,5,10,15,20)
FEATURES = ("session_excursion","session_displacement","episode_expansion","episode_displacement",
            "displacement","distance","episode_age","range15","range30","session_range","location","entry")


def bin_id(value):
    return None if value is None or value<0 else sum(value>=x for x in (10,20,40))


def stage(age,left):
    if age is None or left:
        return "D5"
    return "D1" if age==0 else "D2" if age<=10 else "D3" if age<=25 else "D4"


def causal_day(grid, snapshots, market):
    observed=sorted((r["at"],t,r["candle"]) for t,r in grid.items() if r["candle"])
    seen=0
    hi=lo=first=None
    episodes=defaultdict(list)
    tape=[]
    for x in sorted(snapshots,key=lambda r:(r["entry"],r["side"])):
        d,t,s=x["day"],x["nominal"],x["side"]
        at=x["entry"]
        while seen<len(observed) and observed[seen][0]<=at:
            _,_,bar=observed[seen]
            if first is None:
                first=bar["open"]
            hi=bar["high"] if hi is None else max(hi,bar["high"])
            lo=bar["low"] if lo is None else min(lo,bar["low"])
            seen+=1
        spot=x["spot"]
        l=location(spot,lo,hi)
        if (hi,lo,l,signal(l,s))!=(x["high"],x["low"],x["location"],x["inside"]):
            raise ValueError(f"MR022 causal snapshot differs {d}/{at}/{s}")
        f=market[d,at]
        if (l,hi,lo)!=(f["location"],f["session_high"],f["session_low"]):
            raise ValueError("MR020 location differs")
        if spot is not None and f["from_first_open"]!=spot-first:
            raise ValueError("first observed open differs from MR020")
        edge=lo if s=="PUT" else hi
        sign=SIGN[s]
        session=sign*(spot-first) if spot is not None else None
        day_movement=max(0,sign*(edge-first)) if edge is not None and first is not None else None
        distance=sign*(edge-spot) if spot is not None and edge is not None else None
        if distance is not None and distance<0:
            raise ValueError("adverse extreme lies inside observable spot")
        y={**x,"first_observed_open":first,"extreme":edge,"distance":distance,
           "session_displacement":session,"session_displacement_bp":session/first*10000 if session is not None and first else None,
           "session_excursion":day_movement,"session_range":hi-lo if hi is not None else None,
           "origin_spot":None,"origin_at":None,"origin_high":None,"origin_low":None,"episode_displacement":None,
           "episode_expansion":None,"episode_adverse":None,"episode_path_length":None,"episode_adverse_closes":None,
           "episode_observed_events":None,"episode_supported_marks":None,"episode_prior_feasible":None,
           "first_episode_feasible":False,"subsequent_episode_feasible":False,
           "stage":stage(x["episode_age"],x["episode_left_censored"]) if x["episode"] else None}
        if x["episode"]:
            prior=episodes[x["episode"]]
            origin=prior[0] if prior else x|{"extreme":edge}
            ex=sign*(edge-origin["extreme"])
            if ex<0:
                raise ValueError("negative episode expansion")
            if (at-origin["entry"])/60!=x["episode_age"]:
                raise ValueError("archived origin age differs")
            feasible=sum(r["position_id"] is not None for r in prior)
            barlist=exact(grid,t,(t-origin["nominal"])//60,at)
            path=length=closes=None
            if barlist:
                historic=[r["candle"] for r in barlist]
                effects=[sign*(b["spx"]-a["spx"]) for a,b in zip(historic,historic[1:])]
                closes=sum(v>0 for v in effects)
                length=sum(max(0,v) for v in effects)
                path=max([0]+[sign*(r["low" if s=="PUT" else "high"]-origin["spot"]) for r in historic[1:]])
            y.update(origin_spot=origin["spot"],origin_at=origin["entry"],origin_high=origin["high"],origin_low=origin["low"],
                     episode_displacement=sign*(spot-origin["spot"]),episode_expansion=ex,episode_adverse=path,
                     episode_path_length=length,episode_adverse_closes=closes,
                     episode_supported_marks=len(prior)+1,episode_observed_events=sum(r["new"] is True for r in prior)+int(x["new"] is True),
                     episode_prior_feasible=feasible,first_episode_feasible=bool(x["position_id"] and not feasible),
                     subsequent_episode_feasible=bool(x["position_id"] and feasible))
            prior.append(y)
        tape.append(y)
    return tape


def components(anchor,future,bars=None):
    """Evaluate exact directional geometry for a known future price."""
    if future is None or anchor["spot"] is None or anchor["extreme"] is None:
        return None
    sign=SIGN[anchor["side"]]
    gap=sign*(anchor["extreme"]-anchor["spot"])
    signed=sign*(future-anchor["spot"])
    extra=sign*(future-anchor["extreme"])
    entry=max(0.,signed)
    expansion=max(0.,extra)
    retrieval=entry-expansion
    if gap<0 or not -1e-8<=retrieval<=gap+1e-8 or not isclose(entry,expansion+retrieval,abs_tol=1e-8):
        raise ValueError("risk decomposition violates observed extrema")
    if extra>=0 and not isclose(retrieval,gap,abs_tol=1e-8):
        raise ValueError("extreme touch does not exhaust the retracement component")
    result={"entry":entry,"expansion":expansion,"retracement":retrieval,"distance":gap,
            "entry_bp":entry/anchor["spot"]*10000,"signed_entry":signed,"signed_expansion":extra,
            "future_extreme":future,"touch":extra>=0,"break":extra>0}
    if bars is not None:
        result["timestamps"]=[at for at,_ in bars]
        result["first_touch"]=next((at for at,px in bars if sign*(px-anchor["extreme"])>=0),None)
        result["first_exceedance"]={str(q):next((at for at,px in bars if sign*(px-anchor["extreme"])>q),None) for q in LEVELS}
    return result


def directional_bars(atimes, observed, side):
    k="low" if side=="PUT" else "high"
    return [(t,observed[t][k]) for t in atimes]


def evaluate_window(anchor,times,observed):
    if not times:
        return None
    bars=directional_bars(times,observed,anchor["side"])
    sign=SIGN[anchor["side"]]
    future=max((v for _,v in bars),key=lambda v:sign*v)
    return components(anchor,future,bars)


def aligned_paths(first,last,a,b):
    """Align exact available-at identities, preserving ordered, empty and unsupported cases."""
    intersection=sorted(set(a)&set(b)) if a and b else []
    earlier=a if first<last else b
    return {"intersection":intersection,"common_later":b if first<last else a,
            "earlier_only":[t for t in earlier if min(first,last)<t<=max(first,last)] if earlier else []}


def pair_order(e,r):
    if e["entry"]==r["entry"] or e["new"] is not False or r["new"] is not True:
        return "O3"
    return "O1" if r["entry"]<e["entry"] else "O2"


def new_pairs(features,grids):
    grouped=defaultdict(list)
    for r in features:
        if r["L1"] and r["new"] is not None and r["episode"]:
            grouped[r["day"],r["side"],r["episode"]].append(r)
    all_pairs=[]
    for group in grouped.values():
        ref=[r for r in group if r["new"]]
        for a in group:
            if a["new"]:
                continue
            for b in ref:
                nominal_gap=abs(a["nominal"]-b["nominal"])
                if nominal_gap not in (300,600,900):
                    continue
                if not exact(grids[a["day"]],max(a["nominal"],b["nominal"]),nominal_gap//60,max(a["entry"],b["entry"])):
                    continue
                candidate=list(match([a],[b]))
                if candidate:
                    all_pairs.append(candidate[0]|{"order":pair_order(a,b),"nominal_minutes":nominal_gap//60})
    all_pairs.sort(key=lambda r:(r["day"],r["side"],r["exposure"],r["reference"]))
    keys=[(r["day"],r["side"],min(r["exposure"],r["reference"]),max(r["exposure"],r["reference"])) for r in all_pairs]
    if len(set(keys))!=len(keys):
        raise ValueError("duplicate unordered compatible pair")
    return all_pairs,select_primary(all_pairs)


def select_primary(pairs):
    candidates=defaultdict(list)
    for r in pairs:
        candidates[r["day"],r["side"],r["exposure"]].append(r)
    return [min(candidates[k],key=lambda r:(r["cost"],r["nominal_minutes"],r["reference"])) for k in sorted(candidates)]


def paired_geometry(row,ft,risks,observed):
    d,s=row["day"],row["side"]
    e,r=(ft[d,row[k],s] for k in ("exposure","reference"))
    a,b=(risks[d,x["entry"],s]["15"] for x in (e,r))
    if pair_order(e,r)=="O3":
        raise ValueError("inconsistent historical new/new-free identities")
    earlier=e if e["entry"]<r["entry"] else r
    clocks=aligned_paths(e["entry"],r["entry"],a["timestamps"] if a else [],b["timestamps"] if b else [])
    own=geometry_delta(a,b)
    shared={}
    for k,times in clocks.items():
        x,y=(evaluate_window(i,times,observed[d]) for i in (e,r))
        shared[k]={"timestamps":times,"delta":geometry_delta(x,y),"exposure":x,"reference":y}
    shared["earlier_only"]["earlier_anchor_entry_risk"]=(evaluate_window(
        earlier,clocks["earlier_only"],observed[d]) or {}).get("entry")
    return row|{"order":pair_order(e,r),"gap_minutes":abs(e["nominal"]-r["nominal"])//60,
        "same_episode":bool(e["episode"] and e["episode"]==r["episode"]),"own":own,
        "own_exposure":a,"own_reference":b,"shared":shared,
        "spot_delta":e["spot"]-r["spot"],"extreme_delta":e["extreme"]-r["extreme"],
        "distance_delta":e["distance"]-r["distance"],"earlier":earlier["entry"],
        "same_path_anchor_exposure":e["spot"],"same_path_anchor_reference":r["spot"]}


def geometry_delta(a,b):
    if a is None or b is None:
        return None
    out={k:a[k]-b[k] for k in ("entry","expansion","retracement","entry_bp","signed_entry","signed_expansion")}
    if not isclose(out["entry"],out["expansion"]+out["retracement"],abs_tol=1e-8):
        raise ValueError("pair components do not reconcile")
    out["rapid"]=int(a["entry"]>10)-int(b["entry"]>10)
    out["wide"]=int(a["entry"]>20)-int(b["entry"]>20)
    return out
