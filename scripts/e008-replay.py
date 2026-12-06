"""E008 outcome-free layer: frozen entry replay with the ADD contribution overridden, binding count, reach and the
properties of the randomized directions.

Design: strategies/odte-spx-credit-spread/experiments/E008-add-information-value.md (revision 1, sections 6 and 7).

Input: one pinned run with trace on (the base cell). The trace is first reduced to an allowlisted view. It keeps
scores, the two ADD rule results, the quality verdict, the real ADD code and each side's strikes with one boolean
(model price above the slippage). It has no prices, no market facts and no exit or P&L field. Everything after
that reads only the view. Trade records are reduced to their identity (date, entry time, side, strikes).

ADD codes per window step: C (add < 0, the CALL point), P (add > 0, the PUT point), 0 (zero, or no point), - (ADD not
valid: the entry gate holds). Entry identities are (HH:MM:SS, side, short strike, long strike); a day without an entry
is None.
"""

import hashlib
import importlib.util
import itertools
import math
from collections import Counter
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rnd = _load("e008_randomization", "e008-randomization.py")

CALL_RULE, PUT_RULE = rnd.CALL_RULE, rnd.PUT_RULE
STEPS = rnd.STEPS
HMS = tuple(t + ":00" for t in STEPS)
CODES = "CP0"
QUALITY_KEYS = ("spx", "vix", "walls")
SCORE_ACTIONS = ("SCORE_CALL", "SCORE_PUT", "SCORE_BOTH")
EXPECTED_SETTINGS = {"entryStart": "10:00", "entryEnd": "15:00", "stepMinutes": 5, "maxEntriesPerDay": 1,
                     "scoreThreshold": 5, "enforceMinCredit": False}
ADD_RULES = {CALL_RULE: ("SCORE_CALL", "<"), PUT_RULE: ("SCORE_PUT", ">")}
RULE_RESULTS = {"C": ("TRUE", "FALSE"), "P": ("FALSE", "TRUE"), "0": ("FALSE", "FALSE"), "-": ("UNKNOWN", "UNKNOWN")}
ALIGN_RULES = {"vwap": ("call-below-vwap", "put-above-vwap"), "exhaustion": ("call-up-exhaustion", "put-down-exhaustion"),
               "vix": ("call-vix-rising", "put-vix-falling")}
PERIODS = ("development", "reference")
HOURS = ("10", "11", "12", "13", "14")      # 14 holds 14:00-15:00
COARSE = {"UNCHANGED": "UNCHANGED", "ADDED": "ADDED", "REMOVED": "REMOVED", "EARLIER_SAME_SIDE": "EARLIER",
          "LATER_SAME_SIDE": "LATER", "SAME_TIME_SAME_SIDE": "SAME_SIDE_REPLACEMENT",
          "EARLIER_OPPOSITE_SIDE": "OPPOSITE_SIDE_REPLACEMENT", "LATER_OPPOSITE_SIDE": "OPPOSITE_SIDE_REPLACEMENT",
          "SAME_TIME_OPPOSITE_SIDE": "OPPOSITE_SIDE_REPLACEMENT"}
COARSE_KEYS = {"UNCHANGED": "unchanged", "ADDED": "added", "REMOVED": "removed", "EARLIER": "earlier", "LATER": "later",
               "SAME_SIDE_REPLACEMENT": "sameSideReplacement", "OPPOSITE_SIDE_REPLACEMENT": "oppositeSideReplacement"}
BAND = (Fraction(95, 100), Fraction(105, 100))   # the descriptive +-5 % trade-count band (E8-Q11)


class Stop(Exception):
    """A provenance, integrity or mechanism problem: the analysis does not continue."""


def hms(t):
    return t if t.count(":") == 2 else t + ":00"


def hour_of(i):
    h = STEPS[i][:2]
    return "14" if h == "15" else h


# --- mechanism and view ------------------------------------------------------------------------------------------

def mechanism_problems(strategy):
    """The replay reproduces v3's entry procedure only for v3's mechanism; anything else is listed."""
    s = strategy.get("settings") or {}
    out = [f"settings.{k} must be {v!r}" for k, v in EXPECTED_SETTINGS.items() if s.get(k) != v]
    if s.get("entryConfirmationSteps", 1) != 1:
        out.append("settings.entryConfirmationSteps must be 1")
    points = s.get("points") or {}
    rules = {r.get("name"): r for r in strategy.get("rules") or []}
    for name, (action, op) in ADD_RULES.items():
        r = rules.get(name)
        if r is None:
            out.append(f"rule {name} missing")
            continue
        if r.get("action") != action or r.get("rule") != "Compare" \
                or r.get("params") != {"field": "add", "operator": op, "value": 0}:
            out.append(f"rule {name} must be Compare add {op} 0 with {action}")
        if r.get("onUnknown", "NO_MATCH") != "NO_MATCH":
            out.append(f"rule {name} must have onUnknown NO_MATCH")
        if points.get(name) != 1:
            out.append(f"points.{name} must be 1")
    for name, r in rules.items():
        if r.get("action") not in SCORE_ACTIONS:
            out.append(f"rule {name}: action {r.get('action')} is not a score action")
        if name not in ADD_RULES and (r.get("params") or {}).get("field") == "add":
            out.append(f"rule {name} reads add")
    return out


