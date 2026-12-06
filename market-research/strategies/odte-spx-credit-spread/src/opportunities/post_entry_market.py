"""MR025 observed market paths and causal post-entry geometry."""
from collections import Counter, defaultdict
from math import isclose

from context_signals.source import market_inputs
from displacement_market import dist
from displacement_source import keyed
from location_admission import sources, validate_census
from mechanism_paths import vix
from morning.replay import liquidation_time
from post_entry_source import MARKET_CODE, registration, save
from practical_source import market_profile, rows
from risk_discovery_market import HORIZONS as ORIGINAL, SIGN, completed_range, path
from underlying_risk.source import fingerprints

HORIZONS = ("5","10","15","30","45","60","90","120","deadline")
LANDMARKS = (5,15,30,60,90)
COLUMNS = ("at","spot","move","clearance","remaining_fraction","net","peak","bar_clearance","min_clearance",
           "band","d5","d15","d30","range15","range30","ratio15","ratio30","recovery","vix","vix15")


def ratio(value, denominator):
    return value/denominator if value is not None and denominator is not None and denominator>0 else None


def band(net):
    return "B6" if net is None else "B"+str(sum(net>=x for x in (0,.25,.50,.75,1)))


def cutoff(grid, info):
    clock = info["session_close_et"]
    close = int(clock[:2])*3600+int(clock[3:5])*60
    end = liquidation_time(min(close,54000),10)
    return max((r["at"] for r in grid.values() if r["candle"] and r["at"]<=end),default=None)


