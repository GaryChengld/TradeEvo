import importlib.util
import json
import math
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

SCRIPTS = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("m009_expansion_gate", SCRIPTS / "m009-expansion-gate.py")
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)
m8 = m.m8

EM = 50.0


def hm(text):
    h, mi = text.split(":")
    return int(h) * 3600 + int(mi) * 60


def write_range_day(d, date, rng):
    """Candles 09:35..12:00: the first bar spans 6000 +- rng / 2, the others are flat at 6000 (vwap included)."""
    candles = []
    x = hm("09:35")
    while x <= hm("12:00"):
        label = f"{x // 3600:02d}:{x % 3600 // 60:02d}"
        first = x == hm("09:35")
        candles.append({"t": label, "o": 6000.0, "h": 6000.0 + (rng / 2 if first else 0),
                        "l": 6000.0 - (rng / 2 if first else 0), "c": 6000.0, "vwap": 6000.0})
        x += 300
    Path(d, f"{date}.json").write_text(json.dumps({"market_data": {"spx": {"candles_5m": candles}}}),
                                       encoding="utf-8")


def range_for(range_em, time="10:00"):
    """The bar range that gives rangeEm at T with F = 09:35."""
    return range_em * EM * math.sqrt((hm(time) - hm("09:35")) / 60 / 390)


def open_row(date, time="10:00", vix_change=0.5, em=EM, side="BEAR_CALL"):
    f = {}
    if em is not None:
        f["emDay"] = em
    if vix_change is not None:
        f["vixChange"] = vix_change
    return {"date": date, "time": time + ":00", "decision": "OPEN", "side": side, "facts": f, "ruleResults": {}}


def no_trade(date, time="10:05"):
    return {"date": date, "time": time + ":00", "decision": "NO_TRADE", "facts": {"emDay": EM}, "ruleResults": {}}


class NoTrades(dict):
    """A details dict whose trades raise on access (the count must never read them)."""

    def __getitem__(self, k):
        if k == "trades":
            raise AssertionError("the count read details.trades")
        return super().__getitem__(k)

    def get(self, k, default=None):
        if k == "trades":
            raise AssertionError("the count read details.trades")
        return super().get(k, default)


def baseline(rows):
    return {"details": NoTrades(trace=rows), "dataDates": sorted({r["date"] for r in rows})}


class GateTruthTest(unittest.TestCase):
    def test_gate_truth_boundaries(self):
        self.assertEqual(m.gate_truth({"rangeEm": 1.6, "vixChange": 0.01}, "E019"), "TRUE")
        self.assertEqual(m.gate_truth({"rangeEm": 1.6, "vixChange": 0.0}, "E019"), "FALSE")
        self.assertEqual(m.gate_truth({"rangeEm": 1.5999999, "vixChange": 0.5}, "E019"), "FALSE")
        self.assertEqual(m.gate_truth({"rangeEm": 2.0}, "E019"), "UNKNOWN")
        self.assertEqual(m.gate_truth({"rangeEm": 2.0, "vixChange": None}, "A2"), "UNKNOWN")
        self.assertEqual(m.gate_truth({"rangeEm": 2.0}, "A1"), "TRUE")
        self.assertEqual(m.gate_truth({"rangeEm": 1.6}, "A1"), "TRUE")
        self.assertEqual(m.gate_truth({"vixChange": 0.0}, "A2"), "FALSE")
        self.assertEqual(m.KAPPA, Decimal("1.6"))

    def test_kleene_and(self):
        self.assertEqual(m.gate_truth({"rangeEm": 1.0}, "E019"), "FALSE")
        self.assertEqual(m.gate_truth({"vixChange": -0.1}, "E019"), "FALSE")
        self.assertEqual(m.gate_truth({}, "E019"), "UNKNOWN")