def _code_of(row):
    q = (row.get("quality") or {}).get("add") or {}
    if q.get("status") != "VALID":
        return "-"
    v = (row.get("facts") or {}).get("add")
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise Stop(f"{row.get('date')} {row.get('time')}: VALID ADD without a finite value")
    return "C" if v < 0 else "P" if v > 0 else "0"


def _candidate(row, side, slippage):
    c = (row.get("candidates") or {}).get(side.lower())
    if not c:
        return [None, None, False]
    price = c.get("price")
    return [c.get("shortStrike"), c.get("longStrike"), price is not None and price - slippage > 0]


def valid_days(run):
    errors = {e.get("date") for e in (run.get("details") or {}).get("dataErrors") or []}
    return sorted(set(run.get("dataDates") or []) - errors)


def outcome_free_view(run):
    """The allowlisted view of a pinned trace run (see the module docstring)."""
    if run.get("status") != "COMPLETED":
        raise Stop(f"run status {run.get('status')}")
    strategy = run.get("strategy") or {}
    problems = mechanism_problems(strategy)
    if problems:
        raise Stop("; ".join(problems))
    s = strategy["settings"]
    slippage = s.get("slippage")
    details = run.get("details") or {}
    days = valid_days(run)
    wanted = set(days)
    by_date = {}
    for r in details.get("trace") or []:
        if r.get("date") in wanted and HMS[0] <= hms(r["time"]) <= HMS[-1]:
            by_date.setdefault(r["date"], []).append(r)
    rows = {}
    for d in days:
        trace = sorted(by_date.get(d, []), key=lambda r: hms(r["time"]))
        if tuple(hms(r["time"]) for r in trace) != HMS:
            raise Stop(f"{d}: the trace does not hold exactly the {len(HMS)} window steps")
        out = []
        for r in trace:
            code = _code_of(r)
            rr = r.get("ruleResults") or {}
            pair = (rr.get(CALL_RULE), rr.get(PUT_RULE))
            if pair != RULE_RESULTS[code]:
                raise Stop(f"{d} {r['time']}: ADD code {code} but rule results {pair}")
            q = all(((r.get("quality") or {}).get(k) or {}).get("status") == "VALID" for k in QUALITY_KEYS)
            out.append({"time": hms(r["time"]), "c": r["callScore"], "p": r["putScore"],
                        "rr": {"call": pair[0], "put": pair[1]}, "q": q, "add": code,
                        "cand": {side: _candidate(r, side, slippage) for side in ("CALL", "PUT")}})
        rows[d] = out
    trades = sorted(({"date": t["date"], "entryTime": hms(t["entryTime"]), "side": t["side"],
                      "shortStrike": t["shortStrike"], "longStrike": t["longStrike"]}
                     for t in details.get("trades") or []), key=lambda t: (t["date"], t["entryTime"]))
    seen = Counter(t["date"] for t in trades)
    if any(n > 1 for n in seen.values()) or not set(seen) <= wanted:
        raise Stop("trades: more than one per day, or on a day that is not valid")
    return {"format": "e008-view/1", "validDays": days, "rows": rows, "trades": trades,
            "params": {"threshold": s["scoreThreshold"], "callPoints": s["points"][CALL_RULE],
                       "putPoints": s["points"][PUT_RULE]}}


def alignment_rows(run, days):
    """Date -> per window step the results of the rules used for the alignment diagnostics (rule results only)."""
    names = [n for pair in ALIGN_RULES.values() for n in pair]
    wanted = set(days)
    out = {d: [None] * len(HMS) for d in days}
    for r in (run.get("details") or {}).get("trace") or []:
        t = hms(r["time"])
        if r.get("date") in wanted and t in HMS:
            out[r["date"]][HMS.index(t)] = {n: (r.get("ruleResults") or {}).get(n) for n in names}
    return out


# --- decisions -----------------------------------------------------------------------------------------------------

def real_code(row):
    return row["add"]


def real_codes(view):
    return {d: "".join(r["add"] for r in view["rows"][d]) for d in view["validDays"]}


def base_scores(row, view):
    """The recorded scores without the real ADD point."""
    p = view["params"]
    return (row["c"] - (p["callPoints"] if row["rr"]["call"] == "TRUE" else 0),
            row["p"] - (p["putPoints"] if row["rr"]["put"] == "TRUE" else 0))


