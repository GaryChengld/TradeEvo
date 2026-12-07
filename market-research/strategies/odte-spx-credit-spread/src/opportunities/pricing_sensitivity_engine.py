"""MR026 exact archive component arithmetic, supported crossings and bounded lifecycle."""
from fractions import Fraction
from math import inf, isclose, nextafter, ulp

from location_metrics import diff
from realistic_exit.policy import stop_hit

MAP = {"S00":("baseline","baseline"),"S01":("conservative","baseline"),
       "S02":("baseline","conservative"),"S03":("conservative","conservative")}
HORIZONS = (5,10,15,30,60,90,120)
PAIRS = (("S00","S01"),("S00","S02"),("S00","S03"),("S01","S03"),("S02","S03"),("S01","S02"))


def components(pos):
    p = pos["position"]
    return {name:{"credit":p[c+"_credit"],"fee":pos["original"]["baseline"]["outcome"]["explicit_fee"],
                  "width":p["width"],"valid":pos["valid_credit"][c] and pos["valid_credit"][d],
                  "credit_source":c,"debit_source":d}
            for name,(c,d) in MAP.items()}


def safe_equal(a,b):
    return isclose(a,b,abs_tol=1e-9,rel_tol=0)


def mark_pattern(flags):
    if len(flags)!=4 or any(v is None for v in flags):
        return "other"
    b,c,d,z = flags
    if b or not z:
        return "reference_already" if b else "combined_not_crossed"
    return ("either" if c and d else "credit_only" if c else "debit_only" if d else "both_required")


def close_flags(credit,debit):
    stop = stop_hit(debit,2*credit,True)
    target = debit<=.30*credit
    if stop and target:
        raise ValueError("disjoint Policy D thresholds overlapped")
    return stop,target


def mechanical(mark,spec):
    m,t,v,flags,tf = {},{},{},{},{}
    for name,s in spec.items():
        c = s["credit"]
        debit = mark["debit_"+s["debit_source"]]
        m[name],t[name] = debit-2*c,.30*c-debit
        v[name] = (c-debit)*100-s["fee"]
        flags[name],tf[name] = close_flags(c,debit) if s["valid"] else (None,None)
    credit,debit,comb = m["S01"]-m["S00"],m["S02"]-m["S00"],m["S03"]-m["S00"]
    tc,td = t["S01"]-t["S00"],t["S02"]-t["S00"]
    cb,cc = (spec[k]["credit"] for k in ("S00","S01"))
    if not all(safe_equal(a,b) for a,b in (
            (credit,-2*(cc-cb)),(comb,credit+debit),(m["S03"]-m["S01"]-m["S02"]+m["S00"],0),
            (tc,.30*(cc-cb)),(td,-debit),(t["S03"]-t["S00"],tc+td),
            (credit,mark["threshold_component"]),(debit,mark["delta_debit"]),(comb,mark["delta_margin"]))):
        raise ValueError("MR025 margin identity or MR026 exact arithmetic differed")
    return {"stop_margin":m,"target_margin":t,"net_snapshot":v,"stop_flags":flags,"target_flags":tf,
            "credit_component":credit,"debit_component":debit,"combined":comb,
            "target_credit_component":tc,"target_debit_component":td,
            "margin_interaction":m["S03"]-m["S01"]-m["S02"]+m["S00"],
            "four_bits":"".join("?" if x is None else str(int(x)) for x in flags.values()),
            "pattern":mark_pattern(list(flags.values())),
            "credit_monotone":cc<=cb,"debit_monotone":mark["debit_conservative"]>=mark["debit_baseline"]}


def center(mark,s,original_credit):
    source = s["debit_source"]
    exact = mark["exact_exit_debit"][source]
    if exact is not None:
        return exact,close_flags(s["credit"],exact)
    debit = mark["debit_"+source]
    stop,target = close_flags(s["credit"],debit)
    ceiling = 2*s["credit"]
    floor = .30*s["credit"]
    head = mark[source+"_headroom"]
    if min(abs(debit-ceiling),abs(debit-floor))>8*ulp(max(abs(debit),abs(head),s["width"])):
        return debit,(stop,target)
    ref = Fraction(2*original_credit)
    lo = max(Fraction(0),ref-Fraction(nextafter(head,inf)))
    hi = min(Fraction(s["width"]),ref-Fraction(nextafter(head,-inf)))
    bs = True if lo>ceiling else False if hi<=ceiling else None
    bt = True if hi<=floor else False if lo>floor else None
    return debit,(bs,bt)