class EntryFactsTest(unittest.TestCase):
    def setUp(self):
        m8.CANDLE_SHA.clear()

    def test_range_uses_the_first_valid_bar_0935(self):
        with tempfile.TemporaryDirectory() as d:
            write_range_day(d, "2026-05-04", 30.0)
            idx = m8.load_ohlc(d, "2026-05-04")
            f = m.entry_facts(open_row("2026-05-04", vix_change=0.25), idx)
            self.assertAlmostEqual(f["rangeEm"], 30.0 / (EM * math.sqrt(25 / 390)), places=12)
            self.assertEqual(f["vixChange"], 0.25)

    def test_an_invalid_em_day_or_a_missing_vix_change_is_none(self):
        with tempfile.TemporaryDirectory() as d:
            write_range_day(d, "2026-05-04", 30.0)
            idx = m8.load_ohlc(d, "2026-05-04")
            self.assertIsNone(m.entry_facts(open_row("2026-05-04", em=None), idx)["rangeEm"])
            self.assertIsNone(m.entry_facts(open_row("2026-05-04", vix_change=None), idx)["vixChange"])
            self.assertIsNone(m.entry_facts(open_row("2026-05-04", vix_change=float("nan")), idx)["vixChange"])


class CountTest(unittest.TestCase):
    def setUp(self):
        m8.CANDLE_SHA.clear()
        m8.READ_DATES.clear()

    def run_count(self, days):
        """days: [(date, rangeEm, row kwargs)]; writes the candle files and counts."""
        with tempfile.TemporaryDirectory() as d:
            rows = []
            for date, range_em, kw in days:
                write_range_day(d, date, range_for(range_em))
                rows += [open_row(date, **kw), no_trade(date)]
            return m.count(baseline(rows), d)

    def test_count_only_reads_open_rows_and_never_the_trades(self):
        doc = self.run_count([("2026-05-04", 2.0, {}), ("2026-09-15", 1.0, {})])
        self.assertEqual([(e["date"], e["time"]) for e in doc["entries"]],
                         [("2026-05-04", "10:00:00"), ("2026-09-15", "10:00:00")])
        self.assertEqual(sorted(m8.READ_DATES), ["2026-05-04", "2026-09-15"])

    def test_removed_by_label_and_period(self):
        doc = self.run_count([("2026-05-04", 2.0, {"vix_change": 0.5}),     # E019, A1, A2
                              ("2026-06-01", 2.0, {"vix_change": -0.5}),    # A1 only
                              ("2026-09-15", 1.0, {"vix_change": 0.5})])    # A2 only
        dates = {lab: {p: [e["date"] for e in doc["removed"][lab][p]] for p in m.PERIODS} for lab in m.GATED}
        self.assertEqual(dates["E019"], {"development": ["2026-05-04"], "reference": [], "combined": ["2026-05-04"]})
        self.assertEqual(dates["A1"]["combined"], ["2026-05-04", "2026-06-01"])
        self.assertEqual(dates["A2"]["combined"], ["2026-05-04", "2026-09-15"])
        self.assertEqual(dates["A2"]["reference"], ["2026-09-15"])

    def test_count_band_stops(self):
        self.assertEqual(len(m.count_stops(111, 5, 0)), 1)
        self.assertEqual(len(m.count_stops(111, 23, 0)), 1)
        self.assertEqual(m.count_stops(111, 6, 0), [])
        self.assertEqual(m.count_stops(111, 22, 11), [])
        self.assertEqual(len(m.count_stops(111, 12, 12)), 1)
        self.assertEqual(len(m.count_stops(110, 12, 0)), 1)
        self.assertEqual(m.DENOMINATOR, 111)
        self.assertEqual(m.BAND, (6, 22))
        self.assertEqual(m.MISSING_MAX, 11)

    def test_a_small_count_is_stopped_by_the_denominator(self):
        doc = self.run_count([("2026-05-04", 2.0, {})])
        self.assertTrue(any("111" in s for s in doc["stops"]))

    def test_unknown_entries_are_not_removed(self):
        doc = self.run_count([("2026-05-04", 2.0, {"em": None})])
        e = doc["entries"][0]
        self.assertIsNone(e["rangeEm"])
        self.assertTrue(e["missing"])
        self.assertEqual(e["rule"], {"E019": "UNKNOWN", "A1": "UNKNOWN", "A2": "TRUE"})
        self.assertEqual(doc["removed"]["E019"]["combined"], [])
        self.assertEqual([x["date"] for x in doc["missing"]["combined"]], ["2026-05-04"])

    def test_small_range_with_missing_vix_change_is_missing_but_rule_false(self):
        doc = self.run_count([("2026-05-04", 1.2, {"vix_change": None})])
        e = doc["entries"][0]
        self.assertAlmostEqual(e["rangeEm"], 1.2, places=9)
        self.assertIsNone(e["vixChange"])
        self.assertTrue(e["missing"])
        self.assertEqual(e["rule"]["E019"], "FALSE")
        self.assertEqual(doc["removed"]["E019"]["combined"], [])
        self.assertEqual([x["date"] for x in doc["missing"]["combined"]], ["2026-05-04"])
        self.assertEqual([x["date"] for x in doc["missing"]["development"]], ["2026-05-04"])
        self.assertEqual(doc["missing"]["reference"], [])

    def test_pricing_models_file_is_fingerprinted(self):
        doc = self.run_count([("2026-05-04", 2.0, {})])
        files = doc["fingerprints"]["repo"]["files"]
        self.assertIn("config/pricing-models.json", files)
        self.assertIn("scripts/m009-expansion-gate.py", files)
        self.assertIn("scripts/m008-modular-architecture.py", files)
        self.assertIn("strategies/odte-spx-credit-spread/experiments/E019/v19-A2-a1.0-b0.6.json", files)
        self.assertIn("strategies/odte-spx-credit-spread/experiments/E004/a0.6-b0.6.json", files)
        self.assertEqual(len(m.CONFIG_FILES), 16)
        self.assertIn("2026-05-04", doc["fingerprints"]["candles"])

    def test_the_report_shows_boundary_values_unrounded(self):
        doc = self.run_count([("2026-05-04", 1.59996, {"vix_change": None})])
        md = m.render_count(doc)
        self.assertIn(repr(doc["entries"][0]["rangeEm"]), md)
        self.assertNotIn("1.6000 ", md)

    def test_seal_guard(self):
        with tempfile.TemporaryDirectory() as d:
            write_range_day(d, "2026-11-25", 30.0)
            rows = [open_row("2026-05-04"), open_row("2026-11-25")]
            write_range_day(d, "2026-05-04", 30.0)
            with self.assertRaises(m8.d10.ReadGuardError):
                m.count(baseline(rows), d)
            self.assertNotIn("2026-11-25", m8.READ_DATES)


