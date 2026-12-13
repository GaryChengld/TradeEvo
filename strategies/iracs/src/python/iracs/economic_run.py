"""IR014-A run assembly: sealed decisions + sealed geometry + later bars -> economic results.

EXPLORATORY - NOT CONFIRMED, MODEL-PRICED. This glues the engine in ``economic`` to its inputs. All pricing goes through a
callback (the Java mark adapter in a real run, a hand-set stub in tests), so nothing here prices an option.
"""
from decimal import Decimal as D
import json
from pathlib import Path

from . import economic as E
from .calendar import Session, clock_text
from .data import extract_raw, validate

LABEL = "EXPLORATORY - NOT CONFIRMED, MODEL-PRICED"
LAST_ALLOWED_DATE = "2026-11-24"          # dates after this stay sealed and are never opened
VARIANTS = ("V00", "V01", "V03", "V06", "V11", "V17", "V21")
BENCHMARK = "V01"
PAIRS = (("V03", "V11"), ("V06", "V03"), ("V17", "V03"), ("V21", "V03"))   # the registered PCMP pairs other than PCMP5
FILLS = ((0, "ZERO_DELAY"), (1, "ONE_BAR_DELAY"))
BLOCKS = (5, 10)
DRAWS = 10_000
SEED = 20261214
FIRST_MARK = 575
OPTION_TYPE = {"PCS": "PUT", "CCS": "CALL"}


def minute_of(text):
    hour, minute = text.split(":")
    return int(hour) * 60 + int(minute)


# ---------------------------------------------------------------------------------------------------------------------
# Inputs

def load_decisions(path):
    """Variant -> day -> record from the sealed S3-C decision file. The caller checks the file's sha256 first."""
    seal = json.loads(Path(path).read_bytes())
    table = {}
    for record in seal["records"]:
        if record["variant_id"] in VARIANTS:
            table.setdefault(record["variant_id"], {})[record["day"]] = record
    return seal["calendar"], table


def load_geometry(root):
    """(day, minute, side) -> row from the sealed C-S2 PRIMARY geometry (one commit marker or one legacy directory per day)."""
    rows = {}
    for day_dir in sorted(p for p in Path(root).iterdir() if p.is_dir()):
        commits = day_dir / ".iracs-commits"
        markers = list(commits.rglob("commit-*.json")) if commits.exists() else []
        if len(markers) == 1:
            records = day_dir / json.loads(markers[0].read_text())["attemptPath"] / "records.jsonl"
        else:
            legacy = [p for p in day_dir.iterdir() if p.is_dir() and not p.name.startswith(".")]
            if len(legacy) != 1:
                raise ValueError(f"geometry for {day_dir.name} is not exactly one published record set")
            records = legacy[0] / "records.jsonl"
        for line in records.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            rows[(row["day"], row["minute"], row["side"])] = row
    return rows


def market_day(raw_dir, day):
    """minute -> (spot, vix) for every 5-minute label up to 15:50 where the bar close and the same-time VIX are both
    available under the registered observation rules. A missing file or slot is simply absent (no carry-forward)."""
    if day > LAST_ALLOWED_DATE:
        raise PermissionError(f"{day} is after {LAST_ALLOWED_DATE}; those dates stay sealed")
    path = Path(raw_dir) / f"{day}.json"
    if not path.exists():
        return {}
    bars, vix = extract_raw(path.read_bytes())
    prefix = validate(Session(day), E.DELAYED_LAST, bars, vix)
    out = {}
    for minute, slot in prefix.bars.items():
        v = prefix.vix.get(minute)
        if slot.status == "AVAILABLE" and v is not None and v.status == "AVAILABLE":
            out[minute] = (slot.accepted[3], v.accepted[0])
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Entries and marks

def build_entries(calendar, decisions, geometry):
    """(variant, day) -> TradeResult-or-Entry. An ENTER whose geometry is not VALID is kept as NOT_EXECUTABLE."""
    entries = {}
    for variant in VARIANTS:
        for day in calendar:
            record = decisions[variant][day]
            if record["action"] != "ENTER":
                entries[(variant, day)] = E.no_trade(record["reason"])
                continue
            minute, side = minute_of(record["clock"]), record["side"]
            row = geometry.get((day, minute, side))
            if row is None:
                entries[(variant, day)] = E.TradeResult("NOT_EXECUTABLE", "GEOMETRY_MISSING")
            elif row["state"] != "VALID" or row["reason"] != "OK":
                entries[(variant, day)] = E.TradeResult("NOT_EXECUTABLE", f"GEOMETRY_{row['state']}_{row['reason']}")
            else:
                entries[(variant, day)] = E.Entry(variant, day, minute, side, D(row["shortStrike"]), D(row["longStrike"]),
                                                  D(row["normalizedCredit"]))
    return entries


