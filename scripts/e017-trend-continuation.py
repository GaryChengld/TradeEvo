#!/usr/bin/env python3
"""M005 / E017: v3's static exhaustion rules replaced by persistent-momentum continuation rules (development only).

--preview: from the D015 baseline's development trace and the development candles (exact labels, seconds kept,
through a guard), computes the four momentum facts at every trace step and replays v3's entry checks in three modes
(v3, remove v3's exhaustion rules only, E017). Prints counts and writes the entry identities. No P&L is read.

Full mode, 8 development runs (v3 and E017 in the cells (1,1), (0.6,0.6), (0.6,1.0), (1.0,0.6)). The preview is
regenerated once from the candles and that same data serves every check. Stages, each only if the previous passed:
  1. runs: period, dataDates, trade and trace dates, clean commit, hashes, configs, one trade per date;
  2. traces aligned by (date, time) with the baseline; v3 step parity with the D015 baseline (decision, reason, side,
     candidate, candidates, scores, rule results, and every fact except the four momentum fields);
  3. fact parity: the four momentum facts in both (1,1) traces against the candle preview (presence and values);
  4. the preview against the identities file and the expectation (with the activation counts), and the state-group
     sum check;
  5. entry identities: (1,1) runs against the preview, each cell against its base, E017 rule results against facts;
  6. P&L reconciliations: v3 trades against the baseline, unchanged days in every cell;
  7. scoring: arms, per-class decomposition (earlier split by side in the description), added trades, criteria 1-8,
     priority-ordered verdict.

Design: strategies/odte-spx-credit-spread/research/M005-trend-continuation.md; plan
docs/superpowers/plans/2026-12-03-m005-e017-trend-continuation.md.
Exit code: 0 = all checks pass (whatever the verdict), 1 = a check failed, 2 = usage or IO error.
"""
import argparse
import importlib.util
import json
import math
import statistics
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


e15 = _load("e015_cross_divergence", "e015-cross-divergence.py")
d10 = _load("d010_realized_volatility", "d010-realized-volatility.py")
d12 = d10.d12

ROOT = Path(__file__).resolve().parent.parent / "strategies" / "odte-spx-credit-spread"
V3_CONFIG = ROOT / "odte-spx-credit-spread.json"
E017_CONFIG = ROOT / "experiments" / "E017" / "odte-spx-credit-spread-v17.json"
DEV = e15.DEV
DEV_LAST = DEV[1]
CELLS = e15.CELLS
WINDOW = e15.WINDOW
FACTS = ("spxMom10mEm", "spxMomPrev10mEm", "spxMomChange10mEm", "spxMom20mEm")
OLD_RULES = {"CALL": "call-up-exhaustion", "PUT": "put-down-exhaustion"}
NEW_RULES = {"CALL": "call-down-continuation", "PUT": "put-up-continuation"}
VWAP_RULES = {"CALL": "call-below-vwap", "PUT": "put-above-vwap"}
THRESHOLD = Decimal("0.23")
SMALL_GROUP = "previous window with the trend but below 0.16"
STATE_THETA = 0.16
POINTS = 2
TOL = 1e-9
MIN_CHANGED = 5
PARITY_FIELDS = ("decision", "reason", "side", "candidate", "candidates", "callScore", "putScore", "ruleResults")
UNCHANGED_FIELDS = e15.UNCHANGED_FIELDS
CLASSES = ("earlier", "later, same side", "later, other side", "same step, other side", "same step, changed strikes",
           "added", "removed")
EXPECTED = {"v3 trades": 69, "E017 trades": 79, "earlier": 16, "earlier, same side": 9, "earlier, other side": 7,
            "added": 10, "later, same side": 0, "later, other side": 1, "removed": 0, "remove-only changed": 4,
            "remove-only removed": 3, "remove-only later, same side": 1, "tie breaks": 0,
            "differs from remove-only": 27, "10:00 steps with the facts": 91,
            "entry time shifts (min)": [-245, -200, -185, -155, -125, -40, -35, -30, -25, -15, -15, -15, -5, -5, -5, -5,
                                        115],
            "activations CALL": 133, "activations PUT": 130, "activations at 10:00 CALL": 5,
            "activations at 10:00 PUT": 9, "activations with the VWAP side": 239}


# ---------------------------------------------------------------- exact candles and facts

def sec(text):
    s = d12._seconds(text)
    if s is None:
        raise ValueError(f"not a time: {text!r}")
    return s


def load_exact(raw_dir, date):
    """{label seconds: (label, high, low, close)} with the seconds kept; the last bar of a label wins (as the engine).
    Refuses dates after the development period."""
    if date > DEV_LAST:
        raise d10.ReadGuardError(f"{date} is after {DEV_LAST}: E017 reads development dates only")
    d10.READ_DATES.append(date)
    with open(Path(raw_dir, f"{date}.json"), encoding="utf-8") as f:
        content = json.load(f)
    md = content.get("market_data") if isinstance(content, dict) else None
    raw = ((md or {}).get("spx") or {}).get("candles_5m")
    out = {}
    for c in raw if isinstance(raw, list) else []:
        if not isinstance(c, dict):
            continue
        if "." in str(c.get("t")):
            continue      # fractional seconds: never an exact whole-second label, as in the engine
        s = d12._candle_time(c.get("t"))
        vals = [d12._num(c, k) for k in ("o", "h", "l", "c", "vwap")]
        if s is None or None in vals:
            continue
        out[s] = (c.get("t"), vals[1], vals[2], vals[3])
    return out


