#!/usr/bin/env python3
"""D010: recent realized volatility and later adverse moves. Read-only diagnostics over the version 3 control run.

The plan and the rules are fixed in strategies/odte-spx-credit-spread/diagnostics/D010-realized-volatility.md.
Nothing here changes a run file or the raw data.

This part holds the ports and the statistics primitives:
- full_horizon is an exact port of Horizon.observe's full-horizon fields (candles with label from first_label(entry),
  the first 5-minute grid point at or after entry, to exitBy - 5 (D015); breached = TRUE when a bar touched the strike, FALSE only when the observation is complete,
  else null; EM fields null unless the entry EM is finite and positive);
- rv_ratio is an exact port of DiagnosticFacts.spxFacts' realizedVol30m and realizedVsImplied30m over the candles
  visible at a step (MarketView: label <= t - 5);
- parity_problems and rv_parity_problems check the ports against the run's trades and trace rows
  (tolerance 1e-9, nulls exactly).

Part 2 (below): the samples (S1 trades, S2 fixed-time hypothetical spreads, S3 the 10:00 step), the within-slot
association (cells, R-bar, date bootstrap, tercile breach rates, VIX halves) and the ordered decision table
(classify).

Part 3: the frozen replay of a P1 condition on version 3 (analysis D), analyse, render and the CLI
(python scripts/d010-realized-volatility.py --control C.json --raw-dir DIR; exit 0 = every check passes, 1 = a check
failed (no tables), 2 = usage or IO error).
"""
import argparse
import importlib.util
import json
import math
import random
import statistics
import sys
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


d12 = _load("d012_replacement_diagnostics", "d012-replacement-diagnostics.py")
e3 = _load("e003_rule_ablation", "e003-rule-ablation.py")
cmp = d12.cmp
PERIODS = d12.PERIODS
period_of = d12.period_of
READ_DATES = []  # every date whose candle file was read (the guard: none after LAST_DATA_DATE)
LAST_DATA_DATE = "2026-11-24"  # data after this date is reserved for validation


class ReadGuardError(Exception):
    """A candle file after LAST_DATA_DATE was requested. Not an OSError or ValueError, so the per-day readers that
    tolerate unreadable files do not swallow it."""


def load_candles(raw_dir, date):
    if date > LAST_DATA_DATE:
        raise ReadGuardError(f"{date} is after {LAST_DATA_DATE}: its candle file must not be read")
    READ_DATES.append(date)
    return d12.load_candles(raw_dir, date)


valid_bar = d12.valid_bar
entry_em = d12.entry_em
measures = d12.measures
_minute = d12._minute
EXIT_BY = d12.EXIT_BY
CLOSE = d12.CLOSE
CANDLE_DELAY = d12.CANDLE_DELAY
TOLERANCE = d12.TOLERANCE

SLOTS = ("10:30", "11:00", "12:00", "13:00")
SIDES = ("CALL", "PUT")
MIN_CELL = 10
MIN_DEV_UNITS = 150
MIN_DEFINED_CELLS = 6
MIN_TERCILE_BREACHES = 15
MIN_REF_UNITS = 60
RHO_MIN = 0.15
BREACH_RATIO = 1.5
MIN_TOP_BREACHES_IF_BOTTOM_ZERO = 5
BOOT = 2000
SEED = 20261201
NEAR_SHORT_EM = 0.25  # Horizon.NEAR_SHORT_EM


# ---------------------------------------------------------------- full-horizon port (Horizon.observe)

BAR_MINUTES = 5


def first_label(time):
    """Minute of the day of the first 5-minute grid label at or after the entry time text, seconds included (D015,
    as Horizon.firstLabel). Candle labels are bar start times, so this is the first bar starting at or after entry."""
    seconds = d12._seconds(time)
    if seconds is None:
        raise ValueError(f"not a time: {time!r}")
    bar = BAR_MINUTES * 60
    return (seconds + bar - 1) // bar * BAR_MINUTES


def full_horizon(candles, time, side, short, spx, em_pts):
    """Horizon.observe's full-horizon fields for one (hypothetical) trade entered at `time` (text) with the entry SPX
    and entry EM in points. Keys: expectedBars, observedBars, complete, breached, minDistPts, minDistEm, maePts,
    maeEm, mfePts, mfeEm, nearBars. Candles are (label, high, low, close)."""
    call = d12._is_call(side)
    em_ok = math.isfinite(em_pts) and em_pts > 0
    first = first_label(time)
    last_label = _minute(EXIT_BY) - CANDLE_DELAY
    valid_labels = set()
    observed_count = 0
    high, low = -math.inf, math.inf
    breach = False
    near = None
    for c in candles:
        if not valid_bar(c):
            continue
        m = _minute(c[0])
        valid_labels.add(m)
        if m < first or m > last_label:
            continue
        observed_count += 1
        high, low = max(high, c[1]), min(low, c[2])
        breach = breach or (c[1] >= short if call else c[2] <= short)
        if em_ok:
            distance = short - c[1] if call else c[2] - short
            near = (0 if near is None else near) + (1 if distance <= NEAR_SHORT_EM * em_pts else 0)
    expected = observed_labels = 0
    for m in range(first, last_label + 1, BAR_MINUTES):
        expected += 1
        observed_labels += m in valid_labels
    complete = expected > 0 and observed_labels == expected

    min_dist = mae = mfe = breached = None
    if observed_count > 0:
        min_dist = short - high if call else low - short
        mae = max(0.0, high - spx if call else spx - low)
        mfe = max(0.0, spx - low if call else high - spx)
        breached = True if breach else (False if complete else None)
    else:
        near = None
    if not em_ok:
        near = None
    em = lambda pts: None if pts is None or not em_ok else pts / em_pts
    return {"expectedBars": expected, "observedBars": observed_labels, "complete": complete, "breached": breached,
            "minDistPts": min_dist, "minDistEm": em(min_dist), "maePts": mae, "maeEm": em(mae), "mfePts": mfe,
            "mfeEm": em(mfe), "nearBars": near}


# ---------------------------------------------------------------- realized volatility (DiagnosticFacts.spxFacts)

def rv_ratio(candles, time, vix, minutes):
    """(realized vol, ratio to the VIX-implied vol) over the last `minutes` minutes of the candles visible at `time`
    (label <= time - 5). The last visible candle must be valid; closes at last - minutes .. last in 5-minute steps,
    each an exact label match and valid. ratio is None when vix is missing or not positive (vol is still given).
    Otherwise (None, None)."""
    if _minute(time) < CANDLE_DELAY:
        return None, None
    cutoff = _minute(time) - CANDLE_DELAY
    visible = [c for c in candles if _minute(c[0]) <= cutoff]
    if not visible or not valid_bar(visible[-1]):
        return None, None
    last = _minute(visible[-1][0])
    closes = []
    for m in range(last - minutes, last + 1, 5):
        found = None
        for c in visible:
            if _minute(c[0]) == m:
                found = c  # the last match, as the engine's loop
        if found is None or not valid_bar(found):
            return None, None
        closes.append(found[3])
    squares = sum(math.log(b / a) ** 2 for a, b in zip(closes, closes[1:]))
    vol = math.sqrt(squares)
    if not math.isfinite(vol):
        return None, None
    ratio = None
    if isinstance(vix, (int, float)) and not isinstance(vix, bool) and math.isfinite(vix) and vix > 0:
        r = vol / (vix / 100 * math.sqrt(minutes / (252 * 390)))
        ratio = r if math.isfinite(r) else None
    return vol, ratio


def p3(candles, vix):
    """P3: the since-open realized vol over 9:30-9:55 at the 10:00 step, scaled like P1 (25 minutes)."""
    return rv_ratio(candles, "10:00", vix, 25)[1]


# ---------------------------------------------------------------- statistics

