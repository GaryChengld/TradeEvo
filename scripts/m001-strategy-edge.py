"""M001 strategy edge validation (read only; development dates only).

Compares version 3 with simple benchmarks at direction (A: random side, VWAP side), timing (B: random observable time
of the same day, earliest locked step) and no-trade (C: the VWAP side at 10:30 on every day, traded vs skipped days),
plus a descriptive table of whole benchmark strategies (D). Price-path outcomes only; no exit or P&L is simulated.
Design: strategies/odte-spx-credit-spread/research/M001-strategy-edge-validation.md (revision 2).

Only a development-only copy of the run reaches the outcome functions, and both candle loaders (D010's and D012's)
refuse dates after 2026-08-31 for the whole run. --preview reads entry conditions and candle validity only.
"""

import argparse
import contextlib
import importlib.util
import json
import math
import random
import statistics
import sys
from fractions import Fraction
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


d005 = _load("d005_market_regime", "d005-market-regime.py")
d10 = d005.d10
d12 = d10.d12

DEV_FIRST, DEV_LAST = "2026-04-01", "2026-08-31"
WINDOW = ("10:00:00", "15:00:00")
B_LAST = "14:45:00"
C_TIME = "10:30:00"
NEAR60_EM60 = 1.0
DRAWS = 2000
SEED = 20261202
MIN_A, MIN_B, MIN_C_TRADED, MIN_C_SKIPPED = 30, 30, 30, 8
SIDES = ("CALL", "PUT")
QUALITY_ITEMS = ("spx", "vix", "add", "walls")


# ---------------------------------------------------------------- development guard

def dev_run(run):
    """A copy of the run with only development-dated trades and trace rows."""
    def dev(d):
        return isinstance(d, str) and DEV_FIRST <= d <= DEV_LAST
    details = dict(run["details"])
    details["trades"] = [t for t in run["details"]["trades"] if dev(t.get("date"))]
    details["trace"] = [r for r in run["details"].get("trace") or [] if dev(r.get("date"))]
    return dict(run, details=details)


@contextlib.contextmanager
def guarded_loaders(last=DEV_LAST):
    """Both candle loaders (d10.load_candles, d12.load_candles) refuse dates after `last` and record every read."""
    originals = (d10.load_candles, d12.load_candles)

    def guard(inner):
        def load(raw_dir, date):
            if date > last:
                raise d10.ReadGuardError(f"{date} is after {last}: M001 reads development dates only")
            d10.READ_DATES.append(date)
            return inner(raw_dir, date)
        return load
    d10.load_candles, d12.load_candles = guard(originals[0]), guard(originals[1])
    try:
        yield
    finally:
        d10.load_candles, d12.load_candles = originals


# ---------------------------------------------------------------- entry conditions (no outcome)

def data_eligible(row):
    """In the entry window, spx/vix/add/walls VALID and both candidates present."""
    if not (WINDOW[0] <= row.get("time", "") <= WINDOW[1]):
        return False
    q = row.get("quality") or {}
    if not all((q.get(k) or {}).get("status") == "VALID" for k in QUALITY_ITEMS):
        return False
    c = row.get("candidates") or {}
    return bool(c.get("call")) and bool(c.get("put"))


def candidate(row, side):
    return (row.get("candidates") or {}).get(side.lower())


def tradable(row, side, slippage):
    """The engine's fill check on that side's candidate: price - slippage > 0."""
    c = candidate(row, side)
    price = c.get("price") if c else None
    return isinstance(price, (int, float)) and price - slippage > 0


def vwap_side(row):
    """PUT above VWAP, CALL below; None when spxVsVwapPct is 0 or missing (never filled with v3's side)."""
    v = (row.get("facts") or {}).get("spxVsVwapPct")
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v == 0:
        return None
    return "PUT" if v > 0 else "CALL"