def spread_key(entry):
    return (entry.day, entry.side, entry.short_strike, entry.long_strike)


def mark_requests(entries, market):
    """One leg-pricing request per (spread, mark minute, leg) that has a usable bar and VIX. A spread is priced from
    the bar after its earliest entry; marks at or before an entry are never requested."""
    earliest = {}
    for item in entries.values():
        if isinstance(item, E.Entry):
            key = spread_key(item)
            earliest[key] = min(earliest.get(key, item.minute), item.minute)
    requests = {}
    for key, minute0 in sorted(earliest.items()):
        day, side, short, long = key
        for minute in range(max(minute0 + E.GRID, FIRST_MARK), E.DELAYED_LAST + 1, E.GRID):
            if minute not in market[day]:
                continue
            spot, vix = market[day][minute]
            for strike in (short, long):
                leg_id = f"{day}|{minute}|{OPTION_TYPE[side]}|{strike}"      # legs shared by two spreads are priced once
                requests[leg_id] = {"id": leg_id, "minute": minute, "type": OPTION_TYPE[side], "strike": str(strike),
                                    "spot": str(spot), "vix": str(vix)}
    return list(requests.values())


def marks_for(entry, market, values):
    """minute -> Mark for one spread, from the priced legs. A minute with no usable bar or VIX is UNKNOWN."""
    out = {}
    option = OPTION_TYPE[entry.side]
    for minute in range(entry.minute + E.GRID, E.DELAYED_LAST + 1, E.GRID):
        if minute not in market[entry.day]:
            out[minute] = E.Mark(minute, "UNKNOWN")
            continue
        short = values.get(f"{entry.day}|{minute}|{option}|{entry.short_strike}")
        long = values.get(f"{entry.day}|{minute}|{option}|{entry.long_strike}")
        out[minute] = E.make_mark(minute, short, long)
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Run

def run(calendar, decisions, geometry, market, price_legs):
    """Everything in the specification, from already-loaded inputs. ``price_legs(requests) -> {id: Decimal | None}``."""
    entries = build_entries(calendar, decisions, geometry)
    values = price_legs(mark_requests(entries, market))
    results = {}          # (variant, scenario, fill) -> day -> TradeResult
    trades = []
    for (variant, day), item in sorted(entries.items()):
        for scenario in E.SCENARIOS:
            for delay, fill_name in FILLS:
                if isinstance(item, E.Entry):
                    outcome = E.simulate(item, marks_for(item, market, values), scenario, delay)
                else:
                    outcome = item
                results.setdefault((variant, scenario.name, fill_name), {})[day] = outcome
                if isinstance(item, E.Entry):
                    trades.append(trade_row(item, scenario.name, fill_name, outcome))
    support = {v: {d: bool(decisions[v][d]["supported"]) for d in calendar} for v in VARIANTS}
    return {"label": LABEL, "calendar_dates": len(calendar), "first_date": calendar[0], "last_date": calendar[-1],
            "variants": summarize_variants(calendar, results, support),
            "differences": summarize_differences(calendar, results, support)}, trades


def summarize_variants(calendar, results, support):
    out = {}
    for variant in VARIANTS:
        for scenario in E.SCENARIOS:
            for _, fill in FILLS:
                res = results[(variant, scenario.name, fill)]
                block = {"FULL_CALENDAR": population_metrics(calendar, res)}
                if variant != BENCHMARK:
                    common = E.common_dates(calendar, support[variant], support[BENCHMARK])
                    block["COMMON_SUPPORT_WITH_V01"] = population_metrics(common, res)
                out.setdefault(variant, {}).setdefault(scenario.name, {})[fill] = block
    return out


