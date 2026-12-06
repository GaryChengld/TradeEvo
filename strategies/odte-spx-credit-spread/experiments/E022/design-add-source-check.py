"""E022 design-stage ADD source check (not the formal coverage). Order: verify the raw-data SHA-256 against the frozen
E008 provenance record, then parse only other_indexes_history (time, add, vix, tick). No candle, trade, rule or
economic field is read. Files after 2026-11-24 are never opened. Usage: python -B e022_add_source_check.py OUT_JSON"""
import hashlib
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

RAW = Path("C:/Workspaces/sharedData/ODTE-SPX/rawdata")
PROV = Path("C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E008/phase3/provenance.json")
PROV_SHA = "d4c668999ddcc00aff5e4234742f5a39eb1add9f22033577092e19b0f5d7c331"
FIRST, LAST = "2026-04-01", "2026-11-24"


def sha(b):
    return hashlib.sha256(b).hexdigest()


# 1. verify provenance before parsing anything
pb = PROV.read_bytes()
if sha(pb) != PROV_SHA:
    sys.exit("provenance record hash mismatch")
want = json.loads(pb)["rawData"]["overall"]
names = sorted(n for n in (p.name for p in RAW.iterdir()) if n.endswith(".json") and
               f"{FIRST}.json" <= n <= f"{LAST}.json")
blobs = {n[:-5]: (RAW / n).read_bytes() for n in names}
overall = sha("".join(f"{d}:{sha(b)}\n" for d, b in blobs.items()).encode())
if overall != want:
    sys.exit(f"raw overall mismatch {overall} != {want}")

# 2. parse other_indexes_history only
month = defaultdict(list)
out = {"format": "e022-add-source-check/1", "rawFiles": len(blobs), "rawOverall": overall, "provenanceSha256": PROV_SHA,
       "closedDays": 0, "points": 0, "addPoints": 0, "addNonInteger": [], "addOutsidePm5000": [], "addEqualsVix": [],
       "addEqualsTick": [], "addSmallAbsLt30": [], "daysWithoutAdd": [], "firstAddTime": {}, "lastAddTime": {}}
gaps = defaultdict(int)
for d, b in blobs.items():
    j = json.loads(b)
    if j.get("session") == "closed":
        out["closedDays"] += 1
        continue
    hist = ((j.get("market_data") or {}).get("other_indexes_history")) or []
    times = []
    for p in hist:
        t = p.get("time")
        if t is None or t >= "16:00":
            continue
        out["points"] += 1
        a = p.get("add")
        if a is None or isinstance(a, bool) or not isinstance(a, (int, float)) or not math.isfinite(a):
            continue
        out["addPoints"] += 1
        times.append(t)
        if t >= "09:30":
            month[d[:7]].append(abs(a))
        if a != int(a):
            out["addNonInteger"].append([d, t, a])
        if abs(a) > 5000:
            out["addOutsidePm5000"].append([d, t, a])
        if p.get("vix") is not None and a == p.get("vix"):
            out["addEqualsVix"].append([d, t, a])
        if p.get("tick") is not None and a == p.get("tick"):
            out["addEqualsTick"].append([d, t, a])
        if abs(a) < 30:
            out["addSmallAbsLt30"].append([d, t, a])
    if not times:
        out["daysWithoutAdd"].append(d)
        continue
    out["firstAddTime"][d] = times[0]
    out["lastAddTime"][d] = times[-1]
    ts = sorted(int(x[:2]) * 60 + int(x[3:]) for x in times if "09:30" <= x <= "15:00")
    for x, y in zip(ts, ts[1:]):
        if y - x > 10:
            gaps[d] += 1
out["daysWithAGapOver10MinBetween0930And1500"] = len(gaps)
out["scaleByMonth (|ADD| from 09:30; median and max only)"] = {
    m: {"n": len(v), "medianAbs": statistics.median(v), "maxAbs": max(v)} for m, v in sorted(month.items())}
for k in ("addNonInteger", "addEqualsVix", "addEqualsTick", "addSmallAbsLt30", "addOutsidePm5000"):
    out[k + "Count"] = len(out[k])
    out[k] = out[k][:40]
first = sorted(out.pop("firstAddTime").values())
last = sorted(out.pop("lastAddTime").values())
out["firstAddTimeRange"] = [first[0], first[len(first) // 2], first[-1]] if first else None
out["lastAddTimeRange"] = [last[0], last[len(last) // 2], last[-1]] if last else None
with open(sys.argv[1], "x", encoding="utf-8", newline="\n") as f:
    f.write(json.dumps(out, indent=1) + "\n")
print(json.dumps({k: v for k, v in out.items() if not isinstance(v, list)}, indent=1))
