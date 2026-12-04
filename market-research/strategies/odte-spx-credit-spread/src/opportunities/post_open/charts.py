"""Render MR002-S01 coverage, risk, and Opening Range diagnostics."""

from hashlib import sha256
import json

from morning.audit import SOURCE, opened_file
from morning.charts import BOTTOM, COLORS, LEFT, RIGHT, TOP, Chart, clock_axis, line_chart
from morning.replay import at_clock
from phase1.data import clock, label

from .source import DEADLINE, EXTENDED, OPEN, START


def coverage_comparison(path, summary):
    chart = Chart("Original Scenario B versus post-Opening Range",
                  "Percent of 145 opened analyzable days, same 13:00 deadline and quality criteria.")
    fields = (("Baseline", "baseline"), ("Robust", "robust"), ("Stable robust", "stable_robust"),
              ("Two robust", "two_robust"))
    for i, (name, field) in enumerate(fields):
        x = LEFT + i * 227 + 32
        chart.text(x, BOTTOM + 22, name, 12)
        for j, variant in enumerate(("original", "post_open")):
            pct = summary["cases"][variant][field + "_pct_all_days"] * 100
            height = pct / 100 * 273
            chart.rect(x + 57 * j, BOTTOM - height, 50, height, COLORS[j])
            chart.text(x + 57 * j, BOTTOM - height - 5, f"{pct:.1f}%", 11)
    chart.line(LEFT, BOTTOM, RIGHT, BOTTOM)
    chart.text(LEFT, 449, "Blue original 09:30–12:00     Orange post-Opening Range 10:00–12:00", 12)
    chart.save(path)


def selection_risk(path, summary):
    chart = Chart("Earliest-first versus quality-first",
                  "Case B after 10:00, up to two trades, conservative per-trade distributions. Whiskers p05–p95.")
    for index, (title, field) in enumerate((("Net P&L (USD)", "net_pnl_dollars"), ("Marked MAE (USD)", "mae_dollars"))):
        left = LEFT + index * 465
        right = left + 402
        groups = [(method, summary["cases"]["post_open"]["selections"][method + "_2"]["trade_distributions"]["conservative"][field])
                  for method in ("earliest", "quality")]
        low = min(group["p05"] for _, group in groups)
        high = max(group["p95"] for _, group in groups)
        high = high if high > low else low + 1

        def x(value):
            return left + (value - low) / (high - low) * (right - left)

        chart.text(left, 111, title, 16)
        for k in range(5):
            value = low + (high - low) * k / 4
            chart.line(x(value), 132, x(value), BOTTOM)
            chart.text(x(value) - 5, BOTTOM + 18, f"{value:.0f}", 10)
        for i, (method, group) in enumerate(groups):
            y = 205 + i * 88
            shade = COLORS[i]
            chart.line(x(group["p05"]), y, x(group["p95"]), y, shade, 2)
            chart.rect(x(group["p25"]), y - 8, x(group["p75"]) - x(group["p25"]), 16, shade)
            chart.line(x(group["median"]), y - 13, x(group["median"]), y + 13, "#132130", 2)
            chart.text(left, y - 25, f"{method}  median {group['median']:.1f}  n={group['n']}")
    chart.save(path)


def profile_for(day, audit):
    source = opened_file(SOURCE, "daily", day, ".json").read_bytes()
    if sha256(source).hexdigest() != audit["source_files"][day]["daily_sha256"]:
        raise ValueError(f"archived SPX profile fingerprint mismatch: {day}")
    return json.loads(source)


