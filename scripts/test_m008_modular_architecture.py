import copy
import importlib.util
import json
import math
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("m008_modular_architecture", SCRIPTS / "m008-modular-architecture.py")
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)

EM = 50.0
EM10 = EM * math.sqrt(10 / 390)
EM30 = EM * math.sqrt(30 / 390)
VALIDQ = {k: {"status": "VALID"} for k in ("spx", "vix", "add", "walls")}
CANDS = {"call": {"direction": "BEAR_CALL", "shortStrike": 6100.0, "longStrike": 6110.0, "price": 1.0},
         "put": {"direction": "BULL_PUT", "shortStrike": 5900.0, "longStrike": 5890.0, "price": 1.0}}


def hm(text):
    h, mi = text.split(":")
    return int(h) * 3600 + int(mi) * 60


def bars(start, end, skip=()):
    """Task 1's fixture: bar i opens at 6000 + i, closes at 6000 + 2i, high max + 3, low min - 3."""
    out, i, x = {}, 0, hm(start)
    while x <= hm(end):
        label = f"{x // 3600:02d}:{x % 3600 // 60:02d}"
        if label not in skip:
            o, c = 6000.0 + i, 6000.0 + 2 * i
            out[x] = (label, o, max(o, c) + 3, min(o, c) - 3, c)
        i, x = i + 1, x + 300
    return out


def at(idx, label):
    return idx[hm(label)]


def rng(idx, a, b):
    sel = [v for k, v in idx.items() if hm(a) <= k <= hm(b)]
    return max(v[2] for v in sel) - min(v[3] for v in sel)


def raw_candle(t, o, h, l, c, vwap=None):
    x = {"t": t, "o": o, "h": h, "l": l, "c": c}
    if vwap is not None:
        x["vwap"] = vwap
    return x


def write_day(d, date, candles):
    Path(d, f"{date}.json").write_text(json.dumps({"market_data": {"spx": {"candles_5m": candles}}}),
                                       encoding="utf-8")


def row(date, time, facts=None, quality=None, reason="BELOW_THRESHOLD", cands=None, call=0, put=0):
    f = {"emDay": EM, "spxVsVwapPct": 0.1}
    f.update(facts or {})
    return {"date": date, "time": time, "decision": "NO_TRADE", "reason": reason, "side": None, "candidate": None,
            "callScore": call, "putScore": put, "quality": copy.deepcopy(quality or VALIDQ),
            "candidates": copy.deepcopy(CANDS if cands is None else cands), "facts": f, "ruleResults": {}}


UP = {"rangeEm": 1.0, "move30Em": 0.3, "callImpulseTowardEm": 0.2, "putImpulseTowardEm": -0.2}
DOWN = {"rangeEm": 1.0, "move30Em": -0.3, "callImpulseTowardEm": -0.2, "putImpulseTowardEm": 0.2}


class LoadOhlcTest(unittest.TestCase):
    def setUp(self):
        m.CANDLE_SHA.clear()

    def test_keeps_the_open_skips_a_candle_without_vwap_and_records_the_sha(self):
        with tempfile.TemporaryDirectory() as d:
            write_day(d, "2026-09-15", [raw_candle("09:30", 6001, 6005, 6000, 6003, 6002),
                                        raw_candle("09:35", 6003, 6006, 6002, 6004),
                                        raw_candle("09:40:00.5", 6003, 6006, 6002, 6004, 6004)])
            idx = m.load_ohlc(d, "2026-09-15")
            self.assertEqual(idx, {hm("09:30"): ("09:30", 6001.0, 6005.0, 6000.0, 6003.0)})
            self.assertIn("2026-09-15", m.CANDLE_SHA)
            self.assertEqual(len(m.CANDLE_SHA["2026-09-15"]), 64)

    def test_refuses_a_sealed_date(self):
        with tempfile.TemporaryDirectory() as d:
            write_day(d, "2026-11-25", [])
            with self.assertRaises(m.d10.ReadGuardError):
                m.load_ohlc(d, "2026-11-25")
            self.assertNotIn("2026-11-25", m.CANDLE_SHA)


class ValidBarTest(unittest.TestCase):
    def test_needs_a_finite_positive_open(self):
        self.assertTrue(m.valid_bar(("09:30", 6000.0, 6005.0, 5995.0, 6001.0)))
        self.assertFalse(m.valid_bar(("09:30", 0.0, 6005.0, 5995.0, 6001.0)))
        self.assertFalse(m.valid_bar(("09:30", float("nan"), 6005.0, 5995.0, 6001.0)))
        self.assertFalse(m.valid_bar(("09:30", 6000.0, 5990.0, 5995.0, 6001.0)))  # high below low


