"""H5 data-availability inspection (NOT the H5 diagnostic). EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.

Question: can the existing five-minute SPX candles and VIX rows of the registered calendar support an intrabar excursion diagnostic
for the trades of RUN-001, and what would be missing? This tool only counts what the day files contain. It prices nothing, computes
no excursion, no trigger and no P&L, reads only the approved channels (candle o/h/l/c and the VIX time series) through the existing
extractor, and opens only the registered calendar's day files (never a date after 2026-11-24). Output goes to a NEW directory.
"""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))
from iracs import economic as E  # noqa: E402
from iracs import economic_run as R  # noqa: E402
from iracs.calendar import Session  # noqa: E402
from iracs.data import extract_raw, validate  # noqa: E402

LABEL = R.LABEL
FIRST, LAST = R.FIRST_MARK, E.DELAYED_LAST                 # the marks any trade can use: 09:35 to 15:50
MARKS = list(range(FIRST, LAST + 1, E.GRID))


def label_minute(text):
    """Minute of day for a clock label, or None when it is not HH:MM or H:MM with ASCII digits and an ASCII colon."""
    found = re.fullmatch(r"([0-9]{1,2}):([0-9]{2})", text) if isinstance(text, str) else None
    return int(found.group(1)) * 60 + int(found.group(2)) if found else None


def inspect_day(payload, day):
    """Structural counts of one day file. No price is used beyond testing whether a candle's high or low lies outside its open and close."""
    bars, vix = extract_raw(payload)
    prefix = validate(Session(day), LAST, bars, vix)
    cause = Counter()
    for m in MARKS:
        b = prefix.bars.get(m)
        v = prefix.vix.get(m)
        bar_ok = b is not None and b.status == "AVAILABLE"
        vix_ok = v is not None and v.status == "AVAILABLE"
        cause["USABLE" if bar_ok and vix_ok else "BAR_UNUSABLE_ONLY" if not bar_ok and vix_ok else "VIX_UNUSABLE_ONLY" if bar_ok and not vix_ok else "BOTH_UNUSABLE"] += 1
        if not bar_ok:
            cause["bar_status:" + (b.status if b else "ABSENT")] += 1
        if not vix_ok:
            cause["vix_status:" + (v.status if v else "ABSENT")] += 1
    ranges, up, down, flat_range = [], 0, 0, 0
    for m in MARKS:
        b = prefix.bars.get(m)
        if b is not None and b.status == "AVAILABLE":
            o, h, l, c = b.accepted
            up += h > max(o, c)
            down += l < min(o, c)
            flat_range += h == l
            ranges.append(h - l)
    labels = [r["time"] for r in vix]
    minutes = [label_minute(t) for t in labels]
    malformed = sum(1 for m in minutes if m is None)
    unpadded = sum(1 for t, m in zip(labels, minutes) if m is not None and len(t) != 5)
    rows_in_window = [m for m in minutes if m is not None and FIRST - 5 <= m <= LAST]
    on_grid = [m for m in rows_in_window if m % E.GRID == 0]
    return {"cause": cause, "ranges": ranges, "bars_high_above_open_close": up, "bars_low_below_open_close": down, "bars_zero_range": flat_range,
            "candles_in_file": len(bars), "vix_rows_in_file": len(vix), "vix_rows_in_window": len(rows_in_window),
            "vix_rows_on_five_minute_grid": len(on_grid), "vix_rows_off_grid": len(rows_in_window) - len(on_grid),
            "vix_labels_malformed": malformed, "vix_labels_unpadded": unpadded,
            "vix_channel_absent": int("other_indexes_history" not in json.loads(payload).get("market_data", {}))}


def quantiles(xs):
    xs = sorted(xs)
    if not xs:
        return None
    q = lambda p: float(xs[min(len(xs) - 1, int(p * (len(xs) - 1)))])
    return {"min": float(xs[0]), "p10": q(0.1), "median": q(0.5), "p90": q(0.9), "max": float(xs[-1])}


