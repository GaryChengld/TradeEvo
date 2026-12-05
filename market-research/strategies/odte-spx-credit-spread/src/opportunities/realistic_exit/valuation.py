"""Reconstruct time-valid debit paths and calculate afternoon exposure."""

from math import isclose

from pattern_discovery.pricing_clock import batch_requests, delayed_marks, market_grid, pair_requests, path_for, qualify, value
from phase1.data import BAR, clock
from .policy import adjust_debit, inherited, path_result, prepare

CLOCKS = ("0", "15")
CASES = ("baseline", "conservative")
AFTERNOON = (clock("12:00"), clock("13:00"), clock("14:00"))


def find_paths(profile, cells, config, policies, calc):
    grid = market_grid(profile["observations"])
    close = clock(profile["data"]["session_close_et"])
    opened = clock(config["session_open"])
    forced = clock(profile["daily"]["forced_liquidation_nominal_et"])
    last = max(p.proxy(close, config["indicator_capture_delay_seconds"]) for p in policies)
    marks = {clock_: delayed_marks(grid, int(clock_), config["indicator_capture_delay_seconds"], last)[0]
             for clock_ in CLOCKS}
    orders = {(r["entry_second"], r["side"], r["spread"]):
              {"direction":r["side"],"short_strike":r["short"],"long_strike":r["long"],"width":r["width"],
               "entry_et":r["feature_id"].split("/")[-1]}
              for r in cells if r["short"] is not None}
    # Named clocks avoid requesting the old MR004 carry probes.
    request = batch_requests(orders.values(), grid, marks)
    prices = calc.price(request, opened, close)
    paths = {}
    for (at, side, spread), order in orders.items():
        nominal = at // BAR * BAR
        for clock_, vals in marks.items():
            if nominal in vals:
                paths[at,side,spread,clock_] = path_for(order,grid,vals,prices,nominal)
    return grid, close, forced, marks, orders, paths, len(request)


def candidate_rows(cells, paths, config, policies, close, forced):
    old = {(r["entry_second"],r["side"],r["spread"],r["policy"]):r for r in cells}
    unique = {(r["entry_second"],r["side"],r["spread"]):r for r in cells}
    prices = {r["id"]:r for r in config["scenarios"] if r["id"] in CASES}
    if set(prices)!=set(CASES) or any(r["iv_factor"]!=1 for r in prices.values()):
        raise ValueError("unexpected parent pricing parameters")
    rows = []
    for key,r in unique.items():
        width = r["width"]
        prepared = {}
        for clock_ in CLOCKS:
            path = paths.get((*key,clock_),[])
            for name, scenario in prices.items():
                prepared[clock_,name] = prepare(path,scenario,width,
                    config["quality"]["maximum_observation_gap_minutes"]*60,config["contract_multiplier"])
        for policy in policies:
            archive = old.get((*key,policy.identity))
            item = {k:r[k] for k in ("date","feature_id","entry_second","side","spread","width","spot","short","long")}
            ref = r["candidate_id"].rsplit("/",1)[0]
            item.update(policy=policy.identity,policy_key=policy.key,candidate_id=ref+"/"+policy.identity,clocks={})
            for clock_ in CLOCKS:
                path = paths.get((*key,clock_),[])
                engine = {"vix":r["clocks"][clock_]["vix"]}
                for price, scenario in prices.items():
                    if archive:
                        outcome = inherited(path,width,scenario,config,forced,close,policy,archive["clocks"][clock_][price])
                    else:
                        credit, prepared_marks = prepared[clock_,price]
                        outcome = path_result(path,credit,prepared_marks,policy,width,scenario,config,close)
                    engine[price] = outcome
                engine["class"] = qualify(engine["baseline"]["status"],engine["conservative"]["status"])
                item["clocks"][clock_] = engine
            rows.append(item)
    return rows, prices


def penetration(grid, start, end, side, short, *, after=None):
    if short is None:
        return {"bar":None,"close":None,"observed":0,"scheduled":0}
    pts = [r for r in grid.values() if start < r["at"] <= end and (after is None or after < r["at"])]
    candles = [r["candle"] for r in pts if r["candle"]]
    edge = "low" if side=="PUT" else "high"
    hit = lambda p: p<short if side=="PUT" else p>short
    known = len(pts)==len(candles) and bool(pts)
    def compare(key):
        return True if any(hit(r[key]) for r in candles) else False if known else None
    return {"bar":compare(edge),"close":compare("spx"),"observed":len(candles),"scheduled":len(pts)}