def momentum(index, t, em):
    """(r1, r0, r1 - r0, m20) at the decision time t (seconds) from the bars labelled exactly t-5, t-15, t-25."""
    if not isinstance(em, (int, float)) or isinstance(em, bool) or not math.isfinite(em) or em <= 0:
        return None
    bars = [index.get(t - m * 60) for m in (5, 15, 25)]
    if any(b is None or not d12.valid_bar(b) for b in bars):
        return None
    r1 = (bars[0][3] - bars[1][3]) / em
    r0 = (bars[1][3] - bars[2][3]) / em
    ch = r1 - r0
    m20 = (bars[0][3] - bars[2][3]) / em          # from the two outer endpoints directly, as the engine
    return (r1, r0, ch, m20) if all(math.isfinite(x) for x in (r1, r0, ch, m20)) else None


def new_rule(side, facts):
    """The E017 continuation rule on a facts map: both windows strictly with the trend, and the net 20-minute move
    (spxMom20mEm) at least 0.23 in absolute value. Compared as decimals; same result as the engine's BigDecimal."""
    f = facts or {}
    prev, last, m20 = f.get("spxMomPrev10mEm"), f.get("spxMom10mEm"), f.get("spxMom20mEm")
    if prev is None or last is None or m20 is None:
        return False
    prev, last, m20 = Decimal(prev), Decimal(last), Decimal(m20)
    if side == "PUT":
        return prev > 0 and last > 0 and m20 >= THRESHOLD
    return prev < 0 and last < 0 and m20 <= -THRESHOLD


def expected_rule_result(side, facts):
    if any((facts or {}).get(k) is None for k in FACTS):
        return "UNKNOWN"
    return "TRUE" if new_rule(side, facts) else "FALSE"


def state(r1, r0, d):
    a1, a0 = d * r1, d * r0
    if a0 < STATE_THETA:
        return None
    if a1 >= a0:
        return "not decelerating"
    if a1 >= STATE_THETA:
        return "deceleration"
    if a1 > -STATE_THETA:
        return "stall"
    return "reversal"


def state_group(r1, r0, d):
    """E016's state when the previous window moved at least 0.16 with the trend d; the small-window group when it
    moved with the trend by less; None otherwise."""
    if d * r0 >= STATE_THETA:
        return state(r1, r0, d)
    if d * r0 > 0:
        return SMALL_GROUP
    return None


GROUPS = ("not decelerating", "deceleration", "stall", "reversal", SMALL_GROUP)


def state_table(step_facts):
    """[(trend, group, steps, scoring steps)] over the window steps; scoring = the continuation rule of that trend."""
    total, score = Counter(), Counter()
    for (d, t), f in step_facts.items():
        if f is None or not WINDOW[0] <= t <= WINDOW[1]:
            continue
        for dirn, name, side in ((1, "up", "PUT"), (-1, "down", "CALL")):
            g = state_group(f[0], f[1], dirn)
            if g:
                total[(name, g)] += 1
                score[(name, g)] += new_rule(side, _facts_map(f))
    return [(name, g, total[(name, g)], score[(name, g)]) for name in ("up", "down") for g in GROUPS]


def state_sum_problems(states, activations):
    scored = sum(x[3] for x in states)
    return [] if scored == activations else [f"state groups score {scored}, activations {activations}"]


def _facts_map(f):
    return {} if f is None else dict(zip(FACTS, f))


def adjusted_scores(row, facts, mode):
    call, put = row["callScore"], row["putScore"]
    if mode == "v3":
        return call, put
    rr = row.get("ruleResults") or {}
    call -= POINTS * (rr.get(OLD_RULES["CALL"]) == "TRUE")
    put -= POINTS * (rr.get(OLD_RULES["PUT"]) == "TRUE")
    if mode == "e017":
        call += POINTS * new_rule("CALL", facts)
        put += POINTS * new_rule("PUT", facts)
    return call, put


def replay_day(rows, step_facts, mode, threshold, slippage):
    for r in sorted(rows, key=lambda x: x["time"]):
        reason = r.get("reason") or ""
        if not WINDOW[0] <= r["time"] <= WINDOW[1] or reason.startswith(("DATA_ERROR", "GATE_FAILED")):
            continue
        if any(((r.get("quality") or {}).get(k) or {}).get("status") != "VALID" for k in ("spx", "vix", "add", "walls")):
            continue
        call, put = adjusted_scores(r, _facts_map(step_facts.get((r["date"], r["time"]))), mode)
        cp, pp = call >= threshold, put >= threshold
        if not (cp or pp) or (cp and pp and call == put):
            continue
        side = "CALL" if cp and (not pp or call > put) else "PUT"
        c = ((r.get("candidates") or {}).get(side.lower())) or {}
        if not isinstance(c.get("price"), (int, float)) or c["price"] - slippage <= 0:
            continue
        tie = r["callScore"] == r["putScore"] and r["callScore"] >= threshold
        return [r["time"], side, c["shortStrike"], c["longStrike"]], tie
    return None, False


def switch_note(v, e):
    """'side switch' when both runs trade that day on different sides (the class itself stays by entry time)."""
    return "side switch" if v and e and v[1] != e[1] else ""


def changed_days(ids):
    return [d for d in ids["devDates"] if ids["v3"][d] != ids["e017"][d]]