class Facts4Test(unittest.TestCase):
    """The cases of ModularFactsTest, with the same numbers."""

    def test_at_ten_with_a_0930_bar_the_fallback_covers_exactly_thirty_minutes(self):
        idx = bars("09:30", "11:00")
        f = m.facts4(idx, hm("10:00"), EM)
        self.assertAlmostEqual(f["move30Em"], (at(idx, "09:55")[4] - at(idx, "09:30")[1]) / EM30, places=12)
        self.assertAlmostEqual(f["rangeEm"], rng(idx, "09:30", "09:55") / EM30, places=12)
        imp = (at(idx, "09:55")[4] - at(idx, "09:45")[4]) / EM10
        self.assertAlmostEqual(f["callImpulseTowardEm"], imp, places=12)
        self.assertAlmostEqual(f["putImpulseTowardEm"], -imp, places=12)
        self.assertEqual(set(f), set(m.FACT_NAMES))

    def test_without_a_0930_bar_f_is_0935_and_the_normal_case_starts_at_1010(self):
        idx = bars("09:35", "11:00")
        em25 = EM * math.sqrt(25 / 390)
        self.assertAlmostEqual(m.facts4(idx, hm("10:00"), EM)["move30Em"],
                               (at(idx, "09:55")[4] - at(idx, "09:35")[1]) / em25, places=12)
        self.assertAlmostEqual(m.facts4(idx, hm("10:05"), EM)["move30Em"],
                               (at(idx, "10:00")[4] - at(idx, "09:35")[1]) / EM30, places=12)
        self.assertAlmostEqual(m.facts4(idx, hm("10:10"), EM)["move30Em"],
                               (at(idx, "10:05")[4] - at(idx, "09:35")[4]) / EM30, places=12)

    def test_an_invalid_0930_bar_moves_f_to_0935(self):
        for bad_open in (0.0, float("nan")):
            idx = bars("09:30", "11:00")
            b = idx[hm("09:30")]
            idx[hm("09:30")] = (b[0], bad_open, b[2], b[3], b[4])
            self.assertTrue(m.d12.valid_bar((b[0], b[2], b[3], b[4])))  # valid for the v3 facts
            em25 = EM * math.sqrt(25 / 390)
            self.assertAlmostEqual(m.facts4(idx, hm("10:00"), EM)["move30Em"],
                                   (at(idx, "09:55")[4] - at(idx, "09:35")[1]) / em25, places=12)

    def test_a_gap_removes_range_only(self):
        idx = bars("09:30", "11:00", skip=("09:40",))
        f = m.facts4(idx, hm("10:30"), EM)
        self.assertNotIn("rangeEm", f)
        self.assertIn("move30Em", f)
        self.assertIn("callImpulseTowardEm", f)
        self.assertNotIn("rangeEm", m.facts4(idx, hm("11:00"), EM))

    def test_a_missing_t_minus_35_after_f_is_missing_never_the_fallback(self):
        idx = bars("09:30", "11:00", skip=("09:40",))
        self.assertNotIn("move30Em", m.facts4(idx, hm("10:15"), EM))

    def test_a_missing_t_minus_15_removes_both_impulses(self):
        idx = bars("09:30", "11:00", skip=("10:15",))
        f = m.facts4(idx, hm("10:30"), EM)
        self.assertNotIn("callImpulseTowardEm", f)
        self.assertNotIn("putImpulseTowardEm", f)
        self.assertIn("move30Em", f)

    def test_a_missing_t_minus_5_gives_nothing(self):
        self.assertEqual(m.facts4(bars("09:30", "11:00", skip=("10:25",)), hm("10:30"), EM), {})

    def test_invalid_em_day_off_grid_times_and_0930_give_nothing(self):
        idx = bars("09:30", "11:00")
        for em in (None, 0.0, -1.0, float("nan"), float("inf"), True):
            self.assertEqual(m.facts4(idx, hm("10:30"), em), {})
        self.assertEqual(m.facts4(idx, hm("10:30") + 17, EM), {})
        self.assertEqual(m.facts4(idx, hm("10:32"), EM), {})
        self.assertEqual(m.facts4(idx, hm("09:30"), EM), {})

    def test_at_0940_range_and_move_but_no_impulse(self):
        f = m.facts4(bars("09:30", "11:00"), hm("09:40"), EM)
        self.assertEqual(set(f), {"rangeEm", "move30Em"})

    def test_reasons_split_missing_bar_not_yet_available_and_invalid_em_day(self):
        idx = bars("09:30", "11:00", skip=("09:40",))
        _, why = m.facts4_detail(idx, hm("10:30"), EM)
        self.assertEqual(why["rangeEm"], "missing bar")
        _, why = m.facts4_detail(bars("09:30", "11:00"), hm("09:40"), EM)
        self.assertEqual(why["callImpulseTowardEm"], "not yet available")
        _, why = m.facts4_detail(bars("09:30", "11:00"), hm("10:00"), None)
        self.assertEqual(set(why.values()), {"invalid emDay"})


