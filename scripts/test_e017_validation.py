import contextlib
import copy
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("e017_validation", SCRIPTS / "e017-validation.py")
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)
e17 = m.e17

VALIDQ = {k: {"status": "VALID"} for k in ("spx", "vix", "add", "walls")}
EM = 50.0
CANDS = {"call": {"direction": "BEAR_CALL", "shortStrike": 6100.0, "longStrike": 6110.0, "price": 1.0},
         "put": {"direction": "BULL_PUT", "shortStrike": 5900.0, "longStrike": 5890.0, "price": 1.0}}
DAY_D, DAY_R = "2026-04-02", "2026-09-02"
UP = [("09:35", 6000), ("09:40", 6001), ("09:45", 6010), ("09:50", 6012), ("09:55", 6025), ("10:00", 6030)]
CELLS = m.CELLS
V3_CFG = {"id": "x", "version": 3, "strategyClass": "C", "dataset": "rawdata",
          "settings": {"scoreThreshold": 5, "slippage": 0.05, "trace": True,
                       "points": {"call-up-exhaustion": 2, "put-down-exhaustion": 2}},
          "rules": [{"name": "call-up-exhaustion", "rule": "All", "params": {}, "action": "SCORE_CALL"},
                    {"name": "put-down-exhaustion", "rule": "All", "params": {}, "action": "SCORE_PUT"}]}
V17_CFG = {"id": "x", "version": 17, "strategyClass": "C", "dataset": "rawdata",
           "settings": {"scoreThreshold": 5, "slippage": 0.05, "trace": True,
                        "points": {"call-down-continuation": 2, "put-up-continuation": 2}},
           "rules": [{"name": "call-down-continuation", "rule": "All", "params": {}, "action": "SCORE_CALL"},
                     {"name": "put-up-continuation", "rule": "All", "params": {}, "action": "SCORE_PUT"}]}


def configs():
    out = {}
    for arm, cfg in (("v3", V3_CFG), ("e017", V17_CFG)):
        for c in CELLS:
            x = copy.deepcopy(cfg)
            if c != CELLS[0]:
                x["settings"]["priceScenario"] = {"entryMultiplier": c[0], "markMultiplier": c[1]}
                x["settings"]["trace"] = False
            out[(arm, c)] = x
    return out


def write_raw(d, days=(DAY_D, DAY_R)):
    for date in days:
        cs = [{"t": t, "o": c, "h": c + 1, "l": c - 1, "c": c, "vwap": c} for t, c in UP]
        Path(d, f"{date}.json").write_text(json.dumps({"market_data": {"spx": {"candles_5m": cs}}}), encoding="utf-8")


def row(date, time, call, put, reason="BELOW_THRESHOLD", decision="NO_TRADE"):
    return {"date": date, "time": time, "decision": decision, "reason": reason, "side": None, "candidate": None,
            "callScore": call, "putScore": put, "quality": VALIDQ, "candidates": copy.deepcopy(CANDS),
            "facts": {"emDay": EM}, "ruleResults": {"call-up-exhaustion": "FALSE", "put-down-exhaustion": "FALSE"}}


def base_trace():
    out = []
    for d in (DAY_D, DAY_R):
        out += [row(d, "10:00:00", 0, 3), row(d, "10:05:00", 0, 5, reason=None, decision="OPEN")]
    return out


def trade(date, time, pnl=10.0, d60=1.0):
    c = CANDS["put"]
    return {"date": date, "entryTime": time, "side": "PUT", "shortStrike": c["shortStrike"], "longStrike": c["longStrike"],
            "netPnl": pnl, "distanceAt60mEm": d60, "closeOtm": True, "exitReason": "TAKE_PROFIT" if (pnl or 0) > 0
            else "STOP_LOSS", "entryFill": 1.0, "exitTime": "11:00:00", "spxAtEntry": 6030.0, "entryEmPts": 50.0}


def manifest(scen=None, commit="abc"):
    return {"engineCommit": commit, "engineDirty": False, "dataHash": "h", "closedDates": ["2026-04-04"],
            "missingDates": [], "assumptions": {"pricingHash": "p", "priceScenario": None if scen is None else
                                                 {"entryMultiplier": scen[0], "markMultiplier": scen[1]}}}


def run(cfg, trades, trace, start="2026-04-01", end="2026-11-24", cell=CELLS[0], commit="abc"):
    return {"runId": f"r{cfg['version']}{cell}", "status": "COMPLETED", "startDate": start, "endDate": end,
            "dataDates": [DAY_D, DAY_R], "strategy": copy.deepcopy(cfg),
            "manifest": manifest(None if cell == CELLS[0] else cell, commit), "details": {"trades": trades, "trace": trace}}


