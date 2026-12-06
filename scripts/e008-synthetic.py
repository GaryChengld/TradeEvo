"""E008 synthetic data and configs for the end-to-end and performance checks (no real data is read or written).

  data     DIR --days N [--seed S]: N synthetic ODTE-SPX day files (weekdays from 2020-01-02) under DIR/rawdata,
           about the size of real files (5-minute SPX candles 09:30-15:55, VIX and ADD every minute, GEX at 08:00)
  configs  OUT_DIR: research configs from the v3 config (trace off): research-REAL.json (arm A template) and
           v22-NONE-weights.json (v3 with both ADD weights 0, version 22 shape) for the synthetic runs

Synthetic dates are in 2020, far before every real period; nothing here is a research input.
"""

import argparse
import copy
import datetime as dt
import json
import math
import random
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
V3 = REPO / "strategies" / "odte-spx-credit-spread" / "odte-spx-credit-spread.json"
RESEARCH_CLASS = "com.tradeevo.strategies.odtespx.AddOverrideOdteStrategy"


def weekdays(n, start=dt.date(2020, 1, 2)):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


def synthetic_day(date, rng):
    """One day: an SPX random walk with drift regimes, VIX near 18 and an ADD walk that often follows SPX."""
    spx = 4800 + rng.uniform(-50, 50)
    vwap_num = vwap_den = 0.0
    candles = []
    drift = rng.choice((-0.6, -0.2, 0.0, 0.2, 0.6))
    t = dt.datetime.fromisoformat(f"{date}T09:30")
    for _ in range(78):
        o = spx
        path = [o]
        for _ in range(5):
            path.append(path[-1] + drift + rng.gauss(0, 1.6))
        c = path[-1]
        h, lo = max(path) + rng.uniform(0, 0.8), min(path) - rng.uniform(0, 0.8)
        v = rng.randint(50000, 200000)
        vwap_num += (h + lo + c) / 3 * v
        vwap_den += v
        candles.append({"t": t.strftime("%H:%M"), "o": round(o, 2), "h": round(h, 2), "l": round(lo, 2),
                        "c": round(c, 2), "v": v, "vwap": round(vwap_num / vwap_den, 2)})
        spx = c
        t += dt.timedelta(minutes=5)
    vix = 18 + rng.uniform(-3, 3)
    add = rng.uniform(-400, 400)
    history = []
    t = dt.datetime.fromisoformat(f"{date}T09:30")
    for _ in range(391):
        vix = max(9.0, vix + rng.gauss(0, 0.04) - drift * 0.01)
        add = max(-2500.0, min(2500.0, add + rng.gauss(0, 40) + drift * 25))
        point = {"time": t.strftime("%H:%M"), "vix": round(vix, 2), "add": round(add)}
        if rng.random() < 0.01:
            del point["add"]          # an occasional missing ADD point
        history.append(point)
        t += dt.timedelta(minutes=1)
    mid = round(candles[0]["o"] / 5) * 5
    return {"timestamp": f"{date} 16:00 ET",
            "market_data": {"spx": {"candles_5m": candles}, "other_indexes_history": history},
            "market_summary": {"timestamp": f"{date}T08:00:00-05:00",
                               "gex_data": {"call_wall": mid + 50, "put_wall": mid - 50,
                                            "gamma_regime": rng.choice(("positive", "negative"))}},
            "positions": []}


def write_dataset(directory, n, seed=1):
    rng = random.Random(seed)
    ds = Path(directory) / "rawdata"
    ds.mkdir(parents=True, exist_ok=False)
    days = weekdays(n)
    for d in days:
        (ds / f"{d}.json").write_text(json.dumps(synthetic_day(d, rng)), encoding="utf-8", newline="\n")
    return days


def research_config(mode="REAL"):
    cfg = json.loads(V3.read_text(encoding="utf-8"))
    cfg["strategyClass"] = RESEARCH_CLASS
    cfg["version"] = 22
    cfg["settings"]["trace"] = False
    cfg["settings"]["addOverride"] = {"mode": mode, "callRule": "call-add-weak", "putRule": "put-add-strong"}
    return cfg


def zero_weight_config():
    cfg = json.loads(V3.read_text(encoding="utf-8"))
    cfg["version"] = 22
    cfg["settings"]["trace"] = False
    cfg["settings"]["points"] = dict(cfg["settings"]["points"], **{"call-add-weak": 0, "put-add-strong": 0})
    return cfg


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("data")
    a.add_argument("dir")
    a.add_argument("--days", type=int, default=146)
    a.add_argument("--seed", type=int, default=1)
    b = sub.add_parser("configs")
    b.add_argument("out")
    args = ap.parse_args(argv)
    if args.cmd == "data":
        days = write_dataset(args.dir, args.days, args.seed)
        print(json.dumps({"first": days[0], "last": days[-1], "count": len(days)}))
    else:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        for name, cfg in (("research-REAL.json", research_config()), ("v22-NONE-weights.json", zero_weight_config())):
            p = out / name
            if p.exists():
                sys.exit(f"{p} exists")
            p.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