class CliTest(unittest.TestCase):
    def setUp(self):
        m8.CANDLE_SHA.clear()
        m8.READ_DATES.clear()

    def test_outputs_are_create_only(self):
        with tempfile.TemporaryDirectory() as d:
            write_range_day(d, "2026-05-04", 30.0)
            base = Path(d, "base.json")
            base.write_text(json.dumps({"details": {"trace": [open_row("2026-05-04")]},
                                        "dataDates": ["2026-05-04"]}), encoding="utf-8")
            prefix = str(Path(d, "count"))
            Path(prefix + ".json").write_text("first", encoding="utf-8")
            code = m.main(["--count", "--baseline", str(base), "--raw-dir", d, "--out", prefix])
            self.assertEqual(code, 2)
            self.assertEqual(Path(prefix + ".json").read_text(encoding="utf-8"), "first")
            self.assertFalse(Path(prefix + ".md").exists())

    def test_count_writes_json_and_md_and_exits_3_on_a_stop(self):
        with tempfile.TemporaryDirectory() as d:
            write_range_day(d, "2026-05-04", 30.0)
            base = Path(d, "base.json")
            base.write_text(json.dumps({"details": {"trace": [open_row("2026-05-04")]},
                                        "dataDates": ["2026-05-04"]}), encoding="utf-8")
            prefix = str(Path(d, "count"))
            code = m.main(["--count", "--baseline", str(base), "--raw-dir", d, "--out", prefix])
            self.assertEqual(code, 3)  # 1 entry, not 111
            doc = json.loads(Path(prefix + ".json").read_text(encoding="utf-8"))
            self.assertEqual(doc["denominator"], 1)
            md = Path(prefix + ".md").read_text(encoding="utf-8")
            self.assertIn(m8.sha256(prefix + ".json"), md)
            self.assertIn("either fact missing", md)


# ---------------------------------------------------------------- Task 4: check-commit and full mode

import copy  # noqa: E402