def _ranks2(values):
    """Twice the average rank (1-based) of each value, as integers, so that ties stay exact."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = i + j + 2  # 2 x ((i + 1) + (j + 1)) / 2
        i = j + 1
    return out


def spearman(xs, ys):
    """Spearman rank correlation (average ranks for ties, Pearson on the ranks); None when n < MIN_CELL or either
    rank vector is constant."""
    n = len(xs)
    if n != len(ys):
        raise ValueError("vectors of different length")
    if n < MIN_CELL:
        return None
    rx, ry = _ranks2(xs), _ranks2(ys)
    sx, sy = sum(rx), sum(ry)
    sxx = n * sum(a * a for a in rx) - sx * sx
    syy = n * sum(b * b for b in ry) - sy * sy
    if sxx == 0 or syy == 0:
        return None
    sxy = n * sum(a * b for a, b in zip(rx, ry)) - sx * sy
    return max(-1.0, min(1.0, sxy / math.sqrt(sxx * syy)))


def tercile_cuts(values):
    """(lower, upper) cut of statistics.quantiles(n=3, method="inclusive"); None (unavailable) for fewer than two
    values, so the quantile function is never called with an empty sample."""
    if len(values) < 2:
        return None
    lower, upper = statistics.quantiles(values, n=3, method="inclusive")
    return lower, upper


def band(p1, cuts):
    """bottom: P1 <= lower cut; top: P1 > upper cut; middle otherwise. None without P1 or cuts."""
    if p1 is None or cuts is None:
        return None
    lower, upper = cuts
    return "bottom" if p1 <= lower else "top" if p1 > upper else "middle"


# ---------------------------------------------------------------- parity against the run

# run field -> port key
HORIZON_FIELDS = tuple((run_key, port_key) for run_key, port_key in (
    ("horizonExpectedBars", "expectedBars"), ("horizonObservedBars", "observedBars"),
    ("horizonComplete", "complete"), ("horizonBreached", "breached"), ("horizonMinDistancePts", "minDistPts"),
    ("horizonMinDistanceEm", "minDistEm"), ("horizonMaePts", "maePts"), ("horizonMaeEm", "maeEm"),
    ("horizonMfePts", "mfePts"), ("horizonMfeEm", "mfeEm"), ("nearShortBarCount", "nearBars")))
EXACT_FIELDS = ("horizonExpectedBars", "horizonObservedBars", "horizonComplete", "horizonBreached",
                "nearShortBarCount")


def _compare(where, field, run_value, port, exact, problems):
    if (run_value is None) != (port is None):
        problems.append(f"{where}: {field} run {run_value} vs port {port} (null mismatch)")
    elif run_value is None:
        return
    elif exact:
        if run_value != port or isinstance(run_value, bool) != isinstance(port, bool):
            problems.append(f"{where}: {field} run {run_value!r} vs port {port!r}")
    elif not abs(run_value - port) <= TOLERANCE:
        problems.append(f"{where}: {field} run {run_value!r} vs port {port!r}")


def _day_candles(cache, raw_dir, date):
    if date not in cache:
        try:
            cache[date] = load_candles(raw_dir, date)
        except (OSError, ValueError) as e:
            cache[date] = e
    return cache[date]


def parity_problems(run, raw_dir):
    """Every difference between full_horizon and the run's horizon fields, for every actual trade of the run. The
    port gets the trade's own spxAtEntry and entryEmPts, as the engine does."""
    name = d12.run_name(run)
    problems = []
    exit_by = run["strategy"]["settings"].get("exitBy")
    if exit_by != EXIT_BY:
        problems.append(f"{name}: exitBy is {exit_by}, the port assumes {EXIT_BY}")
    cache = {}
    for t in run["details"]["trades"]:
        where = f"{name} {t['date']} {t['entryTime']} {t['side']}"
        candles = _day_candles(cache, raw_dir, t["date"])
        if isinstance(candles, Exception):
            problems.append(f"{where}: raw candles not readable ({candles})")
            continue
        spx, em = t.get("spxAtEntry"), t.get("entryEmPts")
        if not isinstance(spx, (int, float)) or not isinstance(em, (int, float)):
            problems.append(f"{where}: spxAtEntry/entryEmPts missing")
            continue
        h = full_horizon(candles, t["entryTime"], t["side"], t["shortStrike"], spx, em)
        for field, key in HORIZON_FIELDS:
            _compare(where, field, t.get(field), h[key], field in EXACT_FIELDS, problems)
    return problems


def rv_parity_problems(run, raw_dir):
    """Every difference between rv_ratio(minutes=30) and the run's realizedVol30m / realizedVsImplied30m, for every
    trace row that has realizedVsImplied30m (the row's own facts.vix is used)."""
    name = d12.run_name(run)
    problems = []
    cache = {}
    for row in run["details"]["trace"]:
        facts = row.get("facts") or {}
        if facts.get("realizedVsImplied30m") is None:
            continue
        where = f"{name} {row['date']} {row['time']}"
        candles = _day_candles(cache, raw_dir, row["date"])
        if isinstance(candles, Exception):
            problems.append(f"{where}: raw candles not readable ({candles})")
            continue
        vol, ratio = rv_ratio(candles, row["time"], facts.get("vix"), 30)
        _compare(where, "realizedVol30m", facts.get("realizedVol30m"), vol, False, problems)
        _compare(where, "realizedVsImplied30m", facts.get("realizedVsImplied30m"), ratio, False, problems)
    return problems


# ---------------------------------------------------------------- samples