def raw_cmp(raw,threshold,setting,width,above):
    if raw is None:
        return None
    if threshold>=width:
        return not above
    raw_boundary = (threshold-setting["slippage_points"])/setting["exit_factor"]
    scale = max(abs(raw),abs(threshold),abs(raw_boundary),1.)
    if abs(raw-raw_boundary)<=8*ulp(scale)/setting["exit_factor"]:
        return None
    return raw>raw_boundary if above else raw<=raw_boundary


def ambiguous(mark,s,setting):
    raw = mark["raw_support"]
    if raw is None:
        return None
    mid,lo,hi = raw
    if lo is None and hi is None:
        return False
    upper = raw_cmp(max(mid,hi) if hi is not None else None,2*s["credit"],setting,s["width"],True)
    lower = raw_cmp(min(mid,lo) if lo is not None else None,.30*s["credit"],setting,s["width"],False)
    if False in (upper,lower):
        return False
    return True if upper is True and lower is True else None


def payout(at,kind,debit,s,entry,previous=None):
    c,fee = s["credit"],s["fee"]
    gross = (c-debit)*100
    over = 100*(debit-2*c) if kind=="stop_loss" else None
    if kind=="stop_loss" and (over<=0 or not safe_equal(over,-gross-100*c)):
        raise ValueError("inherited stop overshoot arithmetic differs")
    return {"status":kind,"event":at,"debit":debit,"gross":gross,"fee":fee,"net":gross-fee,"overshoot":over,
            "overshoot_share_gross":over/-gross if over is not None else None,
            "elapsed":(at-entry)/60,"previous":previous,"censor":None,"reason":None}


def no_event(last,reason,status="censored"):
    return {"status":status,"event":None,"debit":None,"gross":None,"fee":None,"net":None,"overshoot":None,
            "overshoot_share_gross":None,"elapsed":None,"previous":None,"censor":last,"reason":reason}


def evaluate(pos,window,marks,settings):
    spec = components(pos)
    p = pos["position"]
    cross = {n:{"stop":None,"target":None,"stop_last":None,"target_last":None,"reason":window["reason"]} for n in spec}
    actual, holdings = {},{n:[] for n in spec}
    for n,s in spec.items():
        if not s["valid"]:
            actual[n]=no_event(None,"original_entry_eligibility","invalid")
        elif not marks:
            actual[n]=no_event(None,window["reason"],"unsupported")
    for mark in marks:
        t = mark["at"]
        for n,s in spec.items():
            if not s["valid"]:
                continue
            d,(stop,target) = center(mark,s,p[s["debit_source"]+"_credit"])
            q = cross[n]
            first_candidate = "stop_loss" if stop is True else "profit_target" if target is True else None
            for kind,w in (("stop",stop),("target",target)):
                if q.get(kind+"_indeterminate"):
                    continue
                if w is None:
                    q[kind+"_indeterminate"]=True
                    q["reason"]="rounding_near_threshold"
                else:
                    q[kind+"_last"]=t
                    if w and q[kind] is None:
                        q[kind]=t
            if n in actual:
                continue
            prior = holdings[n][-1] if holdings[n] else None
            previous = prior[0] if prior else None
            if t==window["deadline"]:
                actual[n]=payout(t,"deadline_liquidation",d,s,p["entry"],previous)
            else:
                alt = ambiguous(mark,s,settings[s["debit_source"]])
                if alt is not False or stop is None or target is None:
                    actual[n]=no_event(previous,"archived_ambiguous_trigger" if alt is True else
                                       "unsupported_ambiguity_or_rounding")
                    actual[n]["blocked_at"]=t
                    continue
                if first_candidate:
                    actual[n]=payout(t,first_candidate,d,s,p["entry"],previous)
            holdings[n].append((t,d-2*s["credit"],.30*s["credit"]-d))
    for n,v in holdings.items():
        if n not in actual:
            actual[n]=no_event(v[-1][0] if v else None,window["reason"])
        if v:
            actual[n]["last_supported"]=v[-1][0]
            actual[n]["last_margin"]=v[-1][1]
            actual[n]["last_target_margin"]=v[-1][2]
            actual[n]["previous_margin"]=v[-2][1] if actual[n]["event"] is not None and len(v)>1 else None
        else:
            actual[n].update(last_supported=None,last_margin=None,last_target_margin=None,previous_margin=None)
        actual[n]["credit"]=spec[n]["credit"]
        actual[n]["input_fee"]=spec[n]["fee"]
    return spec,cross,actual,holdings