def classify(v, e):
    if v == e:
        return "unchanged"
    if v is None:
        return "added"
    if e is None:
        return "removed"
    if e[0] < v[0]:
        return "earlier"
    if e[0] == v[0]:
        return "same step, other side" if e[1] != v[1] else "same step, changed strikes"
    return "later, same side" if e[1] == v[1] else "later, other side"


def preview(baseline, raw_dir):
    s = baseline["strategy"]["settings"]
    thr, slip = s["scoreThreshold"], s["slippage"]
    rows = {}
    for r in baseline["details"]["trace"]:
        if e15._dev(r.get("date")):
            rows.setdefault(r["date"], []).append(r)
    trades = [t for t in baseline["details"]["trades"] if e15._dev(t.get("date"))]
    v3_ids = e15.identities(trades)
    dates = sorted(rows)
    step_facts = {}
    for d in dates:
        idx = load_exact(raw_dir, d)
        for r in rows[d]:
            step_facts[(d, r["time"])] = momentum(idx, sec(r["time"]), (r.get("facts") or {}).get("emDay"))
    ids = {"v3": {}, "remove": {}, "e017": {}, "devDates": dates, "tieBreaks": []}
    problems, classes, ro_classes = [], Counter(), Counter()
    for d in dates:
        v, _ = replay_day(rows[d], step_facts, "v3", thr, slip)
        ro, _ = replay_day(rows[d], step_facts, "remove", thr, slip)
        e, tie = replay_day(rows[d], step_facts, "e017", thr, slip)
        if v != v3_ids.get(d):
            problems.append(f"{d}: replay {v} != v3 trade {v3_ids.get(d)}")
        ids["v3"][d], ids["remove"][d], ids["e017"][d] = v3_ids.get(d), ro, e
        classes[classify(v3_ids.get(d), e)] += 1
        ro_classes[classify(v3_ids.get(d), ro)] += 1
        if tie and e is not None and e != v3_ids.get(d):
            ids["tieBreaks"].append([d, e[0], e[1]])
    changed = [d for d in dates if ids["v3"][d] != ids["e017"][d]]
    at10 = [(d, t) for (d, t) in step_facts if t == "10:00:00"]
    act = Counter()
    for d in dates:
        for r in rows[d]:
            if not WINDOW[0] <= r["time"] <= WINDOW[1]:
                continue
            f = _facts_map(step_facts.get((d, r["time"])))
            for side in ("CALL", "PUT"):
                if new_rule(side, f):
                    act[side] += 1
                    act["at10 " + side] += r["time"] == "10:00:00"
                    act["vwap"] += (r.get("ruleResults") or {}).get(VWAP_RULES[side]) == "TRUE"
    counts = {"development days": len(dates), "v3 trades": len(trades),
              "E017 trades": sum(1 for d in dates if ids["e017"][d]),
              "remove-only trades": sum(1 for d in dates if ids["remove"][d]),
              **{c: classes.get(c, 0) for c in CLASSES},
              "earlier, same side": sum(1 for d in changed_days(ids) if classify(ids["v3"][d], ids["e017"][d]) == "earlier"
                                        and not switch_note(ids["v3"][d], ids["e017"][d])),
              "earlier, other side": sum(1 for d in changed_days(ids) if classify(ids["v3"][d], ids["e017"][d]) == "earlier"
                                         and switch_note(ids["v3"][d], ids["e017"][d])),
              "activations CALL": act["CALL"], "activations PUT": act["PUT"],
              "activations at 10:00 CALL": act["at10 CALL"], "activations at 10:00 PUT": act["at10 PUT"],
              "activations with the VWAP side": act["vwap"],
              "remove-only changed": sum(v for k, v in ro_classes.items() if k != "unchanged"),
              **{f"remove-only {c}": ro_classes.get(c, 0) for c in CLASSES},
              "tie breaks": len(ids["tieBreaks"]),
              "differs from remove-only": sum(1 for d in changed if ids["e017"][d] != ids["remove"][d]),
              "10:00 steps": len(at10), "10:00 steps with the facts": sum(1 for k in at10 if step_facts[k]),
              "trace steps with the facts": sum(1 for f in step_facts.values() if f),
              "trace steps": len(step_facts)}
    shifts = sorted(sec(ids["e017"][d][0]) // 60 - sec(ids["v3"][d][0]) // 60 for d in changed
                    if ids["v3"][d] and ids["e017"][d])
    counts["entry time shifts (min)"] = shifts
    states = state_table(step_facts)
    checks = [e15.cmp_check("replay in v3 mode reproduces every v3 development trade", problems,
                            f"{len(trades)} trades on {len(dates)} days")]
    return {"ok": not problems, "checks": checks, "counts": counts, "identities": ids, "stepFacts": step_facts,
            "states": states, "changed": changed}


# ---------------------------------------------------------------- full mode

def _run(runs, arm, cell):
    return runs[arm][None if cell == CELLS[0] else cell]