def summarize(per_day):
    total = Counter()
    ranges = []
    keys = ("bars_high_above_open_close", "bars_low_below_open_close", "bars_zero_range", "candles_in_file", "vix_rows_in_file",
            "vix_rows_in_window", "vix_rows_on_five_minute_grid", "vix_rows_off_grid", "vix_labels_malformed", "vix_labels_unpadded", "vix_channel_absent")
    sums = Counter()
    for d in per_day.values():
        total.update(d["cause"])
        ranges.extend(d["ranges"])
        sums.update({k: d[k] for k in keys})
    marks = len(per_day) * len(MARKS)
    available_bars = marks - sum(v for k, v in total.items() if k in ("BAR_UNUSABLE_ONLY", "BOTH_UNUSABLE"))
    return {"dates": len(per_day), "marks_per_date": len(MARKS), "marks_total": marks,
            "marks_usable_bar_and_vix": total["USABLE"], "marks_unusable": marks - total["USABLE"],
            "unusable_share_pct": round(100 * (marks - total["USABLE"]) / marks, 2) if marks else None,
            "unusable_by_cause": {k: total[k] for k in ("BAR_UNUSABLE_ONLY", "VIX_UNUSABLE_ONLY", "BOTH_UNUSABLE")},
            "status_counts": {k: v for k, v in sorted(total.items()) if ":" in k},
            "bars_available": available_bars, "bars_with_high_above_open_and_close": sums["bars_high_above_open_close"],
            "bars_with_low_below_open_and_close": sums["bars_low_below_open_close"], "bars_with_zero_range": sums["bars_zero_range"],
            "bar_range_points": quantiles(ranges), "candles_per_file_total": sums["candles_in_file"],
            "vix_rows_per_file_total": sums["vix_rows_in_file"], "vix_rows_in_trading_window": sums["vix_rows_in_window"],
            "vix_rows_on_five_minute_grid": sums["vix_rows_on_five_minute_grid"], "vix_rows_off_grid": sums["vix_rows_off_grid"],
            "vix_labels_malformed": sums["vix_labels_malformed"], "vix_labels_unpadded": sums["vix_labels_unpadded"],
            "dates_without_vix_channel": sums["vix_channel_absent"],
            "dates_with_any_unusable_mark": sum(1 for d in per_day.values() if d["cause"]["USABLE"] < len(MARKS))}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw-dir", required=True)
    ap.add_argument("--authorized-calendar", required=True)
    ap.add_argument("--expected-calendar-sha256", required=True)
    ap.add_argument("--output-dir", required=True, help="must not exist")
    args = ap.parse_args(argv)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=False)
    cal_bytes = Path(args.authorized_calendar).read_bytes()
    if hashlib.sha256(cal_bytes).hexdigest() != args.expected_calendar_sha256:
        raise SystemExit("the authorized calendar differs from the registered one")
    calendar = json.loads(cal_bytes)["dates"]
    late = [d for d in calendar if d > R.LAST_ALLOWED_DATE]
    if late:
        raise SystemExit(f"calendar contains dates after {R.LAST_ALLOWED_DATE}")
    per_day, hashes = {}, []
    for day in calendar:
        payload = (Path(args.raw_dir) / f"{day}.json").read_bytes()
        hashes.append(f"{day}:{hashlib.sha256(payload).hexdigest()}")
        per_day[day] = inspect_day(payload, day)
    result = {"label": LABEL, "note": "structure only; no excursion, trigger or P&L was computed", "summary": summarize(per_day)}
    data = json.dumps(result, indent=1, sort_keys=True).encode()
    with open(out / "inspection.json", "xb") as handle:
        handle.write(data)
    manifest = {"label": LABEL, "tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "calendar_sha256": args.expected_calendar_sha256, "raw_day_files_sha256": hashlib.sha256("\n".join(hashes).encode()).hexdigest(),
                "dates": len(calendar), "outputs": {"inspection.json": hashlib.sha256(data).hexdigest()}}
    with open(out / "manifest.json", "xb") as handle:
        handle.write(json.dumps(manifest, indent=1, sort_keys=True).encode())
    print(json.dumps(manifest, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