def java_traces(raw_dir):
    cand = m.Candles(raw_dir)
    v3, e = [], []
    for r in base_trace():
        f = cand.facts(r["date"], r["time"], EM)
        facts = dict(r["facts"], **({} if f is None else dict(zip(m.FACTS, f))))
        v3.append(dict(copy.deepcopy(r), facts=dict(facts)))
        x = copy.deepcopy(r)
        x["facts"] = dict(facts)
        x["ruleResults"] = {n: e17.expected_rule_result(s, facts) for s, n in e17.NEW_RULES.items()}
        x["callScore"], x["putScore"] = e17.adjusted_scores(r, facts, "e017")
        e.append(x)
    return v3, e


def fixture(d, v_pnl=(30.0, -50.0), e_pnl=(40.0, 20.0)):
    write_raw(d)
    v_tr = [trade(DAY_D, "10:05:00", v_pnl[0]), trade(DAY_R, "10:05:00", v_pnl[1])]
    e_tr = [trade(DAY_D, "10:00:00", e_pnl[0]), trade(DAY_R, "10:00:00", e_pnl[1])]
    v3t, e17t = java_traces(d)
    cfgs = configs()
    runs, dev = {}, {}
    for arm, trs, tr in (("v3", v_tr, v3t), ("e017", e_tr, e17t)):
        for c in CELLS:
            ts = copy.deepcopy(trs)
            runs[(arm, c)] = run(cfgs[(arm, c)], ts, tr if c == CELLS[0] else [], cell=c)
            dev[(arm, c)] = run(cfgs[(arm, c)], [t for t in copy.deepcopy(trs) if t["date"] <= "2026-08-31"], [],
                                end="2026-08-31", cell=c, commit=m.FREEZE_COMMIT)
    baseline = run(V3_CFG, copy.deepcopy(v_tr), base_trace())
    return runs, dev, baseline, cfgs


NOFREEZE = lambda commit: []


def stages(d, runs, dev, baseline, cfgs, freeze=NOFREEZE, expected=None):
    return m.stages_1_to_4(runs, dev, baseline, d, cfgs, freeze=freeze, dev_expected=expected or {})


class GuardTest(unittest.TestCase):

    def test_span_guard_and_fingerprint(self):
        with tempfile.TemporaryDirectory() as d:
            write_raw(d, ("2026-11-24", "2026-11-25"))
            m.CANDLE_SHA.clear()
            m.load_span(d, "2026-11-24")
            self.assertIn("2026-11-24", m.CANDLE_SHA)
            with self.assertRaises(m.d10.ReadGuardError):
                m.load_span(d, "2026-11-25")


class StagesTest(unittest.TestCase):

    def test_preview_passes_and_counts_per_period(self):
        with tempfile.TemporaryDirectory() as d:
            runs, dev, base, cfgs = fixture(d)
            rep, pv = stages(d, runs, dev, base, cfgs)
            self.assertTrue(rep["ok"], rep["checks"])
            self.assertEqual(pv["counts"]["reference"]["earlier"], 1)
            self.assertEqual(pv["counts"]["development"]["earlier"], 1)
            self.assertEqual(pv["counts"]["combined"]["v3 trades"], 2)

    def test_run_problems(self):
        with tempfile.TemporaryDirectory() as d:
            runs, dev, base, cfgs = fixture(d)
            runs[("e017", CELLS[2])]["dataDates"] = [DAY_D]
            self.assertFalse(stages(d, runs, dev, base, cfgs)[0]["ok"])
            runs, dev, base, cfgs = fixture(d)
            runs[("v3", CELLS[1])]["manifest"]["closedDates"] = []
            self.assertFalse(stages(d, runs, dev, base, cfgs)[0]["ok"])
            runs, dev, base, cfgs = fixture(d)
            runs[("v3", CELLS[1])]["status"] = "FAILED"
            self.assertFalse(stages(d, runs, dev, base, cfgs)[0]["ok"])
            runs, dev, base, cfgs = fixture(d)
            self.assertFalse(stages(d, runs, dev, base, cfgs, freeze=lambda c: ["changed"])[0]["ok"])

    def test_development_reproduction_layer_1(self):
        with tempfile.TemporaryDirectory() as d:
            runs, dev, base, cfgs = fixture(d)
            dev[("e017", CELLS[3])]["details"]["trades"][0]["entryTime"] = "10:05:00"
            rep, pv = stages(d, runs, dev, base, cfgs)
            self.assertFalse(rep["ok"])
            self.assertIsNone(pv)

    def test_dev_expectation_enforced(self):
        with tempfile.TemporaryDirectory() as d:
            runs, dev, base, cfgs = fixture(d)
            self.assertFalse(stages(d, runs, dev, base, cfgs, expected={"earlier": 2})[0]["ok"])

    def test_v3_parity_and_fact_parity(self):
        with tempfile.TemporaryDirectory() as d:
            runs, dev, base, cfgs = fixture(d)
            runs[("v3", CELLS[0])]["details"]["trace"][0]["facts"]["emDay"] = EM + 1
            self.assertFalse(stages(d, runs, dev, base, cfgs)[0]["ok"])
            runs, dev, base, cfgs = fixture(d)
            runs[("e017", CELLS[0])]["details"]["trace"][2]["facts"]["spxMom20mEm"] += 1e-6
            self.assertFalse(stages(d, runs, dev, base, cfgs)[0]["ok"])