def run_checks(runs, v3_config, e017_config):
    problems = []
    first = _run(runs, "v3", CELLS[0])["manifest"]
    for arm, cfg, version in (("v3", v3_config, 3), ("e017", e017_config, 17)):
        for cell in CELLS:
            r = _run(runs, arm, cell)
            where = f"{arm} {cell}"
            if (r.get("startDate"), r.get("endDate")) != DEV:
                problems.append(f"{where}: period {r.get('startDate')}..{r.get('endDate')}")
            dd = r.get("dataDates") or []
            if not dd or [x for x in dd if not e15._dev(x)]:
                problems.append(f"{where}: dataDates empty or outside the development period")
            if [t for t in r["details"]["trades"] if not e15._dev(t["date"])]:
                problems.append(f"{where}: trade outside the development period")
            if [x for x in r["details"].get("trace") or [] if not e15._dev(x.get("date"))]:
                problems.append(f"{where}: trace row outside the development period")
            mf = r["manifest"]
            if mf.get("engineDirty") is not False:
                problems.append(f"{where}: engine not clean")
            for k in ("engineCommit", "dataHash"):
                if mf.get(k) != first.get(k):
                    problems.append(f"{where}: {k} differs")
            if mf["assumptions"].get("pricingHash") != first["assumptions"].get("pricingHash"):
                problems.append(f"{where}: pricingHash differs")
            ps = mf["assumptions"].get("priceScenario")
            got = None if ps is None else (ps["entryMultiplier"], ps["markMultiplier"])
            if got != (None if cell == CELLS[0] else cell):
                problems.append(f"{where}: priceScenario {got}")
            if r["strategy"].get("version") != version or e15._strip(r["strategy"]) != e15._strip(cfg):
                problems.append(f"{where}: strategy differs from its config beyond trace and priceScenario")
    return problems


def _keyed(trace, label, problems):
    out = {}
    for r in trace:
        k = (r.get("date"), r.get("time"))
        if k in out:
            problems.append(f"{label}: duplicate step {k}")
        out[k] = r
    return out


def align(trace, keys, label):
    problems = []
    rows = _keyed(trace, label, problems)
    missing, extra = sorted(set(keys) - set(rows)), sorted(set(rows) - set(keys))
    if missing:
        problems.append(f"{label}: {len(missing)} missing step(s), first {missing[:3]}")
    if extra:
        problems.append(f"{label}: {len(extra)} extra step(s), first {extra[:3]}")
    return rows, problems


def fact_problems(rows, step_facts, label):
    problems = []
    for k, f in sorted(step_facts.items()):
        facts = (rows.get(k) or {}).get("facts") or {}
        present = [facts.get(n) is not None for n in FACTS]
        if any(present) and not all(present):
            problems.append(f"{label} {k}: only some of the four momentum facts present")
            continue
        if all(present) != (f is not None):
            problems.append(f"{label} {k}: Java {'present' if all(present) else 'absent'}, candles "
                            f"{'present' if f else 'absent'}")
            continue
        if f is not None and any(abs(facts[n] - v) > TOL for n, v in zip(FACTS, f)):
            problems.append(f"{label} {k}: values {[facts[n] for n in FACTS]} vs candles {list(f)}")
    return problems


def expectation_problems(counts, expected):
    out = [f"{k}: expected {v}, got {counts.get(k)}" for k, v in expected.items() if counts.get(k) != v]
    other = counts.get("same step, other side", 0) + counts.get("same step, changed strikes", 0)
    if other:
        out.append(f"{other} same-step change(s), none expected")
    return out


def added_share(added, total):
    if added is None or total is None or total == 0:
        return "not applicable"
    return added / total


def analyse(runs, preview_ids, baseline, raw_dir, v3_config, e017_config, min_changed=MIN_CHANGED,
            expected=EXPECTED):
    del d10.READ_DATES[:]
    report = {"ok": False, "checks": []}
    checks = report["checks"]
    try:
        return _analyse(report, runs, preview_ids, baseline, raw_dir, v3_config, e017_config, min_changed, expected)
    except d10.ReadGuardError as err:
        checks.append(("development read guard", "FAIL", str(err)))
        return report