def compact_risk(trade, row, path, scenario, grid, policy, close, config):
    event = trade["outcome"]
    exit_time = event["exit_second"] if event else policy.cutoff(close)
    pl = policy.proxy(close,config["indicator_capture_delay_seconds"])
    at = trade["entry"]
    spread = trade["spread_width"]
    mult = config["contract_multiplier"]
    credit = trade["credit_points"]
    crossing = {str(t): at<t<=exit_time for t in AFTERNOON}
    spot = penetration(grid,at,min(exit_time,pl),row["side"],trade["short"])
    late_spot = penetration(grid,at,min(exit_time,pl),row["side"],trade["short"],after=clock("13:00")) if crossing[str(clock("13:00"))] else None
    before = clock("12:55")+config["indicator_capture_delay_seconds"]
    by_time = {p[0]:adjust_debit(p[2],scenario,spread) for p in path[1:] if p[0]<=exit_time}
    incremental = added_mae = checkpoint_mae = None
    if event and event["exit_second"]>clock("13:00") and before in by_time:
        reference = by_time[before]
        incremental = (reference-event["debit_points"])*mult
        complete = all(t in by_time for t in range(at+BAR,event["exit_second"]+1,BAR))
        if complete:
            previous = max((credit,*(d for t,d in by_time.items() if t<=before)))
            after = max((reference,*(d for t,d in by_time.items() if t>before)))
            added_mae = max(0.0,(after-previous)*mult)
            checkpoint_mae = max(0.0,(after-reference)*mult)
    return {"open_at":crossing,"liquidation_proxy":pl,
            "proxy_exit":bool(event and event["reason"]=="deadline_liquidation"),
            "unresolved_cutoff":event is None,"stop_after_13":bool(event and event["reason"]=="stop_loss"
                                                                        and event["exit_second"]>clock("13:00")),
            "stop_after_14":bool(event and event["reason"]=="stop_loss" and event["exit_second"]>clock("14:00")),
            "stop_overshoot_dollars":max(0.0,(event["debit_points"]-(1+policy.stop)*credit)*mult)
            if event and event["reason"]=="stop_loss" else None,
            "strike":spot,"afternoon_strike":late_spot,"incremental_after_13":incremental,"added_mae_after_13":added_mae,
            "checkpoint_adverse_after_13":checkpoint_mae}


def gamma_marks(trades, orders, marks, prices, calc, close, opened, bump, multiplier):
    """Calculate only checkpoints actually reached in the D chronological books."""
    queue, req = [], set()
    for trade in trades:
        if trade["policy_key"]!="D":
            continue
        clock_ = trade["clock"]
        stop = trade["risk"]
        trade["gamma"] = {}
        checkpoints = [(wall,wall-300+10) for wall in AFTERNOON[1:] if stop["open_at"][str(wall)]]
        if stop["proxy_exit"] or stop["unresolved_cutoff"]:
            checkpoints.append((clock("15:00"),stop["liquidation_proxy"]))
        order = orders[trade["entry"],trade["side"],trade["spread"]]
        for wall,stamp in checkpoints:
            trade["gamma"][str(wall)] = None
            mark = marks[clock_].get(stamp // BAR * BAR)
            if mark is None or mark.at!=stamp or not trade["entry"]<stamp:
                continue
            for spot in (mark.spot-bump,mark.spot,mark.spot+bump):
                req.update(pair_requests(mark,order,spot))
            queue.append((trade,wall,mark,order))
    if not queue:
        return 0
    valued = calc.price(sorted(req),opened,close)
    for trade,wall,mark,order in queue:
        scenario = prices[trade["pricing"]]
        debits = [adjust_debit(value(mark,order,valued,mark.spot+d*bump),scenario,order["width"])
                  for d in (-1,0,1)]
        trade["gamma"][str(wall)] = -(debits[0]-2*debits[1]+debits[2])*multiplier/(bump*bump)
    return len(req)