class Raising(dict):
    KEYS = ("netPnl", "exitReason", "exitTime", "exitFill", "distanceAt60mEm", "closeOtm", "entryFill")

    def __getitem__(self, k):
        if k in self.KEYS:
            raise AssertionError(f"P&L field {k} read")
        return dict.__getitem__(self, k)

    def get(self, k, default=None):
        if k in self.KEYS:
            raise AssertionError(f"P&L field {k} read")
        return dict.get(self, k, default)


class NoPnlTest(unittest.TestCase):

    def test_preview_stages_read_no_pnl(self):
        with tempfile.TemporaryDirectory() as d:
            runs, dev, base, cfgs = fixture(d)
            for group in (runs, dev):
                for r in group.values():
                    r["details"]["trades"] = [Raising(x) for x in r["details"]["trades"]]
            base["details"]["trades"] = [Raising(x) for x in base["details"]["trades"]]
            rep, pv = stages(d, runs, dev, base, cfgs)
            self.assertTrue(rep["ok"], rep["checks"])
            c5 = m.stage5(runs, pv, rep["context"]["idsNew"], rep["context"]["eRows"])
            self.assertTrue(all(c[1] == "PASS" for c in c5))

    def test_development_runs_checked(self):
        with tempfile.TemporaryDirectory() as d:
            runs, dev, base, cfgs = fixture(d)
            dev[("v3", CELLS[1])]["manifest"]["engineCommit"] = "other"
            self.assertFalse(stages(d, runs, dev, base, cfgs)[0]["ok"])


class TailTest(unittest.TestCase):

    def rows(self, at1545, tail):
        out = {(DAY_R, "15:45:00"): {"decision": at1545}}
        for t, dec in tail:
            out[(DAY_R, t)] = {"decision": dec}
        return out

    def test_later_legal_close_accepted(self):
        self.assertEqual(m.tail_problems(self.rows("HOLD", [("15:50:00", "HOLD"), ("15:55:00", "CLOSE")]), {DAY_R}, "v17"), [])
        self.assertEqual(m.tail_problems(self.rows("HOLD", [("15:50:00", "HOLD")]), {DAY_R}, "v17"), [])   # unresolved

    def test_inconsistent_tail_refused(self):
        self.assertTrue(m.tail_problems(self.rows("HOLD", [("15:50:00", "HOLD")]), set(), "v17"))
        self.assertTrue(m.tail_problems(self.rows("NO_TRADE", [("15:50:00", "HOLD")]), {DAY_R}, "v17"))
        self.assertTrue(m.tail_problems(self.rows("HOLD", [("15:50:00", "CLOSE"), ("15:55:00", "HOLD")]), {DAY_R}, "v17"))
        self.assertTrue(m.tail_problems(self.rows("HOLD", [("15:50:00", "OPEN")]), {DAY_R}, "v17"))

    @staticmethod
    def plain(r, **kw):
        x = dict(copy.deepcopy(r), **kw)
        x["facts"] = {k: v for k, v in x["facts"].items() if k not in m.FACTS}
        return x

    def test_v17_tail_in_trace_stage(self):
        with tempfile.TemporaryDirectory() as d:
            runs, dev, base, cfgs = fixture(d)
            tr = runs[("e017", CELLS[0])]["details"]["trace"]
            tr.append(self.plain(tr[-1], time="15:45:00", decision="HOLD"))
            tr.append(self.plain(tr[-1], time="15:50:00", decision="CLOSE"))
            rep, _ = stages(d, runs, dev, base, cfgs)
            failed = [c for c in rep["checks"] if c[1] == "FAIL"]
            self.assertTrue(any("up to 15:45" in c[0] for c in failed))     # the 15:45 step is not in D015's head
            base["details"]["trace"].append(self.plain(base["details"]["trace"][-1], time="15:45:00",
                                                      decision="NO_TRADE"))
            runs[("v3", CELLS[0])]["details"]["trace"].append(
                self.plain(runs[("v3", CELLS[0])]["details"]["trace"][-1], time="15:45:00", decision="NO_TRADE"))
            rep, _ = stages(d, runs, dev, base, cfgs)
            self.assertTrue(rep["ok"], rep["checks"])