def v3_entries(run):
    """(entries, problems): one entry per OPEN trace row, each matched one to one with a trade on date, entry time,
    side, short strike and long strike."""
    opens = [r for r in run["details"]["trace"] if r.get("decision") == "OPEN"]
    trades = list(run["details"]["trades"])
    entries, problems, used = [], [], set()
    for r in opens:
        c = r.get("candidate") or {}
        key = (r["date"], r["time"], r.get("side"), c.get("shortStrike"), c.get("longStrike"))
        hits = [i for i, t in enumerate(trades) if i not in used and (t.get("date"), t.get("entryTime"), t.get("side"),
                                                                      t.get("shortStrike"), t.get("longStrike")) == key]
        if len(hits) != 1:
            problems.append(f"{r['date']} {r['time']} {r.get('side')}: {len(hits)} matching trades")
            continue
        used.add(hits[0])
        entries.append({"date": r["date"], "time": r["time"], "side": r["side"], "row": r})
    extra = [i for i in range(len(trades)) if i not in used]
    if extra and not problems:
        problems.append(f"{len(extra)} trades without an OPEN trace row")
    return entries, problems


def _minute(time_text):
    return d10._minute(time_text)


def candle_ok(candles, minute):
    """A candle with this label exists and is a valid bar (validity only, no value is used)."""
    return any(_minute(c[0]) == minute and d10.valid_bar(c) for c in candles)


def _rows_by_date(run):
    out = {}
    for r in run["details"]["trace"]:
        out.setdefault(r["date"], []).append(r)
    return out


def locked_b_steps(run, raw_dir, entries, slippage):
    """Per entry day: the locked set (data-eligible steps up to 14:45 where v3's side is tradable and the T + 55
    candle is valid) and an inclusion status."""
    rows = _rows_by_date(run)
    cache, out = {}, {}
    for e in entries:
        candles = d10._day_candles(cache, raw_dir, e["date"])
        if isinstance(candles, Exception):
            out[e["date"]] = {"steps": [], "status": "raw candles not readable"}
            continue
        steps = [r["time"] for r in rows.get(e["date"], [])
                 if data_eligible(r) and r["time"] <= B_LAST and tradable(r, e["side"], slippage)
                 and candle_ok(candles, _minute(r["time"]) + 55)]
        if e["time"] not in steps:
            status = "v3 entry not locked"
        elif len(steps) < 2:
            status = "no alternative step"
        else:
            status = "included"
        out[e["date"]] = {"steps": steps, "status": status}
    return out


def _horizon_labels_ok(candles, time_text):
    """Every horizon candle (first grid label at or after entry to exitBy - 5) exists and is valid."""
    first = d10.first_label(time_text)
    last = _minute(d10.EXIT_BY) - d10.CANDLE_DELAY
    return first <= last and all(candle_ok(candles, x) for x in range(first, last + 1, 5))


def _near60_observable(candles, time_text):
    return d12._reference(candles, _minute(time_text), 60) is not None


def eligible_days(run):
    return sorted({r["date"] for r in run["details"]["trace"] if data_eligible(r)})


def c_inclusion(run, raw_dir, entries, slippage):
    """Per data-eligible day: the group (traded / skipped) and the C status of the VWAP side at 10:30. Observability
    comes from candle validity only."""
    rows = _rows_by_date(run)
    traded = {e["date"] for e in entries}
    cache, out = {}, {}
    for day in eligible_days(run):
        group = "traded" if day in traded else "skipped"
        r = next((x for x in rows.get(day, []) if x["time"] == C_TIME), None)
        side = vwap_side(r) if r is not None else None
        if r is None or not data_eligible(r):
            status = "10:30 not data-eligible"
        elif side is None:
            status = "no VWAP side"
        elif not tradable(r, side, slippage):
            status = "VWAP side untradable"
        else:
            candles = d10._day_candles(cache, raw_dir, day)
            if isinstance(candles, Exception):
                status = "raw candles not readable"
            elif not _horizon_labels_ok(candles, C_TIME):
                status = "breach not observable"
            elif not _near60_observable(candles, C_TIME):
                # unreachable at 10:30 while the horizon check passes (the 60-minute reference candle lies inside
                # the horizon); kept as a guard
                status = "near-60 not observable"
            else:
                status = "included"
        out[day] = {"group": group, "status": status, "side": side}
    return out


# ---------------------------------------------------------------- outcomes