def spx_chart(path, zone, profile, opening):
    rep = zone["representative_earliest"]
    chart = Chart(f"{zone['date']} {zone['side']} robust post-Opening Range example",
                  f"SPX completed candles, 09:30–10:00 Opening Range, representative entry {rep['entry_et']} ET.")
    observations = [(clock(stamp), point["candle"]["spx"]) for stamp, point in profile["observations"].items()
                    if point["candle"] is not None and clock(stamp) <= DEADLINE]
    x = clock_axis(chart, list(range(OPEN, DEADLINE + 1, 1800)))
    lo = min([spot for _, spot in observations] + ([opening["low"]] if opening else []))
    hi = max([spot for _, spot in observations] + ([opening["high"]] if opening else []))
    hi = hi if hi > lo else lo + 1

    def y(value):
        return BOTTOM - (value - lo) / (hi - lo) * (BOTTOM - TOP)

    chart.rect(x(OPEN), TOP, x(START) - x(OPEN), BOTTOM - TOP, "#edf3e8")
    chart.text(x(OPEN) + 18, TOP + 19, "Observation only", 12)
    if opening:
        for name in ("low", "high"):
            value = opening[name]
            chart.line(x(START), y(value), RIGHT, y(value), COLORS[2], 1, True)
            chart.text(RIGHT - 105, y(value) - 5, f"OR {name} {value:.1f}", 10)
    for value in (lo, (lo + hi) / 2, hi):
        chart.text(LEFT - 70, y(value) + 4, f"{value:,.1f}", 11)
    for (a, before), (b, after) in zip(observations, observations[1:]):
        if b - a <= 300:
            chart.line(x(a), y(before), x(b), y(after), COLORS[0], 2)
    for start, end in zone["robust_core_periods_et"]:
        w = x(at_clock(end)) - x(at_clock(start))
        chart.rect(x(at_clock(start)), BOTTOM - 9, max(3, w), 9, "#59aa8b")
    for at, shade in ((rep["entry_second"], COLORS[2]), (rep["baseline"]["exit_second"], COLORS[1]),
                      (rep["conservative"]["exit_second"], COLORS[3])):
        chart.line(x(at), TOP, x(at), BOTTOM, shade, 2, True)
    availability = "Opening Range complete" if opening and opening["observed_candles"] == opening["expected_candles"] else (
        "Opening Range partial or unavailable")
    chart.text(LEFT, 444, f"{availability} · Green entry · Orange baseline exit · Violet conservative exit", 11)
    chart.save(path)


def examples(directory, zones, audit):
    selected = []
    for side in ("PUT", "CALL"):
        eligible = [zone for zone in zones if zone["case"] == "post_open" and zone["category"] == "robust"
                    and zone["side"] == side and zone["stable"]]
        fall_back = None
        for zone in eligible:
            profile = profile_for(zone["date"], audit)
            source = profile["observations"].get("10:00", {})
            opening = source.get("opening_range_observed")
            if fall_back is None:
                fall_back = (zone, profile, opening)
            if opening and opening["observed_candles"] == opening["expected_candles"]:
                fall_back = (zone, profile, opening)
                break
        if fall_back:
            zone, profile, opening = fall_back
            name = f"{zone['date']}-{side.lower()}-opening-range.svg"
            spx_chart(directory / name, zone, profile, opening)
            selected.append({"chart": name, "zone": zone["zone_id"], "representative": zone["representative_earliest"]})
    return selected


def charts(directory, summary, firsts, records, zones, audit):
    ticks = list(range(START, EXTENDED + 1, 1800))
    cumulative = {}
    for field, name in (("robust_pct_all_days", "Robust (all days)"),
                        ("robust_conditional_pct", "Robust (jointly assessable days)"),
                        ("stable_robust_pct_all_days", "Stable robust"), ("two_robust_pct_all_days", "Two robust")):
        cumulative[name] = [(START, 0), *((clock(row["before_et"]), 100 * row[field] if row[field] is not None else None)
                                          for row in summary["cumulative"])]
    line_chart(directory / "cumulative-robust-coverage.svg", "Cumulative robust opportunity coverage since 10:00",
               "Fixed 13:00 deadline; exclusive entry cutoffs; stable means at least two adjacent eligible marks.",
               cumulative, 100, "Days %", ticks)
    first = {}
    for kind in ("robust_any", "stable_robust"):
        bins = {clock(row["bin_start_et"]): row["days"] for row in firsts
                if row["variant"] == "post_open" and row["bin_minutes"] == 15 and row["kind"] == kind
                and row["bin_start_et"] != "none"}
        first[kind.replace("_", " ")] = [(at, bins.get(at, 0)) for at in range(START, clock("12:00"), 900)]
    line_chart(directory / "first-post-opening-opportunity.svg", "First robust entry or stable zone after 10:00",
               "Unique dates per 15-minute bin, main 10:00–12:00 entry interval and 13:00 deadline.",
               first, max(value for series in first.values() for _, value in series), "Trading days", ticks)
    window = summary["quarter_hours"]
    series = {label: [(clock(row["start_et"]), 100 * row[field] if row[field] is not None else None) for row in window]
              for field, label in (("robust_rate_given_paired", "Robust / jointly assessable"),
                                   ("favorable_rate_given_assessable", "Favorable / assessable"))}
    line_chart(directory / "robust-rate-by-quarter-hour.svg", "Opportunity rates by 15-minute entry interval",
               "Existing two fixed policies and three spread configurations, fixed 13:00 deadline.",
               series, 100, "Candidate cells %", ticks)
    coverage_comparison(directory / "original-vs-post-opening.svg", summary)
    selection_risk(directory / "selector-risk-and-pnl.svg", summary)
    return examples(directory, zones, audit)
