"""IR014-A exploratory economic engine: mark-and-exit simulation, scenarios, bounds, attribution and metrics.

EXPLORATORY - NOT CONFIRMED, MODEL-PRICED. Every option value comes from the existing Java pricer; this module only does
decimal arithmetic on those values. It performs no I/O and no pricing. The frozen rules are in
``research/IR012X-economic-specification/specification.md``; section numbers below refer to it.
"""
from dataclasses import dataclass
from decimal import Decimal as D
import math
import random

TOL = D("1e-12")
WIDTH = D(10)
HUNDRED = D(100)
TARGET_FRACTION = D("0.30")      # take profit when the adjusted exit debit <= 0.30 * C
STOP_MULTIPLE = D("2.00")        # stop when the adjusted exit debit >= 2.00 * C
DEADLINE = 945                   # 15:45; the bar completing 15:45 is the last primary mark (S5)
DELAYED_LAST = 950               # one bar after the deadline; read only by the delayed-fill sensitivity (S6)
GRID = 5


@dataclass(frozen=True)
class Scenario:
    name: str
    credit_factor: D
    credit_offset: D
    debit_factor: D
    debit_offset: D
    fee: D

    def credit(self, raw_credit):
        """Scenario entry credit C from the raw credit r (S3)."""
        return self.credit_factor * raw_credit - self.credit_offset

    def debit(self, value):
        """Adjusted exit debit D(m) = clamp(factor * m + offset, 0, 10). Returns (debit, clamped)."""
        unclamped = self.debit_factor * value + self.debit_offset
        clamped = min(max(unclamped, D(0)), WIDTH)
        return clamped, clamped != unclamped


BASELINE = Scenario("BASELINE", D(1), D("0.025"), D(1), D("0.025"), D(2))
CONSERVATIVE = Scenario("CONSERVATIVE", D("0.8"), D("0.05"), D("1.2"), D("0.05"), D(4))
SCENARIOS = (BASELINE, CONSERVATIVE)


@dataclass(frozen=True)
class Mark:
    """One observation of the held spread. ``value`` is the normalized raw spread value m, only when state is VALID."""
    minute: int
    state: str          # VALID | UNKNOWN (no usable bar or VIX) | PRICING_ERROR | INVALID (outside [0, 10])
    value: D | None = None
    short: D | None = None
    long: D | None = None


def normalize_spread(short, long):
    """Amendment 002: 0 and 10 are valid held values; within 1e-12 of either is normalized; beyond that is INVALID."""
    raw = short - long
    if abs(raw) <= TOL:
        return "VALID", D(0)
    if abs(raw - WIDTH) <= TOL:
        return "VALID", WIDTH
    if raw < -TOL or raw > WIDTH + TOL:
        return "INVALID", None
    return "VALID", raw


def make_mark(minute, short, long):
    """A mark from the two leg values; either leg None means PRICING_ERROR."""
    if short is None or long is None:
        return Mark(minute, "PRICING_ERROR", None, short, long)
    state, value = normalize_spread(short, long)
    return Mark(minute, state, value, short, long)


@dataclass(frozen=True)
class Entry:
    """A sealed ENTER decision joined to its VALID sealed geometry. ``raw_credit`` is r."""
    variant: str
    day: str
    minute: int
    side: str
    short_strike: D
    long_strike: D
    raw_credit: D


def contractual_bounds(scenario, credit):
    """Lowest and highest net dollars an unresolved spread can have (S8): D is clamped to [D(0), 10]."""
    floor_debit, _ = scenario.debit(D(0))
    low = (credit - WIDTH) * HUNDRED - scenario.fee
    high = (credit - floor_debit) * HUNDRED - scenario.fee
    return low, high


@dataclass(frozen=True)
class TradeResult:
    status: str                 # RESOLVED | UNRESOLVED | NOT_EXECUTABLE
    reason: str                 # STOP | TARGET | DEADLINE | DEADLINE_MARK_UNAVAILABLE | DELAY_FILL_UNAVAILABLE | ...
    credit: D | None = None
    trigger_minute: int | None = None
    fill_minute: int | None = None
    fill_debit: D | None = None
    debit_clamped: bool = False
    gross: D | None = None
    fee: D | None = None
    net: D | None = None        # resolved only
    net_low: D = D(0)           # adverse treatment (S9): net if resolved, contractual low if unresolved, 0 if no trade
    net_high: D = D(0)          # favourable treatment
    market: D = D(0)            # (r - m_fill) * 100: the model-market P&L with no scenario adjustments, resolved only
    adjustment: D = D(0)        # scenario credit and debit adjustments in dollars (incl. clamp), resolved only
    gaps_before_exit: int = 0   # clocks after entry up to the trigger (or deadline) with no VALID mark
    stop_class: str | None = None   # MECHANICAL_UNCHANGED_VALUE | ADJUSTMENT_ASSISTED | MARKET (stop exits only)
    stop_at_unchanged_value: bool = False
    target_impossible: bool = False
    max_loss: D = D(0)          # (10 - C) * 100, the capital at risk
    holding_minutes: int | None = None