def _positive(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x > 0


def _number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _unit(date, period, slot, side, time, p1, p2, vix, short, spx, em_pts, candles):
    """One unit: the identifying fields plus d12.measures and full_horizon of the (hypothetical) spread, flat."""
    u = {"date": date, "period": period, "slot": slot, "side": side, "p1": p1, "p2": p2, "vix": vix}
    u.update(measures(candles, time, side, short, spx, vix))
    u.update(full_horizon(candles, time, side, short, spx, em_pts))
    return u


def _count(exclusions, reason, slot, period):
    key = (reason, slot, period or "none")
    exclusions[key] = exclusions.get(key, 0) + 1


def _trace_units(run, raw_dir, slots, need_p1):
    """Units of the trace rows at the given slots (HH:MM prefix), both sides. Returns (units, exclusions); exclusions
    maps (reason, slot, period) to the number of rows. Reasons: "outside periods", "no P1" (only when need_p1),
    "candidate missing" (either side), "invalid entry spx/vix", "raw candles not readable"."""
    units, exclusions, cache = [], {}, {}
    for row in run["details"]["trace"]:
        slot = row["time"][:5]
        if slot not in slots:
            continue
        period = period_of(row["date"])
        facts = row.get("facts") or {}
        if period is None:
            _count(exclusions, "outside periods", slot, period)
            continue
        p1 = facts.get("realizedVsImplied30m")
        if need_p1 and not _number(p1):
            _count(exclusions, "no P1", slot, period)
            continue
        cands = row.get("candidates") or {}
        call, put = cands.get("call"), cands.get("put")
        if call is None or put is None:
            _count(exclusions, "candidate missing", slot, period)
            continue
        spx, vix = facts.get("spx"), facts.get("vix")
        if not _positive(spx) or not _positive(vix):
            _count(exclusions, "invalid entry spx/vix", slot, period)
            continue
        candles = _day_candles(cache, raw_dir, row["date"])
        if isinstance(candles, Exception):
            _count(exclusions, "raw candles not readable", slot, period)
            continue
        em_pts = entry_em(spx, vix, row["time"])
        p1 = p1 if _number(p1) else None
        for side, c in (("CALL", call), ("PUT", put)):
            u = _unit(row["date"], period, slot, side, row["time"], p1, facts.get("realizedVol30m"), vix,
                      c["shortStrike"], spx, em_pts, candles)
            u["p3"] = p3(candles, vix) if slot == "10:00" else None
            units.append(u)
    return units, exclusions


def s2_units(run, raw_dir):
    """S2: for each trace row at 10:30, 11:00, 12:00 or 13:00 with P1, both candidates and valid entry spx and vix,
    one unit per side (date x slot x side). A unit holds date, period, slot, side, p1, p2 (realizedVol30m), vix,
    p3 (None), every key of d12.measures and of full_horizon (flat). Returns (units, exclusions), the exclusions being
    counted per row as {(reason, slot, period): n}."""
    return _trace_units(run, raw_dir, SLOTS, True)


def s3_units(run, raw_dir):
    """S3: the same construction at the 10:00 step (no P1 exists there); p3 is the since-open P3 and p1 is None.
    Returns (units, exclusions)."""
    return _trace_units(run, raw_dir, ("10:00",), False)


def s1_units(run, raw_dir):
    """S1: the version 3 trades that carry P1 (entryFacts.realizedVsImplied30m), one unit each, with the port's
    outcomes (the trade's own spxAtEntry and entryEmPts for full_horizon). slot is the entry time's HH:MM; p3 is set
    for 10:00 entries. Returns (units, exclusions); trades without P1 are counted as "no P1"."""
    units, exclusions, cache = [], {}, {}
    for t in run["details"]["trades"]:
        slot, period = t["entryTime"][:5], period_of(t["date"])
        facts = t.get("entryFacts") or {}
        p1 = facts.get("realizedVsImplied30m")
        if period is None:
            _count(exclusions, "outside periods", slot, period)
        elif not _number(p1):
            _count(exclusions, "no P1", slot, period)
        elif not _positive(facts.get("spx")) or not _positive(facts.get("vix")) or not _positive(t.get("entryEmPts")):
            _count(exclusions, "invalid entry spx/vix", slot, period)
        else:
            candles = _day_candles(cache, raw_dir, t["date"])
            if isinstance(candles, Exception):
                _count(exclusions, "raw candles not readable", slot, period)
                continue
            u = _unit(t["date"], period, slot, t["side"], t["entryTime"], p1, facts.get("realizedVol30m"),
                      facts["vix"], t["shortStrike"], t["spxAtEntry"], t["entryEmPts"], candles)
            u["p3"] = p3(candles, facts["vix"]) if slot == "10:00" else None
            units.append(u)
    return units, exclusions


def complete(unit):
    """O1 and O2 count a unit only when its whole 5-minute path is observed."""
    return bool(unit.get("complete"))


# ---------------------------------------------------------------- outcomes (positive = worse, so a positive rho
# between P1 and the outcome is the hypothesis)

def _neg(key):
    return lambda u: None if u.get(key) is None else -u[key]


O2 = _neg("minDistEm")
O2_PTS = _neg("minDistPts")
OUTCOMES = {"O2": O2, "O2_PTS": O2_PTS, "mae": lambda u: u.get("maeEm"), "d30": _neg("d30"), "d60": _neg("d60"),
            "d120": _neg("d120"), "close": _neg("close")}


# ---------------------------------------------------------------- association within (slot, side)

def slot_cuts(units):
    """{slot: (lower, upper) | None} from the development units only; the P1 of each (date, slot) counts once (both
    sides share it). A slot without development P1 values is None (unavailable)."""
    by_slot = {slot: {} for slot in SLOTS}
    for u in units:
        if u["period"] == "dev" and u["p1"] is not None:
            by_slot.setdefault(u["slot"], {}).setdefault(u["date"], u["p1"])
    return {slot: tercile_cuts(list(values.values())) for slot, values in by_slot.items()}


def cells(units, outcome, complete_only=True):
    """{(slot, side): Spearman rho of P1 and outcome | None} for the 8 (slot, side) cells. A cell uses its complete
    units (O1 and O2; complete_only=False for the descriptive fixed-horizon outcomes) whose P1 and outcome are not
    null; fewer than MIN_CELL of them or a constant variable gives None."""
    groups = {(slot, side): ([], []) for slot in SLOTS for side in SIDES}
    for u in units:
        key = (u["slot"], u["side"])
        if key not in groups or u["p1"] is None or (complete_only and not complete(u)):
            continue
        y = outcome(u)
        if y is not None:
            groups[key][0].append(u["p1"])
            groups[key][1].append(y)
    return {key: spearman(xs, ys) for key, (xs, ys) in groups.items()}


def rbar(cell_rhos):
    """(equal-weight mean of the defined rhos | None, number defined)."""
    defined = [r for r in (cell_rhos.values() if hasattr(cell_rhos, "values") else cell_rhos) if r is not None]
    return (sum(defined) / len(defined) if defined else None), len(defined)


def bootstrap_draws(units, outcome, dates, draws=BOOT, seed=SEED, complete_only=True):
    """R-bar of `draws` resamples of the dates (len(dates) dates drawn with replacement by random.Random(seed).choices;
    a drawn date brings all its units, again for every repeat). None where the resample's R-bar is undefined."""
    by_date = {}
    for u in units:
        by_date.setdefault(u["date"], []).append(u)
    dates = sorted(set(dates))
    rng = random.Random(seed)
    out = []
    for _ in range(draws):
        sample = [u for date in rng.choices(dates, k=len(dates)) for u in by_date.get(date, ())] if dates else []
        out.append(rbar(cells(sample, outcome, complete_only))[0])
    return out


def bootstrap_rbar(units, outcome, dates, draws=BOOT, seed=SEED, complete_only=True):
    """(5th percentile of the defined draws | None, number of undefined draws). The percentile is
    statistics.quantiles(defined, n=20, method="inclusive")[0]; with one defined draw it is that draw."""
    values = bootstrap_draws(units, outcome, dates, draws, seed, complete_only)
    defined = [v for v in values if v is not None]
    undefined = len(values) - len(defined)
    if not defined:
        return None, undefined
    if len(defined) == 1:
        return defined[0], undefined
    return statistics.quantiles(defined, n=20, method="inclusive")[0], undefined


def breach_rates(units, cuts):
    """{band: (breaches, n)} over the complete units, pooled over slots and sides; the band comes from the slot's
    cuts (slot_cuts). Units whose slot has no cuts or that have no P1 are left out."""
    out = {"bottom": [0, 0], "middle": [0, 0], "top": [0, 0]}
    for u in units:
        b = band(u["p1"], cuts.get(u["slot"]))
        if b is None or not complete(u) or u.get("breached") is None:
            continue
        out[b][0] += 1 if u["breached"] else 0
        out[b][1] += 1
    return {k: tuple(v) for k, v in out.items()}


def vix_halves(units):
    """(low, high) unit lists, split per slot at the median VIX of the development (date, slot) values of that slot;
    low is VIX <= median. Units of a slot without a development median are in neither list."""
    values = {}
    for u in units:
        if u["period"] == "dev" and _number(u["vix"]):
            values.setdefault(u["slot"], {}).setdefault(u["date"], u["vix"])
    medians = {slot: statistics.median(v.values()) for slot, v in values.items()}
    low, high = [], []
    for u in units:
        median = medians.get(u["slot"])
        if median is None or not _number(u["vix"]):
            continue
        (low if u["vix"] <= median else high).append(u)
    return low, high


# ---------------------------------------------------------------- classification

def _rate_compare(top, bottom):
    """Sign of (top rate - bottom rate) for (breaches, n) pairs with n > 0, by cross multiplication."""
    return top[0] * bottom[1] - bottom[0] * top[1]


def breach_ratio_met(top, bottom):
    """S2: top rate >= BREACH_RATIO x bottom rate, exactly (rates are compared by cross multiplication). With no
    bottom breach the ratio is met only when the top has at least MIN_TOP_BREACHES_IF_BOTTOM_ZERO."""
    if top[1] <= 0 or bottom[1] <= 0:
        return False
    if bottom[0] == 0:
        return top[0] >= MIN_TOP_BREACHES_IF_BOTTOM_ZERO
    return top[0] * bottom[1] * 2 >= 3 * bottom[0] * top[1]  # BREACH_RATIO == 1.5


def _empty_tercile(breaches):
    return any(breaches.get(b, (0, 0))[1] == 0 for b in ("bottom", "middle", "top"))


def support_criteria(dev, ref):
    """{"S1".."S5": (met, reason)} (see classify for the dict keys). An undefined component fails its criterion."""
    out = {}
    rbar_dev, p5 = dev.get("rbar"), dev.get("boot_p5")
    ok = rbar_dev is not None and rbar_dev >= RHO_MIN and p5 is not None and p5 > 0
    out["S1"] = (ok, f"S1 strength: R-bar(O2) {rbar_dev} must be >= {RHO_MIN} and its bootstrap 5th percentile {p5} "
                     f"> 0")
    b = dev["breaches"]
    out["S2"] = (breach_ratio_met(b["top"], b["bottom"]),
                 f"S2 breach ratio: top {b['top']} must be >= {BREACH_RATIO} x bottom {b['bottom']} (a bottom of 0 "
                 f"needs {MIN_TOP_BREACHES_IF_BOTTOM_ZERO} top breaches)")
    sides = dev.get("side_means") or {}
    side_ok = all(sides.get(k) is not None and sides[k] > 0 for k in SIDES)
    slots_ok = (dev.get("slots_positive") or 0) >= 3
    low, high = dev.get("rbar_vix_low"), dev.get("rbar_vix_high")
    vix_ok = low is not None and low > 0 and high is not None and high > 0
    out["S3"] = (side_ok and slots_ok and vix_ok,
                 f"S3 robustness: side means {sides} must both be > 0, slots with a positive mean "
                 f"{dev.get('slots_positive')} must be >= 3, R-bar(O2) in the VIX halves {low} / {high} must be > 0")
    pts = dev.get("rbar_pts")
    out["S4"] = (pts is not None and pts > 0, f"S4 points: R-bar of the minimum distance in points {pts} must be > 0")
    rb, rbr = ref.get("rbar"), ref["breaches"]
    s5 = (ref["n_complete"] >= MIN_REF_UNITS and rb is not None and rb > 0 and not _empty_tercile(rbr)
          and _rate_compare(rbr["top"], rbr["bottom"]) > 0)
    out["S5"] = (s5, f"S5 reference: {ref['n_complete']} complete units (>= {MIN_REF_UNITS}), R-bar {rb} must be > 0, "
                     f"no empty tercile, top {rbr['top']} above bottom {rbr['bottom']}")
    return out


def classify(dev, ref):
    """The ordered decision table: INSUFFICIENT, NOT SUPPORTED, SUPPORTED, INCONCLUSIVE (development only),
    INCONCLUSIVE. Returns (result, reason); the reason names the first failing (or deciding) condition.

    dev (development S2 units, O2 and P1): n_complete (complete units), n_defined_cells (cells with a defined rho),
    breaches ({"bottom"|"middle"|"top": (breaches, n complete units)}), rbar (R-bar(O2) | None), boot_p5 (bootstrap 5th
    percentile of R-bar(O2) | None), side_means ({"CALL"|"PUT": mean rho over the 4 slots | None}), slots_positive (number
    of slots whose 2-side mean rho is defined and > 0), rbar_vix_low and rbar_vix_high (R-bar(O2) within each VIX half |
    None), rbar_pts (R-bar of the negated minimum distance in points | None).
    ref (reference, development cuts): n_complete, rbar, breaches (as above).
    period_statistics builds both from units."""
    b = dev["breaches"]
    if dev["n_complete"] < MIN_DEV_UNITS:
        return "INSUFFICIENT", f"{dev['n_complete']} complete development units, fewer than {MIN_DEV_UNITS}"
    if dev["n_defined_cells"] < MIN_DEFINED_CELLS:
        return "INSUFFICIENT", (f"{dev['n_defined_cells']} development cells with a defined rho, fewer than "
                                f"{MIN_DEFINED_CELLS}")
    if _empty_tercile(b):
        return "INSUFFICIENT", f"an empty development tercile: {b}"
    tb = b["top"][0] + b["bottom"][0]
    if tb < MIN_TERCILE_BREACHES:
        return "INSUFFICIENT", f"{tb} breaches in the top and bottom terciles, fewer than {MIN_TERCILE_BREACHES}"
    if dev["rbar"] is not None and dev["rbar"] <= 0:
        return "NOT SUPPORTED", f"development R-bar(O2) {dev['rbar']} <= 0"
    if _rate_compare(b["top"], b["bottom"]) <= 0:
        return "NOT SUPPORTED", f"development top breach rate {b['top']} <= bottom breach rate {b['bottom']}"
    criteria = support_criteria(dev, ref)
    for name in ("S1", "S2", "S3", "S4"):
        if not criteria[name][0]:
            return "INCONCLUSIVE", criteria[name][1]
    if ref["n_complete"] < MIN_REF_UNITS:
        return "INCONCLUSIVE (development only)", (f"S1-S4 hold, but the reference has {ref['n_complete']} complete "
                                                   f"units, fewer than {MIN_REF_UNITS}")
    if not criteria["S5"][0]:
        return "INCONCLUSIVE", criteria["S5"][1]
    return "SUPPORTED", "S1-S5 hold"


def period_statistics(units, cuts, period, bootstrap=True):
    """The statistics classify needs for one period ("dev" or "ref") of S2 units, with the development `cuts`
    (slot_cuts) applied unchanged. Keys: n_units, n_complete, n_defined_cells, breaches, rbar, rbar_pts, side_means,
    slots_positive, rbar_vix_low, rbar_vix_high, cells (O2 rho per (slot, side)), boot_p5 and boot_undefined
    (bootstrap=True and period "dev" only, else None). The VIX halves use the development median of each slot."""
    own = [u for u in units if u["period"] == period]
    rhos = cells(own, O2)
    mean, defined = rbar(rhos)
    low, high = vix_halves(units)
    side_means = {}
    for side in SIDES:
        vals = [rhos[(slot, side)] for slot in SLOTS]
        side_means[side] = None if any(v is None for v in vals) else sum(vals) / len(vals)
    slots_positive = 0
    for slot in SLOTS:
        pair = [rhos[(slot, side)] for side in SIDES]
        slots_positive += all(v is not None for v in pair) and sum(pair) / 2 > 0
    stats = {"n_units": len(own), "n_complete": sum(complete(u) for u in own), "n_defined_cells": defined,
             "breaches": breach_rates(own, cuts), "rbar": mean, "rbar_pts": rbar(cells(own, O2_PTS))[0],
             "side_means": side_means, "slots_positive": slots_positive, "cells": rhos,
             "rbar_vix_low": rbar(cells([u for u in low if u["period"] == period], O2))[0],
             "rbar_vix_high": rbar(cells([u for u in high if u["period"] == period], O2))[0],
             "boot_p5": None, "boot_undefined": None}
    if bootstrap and period == "dev":
        stats["boot_p5"], stats["boot_undefined"] = bootstrap_rbar(own, O2, sorted({u["date"] for u in own}))
    return stats


# ---------------------------------------------------------------- analysis D: the frozen replay of a P1 condition

THIN_ROWS = 30  # a cut computed from fewer development rows is marked "thin"
STATUSES = ("blocked", "passing", "not evaluable")


def _window_times(run):
    """Every 5-minute clock time of the entry window (entryStart..entryEnd inclusive), as HH:MM:SS."""
    s = e3.settings_of(run)
    start = _minute(e3.hms(s.get("entryStart", "10:00")))
    end = _minute(e3.hms(s.get("entryEnd", "15:00")))
    return [f"{m // 60:02d}:{m % 60:02d}:00" for m in range(start, end + 1, 5)]


def _row_p1(row):
    p1 = (row.get("facts") or {}).get("realizedVsImplied30m")
    return p1 if _number(p1) else None


def cut_table(run):
    """{time: {"cuts": (lower, upper) | None, "n": rows, "thin": n < 30}} for every 5-minute time of the entry window.
    The cuts are tercile_cuts over the development trace rows at that time that have P1 and both candidates; a time
    without such rows is unavailable (None, the quantile function is never called)."""
    values = {t: [] for t in _window_times(run)}
    for row in e3.trace_of(run):
        t = e3.hms(row["time"])
        cands = row.get("candidates") or {}
        if (t in values and period_of(row["date"]) == "dev" and _row_p1(row) is not None
                and cands.get("call") is not None and cands.get("put") is not None):
            values[t].append(_row_p1(row))
    return {t: {"cuts": tercile_cuts(v) if v else None, "n": len(v), "thin": len(v) < THIN_ROWS}
            for t, v in values.items()}


def condition_status(row, table, condition=True):
    """"blocked" (P1 above the cut of the row's time), "passing", or "not evaluable" (P1 missing or no cut: the
    condition does not block). With condition False nothing is blocked."""
    entry = table.get(e3.hms(row["time"]))
    cuts = entry["cuts"] if entry else None
    p1 = _row_p1(row)
    if p1 is None or cuts is None:
        return "not evaluable"
    return "blocked" if condition and p1 > cuts[1] else "passing"


def spread_outcome(row, side, raw_dir, cache):
    """The port's outcomes of the (hypothetical) spread of the row's candidate for `side`, entered at the row's time
    with the row's spx and vix (_unit: d12.measures and full_horizon, flat). None when the candidate, the facts or the
    raw candles are missing."""
    cand = (row.get("candidates") or {}).get(side.lower())
    facts = row.get("facts") or {}
    spx, vix = facts.get("spx"), facts.get("vix")
    if cand is None or not _positive(spx) or not _positive(vix):
        return None
    candles = _day_candles(cache, raw_dir, row["date"])
    if isinstance(candles, Exception):
        return None
    return _unit(row["date"], period_of(row["date"]), row["time"][:5], side, row["time"], _row_p1(row),
                 facts.get("realizedVol30m"), vix, cand["shortStrike"], spx, entry_em(spx, vix, row["time"]), candles)


def _entry_record(row, entry, status, raw_dir, cache):
    time, side, short, long = entry
    return {"time": time, "side": side, "shortStrike": short, "longStrike": long, "p1": _row_p1(row),
            "status": status, "outcome": spread_outcome(row, side, raw_dir, cache)}


def replay(run, raw_dir, table, condition=True):
    """{date: record} for every date on which version 3's own rules (e003 eligible_entry, nothing ablated, data-error
    days skipped) select an entry. record: date, period, status ("blocked" | "passing" | "not evaluable"), original
    (time, side, shortStrike, longStrike, p1, status, outcome) and replacement: None (not blocked), "removed", or a
    dict like original plus fail_open and hypothetical. For a blocked original the replacement is the first later row of
    the window that is eligible and not blocked. condition=False blocks nothing."""
    e3.require_replayable(run)
    s = e3.settings_of(run)
    points, sides = e3.points_of(run), e3.rule_sides(run["strategy"])
    threshold, slippage = s["scoreThreshold"], s["slippage"]
    errors = {e.get("date") for e in run["details"].get("dataErrors") or []}
    cache, out = {}, {}
    for day, rows in e3.window_rows(run).items():
        if day in errors:
            continue
        for i, row in enumerate(rows):
            entry = e3.eligible_entry(row, points, (), sides, threshold, slippage)
            if entry is None:
                continue
            status = condition_status(row, table, condition)
            record = {"date": day, "period": period_of(day), "status": status, "replacement": None,
                      "original": _entry_record(row, entry, status, raw_dir, cache)}
            if status == "blocked":
                record["replacement"] = "removed"
                for later in rows[i + 1:]:
                    later_entry = e3.eligible_entry(later, points, (), sides, threshold, slippage)
                    later_status = condition_status(later, table, condition)
                    if later_entry is not None and later_status != "blocked":
                        rep = _entry_record(later, later_entry, later_status, raw_dir, cache)
                        rep.update(fail_open=later_status == "not evaluable", hypothetical=True)
                        record["replacement"] = rep
                        break
            out[day] = record
            break
    return out


def replay_entries_of(rep):
    return {day: (r["original"]["time"], r["original"]["side"], r["original"]["shortStrike"],
                  r["original"]["longStrike"]) for day, r in rep.items()}


def replay_counts(rep, period):
    """Counts of one period: originals, blocked, passing, not evaluable, replacements found, fail-open replacements,
    removed days."""
    own = [r for r in rep.values() if r["period"] == period]
    reps = [r["replacement"] for r in own if isinstance(r["replacement"], dict)]
    return {"originals": len(own), "blocked": sum(r["status"] == "blocked" for r in own),
            "passing": sum(r["status"] == "passing" for r in own),
            "not evaluable": sum(r["status"] == "not evaluable" for r in own),
            "replacements": len(reps), "fail-open": sum(r["fail_open"] for r in reps),
            "removed": sum(r["replacement"] == "removed" for r in own)}


def s3_trade_units(run, raw_dir):
    """Version 3's own trades entered at 10:00 (they carry no P1): one unit each with p3 set and p1 None."""
    units, cache = [], {}
    for t in run["details"]["trades"]:
        period = period_of(t["date"])
        facts = t.get("entryFacts") or {}
        if t["entryTime"][:5] != "10:00" or period is None or not _positive(facts.get("vix")):
            continue
        candles = _day_candles(cache, raw_dir, t["date"])
        if isinstance(candles, Exception) or not _positive(t.get("entryEmPts")):
            continue
        u = _unit(t["date"], period, "10:00", t["side"], t["entryTime"], None, facts.get("realizedVol30m"),
                  facts["vix"], t["shortStrike"], t["spxAtEntry"], t["entryEmPts"], candles)
        u["p3"] = p3(candles, facts["vix"])
        units.append(u)
    return units


# ---------------------------------------------------------------- analyse

OUTCOME_ROWS = (("O2 EM", "O2", True), ("O2 points", "O2_PTS", True), ("MAE EM", "mae", True),
                ("-d30", "d30", False), ("-d60", "d60", False), ("-d120", "d120", False), ("-close", "close", False))
PERIOD_KEYS = tuple(key for key, _, _ in PERIODS)
MAX_LISTED = d12.MAX_LISTED
CELL_KEYS = tuple((slot, side) for slot in SLOTS for side in SIDES)

NOTES = (
    "Units. S2 is the main sample: at 10:30, 11:00, 12:00 and 13:00 on every date, each side's candidate of the control "
    "trace row (with P1 and both candidates) is a hypothetical spread. Hypothetical spreads are price paths only: no "
    "price, credit or profit is used, and they are not trades the strategy wanted.",
    "Complete units only for O1 and O2 (horizonComplete: every expected 5-minute bar valid); the MAE and the point "
    "distance of O2 use the same units. The fixed-horizon outcomes (-d30, -d60, -d120, -close) use their own nulls and "
    "all units. Incomplete units are counted by slot, side, period and tercile.",
    "All outcomes are signed so that positive = worse: -minimum distance, MAE, -distance. A positive rho with P1 is the "
    "hypothesis.",
    "Per cell, Spearman rho (average ranks) is undefined with fewer than 10 units or a constant variable. R-bar is the "
    "equal-weight mean of the defined cells of the 8 (slot, side) cells.",
    "Terciles: cut points per clock time from the development P1 values (statistics.quantiles, n=3, inclusive); "
    "bottom = P1 <= lower cut, top = P1 > upper cut; applied unchanged to the reference. An empty tercile (no complete "
    "unit in a band, pooled over slots and sides) is read as empty, not as a zero rate.",
    "Robustness S3 of the classification (not the P3 sample): a side mean is undefined, and fails, if any of its 4 slot "
    "cells is undefined; an undefined slot counts as not positive (at most one of the 4 slots may fail); an "
    "undefined VIX-half R-bar fails.",
    "Bootstrap: the dates are resampled with replacement (a drawn date brings all its slots and sides), seed 20261201, "
    "@DRAWS@ draws; the 5th percentile is taken over the defined draws, statistics.quantiles(n=20, inclusive)[0]; draws "
    "whose R-bar is undefined are counted and reported as undefined draws.",
    "Only S2 with P1, O2 and the breach rate are classified. P2, P3, MAE, the fixed horizons, the VIX comparison and "
    "analysis D are described. P3 is descriptive only: it is never part of the classification or the replay "
    "condition.",
    "A tercile cut is unavailable when fewer than 2 values exist (statistics.quantiles needs 2); a time with an "
    "unavailable cut is not evaluable (fail-open).",
    "P3 (9:30-9:55 at the 10:00 step) never coincides with the engine's 30-minute window, so P3 has no separate parity "
    "check; it uses the same rv_ratio code that passes parity at 30 minutes on every trace row with "
    "realizedVsImplied30m.",
    "Bottom-zero rule: with 0 breaches in the bottom tercile, the breach ratio counts as met only when the top tercile "
    "has at least 5 breaches.",
    "Replay (analysis D, descriptive): a blocked entry has P1 > c(t), the development upper-tercile cut of that clock "
    "time. Fail-open policy: a missing P1 or an unavailable cut (10:00) is not evaluable and does not block, for "
    "originals and replacements alike. A replacement is the first later eligible row (e003 eligible_entry, nothing "
    "ablated) that is not blocked; fail-open replacements are counted separately and a blocked day without such a "
    "row is removed. Every replacement is hypothetical; originals and replacements take their outcomes from the "
    "ports with that row's spx, vix and candidate.",
)


def _med(values):
    values = [v for v in values if v is not None]
    return statistics.median(values) if values else None


def predictor_units(units, key):
    """Copies of the units with the named predictor ("vix", "p2") in the p1 slot, for the association functions."""
    return [dict(u, p1=u.get(key)) for u in units]


def outcome_rows(units, period, draws, key="p1"):
    """For each outcome row: label, rhos (8 cells), rbar, defined, p5 and undefined (the date bootstrap, for P1 and
    VIX; None for P2)."""
    own = [u for u in units if u["period"] == period]
    own = own if key == "p1" else predictor_units(own, key)
    dates = sorted({u["date"] for u in own})
    rows = []
    for name, okey, complete_only in OUTCOME_ROWS:
        fn = OUTCOMES[okey]
        rhos = cells(own, fn, complete_only)
        mean, defined = rbar(rhos)
        p5, undefined = (bootstrap_rbar(own, fn, dates, draws, SEED, complete_only) if key in ("p1", "vix")
                         else (None, None))
        rows.append({"label": name, "key": okey, "rhos": rhos, "rbar": mean, "defined": defined, "p5": p5,
                     "undefined": undefined})
    return rows


def band_summary(units, cuts):
    """{band: {...}} pooled over slots and sides: units, complete units, breaches among complete units, near-60 (events,
    units with a 60-minute distance) and the median minimum distance (EM and points) of the complete units."""
    out = {}
    for b in ("bottom", "middle", "top"):
        own = [u for u in units if band(u["p1"], cuts.get(u["slot"])) == b]
        comp = [u for u in own if complete(u)]
        near = [u["near60"] for u in own if u.get("near60") is not None]
        out[b] = {"units": len(own), "complete": len(comp),
                  "breaches": sum(1 for u in comp if u.get("breached")), "near60": (sum(near), len(near)),
                  "med_min_em": _med([u.get("minDistEm") for u in comp]),
                  "med_min_pts": _med([u.get("minDistPts") for u in comp])}
    return out


def arm_stats(outcomes):
    """Descriptive outcomes of a group of spreads (a list of units, None entries allowed)."""
    us = [o for o in outcomes if o is not None]
    comp = [u for u in us if complete(u)]
    near = [u["near60"] for u in us if u.get("near60") is not None]
    itm = [u["itmClose"] for u in us if u.get("itmClose") is not None]
    return {"n": len(outcomes), "with_outcome": len(us), "complete": len(comp),
            "breaches": sum(1 for u in comp if u.get("breached")), "near60": (sum(near), len(near)),
            "itm_close": (sum(itm), len(itm)), "med_min_em": _med([u.get("minDistEm") for u in comp]),
            "med_min_pts": _med([u.get("minDistPts") for u in comp]), "med_d60": _med([u.get("d60") for u in us]),
            "med_close": _med([u.get("close") for u in us])}


def replay_views(rep, period):
    own = [r for r in rep.values() if r["period"] == period]
    filt = {s: arm_stats([r["original"]["outcome"] for r in own if r["status"] == s]) for s in STATUSES}
    pairs_ = [(r["original"]["outcome"], r["replacement"]["outcome"]) for r in own
              if isinstance(r["replacement"], dict)]
    paired = {}
    for name, key, need_complete in (("minimum distance EM", "minDistEm", True), ("distance at 60 min EM", "d60", False),
                                     ("close distance EM", "close", False)):
        diffs = [b[key] - a[key] for a, b in pairs_
                 if a and b and a.get(key) is not None and b.get(key) is not None
                 and (not need_complete or (complete(a) and complete(b)))]
        paired[name] = (len(diffs), _med(diffs))
    return {"filter": filt, "blocked_with_replacement": arm_stats([a for a, _ in pairs_]),
            "replacement": arm_stats([b for _, b in pairs_]), "paired": paired}


def _spearman_rows(units, predictor, outcomes):
    rows = []
    for name, okey, complete_only in outcomes:
        fn = OUTCOMES[okey]
        xs, ys = [], []
        for u in units:
            x, y = u.get(predictor), fn(u)
            if x is None or y is None or (complete_only and not complete(u)):
                continue
            xs.append(x)
            ys.append(y)
        rows.append((name, len(xs), spearman(xs, ys)))
    return rows


def _run_dates(run):
    dates = {r["date"] for r in e3.trace_of(run)} | {t["date"] for t in run["details"]["trades"]}
    dates |= {x.get("date") for x in run["details"].get("days") or [] if isinstance(x, dict)}
    return sorted(x for x in dates if x)


def _period_info(p, s2, s1, s3, s3_trades, cuts, rep, draws):
    own = [u for u in s2 if u["period"] == p]
    info = {"stats": period_statistics(s2, cuts, p, bootstrap=False),
            "p1": outcome_rows(s2, p, draws), "vix": outcome_rows(s2, p, draws, "vix"),
            "p2": outcome_rows(s2, p, draws, "p2"), "bands": band_summary(own, cuts)}
    low, high = vix_halves(s2)
    info["halves"] = {}
    for half, group in (("low VIX", low), ("high VIX", high)):
        g = [u for u in group if u["period"] == p]
        info["halves"][half] = {"n": len(g), "o2": rbar(cells(g, O2)), "pts": rbar(cells(g, O2_PTS)),
                                "mae": rbar(cells(g, OUTCOMES["mae"]))}
    info["rho_p1_vix"] = {}
    for slot in SLOTS:
        seen = {}
        for u in own:
            if u["slot"] == slot and u["p1"] is not None and u["vix"] is not None:
                seen.setdefault(u["date"], (u["p1"], u["vix"]))
        info["rho_p1_vix"][slot] = (len(seen), spearman([a for a, _ in seen.values()], [b for _, b in seen.values()]))
    info["coverage"] = []
    for slot in SLOTS:
        for side in SIDES:
            g = [u for u in own if u["slot"] == slot and u["side"] == side]
            bands = {b: [u for u in g if band(u["p1"], cuts.get(slot)) == b] for b in ("bottom", "middle", "top")}
            info["coverage"].append({"slot": slot, "side": side, "units": len(g),
                                     "complete": sum(complete(u) for u in g),
                                     "median_p1": _med([u["p1"] for u in g]),
                                     "bands": {b: (len(v), sum(not complete(u) for u in v))
                                               for b, v in bands.items()}})
    months = {}
    for u in own:
        m = months.setdefault(u["date"][:7], {"units": 0, "complete": 0, "dates": set()})
        m["units"] += 1
        m["complete"] += complete(u)
        m["dates"].add(u["date"])
    info["months"] = {k: (v["units"], v["complete"], len(v["dates"])) for k, v in sorted(months.items())}
    s1p = [u for u in s1 if u["period"] == p]
    info["s1"] = {"n": len(s1p), "p1": _spearman_rows(s1p, "p1", OUTCOME_ROWS),
                  "p2": _spearman_rows(s1p, "p2", OUTCOME_ROWS)}
    s3p = [u for u in s3 if u["period"] == p]
    info["s3"] = {side: (sum(u["side"] == side for u in s3p),
                         _spearman_rows([u for u in s3p if u["side"] == side], "p3", OUTCOME_ROWS)) for side in SIDES}
    s3t = [u for u in s3_trades if u["period"] == p]
    info["s3_trades"] = (len(s3t), _spearman_rows(s3t, "p3", OUTCOME_ROWS))
    info["replay"] = replay_views(rep, p)
    return info


def analyse(run, raw_dir, draws=BOOT, path=""):
    """The whole report. When a check fails, "ok" is False and the report holds the inputs and the checks only.
    ValueError (a usage error) if the run is not replayable by the frozen replay."""
    del READ_DATES[:]
    name = d12.run_name(run)
    report = {"inputs": [("control", name, path, len(run["details"]["trades"]), len(e3.trace_of(run)))],
              "rawDir": str(raw_dir), "checks": [], "notes": tuple(n.replace("@DRAWS@", str(draws)) for n in NOTES), "draws": draws}
    checks = report["checks"]
    dates = _run_dates(run)
    late = [x for x in dates if x > LAST_DATA_DATE]
    checks.append(d12._check("data range", [f"{x}: after {LAST_DATA_DATE}, its candle file would be needed"
                                            for x in late],
                             f"last data date {dates[-1] if dates else '-'} <= {LAST_DATA_DATE}"))
    if late:
        report["ok"] = False
        return report
    try:
        _analyse_checked(report, run, raw_dir, draws, name)
    except ReadGuardError as e:
        checks.append(d12._check("candle files read", [str(e)], ""))
        report["ok"] = False
        for key in ("cuts", "table", "replay", "counts", "exclusions", "periods", "classification", "criteria"):
            report.pop(key, None)
    return report


def _analyse_checked(report, run, raw_dir, draws, name):
    checks = report["checks"]
    e3.require_replayable(run)
    checks.append(d12._check(f"parity trades ({name})", parity_problems(run, raw_dir),
                             f"{len(run['details']['trades'])} trades, the port reproduces the horizon fields"))
    rv_rows = sum(1 for r in e3.trace_of(run) if (r.get("facts") or {}).get("realizedVsImplied30m") is not None)
    checks.append(d12._check(f"parity realized volatility ({name})", rv_parity_problems(run, raw_dir),
                             f"{rv_rows} trace rows, the port reproduces realizedVol30m and realizedVsImplied30m"))
    table = cut_table(run)
    base = replay(run, raw_dir, table, condition=False)
    entries = e3.entries_of(run)
    checks.append(d12._check("replay without condition = version 3 entries",
                             e3.entry_differences(run, replay_entries_of(base)), f"{len(entries)} entries reproduced"))
    rep = replay(run, raw_dir, table, condition=True)
    missing = [f"{day}: {label}" for day, r in rep.items()
               for label, e in (("original", r["original"]), ("replacement", r["replacement"]))
               if isinstance(e, dict) and e["outcome"] is None]
    checks.append(d12._check("replay outcomes available", missing, f"{len(rep)} originals and their replacements"))
    checks.append(d12._check("candle files read", [f"{x} is after {LAST_DATA_DATE}" for x in sorted(set(READ_DATES))
                                                   if x > LAST_DATA_DATE],
                             f"{len(set(READ_DATES))} dates read, none after {LAST_DATA_DATE}"))
    report["ok"] = all(c[1] == "PASS" for c in checks)
    if not report["ok"]:
        return

    s2, s2_ex = s2_units(run, raw_dir)
    s3, s3_ex = s3_units(run, raw_dir)
    s1, s1_ex = s1_units(run, raw_dir)
    s3_trades = s3_trade_units(run, raw_dir)
    cuts = slot_cuts(s2)
    report.update(cuts=cuts, table=table, replay=rep, counts={p: replay_counts(rep, p) for p in PERIOD_KEYS},
                  exclusions={"S2": s2_ex, "S3": s3_ex, "S1": s1_ex},
                  periods={p: _period_info(p, s2, s1, s3, s3_trades, cuts, rep, draws) for p in PERIOD_KEYS})
    dev, ref = report["periods"]["dev"], report["periods"]["ref"]
    boot = dev["p1"][0]  # O2 EM: the bootstrap the classification uses
    dev["stats"]["boot_p5"], dev["stats"]["boot_undefined"] = boot["p5"], boot["undefined"]
    report["classification"] = classify(dev["stats"], ref["stats"])
    report["criteria"] = support_criteria(dev["stats"], ref["stats"])


# ---------------------------------------------------------------- output

def _f(x, digits=3):
    return "n/a" if x is None else f"{x:.{digits}f}"


def _table(headers, rows):
    return cmp.table(headers, rows) + [""]


def _rate(pair):
    k, n = pair
    return f"{k}/{n} ({k / n:.3f})" if n else f"{k}/0"


def ratio_text(top, bottom):
    """Top rate / bottom rate of (breaches, n) pairs: 2 decimals, "n/a" when either rate is undefined (n = 0) or both
    are 0, the infinity sign when the bottom rate is 0 and the top rate is above 0."""
    if top[1] <= 0 or bottom[1] <= 0:
        return "n/a"
    if bottom[0] == 0:
        return "∞" if top[0] > 0 else "n/a"
    return f"{(top[0] * bottom[1]) / (bottom[0] * top[1]):.2f}"


def _period_name(key):
    return next(name for k, name, _ in PERIODS if k == key)


def _outcome_table(rows):
    headers = ["Outcome"] + [f"{s} {k[0]}" for s, k in CELL_KEYS] + ["R-bar", "cells defined",
                                                                     "bootstrap 5th percentile", "undefined draws"]
    return _table(headers, [[r["label"]] + [_f(r["rhos"][c]) for c in CELL_KEYS] +
                            [_f(r["rbar"]), f"{r['defined']}/8", _f(r["p5"]),
                             "n/a" if r["undefined"] is None else r["undefined"]] for r in rows])


def _arm_rows(arms):
    return [[label, a["n"], a["with_outcome"], a["complete"], _rate((a["breaches"], a["complete"])),
             _rate(a["near60"]), _rate(a["itm_close"]), _f(a["med_min_em"]), _f(a["med_min_pts"], 2),
             _f(a["med_d60"]), _f(a["med_close"])] for label, a in arms]


ARM_HEADERS = ["Group", "spreads", "with outcome", "complete", "breached (complete)", "near-strike at 60 min",
               "in the money at close", "median min distance EM", "median min distance pts",
               "median distance at 60 min EM", "median close distance EM"]


def _render_exclusions(report):
    rows = []
    for sample, ex in report["exclusions"].items():
        for (reason, slot, period), n in sorted(ex.items()):
            rows.append([sample, reason, slot, "outside periods" if period == "none" else _period_name(period), n])
    return _table(["Sample", "Reason", "Slot", "Period", "rows"], rows) if rows else ["No exclusions.", ""]


def render(report):
    out = ["# D010 realized volatility and later adverse moves", "", "## Inputs", ""]
    out += _table(["Run", "Run ID", "File", "Trades", "Trace rows"], [list(r) for r in report["inputs"]])
    out += [f"Raw candles: {report['rawDir']}; bootstrap draws: {report['draws']}", "", "## Checks", ""]
    out += _table(["Check", "Result", "Detail"], [list(c) for c in report["checks"]])
    out += [f"Checks: {'PASS' if report['ok'] else 'FAIL'}", ""]
    if not report["ok"]:
        out += ["A check failed: no tables are produced."]
        return "\n".join(out) + "\n"
    out += ["## Method notes", ""] + [f"- {n}" for n in report["notes"]] + [""]
    out += ["## Predictor coverage and exclusions", "", "Exclusions (rows):", ""] + _render_exclusions(report)
    out += ["S2 hypothetical spreads by slot, side, period and P1 tercile (units / incomplete units per tercile, "
            "terciles from the development cuts):", ""]
    for p in PERIOD_KEYS:
        out += [f"### {_period_name(p)}", ""]
        out += _table(["Slot", "Side", "units", "complete", "incomplete", "median P1", "bottom (units/incomplete)",
                       "middle", "top"],
                      [[c["slot"], c["side"], c["units"], c["complete"], c["units"] - c["complete"],
                        _f(c["median_p1"]), *[f"{c['bands'][b][0]}/{c['bands'][b][1]}"
                                              for b in ("bottom", "middle", "top")]]
                       for c in report["periods"][p]["coverage"]])
    out += ["## S1 version 3 trades (described)", "",
            "Version 3 trades that carry P1, pooled over entry times (not within slot): this re-computes A005's "
            "calculation and is not new evidence. rho is Spearman, undefined below 10 units.", ""]
    for p in PERIOD_KEYS:
        s1 = report["periods"][p]["s1"]
        out += [f"### {_period_name(p)}: {s1['n']} trades with P1", ""]
        out += _table(["Outcome", "n", "rho(P1, outcome)", "rho(P2, outcome)"],
                      [[a[0], a[1], _f(a[2]), _f(b[2])] for a, b in zip(s1["p1"], s1["p2"])])
    out += ["## A. Association within time (S2, hypothetical spreads)", "",
            "Per-cell rho between P1 and each outcome (positive = worse), R-bar over the defined cells and the date "
            "bootstrap 5th percentile of R-bar. The two periods are never combined. O2 points is the point-distance "
            "robustness; -d30, -d60, -d120 and -close are the swing-against-drift outcomes (analysis C).", ""]
    for p in PERIOD_KEYS:
        info = report["periods"][p]
        out += [f"### {_period_name(p)}: Per-cell rho, R-bar and bootstrap 5th percentile "
                f"({info['stats']['n_units']} hypothetical units, {info['stats']['n_complete']} complete)", ""]
        out += _outcome_table(info["p1"])
        out += [f"### {_period_name(p)}: P2 (realizedVol30m) as predictor, R-bar (described)", ""]
        out += _table(["Outcome", "R-bar", "cells defined"], [[r["label"], _f(r["rbar"]), f"{r['defined']}/8"]
                                                              for r in info["p2"]])
    out += ["### Breach, near-60 and minimum distance by P1 tercile (pooled over slots and sides; hypothetical "
            "spreads)", ""]
    for p in PERIOD_KEYS:
        b = report["periods"][p]["bands"]
        out += [f"{_period_name(p)}:", ""]
        out += _table(["Tercile", "units", "complete", "breach rate (complete)", "near-strike at 60 min",
                       "median min distance EM", "median min distance pts"],
                      [[t, b[t]["units"], b[t]["complete"], _rate((b[t]["breaches"], b[t]["complete"])),
                        _rate(b[t]["near60"]), _f(b[t]["med_min_em"]), _f(b[t]["med_min_pts"], 2)]
                       for t in ("bottom", "middle", "top")])
        ratio = ratio_text((b["top"]["breaches"], b["top"]["complete"]),
                           (b["bottom"]["breaches"], b["bottom"]["complete"]))
        out += [f"Ratio top rate ÷ bottom rate: {ratio}", ""]
    out += ["## B. Beyond VIX", "", "### VIX halves (per slot, split at the development median VIX of the slot)", ""]
    for p in PERIOD_KEYS:
        out += [f"{_period_name(p)}:", ""]
        out += _table(["Half", "units", "R-bar O2 EM", "cells defined", "R-bar O2 points", "R-bar MAE EM"],
                      [[k, v["n"], _f(v["o2"][0]), f"{v['o2'][1]}/8", _f(v["pts"][0]), _f(v["mae"][0])]
                       for k, v in report["periods"][p]["halves"].items()])
    out += ["### VIX as a predictor (R-bar of VIX with the same outcomes, with its bootstrap 5th percentile)", ""]
    for p in PERIOD_KEYS:
        out += [f"{_period_name(p)}:", ""] + _outcome_table(report["periods"][p]["vix"])
    out += ["### rho(P1, VIX) per slot (one value per date)", ""]
    for p in PERIOD_KEYS:
        out += [f"{_period_name(p)}:", ""]
        out += _table(["Slot", "dates", "rho(P1, VIX)"],
                      [[s, v[0], _f(v[1])] for s, v in report["periods"][p]["rho_p1_vix"].items()])
    out += ["## S3 (P3, described)", "",
            "P3 is the since-open realized volatility at the 10:00 step, over the same hypothetical construction and "
            "over version 3's own 10:00 trades. Descriptive only.", ""]
    for p in PERIOD_KEYS:
        info = report["periods"][p]
        out += [f"### {_period_name(p)}", ""]
        for side in SIDES:
            n, rows = info["s3"][side]
            out += [f"Hypothetical spreads at 10:00, {side}: {n} units", ""]
            out += _table(["Outcome", "n", "rho(P3, outcome)"], [[a, b, _f(c)] for a, b, c in rows])
        n, rows = info["s3_trades"]
        out += [f"Version 3 trades at 10:00: {n}", ""]
        out += _table(["Outcome", "n", "rho(P3, outcome)"], [[a, b, _f(c)] for a, b, c in rows])
    out += ["## Per-month unit counts", "", "Hypothetical S2 units.", ""]
    for p in PERIOD_KEYS:
        out += [f"{_period_name(p)}:", ""]
        out += _table(["Month", "units", "complete units", "dates"],
                      [[m, *v] for m, v in report["periods"][p]["months"].items()])
    out += ["## D. Replay of a P1 condition on version 3", "",
            "Descriptive frozen replay, not a strategy test. A condition blocks an entry when P1 is above the "
            "development upper-tercile cut c(t) of its clock time; a missing P1 or an unavailable cut does not block "
            "(fail-open).", "", "### Cut table c(t)", ""]
    out += _table(["Time", "development rows", "thin", "lower cut", "c(t) upper cut"],
                  [[t, e["n"], "thin" if e["thin"] else "", "unavailable" if e["cuts"] is None else _f(e["cuts"][0]),
                    "unavailable" if e["cuts"] is None else _f(e["cuts"][1])] for t, e in report["table"].items()])
    out += ["### Counts", ""]
    keys = ("originals", "blocked", "passing", "not evaluable", "replacements", "fail-open", "removed")
    out += _table(["Period", "originals", "blocked", "passing", "not evaluable", "replacements found",
                   "fail-open replacements", "removed days"],
                  [[_period_name(p), *(report["counts"][p][k] for k in keys)] for p in PERIOD_KEYS])
    out += ["### Filter view (version 3's original entries: blocked, passing, not evaluable)", ""]
    for p in PERIOD_KEYS:
        v = report["periods"][p]["replay"]
        out += [f"{_period_name(p)}:", ""] + _table(ARM_HEADERS, _arm_rows([(s, v["filter"][s]) for s in STATUSES]))
    out += ["### Replacement view (each replacement, a hypothetical spread, against its own blocked original)", ""]
    for p in PERIOD_KEYS:
        v = report["periods"][p]["replay"]
        out += [f"{_period_name(p)}:", ""]
        out += _table(ARM_HEADERS, _arm_rows([("blocked original", v["blocked_with_replacement"]),
                                              ("replacement (hypothetical)", v["replacement"])]))
        out += _table(["Paired difference, replacement minus original (hypothetical)", "pairs", "median"],
                      [[k, n, _f(m)] for k, (n, m) in v["paired"].items()])
    result, reason = report["classification"]
    dev, ref = report["periods"]["dev"]["stats"], report["periods"]["ref"]["stats"]
    out += ["## Classification", "",
            f"Development: {dev['n_complete']} complete units, R-bar(O2) {_f(dev['rbar'])}, bootstrap 5th percentile "
            f"{_f(dev['boot_p5'])}, {dev['boot_undefined']} undefined draws. Reference: {ref['n_complete']} complete "
            f"units, R-bar(O2) {_f(ref['rbar'])}.", ""]
    out += _table(["Result", "Reason"], [[result, reason]])
    out += ["For information: the decision table is evaluated in order and the first matching row decides; "
            "S1–S5 decide only when steps 1 and 2 do not.", ""]
    out += _table(["Criterion", "Met", "Detail"], [[k, "yes" if v[0] else "no", v[1]]
                                                   for k, v in report["criteria"].items()])
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- CLI

def main(argv):
    parser = argparse.ArgumentParser(prog="d010-realized-volatility.py", description=__doc__.split("\n")[0])
    parser.add_argument("--control", required=True)
    parser.add_argument("--raw-dir", required=True)
    parser.add_argument("--draws", type=int, default=BOOT, help=argparse.SUPPRESS)  # for the tests
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return 2
    try:
        if not Path(args.raw_dir).is_dir():
            raise ValueError(f"--raw-dir is not a directory: {args.raw_dir}")
        with open(args.control, encoding="utf-8") as f:
            run = json.load(f)
        report = analyse(run, args.raw_dir, args.draws, args.control)
        text = render(report)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