def unit_at(row, side, candles):
    """The hypothetical spread's price-path outcomes (d10._unit: full horizon + D012 measures) at the row's own SPX
    and VIX."""
    facts = row["facts"]
    spx, vix = facts["spx"], facts["vix"]
    c = candidate(row, side)
    return d10._unit(row["date"], "dev", row["time"][:5], side, row["time"], None, None, vix, c["shortStrike"], spx,
                     d12.entry_em(spx, vix, row["time"]), candles)


def observation60(row, side, candles):
    """The exact 60-minute observation: the close of the valid candle labelled T + 55 (no fall-back), on the fixed
    EM60 scale. None when that candle is missing or invalid."""
    target = _minute(row["time"]) + 55
    bar = next((c for c in candles if _minute(c[0]) == target and d10.valid_bar(c)), None)
    if bar is None:
        return None
    facts = row["facts"]
    em60 = facts["spx"] * facts["vix"] / 100 * math.sqrt(60 / (252 * 390))
    short = candidate(row, side)["shortStrike"]
    close = bar[3]
    d60 = ((short - close) if side == "CALL" else (close - short)) / em60
    return {"em60": em60, "d60": d60, "near": d60 <= NEAR60_EM60}


def events(u):
    """(breach, near-60) as 1/0, each None when not observable."""
    b = (1 if u.get("breached") is True else 0) if u.get("complete") is True and u.get("breached") in (True, False) \
        else None
    n = None if u.get("near60") is None else (1 if u["near60"] is True else 0)
    return b, n


def observable(u):
    b, n = events(u)
    return b is not None, n is not None


def m_of(u):
    """M of one trade: breach + near-60, only when both components are observable."""
    b, n = events(u)
    return None if b is None or n is None else b + n


def p_share(value_v3, null_values):
    """Tail share, ties included: (1 + #{null <= v3}) / (draws + 1). Small = v3 better (fewer events)."""
    return Fraction(1 + sum(x <= value_v3 for x in null_values), len(null_values) + 1)


def classify(p, n, minimum):
    if p is None or n < minimum:
        return "INSUFFICIENT"
    if p <= Fraction(1, 10):
        return "EDGE"
    if p > Fraction(1, 2):
        return "NO EDGE"
    return "INCONCLUSIVE"


RESULT_TEXT = {"EDGE": "EDGE", "NO EDGE": "NO EDGE (this sample shows no edge)", "INCONCLUSIVE": "INCONCLUSIVE",
               "INSUFFICIENT": "INSUFFICIENT"}


# ---------------------------------------------------------------- analysis cores (pure; tested with known results)

def random_picks(n, draws, rng):
    """draws x n booleans: True = v3's side."""
    return [[rng.random() < 0.5 for _ in range(n)] for _ in range(draws)]


def a_core(pairs, draws):
    """pairs: per entry (M of v3's side, M of the other side). (M_v3, null totals, p)."""
    m_v3 = sum(a for a, _ in pairs)
    null = [sum(a if pick else b for (a, b), pick in zip(pairs, d)) for d in draws]
    return m_v3, null, p_share(m_v3, null)


def b_draws(days, draws, rng):
    return [[rng.randrange(len(day["options"])) for day in days] for _ in range(draws)]


def b_core(days, draws):
    """days: {"v3": near (0/1), "options": near values of the locked steps}. (v3 count, null counts, p)."""
    count = sum(day["v3"] for day in days)
    null = [sum(day["options"][i] for day, i in zip(days, d)) for d in draws]
    return count, null, p_share(count, null)


def c_permutations(n_traded, n_skipped, draws, rng):
    """draws label vectors over the pooled days (traded first, then skipped); True = skipped; sizes kept."""
    n = n_traded + n_skipped
    out = []
    for _ in range(draws):
        chosen = set(rng.sample(range(n), n_skipped))
        out.append([i in chosen for i in range(n)])
    return out