def scores_with(row, view, code):
    c, p = base_scores(row, view)
    prm = view["params"]
    return c + (prm["callPoints"] if code == "C" else 0), p + (prm["putPoints"] if code == "P" else 0)


def decide(row, c, p, view, gate=True):
    """v3's entry decision at a step for scores (c, p): quality and ADD gate, threshold, no tie, then the chosen
    side's candidate priced above the slippage (no fallback to the other side)."""
    if not row["q"] or gate and row["add"] == "-":
        return None
    thr = view["params"]["threshold"]
    call_ok, put_ok = c >= thr, p >= thr
    if not call_ok and not put_ok or call_ok and put_ok and c == p:
        return None
    side = "CALL" if call_ok and (not put_ok or c > p) else "PUT"
    short, long_, ok = row["cand"][side]
    return (row["time"], side, short, long_) if ok else None


def step_outcomes(view):
    """Date -> per step {code: entry or None} for the codes C, P, 0 and - (gated)."""
    out = {}
    for d in view["validDays"]:
        out[d] = [{"-": None, **{k: None if r["add"] == "-" else decide(r, *scores_with(r, view, k), view)
                                 for k in CODES}} for r in view["rows"][d]]
    return out


def applied_codes(view, arm, entry, real):
    """Date -> the 61 applied codes of arm A (real), B (none), C (entry calls) or D (entry donors' real codes)."""
    out = {}
    for d in view["validDays"]:
        r = real[d]
        if arm == "A":
            a = r
        elif arm == "B":
            a = "".join("-" if x == "-" else "0" for x in r)
        elif arm == "C":
            calls = (entry.get("calls") or {}).get(d)
            if calls is None or len(calls) != len(r):
                raise Stop(f"arm C: no draws for {d}")
            a = "".join(rnd.applied_c(x, y) for x, y in zip(r, calls))
        elif arm == "D":
            donor = (entry.get("donors") or {}).get(d)
            if donor is None or donor == d or donor not in real:
                raise Stop(f"arm D: no valid donor for {d}")
            a = "".join(rnd.applied_d(x, y) for x, y in zip(r, real[donor]))
        else:
            raise Stop(f"unknown arm {arm}")
        out[d] = a
    return out


def replay(view, applied, outcomes=None):
    """Date -> the first eligible entry under the applied codes, or None."""
    outcomes = outcomes or step_outcomes(view)
    out = {}
    for d in view["validDays"]:
        out[d] = next((e for e in (outcomes[d][i][k] for i, k in enumerate(applied[d])) if e is not None), None)
    return out


def digest(real, applied):
    """The engine's AddOverrideLog digest for these codes (parity check P7)."""
    return rnd.log_digest({d: (real[d], applied[d]) for d in applied})


def v3_entries(view):
    out = {d: None for d in view["validDays"]}
    for t in view["trades"]:
        out[t["date"]] = (t["entryTime"], t["side"], t["shortStrike"], t["longStrike"])
    return out


def check_v3(view, outcomes, real):
    """v3's recorded trades must equal the replay of arm A; otherwise the replay is not frozen-faithful."""
    v3 = v3_entries(view)
    a = replay(view, applied_codes(view, "A", None, real), outcomes)
    bad = [d for d in view["validDays"] if a[d] != v3[d]]
    if bad:
        raise Stop(f"replay of v3 differs from its trades on {len(bad)} days, first {bad[0]}")
    return v3


def day_category(a, b):
    """How entry b (a seed's) differs from entry a (v3's) on one day."""
    if a == b:
        return "UNCHANGED"
    if a is None:
        return "ADDED"
    if b is None:
        return "REMOVED"
    when = "EARLIER" if b[0] < a[0] else "LATER" if b[0] > a[0] else "SAME_TIME"
    return f"{when}_{'SAME_SIDE' if a[1] == b[1] else 'OPPOSITE_SIDE'}"


def day_categories(v3, seed):
    return {d: day_category(v3.get(d), seed.get(d)) for d in sorted(set(v3) | set(seed))}


def _period_map(view, periods):
    where = {d: p for p in PERIODS for d in periods.get(p, [])}
    missing = [d for d in view["validDays"] if d not in where]
    if missing:
        raise Stop(f"{len(missing)} valid days are in no period, first {missing[0]}")
    return where


# --- binding count (design 6.1) ------------------------------------------------------------------------------------

BINDING_FIELDS = ("trades", "triggered", "otherSideAddTrue", "addZero", "addUnknown", "scoreAtThreshold", "selfBelow",
                  "tie", "flip", "decisionBinding", "armBUnchanged")