def simulate(entry, marks, scenario, delay_bars=0):
    """Apply the frozen exit rules to the marks of one entry in one scenario (S4 to S8).

    ``marks`` maps minute -> Mark. With delay_bars 0 only minutes up to 15:45 are read. With delay_bars 1 the fill is
    the mark one bar after the trigger, which may be the 15:50 mark; a missing or unusable fill mark gives UNRESOLVED.
    """
    credit = scenario.credit(entry.raw_credit)
    if credit <= 0 or credit >= WIDTH:
        return TradeResult("NOT_EXECUTABLE", "SCENARIO_CREDIT_OUT_OF_RANGE", credit=credit)
    stop_level = STOP_MULTIPLE * credit
    target_level = TARGET_FRACTION * credit
    debit_at_entry_value, _ = scenario.debit(entry.raw_credit)
    stop_unchanged = debit_at_entry_value >= stop_level - TOL
    debit_floor, _ = scenario.debit(D(0))
    target_impossible = debit_floor > target_level + TOL
    low, high = contractual_bounds(scenario, credit)
    base = dict(credit=credit, fee=scenario.fee, stop_at_unchanged_value=stop_unchanged,
                target_impossible=target_impossible, max_loss=(WIDTH - credit) * HUNDRED)

    def unresolved(reason, gaps):
        return TradeResult("UNRESOLVED", reason, net_low=low, net_high=high, gaps_before_exit=gaps, **base)

    gaps = 0
    trigger = None
    for minute in range(entry.minute + GRID, DEADLINE + 1, GRID):    # no exit test at entry; first test at T + 5
        mark = marks.get(minute)
        if mark is None or mark.state != "VALID":
            gaps += 1
            continue
        debit, _ = scenario.debit(mark.value)
        if debit >= stop_level - TOL:                                 # priority: stop, then target, then time
            trigger = ("STOP", minute, mark)
        elif debit <= target_level + TOL:
            trigger = ("TARGET", minute, mark)
        elif minute == DEADLINE:
            trigger = ("DEADLINE", minute, mark)
        if trigger:
            break
    if trigger is None:
        return unresolved("DEADLINE_MARK_UNAVAILABLE", gaps)
    reason, trigger_minute, trigger_mark = trigger

    fill_mark = trigger_mark
    if delay_bars:
        fill_mark = marks.get(trigger_minute + delay_bars * GRID)
        if fill_mark is None or fill_mark.state != "VALID":
            return unresolved("DELAY_FILL_UNAVAILABLE", gaps)
    fill_debit, clamped = scenario.debit(fill_mark.value)
    gross = (credit - fill_debit) * HUNDRED
    net = gross - scenario.fee
    market = (entry.raw_credit - fill_mark.value) * HUNDRED
    stop_class = None
    if reason == "STOP":
        if stop_unchanged:
            stop_class = "MECHANICAL_UNCHANGED_VALUE"
        elif trigger_mark.value >= STOP_MULTIPLE * entry.raw_credit - TOL:
            stop_class = "MARKET"
        else:
            stop_class = "ADJUSTMENT_ASSISTED"
    return TradeResult("RESOLVED", reason, credit=credit, trigger_minute=trigger_minute, fill_minute=fill_mark.minute,
                       fill_debit=fill_debit, debit_clamped=clamped, gross=gross, fee=scenario.fee, net=net,
                       net_low=net, net_high=net, market=market, adjustment=gross - market,
                       gaps_before_exit=gaps, stop_class=stop_class, stop_at_unchanged_value=stop_unchanged,
                       target_impossible=target_impossible, max_loss=(WIDTH - credit) * HUNDRED,
                       holding_minutes=fill_mark.minute - entry.minute)


# ---------------------------------------------------------------------------------------------------------------------
# Daily series and metrics (S10)

def no_trade(reason):
    """A date on which the sealed decision is NO_TRADE. It stays in every series as 0 (S10)."""
    return TradeResult("NO_TRADE", reason)


def daily_series(calendar, results, treatment):
    """Net P&L per calendar date for one variant, one scenario, one fill rule. ``results`` maps day -> TradeResult.
    A date with no trade is 0 and stays in the series. treatment is ADVERSE (net_low) or FAVOURABLE (net_high)."""
    pick = (lambda r: r.net_low) if treatment == "ADVERSE" else (lambda r: r.net_high)
    return [pick(results[day]) if day in results else D(0) for day in calendar]


