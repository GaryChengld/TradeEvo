#!/usr/bin/env python3
"""Independent outcome-free coverage count for E021 (cross-check implementation)."""
import argparse
import datetime
import decimal
import hashlib
import json
import os
import re
import sys
from decimal import Decimal

RANGE_START = "2026-04-01"
RANGE_END = "2026-11-24"
FILE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.json$")
T_RE = re.compile(r"^(\d{2}):(\d{2})$")
FULL_LABELS = ["09:30", "09:35", "09:40", "09:45", "09:50", "09:55"]
SHORT_LABELS = FULL_LABELS[1:]
FIELDS = ("o", "h", "l", "c", "vwap")


def _date_ok(name_date):
    try:
        datetime.date.fromisoformat(name_date)
    except ValueError:
        return False
    return True


def in_range(d):
    return RANGE_START <= d <= RANGE_END


def read_raw_bytes(raw_dir, d):
    """The only place raw files are opened; refuses dates outside the range."""
    if not in_range(d):
        raise ValueError("refusing to open raw file for out-of-range date " + d)
    with open(os.path.join(raw_dir, d + ".json"), "rb") as f:
        return f.read()


def list_dates(raw_dir):
    out = []
    for name in os.listdir(raw_dir):
        m = FILE_RE.match(name)
        if m and _date_ok(m.group(1)) and in_range(m.group(1)):
            out.append(m.group(1))
    return sorted(out)


def parse_json(data):
    return json.loads(data.decode("utf-8"), parse_float=Decimal, parse_int=Decimal,
                      parse_constant=lambda s: Decimal(s))


def is_num(v):
    return isinstance(v, Decimal) and not v.is_nan()


def valid_t(t):
    if not isinstance(t, str):
        return False
    m = T_RE.match(t)
    return bool(m) and int(m.group(1)) < 24 and int(m.group(2)) < 60


def get_candles(content):
    try:
        c = content["market_data"]["spx"]["candles_5m"]
    except (KeyError, TypeError):
        return []
    if not isinstance(c, list):
        return []
    return [r for r in c if isinstance(r, dict) and valid_t(r.get("t"))]


def day_range(content):
    recs = get_candles(content)
    labels = [r["t"] for r in recs]
    has0930 = "09:30" in labels
    res = {"status": "UNKNOWN", "reason": None, "has0930": has0930, "high": None,
           "low": None, "mid": None}
    if has0930:
        typ, req = "FULL", FULL_LABELS
    elif "09:35" in labels:
        typ, req = "SHORT", SHORT_LABELS
    else:
        res["reason"] = "NO_OPENING_BAR"
        return res
    bars = []
    for lab in req:
        m = [r for r in recs if r["t"] == lab]
        if not m:
            res["reason"] = "MISSING_BAR"
            return res
        if len(m) > 1:
            res["reason"] = "INVALID_BAR"
            return res
        r = m[0]
        if not all(is_num(r.get(k)) for k in FIELDS):
            res["reason"] = "INVALID_BAR"
            return res
        h, l, c = r["h"], r["l"], r["c"]
        if not (h.is_finite() and l.is_finite() and c.is_finite()
                and h > 0 and l > 0 and c > 0 and h >= l and l <= c <= h):
            res["reason"] = "INVALID_BAR"
            return res
        bars.append(r)
    high = max(b["h"] for b in bars)
    low = min(b["l"] for b in bars)
    if high == low:
        res["reason"] = "ZERO_WIDTH"
        return res
    res.update(status=typ, high=high, low=low, mid=(high + low) / 2)
    return res


def dec_or_none(v):
    return None if v is None else Decimal(str(v))


def classify_entry(e, days, excluded):
    out = {"date": e["date"], "entryTime": e["entryTime"], "side": e["side"],
           "status": "UNKNOWN", "reason": None, "position": None, "blocked": False,
           "vwapAgree": None}
    pct = dec_or_none(e.get("spxVsVwapPct"))
    if pct is not None and pct != 0:
        out["vwapAgree"] = (pct < 0) if e["side"] == "CALL" else (pct > 0)
    day = days.get(e["date"])
    if e["date"] in excluded:
        out["reason"] = "EXCLUDED_DAY"
    elif e["entryTime"] < "10:00:00":
        out["reason"] = "NOT_YET"
    elif day is None:
        out["reason"] = "NO_OPENING_BAR"  # no raw file in range for this date
    elif day["status"] == "UNKNOWN":
        out["reason"] = day["reason"]
    elif e.get("spx") is None:
        out["reason"] = "NO_SPX"
    else:
        spx = Decimal(str(e["spx"]))
        high, low, mid = day["high"], day["low"], day["mid"]
        out["status"] = day["status"]
        if spx > high:
            pos = "ABOVE"
        elif spx > mid:
            pos = "UPPER"
        elif spx == mid:
            pos = "MID"
        elif spx >= low:
            pos = "LOWER"
        else:
            pos = "BELOW"
        out["position"] = pos
        out["blocked"] = ((e["side"] == "CALL" and spx > mid)
                          or (e["side"] == "PUT" and spx < mid))
    return out


def run(raw_dir, extracted_path, out_path):
    if os.path.exists(out_path):
        raise FileExistsError("output exists: " + out_path)
    days, sha = {}, {}
    for d in list_dates(raw_dir):
        data = read_raw_bytes(raw_dir, d)
        sha[d] = hashlib.sha256(data).hexdigest()
        days[d] = day_range(parse_json(data))
    with open(extracted_path, "r", encoding="utf-8") as f:
        ext = json.load(f)
    excluded = {x["date"] for x in ext.get("excludedDates", [])}
    entries = [classify_entry(e, days, excluded) for e in ext.get("entries", [])]
    out_days = {}
    for d, r in days.items():
        out_days[d] = {"status": r["status"], "reason": r["reason"],
                       "has0930": r["has0930"],
                       "high": None if r["high"] is None else str(r["high"]),
                       "low": None if r["low"] is None else str(r["low"])}
    result = {"days": out_days, "entries": entries, "rawSha256": sha}
    if os.path.exists(out_path):
        raise FileExistsError("output exists: " + out_path)
    with open(out_path, "x", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    return result


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", required=True)
    ap.add_argument("--extracted", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        run(a.raw_dir, a.extracted, a.out)
    except Exception as ex:  # noqa: BLE001
        print("error: %s" % ex, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