def event_value(r,start,end,kind,layer):
    if layer=="crossing":
        stamp,last = r[kind],r[kind+"_last"]
        if stamp is not None and stamp<=end:
            return True
        return False if last is not None and last>=end else None
    at = r["event"]
    if at is not None:
        return at<=end and r["status"]==("stop_loss" if kind=="stop" else "profit_target")
    return False if r["last_supported"] is not None and r["last_supported"]>=end else None


def binary_bounds(x):
    return (0,1) if x is None else (int(x),int(x))


def contrast_bounds(x,y):
    a,b = binary_bounds(x)
    c,d = binary_bounds(y)
    return a-d,b-c


def eventual_payoff_bounds(r,width):
    c,f = r["credit"],r["input_fee"]
    if r["net"] is not None:
        return (r["net"],r["net"])
    if r["status"]=="invalid" or c is None or not 0<c<width:
        return (None,None)
    return ((c-width)*100-f,c*100-f)


def factorial(y):
    if any(y[k] is None for k in MAP):
        return None
    b,c,d,z = (float(y[k]) for k in MAP)
    result = {"credit":.5*((c-b)+(z-d)),"debit":.5*((d-b)+(z-c)),
              "interaction":z-c-d+b,"combined":z-b,"credit_only":c-b,"debit_only":d-b}
    if not safe_equal(result["credit"]+result["debit"],result["combined"]):
        raise ValueError("factorial allocation did not reconcile")
    return result


def economics_difference(a,b):
    if a["net"] is None or b["net"] is None:
        return None
    price = (b["credit"]-a["credit"])*100
    debit = -(b["debit"]-a["debit"])*100
    fee = -(b["fee"]-a["fee"])
    net = b["net"]-a["net"]
    if not safe_equal(price+debit+fee,net):
        raise ValueError("exact paired payoff components differ")
    return {"credit":price,"exit_debit":debit,"fee":fee,"net":net,"same_clock":a["event"]==b["event"],
            "same_reason":a["status"]==b["status"],"timing":(b["event"]-a["event"])/60}


def parity(pos,window,actual):
    report = {}
    for name,source in (("S00","baseline"),("S03","conservative")):
        old = pos["original"][source]
        f = old["outcome"]
        new = actual[name]
        observable = f["resolved"] and old["end"] in window["clock"]
        if observable:
            if (new["event"],new["status"])!=(old["end"],old["status"]) or (
                    not safe_equal(new["debit"],f["exit_event"]["debit_points"]) or
                    not safe_equal(new["gross"],f["gross"]) or
                    not safe_equal(new["net"],f["pnl"]+f["explicit_fee"]-new["fee"])):
                raise ValueError(f"fully observable original Policy D mismatch: {pos['id']} {name} "
                                 f"archived={old['status']}@{old['end']} bounded={new['status']}@{new['event']} {new['reason']}")
        elif new["event"] is not None:
            raise ValueError("original combination resolved outside its observable archived event")
        report[name] = {"observable":bool(observable),"reason":"matched" if observable else
                        "original_unresolved" if not f["resolved"] else window["reason"]}
    return report


def crossing_timing(ref,other,kind):
    a,b = ref[kind],other[kind]
    x,y = ref[kind+"_last"],other[kind+"_last"]
    exact = (a-b)/60 if a is not None and b is not None else None
    lower = (x-b)/60 if a is None and b is not None and x is not None and x>=b else None
    delay = (y-a)/60 if b is None and a is not None and y is not None and y>=a else None
    return {"earlier_minutes":exact,"minimum_lead":lower,"minimum_delay":delay}