def money(value):
    """Canonical decimal text: exact, no trailing zeros, no exponent."""
    return format(value.normalize(), "f")


def _mean(values):
    return sum(values, D(0)) / len(values) if values else None


def _median(values):
    ordered = sorted(values)
    mid = len(ordered) // 2
    return ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2


def _std(values):
    if len(values) < 2:
        return None
    mean = float(sum(values, D(0)) / len(values))
    return math.sqrt(sum((float(v) - mean) ** 2 for v in values) / (len(values) - 1))


def max_drawdown(series):
    """Largest peak-to-trough fall of the cumulative net P&L (dollars, >= 0), starting from 0, and the longest run of
    consecutive dates spent strictly below the running peak. Equality with the peak ends a drawdown (E1)."""
    peak = cumulative = worst = D(0)
    run = longest = 0
    for value in series:
        cumulative += value
        if cumulative >= peak:
            peak = cumulative
            run = 0
        else:
            run += 1
            longest = max(longest, run)
        worst = max(worst, peak - cumulative)
    return worst, longest


def longest_losing_streak(values):
    streak = best = 0
    for value in values:
        streak = streak + 1 if value < 0 else 0
        best = max(best, streak)
    return best


def metrics(calendar, results, treatment):
    """Standard economic metrics for one variant over the given dates, under one treatment of UNRESOLVED trades."""
    series = daily_series(calendar, results, treatment)
    pick = (lambda r: r.net_low) if treatment == "ADVERSE" else (lambda r: r.net_high)
    trades = [results[d] for d in calendar if d in results and results[d].status in ("RESOLVED", "UNRESOLVED")]
    without_trade = {}
    for d in calendar:
        r = results.get(d)
        if r is None or r.status in ("NO_TRADE", "NOT_EXECUTABLE"):
            key = "NO_RESULT" if r is None else f"{r.status}:{r.reason}"
            without_trade[key] = without_trade.get(key, 0) + 1
    nets = [pick(t) for t in trades]
    wins = [v for v in nets if v > 0]
    losses = [v for v in nets if v < 0]
    drawdown, drawdown_dates = max_drawdown(series)
    std = _std(series)
    total = sum(series, D(0))
    mean = _mean(series)
    risk = sum((t.max_loss for t in trades), D(0))
    resolved = [t for t in trades if t.status == "RESOLVED"]

    def count(reason):
        return sum(1 for t in trades if t.reason == reason)

    return {
        "treatment": treatment,
        "calendar_dates": len(calendar),
        "trades": len(trades),
        "dates_without_trade": without_trade,
        "unresolved_trades": sum(1 for t in trades if t.status == "UNRESOLVED"),
        "total_net": money(total),
        "mean_net_per_calendar_date": None if mean is None else money(mean),
        "mean_net_per_trade": None if not nets else money(sum(nets, D(0)) / len(nets)),
        "median_net_per_trade": None if not nets else money(_median(nets)),
        "win_rate": None if not nets else len(wins) / len(nets),
        "average_win": None if not wins else money(sum(wins, D(0)) / len(wins)),
        "average_loss": None if not losses else money(sum(losses, D(0)) / len(losses)),
        "profit_factor": None if not losses else float(sum(wins, D(0)) / -sum(losses, D(0))),
        "best_trade": None if not nets else money(max(nets)),
        "worst_trade": None if not nets else money(min(nets)),
        "daily_std": std,
        "daily_sharpe": None if not std else float(mean) / std,
        "daily_sharpe_annualized_252": None if not std else float(mean) / std * math.sqrt(252),
        "max_drawdown": money(drawdown),
        "longest_time_below_peak_dates": drawdown_dates,
        "longest_losing_streak_trades": longest_losing_streak(nets),
        "capital_at_risk": money(risk),
        "return_on_capital_at_risk": None if not risk else float(total / risk),
        "exits": {"STOP": count("STOP"), "TARGET": count("TARGET"), "DEADLINE": count("DEADLINE"),
                  "UNRESOLVED": sum(1 for t in trades if t.status == "UNRESOLVED")},
        "stop_classes": {name: sum(1 for t in resolved if t.stop_class == name)
                         for name in ("MECHANICAL_UNCHANGED_VALUE", "ADJUSTMENT_ASSISTED", "MARKET")},
        "trades_with_stop_already_met_at_unchanged_value": sum(1 for t in trades if t.stop_at_unchanged_value),
        "trades_with_target_structurally_impossible": sum(1 for t in trades if t.target_impossible),
        "resolved_net_components": {"market": money(sum((t.market for t in resolved), D(0))),
                                    "scenario_adjustments": money(sum((t.adjustment for t in resolved), D(0))),
                                    "fees": money(-sum((t.fee for t in resolved), D(0))),
                                    "net": money(sum((t.net for t in resolved), D(0)))},
        "trades_with_mark_gaps_before_exit": sum(1 for t in trades if t.gaps_before_exit > 0),
        "total_mark_gaps_before_exit": sum(t.gaps_before_exit for t in trades),
        "net_of_trades_with_mark_gaps_before_exit": money(sum((pick(t) for t in trades if t.gaps_before_exit > 0), D(0))),
        "debit_clamped_at_fill": sum(1 for t in resolved if t.debit_clamped),
        "mean_holding_minutes": None if not resolved else sum(t.holding_minutes for t in resolved) / len(resolved),
    }