def binding_count(view, periods):
    outcomes, real = step_outcomes(view), real_codes(view)
    where = _period_map(view, periods)
    v3 = check_v3(view, outcomes, real)
    arm_b = replay(view, applied_codes(view, "B", None, real), outcomes)
    thr = view["params"]["threshold"]
    trades = []
    for d in view["validDays"]:
        e = v3[d]
        if e is None:
            continue
        i = HMS.index(e[0])
        row = view["rows"][d][i]
        call = e[1] == "CALL"
        own, other = (row["c"], row["p"]) if call else (row["p"], row["c"])
        own_rr, other_rr = (row["rr"]["call"], row["rr"]["put"]) if call else (row["rr"]["put"], row["rr"]["call"])
        bc, bp = base_scores(row, view)
        without = decide(row, bc, bp, view)
        if without == e:
            cat = "NOT_BINDING"
        elif without is None:
            cat = "SELF_BELOW" if (bc if call else bp) < thr else "TIE"
        else:
            cat = "FLIP"
        trades.append({"date": d, "period": where[d], "side": e[1], "entryTime": e[0], "hour": hour_of(i),
                       "firstStep": i == 0, "ownScore": own, "otherScore": other, "triggered": own_rr == "TRUE",
                       "otherSideAddTrue": other_rr == "TRUE", "addZero": row["add"] == "0",
                       "addUnknown": row["add"] == "-", "scoreAtThreshold": own == thr, "category": cat,
                       "decisionBinding": cat != "NOT_BINDING", "armB": COARSE[day_category(e, arm_b[d])],
                       "armBUnchanged": arm_b[d] == e})

    def tally(ts):
        return {"trades": len(ts), "triggered": sum(t["triggered"] for t in ts),
                "otherSideAddTrue": sum(t["otherSideAddTrue"] for t in ts), "addZero": sum(t["addZero"] for t in ts),
                "addUnknown": sum(t["addUnknown"] for t in ts),
                "scoreAtThreshold": sum(t["scoreAtThreshold"] for t in ts),
                "selfBelow": sum(t["category"] == "SELF_BELOW" for t in ts),
                "tie": sum(t["category"] == "TIE" for t in ts), "flip": sum(t["category"] == "FLIP" for t in ts),
                "decisionBinding": sum(t["decisionBinding"] for t in ts),
                "armBUnchanged": sum(t["armBUnchanged"] for t in ts)}

    counts = {}
    for p in PERIODS + ("combined",):
        ts = [t for t in trades if p == "combined" or t["period"] == p]
        counts[p] = {"all": tally(ts), "CALL": tally([t for t in ts if t["side"] == "CALL"]),
                     "PUT": tally([t for t in ts if t["side"] == "PUT"]),
                     "byHour": {h: tally([t for t in ts if t["hour"] == h]) for h in HOURS},
                     "firstStep": tally([t for t in ts if t["firstStep"]])}
    arm_b_days = Counter(COARSE[day_category(v3[d], arm_b[d])] for d in view["validDays"])
    return {"trades": trades, "counts": counts,
            "armBDays": {COARSE_KEYS[k]: arm_b_days.get(k, 0) for k in COARSE_KEYS}}


# --- reach (design 6.2) --------------------------------------------------------------------------------------------

def reach_c(view, real, outcomes=None):
    """Date -> the exact set of first entries arm C can produce (per-step draws are independent)."""
    outcomes = outcomes or step_outcomes(view)
    out = {}
    for d in view["validDays"]:
        found, still_open = set(), True
        for i, r in enumerate(real[d]):
            res = [outcomes[d][i][k] for k in ((r,) if r in "0-" else ("C", "P"))]
            found.update(e for e in res if e is not None)
            if all(e is not None for e in res):
                still_open = False
                break
        if still_open:
            found.add(None)
        out[d] = found
    return out


def reach_d(view, real, periods, outcomes=None):
    """Date -> the exact set of first entries arm D can produce: the union over every other day of its period."""
    outcomes = outcomes or step_outcomes(view)
    out = {}
    valid = set(view["validDays"])
    for p in PERIODS:
        days = [d for d in periods.get(p, []) if d in valid]
        for target in days:
            found = set()
            for donor in days:
                if donor == target:
                    continue
                codes = "".join(rnd.applied_d(x, y) for x, y in zip(real[target], real[donor]))
                found.add(next((e for e in (outcomes[target][i][k] for i, k in enumerate(codes)) if e is not None),
                               None))
            out[target] = found
    return out


def _possible(v3, sets, days):
    keys = ("possibleAdded", "possibleRemoved", "possibleEarlier", "possibleLater", "possibleOppositeSide", "fixed",
            "changeable")
    out = dict.fromkeys(keys, 0)
    for d in days:
        a, s = v3[d], sets[d]
        entries = [e for e in s if e is not None]
        out["possibleAdded"] += a is None and bool(entries)
        out["possibleRemoved"] += a is not None and None in s
        out["possibleEarlier"] += a is not None and any(e[0] < a[0] for e in entries)
        out["possibleLater"] += a is not None and any(e[0] > a[0] for e in entries)
        out["possibleOppositeSide"] += a is not None and any(e[1] != a[1] for e in entries)
        out["fixed"] += s == {a}
        out["changeable"] += s != {a}
    return out


