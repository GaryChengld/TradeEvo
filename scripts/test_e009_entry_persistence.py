import contextlib
import copy
import importlib.util
import io
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

SCRIPT = Path(__file__).parent / "e009-entry-persistence.py"
CELLS = [0.6, 0.8, 1.2]
LABELS = {"control": (3, None, None), "9a": (5, 2, True), "9b": (6, 2, False)}


def load_module():
    spec = importlib.util.spec_from_file_location("e009_entry_persistence", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def shift(time, minutes):
    h, m, s = map(int, time.split(":"))
    total = h * 60 + m + minutes
    return f"{total // 60:02d}:{total % 60:02d}:{s:02d}"


def trade(day, time="11:00:00", side="CALL", em=100.0, init=0.7, d30=0.7, d60=0.8, d120=0.8,
          otm=True, pnl=10.0, breached=False, short=None, long=None):
    spx = 6800.0
    s = spx + init * em if side == "CALL" else spx - init * em
    s = s if short is None else short
    return {
        "date": day, "side": side, "entryTime": time, "shortStrike": s, "longStrike": s + 10 if long is None else long,
        "spxAtEntry": spx, "entryEmPts": em, "distanceAt30mEm": d30, "distanceAt60mEm": d60,
        "distanceAt120mEm": d120, "closeOtm": otm, "closeDistanceEm": 0.5 if otm else -0.1,
        "horizonBreached": breached, "horizonMaeEm": 0.4, "horizonMinDistanceEm": 0.3, "nearShortBarCount": 2,
        "netPnl": pnl, "exitReason": "TAKE_PROFIT", "shortDelta": 0.1,
    }


def day_list(start, n):
    d = date.fromisoformat(start)
    return [(d + timedelta(days=i)).isoformat() for i in range(n)]


def trace_for(trades, entry_start="10:00"):
    out = []
    for t in trades:
        direction = "BEAR_CALL" if t["side"] == "CALL" else "BULL_PUT"
        prev = shift(t["entryTime"], -5)
        out.append({"date": t["date"], "time": prev, "decision": "NO_TRADE", "side": None,
                    "reason": "PRE_WINDOW_CONFIRMATION" if prev < entry_start + ":00" else "AWAITING_CONFIRMATION",
                    "confirmation": {"confirmationCount": 1, "requiredConfirmationSteps": 2,
                                     "pendingEntryDirection": direction, "confirmationStatus": "PENDING",
                                     "confirmationResetReason": None}})
        out.append({"date": t["date"], "time": t["entryTime"], "decision": "OPEN", "side": t["side"],
                    "reason": None,
                    "confirmation": {"confirmationCount": 2, "requiredConfirmationSteps": 2,
                                     "pendingEntryDirection": direction, "confirmationStatus": "CONFIRMED",
                                     "confirmationResetReason": None}})
    return out


def make_run(label, trades, valid, scenario=None, commit="c1", dirty=False, data="d1", pricing="p1", trace=None):
    version, steps, pre = LABELS[label]
    settings = {"entryStart": "10:00", "entryEnd": "15:00", "stepMinutes": 5, "scoreThreshold": 5,
                "trace": scenario is None}
    if steps is not None:
        settings["entryConfirmationSteps"] = steps
        settings["entryConfirmationPreWindow"] = pre
    assumptions = {"pricingHash": pricing}
    if scenario is not None:
        settings["priceScenario"] = {"entryMultiplier": scenario, "markMultiplier": scenario}
        assumptions["priceScenario"] = {"entryMultiplier": scenario, "markMultiplier": scenario}
    traded = {t["date"] for t in trades}
    details = {"trades": copy.deepcopy(trades),
               "days": [{"date": d, "opened": d in traded} for d in valid]}
    if scenario is None and steps is not None:
        details["trace"] = trace_for(trades) if trace is None else trace
    elif scenario is None:
        details["trace"] = []
    return {"startDate": "2026-04-01", "endDate": "2026-11-24",
            "strategy": {"id": "s", "version": version, "settings": settings,
                         "rules": [{"name": "r1", "rule": "Compare", "params": {"value": 0}}]},
            "manifest": {"engineCommit": commit, "engineDirty": dirty, "dataHash": data, "assumptions": assumptions},
            "details": details}


def matrix(control, a, b, extra_days=0):
    """Control, [9a, 9b] and the nine cell runs for the given trade lists."""
    valid = sorted({t["date"] for t in control + a + b} | set(day_list("2026-04-01", 3 + extra_days))
                   | set(day_list("2026-09-01", 3)))
    runs = {"control": make_run("control", control, valid), "9a": make_run("9a", a, valid),
            "9b": make_run("9b", b, valid)}
    cells = []
    for label, trades in (("control", control), ("9a", a), ("9b", b)):
        for g in CELLS:
            cells.append(make_run(label, trades, valid, scenario=g))
    return runs["control"], [runs["9a"], runs["9b"]], cells


def delayed(trades, minutes=5):
    return [dict(t, entryTime=shift(t["entryTime"], minutes)) for t in trades]


def failed(report):
    return [name for name, ok, _ in report["checks"] if not ok]


def has_failed(report, fragment):
    return any(fragment in name for name in failed(report))


# criteria worlds ------------------------------------------------------------------------------

def dev_world(n=40, near=8, cand_d60=None, cand_otm=None, drop=(), init_c=0.7, init_k=0.7, ctrl_otm_false=3):
    """n control trades (the first `near` near the strike at 60 minutes) and a candidate 5 minutes later.

    `cand_d60` maps index -> candidate d60, `drop` lists control indexes without a candidate trade.
    """
    days = day_list("2026-04-01", n)
    cand_d60 = cand_d60 or {}
    cand_otm = cand_otm or {}
    control, cand = [], []
    for i, d in enumerate(days):
        d60 = 0.3 if i < near else 0.8
        otm = not (i >= n - ctrl_otm_false)
        control.append(trade(d, "11:00:00", d60=d60, otm=otm, init=init_c))
        if i not in drop:
            cand.append(trade(d, "11:05:00", d60=cand_d60.get(i, d60), otm=cand_otm.get(i, otm), init=init_k))
    return control, cand


def good_dev():
    """Every near trade becomes safe, everything else gets 0.1 EM better; PENDING_VALIDATION."""
    cand = {i: 0.9 for i in range(8)}
    cand.update({i: 0.9 for i in range(8, 37)})
    return dev_world(cand_d60=cand)


def verdict_of(control, cand, label="9a"):
    m = load_module()
    c, cands, cells = matrix(control, cand, cand)
    report = m.analyse(c, cands, cells)
    assert failed(report) == [], failed(report)
    return report, report["candidates"][label]


class ClassificationTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def test_matched_trade_with_delay(self):
        control = [trade("2026-04-01", "11:00:00")]
        cand = [trade("2026-04-01", "11:05:00")]
        report = self.m.analyse(*matrix(control, cand, cand))
        self.assertEqual(failed(report), [])
        dev = report["candidates"]["9a"]["dev"]
        self.assertEqual(dev["classes"], {"matched": 1, "removed": 0, "added": 0, "none": dev["classes"]["none"]})
        self.assertEqual(len(dev["matchedPairs"]), 1)
        self.assertEqual(dev["delays"], [5])
        self.assertEqual(dev["pairs"]["60"]["n"], 1)

    def test_added_trade_fails(self):
        control = [trade("2026-04-01", "11:00:00")]
        cand = [trade("2026-04-01", "11:05:00"), trade("2026-04-02", "11:05:00")]
        report = self.m.analyse(*matrix(control, cand, cand))
        self.assertTrue(has_failed(report, "no trade on a version 3 no-trade date"), failed(report))
        self.assertIsNone(report["candidates"]["9a"]["verdict"])

    def test_candidate_earlier_fails(self):
        control = [trade("2026-04-01", "11:00:00")]
        cand = [trade("2026-04-01", "10:55:00")]
        report = self.m.analyse(*matrix(control, cand, cand))
        self.assertTrue(has_failed(report, "not earlier than version 3"), failed(report))

    def test_nine_b_at_ten_fails(self):
        control = [trade("2026-04-01", "10:00:00")]
        a = [trade("2026-04-01", "10:00:00")]
        report = self.m.analyse(*matrix(control, a, a))  # 9b repeats the 10:00 entry
        self.assertTrue(has_failed(report, "9b has no"), failed(report))
        self.assertFalse(has_failed(report, "9a / 9b consistency"))
        # 9a at 10:00 with 9b at 10:05 is fine
        b = [trade("2026-04-01", "10:05:00")]
        report = self.m.analyse(*matrix(control, a, b))
        self.assertEqual(failed(report), [])

    def test_confirmation_trace_check(self):
        control = [trade("2026-04-01", "11:00:00")]
        cand = [trade("2026-04-01", "11:05:00")]

        def check(mutate):
            c, cands, cells = matrix(control, cand, cand)
            mutate(cands[0]["details"]["trace"])
            return self.m.analyse(c, cands, cells)

        self.assertFalse(has_failed(check(lambda tr: None), "confirmation"))
        # not CONFIRMED
        r = check(lambda tr: tr[1]["confirmation"].update(confirmationStatus="PENDING"))
        self.assertTrue(has_failed(r, "CONFIRMED"), failed(r))
        # previous step ineligible (count 0)
        r = check(lambda tr: tr[0]["confirmation"].update(confirmationCount=0))
        self.assertTrue(has_failed(r, "CONFIRMED"), failed(r))
        # previous step on the other side
        r = check(lambda tr: tr[0]["confirmation"].update(pendingEntryDirection="BULL_PUT"))
        self.assertTrue(has_failed(r, "CONFIRMED"), failed(r))
        # previous step 10 minutes earlier
        r = check(lambda tr: tr[0].update(time="10:55:00"))
        self.assertTrue(has_failed(r, "CONFIRMED"), failed(r))
        # previous step missing
        r = check(lambda tr: tr.pop(0))
        self.assertTrue(has_failed(r, "CONFIRMED"), failed(r))
        # a plain side name is accepted too
        r = check(lambda tr: tr[0]["confirmation"].update(pendingEntryDirection="CALL"))
        self.assertFalse(has_failed(r, "CONFIRMED"), failed(r))
        # no trace at all
        c, cands, cells = matrix(control, cand, cand)
        cands[1]["details"]["trace"] = []
        self.assertTrue(has_failed(self.m.analyse(c, cands, cells), "CONFIRMED"))

    def test_pricing_run_must_match_identity(self):
        control = [trade("2026-04-01", "11:00:00")]
        cand = [trade("2026-04-01", "11:05:00")]
        c, cands, cells = matrix(control, cand, cand)
        self.assertEqual(failed(self.m.analyse(c, cands, cells)), [])
        for mutate in (lambda run: run["details"]["trades"][0].update(shortStrike=6900.0),
                       lambda run: run["details"]["trades"][0].update(entryTime="11:10:00"),
                       lambda run: run["details"]["trades"][0].update(side="PUT"),
                       lambda run: run["details"].update(trades=[])):
            c, cands, cells = matrix(control, cand, cand)
            target = [r for r in cells if r["strategy"]["version"] == 6][0]
            mutate(target)
            r = self.m.analyse(c, cands, cells)
            self.assertTrue(has_failed(r, "matches its identity run"), failed(r))

    def test_nine_a_nine_b_consistency(self):
        control = [trade("2026-04-01", "11:00:00"), trade("2026-04-02", "10:00:00")]
        a = [trade("2026-04-01", "11:05:00"), trade("2026-04-02", "10:05:00")]
        b = [trade("2026-04-01", "11:05:00"), trade("2026-04-02", "10:05:00")]
        self.assertEqual(failed(self.m.analyse(*matrix(control, a, b))), [])
        # 9a opens at 11:05, 9b at 11:10: pre-window state leaked
        b2 = [trade("2026-04-01", "11:10:00"), trade("2026-04-02", "10:05:00")]
        r = self.m.analyse(*matrix(control, a, b2))
        self.assertTrue(has_failed(r, "9a / 9b consistency"), failed(r))
        # 9b flat where 9a trades
        r = self.m.analyse(*matrix(control, a, b[1:]))
        self.assertTrue(has_failed(r, "9a / 9b consistency"), failed(r))
        # a different strike alone is a difference
        b3 = [trade("2026-04-01", "11:05:00", short=6999.0), trade("2026-04-02", "10:05:00")]
        r = self.m.analyse(*matrix(control, a, b3))
        self.assertTrue(has_failed(r, "9a / 9b consistency"), failed(r))
        # statuses are never compared: different statuses with the same trades pass
        c, cands, cells = matrix(control, a, b)
        cands[0]["details"]["trace"][0]["confirmation"]["confirmationStatus"] = "PENDING"
        cands[1]["details"]["trace"][0]["confirmation"]["confirmationStatus"] = "RESET"
        cands[1]["details"]["trace"][0]["confirmation"]["confirmationCount"] = 1
        self.assertFalse(has_failed(self.m.analyse(c, cands, cells), "9a / 9b consistency"))
        # 9a opens at 10:00 on the day: no constraint on that day
        a4 = [trade("2026-04-01", "11:05:00"), trade("2026-04-02", "10:00:00")]
        r = self.m.analyse(*matrix(control, a4, b))
        self.assertFalse(has_failed(r, "9a / 9b consistency"), failed(r))
        # per cell: a difference only in a pricing cell is caught
        c, cands, cells = matrix(control, a, b)
        [r for r in cells if r["strategy"]["version"] == 6][0]["details"]["trades"].clear()
        r = self.m.analyse(c, cands, cells)
        self.assertTrue(has_failed(r, "9a / 9b consistency"), failed(r))

    def test_full_matrix_required_for_verdict(self):
        control, cand = good_dev()
        c, cands, cells = matrix(control, cand, cand)
        full = self.m.analyse(c, cands, cells)
        self.assertEqual(failed(full), [])
        self.assertEqual(full["candidates"]["9a"]["verdict"], "PENDING_VALIDATION")
        partial = self.m.analyse(c, cands, cells[:-1])
        self.assertTrue(has_failed(partial, "run matrix"), failed(partial))
        self.assertIsNone(partial["candidates"]["9a"]["verdict"])
        self.assertIsNone(partial["candidates"]["9b"]["verdict"])
        self.assertNotIn("Verdict: PENDING_VALIDATION", self.m.render(partial))
        # a duplicate cell, or one candidate only
        dup = self.m.analyse(c, cands, cells + [cells[0]])
        self.assertTrue(has_failed(dup, "run matrix"))
        one = self.m.analyse(c, cands[:1], [r for r in cells if r["strategy"]["version"] != 6])
        self.assertTrue(has_failed(one, "run matrix"))
        self.assertIsNone(one["candidates"]["9a"]["verdict"])

    def test_same_valid_dates_required(self):
        control = [trade("2026-04-01", "11:00:00")]
        cand = [trade("2026-04-01", "11:05:00")]
        c, cands, cells = matrix(control, cand, cand)
        cells[4]["details"]["days"].pop()
        r = self.m.analyse(c, cands, cells)
        self.assertTrue(has_failed(r, "same valid dates"), failed(r))
        c, cands, cells = matrix(control, cand, cand)
        cands[0]["details"]["days"].append({"date": "2026-05-30", "opened": False})
        self.assertTrue(has_failed(self.m.analyse(c, cands, cells), "same valid dates"))

    def test_full_period_and_day_counts(self):
        control = [trade("2026-04-01", "11:00:00")]
        cand = [trade("2026-04-01", "11:05:00")]
        c, cands, cells = matrix(control, cand, cand)
        ok = self.m.analyse(c, cands, cells, expect_dev_days=3, expect_ref_days=3)
        self.assertEqual(failed(ok), [])
        # every run shorter, but consistent: still fails
        c, cands, cells = matrix(control, cand, cand)
        for r in [c] + cands + cells:
            r["endDate"] = "2026-10-31"
        self.assertTrue(has_failed(self.m.analyse(c, cands, cells), "full backtest period"))
        c, cands, cells = matrix(control, cand, cand)
        cells[2]["startDate"] = "2026-04-02"
        self.assertTrue(has_failed(self.m.analyse(c, cands, cells), "full backtest period"))
        c, cands, cells = matrix(control, cand, cand)
        self.assertTrue(has_failed(self.m.analyse(c, cands, cells, expect_dev_days=95, expect_ref_days=51),
                                   "full backtest period"))
        self.assertTrue(has_failed(self.m.analyse(c, cands, cells, expect_dev_days=3, expect_ref_days=51),
                                   "full backtest period"))

    def test_reference_label_and_prerequisite(self):
        control, cand = good_dev()
        c, cands, cells = matrix(control, cand, cand)
        text = self.m.render(self.m.analyse(c, cands, cells))
        self.assertIn("informational — the reference period can only downgrade (see verdict)", text)
        self.assertIn("downgrade: no", text)
        self.assertIn("Prerequisite: compare the control with the archived version 3 run using "
                      "scripts/compare-diagnostic-runs.py", text)
        self.assertEqual(text.count("informational"), 2)

    def test_run_identity_checks(self):
        control = [trade("2026-04-01", "11:00:00")]
        cand = [trade("2026-04-01", "11:05:00")]
        for field, value, fragment in (("engineCommit", "c2", "commit"), ("engineDirty", True, "clean"),
                                       ("dataHash", "d2", "data hash"), ("dataHash", None, "data hash")):
            c, cands, cells = matrix(control, cand, cand)
            cells[3]["manifest"][field] = value
            r = self.m.analyse(c, cands, cells)
            self.assertTrue(has_failed(r, fragment), (field, failed(r)))
        c, cands, cells = matrix(control, cand, cand)
        cells[3]["manifest"]["assumptions"]["pricingHash"] = "p2"
        self.assertTrue(has_failed(self.m.analyse(c, cands, cells), "pricing hash"))
        # configs may differ only in the allowed keys
        c, cands, cells = matrix(control, cand, cand)
        cands[0]["strategy"]["settings"]["scoreThreshold"] = 6
        self.assertTrue(has_failed(self.m.analyse(c, cands, cells), "configs equal"))
        # 9a must be (2, true), 9b (2, false), the control without the keys
        c, cands, cells = matrix(control, cand, cand)
        cands[1]["strategy"]["settings"]["entryConfirmationPreWindow"] = True
        r = self.m.analyse(c, cands, cells)
        self.assertTrue(has_failed(r, "9a = (2, true)") or has_failed(r, "run matrix"), failed(r))
        c, cands, cells = matrix(control, cand, cand)
        c["strategy"]["settings"]["entryConfirmationSteps"] = 1
        self.assertTrue(failed(self.m.analyse(c, cands, cells)))


class CriteriaTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def crit(self, control, cand, n, period="dev"):
        report, cd = verdict_of(control, cand)
        return cd[period]["criteria"][n], cd["verdict"]

    def test_pending_validation_baseline(self):
        control, cand = good_dev()
        report, cd = verdict_of(control, cand)
        for n in range(1, 7):
            self.assertTrue(cd["dev"]["criteria"][n]["pass"], n)
        self.assertEqual(cd["verdict"], "PENDING_VALIDATION")
        self.assertEqual(report["candidates"]["9b"]["verdict"], "PENDING_VALIDATION")
        self.assertEqual(cd["dev"]["classes"]["matched"], 40)

    def test_criteria_and_verdicts(self):
        # criterion 1: equal is neither pass nor rejection
        control, cand = dev_world(cand_d60={i: 0.9 for i in range(8, 37)})
        c, v = self.crit(control, cand, 1)
        self.assertEqual((c["pass"], c["wrong"], v), (False, False, "INCONCLUSIVE"))  # 8/40 vs 8/40
        # criterion 1 strictly worse -> REJECTED
        control, cand = dev_world(cand_d60={i: 0.3 for i in range(8, 10)} | {i: 0.9 for i in range(10, 37)})
        c, v = self.crit(control, cand, 1)
        self.assertEqual((c["pass"], c["wrong"], v), (False, True, "REJECTED"))
        # criterion 1 uses exact fractions across different denominators: 8/40 vs 6/30 are equal
        control, cand = dev_world(drop=range(30, 40), cand_d60={i: 0.9 for i in (0, 1)})
        c, v = self.crit(control, cand, 1)
        self.assertEqual((c["pass"], c["wrong"]), (False, False))
        # criterion 2: more worse than better in EM -> REJECTED although criterion 1 passes
        control, cand = dev_world(cand_d60={**{i: 0.9 for i in range(8)}, **{i: 0.7 for i in range(8, 30)}})
        c2, v = self.crit(control, cand, 2)
        self.assertEqual((c2["pass"], c2["wrong"], v), (False, True, "REJECTED"))
        # criterion 2 tie in counts: neither pass nor wrong
        control, cand = dev_world(cand_d60={**{i: 0.9 for i in range(8)}, **{i: 0.7 for i in range(8, 16)}})
        c2, v = self.crit(control, cand, 2)
        self.assertEqual((c2["pass"], c2["wrong"], v), (False, False, "INCONCLUSIVE"))
        # criterion 2: better > worse but the median EM is not > 0
        control, cand = dev_world(cand_d60={**{i: 1.5 for i in range(8)}, **{i: 0.7 for i in range(8, 14)}})
        c2, v = self.crit(control, cand, 2)
        self.assertEqual((c2["pass"], c2["wrong"]), (False, False))
        self.assertGreater(c2["detail"].count("better 8"), 0)

    def test_criterion_2_points_median(self):
        control, cand = good_dev()
        # EM improves, but the points difference is negative for most pairs: larger EM on the control side
        for t in cand[:37]:
            t["entryEmPts"] = 1.0  # candidate points = distance * 1 against the control's * 100
        report, cd = verdict_of_loose(self.m, control, cand)
        c2 = cd["dev"]["criteria"][2]
        self.assertFalse(c2["pass"])
        self.assertFalse(c2["wrong"])

    def test_criterion_3_close_in_the_money(self):
        control, cand = good_dev()  # 3 / 40 in the money in both runs: equal passes
        c, v = self.crit(control, cand, 3)
        self.assertTrue(c["pass"])
        self.assertEqual(v, "PENDING_VALIDATION")
        # one more in the money: 4/40 > 3/40
        control, cand = good_dev()
        cand[0]["closeOtm"] = False
        c, v = self.crit(control, cand, 3)
        self.assertFalse(c["pass"])
        self.assertEqual(v, "INCONCLUSIVE")
        # fewer in the money passes
        control, cand = good_dev()
        cand[-1]["closeOtm"] = True
        c, _ = self.crit(control, cand, 3)
        self.assertTrue(c["pass"])

    def test_criterion_4_frequency(self):
        # 40 control trades: 30 kept passes, 29 fails; removed trades are the near ones so criterion 6 holds
        control, cand = dev_world(drop=range(0, 10), cand_d60={i: 0.9 for i in range(10, 37)})
        c, _ = self.crit(control, cand, 4)
        self.assertTrue(c["pass"], c)
        control, cand = dev_world(drop=range(0, 11), cand_d60={i: 0.9 for i in range(11, 37)})
        c, _ = self.crit(control, cand, 4)
        self.assertFalse(c["pass"], c)

    def test_criterion_5_initial_distance(self):
        control, cand = good_dev()
        for t in cand:
            t.update(trade(t["date"], t["entryTime"], init=0.75, d60=t["distanceAt60mEm"], otm=t["closeOtm"]))
        c, _ = self.crit(control, cand, 5)
        self.assertTrue(c["pass"], c)  # exactly 0.05
        control, cand = good_dev()
        for t in cand:
            t.update(trade(t["date"], t["entryTime"], init=0.76, d60=t["distanceAt60mEm"], otm=t["closeOtm"]))
        c, v = self.crit(control, cand, 5)
        self.assertFalse(c["pass"])
        self.assertEqual(v, "INCONCLUSIVE")

    def test_criterion_6_removed_trades(self):
        # 5 removed trades that are safe (not near) while the kept ones include near trades: removed rate 0 < kept
        control, cand = dev_world(near=8, drop=range(35, 40), cand_d60={i: 0.9 for i in range(0, 35)})
        c, v = self.crit(control, cand, 6)
        self.assertFalse(c["pass"], c)
        self.assertEqual(v, "INCONCLUSIVE")
        # 4 removed safe trades: not testable, does not block
        control, cand = dev_world(near=8, drop=range(36, 40), cand_d60={i: 0.9 for i in range(0, 36)})
        c, v = self.crit(control, cand, 6)
        self.assertTrue(c["pass"], c)
        self.assertIn("not testable", c["detail"])
        self.assertEqual(v, "PENDING_VALIDATION")
        # 5 removed, equal rate to kept (8/40 overall: kept near 3/35 vs removed 5/5? use 5 removed near)
        control, cand = dev_world(near=8, drop=range(0, 5), cand_d60={i: 0.9 for i in range(5, 37)})
        c, v = self.crit(control, cand, 6)
        self.assertTrue(c["pass"], c)
        # equal rates pass: kept 3/35 observed vs removed 3/35 is impossible with 5 trades, use 10 removed, near 2/10
        # and 6/30 kept (both 20 %)
        control, cand = dev_world(near=8, drop=[0, 1, 10, 11, 12, 13, 14, 15, 16, 17],
                                  cand_d60={i: 0.9 for i in range(2, 37)})
        c, _ = self.crit(control, cand, 6)
        self.assertTrue(c["pass"], c)

    def test_missing_data_inconclusive(self):
        control, cand = good_dev()
        for t in cand[:5]:
            t["distanceAt60mEm"] = None  # 32/37 = 86 % < 90 %
        report, cd = verdict_of_loose(self.m, control, cand)
        self.assertEqual(cd["verdict"], "INCONCLUSIVE")
        self.assertTrue(cd["dev"]["insufficient"])
        # exactly 90 %: 4 of 40 missing is allowed in the control run
        control, cand = dev_world(n=30, cand_d60={i: 0.9 for i in range(30)}, near=6)
        for t in cand[:3]:
            t["distanceAt60mEm"] = None  # 27/30 = 90 %
        report, cd = verdict_of_loose(self.m, control, cand)
        self.assertFalse(cd["dev"]["insufficient"])
        # fewer than 25 complete pairs
        control, cand = dev_world(n=24, near=4, cand_d60={i: 0.9 for i in range(24)})
        report, cd = verdict_of_loose(self.m, control, cand)
        self.assertEqual(cd["dev"]["pairs"]["60"]["n"], 24)
        self.assertEqual(cd["verdict"], "INCONCLUSIVE")

    def ref_world(self, ctrl_d60, cand_d60, em_pairs=None):
        """The good development world plus reference trades."""
        control, cand = good_dev()
        days = day_list("2026-09-01", len(ctrl_d60))
        for d, c60, k60 in zip(days, ctrl_d60, cand_d60):
            control.append(trade(d, "11:00:00", d60=c60))
            cand.append(trade(d, "11:05:00", d60=k60))
        return control, cand

    def test_reference_downgrade_and_mixed(self):
        # reference near-strike rate higher than the control's: 1/10 vs 2/10 -> INCONCLUSIVE
        control, cand = self.ref_world([0.3] + [0.8] * 9, [0.3, 0.3] + [0.9] * 8)
        _, cd = verdict_of_loose(self.m, control, cand)
        self.assertEqual(cd["verdict"], "INCONCLUSIVE")
        self.assertIn("near-strike", cd["downgrade"])
        # reference EM pairs worse more often than better, near rate not higher
        control, cand = self.ref_world([0.8] * 10, [0.7] * 6 + [0.9] * 4)
        _, cd = verdict_of_loose(self.m, control, cand)
        self.assertEqual(cd["verdict"], "INCONCLUSIVE")
        self.assertIn("60-minute", cd["downgrade"])
        # mixed: near-strike lower, pairs better more often, but a negative point median only is reported
        control, cand = self.ref_world([0.3, 0.3] + [0.8] * 8, [0.9, 0.9] + [0.9] * 3 + [0.8] * 5)
        for t in cand[-10:]:
            t["entryEmPts"] = 1.0
        _, cd = verdict_of_loose(self.m, control, cand)
        self.assertEqual(cd["verdict"], "PENDING_VALIDATION")
        self.assertLess(cd["ref"]["pairs"]["60"]["median_pts"], 0)
        # ties everywhere in the reference: stays pending
        control, cand = self.ref_world([0.8] * 10, [0.8] * 10)
        _, cd = verdict_of_loose(self.m, control, cand)
        self.assertEqual(cd["verdict"], "PENDING_VALIDATION")
        self.assertIsNone(cd["downgrade"])

    def test_removed_and_kept_table_uses_control_outcomes(self):
        control, cand = dev_world(near=8, drop=range(0, 5), cand_d60={i: 0.9 for i in range(5, 37)})
        _, cd = verdict_of_loose(self.m, control, cand)
        rk = cd["dev"]["removedKept"]
        self.assertEqual(rk["removed"]["n"], 5)
        self.assertEqual(rk["removed"]["near"], (5, 5))
        self.assertEqual(rk["kept"]["near"], (3, 35))
        self.assertEqual(rk["kept"]["n"], 35)


def verdict_of_loose(m, control, cand):
    c, cands, cells = matrix(control, cand, cand)
    report = m.analyse(c, cands, cells)
    return report, report["candidates"]["9a"]


class CliTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, obj):
        p = Path(self.tmp.name) / name
        p.write_text(json.dumps(obj), encoding="utf-8")
        return str(p)

    def run_main(self, args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.m.main(args)
        return code, out.getvalue(), err.getvalue()

    def files(self, control, cand, drop_cell=False):
        c, cands, cells = matrix(control, cand, cand)
        args = ["--control", self.write("c.json", c), "--candidate", self.write("a.json", cands[0]),
                "--candidate", self.write("b.json", cands[1])]
        for i, r in enumerate(cells[:-1] if drop_cell else cells):
            args += ["--cell", self.write(f"cell{i}.json", r)]
        return args

    def test_cli_exit_codes(self):
        control, cand = good_dev()
        args = self.files(control, cand)
        days = ["--expect-dev-days", "40", "--expect-ref-days", "3"]
        code, out, _ = self.run_main(args + days)
        self.assertEqual(code, 0, out)
        self.assertIn("Verdict 9a: PENDING_VALIDATION", out)
        self.assertIn("Verdict 9b: PENDING_VALIDATION", out)
        self.assertIn("Checks: PASS", out)
        # a failed check: exit 1, no verdict
        code, out, _ = self.run_main(self.files(control, cand, drop_cell=True) + days)
        self.assertEqual(code, 1)
        self.assertIn("Checks: FAIL", out)
        self.assertNotIn("Verdict 9a: PENDING", out)
        # usage and IO errors
        self.assertEqual(self.run_main([])[0], 2)
        self.assertEqual(self.run_main(["--control", args[1]])[0], 2)
        missing = str(Path(self.tmp.name) / "missing.json")
        self.assertEqual(self.run_main(["--control", missing, "--candidate", args[3]])[0], 2)
        bad = self.write("bad.json", {"strategy": {}})
        self.assertEqual(self.run_main(["--control", bad, "--candidate", args[3]])[0], 2)
        # a cell without priceScenario, and an identity file with one
        self.assertEqual(self.run_main(["--control", args[1], "--candidate", args[3], "--cell", args[1]])[0], 2)
        self.assertEqual(self.run_main(["--control", args[7], "--candidate", args[3]])[0], 2)


if __name__ == "__main__":
    unittest.main()