REPO = SCRIPTS.parent
CANDS = {"call": {"direction": "BEAR_CALL", "shortStrike": 6100.0, "longStrike": 6110.0, "price": 1.0},
         "put": {"direction": "BULL_PUT", "shortStrike": 5900.0, "longStrike": 5890.0, "price": 1.0}}
VALIDQ = {k: {"status": "VALID"} for k in ("spx", "vix", "add", "walls")}
# date -> (rangeEm at 10:00, vixChange): E019 removes D1 and D3, A1 the same, A2 D1, D2 and D3.
WORLD_DAYS = {"2026-04-02": (2.0, 0.5), "2026-05-04": (1.0, 0.5), "2026-09-02": (2.0, 0.5),
              "2026-09-15": (1.0, -0.5)}
V3_PNL = {"2026-04-02": -30.0, "2026-05-04": 12.0, "2026-09-02": -20.0, "2026-09-15": 8.0}


def times():
    return [f"{h:02d}:{mi:02d}:00" for h in range(10, 16) for mi in range(0, 60, 5) if (h, mi) <= (15, 45)]


def write_world_day(d, date, range_em):
    """Candles 09:35..15:55: the first bar spans the range that gives range_em at 10:00, the others are flat."""
    rng = range_for(range_em)
    candles = []
    for x in range(hm("09:35"), hm("15:55") + 1, 300):
        first = x == hm("09:35")
        candles.append({"t": f"{x // 3600:02d}:{x % 3600 // 60:02d}", "o": 6000.0,
                        "h": 6000.0 + (rng / 2 if first else 0), "l": 6000.0 - (rng / 2 if first else 0),
                        "c": 6000.0, "vwap": 6000.0})
    Path(d, f"{date}.json").write_text(json.dumps({"market_data": {"spx": {"candles_5m": candles}}}),
                                       encoding="utf-8")


def d015_row(date, time, vix_change):
    opening = time == "10:00:00"
    return {"date": date, "time": time, "decision": "OPEN" if opening else "HOLD", "reason": None,
            "side": "BEAR_CALL" if opening else None, "candidate": copy.deepcopy(CANDS["call"]) if opening else None,
            "callScore": 6, "putScore": 2, "quality": copy.deepcopy(VALIDQ), "candidates": copy.deepcopy(CANDS),
            "facts": {"emDay": EM, "vixChange": vix_change, "spxVsVwapPct": 0.0}, "ruleResults": {"c": "TRUE"},
            "warnings": ["model"], "markPrice": None if opening else 0.5}


def w_trade(date, pnl):
    c = CANDS["call"]
    return {"date": date, "entryTime": "10:00:00", "side": "BEAR_CALL", "shortStrike": c["shortStrike"],
            "longStrike": c["longStrike"], "entryFill": 0.95, "exitTime": "15:45:00", "exitReason": "TIME",
            "netPnl": pnl, "distanceAt60mEm": 1.0, "closeOtm": True, "ruleResults": {"c": "TRUE"},
            "entryFacts": {"emDay": EM}}