def reach(view, periods):
    outcomes, real = step_outcomes(view), real_codes(view)
    where = _period_map(view, periods)
    v3 = check_v3(view, outcomes, real)
    arm_b = replay(view, applied_codes(view, "B", None, real), outcomes)
    sets = {"C": reach_c(view, real, outcomes), "D": reach_d(view, real, periods, outcomes)}
    grid, pivotal_days = set(), set()
    pivotal = pivotal_open = blocked = invalid = zero = 0
    for d in view["validDays"]:
        still_open = True
        for i, row in enumerate(view["rows"][d]):
            if row["add"] == "-":
                invalid += 1
                if any(decide(row, *scores_with(row, view, k), view, gate=False) for k in CODES):
                    blocked += 1
                continue
            zero += row["add"] == "0"
            res = [outcomes[d][i][k] for k in CODES]
            grid.update((d,) + e for e in res if e is not None)
            if len(set(res)) > 1:
                pivotal += 1
                pivotal_days.add(d)
                pivotal_open += still_open
            if all(e is not None for e in res):
                still_open = False
    union = {(d,) + e for s in sets.values() for d, v in s.items() for e in v if e is not None}
    union |= {(d,) + e for m in (v3, arm_b) for d, e in m.items() if e is not None}
    by_arm = {"A": sum(e is not None for e in v3.values()), "B": sum(e is not None for e in arm_b.values()),
              **{k: len({(d,) + e for d, v in s.items() for e in v if e is not None}) for k, s in sets.items()}}
    days = {}
    b_counts = Counter(COARSE[day_category(v3[d], arm_b[d])] for d in view["validDays"])
    days["B"] = {COARSE_KEYS[k]: b_counts.get(k, 0) for k in COARSE_KEYS}
    days["B"]["byPeriod"] = {p: {COARSE_KEYS[k]: sum(COARSE[day_category(v3[d], arm_b[d])] == k
                                                     for d in view["validDays"] if where[d] == p)
                                 for k in COARSE_KEYS} for p in PERIODS}
    for arm, s in sets.items():
        days[arm] = _possible(v3, s, view["validDays"])
        days[arm]["byPeriod"] = {p: _possible(v3, s, [d for d in view["validDays"] if where[d] == p])
                                 for p in PERIODS}
    n = len(view["validDays"])
    return {
        "theoreticalBound": {"value": n * len(HMS) * 2,
                             "label": "days x steps x 2 sides: a grid size, not a computation or trade count"},
        "universe": {"gridSuperset": len(grid), "reachableUnion": len(union), "byArm": by_arm,
                     "label": {"gridSuperset": "conservative superset",
                               "reachableUnion": "exact: (date, identity) arms A to D can open as a first entry"}},
        "steps": {"evaluated": n * len(HMS), "addInvalid": invalid, "addZero": zero, "blockedOnlyByAdd": blocked},
        "pivotal": {"steps": pivotal, "days": len(pivotal_days), "reachableSteps": pivotal_open,
                    "label": "a step whose decision differs between ADD variants (0, CALL +1, PUT +1); reachable: "
                             "no forced entry before it under the variants (a superset of every arm)"},
        "days": days,
        "exactSets": {arm: {d: sorted(s[d], key=lambda e: (e is not None, e or ())) for d in view["validDays"]}
                      for arm, s in sets.items()},
        "grid": sorted(grid),
    }


def scenario_fill_problems(run, entries, multiplier, slippage, width):
    """Entries (date, time, side, short, long) whose scaled entry fill min(width, multiplier x model price) - slippage
    is not above 0. The engine stops a scenario run on such an entry. Only the entries are returned."""
    by_key = {}
    for r in (run.get("details") or {}).get("trace") or []:
        by_key[(r.get("date"), hms(r["time"]))] = r
    bad = []
    for date, t, side, short, long_ in sorted(set(map(tuple, entries))):
        r = by_key.get((date, t))
        c = ((r or {}).get("candidates") or {}).get(side.lower()) or {}
        price = c.get("price")
        if price is None or c.get("shortStrike") != short or c.get("longStrike") != long_ \
                or not (min(width, multiplier * price) - slippage > 0):
            bad.append((date, t, side, short, long_))
    return bad


# --- seeds and directions (design 6.3, 6.4) -------------------------------------------------------------------------

def quantile7(values, q):
    """Type 7 (linear) quantile, exact: Fraction for integer or Fraction input."""
    x = sorted(Fraction(v) for v in values)
    if not x:
        return None
    h = (len(x) - 1) * Fraction(q)
    lo = math.floor(h)
    if lo + 1 >= len(x):
        return x[-1]
    return x[lo] + (h - lo) * (x[lo + 1] - x[lo])