class ModulesTest(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(m.modules(dict(UP, rangeEm=2.5), "A0")[0], "STRESSED")
        self.assertEqual(m.modules(dict(UP, rangeEm=2.4999), "A0"), ("NORMAL", "PUT", "LOW"))
        self.assertEqual(m.modules({k: v for k, v in UP.items() if k != "rangeEm"}, "A0")[0], "UNKNOWN")
        self.assertEqual(m.modules(dict(UP, move30Em=0.0), "A0"), ("NORMAL", "NONE", None))
        self.assertEqual(m.modules({k: v for k, v in UP.items() if k != "move30Em"}, "A0")[1], "NONE")
        self.assertEqual(m.modules(dict(UP, putImpulseTowardEm=1.0), "A0")[2], "HIGH")
        self.assertEqual(m.modules(dict(UP, putImpulseTowardEm=0.9999), "A0")[2], "LOW")
        self.assertEqual(m.modules(dict(UP, callImpulseTowardEm=5.0), "A0")[2], "LOW")
        self.assertEqual(m.modules({k: v for k, v in UP.items() if "Impulse" not in k}, "A0")[2], "UNKNOWN")
        self.assertEqual(m.modules(DOWN, "A0"), ("NORMAL", "CALL", "LOW"))

    def test_arms(self):
        self.assertEqual(m.modules(dict(UP, rangeEm=9.0), "A1"), ("NORMAL", "PUT", "LOW"))
        self.assertEqual(m.modules({k: v for k, v in UP.items() if k != "rangeEm"}, "A1")[0], "NORMAL")
        self.assertEqual(m.modules(dict(DOWN, spxVsVwapPct=0.1), "A2")[1], "PUT")
        self.assertEqual(m.modules(dict(UP, spxVsVwapPct=-0.1), "A2")[1], "CALL")
        self.assertEqual(m.modules(dict(UP), "A2")[1], "NONE")  # no spxVsVwapPct: UNKNOWN
        self.assertEqual(m.modules(UP, "A3")[1], "CALL")
        self.assertEqual(m.modules(dict(UP, putImpulseTowardEm=3.0), "A4")[2], "LOW")
        self.assertEqual(m.modules(dict(UP, putImpulseTowardEm=3.0), "A5")[2], "HIGH")


def day(date, specs):
    """specs: [(time, module facts, row kwargs)]; returns (rows, step_facts)."""
    rows, sf = [], {}
    for t, f, kw in specs:
        rows.append(row(date, t, **kw))
        sf[(date, t)] = dict(f)
    return rows, sf


class ReplayDayTest(unittest.TestCase):
    D = "2026-04-02"

    def test_the_first_passing_step_wins(self):
        rows, sf = day(self.D, [("10:00:00", dict(UP, rangeEm=3.0), {}), ("10:05:00", DOWN, {}),
                                ("10:10:00", UP, {})])
        self.assertEqual(m.replay_day(rows, sf, "A0", "12:00:00"), ["10:05:00", "CALL", 6100.0, 6110.0])

    def test_reads_quality_and_a_non_valid_wall_blocks(self):
        q = dict(VALIDQ, walls={"status": "MISSING"})
        rows, sf = day(self.D, [("10:00:00", UP, {"quality": q}), ("10:05:00", UP, {})])
        for r in rows:
            self.assertNotIn("dataQuality", r)
        self.assertEqual(m.replay_day(rows, sf, "A0", "12:00:00")[0], "10:05:00")

    def test_an_invalid_price_skips_the_step(self):
        cheap = copy.deepcopy(CANDS)
        cheap["put"]["price"] = 0.05
        rows, sf = day(self.D, [("10:00:00", UP, {"cands": cheap}), ("10:05:00", UP, {})])
        self.assertEqual(m.replay_day(rows, sf, "A0", "12:00:00")[0], "10:05:00")

    def test_a_day_with_a_data_error_never_enters(self):
        rows, sf = day(self.D, [("10:00:00", UP, {"reason": "DATA_ERROR: x"}), ("10:05:00", UP, {})])
        self.assertIsNone(m.replay_day(rows, sf, "A0", "12:00:00"))

    def test_the_window_ends_at_noon_for_a0_and_at_1500_for_a5(self):
        rows, sf = day(self.D, [("11:55:00", dict(UP, rangeEm=3.0), {}), ("12:00:00", UP, {}),
                                ("12:05:00", UP, {}), ("15:00:00", UP, {}), ("15:05:00", UP, {})])
        self.assertEqual(m.replay_day(rows, sf, "A0", "12:00:00")[0], "12:00:00")
        rows2, sf2 = day(self.D, [("12:00:00", dict(UP, rangeEm=3.0), {}), ("15:00:00", UP, {}),
                                  ("15:05:00", UP, {})])
        self.assertIsNone(m.replay_day(rows2, sf2, "A0", "12:00:00"))
        self.assertEqual(m.replay_day(rows2, sf2, "A5", "15:00:00")[0], "15:00:00")

    def test_a2_uses_the_trace_vwap_side(self):
        rows, sf = day(self.D, [("10:00:00", UP, {"facts": {"spxVsVwapPct": -0.2}})])
        self.assertEqual(m.replay_day(rows, sf, "A2", "12:00:00")[1], "CALL")
        self.assertEqual(m.replay_day(rows, sf, "A3", "12:00:00")[1], "CALL")
        self.assertEqual(m.replay_day(rows, sf, "A0", "12:00:00")[1], "PUT")

    def test_outcome_fields_are_never_read(self):
        class Poison(dict):
            def __getitem__(self, k):
                if k.startswith(("horizon", "exit")) or k == "netPnl":
                    raise AssertionError(f"outcome field read: {k}")
                return super().__getitem__(k)

            def get(self, k, default=None):
                if k.startswith(("horizon", "exit")) or k == "netPnl":
                    raise AssertionError(f"outcome field read: {k}")
                return super().get(k, default)

        rows, sf = day(self.D, [("10:00:00", UP, {})])
        rows = [Poison(r, netPnl=1e9, exitReason="X", horizonBreached=True) for r in rows]
        self.assertEqual(m.replay_day(rows, sf, "A0", "12:00:00")[0], "10:00:00")


def baseline(days, trades):
    trace = []
    for rows in days:
        trace += rows
    dates = sorted({r["date"] for r in trace})
    return {"dataDates": dates, "strategy": {"settings": {"scoreThreshold": 5, "slippage": 0.05}},
            "details": {"trace": trace, "trades": trades, "dataErrors": []}}


def v3_trade(date, time, side="PUT"):
    c = CANDS[side.lower()]
    return {"date": date, "entryTime": time, "side": side, "shortStrike": c["shortStrike"],
            "longStrike": c["longStrike"], "netPnl": 1e9, "exitReason": "POISON"}


def raw_day(d, date):
    cs = []
    for i, x in enumerate(range(hm("09:30"), hm("15:55") + 1, 300)):
        p = 6000.0 + 0.5 * i
        cs.append(raw_candle(f"{x // 3600:02d}:{x % 3600 // 60:02d}", p, p + 0.6, p - 0.1, p + 0.5, p))
    write_day(d, date, cs)


class PreviewTest(unittest.TestCase):
    """A rising market: E018 opens the put at 10:00 every day (move30Em > 0, small range and impulse)."""

    def setUp(self):
        m.CANDLE_SHA.clear()

    def run_preview(self, n_v3, dates=("2026-04-02", "2026-09-02"), extra=None):
        with tempfile.TemporaryDirectory() as d:
            days = []
            trades = []
            for i, date in enumerate(dates):
                raw_day(d, date)
                rows = [row(date, f"{h:02d}:{mi:02d}:00", call=6 if i < n_v3 and (h, mi) == (10, 0) else 0)
                        for h in range(10, 16) for mi in range(0, 60, 5) if (h, mi) <= (15, 45)]
                if i < n_v3:
                    trades.append(v3_trade(date, "10:00:00", "CALL"))
                days.append(rows)
            b = baseline(days, trades)
            if extra:
                extra(b)
            return m.preview(b, d)

    def test_counts_identities_and_no_stop_when_n18_equals_n3(self):
        pv = self.run_preview(2)
        self.assertEqual(pv["stops"], [])
        self.assertEqual(pv["ids"]["A0"]["2026-04-02"], ["10:00:00", "PUT", 5900.0, 5890.0])
        self.assertEqual(pv["ids"]["v3"]["2026-04-02"], ["10:00:00", "CALL", 6100.0, 6110.0])
        self.assertEqual(pv["c6"], {"n18": 2, "n3": 2, "low": False, "high": False})
        self.assertEqual(pv["classes"]["A0"]["combined"]["other side"], 2)
        self.assertEqual(pv["entriesByHour"]["A0"]["combined"], {"10": 2})
        self.assertIn("fingerprints", pv)

    def test_c6_stop_line_with_the_boundary_included(self):
        self.assertTrue(m.c6(4, 5)["low"] is False and m.c6(6, 5)["high"] is False)  # 20 = 20, 30 = 30
        self.assertTrue(m.c6(3, 5)["low"])     # 15 < 20
        self.assertTrue(m.c6(7, 5)["high"])    # 35 > 30
        pv = self.run_preview(0)
        self.assertTrue(any("C6" in s for s in pv["stops"]))

    def test_the_v3_self_replay_must_reproduce_v3(self):
        def wrong(b):
            b["details"]["trades"][0]["entryTime"] = "10:05:00"
        pv = self.run_preview(2, extra=wrong)
        self.assertTrue(any("self-replay" in s for s in pv["stops"]))

    def test_a_sealed_date_is_a_stop(self):
        pv = self.run_preview(2, dates=("2026-04-02", "2026-11-24"))
        self.assertEqual(pv["stops"], [])

        def sealed(b):
            b["details"]["trace"] += [row("2026-11-25", "10:00:00")]
            b["dataDates"].append("2026-11-25")
        pv = self.run_preview(2, extra=sealed)
        self.assertTrue(any("seal" in s for s in pv["stops"]))

    def test_no_op_flags(self):
        pv = self.run_preview(2)
        self.assertTrue(any("A1" in f and "no-op" in f for f in pv["flags"]))
        self.assertTrue(any("A4" in f for f in pv["flags"]))
        self.assertTrue(any("A5" in f for f in pv["flags"]))

    def test_the_coverage_flag_below_90_percent(self):
        self.assertEqual(m.coverage_flags({"rangeEm": {"available": 9, "days": 10}}), [])
        self.assertEqual(len(m.coverage_flags({"rangeEm": {"available": 8, "days": 10}})), 1)

    def test_decided_by(self):
        pv = self.run_preview(2)
        self.assertEqual(pv["decidedBy"]["state (A1)"], [])
        self.assertEqual(pv["decidedBy"]["direction (A3)"], ["2026-04-02", "2026-09-02"])


class FingerprintsTest(unittest.TestCase):
    def test_one_changed_byte_changes_the_combined_hash(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d, "a.txt"), Path(d, "b.txt")
            a.write_bytes(b"one\r\n")
            b.write_bytes(b"two\n")
            fp1 = m.file_fingerprints({"a.txt": a, "b.txt": b})
            a2 = Path(d, "a2.txt")
            a2.write_bytes(b"one\n")
            self.assertEqual(m.file_fingerprints({"a.txt": a2, "b.txt": b})["combined"], fp1["combined"])  # CRLF
            b.write_bytes(b"twp\n")
            self.assertNotEqual(m.file_fingerprints({"a.txt": a, "b.txt": b})["combined"], fp1["combined"])

    def test_the_repo_list_covers_engine_build_configs_and_scripts(self):
        paths = m.repo_paths()
        self.assertIn("tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/ModularFacts.java", paths)
        self.assertIn("pom.xml", paths)
        self.assertIn("mvnw.cmd", paths)
        self.assertIn("strategies/odte-spx-credit-spread/experiments/E004/a0.6-b0.6.json", paths)
        self.assertIn("strategies/odte-spx-credit-spread/experiments/E018/v18-A5-a1.0-b0.6.json", paths)
        self.assertIn("scripts/m008-modular-architecture.py", paths)
        self.assertIn("scripts/e017-trend-continuation.py", paths)
        self.assertIn("scripts/e015-cross-divergence.py", paths)
        self.assertIn("scripts/d012-replacement-diagnostics.py", paths)
        self.assertNotIn("scripts/test_m008_modular_architecture.py", paths)
        self.assertEqual(len([p for p in paths if "/experiments/E018/" in p]), 24)



# ---------------------------------------------------------------- Task 4: full mode

REPO = SCRIPTS.parent
DATES = ("2026-04-02", "2026-09-02")
P_KEYS = ("netPnl", "entryFill", "distanceAt60mEm", "closeOtm")


class Poison(dict):
    """A trade whose outcome fields raise when read."""

    def _bad(self, k):
        return k in P_KEYS or k.startswith(("exit", "horizon"))

    def __getitem__(self, k):
        if self._bad(k):
            raise AssertionError(f"outcome field read: {k}")
        return super().__getitem__(k)

    def get(self, k, default=None):
        if self._bad(k):
            raise AssertionError(f"outcome field read: {k}")
        return super().get(k, default)


def trade(date, ident, pnl):
    return {"date": date, "entryTime": ident[0], "side": ident[1], "shortStrike": ident[2], "longStrike": ident[3],
            "entryFill": 1.0, "exitTime": "15:45:00", "exitReason": "EXPIRY", "netPnl": pnl,
            "distanceAt60mEm": 1.0, "closeOtm": True}


class World:
    """Two days (development and reference), a rising market: v3 sells the call at 10:00, E018 and A1, A2, A4, A5
    the put, A3 the call (unchanged against v3)."""

    def __init__(self, tmp, pnl=None):
        m.CANDLE_SHA.clear()
        self.tmp = Path(tmp)
        self.raw = self.tmp / "raw"
        self.raw.mkdir()
        days, trades = [], []
        for date in DATES:
            raw_day(self.raw, date)
            days.append([row(date, f"{h:02d}:{mi:02d}:00", call=6 if (h, mi) == (10, 0) else 0)
                         for h in range(10, 16) for mi in range(0, 60, 5) if (h, mi) <= (15, 45)])
            trades.append(v3_trade(date, "10:00:00", "CALL"))
        b = baseline(days, trades)
        b["strategy"] = json.loads((REPO / m.CONFIG_FILES[("v3", "1-1")]).read_text(encoding="utf-8"))
        b["manifest"] = {"engineCommit": "1335c26", "engineDirty": False, "dataHash": "dh",
                         "dataFiles": [{"date": d, "sha256": "c-" + d} for d in DATES], "closedDates": [],
                         "missingDates": []}
        self.pnl = pnl or {"v3": {DATES[0]: -10.0, DATES[1]: 5.0}, "A0": {DATES[0]: 20.0, DATES[1]: 15.0}}
        for t in b["details"]["trades"]:
            t.update(trade(t["date"], [t["entryTime"], t["side"], t["shortStrike"], t["longStrike"]],
                           self.pnl["v3"][t["date"]]))
        self.baseline = b
        self.baseline_path = self.tmp / "d015.json"
        self.baseline_path.write_text(json.dumps(b), encoding="utf-8")
        self.preview = m.preview(b, self.raw, self.baseline_path)
        assert not self.preview["stops"], self.preview["stops"]
        self.preview_path = self.tmp / "preview.json"
        self.preview_path.write_text(json.dumps(self.preview, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        self.sha = m.sha256(self.preview_path)
        self.runs = {(label, cell): self.run(label, cell) for label in ("v3",) + m.ARMS for cell in m.CELL_NAMES}

    def pnl_of(self, label, date):
        if label == "A3":
            label = "v3"
        return self.pnl.get(label, self.pnl["A0"])[date]

    def run(self, label, cell):
        cfg = json.loads((REPO / m.CONFIG_FILES[(label, cell)]).read_text(encoding="utf-8"))
        ids = self.preview["ids"][label]
        r = {"runId": f"{label}-{cell}", "status": "COMPLETED", "startDate": m.SPAN[0], "endDate": m.SPAN[1],
             "dataDates": list(DATES), "strategy": cfg,
             "manifest": {"engineCommit": "abc1234", "engineDirty": False, "dataHash": "dh",
                          "dataFiles": copy.deepcopy(self.baseline["manifest"]["dataFiles"]),
                          "strategyClass": cfg["strategyClass"], "closedDates": [], "missingDates": [],
                          "assumptions": {"priceScenario": cfg["settings"].get("priceScenario")}},
             "details": {"trades": [trade(d, ids[d], self.pnl_of(label, d)) for d in DATES if ids.get(d)],
                         "dataErrors": []}}
        if cell == "1-1":
            r["details"]["trace"] = self.trace(label)
        return r

    def trace(self, label):
        out = []
        for b in self.baseline["details"]["trace"]:
            r = copy.deepcopy(b)
            idx = m.load_ohlc(self.raw, r["date"])
            t = m.e17.sec(r["time"])
            if label == "v3":
                f = m.e17.momentum(m.e17v.load_span(self.raw, r["date"]), t, EM)
                if f:
                    r["facts"].update(dict(zip(m.e17.FACTS, f)))
            else:
                f = m.facts4(idx, t, EM)
                r["facts"].update(f)
                both = dict(f, spxVsVwapPct=r["facts"]["spxVsVwapPct"])
                st, side, risk = m.modules(both, label)
                r["facts"].update({"moduleState": st, "moduleSide": side, "moduleRisk": risk})
                r["ruleResults"] = m.expected_rule_results(both, label)
                r["callScore"] = r["putScore"] = 0
            out.append(r)
        return out

    def reader(self, commit, path):
        return (REPO / path).read_bytes()

    def full(self, approved=None):
        return m.full_mode(self.runs, self.baseline, self.raw, self.preview_path, approved or self.sha,
                           self.baseline_path, reader=self.reader)


def failed(rep):
    return [c[0] for c in rep["checks"] if c[1] != "PASS"]


class FullModeTest(unittest.TestCase):
    def test_a_clean_world_is_scored(self):
        with tempfile.TemporaryDirectory() as d:
            rep = World(d).full()
            self.assertEqual(failed(rep), [])
            self.assertTrue(rep["ok"])
            comb = rep["periods"]["combined"]
            self.assertEqual(comb["validDays"], 2)
            self.assertEqual(comb["d"]["A0"]["mean"], 20.0)   # ((20 + 10) + (15 - 5)) / 2
            self.assertEqual(rep["verdict"], "INSUFFICIENT")
            self.assertFalse(rep["go"]["go"])
            text = m.render_result(rep)
            self.assertIn("**INSUFFICIENT**", text)
            self.assertIn("NO-GO", text)
            json.dumps(rep)
            self.assertIn("A check failed", m.render_result({"checks": [("x", "FAIL", "y")], "ok": False}))

    def test_stage1_another_commit_or_a_dirty_engine_fails(self):
        for key, value in (("engineCommit", "other99"), ("engineDirty", True)):
            with tempfile.TemporaryDirectory() as d:
                w = World(d)
                w.runs[("A2", "0.6-1.0")]["manifest"][key] = value
                rep = w.full()
                self.assertFalse(rep["ok"])
                self.assertTrue(failed(rep)[0].startswith("stage 1"), failed(rep))

    def test_stage1_a_different_data_hash_fails(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            w.runs[("A4", "1-1")]["manifest"]["dataFiles"][1]["sha256"] = "x"
            self.assertTrue(failed(w.full())[0].startswith("stage 1"))

    def test_stage1_a_changed_candle_file_fails(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            p = w.raw / f"{DATES[0]}.json"
            p.write_bytes(p.read_bytes() + b" ")
            self.assertTrue(failed(w.full())[0].startswith("stage 1"))

    def test_stage1_a_preview_sha_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as d:
            rep = World(d).full(approved="0" * 64)
            self.assertFalse(rep["ok"])
            self.assertIn("preview", failed(rep)[0])

    def test_stage1_a_changed_working_tree_script_fails(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            target = "scripts/m008-modular-architecture.py"

            def local(commit, path):
                data = w.reader(commit, path)
                return data + b"#" if path == target else data
            rep = m.full_mode(w.runs, w.baseline, w.raw, w.preview_path, w.sha, w.baseline_path, reader=w.reader,
                              local=local)
            self.assertFalse(rep["ok"])
            self.assertTrue(failed(rep)[0].startswith("stage 1"), failed(rep))
            self.assertIn("working tree", failed(rep)[0])

    def test_the_plus8_and_plus12_lines_are_reported_by_period(self):
        with tempfile.TemporaryDirectory() as d:
            rep = World(d).full()
            self.assertEqual(rep["plus12"]["development"]["mean"], 30.0)
            self.assertEqual(rep["plus12"]["reference"]["mean"], 10.0)
            self.assertTrue(rep["plus12"]["reference"]["bar8"])
            self.assertFalse(rep["plus12"]["reference"]["target12"])
            self.assertEqual(rep["plus12"]["combined"]["mean"], 20.0)

    def test_stage1_a_config_that_differs_fails(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            w.runs[("A1", "1-1")]["strategy"]["settings"]["entryEnd"] = "12:05"
            self.assertTrue(failed(w.full())[0].startswith("stage 1"))

    def test_stage2_only_the_four_momentum_facts_may_be_new(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            w.runs[("v3", "1-1")]["details"]["trace"][3]["facts"]["vix"] = 99
            rep = w.full()
            self.assertTrue(failed(rep)[0].startswith("stage 2"), failed(rep))

    def test_stage2_a_wrong_momentum_fact_fails(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            r = next(x for x in w.runs[("v3", "1-1")]["details"]["trace"] if "spxMom10mEm" in x["facts"])
            r["facts"]["spxMom10mEm"] += 1e-6
            self.assertTrue(failed(w.full())[0].startswith("stage 2"))

    def test_stage3_range_alone_or_module_risk_alone_fails(self):
        for key, value in (("rangeEm", None), ("moduleRisk", "HIGH")):
            with tempfile.TemporaryDirectory() as d:
                w = World(d)
                r = next(x for x in w.runs[("A0", "1-1")]["details"]["trace"] if x["time"] == "11:00:00")
                r["facts"][key] = r["facts"][key] + 1e-6 if value is None else value
                rep = w.full()
                self.assertTrue(failed(rep)[0].startswith("stage 3"), failed(rep))

    def test_stage4_one_cell_with_another_entry_fails_without_reading_pnl(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            w.runs[("A0", "0.6-0.6")]["details"]["trades"][0]["entryTime"] = "10:05:00"
            for run in w.runs.values():
                run["details"]["trades"] = [Poison(t) for t in run["details"]["trades"]]
            w.baseline["details"]["trades"] = [Poison(t) for t in w.baseline["details"]["trades"]]
            rep = w.full()
            self.assertFalse(rep["ok"])
            self.assertTrue(failed(rep)[0].startswith("stage 4"), failed(rep))
            self.assertNotIn("periods", rep)

    def test_stage5_unchanged_days_must_reconcile(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            w.runs[("A3", "1.0-0.6")]["details"]["trades"][0]["netPnl"] = 123.0
            self.assertTrue(failed(w.full())[0].startswith("stage 5"))


class CheckCommitTest(unittest.TestCase):
    def test_passes_on_a_clean_tree_with_the_previewed_files(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            probs = m.check_commit(w.preview_path, w.sha, w.baseline_path, w.raw, reader=w.reader, status=lambda: "")
            self.assertEqual(probs, [])

    def test_fails_on_a_changed_file_or_a_dirty_tree(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            target = "tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/ModularFacts.java"

            def changed(commit, path):
                data = w.reader(commit, path)
                return data + b"//" if path == target else data
            self.assertTrue(m.check_commit(w.preview_path, w.sha, w.baseline_path, w.raw, reader=changed,
                                           status=lambda: ""))
            self.assertTrue(m.check_commit(w.preview_path, w.sha, w.baseline_path, w.raw, reader=w.reader,
                                           status=lambda: " M pom.xml\n"))
            self.assertTrue(m.check_commit(w.preview_path, "1" * 64, w.baseline_path, w.raw, reader=w.reader,
                                           status=lambda: ""))


def crit(*fails):
    return {k: {"pass": k not in fails} for k in range(1, 9)}


class VerdictTest(unittest.TestCase):
    def test_rows_1_to_5(self):
        self.assertEqual(m.verdict(4, 50, True, 3, 1, False, crit()), "INSUFFICIENT")
        self.assertEqual(m.verdict(10, 19, True, 9, 1, False, crit()), "INSUFFICIENT")
        self.assertEqual(m.verdict(10, 50, True, 2, 5, False, crit()), "FAIL")
        self.assertEqual(m.verdict(10, 50, False, 2, 5, False, crit(1)), "FAIL")      # row 3
        self.assertEqual(m.verdict(10, 50, False, 2, 5, True, crit(1)), "INCONCLUSIVE")
        self.assertEqual(m.verdict(10, 50, True, 6, 4, False, crit()), "PASS")
        self.assertEqual(m.verdict(10, 50, True, 6, 4, False, crit(8)), "INCONCLUSIVE")


class GoNoGoTest(unittest.TestCase):
    def go(self, dev=1.0, ref=1.0, unres=(), verdict="PASS", own=1.0, checks=True):
        means = {"development": dev, "reference": ref}
        return m.go_nogo(means, {p: p in unres for p in means}, verdict, own, checks)

    def test_all_conditions(self):
        self.assertTrue(self.go()["go"])
        self.assertFalse(self.go(dev=0.0)["go"])            # strict
        self.assertFalse(self.go(ref=-0.1)["go"])
        self.assertFalse(self.go(unres=("reference",))["go"])
        self.assertFalse(self.go(verdict="INCONCLUSIVE")["go"])
        self.assertFalse(self.go(own=0.0)["go"])            # strict
        self.assertFalse(self.go(own=None)["go"])
        self.assertFalse(self.go(checks=False)["go"])


class DailyTest(unittest.TestCase):
    def test_a_valid_day_without_a_trade_counts_zero(self):
        v = [{"date": "2026-04-02", "netPnl": 5.0}]
        e = [{"date": "2026-04-03", "netPnl": 2.0}]
        self.assertEqual(m.daily_d(v, e, ["2026-04-02", "2026-04-03", "2026-04-06"]), [-5.0, 2.0, 0.0])
        self.assertEqual(m.daily_d([{"date": "2026-04-02", "netPnl": None}], [], ["2026-04-02"]), [None])

    def test_valid_days_drop_data_errors_and_need_both_runs(self):
        a = {"dataDates": ["2026-04-01", "2026-04-02", "2026-04-03"],
             "details": {"dataErrors": [{"date": "2026-04-01"}]}}
        b = {"dataDates": ["2026-04-01", "2026-04-02"], "details": {"dataErrors": []}}
        self.assertEqual(m.valid_days(a, b), ["2026-04-02"])


class CreateOnlyTest(unittest.TestCase):
    def test_refuses_an_existing_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "x.md")
            p.write_text("old", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                m._write_new(p, "new")
            self.assertEqual(p.read_text(encoding="utf-8"), "old")


if __name__ == "__main__":
    unittest.main()
