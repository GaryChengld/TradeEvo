"""SVG charts for matched effects, MAE distributions, and archived SPX cases."""

from morning.charts import BOTTOM, COLORS, LEFT, RIGHT, TOP, Chart, clock_axis
from phase1.data import clock, label


def effect_chart(path, rankings, scope, side):
    chosen = []
    seen = set()
    for row in rankings:
        if row["scope"] == scope and row["side"] == side and row["feature"] not in seen:
            chosen.append(row)
            seen.add(row["feature"])
        if len(chosen) == 8:
            break
    if not chosen:
        return
    chart = Chart(f"{side} matched SPX and OR feature associations",
                  f"{scope} entries. Standardized positive-minus-negative session means with 95% block intervals.")
    plotted = []
    for row in chosen:
        difference = row["session_weighted_difference"]
        standardized = row["standardized_difference"]
        if difference:
            factor = standardized / difference
            low, high = row["block_ci95_low"] * factor, row["block_ci95_high"] * factor
        else:
            low = high = standardized
        plotted.append((row, low, high))
    cap = max(.25, max(max(abs(lo), abs(hi)) for _, lo, hi in plotted))
    left = LEFT + 180

    def x(effect):
        return left + (effect + cap) / (2 * cap) * (RIGHT - left)

    for fraction in (-1, -.5, 0, .5, 1):
        value = cap * fraction
        chart.line(x(value), TOP, x(value), BOTTOM, "#273850" if fraction == 0 else "#dae3eb")
        chart.text(x(value) - 13, BOTTOM + 20, f"{value:.2f}", 11)
    for i, (row, lo, hi) in enumerate(plotted):
        y = TOP + 20 + i * 34
        chart.text(28, y + 4, f"{row['feature']} (T−{row['lag_minutes']} min)", 11)
        chart.line(x(lo), y, x(hi), y, COLORS[0], 2)
        chart.dot(x(row["standardized_difference"]), y, COLORS[0])
        chart.text(RIGHT - 52, y - 7, str(row["sessions"]) + " days", 10)
    chart.text(LEFT, 448, "Highest absolute effects by distinct feature. Feature ranking is exploratory.", 11)
    chart.save(path)


def mae_chart(path, outcomes):
    groups = {"quality_one", "all_robust_cells", "baseline_only", "losing_any_assessable", "baseline_stop_loss"}
    rows = [r for r in outcomes if r["group"] in groups and r["conservative_mae_dollars"]["n"]]
    chart = Chart("Conservative marked MAE by descriptive population",
                  "Primary entry interval. Whiskers p05–p95, box p25–p75. Selection groups use hindsight.")
    left = LEFT + 153
    cap = max(row["conservative_mae_dollars"]["p95"] for row in rows)

    def x(value):
        return left + value / cap * (RIGHT - left)

    for i in range(5):
        value = cap * i / 4
        chart.line(x(value), TOP, x(value), BOTTOM)
        chart.text(x(value) - 15, BOTTOM + 21, f"{value:.0f}")
    for i, row in enumerate(rows):
        q = row["conservative_mae_dollars"]
        y = TOP + 13 + i * 28
        c = COLORS[0] if row["side"] == "PUT" else COLORS[1]
        chart.text(20, y + 4, f"{row['side']} {row['group'].replace('_', ' ')}  n={q['n']:,}", 10)
        chart.line(x(q["p05"]), y, x(q["p95"]), y, c, 2)
        chart.rect(x(q["p25"]), y-3, x(q["p75"])-x(q["p25"]), 6, c)
        chart.dot(x(q["median"]), y, c)
    chart.text(LEFT, 448, "Conservative marked MAE, USD per modeled spread")
    chart.save(path)


def case_chart(path, name, record):
    date = record["date"]
    chart = Chart(f"{date}  {name.replace('_', ' ')}", "SPX observed completed closes, New York time.")
    seen = [(r["at_second"], r["candle"]["spx"]) for r in record["available_plot_marks"] if r["candle"]]
    low, high = min(v for _, v in seen), max(v for _, v in seen)
    high = high if high > low else low + 1
    x = clock_axis(chart, list(range(clock("09:30"), clock("13:00") + 1, 1800)))

    def y(value):
        return BOTTOM - (value-low) / (high-low) * (BOTTOM-TOP)

    chart.rect(x(clock("09:30")), TOP, x(clock("10:00"))-x(clock("09:30")), BOTTOM-TOP, "#edf3e8")
    for level in (low, (low + high) / 2, high):
        chart.line(LEFT, y(level), RIGHT, y(level))
        chart.text(20, y(level)+4, f"{level:,.1f}", 10)
    for (t0, spot0), (t1, spot1) in zip(seen, seen[1:]):
        if t1 - t0 <= 300:
            chart.line(x(t0), y(spot0), x(t1), y(spot1), COLORS[0], 2)
    for name, example in record["illustrations"].items():
        if example:
            t = clock(example["entry_et"][:5]) + int(example["entry_et"][6:])
            color = COLORS[1] if name == "worst_assessable_negative" else COLORS[2]
            chart.line(x(t), TOP, x(t), BOTTOM, color, 2, True)
    counts = record["primary_counts"]
    chart.text(LEFT, 444, f"OR observed bars: {record['opening_observed_bars']}/6 · stable cells: {counts.get('stable_robust', 0)}"
               f" · isolated cells: {counts.get('isolated_robust', 0)} · orange least favorable assessable entry", 11)
    chart.save(path)


def context_chart(path, rows):
    chart = Chart("Archived indicator context sensitivity",
                  "Core matched sample. Session mean differences under two assumed source-label delays. These fields are outside the causal analysis.")
    row_index = {(r["side"],r["timing_assumption"],r["feature"]):r for r in rows if r["scope"]=="core" and r["lag_minutes"]==0}
    for i, (side, feature) in enumerate((
        ("PUT","vix_change_15m"),("CALL","vix_change_15m"),("PUT","add_change_15m"),("CALL","add_change_15m"),
        ("PUT","tick_change_15m"),("CALL","tick_change_15m"),("PUT","spot_minus_gamma_flip_bp"),
        ("CALL","spot_minus_gamma_flip_bp"),
    )):
        y = TOP+22+i*34
        chart.text(LEFT, y, f"{side}  {feature}", 13)
        for j, label in enumerate(("10","15","reported_gamma_marker")):
            r=row_index.get((side,label,feature),{})
            q=r.get("session_differences",{})
            if "median" in q:
                chart.text(LEFT+300+j*182, y, f"{label}: {q['median']:+.2f} ({r['days']} days)", 12)
    chart.save(path)


def charts(directory, snapshots, ranked, examples, outcomes, context):
    for scope in ("primary", "core"):
        for side in ("PUT", "CALL"):
            effect_chart(directory / f"matched-{scope}-{side.lower()}.svg", ranked, scope, side)
    mae_chart(directory / "conservative-mae-distributions.svg", outcomes)
    context_chart(directory / "indicator-context-timing.svg", context)
    for name, record in examples.items():
        if record and name != "similar_opening_contradictory_pair":
            case_chart(directory / f"{record['date']}-{name}.svg", name, record)
    pair = examples["similar_opening_contradictory_pair"]
    if pair:
        for kind in ("positive", "contradictory"):
            case_chart(directory / f"{pair[kind]['date']}-similar-or-{kind}.svg", f"similar opening {kind}", pair[kind])