def dist(values):
    v = list(values)
    if not v:
        return {"n": 0}
    q1, med, q3 = (quantile7(v, Fraction(k, 4)) for k in (1, 2, 3))
    return {"n": len(v), "min": min(v), "max": max(v), "mean": float(sum(Fraction(a) for a in v) / len(v)),
            "q25": float(q1), "median": float(med), "q75": float(q3), "iqr": float(q3 - q1)}


def seed_summary(seeds, v3, periods):
    """Outcome-free summary of every seed's entry sequence; every seed keeps its full weight (no deduplication)."""
    ids = sorted(seeds)
    days = sorted(set(v3).union(*(set(s) for s in seeds.values())))
    v3seq = tuple(v3.get(d) for d in days)
    seqs = {sid: tuple(seeds[sid].get(d) for d in days) for sid in ids}
    values = [sum(e is not None for e in seqs[sid]) for sid in ids]
    n3 = sum(e is not None for e in v3seq)
    lo, hi = math.ceil(BAND[0] * n3), math.floor(BAND[1] * n3)
    below, ties = sum(v < n3 for v in values), sum(v == n3 for v in values)
    cats = {sid: Counter(COARSE[day_category(v3.get(d), seeds[sid].get(d))] for d in days) for sid in ids}
    by_period = {}
    for p in PERIODS:
        pv = [sum(seeds[sid].get(d) is not None for d in periods.get(p, [])) for sid in ids]
        np3 = sum(v3.get(d) is not None for d in periods.get(p, []))
        plo, phi = math.ceil(BAND[0] * np3), math.floor(BAND[1] * np3)
        by_period[p] = {**dist(pv), "v3": np3, "band": [plo, phi], "inBand": sum(plo <= v <= phi for v in pv)}
    return {"seeds": len(ids), "identicalToV3": sum(seqs[sid] == v3seq for sid in ids),
            "uniqueSequences": len(set(seqs.values())),
            "trades": {**dist(values), "values": values, "v3": n3, "band": [lo, hi],
                       "inBand": sum(lo <= v <= hi for v in values),
                       "v3Rank": str((below + Fraction(ties, 2)) / len(ids)) if ids else None},
            "byPeriod": by_period,
            "categories": {COARSE_KEYS[k]: dist([cats[sid].get(k, 0) for sid in ids]) for k in COARSE_KEYS},
            "changedDays": dist([sum(n for k, n in cats[sid].items() if k != "UNCHANGED") for sid in ids])}


def leaders(view):
    """Date -> per step the side the scores without ADD lead (C, P, or = when level)."""
    out = {}
    for d in view["validDays"]:
        s = []
        for r in view["rows"][d]:
            c, p = base_scores(r, view)
            s.append("C" if c > p else "P" if p > c else "=")
        out[d] = "".join(s)
    return out


def code_stats(real, applied, rr, leads=None, rules=ALIGN_RULES):
    """Frequencies, persistence, hourly profile and alignment of a set of applied codes."""
    counts = dict.fromkeys("CP0-", 0)
    hourly = {h: dict.fromkeys(CODES, 0) for h in HOURS}
    runs = {k: [] for k in CODES}
    pairs = agree = 0
    align = {name: [0, 0] for name in rules}
    lead = [0, 0]
    for d in sorted(applied):
        a = applied[d]
        for i, ch in enumerate(a):
            if ch not in counts:
                raise Stop(f"{d}: code {ch!r}")
            counts[ch] += 1
            if ch != "-":
                hourly[hour_of(i)][ch] += 1
            if i and ch != "-" and a[i - 1] != "-":
                pairs += 1
                agree += a[i - 1] == ch
            if ch in "CP":
                if rr is not None and rr.get(d) and rr[d][i]:
                    for name, (cr, pr) in rules.items():
                        x, y = rr[d][i].get(cr) == "TRUE", rr[d][i].get(pr) == "TRUE"
                        if x != y:
                            align[name][1] += 1
                            align[name][0] += (ch == "C") == x
                if leads is not None and leads[d][i] in "CP":
                    lead[1] += 1
                    lead[0] += ch == leads[d][i]
        for ch, grp in itertools.groupby(a):
            if ch in runs:
                runs[ch].append(len(list(grp)))
    valid = counts["C"] + counts["P"] + counts["0"]
    direction_runs = runs["C"] + runs["P"]
    return {"counts": counts,
            "shares": {k: counts[k] / valid if valid else None for k in CODES},
            "validShare": valid / sum(counts.values()) if counts else None,
            "lag1Agreement": agree / pairs if pairs else None,
            "runLengths": runs,
            "meanDirectionRun": sum(direction_runs) / len(direction_runs) if direction_runs else None,
            "callShareByHour": {h: (v["C"] / (v["C"] + v["P"]) if v["C"] + v["P"] else None)
                                for h, v in hourly.items()},
            "hourly": hourly,
            "alignment": {k: (h / n if n else None) for k, (h, n) in align.items()},
            "alignmentCounts": {k: {"agree": h, "n": n} for k, (h, n) in align.items()},
            "leaderAlignment": lead[0] / lead[1] if lead[1] else None,
            "leaderCounts": {"agree": lead[0], "n": lead[1]}}