class World:
    """Four days, two per period. v3 sells the call at 10:00 each day; E019 and A1 remove D1 and D3, A2 also D2."""

    def __init__(self, tmp, days=None, pnl=None):
        self.days = days or WORLD_DAYS
        self.pnl = pnl or V3_PNL
        self.tmp = Path(tmp)
        self.raw = self.tmp / "raw"
        self.raw.mkdir()
        m8.CANDLE_SHA.clear()
        m8.READ_DATES.clear()
        trace, trades = [], []
        for date, (range_em, vc) in self.days.items():
            write_world_day(self.raw, date, range_em)
            trace += [d015_row(date, t, vc) for t in times()]
            trades.append(w_trade(date, self.pnl[date]))
        dates = sorted(self.days)
        b = {"dataDates": dates, "strategy": json.loads((REPO / m.CONFIG_FILES[("v3", "1-1")]).read_text("utf-8")),
             "details": {"trace": trace, "trades": trades, "dataErrors": []},
             "manifest": {"engineCommit": "1335c26", "engineDirty": False, "dataHash": "dh",
                          "dataFiles": [{"date": d, "sha256": "c-" + d} for d in dates], "closedDates": [],
                          "missingDates": [], "assumptions": {"pricingHash": "ph"}}}
        self.baseline = b
        self.baseline_path = self.tmp / "d015.json"
        self.baseline_path.write_text(json.dumps(b), encoding="utf-8")
        saved = (m.DENOMINATOR, m.BAND)
        m.DENOMINATOR, m.BAND = len(self.days), (0, 22)
        try:
            self.doc = m.count(b, self.raw, self.baseline_path)
        finally:
            m.DENOMINATOR, m.BAND = saved
        assert not self.doc["stops"], self.doc["stops"]
        self.count_path = self.tmp / "count.json"
        self.count_path.write_text(json.dumps(self.doc, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        self.sha = m8.sha256(self.count_path)
        self.v3_trace = self.make_v3_trace()
        self.runs = {(lab, cell): self.run(lab, cell) for lab in m.LABELS for cell in m.CELL_NAMES}

    def removed(self, label):
        return {e["date"] for e in self.doc["removed"][label]["combined"]} if label != "v3" else set()

    def make_v3_trace(self):
        out = []
        for b in self.baseline["details"]["trace"]:
            r = copy.deepcopy(b)
            f = m8.e17.momentum(m8.e17v.load_span(self.raw, r["date"]), m8.e17.sec(r["time"]), EM)
            if f:
                r["facts"].update(dict(zip(m8.e17.FACTS, f)))
            out.append(r)
        return out

    def gated_trace(self, label):
        out, gone = [], self.removed(label)
        for b in self.v3_trace:
            r = copy.deepcopy(b)
            idx = m8.load_ohlc(self.raw, r["date"])
            py = m8.facts4(idx, m8.e17.sec(r["time"]), EM)
            if "rangeEm" in py:
                r["facts"]["rangeEm"] = py["rangeEm"]
            r["ruleResults"][m.GATE_RULE] = m.gate_truth(r["facts"], label)
            if r["date"] in gone:
                if r["time"] > "15:00:00":
                    continue
                r.update({"decision": "NO_TRADE", "side": None, "candidate": None, "warnings": [], "markPrice": None,
                          "reason": "EXPANSION_GATE" if r["time"] == "10:00:00" else "EXPANSION_DAY_CLOSED"})
            out.append(r)
        return out

    def run(self, label, cell):
        cfg = json.loads((REPO / m.CONFIG_FILES[(label, cell)]).read_text(encoding="utf-8"))
        gone = self.removed(label)
        trades = []
        for t in self.baseline["details"]["trades"]:
            if t["date"] not in gone:
                x = copy.deepcopy(t)
                if label != "v3":
                    x["ruleResults"][m.GATE_RULE] = "FALSE"
                    x["entryFacts"]["rangeEm"] = 1.0
                trades.append(x)
        r = {"runId": f"{label}-{cell}", "status": "COMPLETED", "startDate": m.SPAN[0], "endDate": m.SPAN[1],
             "dataDates": sorted(self.days), "strategy": cfg,
             "manifest": {"engineCommit": "abc1234", "engineDirty": False, "dataHash": "dh",
                          "dataFiles": copy.deepcopy(self.baseline["manifest"]["dataFiles"]),
                          "strategyClass": cfg["strategyClass"], "closedDates": [], "missingDates": [],
                          "assumptions": {"priceScenario": cfg["settings"].get("priceScenario"),
                                          "pricingHash": "ph"}},
             "details": {"trades": trades, "dataErrors": []}}
        if cell == "1-1":
            r["details"]["trace"] = self.v3_trace if label == "v3" else self.gated_trace(label)
        return r

    def reader(self, commit, path):
        return (REPO / path).read_bytes()

    def full(self, approved=None, commit="abc1234"):
        return m.full_mode(self.runs, self.baseline, self.raw, self.count_path, approved or self.sha,
                           self.baseline_path, commit, reader=self.reader, local=self.reader)


def failed(rep):
    return [c[0] for c in rep["checks"] if c[1] != "PASS"]


class CheckCommitTest(unittest.TestCase):
    def test_check_commit_passes_on_a_clean_tree(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            self.assertEqual(m.check_commit(w.count_path, w.sha, w.baseline_path, w.raw, reader=w.reader,
                                            status=lambda: ""), [])

    def test_check_commit_refuses_a_changed_config(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            target = m.CONFIG_FILES[("E019", "1-1")]

            def reader(commit, path):
                data = w.reader(commit, path)
                return data + b" " if path == target else data
            probs = m.check_commit(w.count_path, w.sha, w.baseline_path, w.raw, reader=reader, status=lambda: "")
            self.assertTrue(any(target in p for p in probs), probs)

    def test_check_commit_refuses_a_dirty_tree(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            probs = m.check_commit(w.count_path, w.sha, w.baseline_path, w.raw, reader=w.reader,
                                   status=lambda: " M scripts/x.py\n")
            self.assertTrue(any("not clean" in p for p in probs), probs)

    def test_check_commit_refuses_another_count(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            probs = m.check_commit(w.count_path, "0" * 64, w.baseline_path, w.raw, reader=w.reader,
                                   status=lambda: "")
            self.assertTrue(any("approved" in p for p in probs), probs)


class FullModeTest(unittest.TestCase):
    def test_a_clean_world_is_scored(self):
        with tempfile.TemporaryDirectory() as d:
            rep = World(d).full()
            self.assertEqual(failed(rep), [])
            self.assertTrue(rep["ok"])
            comb = rep["periods"]["combined"]
            self.assertEqual(comb["validDays"], 4)
            self.assertEqual(comb["d"]["E019"]["mean"], 12.5)       # (30 + 20) / 4
            self.assertEqual(comb["d"]["A2"]["mean"], 9.5)          # (30 - 12 + 20) / 4
            self.assertEqual(comb["removed"]["E019"]["days"], ["2026-04-02", "2026-09-02"])
            self.assertEqual(comb["removed"]["E019"]["net"]["1-1"], -50.0)
            self.assertEqual(rep["screen"]["periods"]["development"], {"removed": 1, "net": -30.0, "evidence": True,
                                                                         "ok": True})
            self.assertIn("E019", comb["metrics"]["1-1"])
            self.assertTrue(all("E018" not in c["detail"] for c in comb["criteria"].values()))
            text = m.render_result(rep)
            self.assertIn("Screen", text)
            json.dumps(rep)
            self.assertIn("A check failed", m.render_result({"checks": [("x", "FAIL", "y")], "ok": False}))

    def test_stage1_refuses_a_pricing_hash_that_differs_from_d015(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            w.runs[("A1", "0.6-1.0")]["manifest"]["assumptions"]["pricingHash"] = "other"
            rep = w.full()
            self.assertTrue(failed(rep)[0].startswith("stage 1"), failed(rep))
            self.assertNotIn("periods", rep)

    def test_stage1_refuses_a_run_from_another_commit(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            w.runs[("E019", "0.6-0.6")]["manifest"]["engineCommit"] = "other99"
            self.assertTrue(failed(w.full())[0].startswith("stage 1"))
        with tempfile.TemporaryDirectory() as d:
            rep = World(d).full(commit="def5678")
            self.assertFalse(rep["ok"])
            self.assertTrue(failed(rep)[0].startswith("stage 1"), failed(rep))

    def test_stage1_refuses_a_dirty_engine_or_a_count_with_another_sha(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            w.runs[("v3", "1.0-0.6")]["manifest"]["engineDirty"] = True
            self.assertTrue(failed(w.full())[0].startswith("stage 1"))
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("count", failed(World(d).full(approved="0" * 64))[0])

    def test_stage3_flags_an_open_after_the_gated_step(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            tr = w.runs[("E019", "1-1")]["details"]["trace"]
            r = next(x for x in tr if x["date"] == "2026-04-02" and x["time"] == "10:30:00")
            r["decision"], r["reason"] = "OPEN", None
            rep = w.full()
            self.assertTrue(failed(rep)[0].startswith("stage 3"), failed(rep))

    def test_stage3_flags_a_wrong_range_or_rule_result(self):
        for key in ("rangeEm", "rule"):
            with tempfile.TemporaryDirectory() as d:
                w = World(d)
                r = next(x for x in w.runs[("A2", "1-1")]["details"]["trace"]
                         if x["date"] == "2026-09-15" and x["time"] == "11:00:00")
                if key == "rangeEm":
                    r["facts"]["rangeEm"] += 1e-6
                else:
                    r["ruleResults"][m.GATE_RULE] = "TRUE"
                self.assertTrue(failed(w.full())[0].startswith("stage 3"))

    def test_stage3_flags_a_changed_step_before_the_gate(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            w.runs[("E019", "1-1")]["details"]["trace"] = copy.deepcopy(w.runs[("E019", "1-1")]["details"]["trace"])
            r = next(x for x in w.runs[("E019", "1-1")]["details"]["trace"]
                     if x["date"] == "2026-05-04" and x["time"] == "12:00:00")
            r["callScore"] = 7
            self.assertTrue(failed(w.full())[0].startswith("stage 3"))

    def test_stage4_flags_a_kept_trade_with_other_strikes(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            t = next(x for x in w.runs[("E019", "1-1")]["details"]["trades"] if x["date"] == "2026-05-04")
            t["shortStrike"] = 6105.0
            rep = w.full()
            self.assertTrue(failed(rep)[0].startswith("stage 4"), failed(rep))
            self.assertNotIn("periods", rep)

    def test_stage5_requires_d_to_be_minus_the_removed_net(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            t = next(x for x in w.runs[("E019", "0.6-1.0")]["details"]["trades"] if x["date"] == "2026-05-04")
            t["netPnl"] += 1e-12
            rep = w.full()
            self.assertTrue(failed(rep)[0].startswith("stage 5"), failed(rep))
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            w.runs[("E019", "0.6-0.6")]["details"]["trades"].append(dict(w_trade("2026-04-02", 1e-12)))
            probs = m.reconciliation_problems(w.runs, w.baseline, w.doc)
            self.assertTrue(any("2026-04-02" in p and "E019 0.6-0.6" in p for p in probs), probs)

    def test_stage5_unresolved_trade_stops_scoring(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            t = next(x for x in w.runs[("v3", "0.6-0.6")]["details"]["trades"] if x["date"] == "2026-04-02")
            t["netPnl"] = None
            rep = w.full()
            self.assertFalse(rep["ok"])
            self.assertTrue(failed(rep)[0].startswith("stage 5"), failed(rep))
            self.assertTrue(any("unresolved" in c[2] for c in rep["checks"] if c[1] != "PASS"))
            self.assertNotIn("periods", rep)
            self.assertNotIn("screen", rep)


class ScreenTest(unittest.TestCase):
    def test_screen_zero_removals_in_a_period_reports_no_evidence(self):
        days = dict(WORLD_DAYS)
        days["2026-09-02"] = (1.0, 0.5)    # no E019 removal in the reference
        with tempfile.TemporaryDirectory() as d:
            rep = World(d, days=days).full()
            self.assertTrue(rep["ok"], failed(rep))
            ref = rep["screen"]["periods"]["reference"]
            self.assertEqual(ref, {"removed": 0, "net": 0.0, "evidence": False, "ok": False})
            self.assertFalse(rep["screen"]["pass"])
            self.assertIn("no screen evidence", m.render_result(rep))

    def test_screen_fails_when_removed_trades_net_positive_in_one_period(self):
        pnl = dict(V3_PNL)
        pnl["2026-09-02"] = 5.0
        with tempfile.TemporaryDirectory() as d:
            rep = World(d, pnl=pnl).full()
            self.assertTrue(rep["ok"], failed(rep))
            self.assertFalse(rep["screen"]["periods"]["reference"]["ok"])
            self.assertTrue(rep["screen"]["periods"]["development"]["ok"])
            self.assertFalse(rep["screen"]["pass"])

    def test_screen_needs_c6_and_c8_combined(self):
        both = {"development": (1, -3.0), "reference": (2, 0.0)}
        self.assertTrue(m.screen(both, True, True)["pass"])
        self.assertFalse(m.screen(both, False, True)["pass"])
        self.assertFalse(m.screen(both, True, False)["pass"])
        self.assertFalse(m.screen(both, True, None)["pass"])
        self.assertFalse(m.screen({"development": (1, 0.01), "reference": (2, -1.0)}, True, True)["pass"])


if __name__ == "__main__":
    unittest.main()