def c_core(traded, skipped, perms):
    """Statistic: mean M of skipped days minus mean M of traded days. p = (1 + #{perm stat >= observed}) / (n + 1)."""
    def stat(values, labels):
        s = [v for v, lab in zip(values, labels) if lab]
        t = [v for v, lab in zip(values, labels) if not lab]
        return statistics.fmean(s) - statistics.fmean(t)
    pooled = list(traded) + list(skipped)
    observed = stat(pooled, [False] * len(traded) + [True] * len(skipped))
    null = [stat(pooled, p) for p in perms]
    return observed, null, Fraction(1 + sum(x >= observed for x in null), len(null) + 1)


def d_row(name, sample, units, statuses):
    """One D row: the sample label, the day statuses, the trades, M per trade on trades with both components
    observable, and each event rate with its own denominator."""
    ms = [m_of(u) for u in units]
    ms = [x for x in ms if x is not None]
    b = [events(u)[0] for u in units]
    n = [events(u)[1] for u in units]
    itm = [u.get("itmClose") for u in units]

    def rate(values):
        seen = [v for v in values if v is not None]
        return (sum(1 for v in seen if v), len(seen))
    statuses = dict(statuses)
    statuses["traded, breach missing"] = sum(1 for v in b if v is None)
    statuses["traded, near-60 missing"] = sum(1 for v in n if v is None)
    return {"name": name, "sample": sample, "statuses": statuses, "trades": len(units), "mN": len(ms),
            "mSum": sum(ms), "breach": rate(b), "near60": rate(n), "itm": rate(itm)}


# ---------------------------------------------------------------- expected values and checks

EXPECTED = {"eligibleDays": 84, "eligibleSteps": 5092, "entries": 69, "vwapAgree": 62, "vwapDiffer": 7,
            "vwapNone": 0}


def expected_values(dev, entries):
    steps = [r for r in dev["details"]["trace"] if data_eligible(r)]
    agree = differ = none = 0
    for e in entries:
        s = vwap_side(e["row"])
        if s is None:
            none += 1
        elif s == e["side"]:
            agree += 1
        else:
            differ += 1
    return {"eligibleDays": len({r["date"] for r in steps}), "eligibleSteps": len(steps), "entries": len(entries),
            "vwapAgree": agree, "vwapDiffer": differ, "vwapNone": none}


def _other(side):
    return "PUT" if side == "CALL" else "CALL"


def _first_eligible(rows):
    return next((r for r in rows if data_eligible(r)), None)


# ---------------------------------------------------------------- analyse

def analyse(run, raw_dir, path="", preview=False, expected=None, draws=DRAWS):
    """The whole report. A failed check keeps only the inputs and the checks."""
    del d10.READ_DATES[:]
    try:
        with guarded_loaders():
            return _analyse(run, raw_dir, path, preview, EXPECTED if expected is None else expected, draws)
    except d10.ReadGuardError as e:
        return {"inputs": [], "rawDir": str(raw_dir), "preview": preview, "ok": False,
                "checks": [("development read guard", "FAIL", str(e))]}