def donor_stats(real, donors):
    """Arm D per seed: how the donor codes meet the target's valid steps."""
    out = dict.fromkeys(("targetValid", "targetInvalid", "donorInvalid", "donorZero", "targetZeroDonorDirection",
                         "targetDirectionDonorNone", "directionChanged"), 0)
    for d, donor in donors.items():
        for x, y in zip(real[d], real[donor]):
            if x == "-":
                out["targetInvalid"] += 1
                continue
            out["targetValid"] += 1
            out["donorInvalid"] += y == "-"
            out["donorZero"] += y == "0"
            out["targetZeroDonorDirection"] += x == "0" and y in "CP"
            out["targetDirectionDonorNone"] += x in "CP" and y not in "CP"
            out["directionChanged"] += rnd.applied_d(x, y) != x
    return out


PROPERTY_KEYS = ("lag1Agreement", "meanDirectionRun", "leaderAlignment")


def _summarize_stats(stats):
    out = {k: dist([s[k] for s in stats if s[k] is not None]) for k in PROPERTY_KEYS}
    for k in CODES:
        out[f"share{k}"] = dist([s["shares"][k] for s in stats if s["shares"][k] is not None])
    for name in ALIGN_RULES:
        out[f"alignment.{name}"] = dist([s["alignment"][name] for s in stats if s["alignment"][name] is not None])
    for h in HOURS:
        out[f"callShare.{h}"] = dist([s["callShareByHour"][h] for s in stats if s["callShareByHour"][h] is not None])
    return out


def coverage(view, manifest, align, arms=("C", "D")):
    """Every outcome-free result for one view and a frozen manifest: binding, reach, per-seed entries and digests,
    seed summaries and direction properties. The INSUFFICIENT REACH decision is not made here (Coverage Review)."""
    periods = manifest["periods"]
    union = sorted(periods["development"] + periods["reference"])
    if union != view["validDays"]:
        raise Stop("the manifest periods are not the run's valid days")
    outcomes, real = step_outcomes(view), real_codes(view)
    v3 = check_v3(view, outcomes, real)
    leads = leaders(view)
    binding = binding_count(view, periods)
    reach_rep = reach(view, periods)
    b_applied = applied_codes(view, "B", None, real)
    out_arms, entries, digests = {}, {}, {}
    for arm in arms:
        seeds, stats, donor = {}, [], []
        ids = [e["seedId"] for e in manifest["arms"][arm]]
        if len(set(ids)) != len(ids) or len(ids) != manifest["nSeeds"]:
            raise Stop(f"arm {arm}: seed ids are not {manifest['nSeeds']} distinct ids")
        for entry in manifest["arms"][arm]:
            applied = applied_codes(view, arm, entry, real)
            seeds[entry["seedId"]] = replay(view, applied, outcomes)
            digests[entry["seedId"]] = digest(real, applied)
            stats.append(code_stats(real, applied, align, leads))
            if arm == "D":
                donor.append(donor_stats(real, entry["donors"]))
        entries.update(seeds)
        out_arms[arm] = {"summary": seed_summary(seeds, v3, periods), "properties": _summarize_stats(stats)}
        if donor:
            out_arms[arm]["donors"] = {k: dist([x[k] for x in donor]) for k in donor[0]}
    summary = {arm: out_arms[arm]["summary"] for arm in arms}
    facts = {"decisionBinding": binding["counts"]["combined"]["all"]["decisionBinding"],
             "pivotalSteps": reach_rep["pivotal"]["steps"], "pivotalDays": reach_rep["pivotal"]["days"],
             **{f"{arm}.uniqueSequences": summary[arm]["uniqueSequences"] for arm in arms},
             **{f"{arm}.identicalToV3Share": summary[arm]["identicalToV3"] / summary[arm]["seeds"] for arm in arms},
             **{f"{arm}.tradeIqr": summary[arm]["trades"]["iqr"] for arm in arms},
             "ties": "measured at scoring (total net within 1e-6 USD)",
             "decision": "made at the Coverage Review before any economics; no automatic threshold"}
    return {"format": "e008-coverage/1", "binding": binding, "reach": reach_rep,
            "real": code_stats(real, real, align, leads), "armB": code_stats(real, b_applied, align, leads),
            "arms": out_arms, "insufficientReachFacts": facts,
            "v3": {d: v3[d] for d in view["validDays"]},
            "armBEntries": replay(view, b_applied, outcomes),
            "entries": entries, "digests": {"A": digest(real, real), "B": digest(real, b_applied), **digests}}