def _analyse(report, runs, preview_ids, baseline, raw_dir, v3_config, e017_config, min_changed, expected):
    checks = report["checks"]
    check = e15.cmp_check
    checks.append(check("runs: development period and dates, clean commit, hashes, configs",
                        run_checks(runs, v3_config, e017_config), "8 runs"))
    if checks[-1][1] != "PASS":
        return report
    base_rows = [r for r in baseline["details"]["trace"] if e15._dev(r.get("date"))]
    base_dup = []
    base_keyed = _keyed(base_rows, "baseline", base_dup)
    checks.append(check("baseline development trace has no duplicate step", base_dup, f"{len(base_keyed)} steps"))
    if base_dup:
        return report
    keys = list(base_keyed)
    v3_rows, p1 = align(_run(runs, "v3", CELLS[0])["details"].get("trace") or [], keys, "v3 (1,1) trace")
    e_rows, p2 = align(_run(runs, "e017", CELLS[0])["details"].get("trace") or [], keys, "E017 (1,1) trace")
    checks.append(check("both (1,1) traces aligned with the baseline by date and time (no missing or duplicate)",
                        p1 + p2, f"{len(keys)} steps each"))
    if p1 + p2:
        return report
    parity = [f"{k} {f}" for k in keys for f in PARITY_FIELDS if v3_rows[k].get(f) != base_keyed[k].get(f)]
    parity += [f"{k} facts" for k in keys
               if {n: v for n, v in (v3_rows[k].get("facts") or {}).items() if n not in FACTS}
               != {n: v for n, v in (base_keyed[k].get("facts") or {}).items() if n not in FACTS}]
    checks.append(check("v3 step parity with the D015 baseline (decision, reason, side, candidate, candidates, "
                        "scores, rule results, and every fact except the four momentum fields)", parity,
                        f"{len(keys)} steps"))
    pv = preview(baseline, raw_dir)
    report["preview"] = {k: pv[k] for k in ("counts", "states", "changed")}
    report["identities"] = pv["identities"]
    checks.append(check("fact parity: the four momentum facts in the v3 (1,1) trace equal the candle preview",
                        fact_problems(v3_rows, pv["stepFacts"], "v3"), f"{len(pv['stepFacts'])} steps"))
    checks.append(check("fact parity: the four momentum facts in the E017 (1,1) trace equal the candle preview",
                        fact_problems(e_rows, pv["stepFacts"], "E017"),
                        f"{pv['counts']['trace steps with the facts']} of {len(pv['stepFacts'])} steps with facts"))
    if any(c[1] != "PASS" for c in checks):
        return report
    file_problems = [] if pv["ok"] else ["the replay does not reproduce the baseline's v3 trades"]
    for k in ("v3", "remove", "e017", "devDates", "tieBreaks"):
        if e15.json_norm(pv["identities"].get(k)) != e15.json_norm(preview_ids.get(k)):
            file_problems.append(f"identities file '{k}' differs from the regenerated preview")
    checks.append(check("identities file equals the preview regenerated from the candles", file_problems, "identical"))
    checks.append(check("state groups' scoring counts sum to the activations",
                        state_sum_problems(pv["states"], pv["counts"]["activations CALL"]
                                           + pv["counts"]["activations PUT"]), "sum equal"))
    checks.append(check("preview matches the expectation", expectation_problems(pv["counts"], expected),
                        f"{pv['counts']['E017 trades']} trades; {len(pv['changed'])} changed days; "
                        f"remove-only {pv['counts']['remove-only changed']}"))
    if any(c[1] != "PASS" for c in checks):
        return report
    ids = pv["identities"]
    dup = []
    idv = e15._ids(_run(runs, "v3", CELLS[0])["details"]["trades"], "v3 (1,1)", dup)
    ide = e15._ids(_run(runs, "e017", CELLS[0])["details"]["trades"], "e017 (1,1)", dup)
    cell_ids = {(arm, c): e15._ids(_run(runs, arm, c)["details"]["trades"], f"{arm} {c}", dup)
                for arm in ("v3", "e017") for c in CELLS[1:]}
    checks.append(check("at most one trade per date in every run", dup, "8 runs"))
    if dup:
        return report
    checks.append(check("v3 (1,1) entries equal the preview", e15.compare_identities(ids["v3"], idv, "v3"),
                        f"{len(idv)} trades"))
    checks.append(check("E017 (1,1) entries equal the preview", e15.compare_identities(ids["e017"], ide, "E017"),
                        f"{len(ide)} trades"))
    cp = []
    for arm, b in (("v3", idv), ("e017", ide)):
        for c in CELLS[1:]:
            cp += e15.compare_identities(b, cell_ids[(arm, c)], f"{arm} {c}")
    checks.append(check("every other cell's entries equal its own (1,1) run", cp, "6 cell runs"))
    rule_problems = []
    for k in keys:
        rr = e_rows[k].get("ruleResults") or {}
        for side, name in NEW_RULES.items():
            want = expected_rule_result(side, e_rows[k].get("facts"))
            if rr.get(name) != want:
                rule_problems.append(f"{k} {name}: {rr.get(name)} vs {want}")
        rule_problems += [f"{k}: old rule {n} present" for n in OLD_RULES.values() if n in rr]
    checks.append(check("E017 trace: new rule results agree with the facts; old rules absent", rule_problems,
                        f"{len(keys)} steps"))
    if any(c[1] != "PASS" for c in checks):
        return report
    # P&L from here on
    v3t = _run(runs, "v3", CELLS[0])["details"]["trades"]
    e17t = _run(runs, "e017", CELLS[0])["details"]["trades"]
    key = lambda t: (t["date"], t["entryTime"], t["side"], t["shortStrike"], t["longStrike"], t.get("netPnl"))
    base_trades = [t for t in baseline["details"]["trades"] if e15._dev(t["date"])]
    repro = [] if sorted(map(key, base_trades), key=str) == sorted(map(key, v3t), key=str) else \
        ["the v3 (1,1) trades differ from the D015 baseline's development trades"]
    checks.append(check("control reproduces the D015 baseline's development trades (with P&L)", repro,
                        f"{len(v3t)} trades"))
    dates, changed = ids["devDates"], pv["changed"]
    unchanged = []
    for c in CELLS:
        vt = {t["date"]: t for t in _run(runs, "v3", c)["details"]["trades"]}
        et = {t["date"]: t for t in _run(runs, "e017", c)["details"]["trades"]}
        for d in dates:
            if d in changed or (d not in vt and d not in et):
                continue
            a, b = vt.get(d), et.get(d)
            diff = [f for f in UNCHANGED_FIELDS if a is None or b is None or a.get(f) != b.get(f)]
            if diff:
                unchanged.append(f"{c} {d}: {', '.join(diff)}")
    checks.append(check("unchanged days equal in entry fill, exit time, exit reason and net P&L, every cell",
                        unchanged, f"{len(dates) - len(changed)} days x 4 cells"))
    if any(c[1] != "PASS" for c in checks):
        return report
    return _score(report, runs, ids, pv, changed, min_changed)


def _sum(trades, dates):
    vals = [t.get("netPnl") for t in trades if t["date"] in dates]
    return None if any(v is None for v in vals) else math.fsum(vals)