def _analyse(run, raw_dir, path, preview, expected, draws):
    check = d12._check
    dev = dev_run(run)
    slip = run["strategy"]["settings"]["slippage"]
    report = {"inputs": [("control", d12.run_name(run), path, len(dev["details"]["trades"]),
                          len(dev["details"]["trace"]))], "rawDir": str(raw_dir), "preview": preview, "checks": []}
    checks = report["checks"]
    entries, problems = v3_entries(dev)
    checks.append(check("v3 entries reconciled one to one (date, time, side, strikes)", problems,
                        f"{len(entries)} OPEN rows matched to trades"))
    got = expected_values(dev, entries)
    checks.append(check("entry-time counts", [f"{k}: {got.get(k)} != expected {v}" for k, v in expected.items()
                                              if got.get(k) != v], f"{got}"))
    rows = _rows_by_date(dev)
    days = eligible_days(dev)
    entry_by_day = {e["date"]: e for e in entries}

    # preview values: entry conditions and candle validity only
    a_sample = [e for e in entries if tradable(e["row"], "CALL", slip) and tradable(e["row"], "PUT", slip)]
    locks = locked_b_steps(dev, raw_dir, entries, slip)
    c_inc = c_inclusion(dev, raw_dir, entries, slip)
    first_step = sum(1 for e in entries if (_first_eligible(rows[e["date"]]) or {}).get("time") == e["time"])
    earliest_locked = sum(1 for e in entries if locks[e["date"]]["steps"][:1] == [e["time"]])
    report["previewCounts"] = {
        "counts": got, "aSample": len(a_sample), "aUntradable": len(entries) - len(a_sample),
        "firstEligibleCoincide": first_step, "earliestLockedCoincide": earliest_locked,
        "bStatus": _tally(v["status"] for v in locks.values()),
        "bUntradableSteps": sum(1 for e in entries for r in rows[e["date"]]
                                if data_eligible(r) and r["time"] <= B_LAST and not tradable(r, e["side"], slip)),
        "bLockedSizes": [len(v["steps"]) for v in locks.values() if v["status"] == "included"],
        "cStatus": _tally((v["group"], v["status"]) for v in c_inc.values()),
        "vwapAtC": _tally("none" if v["side"] is None else v["side"] for v in c_inc.values()),
        "dStatus": {"eligible days": len(days), "v3 traded": len(entries), "v3 not traded": len(days) - len(entries)},
    }
    if not preview and all(c[1] == "PASS" for c in checks):
        checks.append(check("port parity: horizon (development trades)", d10.parity_problems(dev, raw_dir),
                            f"{len(dev['details']['trades'])} trades"))
        checks.append(check("port parity: measures (development trades)", d12.parity_problems(dev, raw_dir),
                            f"{len(dev['details']['trades'])} trades"))
    if all(c[1] == "PASS" for c in checks) and not preview:
        report["results"], mismatch = _results(dev, raw_dir, entries, a_sample, locks, c_inc, rows, days, slip, draws)
        checks.append(check("observable sets agree across compared rules", mismatch, "agree"))
    read = sorted(set(d10.READ_DATES))
    checks.append(check("raw files read", [x for x in read if x > DEV_LAST],
                        f"{len(read)} dates read, none after {DEV_LAST}"))
    report["ok"] = all(c[1] == "PASS" for c in checks)
    if not report["ok"]:
        report.pop("previewCounts", None)
        report.pop("results", None)
    return report


def _tally(values):
    out = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: str(kv[0])))