class ApprovalTest(unittest.TestCase):

    def test_preview_binding(self):
        with tempfile.TemporaryDirectory() as d:
            runs, dev, base, cfgs = fixture(d)
            paths = {"baseline": Path(d, "base.json"), "runs": {}, "devRuns": {}}
            paths["baseline"].write_text(json.dumps(base), encoding="utf-8")
            for k, r in runs.items():
                paths["runs"][k] = Path(d, f"run-{k[0]}-{k[1]}.json")
                paths["runs"][k].write_text(json.dumps(r), encoding="utf-8")
            for k, r in dev.items():
                paths["devRuns"][k] = Path(d, f"dev-{k[0]}-{k[1]}.json")
                paths["devRuns"][k].write_text(json.dumps(r), encoding="utf-8")
            m.CANDLE_SHA.clear()
            rep, pv = stages(d, runs, dev, base, cfgs)
            doc = m.preview_document(rep, pv, paths, runs)
            pfile = Path(d, "preview.json")
            pfile.write_text(json.dumps(doc), encoding="utf-8")
            sha = m.sha256(pfile)
            self.assertEqual(m.approval_problems(pfile, sha, paths)[0], [])
            self.assertTrue(m.approval_problems(pfile, "0" * 64, paths)[0])
            paths["runs"][("e017", CELLS[1])].write_text(json.dumps(dict(runs[("e017", CELLS[1])], runId="x")),
                                                         encoding="utf-8")
            self.assertTrue(m.approval_problems(pfile, sha, paths)[0])


class ScoreTest(unittest.TestCase):

    def test_stage5_6_and_periods(self):
        with tempfile.TemporaryDirectory() as d:
            runs, dev, base, cfgs = fixture(d)
            rep, pv = stages(d, runs, dev, base, cfgs)
            c5 = m.stage5(runs, pv, rep["context"]["idsNew"], rep["context"]["eRows"])
            self.assertTrue(all(c[1] == "PASS" for c in c5), c5)
            c6 = m.stage6(runs, dev, base, pv)
            self.assertTrue(all(c[1] == "PASS" for c in c6), c6)
            periods = m.score_periods(runs, pv["identities"], pv)
            self.assertEqual(periods["reference"]["validation"], "INSUFFICIENT")        # 1 changed day, 1 v3 trade
            self.assertEqual(periods["reference"]["arms"][CELLS[0]]["v3"]["netPnl"], -50.0)
            self.assertEqual(periods["development"]["arms"][CELLS[0]]["v3"]["netPnl"], 30.0)
            self.assertEqual(periods["combined"]["arms"][CELLS[0]]["E017"]["netPnl"], 60.0)
            self.assertIn("Reference verdict", m.render_score(dict(checks=[], ok=True, periods=periods)))

    def test_stage6_development_layer_2(self):
        with tempfile.TemporaryDirectory() as d:
            runs, dev, base, cfgs = fixture(d)
            rep, pv = stages(d, runs, dev, base, cfgs)
            dev[("v3", CELLS[2])]["details"]["trades"][0]["netPnl"] = 31.0
            self.assertTrue(any(c[1] == "FAIL" for c in m.stage6(runs, dev, base, pv)))

    def test_reference_verdict_rows(self):
        self.assertEqual(m.reference_verdict("REJECTED", 25), "NOT VALIDATED")
        self.assertEqual(m.reference_verdict("PENDING_VALIDATION", 20), "VALIDATED (reference)")
        self.assertEqual(m.reference_verdict("PENDING_VALIDATION", 19), "INSUFFICIENT")
        self.assertEqual(m.reference_verdict("INCONCLUSIVE", 30), "INCONCLUSIVE")
        self.assertEqual(m.reference_verdict("INSUFFICIENT", 30), "INSUFFICIENT")

    def test_per_period_drawdown(self):
        with tempfile.TemporaryDirectory() as d:
            runs, dev, base, cfgs = fixture(d)
            rep, pv = stages(d, runs, dev, base, cfgs)
            periods = m.score_periods(runs, pv["identities"], pv)
            dd = {k: periods[k]["arms"][CELLS[0]]["v3"]["maxDrawdown"] for k in periods}
            self.assertEqual(dd, {"development": 0.0, "reference": 50.0, "combined": 50.0})