def _score(report, runs, ids, pv, changed, min_changed):
    cls = {d: classify(ids["v3"][d], ids["e017"][d]) for d in changed}
    arms, by_class, unres = {}, {}, {}
    for c in CELLS:
        v = _run(runs, "v3", c)["details"]["trades"]
        e = _run(runs, "e017", c)["details"]["trades"]
        arms[c] = {"v3": e15.metrics(v), "v3 - changed": e15.metrics([t for t in v if t["date"] not in changed]),
                   "E017": e15.metrics(e)}
        unres[c] = any(t.get("netPnl") is None for t in v + e)
        rows = []
        for k in CLASSES:
            ds = {d for d in changed if cls[d] == k}
            if not ds:
                continue
            rem = _sum(v, ds)
            add = _sum(e, ds)
            rows.append({"class": k, "days": len(ds), "removal": None if rem is None else 0.0 - rem, "addition": add,
                         "sum": None if rem is None or add is None else add - rem})
        by_class[c] = rows
    report["arms"], report["byClass"] = arms, by_class
    split = {}
    for c in CELLS:
        v = _run(runs, "v3", c)["details"]["trades"]
        e = _run(runs, "e017", c)["details"]["trades"]
        rows = []
        for group, want in (("earlier, same side", False), ("earlier, other side", True)):
            ds = {d for d in changed if cls[d] == "earlier" and bool(switch_note(ids["v3"][d], ids["e017"][d])) == want}
            rem, add = _sum(v, ds), _sum(e, ds)
            rows.append({"group": group, "days": len(ds), "removal": None if rem is None else 0.0 - rem,
                         "addition": add, "sum": None if rem is None or add is None else add - rem})
        split[c] = rows
    report["earlierSplit"] = split
    report["unresolvedTrades"] = [(arm, c, t["date"], t["entryTime"]) for arm in ("v3", "e017") for c in CELLS
                                  for t in _run(runs, arm, c)["details"]["trades"] if t.get("netPnl") is None]
    e_trace = _run(runs, "e017", CELLS[0])["details"]["trace"]
    report["ruleTrueAt10"] = {name: sum(1 for r in e_trace if r["time"] == "10:00:00"
                                        and (r.get("ruleResults") or {}).get(name) == "TRUE")
                              for name in NEW_RULES.values()}
    traced = {(r["date"], r["time"]): (tuple(r["facts"][k] for k in FACTS)
                                       if all((r.get("facts") or {}).get(k) is not None for k in FACTS) else None)
              for r in e_trace}
    report["tracedStates"] = state_table(traced)
    v, e = _run(runs, "v3", CELLS[0])["details"]["trades"], _run(runs, "e017", CELLS[0])["details"]["trades"]
    added_days = [d for d in changed if cls[d] == "added"]
    added_trades = [t for t in e if t["date"] in added_days]
    total = None if unres[CELLS[0]] else arms[CELLS[0]]["E017"]["netPnl"] - arms[CELLS[0]]["v3"]["netPnl"]
    added_sum = _sum(added_trades, set(added_days))
    report["added"] = {"trades": [(t["date"], t["entryTime"], t["side"], t.get("exitReason"), t.get("netPnl"))
                                  for t in added_trades], "sum": added_sum, "total": total,
                       "share": added_share(added_sum, total)}
    rows, better, worse, unresolved = [], 0, 0, []
    for d in changed:
        pv_, pe = e15.day_pnl(v, d), e15.day_pnl(e, d)
        tv = next((t for t in v if t["date"] == d), None)
        te = next((t for t in e if t["date"] == d), None)
        rows.append({"date": d, "class": cls[d], "side": switch_note(ids["v3"][d], ids["e017"][d]), "v3": ids["v3"][d], "remove": ids["remove"][d], "e017": ids["e017"][d],
                     "v3Exit": tv and tv.get("exitReason"), "e017Exit": te and te.get("exitReason"),
                     "v3Pnl": pv_, "e017Pnl": pe})
        if pv_ is None or pe is None:
            unresolved.append(d)
        elif pe > pv_:
            better += 1
        elif pe < pv_:
            worse += 1
    report["changed"] = rows
    kv, nv, mv = e15._near(v)
    ke, ne, me = e15._near(e)
    report["guards"] = {"near60": {"v3": (kv, nv, mv), "E017": (ke, ne, me)},
                        "itm": {"v3": e15._itm(v), "E017": e15._itm(e)}}
    report["entriesAt10"] = {"v3": sum(t["entryTime"] == "10:00:00" for t in v),
                             "E017": sum(t["entryTime"] == "10:00:00" for t in e)}
    a0 = arms[CELLS[0]]
    base_unres = unres[CELLS[0]]
    ev = lambda f: None if base_unres else bool(f())
    missing = sorted({t["date"] for t in v + e if t["date"] in changed and t.get("distanceAt60mEm") is None})
    cells_ok = [c for c in CELLS if not unres[c] and arms[c]["E017"]["netPnl"] >= arms[c]["v3"]["netPnl"]]
    nE, nV = a0["E017"]["trades"], a0["v3"]["trades"]
    crit = {
        1: (ev(lambda: a0["E017"]["netPnl"] > a0["v3"]["netPnl"]),
            f"net P&L E017 {a0['E017']['netPnl']:.2f} vs v3 {a0['v3']['netPnl']:.2f}"
            + (" (unresolved trades in the base cell: not evaluable)" if base_unres else "")),
        2: (len(cells_ok) >= 3, f"E017 not below v3 in {len(cells_ok)} resolved cell(s) of 4"),
        3: (ev(lambda: e15._pf(a0["E017"]["profitFactor"]) >= e15._pf(a0["v3"]["profitFactor"])),
            f"profit factor E017 {e15._fmt(a0['E017']['profitFactor'], 3)} vs v3 {e15._fmt(a0['v3']['profitFactor'], 3)}"),
        4: (ev(lambda: a0["E017"]["maxDrawdown"] <= a0["v3"]["maxDrawdown"]),
            f"max drawdown E017 {a0['E017']['maxDrawdown']:.2f} vs v3 {a0['v3']['maxDrawdown']:.2f}"),
        5: (ev(lambda: (a0["E017"]["expectancy"] or 0) >= (a0["v3"]["expectancy"] or 0)),
            f"expectancy (resolved trades) E017 {e15._fmt(a0['E017']['expectancy'])} vs v3 {e15._fmt(a0['v3']['expectancy'])}"),
        6: (5 * nE >= 4 * nV and 5 * nE <= 6 * nV, f"trades E017 {nE} vs v3 {nV} (band 80-120 %)"),
        7: (not unresolved and better > worse,
            f"changed days {len(changed)}: better {better}, worse {worse}, ties {len(changed) - better - worse - len(unresolved)}"
            + (f"; unresolved {unresolved}" if unresolved else "")),
        8: (ne > 0 and nv > 0 and e15.cmp.compare_fractions(ke, ne, kv, nv) <= 0 and not missing,
            f"near at 60 min: E017 {ke}/{ne} (missing {me}) vs v3 {kv}/{nv} (missing {mv})"
            + (f"; missing on changed days {missing}" if missing else "")),
    }
    report["criteria"] = {k: {"pass": p, "detail": dt} for k, (p, dt) in crit.items()}
    if len(changed) < min_changed:
        verdict = "INSUFFICIENT"
    elif not unresolved and worse > better:
        verdict = "REJECTED"
    elif not base_unres and crit[1][0] is False:
        verdict = "REJECTED"
    elif all(p is True for p, _ in crit.values()):
        verdict = "PENDING_VALIDATION"
    else:
        verdict = "INCONCLUSIVE"
    report["verdict"] = verdict
    report["ok"] = True
    return report