# Metrics that are linear in each trade's net P&L. Under the ADVERSE and FAVOURABLE treatments these are contractual bounds
# on the true value (S9, E5). Every other metric (win rate, profit factor, Sharpe, drawdown, median, best and worst trade,
# streaks, standard deviation) is nonlinear: its ADVERSE and FAVOURABLE values are scenario results, not guaranteed bounds.
CONTRACTUAL_BOUND_METRICS = ("total_net", "mean_net_per_calendar_date", "mean_net_per_trade", "return_on_capital_at_risk",
                             "net_of_trades_with_mark_gaps_before_exit")
COMPACT_KEYS = ("calendar_dates", "trades", "unresolved_trades", "total_net", "mean_net_per_trade", "win_rate", "average_win",
                "average_loss", "exits", "stop_classes", "trades_with_mark_gaps_before_exit")


def group_by_month(calendar):
    """Month key (YYYY-MM) -> the calendar dates of that month, in order."""
    groups = {}
    for day in calendar:
        groups.setdefault(day[:7], []).append(day)
    return groups


def group_by_side(calendar, results, sides):
    """PCS / CCS -> the dates on which the variant held a trade of that side; every other date, with no trade or a trade
    that could not be executed, is kept in NO_TRADE_DATE so that the groups partition the calendar."""
    groups = {}
    for day in calendar:
        r = results.get(day)
        key = sides.get(day) if r is not None and r.status in ("RESOLVED", "UNRESOLVED") else None
        groups.setdefault(key or "NO_TRADE_DATE", []).append(day)
    return groups


def partition_metrics(groups, results):
    """Compact metrics, under both treatments, for each group of dates (descriptive breakdowns)."""
    out = {}
    for key, dates in sorted(groups.items()):
        block = {"dates": len(dates)}
        for treatment in ("ADVERSE", "FAVOURABLE"):
            full = metrics(dates, results, treatment)
            block[treatment] = {name: full[name] for name in COMPACT_KEYS}
        out[key] = block
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Paired differences and the descriptive block bootstrap (S11, D5)

def paired_difference(calendar, a_results, b_results):
    """A minus B on the same dates. The lower bound pairs A adverse with B favourable and the upper bound the reverse,
    as S4 treated unknowns; when nothing is unresolved the two coincide."""
    low = [a - b for a, b in zip(daily_series(calendar, a_results, "ADVERSE"), daily_series(calendar, b_results, "FAVOURABLE"))]
    high = [a - b for a, b in zip(daily_series(calendar, a_results, "FAVOURABLE"), daily_series(calendar, b_results, "ADVERSE"))]
    n = len(calendar)
    return {"dates": n, "total_difference_low": money(sum(low, D(0))), "total_difference_high": money(sum(high, D(0))),
            "mean_difference_per_date_low": None if not n else money(sum(low, D(0)) / n),
            "mean_difference_per_date_high": None if not n else money(sum(high, D(0)) / n),
            "_low_series": low, "_high_series": high}


def block_bootstrap_mean(series, block, draws, seed):
    """Moving-block bootstrap of the mean (overlapping blocks of length ``block``, truncated to len(series)).
    Descriptive 2.5th and 97.5th percentiles; returns None when there are fewer than 2 * block dates."""
    n = len(series)
    if n < 2 * block:
        return None
    values = [float(v) for v in series]
    rng = random.Random(seed)
    per_draw = -(-n // block)
    starts = n - block + 1
    means = []
    for _ in range(draws):
        total = 0.0
        taken = 0
        for _ in range(per_draw):
            start = int(rng.random() * starts)
            take = min(block, n - taken)
            total += sum(values[start:start + take])
            taken += take
        means.append(total / n)
    means.sort()
    return {"lower_2_5": means[int(0.025 * (draws - 1))], "upper_97_5": means[int(0.975 * (draws - 1))],
            "draws": draws, "block": block, "seed": seed}


def common_dates(calendar, support_a, support_b):
    """Dates supported for both policies (SD-EST-6, SD-EST-10); outcome-free, from the sealed decisions."""
    return [d for d in calendar if support_a.get(d) and support_b.get(d)]