def population_metrics(dates, res):
    return {"dates": len(dates), "ADVERSE": E.metrics(dates, res, "ADVERSE"),
            "FAVOURABLE": E.metrics(dates, res, "FAVOURABLE")}


def summarize_differences(calendar, results, support):
    pairs = [(v, BENCHMARK) for v in VARIANTS if v != BENCHMARK] + list(PAIRS)
    out = {}
    for a, b in pairs:
        for scenario in E.SCENARIOS:
            for _, fill in FILLS:
                ra, rb = results[(a, scenario.name, fill)], results[(b, scenario.name, fill)]
                common = E.common_dates(calendar, support[a], support[b])
                for name, dates in (("FULL_CALENDAR", calendar), ("COMMON_SUPPORT", common)):
                    diff = E.paired_difference(dates, ra, rb)
                    low, high = diff.pop("_low_series"), diff.pop("_high_series")
                    diff["bootstrap_low"] = {f"block_{b_}": E.block_bootstrap_mean(low, b_, DRAWS, SEED) for b_ in BLOCKS}
                    diff["bootstrap_high"] = diff["bootstrap_low"] if low == high else {
                        f"block_{b_}": E.block_bootstrap_mean(high, b_, DRAWS, SEED) for b_ in BLOCKS}
                    out.setdefault(f"{a}_vs_{b}", {}).setdefault(scenario.name, {}).setdefault(fill, {})[name] = diff
    return out


def trade_row(entry, scenario, fill, r):
    def s(value):
        return None if value is None else E.money(value)
    return {"variant": entry.variant, "day": entry.day, "entry": clock_text(entry.minute), "side": entry.side,
            "short_strike": s(entry.short_strike), "long_strike": s(entry.long_strike), "raw_credit": s(entry.raw_credit),
            "scenario": scenario, "fill": fill, "status": r.status, "reason": r.reason, "credit": s(r.credit),
            "trigger": None if r.trigger_minute is None else clock_text(r.trigger_minute),
            "fill_time": None if r.fill_minute is None else clock_text(r.fill_minute), "fill_debit": s(r.fill_debit),
            "debit_clamped": r.debit_clamped, "gross": s(r.gross), "fee": s(r.fee), "net": s(r.net),
            "net_low": s(r.net_low), "net_high": s(r.net_high), "market": s(r.market), "adjustment": s(r.adjustment),
            "gaps_before_exit": r.gaps_before_exit, "stop_class": r.stop_class,
            "stop_at_unchanged_value": r.stop_at_unchanged_value, "target_impossible": r.target_impossible}


# ---------------------------------------------------------------------------------------------------------------------
# Report

def render_report(results):
    """A plain Markdown summary of the numbers in ``results``. Every number is also in the JSON."""
    lines = [f"# IR014-A economic backtest results\n", f"**{LABEL}.** Five-minute marks priced by the frozen Black-Scholes "
             f"model, not market quotes. {results['calendar_dates']} registered dates, {results['first_date']} to "
             f"{results['last_date']}. S4 verdicts are unchanged by anything here.\n"]
    for scenario in E.SCENARIOS:
        for _, fill in FILLS:
            for population in ("FULL_CALENDAR", "COMMON_SUPPORT_WITH_V01"):
                lines.append(f"\n## {scenario.name}, {fill}, {population} (adverse treatment of unresolved trades)\n")
                lines.append("| Variant | Dates | Trades | Unresolved | Total net $ | Mean $/date | Win rate | Profit factor | "
                             "Max drawdown $ | Stops | Targets | Deadline |")
                lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
                for variant in VARIANTS:
                    block = results["variants"][variant][scenario.name][fill].get(population)
                    if block is None:
                        continue
                    m = block["ADVERSE"]
                    lines.append("| " + " | ".join(str(x) for x in (
                        variant, block["dates"], m["trades"], m["unresolved_trades"], _fmt(m["total_net"]),
                        _fmt(m["mean_net_per_calendar_date"]), _fmt(m["win_rate"]), _fmt(m["profit_factor"]),
                        _fmt(m["max_drawdown"]), m["exits"]["STOP"], m["exits"]["TARGET"], m["exits"]["DEADLINE"])) + " |")
    return "\n".join(lines) + "\n"


def _fmt(value):
    if value is None:
        return "n/a"
    return f"{float(value):.4g}" if not isinstance(value, str) or "." in value else value
