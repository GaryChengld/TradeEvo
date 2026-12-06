import json
import sys

r = json.load(open("C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E008/phase3/descriptive-analysis.json"))
K = ['total', 'meanDaily', 'perTrade', 'profitFactor', 'winRate', 'avgWin', 'avgLoss', 'maxDrawdown', 'maxTradeLoss',
     'worst5', 'worst10', 'trades', 'sides.CALL', 'sides.PUT', 'stops.perTrade', 'stops.first5', 'stops.first10',
     'stops.overshootGross', 'stops.overshootPerStop', 'stops.overshootPerDay', 'path.entry.initialDistancePts.mean',
     'path.fixed30.distanceAt30mEm.mean', 'path.fixed60.distanceAt60mEm.mean', 'path.fixed60.nearStrike60.true',
     'path.horizon.horizonBreached.true', 'path.holding.breached.true']


def g(x):
    if x is None:
        return '-'
    return f'{x:.3g}' if abs(x) < 10 else f'{x:.0f}'


mode = sys.argv[1]
cells = sys.argv[2].split(",") if len(sys.argv) > 2 else list(r["cells"])
periods = sys.argv[3].split(",") if len(sys.argv) > 3 else ['combined', 'development', 'reference']
for c in cells:
    o = r['cells'][c]
    if mode == "main":
        for p in periods:
            print('==', c, p)
            for k in K:
                d, cc = o['D'][p][k], o['C'][p][k]
                print(f'{k:36s} A {g(o["A"][p][k]):>7} B {g(o["B"][p][k]):>7} C {g(cc.get("median")):>7} '
                      f'D {g(d.get("median")):>7} | D b/e/a {d.get("below")}/{d.get("equal")}/{d.get("above")} '
                      f'C b/e/a {cc.get("below")}/{cc.get("equal")}/{cc.get("above")}')
    elif mode == "dist":
        for arm in ("C", "D"):
            for p in periods:
                for k in ("total", "meanDaily", "perTrade", "maxDrawdown", "trades"):
                    d = o[arm][p][k]
                    print(c, arm, p, k, {x: g(d[x]) if isinstance(d[x], float) else d[x] for x in
                                         ("mean", "sd", "min", "p5", "p25", "median", "p75", "p95", "max", "iqr",
                                          "seedsSharingAValue", "v3", "below", "equal", "above", "v3Rank")})
    elif mode == "band":
        for p in periods:
            b = o["DfrequencyBand"][p]
            print(c, p, "band", b["band"], "seeds", b["seeds"])
            for k, d in b["metrics"].items():
                print("   ", k, {x: g(d[x]) if isinstance(d[x], float) else d[x] for x in
                                 ("min", "p5", "p25", "median", "p75", "p95", "max", "v3", "below", "equal", "above",
                                  "v3Rank") if x in d})
    elif mode == "groups":
        for name, gr in o["groups"].items():
            for part in ("all", "CALL", "PUT"):
                for p in periods:
                    m = gr[part][p]
                    print(c, name, part, p, {k: g(m[k]) for k in
                                             ("trades", "total", "perTrade", "winRate", "avgWin", "avgLoss",
                                              "stops.perTrade", "stops.first5", "stops.first10",
                                              "stops.overshootGross", "path.entry.initialDistancePts.mean",
                                              "path.fixed30.distanceAt30mEm.mean", "path.fixed60.nearStrike60.true",
                                              "path.horizon.horizonBreached.true")})
    elif mode == "resel":
        print(c, json.dumps(o["reselection"]))
