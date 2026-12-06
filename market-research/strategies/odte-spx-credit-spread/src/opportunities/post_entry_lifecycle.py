"""MR025 exact archived lifecycles, competing exits, and stop accounting."""
from collections import Counter, defaultdict
from math import fsum, isclose
from statistics import mean

from displacement_market import dist
from location_metrics import diff, share, validate_lifecycle
from post_entry_market import COLUMNS, geometry_path
from risk_discovery_market import SIGN, path

SCENARIOS = ("baseline","conservative")
CAUSES = ("stop_loss","profit_target","deadline_liquidation")
POST = (5,10,15,30,60,120,"deadline")
ELAPSED = ((0,15),(15,30),(30,60),(60,90),(90,120),(120,None))
CLOCK = ((0,39600),(39600,43200),(43200,46800),(46800,50400),(50400,None))


def stats(values):
    return dist([v for v in values if v is not None])


def scenario_state(frame):
    if frame["resolved"]:
        return frame["exit_reason"]
    return frame["assessment_status"]


def stop_class(holding, at):
    if not holding:
        return "G5"
    crossed = holding["short_cross_at"]
    touch = holding["short_touch_at"]
    if crossed is not None:
        return "G1" if crossed<at or holding["terminal_clearance_points"]<0 else "G4"
    return "G2" if touch is not None else "G3"


def stop_accounting(p, f, source):
    validate_lifecycle(p,f,f["scenario"])
    if not f["resolved"] or f["exit_reason"]!="stop_loss":
        raise ValueError("expected a resolved original stop")
    event = f["exit_event"]
    c, debit = f["credit"],event["debit_points"]
    margin = debit-2*c
    if (margin<=0 or not isclose(margin*100,f["stop_overshoot"],abs_tol=1e-8)
            or not isclose((debit-c)*100,-f["gross"],abs_tol=1e-8)
            or not isclose(-f["gross"]+f["explicit_fee"],-f["pnl"],abs_tol=1e-8)):
        raise ValueError("inherited stop arithmetic differs")
    if source is None or source["exit"]!=event["exit_second"] or source["reason"]!="stop_loss" or (
            not isclose(source["adjusted_exit_debit"],debit,abs_tol=1e-9)):
        raise ValueError("MR020 archived stop identity differs")
    return margin


def cash_components(a,b):
    dc = (b["credit"]-a["credit"])*100
    dd = (b["exit_event"]["debit_points"]-a["exit_event"]["debit_points"])*100
    fee = b["explicit_fee"]-a["explicit_fee"]
    delta = b["pnl"]-a["pnl"]
    if not isclose(dc-dd-fee,delta,abs_tol=1e-8):
        raise ValueError("payoff scenario accounting differs")
    return {"net":delta,"credit":dc,"exit_debit":-dd,"fees":-fee,
            "exit_minutes":(b["exit_event"]["exit_second"]-a["exit_event"]["exit_second"])/60}


def margin_components(credit_a,credit_b,head_a,head_b):
    debit_a,debit_b = 2*credit_a-head_a,2*credit_b-head_b
    debit = debit_b-debit_a
    threshold = -2*(credit_b-credit_a)
    delta = head_a-head_b
    if not isclose(debit+threshold,delta,abs_tol=1e-9):
        raise ValueError("common-mark stop-margin arithmetic differs")
    return {"delta_margin":delta,"delta_debit":debit,"threshold_component":threshold,
            "debit_baseline":debit_a,"debit_conservative":debit_b}


def archive_marks(frame, archived, t):
    known = {r["at"]:r["debit_buffer"] for r in archived["marks"]} if archived else {}
    event = frame["exit_event"]
    if frame["resolved"]:
        end = event["exit_second"]
        if any(not t<at<=end for at in known):
            raise ValueError("valuation mark falls outside original lifecycle")
        margin = 2*frame["credit"]-event["debit_points"]
        if end in known and not isclose(known[end],margin,abs_tol=1e-9):
            raise ValueError("archived exit mark changed")
        known[end] = margin
    return known