def dynamics(grid, pos, end, observers):
    t = pos["entry"]
    sign = SIGN[pos["side"]]
    spot0, strike = pos["spot"],pos["short"]
    distance = sign*(strike-spot0)
    if distance<=0 or not isclose(distance,pos["distance"],abs_tol=1e-9):
        raise ValueError("invalid selected strike buffer")
    prior = {t:0.}
    peak = 0.
    observed = []
    if not end:
        return observed
    for nominal in range(pos["nominal"]+300,end//300*300+1,300):
        r = grid.get(nominal)
        if not r or not r["candle"] or r["at"]!=t+(nominal-pos["nominal"]):
            break
        at = r["at"]
        close = r["candle"]["spx"]
        edge = r["candle"]["high" if sign==1 else "low"]
        move, clearance = sign*(close-spot0),sign*(strike-close)
        if not isclose(clearance,distance-move,abs_tol=1e-9):
            raise ValueError("dynamic remaining-buffer identity differs")
        net = move/distance
        peak=max(peak,sign*(edge-spot0)/distance)
        r15,r30,v,v15 = observers[at]
        change = [net-prior[at-h*60] if at-h*60 in prior else None for h in (5,15,30)]
        observed.append([at,close,move,clearance,clearance/distance,net,peak,sign*(strike-edge),distance*(1-peak),
                         band(net),*change,r15,r30,ratio(clearance,r15),ratio(clearance,r30),peak-net,v,v15])
        prior[at] = net
    return observed


def mark_features(grid):
    result = {}
    for t,r in grid.items():
        if not r["candle"]:
            continue
        at = r["at"]
        a,b = vix(grid,at),vix(grid,at-900)
        result[at] = (completed_range(grid,t,15,at),completed_range(grid,t,30,at),a,
                      a-b if a is not None and b is not None else None)
    return result


def geometry_path(grid,p,end):
    base = path(grid,p["entry"],end,p["spot"],p["side"])
    if not base:
        return None
    s,k,d = SIGN[p["side"]],p["short"],p["distance"]
    rows_ = [r for r in (grid.get(t//300*300) for t,_,_ in base["steps"]) if r]
    clearances = [(r["at"],s*(k-r["candle"]["high" if s==1 else "low"])) for r in rows_]
    touch = next((t for t,v in clearances if v<=0),None)
    penetrate = next((t for t,v in clearances if v<0),None)
    return base | {"touch_at":touch,"penetration_at":penetrate,"minimum_clearance":d-base["adverse"],
                   "peak_consumption":base["adverse"]/d,"close_clearance":d-base["terminal"]}


def mark_records(p,end,grid,obs,parent):
    feature = dynamics(grid,p,end,obs)
    anchors = {r[0]:dict(zip(COLUMNS,r)) for r in feature}
    marks = []
    for m in LANDMARKS:
        t = p["entry"]+m*60
        x = anchors.get(t)
        marks.append({"landmark":m,"at":t,"known":x is not None, "feature":x,
                      "W01":x["net"] if x else None,"W02":x["d15"] if x else None,
                      "W03":x["ratio30"] if x else None,
                      "W04":parent["15"]["adverse"] if x and m>=15 and parent["15"] else None})
    return feature,marks


def recovery_rows(steps):
    ix = {n:i for i,n in enumerate(COLUMNS)}
    output = {}
    for level in (.25,.50,.75,1.):
        def crossing(x):
            return x[ix["bar_clearance"]]<0 if level==1 else x[ix["peak"]]>=level
        first = next((i for i,x in enumerate(steps) if crossing(x)),None)
        restore = next((i for i in range(first,len(steps)) if steps[i][ix["net"]]<level),None) if first is not None else None
        if restore is not None:
            again = next((x[0] for x in steps[restore+1:] if
                          (x[ix["bar_clearance"]]<0 if level==1 else x[ix["bar_clearance"]]<=(1-level)*
                           (x[ix["clearance"]]+x[ix["move"]]))),None)
        else:
            again = None
        output[str(level)] = {"first":steps[first][0] if first is not None else None,
                              "restored_at":steps[restore][0] if restore is not None else None,"reexpanded_at":again}
    return output


def band_history(steps):
    occupied,first,transitions = Counter(),{},Counter()
    previous = "B1"
    for row in steps:
        state = row[9]
        occupied[state]+=1
        first.setdefault(state,row[0])
        transitions[previous+"_"+state]+=1
        previous = state
    return {"samples":dict(occupied),"first":first,"transitions":dict(transitions)}


def run():
    registration()
    m,mm,s,sm,selection = sources()
    dates,audit = market_inputs()
    if dates!=mm["dates"] or dates!=sm["dates"]:
        raise ValueError("observed and construction calendars differ")
    cells = keyed(rows(s,sm,"construction.jsonl.gz"),("day","entry","side"))
    market,census = validate_census(dates,rows(m,mm,"causal.jsonl.gz"),cells)
    old = keyed(rows(m,mm,"risk.jsonl.gz"),("day","entry","side"))
    if old.keys()!=cells.keys():
        raise ValueError("MR020 observed risk identities differ")
    book = defaultdict(list)
    for key,r in cells.items():
        if r["position"]:
            book[key[0]].append((key,r))
    positions,fixed,buffer,landmarks,states = [],[],[],[],[]
    for d in dates:
        grid,info = market_profile(d,audit)
        deadline = cutoff(grid,info)
        obs = mark_features(grid)
        for key,r in book[d]:
            p = r["position"]
            base = old[key]
            if base["paths"]["deadline"] and base["paths"]["deadline"]["end"]!=deadline:
                raise ValueError("inherited liquidation observation differs")
            parent,paths = base["paths"],{}
            for h in HORIZONS:
                inherited = parent.get(h)
                end = p["entry"]+45*60 if h=="45" else inherited["end"] if inherited else None
                v = geometry_path(grid,p,end) if end is not None and deadline is not None and end<=deadline else None
                if inherited and (not v or any(v[k]!=val for k,val in inherited.items())):
                    raise ValueError(f"MR020 fixed-risk parity differs at {key}/{h}")
                paths[h] = {k:x for k,x in v.items() if k!="steps"} if v else None
            identity = {"day":d,"entry":p["entry"],"side":p["side"],"id":p["position_id"]}
            positions.append(identity | {"position":p,"entry_feature":market[d,p["entry"]],
                                           "pcv1_common":bool(r["pcv1"]),"deadline":deadline})
            fixed.append(identity | {"paths":paths,"taxonomy":base["taxonomy"]})
            steps,land = mark_records(p,deadline,grid,obs,parent)
            buffer.append(identity | {"steps":steps,"last_supported":steps[-1][0] if steps else None})
            landmarks.append(identity | {"marks":land})
            states.append(identity | band_history(steps) | {"recovery":recovery_rows(steps)})
    results = {}
    for side,n in census.items():
        group = [r for r in fixed if r["side"]==side]
        results[side] = {"positions":n,"any_supported":sum(any(r["paths"].values()) for r in group),
                         "geometry_rows":sum(len(r["steps"]) for r in buffer if r["side"]==side),
                         "landmarks":{str(t):sum(x["known"] for r in landmarks if r["side"]==side for x in r["marks"]
                                                  if x["landmark"]==t) for t in LANDMARKS},
                         "fixed":{h:{"supported":len(g),"missing":n-len(g),
                             **{k:dist([v[k] for v in g]) for k in ("adverse","favorable","terminal","range","minimum_clearance","peak_consumption")},
                             "strict_penetration":sum(v["penetration_at"] is not None for v in g),
                             "strict_exceedance":{str(t):sum(v["adverse"]>t for v in g) for t in (5,10,15,20,30)}}
                             for h in HORIZONS for g in [[r["paths"][h] for r in group if r["paths"][h]]]}}
    meta = {"dates":dates,"option_outcomes_accessed":False,"code":fingerprints(MARKET_CODE),"selection":selection,
            "inputs":{"construction":sm["outputs_sha256"]["construction.jsonl.gz"],
                      "causal":mm["outputs_sha256"]["causal.jsonl.gz"],"risk":mm["outputs_sha256"]["risk.jsonl.gz"],
                      "profiles":{d:audit[d]["daily_sha256"] for d in dates}}}
    summary = {"sessions":148,"morning_marks":3552,"construction_attempts":7104,"selected":5195,
               "complete_opening":71,"incomplete_opening":77,"original_horizons_audited":list(ORIGINAL),
               "dynamic_columns":list(COLUMNS),"side":results}
    save("market",meta,{"market-summary.json":summary},{"positions.jsonl.gz":positions,"fixed-risk.jsonl.gz":fixed,
         "dynamic-buffer.jsonl.gz":buffer,"causal-landmarks.jsonl.gz":landmarks,"buffer-states.jsonl.gz":states})


if __name__=="__main__":
    run()