BULK_KEYS = ("entries", "digests", "v3", "armBEntries")


def coverage_summary(cov):
    """The repository-sized coverage record: everything except per-seed entries, digests, exact sets and the grid."""
    out = {k: v for k, v in cov.items() if k not in BULK_KEYS}
    out["reach"] = {k: v for k, v in cov["reach"].items() if k not in ("exactSets", "grid")}
    out["format"] = "e008-coverage-summary/1"
    return out


# --- scenario-fill coverage (design revision 2, 15.4 and 16.9) ---------------------------------------------------------

PARITY_SEEDS = ("A", "B", "C0000", "C0001", "C0002", "C0003", "C0004", "D0000", "D0001", "D0002", "D0003", "D0004")


def scenario_entry_valid(price, multiplier, slippage, width):
    """The engine's scenario entry fill test, in the same IEEE double arithmetic as BacktestReplay.entryFill: without
    a scenario fill = price - slippage; with one fill = min(width, multiplier * price) - slippage; valid iff fill > 0."""
    if multiplier is None:
        return price - slippage > 0
    return min(width, multiplier * price) - slippage > 0


def _trace_candidates(run):
    by_key = {}
    for r in (run.get("details") or {}).get("trace") or []:
        by_key[(r.get("date"), hms(r["time"]))] = r
    return by_key


def _invalid(by_key, entries, multiplier, slippage, width):
    bad = []
    for date, t, side, short, long_ in sorted(set(map(tuple, entries))):
        r = by_key.get((date, t))
        c = ((r or {}).get("candidates") or {}).get(side.lower()) or {}
        price = c.get("price")
        if price is None or c.get("shortStrike") != short or c.get("longStrike") != long_ \
                or not scenario_entry_valid(price, multiplier, slippage, width):
            bad.append((date, t, side, short, long_))
    return bad


def _describe(bad, label, n):
    return {"label": label, "identities": n, "invalid": len(bad), "days": len({b[0] for b in bad}),
            "entryTimes": sorted({b[1] for b in bad}), "sides": dict(Counter(b[2] for b in bad)),
            "invalidIdentities": [list(b) for b in bad]}


def scenario_fill_coverage(run, cov, cells):
    """Invalid scenario entry fills in three scopes, per cell (cells: name -> (multiplier or None, slippage, width)):
    A theoretical (the grid: a conservative superset of U), B reachable (the exact union of first entries arms A to D
    can open), C selected (the entries the frozen arms and seeds actually select). Identities and verdicts only; the
    candidate price is read but never returned. Any selected invalid entry is a STOP before economic execution."""
    by_key = _trace_candidates(run)
    grid = [tuple(e) for e in cov["reach"]["grid"]]
    union = sorted({(d,) + tuple(e) for arm_sets in cov["reach"]["exactSets"].values()
                    for d, entries in arm_sets.items() for e in entries if e is not None})
    selected = {"A": cov["v3"], "B": cov["armBEntries"], **cov["entries"]}
    out, stop = {}, False
    for cell, (mult, slip, width) in sorted(cells.items()):
        bad_sel = set(_invalid(by_key, [(d,) + tuple(e) for s in selected.values() for d, e in s.items() if e],
                               mult, slip, width))
        hit = {sid: sorted(b for b in ((d,) + tuple(e) for d, e in s.items() if e) if b in bad_sel)
               for sid, s in selected.items()}
        hit = {sid: v for sid, v in hit.items() if v}
        by_arm = {}
        for sid in sorted(hit):
            arm = sid[:1]
            by_arm.setdefault(arm, {"seeds": 0, "seedIds": []})
            by_arm[arm]["seeds"] += 1
            by_arm[arm]["seedIds"].append(sid)
        stop = stop or bool(hit)
        out[cell] = {"entryMultiplier": mult, "slippage": slip, "width": width,
                     "theoretical": _describe(_invalid(by_key, grid, mult, slip, width),
                                              "conservative superset of U (grid)", len(grid)),
                     "reachable": _describe(_invalid(by_key, union, mult, slip, width),
                                            "exact reachable first entries of arms A to D", len(union)),
                     "selected": {**_describe(sorted(bad_sel), "entries selected by the frozen arms and seeds",
                                              len({b for s in selected.values() for b in
                                                   ((d,) + tuple(e) for d, e in s.items() if e)})),
                                  "byArm": by_arm, "paritySeedsAffected": [s for s in PARITY_SEEDS if s in hit]}}
    return {"cells": out, "decision": "SELECTED INVALID FILL: STOP BEFORE REAL ECONOMIC EXECUTION" if stop
            else "NO SELECTED INVALID FILL", "stop": stop,
            "rule": "fill = min(width, a x modelPrice) - slippage (no scenario: modelPrice - slippage); valid iff > 0"}