# ---------------------------------------------------------------- render and CLI

_fmt, _table = e15._fmt, e15._table


def _pass(p):
    return "not evaluable" if p is None else ("yes" if p else "no")


def render_preview(pv):
    out = ["# E017 preview (development; candles with exact labels and entry identities; no P&L)", "", "## Checks", ""]
    out += _table(["Check", "Result", "Detail"], [list(c) for c in pv["checks"]])
    out += ["## Counts", ""]
    out += _table(["Count", "Value"], [[k, v] for k, v in pv["counts"].items()])
    out += _render_states(pv["states"]) + _render_mechanism(pv["identities"], pv["changed"])
    return "\n".join(out) + "\n"


def _render_states(states):
    out = ["## Momentum groups over window steps (total / scoring by the continuation rule of that trend)", ""]
    return out + _table(["Trend", "Group", "Steps", "Scoring steps"], [list(s) for s in states])


def _render_mechanism(ids, changed):
    out = ["## Changed days: entry identities (v3, remove-only, E017)", ""]
    rows = [[d, classify(ids["v3"][d], ids["e017"][d]), switch_note(ids["v3"][d], ids["e017"][d]) or "-",
             ids["v3"][d], ids["remove"][d], ids["e017"][d],
             "same" if ids["e017"][d] == ids["remove"][d] else "differs"] for d in changed]
    return out + (_table(["Date", "Class", "Side", "v3", "remove-only", "E017", "E017 vs remove-only"], rows) if rows else
                  ["None.", ""])