class TimingTest(unittest.TestCase):

    def test_groups_distance_spearman(self):
        self.assertEqual(m.shift_group(["10:05:00", "PUT", 1, 2], ["10:05:00", "CALL", 3, 4]), "zero shift")
        self.assertEqual(m.shift_group(["12:05:00", "PUT", 1, 2], ["10:00:00", "PUT", 1, 2]), "earlier by more than 60 min")
        self.assertEqual(m.shift_group(["10:30:00", "PUT", 1, 2], ["10:00:00", "PUT", 1, 2]), "earlier by up to 60 min")
        self.assertEqual(m.shift_group(None, ["10:00:00", "PUT", 1, 2]), "added")
        self.assertTrue(m.zero_shift(["10:05:00", "PUT", 1, 2], ["10:05:00", "CALL", 3, 4]))
        call = {"side": "CALL", "shortStrike": 6100.0, "spxAtEntry": 6000.0, "entryEmPts": 50.0}
        put = {"side": "PUT", "shortStrike": 5900.0, "spxAtEntry": 6000.0, "entryEmPts": 40.0}
        self.assertEqual((m.distance_em(call), m.distance_em(put)), (2.0, 2.5))
        self.assertIsNone(m.distance_em({"side": "PUT"}))
        self.assertIsNone(m.spearman([1, 2], [1, 2]))
        self.assertIsNone(m.spearman([1, 1, 1], [1, 2, 3]))
        self.assertAlmostEqual(m.spearman([1, 2, 3], [3, 2, 1]), -1.0)

    def test_unknown_counts_as_no_points(self):
        ids = {"v3": {DAY_R: ["10:05:00", "PUT", 5900.0, 5890.0]}, "e017": {DAY_R: ["10:00:00", "PUT", 5900.0, 5890.0]},
               "remove": {DAY_R: None}, "devDates": [DAY_R]}
        runs_p = {"v3": {None: {"details": {"trades": [trade(DAY_R, "10:05:00")]}}},
                  "e017": {None: {"details": {"trades": [trade(DAY_R, "10:00:00")]}}}}
        trace = [{"date": DAY_R, "time": "10:00:00", "ruleResults": {"put-up-continuation": "UNKNOWN"}}]
        t = m.timing_analysis(runs_p, ids, trace)
        self.assertIs(t["rows"][0]["scored"], False)

    def test_win_loss(self):
        self.assertEqual(m.win_loss({"avgWin": 40.0, "avgLoss": -80.0}), 0.5)
        self.assertIsNone(m.win_loss({"avgWin": None, "avgLoss": -1.0}))


class ScoreGateTest(unittest.TestCase):

    def test_score_stops_on_changed_input_before_pnl(self):
        with tempfile.TemporaryDirectory() as d:
            runs, dev, base, cfgs = fixture(d)
            files = {}
            for name, obj in [("base", base)] + [(f"run{i}", r) for i, r in enumerate(runs.values())] + \
                    [(f"dev{i}", r) for i, r in enumerate(dev.values())]:
                files[name] = Path(d, f"{name}.json")
                files[name].write_text(json.dumps(obj), encoding="utf-8")
            pfile = Path(d, "preview.json")
            pfile.write_text(json.dumps({"inputs": {"baseline": {"sha256": m.sha256(files["base"])}, "runs": {},
                                                    "devRuns": {}, "candles": {}}}), encoding="utf-8")
            args = ["--score", "--baseline", str(files["base"]), "--raw-dir", d, "--preview", str(pfile)]
            args += sum((["--run", str(files[f"run{i}"])] for i in range(8)), [])
            args += sum((["--dev-run", str(files[f"dev{i}"])] for i in range(8)), [])
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(m.main(args + ["--approved-sha", "0" * 64]), 1)
                self.assertEqual(m.main(args + ["--approved-sha", m.sha256(pfile)]), 1)   # run fingerprints missing
            self.assertNotIn("Net P&L", out.getvalue())
            self.assertIn("approved preview", out.getvalue())


class CliTest(unittest.TestCase):

    def test_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(m.main(["--help"]), 0)
            self.assertEqual(m.main(["--baseline", "x"]), 2)
            self.assertEqual(m.main(["--preview-reference", "--score", "--baseline", "x", "--raw-dir", "y"]), 2)


if __name__ == "__main__":
    unittest.main()