def _results(dev, raw_dir, entries, a_sample, locks, c_inc, rows, days, slip, draws):
    rng = random.Random(SEED)  # used in this order: A, B, C
    cache, mismatch = {}, []

    def candles(day):
        c = d10._day_candles(cache, raw_dir, day)
        if isinstance(c, Exception):
            raise OSError(f"{day}: raw candles not readable ({c})")
        return c

    # A. direction
    pairs, a_units = [], []
    a2 = {"n": 0, "mV3": 0, "mVwap": 0, "better": 0, "equal": 0, "worse": 0, "discordant": 0}
    a3 = {"better": 0, "equal": 0, "worse": 0, "mOpp": 0}
    for e in a_sample:
        cs = candles(e["date"])
        u_v3, u_o = unit_at(e["row"], e["side"], cs), unit_at(e["row"], _other(e["side"]), cs)
        if observable(u_v3) != observable(u_o):
            mismatch.append(f"A {e['date']}: the two sides' observable sets differ")
            continue
        mv, mo = m_of(u_v3), m_of(u_o)
        if mv is None:
            continue
        pairs.append((mv, mo))
        a_units.append((u_v3, u_o))
        a3["mOpp"] += mo
        a3["better" if mv < mo else "equal" if mv == mo else "worse"] += 1
        vs = vwap_side(e["row"])
        if vs is not None:
            mvw = mv if vs == e["side"] else mo
            a2["n"] += 1
            a2["mV3"] += mv
            a2["mVwap"] += mvw
            if vs != e["side"]:
                a2["discordant"] += 1
                a2["better" if mv < mvw else "equal" if mv == mvw else "worse"] += 1
    m_v3, null_a, p_a = a_core(pairs, random_picks(len(pairs), draws, rng))
    res_a = {"n": len(pairs), "mV3": m_v3, "nullMedian": statistics.median(null_a) if null_a else None,
             "p": p_a if pairs else None, "class": classify(p_a if pairs else None, len(pairs), MIN_A),
             "a2": a2, "a3": a3}

    # B. timing
    b_days, b2 = [], {"differ": 0, "v3Near": 0, "earlyNear": 0, "v3D60": [], "earlyD60": []}
    for e in entries:
        lock = locks[e["date"]]
        if lock["status"] != "included":
            continue
        cs = candles(e["date"])
        by_time = {r["time"]: r for r in rows[e["date"]]}
        obs = {t: observation60(by_time[t], e["side"], cs) for t in lock["steps"]}
        if any(o is None for o in obs.values()):
            mismatch.append(f"B {e['date']}: a locked step lost its 60-minute observation")
            continue
        options = [int(obs[t]["near"]) for t in lock["steps"]]
        b_days.append({"v3": int(obs[e["time"]]["near"]), "options": options})
        early = lock["steps"][0]
        if early != e["time"]:
            b2["differ"] += 1
            b2["v3Near"] += int(obs[e["time"]]["near"])
            b2["earlyNear"] += int(obs[early]["near"])
            b2["v3D60"].append(obs[e["time"]]["d60"])
            b2["earlyD60"].append(obs[early]["d60"])
    count_b, null_b, p_b = b_core(b_days, b_draws(b_days, draws, rng))
    res_b = {"days": len(b_days), "nearV3": count_b, "nullMedian": statistics.median(null_b) if null_b else None,
             "p": p_b if b_days else None, "class": classify(p_b if b_days else None, len(b_days), MIN_B),
             "b2": {"differ": b2["differ"], "v3Near": b2["v3Near"], "earlyNear": b2["earlyNear"],
                    "v3D60Mean": statistics.fmean(b2["v3D60"]) if b2["v3D60"] else None,
                    "earlyD60Mean": statistics.fmean(b2["earlyD60"]) if b2["earlyD60"] else None}}

    # C. no-trade (VWAP side at 10:30)
    groups, c_units = {"traded": [], "skipped": []}, []
    for day, v in c_inc.items():
        if v["status"] != "included":
            continue
        r = next(x for x in rows[day] if x["time"] == C_TIME)
        u = unit_at(r, v["side"], candles(day))
        mv = m_of(u)
        if mv is None:
            mismatch.append(f"C {day}: predicted observable, outcome not observable")
            continue
        groups[v["group"]].append(mv)
        c_units.append(u)
    enough = len(groups["traded"]) >= MIN_C_TRADED and len(groups["skipped"]) >= MIN_C_SKIPPED
    if enough:
        stat, null_c, p_c = c_core(groups["traded"], groups["skipped"],
                                   c_permutations(len(groups["traded"]), len(groups["skipped"]), draws, rng))
    else:
        stat, p_c = None, None
    res_c = {"traded": len(groups["traded"]), "skipped": len(groups["skipped"]),
             "mTraded": statistics.fmean(groups["traded"]) if groups["traded"] else None,
             "mSkipped": statistics.fmean(groups["skipped"]) if groups["skipped"] else None,
             "stat": stat, "p": p_c,
             "class": classify(p_c, len(groups["traded"]), MIN_C_TRADED) if enough else "INSUFFICIENT"}
    # C2 descriptive: VWAP side at each day's first data-eligible step
    c2 = {"traded": [], "skipped": []}
    traded_days = {e["date"] for e in entries}
    for day in days:
        r = _first_eligible(rows[day])
        s = vwap_side(r) if r else None
        if r is None or s is None or not tradable(r, s, slip):
            continue
        mv = m_of(unit_at(r, s, candles(day)))
        if mv is not None:
            c2["traded" if day in traded_days else "skipped"].append(mv)
    res_c["c2"] = {g: (len(v), statistics.fmean(v) if v else None) for g, v in c2.items()}

    # D. benchmark strategies (descriptive)
    d_rows = []
    v3_units = [unit_at(e["row"], e["side"], candles(e["date"])) for e in entries]
    d_rows.append(d_row("v3", f"v3's {len(entries)} entries", v3_units,
                        {"traded": len(entries), "not traded": len(days) - len(entries)}))
    rand_units = [u for pair in a_units for u in pair]  # both sides: the random expectation is their average
    d_rows.append(d_row("random direction at v3's entries (expected)",
                        f"A sample: {len(a_units)} entries with both sides tradable and M observable; each side "
                        "weighted 1/2 (rate denominators count both sides)", rand_units, {"traded": len(a_units)}))
    d_rows[-1]["trades"] = len(a_units)
    vw_units, vw_status = [], {"traded": 0, "no VWAP side": 0, "VWAP side untradable": 0}
    for e in entries:
        s = vwap_side(e["row"])
        if s is None:
            vw_status["no VWAP side"] += 1
        elif not tradable(e["row"], s, slip):
            vw_status["VWAP side untradable"] += 1
        else:
            vw_status["traded"] += 1
            vw_units.append(unit_at(e["row"], s, candles(e["date"])))
    d_rows.append(d_row("VWAP side at v3's entries", f"v3's entries with a tradable VWAP side: {len(vw_units)}",
                        vw_units, vw_status))
    for name, pick in (("VWAP side at the first data-eligible step, every day", _first_eligible),
                       ("VWAP side at 10:30, every day",
                        lambda rs: next((x for x in rs if x["time"] == C_TIME and data_eligible(x)), None))):
        units, status = [], {"traded": 0, "no step": 0, "no VWAP side": 0, "VWAP side untradable": 0}
        for day in days:
            r = pick(rows[day])
            s = vwap_side(r) if r else None
            if r is None:
                status["no step"] += 1
            elif s is None:
                status["no VWAP side"] += 1
            elif not tradable(r, s, slip):
                status["VWAP side untradable"] += 1
            else:
                status["traded"] += 1
                units.append(unit_at(r, s, candles(day)))
        d_rows.append(d_row(name, f"{len(days)} data-eligible days", units, status))
    return {"a": res_a, "b": res_b, "c": res_c, "d": d_rows}, mismatch