def render(rep):
    out = ["# E017 trend continuation vs v3 (development dates only)", "", "## Checks", ""]
    out += _table(["Check", "Result", "Detail"], [list(c) for c in rep["checks"]])
    out += [f"Checks: {'PASS' if rep['ok'] else 'FAIL'}", ""]
    if "preview" in rep:
        out += ["## Preview counts", ""]
        out += _table(["Count", "Value"], [[k, v] for k, v in rep["preview"]["counts"].items()])
        out += _render_states(rep["preview"]["states"])
        out += _render_mechanism(rep["identities"], rep["preview"]["changed"])
    if not rep["ok"]:
        out.append("A check failed: no P&L is read or shown.")
        return "\n".join(out) + "\n"
    out += [f"Entries at 10:00: v3 {rep['entriesAt10']['v3']}, E017 {rep['entriesAt10']['E017']}; 10:00 steps where "
            "each new rule is TRUE (E017 trace): " + ", ".join(f"{k} {v}" for k, v in rep["ruleTrueAt10"].items()), ""]
    out += ["## Momentum groups from the traced E017 run (total / scoring)", ""]
    out += _table(["Trend", "Group", "Steps", "Scoring steps"], [list(x) for x in rep["tracedStates"]])
    out += ["## Unresolved trades (every run and cell)", ""]
    out += (_table(["Arm", "Cell", "Date", "Entry"], [list(x) for x in rep["unresolvedTrades"]])
            if rep["unresolvedTrades"] else ["None.", ""])
    for c in CELLS:
        out += [f"## Pricing cell (entry, mark) = {c}" + (" (base)" if c == CELLS[0] else ""), ""]
        out += _table(["Arm", "Trades", "Unresolved", "Net P&L", "Win rate", "Avg win", "Avg loss", "Expectancy",
                       "Profit factor", "Max drawdown", "Max losing streak", "Exits", "By side (trades / net)"],
                      [[arm, x["trades"], x["unresolved"], _fmt(x["netPnl"]), _fmt(x["winRate"], 3), _fmt(x["avgWin"]),
                        _fmt(x["avgLoss"]), _fmt(x["expectancy"]), _fmt(x["profitFactor"], 3), _fmt(x["maxDrawdown"]),
                        x["maxLosingStreak"], ", ".join(f"{k} {n}" for k, n in sorted(x["exits"].items(), key=str)),
                        ", ".join(f"{s} {n} / {_fmt(p)}" for s, (n, p) in x["bySide"].items())]
                       for arm, x in rep["arms"][c].items()])
        out += ["Decomposition by class (removal = minus v3's original trades; addition = E017's trades):", ""]
        out += _table(["Class", "Days", "Removal", "Addition", "Sum"],
                      [[r["class"], r["days"], _fmt(r["removal"]), _fmt(r["addition"]), _fmt(r["sum"])]
                       for r in rep["byClass"][c]])
        out += ["Earlier entries by side (description only; the criteria are unchanged):", ""]
        out += _table(["Group", "Days", "Removal", "Addition", "Sum"],
                      [[r["group"], r["days"], _fmt(r["removal"]), _fmt(r["addition"]), _fmt(r["sum"])]
                       for r in rep["earlierSplit"][c]])
    a = rep["added"]
    out += ["## Added trades (base cell)", ""]
    out += (_table(["Date", "Entry", "Side", "Exit", "P&L"], [[x[0], x[1], x[2], x[3], _fmt(x[4])] for x in a["trades"]])
            if a["trades"] else ["None.", ""])
    share = a["share"] if isinstance(a["share"], str) else f"{a['share']:.3f}"
    out += [f"Added trades' contribution {_fmt(a['sum'])} of the total difference {_fmt(a['total'])}: share {share}", ""]
    out += ["## Changed days (base cell)", ""]
    out += _table(["Date", "Class", "Side", "v3 entry", "remove-only entry", "E017 entry", "v3 exit", "E017 exit",
                   "v3 P&L", "E017 P&L"],
                  [[r["date"], r["class"], r["side"] or "-", r["v3"], r["remove"], r["e017"], r["v3Exit"], r["e017Exit"], _fmt(r["v3Pnl"]),
                    _fmt(r["e017Pnl"])] for r in rep["changed"]])
    g = rep["guards"]
    out += ["## Path guards (base cell): events / observable / missing", ""]
    out += _table(["Guard", "v3", "E017"],
                  [["near the short strike at 60 min (<= 0.5 EM)", *("{}/{} (missing {})".format(*g["near60"][k])
                                                                       for k in ("v3", "E017"))],
                   ["in the money at the close", *("{}/{} (missing {})".format(*g["itm"][k]) for k in ("v3", "E017"))]])
    out += ["## Criteria (development, fixed before the run)", ""]
    out += _table(["#", "Pass", "Detail"], [[k, _pass(c["pass"]), c["detail"]] for k, c in rep["criteria"].items()])
    out.append(f"Verdict: **{rep['verdict']}**")
    return "\n".join(out) + "\n"


def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main(argv):
    p = argparse.ArgumentParser(prog="e017-trend-continuation.py", description=__doc__.split("\n")[0])
    p.add_argument("--preview", action="store_true")
    p.add_argument("--control", help="preview: the D015 baseline run")
    p.add_argument("--raw-dir")
    p.add_argument("--identities-out")
    p.add_argument("--baseline")
    p.add_argument("--identities")
    p.add_argument("--v3")
    p.add_argument("--e017")
    p.add_argument("--v3-cell", action="append", default=[])
    p.add_argument("--e017-cell", action="append", default=[])
    try:
        a = p.parse_args(argv)
    except SystemExit as err:
        return 0 if err.code == 0 else 2
    try:
        if a.preview:
            if not (a.control and a.raw_dir and a.identities_out):
                raise ValueError("--preview needs --control, --raw-dir and --identities-out")
            del d10.READ_DATES[:]
            pv = preview(_read(a.control), a.raw_dir)
            Path(a.identities_out).write_text(json.dumps(pv["identities"], indent=1), encoding="utf-8")
            text = render_preview(pv)
            text += f"\nRaw files read: {len(set(d10.READ_DATES))}, none after {DEV_LAST}: " \
                    f"{not [x for x in d10.READ_DATES if x > DEV_LAST]}\n"
            print(text)
            return 0 if pv["ok"] else 1
        if not all((a.baseline, a.raw_dir, a.identities, a.v3, a.e017)) or len(a.v3_cell) != 3 or len(a.e017_cell) != 3:
            raise ValueError("full mode needs --baseline, --raw-dir, --identities, --v3, --e017 and three of each cell")
        runs = {"v3": {None: _read(a.v3)}, "e017": {None: _read(a.e017)}}
        for arm, files in (("v3", a.v3_cell), ("e017", a.e017_cell)):
            for f in files:
                r = _read(f)
                ps = r["manifest"]["assumptions"].get("priceScenario")
                cell = None if ps is None else (ps["entryMultiplier"], ps["markMultiplier"])
                if cell not in CELLS[1:] or cell in runs[arm]:
                    raise ValueError(f"{f}: unexpected or duplicate price scenario {cell}")
                runs[arm][cell] = r
        rep = analyse(runs, _read(a.identities), _read(a.baseline), a.raw_dir, v3_config=_read(V3_CONFIG),
                      e017_config=_read(E017_CONFIG))
        print(render(rep))
        return 0 if rep["ok"] else 1
    except d10.ReadGuardError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError) as err:
        print(f"error: {type(err).__name__}: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
