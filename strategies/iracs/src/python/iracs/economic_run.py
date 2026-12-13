"""IR014-A run assembly: sealed decisions + sealed geometry + later bars -> economic results.

EXPLORATORY - NOT CONFIRMED, MODEL-PRICED. This glues the engine in ``economic`` to its inputs. All pricing goes through a
callback (the Java mark adapter in a real run, a hand-set stub in tests), so nothing here prices an option.
"""
from decimal import Decimal as D
import hashlib
import json
from pathlib import Path

from . import economic as E
from .calendar import CLOCKS, Session, clock_text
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
# Registered decision counts per variant: (ENTER dates, supported dates) of the sealed S3-C decisions. They were read from the
# decision seal (decisions only, no outcome) and agree with the economic backtest plan; the seal's sha256 is checked separately.
EXPECTED_COUNTS = {"V00": (0, 0), "V01": (132, 132), "V03": (67, 79), "V06": (74, 79), "V11": (51, 84), "V17": (67, 79),
                   "V21": (77, 79)}
NOTES = {
    "label": LABEL,
    "unresolved_treatment": (
        "An UNRESOLVED trade has no usable exit mark. It is never imputed or dropped: ADVERSE puts it at its contractual lowest "
        "net P&L and FAVOURABLE at its contractual highest. Total, mean and return-on-capital figures are linear in the trades, "
        "so for them the two treatments are contractual bounds on the true value. Win rate, profit factor, Sharpe, drawdown, "
        "median, best and worst trade, streaks and bootstrap intervals are nonlinear: their ADVERSE and FAVOURABLE values are "
        "scenario results, not guaranteed bounds."),
    "contractual_bound_metrics": list(E.CONTRACTUAL_BOUND_METRICS),
    "intrabar_diagnostic": (
        "DEFERRED. The planned diagnostic (whether a bar's high or low would have reached a threshold) needs a second pricing "
        "pass at each bar's high and low. It is diagnostic only: it would not change any trigger, fill or number in this report, "
        "so it is not part of this run. Five-minute bars give no intrabar order."),
    "common_support": "Dates on which both policies are supported in the sealed decisions; the same dates for both policies.",
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def minute_of(text):
    hour, minute = text.split(":")
    return int(hour) * 60 + int(minute)


# ---------------------------------------------------------------------------------------------------------------------
# Inputs

def load_decisions(path):
    """Variant -> day -> record from the sealed S3-C decision file, for the registered variants only. The caller checks the
    file's sha256 first. A repeated (variant, day) record is an error."""
    seal = json.loads(Path(path).read_bytes())
    table = {}
    for record in seal["records"]:
        if record["variant_id"] in VARIANTS:
            days = table.setdefault(record["variant_id"], {})
            if record["day"] in days:
                raise ValueError(f"duplicate decision record for {record['variant_id']} on {record['day']}")
            days[record["day"]] = record
    return seal["calendar"], table


def verify_calendar(calendar, authorized):
    """The calendar must be exactly the authorized dates, in order, with nothing after the cutoff."""
    if list(calendar) != list(authorized):
        raise ValueError("calendar differs from the authorized calendar")
    if len(set(calendar)) != len(calendar) or list(calendar) != sorted(calendar):
        raise ValueError("calendar is not strictly increasing")
    late = [day for day in calendar if day > LAST_ALLOWED_DATE]
    if late:
        raise ValueError(f"calendar contains dates after {LAST_ALLOWED_DATE}: {late[:3]}")


def verify_decisions(calendar, table, expected=None):
    """Each registered variant has exactly one valid record per calendar date, and (if given) the registered ENTER and
    supported counts. Returns the counts as {variant: [enter, supported]}."""
    counts = {}
    for variant in VARIANTS:
        days = table.get(variant)
        if days is None or set(days) != set(calendar):
            raise ValueError(f"{variant}: decisions do not cover exactly the calendar dates")
        enters = supported = 0
        for day in calendar:
            record = days[day]
            if record["action"] not in ("ENTER", "NO_TRADE") or not isinstance(record["supported"], bool):
                raise ValueError(f"{variant} {day}: invalid action or supported flag")
            supported += record["supported"]
            if record["action"] == "ENTER":
                enters += 1
                if record["side"] not in OPTION_TYPE or not isinstance(record["clock"], str) or ":" not in record["clock"] \
                        or minute_of(record["clock"]) not in CLOCKS:
                    raise ValueError(f"{variant} {day}: ENTER without a valid clock and side")
        counts[variant] = [enters, supported]
        if expected is not None and tuple(counts[variant]) != tuple(expected[variant]):
            raise ValueError(f"{variant}: counts {counts[variant]} differ from the registered {list(expected[variant])}")
    return counts


def published_record_set(day_dir, identity, day):
    """(manifest bytes, records bytes) of the one published record set of a day, in either sealed layout: a single plain
    directory named by the identity, or one commit marker plus one attempt under .iracs-attempts / .iracs-commits.
    Anything else (a second attempt, a second marker, a stray directory) is an error. Unpublished ``.quarantine-*``
    leftovers are ignored and never read."""
    entries = [p for p in day_dir.iterdir() if not p.name.startswith(".quarantine-")] if day_dir.is_dir() else []
    names = sorted(p.name for p in entries)
    if names == [identity] and entries[0].is_dir():
        return (entries[0] / "manifest.json").read_bytes(), (entries[0] / "records.jsonl").read_bytes()
    if names == [".iracs-attempts", ".iracs-commits"]:
        attempts, commits = day_dir / ".iracs-attempts", day_dir / ".iracs-commits"
        markers = [p for p in (commits / identity).glob("commit-*.json")] if (commits / identity).is_dir() else []
        folders = [p for p in (attempts / identity).iterdir() if p.is_dir()] if (attempts / identity).is_dir() else []
        if [p.name for p in attempts.iterdir()] != [identity] or [p.name for p in commits.iterdir()] != [identity] \
                or len(markers) != 1 or len(folders) != 1:
            raise ValueError(f"{day}: not exactly one published attempt and one commit marker")
        marker = json.loads(markers[0].read_text(encoding="utf-8"))
        if marker.get("artifactIdentity") != identity or marker.get("manifestSha256") != identity \
                or marker.get("attemptPath") != f".iracs-attempts/{identity}/{folders[0].name}":
            raise ValueError(f"{day}: the commit marker does not describe the sealed attempt")
        manifest_bytes, records_bytes = (folders[0] / "manifest.json").read_bytes(), (folders[0] / "records.jsonl").read_bytes()
        if marker.get("rowsSha256") != sha256(records_bytes):
            raise ValueError(f"{day}: the commit marker's rows hash differs from the records")
        return manifest_bytes, records_bytes
    raise ValueError(f"{day}: not exactly one published record set with the sealed identity")


def load_verified_geometry(root, calendar, seal_identity):
    """(day, minute, side) -> row from the sealed C-S2 PRIMARY geometry, after checking it against its final seal.

    ``root`` is <run>/geometry/PRIMARY. Checked: the seal manifest's sha256 is the registered identity and covers the seal
    records; the seal lists exactly the calendar's PRIMARY days; each day holds exactly one published record set whose
    directory name, manifest and records hash to the sealed identity; row and clock counts are complete. Returns
    (rows, evidence)."""
    root = Path(root)
    run = root.parents[1]
    attempts = run / "seal" / ".iracs-attempts" / seal_identity
    folders = [p for p in attempts.iterdir() if p.is_dir()] if attempts.is_dir() else []
    if len(folders) != 1:
        raise ValueError("the final geometry seal is not present exactly once")
    seal_manifest = (folders[0] / "manifest.json").read_bytes()
    if sha256(seal_manifest) != seal_identity:
        raise ValueError("the seal manifest does not hash to the registered seal identity")
    seal_rows = (folders[0] / "records.jsonl").read_bytes()
    if sha256(seal_rows) != json.loads(seal_manifest)["rowsSha256"]:
        raise ValueError("the seal records do not match the seal manifest")
    seal = json.loads(seal_rows.decode("utf-8").splitlines()[0])
    artifacts = {a["root"]: a["identity"] for a in seal["committedArtifacts"] if a["root"].startswith("geometry/PRIMARY/")}
    if set(artifacts) != {f"geometry/PRIMARY/{day}" for day in calendar} or seal["primary_dates"] != len(calendar):
        raise ValueError("the sealed PRIMARY days are not exactly the calendar dates")
    clocks = seal["clocks_per_date"]
    rows, lines_total = {}, []
    for day in calendar:
        identity = artifacts[f"geometry/PRIMARY/{day}"]
        manifest_bytes, records_bytes = published_record_set(root / day, identity, day)
        manifest = json.loads(manifest_bytes)
        if sha256(manifest_bytes) != identity or sha256(records_bytes) != manifest["rowsSha256"]:
            raise ValueError(f"{day}: geometry differs from its sealed identity")
        lines = records_bytes.decode("utf-8").splitlines()
        if len(lines) != manifest["count"] or len(lines) != 2 * clocks:
            raise ValueError(f"{day}: geometry has {len(lines)} rows, expected {2 * clocks}")
        for line in lines:
            row = json.loads(line)
            key = (row["day"], row["minute"], row["side"])
            if row["day"] != day or key in rows:
                raise ValueError(f"{day}: geometry row out of place or duplicated")
            rows[key] = row
        for side in OPTION_TYPE:
            if len({m for (d, m, s) in rows if d == day and s == side}) != clocks:
                raise ValueError(f"{day}: {side} does not cover every sealed clock")
        lines_total.append(f"{day}:{identity}")
    if len(rows) != seal["primary_geometry_records"]:
        raise ValueError("geometry row count differs from the seal")
    return rows, {"seal_identity": seal_identity, "seal_records_sha256": sha256(seal_rows), "days": len(calendar),
                  "rows": len(rows), "clocks_per_date": clocks, "per_day_identity_sha256": sha256("\n".join(lines_total).encode())}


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
# Pricer check at entry

def entry_reprice_check(entries, geometry, market, price_legs):
    """Reprice the two legs of every executable entry with the pricer of this run and compare them with the sealed geometry's
    own premiums (and the sealed spot with this run's bar close). This ties the pricer to the one that made the geometry."""
    keys = sorted({(e.day, e.minute, e.side) for e in entries.values() if isinstance(e, E.Entry)})
    requests, expected, mismatches = [], {}, []
    for day, minute, side in keys:
        row = geometry[(day, minute, side)]
        observed = market.get(day, {}).get(minute)
        if observed is None:
            mismatches.append({"row": [day, minute, side], "reason": "NO_MARKET_OBSERVATION"})
            continue
        spot, vix = observed
        if D(row["spot"]) != spot:
            mismatches.append({"row": [day, minute, side], "reason": "SPOT", "sealed": row["spot"], "now": str(spot)})
        for leg, strike, premium in (("short", row["shortStrike"], row["shortPremium"]), ("long", row["longStrike"], row["longPremium"])):
            leg_id = f"check|{day}|{minute}|{side}|{leg}"
            requests.append({"id": leg_id, "minute": minute, "type": OPTION_TYPE[side], "strike": str(D(strike)), "spot": str(spot), "vix": str(vix)})
            expected[leg_id] = D(premium)
    values = price_legs(requests)
    for leg_id, want in expected.items():
        if values.get(leg_id) != want:
            mismatches.append({"id": leg_id, "sealed": str(want), "now": None if values.get(leg_id) is None else str(values[leg_id])})
    return {"rows_checked": len(keys), "legs_checked": len(expected), "mismatches": mismatches}


def require_clean_reprice(check):
    if check["mismatches"]:
        raise ValueError(f"{len(check['mismatches'])} entry legs or spots differ from the sealed geometry; first: {check['mismatches'][0]}")
    return check


# ---------------------------------------------------------------------------------------------------------------------
# Run

PAIR_LIST = [(v, BENCHMARK) for v in VARIANTS if v != BENCHMARK] + list(PAIRS)


def run(calendar, decisions, geometry, market, price_legs):
    """Everything in the specification, from already-loaded inputs. ``price_legs(requests) -> {id: Decimal | None}``.
    Returns (results, trades, daily)."""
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
    sides = {v: {d: item.side for (vv, d), item in entries.items() if vv == v and isinstance(item, E.Entry)} for v in VARIANTS}
    clocks = {(v, d): clock_text(item.minute) for (v, d), item in entries.items() if isinstance(item, E.Entry)}
    summary = {"label": LABEL, "calendar_dates": len(calendar), "first_date": calendar[0], "last_date": calendar[-1],
               "notes": NOTES,
               "variants": summarize_variants(calendar, results),
               "common_support": summarize_common_support(calendar, results, support),
               "differences": summarize_differences(calendar, results, support),
               "breakdowns": summarize_breakdowns(calendar, results, sides)}
    return summary, trades, daily_rows(calendar, results, sides, clocks, support)


def summarize_variants(calendar, results):
    out = {}
    for variant in VARIANTS:
        for scenario in E.SCENARIOS:
            for _, fill in FILLS:
                out.setdefault(variant, {}).setdefault(scenario.name, {})[fill] = {
                    "FULL_CALENDAR": population_metrics(calendar, results[(variant, scenario.name, fill)])}
    return out


def population_metrics(dates, res):
    return {"dates": len(dates), "ADVERSE": E.metrics(dates, res, "ADVERSE"),
            "FAVOURABLE": E.metrics(dates, res, "FAVOURABLE")}


def summarize_common_support(calendar, results, support):
    """For each pair, both policies' complete metrics on the identical dates where both are supported (E2)."""
    out = {}
    for a, b in PAIR_LIST:
        common = E.common_dates(calendar, support[a], support[b])
        for scenario in E.SCENARIOS:
            for _, fill in FILLS:
                out.setdefault(f"{a}_vs_{b}", {}).setdefault(scenario.name, {})[fill] = {
                    "A": a, "B": b, "dates": len(common),
                    "A_metrics": population_metrics(common, results[(a, scenario.name, fill)]),
                    "B_metrics": population_metrics(common, results[(b, scenario.name, fill)])}
    return out


def summarize_differences(calendar, results, support):
    out = {}
    for a, b in PAIR_LIST:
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


def summarize_breakdowns(calendar, results, sides):
    out = {}
    for variant in VARIANTS:
        for scenario in E.SCENARIOS:
            for _, fill in FILLS:
                res = results[(variant, scenario.name, fill)]
                out.setdefault(variant, {}).setdefault(scenario.name, {})[fill] = {
                    "monthly": E.partition_metrics(E.group_by_month(calendar), res),
                    "by_side": E.partition_metrics(E.group_by_side(calendar, res, sides[variant]), res)}
    return out


def daily_rows(calendar, results, sides, clocks, support):
    """One row per variant, scenario, fill rule and calendar date, with the running totals under both treatments. No date is
    dropped: no-trade, not-executable and unresolved dates all appear."""
    rows = []
    for variant in VARIANTS:
        for scenario in E.SCENARIOS:
            for _, fill in FILLS:
                res = results[(variant, scenario.name, fill)]
                cum_low = cum_high = D(0)
                for day in calendar:
                    r = res[day]
                    cum_low += r.net_low
                    cum_high += r.net_high
                    rows.append({"variant": variant, "scenario": scenario.name, "fill": fill, "day": day, "status": r.status,
                                 "reason": r.reason, "side": sides[variant].get(day), "entry": clocks.get((variant, day)),
                                 "supported": support[variant][day], "net_low": E.money(r.net_low), "net_high": E.money(r.net_high),
                                 "cum_low": E.money(cum_low), "cum_high": E.money(cum_high)})
    return rows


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
    lines = ["# IR014-A economic backtest results\n",
             f"**{LABEL}.** Five-minute marks priced by the frozen Black-Scholes model, not market quotes. "
             f"{results['calendar_dates']} registered dates, {results['first_date']} to {results['last_date']}. "
             "S4 verdicts are unchanged by anything here.\n",
             f"**Unresolved trades.** {results['notes']['unresolved_treatment']}\n",
             f"**Intrabar diagnostic.** {results['notes']['intrabar_diagnostic']}\n",
             "Money is dollars for one lot of a 10-point spread. ADVERSE and FAVOURABLE differ only where a trade is UNRESOLVED."]
    for scenario in E.SCENARIOS:
        for _, fill in FILLS:
            tag = f"{scenario.name}, {fill}"
            lines += [f"\n## FULL CALENDAR: {tag}\n", _HEADER, _RULE]
            for variant in VARIANTS:
                block = results["variants"][variant][scenario.name][fill]["FULL_CALENDAR"]
                lines.append(_row(variant, block))
    for scenario in E.SCENARIOS:
        for _, fill in FILLS:
            lines.append(f"\n## COMMON SUPPORT: {scenario.name}, {fill}\n")
            lines += [_HEADER, _RULE]
            for a, b in PAIR_LIST:
                block = results["common_support"][f"{a}_vs_{b}"][scenario.name][fill]
                lines.append(f"| *{a} vs {b}: {block['dates']} common dates* |" + " |" * 11)
                lines.append(_row(a, block["A_metrics"]))
                lines.append(_row(b, block["B_metrics"]))
    for scenario in E.SCENARIOS:
        for _, fill in FILLS:
            for population in ("FULL_CALENDAR", "COMMON_SUPPORT"):
                lines += [f"\n## Paired differences (A minus B): {scenario.name}, {fill}, {population}\n",
                          "| Pair | Dates | Total diff low | Total diff high | Mean/date low | Mean/date high | "
                          "Bootstrap 5 low [2.5, 97.5] | Bootstrap 5 high [2.5, 97.5] |", "|---|---|---|---|---|---|---|---|"]
                for a, b in PAIR_LIST:
                    d = results["differences"][f"{a}_vs_{b}"][scenario.name][fill][population]
                    lines.append(f"| {a} vs {b} | {d['dates']} | {_fmt(d['total_difference_low'])} | {_fmt(d['total_difference_high'])} | "
                                 f"{_fmt(d['mean_difference_per_date_low'])} | {_fmt(d['mean_difference_per_date_high'])} | "
                                 f"{_interval(d['bootstrap_low']['block_5'])} | {_interval(d['bootstrap_high']['block_5'])} |")
    months = sorted(results["breakdowns"]["V01"]["BASELINE"]["ZERO_DELAY"]["monthly"])
    for scenario in E.SCENARIOS:
        for _, fill in FILLS:
            lines += [f"\n## Monthly total net $ (adverse, or adverse .. favourable): {scenario.name}, {fill}\n",
                      "| Variant | " + " | ".join(months) + " |", "|---" * (len(months) + 1) + "|"]
            for variant in VARIANTS:
                monthly = results["breakdowns"][variant][scenario.name][fill]["monthly"]
                lines.append(f"| {variant} | " + " | ".join(_cell(monthly[m]) for m in months) + " |")
    for scenario in E.SCENARIOS:
        for _, fill in FILLS:
            lines += [f"\n## By side, total net $ and trades (adverse, or adverse .. favourable): {scenario.name}, {fill}\n",
                      "| Variant | PCS | CCS |", "|---|---|---|"]
            for variant in VARIANTS:
                by_side = results["breakdowns"][variant][scenario.name][fill]["by_side"]
                lines.append(f"| {variant} | " + " | ".join(_cell(by_side[s]) if s in by_side else "none" for s in ("PCS", "CCS")) + " |")
    return "\n".join(lines) + "\n"


_HEADER = ("| Variant | Dates | Trades | Unresolved | Total net $ adverse | Total net $ favourable | Mean $/date adverse | "
           "Win rate adverse | Profit factor adverse | Max drawdown $ adverse | Max drawdown $ favourable | Stops / targets / deadline |")
_RULE = "|---" * 12 + "|"


def _row(variant, block):
    a, f = block["ADVERSE"], block["FAVOURABLE"]
    return "| " + " | ".join(str(x) for x in (
        variant, block["dates"], a["trades"], a["unresolved_trades"], _fmt(a["total_net"]), _fmt(f["total_net"]),
        _fmt(a["mean_net_per_calendar_date"]), _fmt(a["win_rate"]), _fmt(a["profit_factor"]), _fmt(a["max_drawdown"]),
        _fmt(f["max_drawdown"]), f"{a['exits']['STOP']} / {a['exits']['TARGET']} / {a['exits']['DEADLINE']}")) + " |"


def _cell(group):
    a, f = group["ADVERSE"], group["FAVOURABLE"]
    value = _fmt(a["total_net"]) if a["total_net"] == f["total_net"] else f"{_fmt(a['total_net'])} .. {_fmt(f['total_net'])}"
    return f"{value} ({a['trades']})"


def _interval(b):
    return "n/a" if b is None else f"[{b['lower_2_5']:.4g}, {b['upper_97_5']:.4g}]"


def _fmt(value):
    if value is None:
        return "n/a"
    return f"{float(value):.4g}" if not isinstance(value, str) or "." in value else value