# ---------------------------------------------------------------- render and CLI

_table = d10._table


def _f(x, digits=3):
    if x is None:
        return "-"
    if isinstance(x, Fraction):
        return f"{x.numerator}/{x.denominator} ({float(x):.4f})"
    return f"{x:.{digits}f}" if isinstance(x, float) else str(x)


def _rate(pair):
    k, n = pair
    return f"{k}/{n}" + (f" ({k / n:.1%})" if n else "")


def render(report):
    out = ["# M001 strategy edge validation", "", "## Inputs", ""]
    out += _table(["Run", "Run ID", "File", "Dev trades", "Dev trace rows"], [list(r) for r in report["inputs"]])
    out += [f"Raw files: {report['rawDir']}; mode: {'preview' if report['preview'] else 'full'}; development "
            f"dates only ({DEV_FIRST}..{DEV_LAST})", "", "## Checks", ""]
    out += _table(["Check", "Result", "Detail"], [list(c) for c in report["checks"]])
    out += [f"Checks: {'PASS' if report['ok'] else 'FAIL'}", ""]
    if not report["ok"]:
        out.append("A check failed: no tables are produced.")
        return "\n".join(out) + "\n"
    p = report["previewCounts"]
    out += ["## Preview (entry conditions and candle validity only)", "",
            f"- Data-eligible: {p['counts']['eligibleDays']} days, {p['counts']['eligibleSteps']} steps; v3 entries "
            f"{p['counts']['entries']}.",
            f"- VWAP side at v3's entries: same {p['counts']['vwapAgree']}, different {p['counts']['vwapDiffer']}, "
            f"none {p['counts']['vwapNone']}.",
            f"- A sample (both sides tradable): {p['aSample']}; excluded for an untradable side: {p['aUntradable']}.",
            f"- v3 entries at the first data-eligible step: {p['firstEligibleCoincide']}; at the earliest locked "
            f"step: {p['earliestLockedCoincide']}.",
            f"- B steps excluded because v3's side is untradable: {p['bUntradableSteps']}.",
            f"- B day status: {p['bStatus']}; locked set sizes of included days: min "
            f"{min(p['bLockedSizes'], default='-')}, median "
            f"{statistics.median(p['bLockedSizes']) if p['bLockedSizes'] else '-'}, max "
            f"{max(p['bLockedSizes'], default='-')}.",
            f"- C day status (group, status): {p['cStatus']}; VWAP side at 10:30: {p['vwapAtC']}.",
            f"- D day status: {p['dStatus']}.", ""]
    if "results" not in report:
        out.append("Preview: no outcome is computed.")
        return "\n".join(out) + "\n"
    r = report["results"]
    a, b, c = r["a"], r["b"], r["c"]
    out += ["## A. Direction (v3's entry steps; both sides tradable; M = breach + near-60)", ""]
    out += _table(["Entries", "M (v3)", "random null median", "p", "Result"],
                  [[a["n"], a["mV3"], _f(a["nullMedian"], 1), _f(a["p"]), RESULT_TEXT[a["class"]]]])
    a2, a3 = a["a2"], a["a3"]
    out += ["A2 (descriptive, v3 vs the VWAP side on entries with a VWAP side):", ""]
    out += _table(["Entries", "M v3", "M VWAP", "discordant", "v3 better / equal / worse"],
                  [[a2["n"], a2["mV3"], a2["mVwap"], a2["discordant"], f"{a2['better']} / {a2['equal']} / "
                                                                         f"{a2['worse']}"]])
    out += ["A3 (descriptive, v3 vs the opposite side):", ""]
    out += _table(["M v3", "M opposite", "v3 better / equal / worse"],
                  [[a["mV3"], a3["mOpp"], f"{a3['better']} / {a3['equal']} / {a3['worse']}"]])
    out += ["## B. Timing (v3's side; exact 60-minute observation; near = d60 <= 1.0 EM60)", ""]
    out += _table(["Days", "near events (v3)", "random null median", "p", "Result"],
                  [[b["days"], b["nearV3"], _f(b["nullMedian"], 1), _f(b["p"]), RESULT_TEXT[b["class"]]]])
    b2 = b["b2"]
    out += ["B2 (descriptive, v3 vs the earliest locked step, on days where they differ):", ""]
    out += _table(["Days", "near v3", "near earliest", "mean d60 v3", "mean d60 earliest"],
                  [[b2["differ"], b2["v3Near"], b2["earlyNear"], _f(b2["v3D60Mean"]), _f(b2["earlyD60Mean"])]])
    out += ["## C. No-trade (VWAP side at 10:30 on every included day)", ""]
    out += _table(["Traded days", "Skipped days", "mean M traded", "mean M skipped", "skipped - traded", "p",
                   "Result"],
                  [[c["traded"], c["skipped"], _f(c["mTraded"]), _f(c["mSkipped"]), _f(c["stat"]), _f(c["p"]),
                    RESULT_TEXT[c["class"]]]])
    out += ["C2 (descriptive, VWAP side at each day's first data-eligible step):", ""]
    out += _table(["Group", "days", "mean M"], [[g, n, _f(mv)] for g, (n, mv) in c["c2"].items()])
    out += ["## D. Benchmark strategies (descriptive)", ""]
    out += _table(["Strategy", "Sample", "Day status", "Trades", "M per trade (n)", "breach", "near-60",
                   "ITM at close"],
                  [[d["name"], d["sample"], d["statuses"], d["trades"],
                    f"{d['mSum'] / d['mN']:.3f} ({d['mN']})" if d["mN"] else "-", _rate(d["breach"]),
                    _rate(d["near60"]), _rate(d["itm"])] for d in r["d"]])
    return "\n".join(out) + "\n"


def main(argv):
    parser = argparse.ArgumentParser(prog="m001-strategy-edge.py", description=__doc__.split("\n")[0])
    parser.add_argument("--control", required=True)
    parser.add_argument("--raw-dir", required=True)
    parser.add_argument("--preview", action="store_true", help="entry conditions and candle validity only")
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 2
    try:
        if not Path(args.raw_dir).is_dir():
            raise ValueError(f"--raw-dir is not a directory: {args.raw_dir}")
        with open(args.control, encoding="utf-8") as f:
            run = json.load(f)
        report = analyse(run, args.raw_dir, args.control, preview=args.preview)
        text = render(report)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