def lifecycle(p, archive, stop_sources, grid, mark_rows):
    prices, stops = {}, []
    key = {k:p[k] for k in ("day","side","entry")}
    identity = key | {"id":p["position_id"]}
    steps = {r[0]:dict(zip(COLUMNS,r)) for r in mark_rows}
    for s in SCENARIOS:
        f = archive["pricing"][s]
        validate_lifecycle(p,f,s)
        source = stop_sources.get((p["position_id"],s))
        known = archive_marks(f,source,p["entry"])
        end = f["exit_event"]["exit_second"] if f["resolved"] else None
        old = f["holding_market"]
        archived_end = (f["exit_event"] or {}).get("exit_second")
        reconstructed = geometry_path(grid,p,archived_end) if archived_end is not None else None
        if old and (not reconstructed or not isclose(reconstructed["adverse"],old["adverse_points"],abs_tol=1e-8)
                    or not isclose(reconstructed["favorable"],old["favorable_points"],abs_tol=1e-8)
                    or reconstructed["touch_at"]!=old["short_touch_at"] or reconstructed["penetration_at"]!=old["short_cross_at"]):
            raise ValueError(f"archived holding risk differs: {p['position_id']}")
        holding = reconstructed if end is not None else None
        tracked = [x for at,x in steps.items() if end is not None and at<=end] if holding else []
        candidate = identity | {"scenario":s,"outcome":f,"status":scenario_state(f),"end":end,
            "headroom":sorted(known.items()),"last_lifecycle_observed":end or max(known,default=p["entry"]),
            "holding":{k:v for k,v in holding.items() if k!="steps"} if holding else None,
            "unresolved_archive_holding_diagnostic":old if end is None else None,
            "holding_samples":{"count":len(tracked),"above_quarter":sum(x["net"]>=.25 for x in tracked),
                               "above_half":sum(x["net"]>=.5 for x in tracked),
                               "above_three_quarters":sum(x["net"]>=.75 for x in tracked),
                               "at_or_beyond_one":sum(x["net"]>=1 for x in tracked),
                               "adverse_close":sum(x["move"]>0 for x in tracked),
                               "five_minute_observation_equivalents":5*len(tracked)} if holding else None}
        prices[s] = candidate
        if not f["resolved"] or f["exit_reason"]!="stop_loss":
            continue
        margin = stop_accounting(p,f,source)
        previous = max((at for at in known if at<end),default=None)
        before,at = steps.get(previous),steps.get(end)
        previous_window = path(grid,previous,end,before["spot"],p["side"]) if previous and before else None
        stops.append(identity | {"scenario":s,"stop":end,"previous":previous,"minutes":f["hold"],"credit":f["credit"],
              "threshold":2*f["credit"],"adjusted_debit":f["exit_event"]["debit_points"],"raw_debit":source["raw_exit_debit"],
              "planned":f["planned_stop"],"actual_gross":-f["gross"],"actual_net":-f["pnl"],"fee":f["explicit_fee"],
              "margin":margin,"overshoot":f["stop_overshoot"],"stop_band":at["band"] if at else "B6",
              "overshoot_to_credit":f["stop_overshoot_ratio"],"overshoot_to_gross":f["stop_overshoot"]/-f["gross"],
              "geometry":stop_class(old,end),"historical_strike_status":f["exit_strike_order"],
              "prior_penetration":old["short_cross_at"]<end if old and old["short_cross_at"] is not None else False if old else None,
              "penetrated":old["short_cross_at"] is not None if old else None,"touch":old["short_touch_at"] is not None if old else None,
              "potential_stop_bar_penetration":bool(at["bar_clearance"]<0) if at else None,
              "prior_clearance":before["clearance"] if before else None,"close_clearance":old["terminal_clearance_points"] if old else None,
              "minimum_ohlc_clearance":old["short_clearance_points"] if old else None,
              "peak_buffer":old["max_consumption"] if old else None,"adverse":old["adverse_points"] if old else None,
              "current":at,"prior_margin":-known[previous] if previous is not None else None,
              "prior_minutes":(end-previous)/60 if previous else None,"stop_interval_market_range":previous_window["range"] if previous_window else None,
              "stop_interval_adverse_close":diff(at["move"],before["move"]) if at and before else None,
              "stop_interval_vix_change":diff(at["vix"],before["vix"]) if at and before else None,
              "modeled_debit_change":diff(f["exit_event"]["debit_points"],2*f["credit"]-known[previous]) if previous else None,
              "taxonomy":source["price_path"],"trajectory":{str(m):{"feature":steps.get(end-m*60),
                  "margin":-known[end-m*60] if end-m*60 in known else None} for m in (30,15,10,5,0)}})
    return prices,stops


