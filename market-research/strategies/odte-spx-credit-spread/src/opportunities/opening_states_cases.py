"""Fixed MR014 cases and observed-market charts."""

from html import escape

from morning.replay import at_clock
from opening_states_stats import cost
from phase1.data import clock, label

COLORS = {"add": "#27776c", "tick": "#2d6b9b", "vix": "#9e5426"}


def select_cases(rows, paths):
    choices = {name: None for name in ("initial_reversal", "established", "lower_consolidation", "upper_consolidation",
                                       "lower_retest", "upper_retest", "return_inside", "repeated_transitions",
                                       "similar_positive", "similar_negative")}
    pool = []
    for row in rows:
        path = paths[row["day"], row["entry"]].get("30")
        state = row["state"]
        if not state or not path:
            continue
        side = state if state != "inside" else row["previous_state"]
        outward = path["by_side"][side]["outward_return_bp"] if side in ("L", "U") else None
        chosen = {"day": row["day"], "entry": row["entry"], "state": state, "edge": side,
                  "outward_return_bp": outward}
        if state != "inside" and outward:
            pool.append((row, chosen))
        criteria = {"initial_reversal": state != "inside" and row["age_bin"] == "initial" and outward < 0,
                    "established": state != "inside" and row["age_bin"] in ("15–25m", "30m+"),
                    "lower_consolidation": state == "L" and row["pattern"] == "consolidation",
                    "upper_consolidation": state == "U" and row["pattern"] == "consolidation",
                    "lower_retest": row["events"].get("L", {}).get("retest") == "outside",
                    "upper_retest": row["events"].get("U", {}).get("retest") == "outside",
                    "return_inside": state == "inside" and row["transition"] is not None,
                    "repeated_transitions": row["known_transitions"] >= 3}
        for name, present in criteria.items():
            if present and choices[name] is None:
                choices[name] = chosen
    def candidates():
        for a, ac in pool:
            if ac["outward_return_bp"] <= 0:
                continue
            for b, bc in pool:
                if bc["outward_return_bp"] >= 0 or a["day"] == b["day"] or a["state"] != b["state"]:
                    continue
                r = cost(a, b, a["state"], same_age=True)
                if r is None:
                    continue
                width = abs(a["market"]["or_width_bp"] - b["market"]["or_width_bp"])
                if width <= 20:
                    yield (r + width / 20, a["day"], a["entry"], b["day"], b["entry"]), ac, bc
    similar = min(candidates(), key=lambda item: item[0], default=None)
    if similar:
        _, choices["similar_positive"], choices["similar_negative"] = similar
    return choices


def chart(path, name, row, observed, forward):
    start, stop = clock("09:30"), clock("13:00")
    rows = [r for r in observed if start <= r["at"] <= stop]
    left, right = 82, 1034
    bx = lambda t: left + (right - left) * (t - start) / (stop - start)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1070" height="670" viewBox="0 0 1070 670">',
             '<rect width="1070" height="670" fill="white"/>',
             '<g fill="#203247" font-family="Arial,sans-serif" font-size="12">']

    def text(x, y, value, size=12):
        parts.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}">{escape(str(value))}</text>')

    def line(x1, y1, x2, y2, color, dashed=False):
        dash = ' stroke-dasharray="5 3"' if dashed else ""
        parts.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{color}"{dash}/>')

    text(left, 28, f'{row["day"]} | {name.replace("_", " ")}', 20)
    text(left, 51, f'Observable at {label(row["entry"])} ET | State {row["state"]} | Age {row["age_bin"]} | '
                   f'Known transitions {row["known_transitions"]}')
    text(left, 70, f'Hindsight: blue shading is the next 30 minutes. SPX return {forward["close_return_bp"]:+.2f} bp.')
    candles = [(r["at"], r["candle"]) for r in rows if r["candle"]]
    for field, top, height in (("spx", 98, 234), ("add", 363, 68), ("tick", 462, 68), ("vix", 556, 68)):
        bottom = top + height
        for a, b, color in ((start, clock("10:00"), "#eceff1"), (row["entry"], forward["end_at"], "#e3f1fc")):
            parts.append(f'<rect x="{bx(a):.2f}" y="{top}" width="{bx(b)-bx(a):.2f}" height="{height}" fill="{color}"/>')
        for t in range(start, stop + 1, 1800):
            line(bx(t), top, bx(t), bottom, "#dbe5ed")
            if field == "vix":
                text(bx(t) - 12, bottom + 17, label(t), 10)
        text(left, top - 6, "SPX (points) | VWAP proxy (purple) | ORH/ORL (gray dashed)" if field == "spx" else field.upper())
        if field == "spx":
            series = [(r["at"], r["candle"]["vwap"] if r["candle"] else None) for r in rows]
            values = [c[k] for _, c in candles for k in ("high", "low")]
        else:
            series = [(at_clock(r["indicator_available_et"]), r["context"][field])
                      if r["indicator_available_et"] is not None else (r["at"], None) for r in rows]
            values = []
        values += [v for _, v in series if v is not None]
        if values:
            low, high = min(values), max(values)
            y = lambda v: bottom - 4 - (v - low) / (high - low or 1) * (height - 8)
            for val in (low, (low + high) / 2, high):
                line(left, y(val), right, y(val), "#dbe5ed")
                text(10, y(val) + 3, f"{val:,.2f}", 10)
            if field == "spx":
                for t, candle in candles:
                    color = "#2c7869" if candle["spx"] >= candle["open"] else "#b85947"
                    line(bx(t), y(candle["low"]), bx(t), y(candle["high"]), color)
                    a, b = sorted((y(candle["open"]), y(candle["spx"])))
                    parts.append(f'<rect x="{bx(t)-2.4:.2f}" y="{a:.2f}" width="4.8" height="{max(1,b-a):.2f}" fill="{color}"/>')
                for key in ("low", "high"):
                    level = y(row["opening"][key])
                    line(bx(row["opening"]["available_at"]), level, right, level, "#647481", True)
            previous = None
            for t, value in series:
                if value is None or not start <= t <= stop:
                    previous = None
                    continue
                if previous is not None:
                    line(bx(previous[0]), y(previous[1]), bx(t), y(value), COLORS.get(field, "#8a5aad"))
                previous = (t, value)
        else:
            text(left + 12, top + 24, "Unavailable")
        line(bx(row["entry"]), top, bx(row["entry"]), bottom, "#203247", True)
    text(left, 658, "ET | Complete-bar availability shown. Indicator receipt timing is unverified.", 10)
    parts.append("</g></svg>")
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")