def recovery(p, stop, side_fixed, grid, deadline):
    at = stop["stop"]
    bar = grid.get(at//300*300)
    expected = bar["candle"]["spx"] if bar and bar["at"]==at and bar["candle"] else None
    sign = SIGN[p["side"]]
    adverse_to_stop = sign*(expected-p["spot"]) if expected is not None else None
    out = {}
    for label in POST:
        end = deadline if label=="deadline" else at+60*label
        obs = path(grid,at,end,expected,p["side"]) if end and deadline and end<=deadline else None
        no_touch = side_fixed["deadline"]["touch_at"] is None if side_fixed["deadline"] else None
        if not obs:
            out[str(label)] = {"supported":False,"R6":no_touch,"R7":True}
            continue
        bars = [(t,grid[t//300*300]["candle"]) for t,_,_ in obs["steps"]]
        close = lambda b:b["spx"]
        good = lambda b:b["low" if sign==1 else "high"]
        adverse = lambda b:b["high" if sign==1 else "low"]
        def first(get,predicate):
            return next((t for t,b in bars if predicate(get(b))),None)
        halfway_close = first(close,lambda x:sign*(expected-x)>=adverse_to_stop/2) if adverse_to_stop>0 else None
        halfway_ohlc = first(good,lambda x:sign*(expected-x)>=adverse_to_stop/2) if adverse_to_stop>0 else None
        restore_close = first(close,lambda x:sign*(p["spot"]-x)>=0)
        restore_ohlc = first(good,lambda x:sign*(p["spot"]-x)>=0)
        otm_close = first(close,lambda x:sign*(p["short"]-x)>0)
        otm_ohlc = first(good,lambda x:sign*(p["short"]-x)>0)
        out[str(label)] = ({"supported":True,"R7":False,"R1":obs["adverse"]>10,"R2":obs["adverse"]>20,
            "R3_close":halfway_close is not None if adverse_to_stop>0 else None,
            "R3_ohlc":halfway_ohlc is not None if adverse_to_stop>0 else None,
            "R4_close":restore_close is not None,"R4_ohlc":restore_ohlc is not None,
            "R5_close":bool(otm_close) if stop["penetrated"] else None,"R5_ohlc":bool(otm_ohlc) if stop["penetrated"] else None,
            "R6":no_touch,"halfway_close_at":halfway_close,"halfway_ohlc_at":halfway_ohlc,
            "restore_close_at":restore_close,"restore_ohlc_at":restore_ohlc,
            "first_post_stop_penetration":first(adverse,lambda x:sign*(x-p["short"])>0),
            "beyond_adverse_extreme_through_stop":max(0,adverse_to_stop+obs["adverse"]-stop["adverse"]) if stop["adverse"] is not None else None,
            "toward_strike_change":sign*(expected-p["short"])+obs["terminal"]} |
            {k:obs[k] for k in ("adverse","favorable","terminal","duration","end","peak_at")})
    return out


def economics(rows):
    rs = [r["outcome"] for r in rows if r["outcome"]["resolved"]]
    pnl = [r["pnl"] for r in rs]
    wins,losses = [v for v in pnl if v>0],[v for v in pnl if v<0]
    win,loss = mean(wins) if wins else None, -mean(losses) if losses else None
    ex = mean(pnl) if pnl else None
    if pnl and not isclose((len(wins)*(win or 0)-len(losses)*(loss or 0))/len(pnl),ex,abs_tol=1e-9):
        raise ValueError("expectancy identity differs")
    return {"selected":len(rows),"resolved":len(rs),"states":dict(Counter(r["status"] for r in rows)),
            "breakeven":sum(v==0 for v in pnl),"win_rate":share(len(wins),len(rs)),"average_win":win,"average_loss":loss,
            "break_even_win_rate_without_flats":share(loss,win+loss) if win is not None and loss is not None else None,
            "profit_factor":share(fsum(wins),-fsum(losses)),"expectancy":ex,"net":stats(pnl),
            "by_exit_contribution_per_resolved":{c:share(fsum(r["pnl"] for r in rs if r["exit_reason"]==c),len(rs)) for c in CAUSES},
            "mean_explicit_fee":mean(r["explicit_fee"] for r in rs) if rs else None,
            "gross_stop_overshoot":fsum(r["stop_overshoot"] for r in rs if r["exit_reason"]=="stop_loss"),
            "hold":stats([r["hold"] for r in rs])}


def time_event(r):
    return ((r["end"]-r["entry"])/60,r["status"]) if r["end"] is not None else (
        (r["last_lifecycle_observed"]-r["entry"])/60,"censored")


def competing(rows):
    grouped = defaultdict(Counter)
    eligible = [r for r in rows if r["status"]!="entry_ineligible"]
    for r in eligible:
        t,c = time_event(r)
        grouped[t][c]+=1
    at_risk = len(eligible)
    survival = 1.
    cif = dict.fromkeys(CAUSES,0.)
    output = []
    for t,c in sorted(grouped.items()):
        if not at_risk or sum(c.values())>at_risk:
            raise ValueError("invalid competing risk inventory")
        for cause in CAUSES:
            cif[cause]+=survival*c[cause]/at_risk
        event_n = sum(v for k,v in c.items() if k!="censored")
        survival*=1-event_n/at_risk
        output.append({"minutes":t,"risk":at_risk,"events":dict(c),"remaining":at_risk-sum(c.values()),
                       "survival":survival,"incidence":cif.copy()})
        at_risk-=sum(c.values())
    return output


def intervals(rows, clock=False):
    bounds = CLOCK if clock else ELAPSED
    eligible = [r for r in rows if r["status"]!="entry_ineligible"]
    data = []
    for low,hi in bounds:
        high = hi if hi is not None else float("inf")
        starts,entrants,supported,at_end = 0,0,0,0
        events = Counter()
        starting_stops = 0
        entrant_stops = 0
        for r in eligible:
            t,c = time_event(r)
            origin = r["entry"] if clock else 0
            finish = origin+(t*60 if clock else t)
            observed = r["last_spx_observed"] if clock else (
                (r["last_spx_observed"]-r["entry"])/60 if r["last_spx_observed"] is not None else None)
            inside = low<=finish<high if clock else (low<finish<=high or low==0 and finish==0)
            start = origin<=low and (finish>=low if clock else finish>low)
            starts+=int(start)
            entrants+=int(clock and low<origin<high)
            supported+=int(bool(observed and max(low,origin)<min(high,finish,observed)))
            at_end+=int(origin<high<=finish if clock else finish>high)
            if inside:
                events[c]+=1
                if c=="stop_loss":
                    starting_stops+=int(start)
                    entrant_stops+=int(clock and origin>low)
        data.append({"start":low,"end":hi,"initial":len(rows),"open_at_start":starts,"new_entries":entrants,
                     "observable":supported,"exits":dict(events),"open_at_end":at_end,
                     "interval_stop_incidence":share(starting_stops,starts),
                     "entrant_stop_incidence":share(entrant_stops,entrants),
                     "crude_stop_fraction":share(events["stop_loss"],len(rows))})
    return data
