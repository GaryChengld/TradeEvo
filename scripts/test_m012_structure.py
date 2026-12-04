"""Synthetic-data tests for scripts/m012-structure.py (M012 Phase 2). No real data is read."""

import importlib.util
import json
import random
import tempfile
import unittest
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m = _load("m012_structure", "m012-structure.py")
second = _load("m012_structure_check", "m012-structure-check.py")
OPEN = 9 * 60 + 30


def mm(text):
    h, mi = text.split(":")
    return int(h) * 60 + int(mi)


def candles(items, start=OPEN):
    """Bars from 09:30: a float is a flat bar (high = low = close); a tuple is (high, low, close); None skips."""
    out = []
    for i, it in enumerate(items):
        if it is None:
            continue
        h, l, c = (it, it, it) if isinstance(it, (int, float)) else it
        out.append((m.hhmm(start + 5 * i), float(h), float(l), float(c)))
    return out


def path(pivots, spacing=4):
    """Prices moving linearly between pivots, one pivot every `spacing` bars from 09:30."""
    out = []
    for a, b in zip(pivots, pivots[1:]):
        out += [a + (b - a) * j / spacing for j in range(spacing)]
    return out + [pivots[-1]]


UP_PIVOTS = [100, 110, 104, 115, 107, 120]           # H110 L104 H115(HH) L107(HL) H120(HH)


def run(items):
    recs = m.replay(candles(items))
    return {m.hhmm(r["step"]): r for r in recs}, recs


def check_second(test, items):
    c = candles(items)
    test.assertEqual(m.compare_replays(m.replay(c), second.replay(c, list(m.GRID))), [])


class SwingTests(unittest.TestCase):
    def test_swing_is_usable_only_at_occurrence_plus_15(self):
        by, _ = run(path(UP_PIVOTS))
        self.assertIsNone(by["10:00"]["lastSwing"])                     # H110 occurred at 09:50
        self.assertEqual(by["10:05"]["swing"]["occurrence"], mm("09:50"))
        self.assertEqual(by["10:05"]["swing"]["confirmation"], mm("10:05"))

    def test_first_swings_get_no_label_and_state_forms_with_two_highs_and_two_lows(self):
        by, _ = run(path(UP_PIVOTS))
        self.assertIsNone(by["10:05"]["swing"]["label"])                # first high
        self.assertIsNone(by["10:25"]["swing"]["label"])                # first low
        self.assertEqual(by["10:45"]["swing"]["label"], "HH")
        self.assertEqual((by["10:45"]["output"], by["10:45"]["reason"]), ("UNKNOWN", m.FORMING_REASON))
        self.assertEqual(by["11:05"]["swing"]["label"], "HL")
        self.assertEqual(by["11:05"]["output"], "UP")
        self.assertEqual(by["11:05"]["events"], ("FORMATION",))
        self.assertEqual(by["11:05"]["age"], 0)

    def test_continuation_increases_trend_age(self):
        by, _ = run(path(UP_PIVOTS + [109]))
        self.assertEqual(by["11:25"]["events"], ("CONTINUATION",))
        self.assertEqual(by["11:25"]["age"], 1)

    def test_tie_rule_left_strict_right_non_strict(self):
        items = [100, 101, 102, 105, 105, 103, 102, 101]
        bars = m.index_bars(candles(items))
        self.assertEqual(m.swing_check(bars, mm("09:45") + 15)[1]["occurrence"], mm("09:45"))   # first of the two
        self.assertEqual(m.swing_check(bars, mm("09:50") + 15), ("NONE", None))

    def test_outside_bar_is_not_used(self):
        items = [100, 101, (101.5, 99, 100), (105, 95, 100), 100.5, 100.2, 100]
        bars = m.index_bars(candles(items))
        self.assertEqual(m.swing_check(bars, mm("09:45") + 15), ("OUTSIDE", None))

    def test_gap_blocks_a_swing_but_does_not_reset_the_structure(self):
        items = path(UP_PIVOTS + [110, 125])
        items[25] = None                                                  # 11:35: inside L110's window
        by, _ = run(items)
        self.assertEqual(by["11:55"]["swingCheck"], "GAP")
        self.assertEqual(by["11:40"]["output"], "UNKNOWN")
        self.assertEqual(by["11:40"]["reason"], m.NO_BAR)
        self.assertEqual(by["11:45"]["internal"], "UP")
        self.assertEqual(by["11:45"]["retained"], by["11:30"]["retained"])
        check_second(self, items)

    def test_invalid_bar_counts_as_missing(self):
        items = path(UP_PIVOTS)
        items[8] = (104, 105, 104.5)                                      # high below low
        by, _ = run(items)
        self.assertEqual(by["10:15"]["reason"], m.NO_BAR)
        self.assertEqual(by["10:25"]["swingCheck"], "GAP")


class StateTests(unittest.TestCase):
    def test_break_then_reversal_with_missing_bar_keeping_internal_state(self):
        items = path([100, 110, 104, 115, 107, 120, 100, 112, 103, 108], spacing=6)
        items[39] = None                                                  # 12:45, mid-segment, blocks no swing
        by, recs = run(items)
        self.assertEqual(by["12:25"]["events"], ("BREAK",))
        self.assertEqual((by["12:25"]["output"], by["12:25"]["breakDir"], by["12:25"]["parent"]),
                         ("BROKEN", "down", "up"))
        miss = by["12:50"]
        self.assertEqual((miss["output"], miss["reason"]), ("UNKNOWN", m.NO_BAR))
        self.assertEqual((miss["internal"], miss["parent"], miss["breakDir"]), ("BROKEN", "up", "down"))
        self.assertEqual(miss["lastBreak"]["step"], mm("12:25"))
        self.assertEqual(miss["durationMin"], mm("12:50") - mm("12:25"))     # time keeps running
        self.assertEqual(miss["events"], ())
        self.assertEqual(by["12:55"]["output"], "BROKEN")
        rev = by["13:15"]
        self.assertEqual((rev["output"], rev["events"], rev["changedFrom"]), ("DOWN", ("REVERSAL",), ("BROKEN",)))
        self.assertEqual((rev["parent"], rev["age"]), ("down", 0))
        self.assertEqual(rev["lastBreak"]["step"], mm("12:25"))
        check_second(self, items)

    def test_break_checked_before_a_new_ll_confirmed_by_the_same_bar(self):
        items = path(UP_PIVOTS) + [118, 116, (117, 105, 108), (111, 106, 108), (109, 106, 106.5), 106]
        by, _ = run(items)
        r = by["11:40"]
        self.assertEqual(r["swing"]["label"], "LL")
        self.assertEqual((r["output"], r["events"], r["breakDir"]), ("BROKEN", ("BREAK",), "down"))
        check_second(self, items)

    def test_break_checked_before_a_replacement_low(self):
        items = path(UP_PIVOTS)[:17] + [108, 109, (108.5, 104.5, 108), (109.5, 105, 108), (108, 105, 106),
                                        (107.5, 105, 106), 106]
        by, _ = run(items)
        r = by["11:20"]
        self.assertEqual(r["swing"]["kind"], "REPLACEMENT")
        self.assertEqual(r["swing"]["label"], "HL")
        self.assertEqual((r["output"], r["events"]), ("BROKEN", ("BREAK",)))
        check_second(self, items)

    def test_discarded_swing_changes_nothing(self):
        items = path(UP_PIVOTS + [110, 118, 112])
        items[25] = None                                                  # blocks L110: two highs in a row
        by, _ = run(items)
        r = by["12:05"]
        self.assertEqual(r["swing"]["kind"], "DISCARDED")
        self.assertIsNone(r["swing"]["label"])
        self.assertEqual((r["events"], r["age"], r["output"]), ((), 1, "UP"))
        self.assertEqual(r["lastSwing"]["price"], 120)
        check_second(self, items)

    def test_replacement_keeping_up_is_not_continuation_and_earlier_records_stay(self):
        items = path(UP_PIVOTS + [110, 125, 115])
        items[25] = None
        by, recs = run(items)
        before = by["12:00"]
        r = by["12:05"]
        self.assertEqual((r["swing"]["kind"], r["swing"]["label"]), ("REPLACEMENT", "HH"))
        self.assertEqual((r["events"], r["age"], r["output"]), ((), 1, "UP"))
        self.assertEqual(before["lastSwing"]["price"], 120)                 # as-of, not rewritten
        self.assertEqual(r["lastSwing"]["price"], 125)
        check_second(self, items)

    def test_weakening_then_reversal_without_break(self):
        items = path([100, 110, 104, 115, 107, 120, 109, 116])
        items += [114.5, 113, 111.5, (112, 108, 109.5), (111, 108.5, 110), (111, 108.2, 110), 110.5, 111]
        by, recs = run(items)
        self.assertEqual(by["11:45"]["events"], ("CONTINUATION",))
        self.assertEqual(by["11:45"]["age"], 2)
        self.assertEqual(by["12:05"]["events"], ("WEAKENING",))
        self.assertEqual((by["12:05"]["output"], by["12:05"]["parent"], by["12:05"]["age"]),
                         ("RANGE-COMPRESSION", "up", None))
        rev = next(r for r in recs if "REVERSAL" in r["events"])
        self.assertEqual((rev["output"], rev["changedFrom"]), ("DOWN", ("RANGE-COMPRESSION",)))
        self.assertNotIn("BREAK", [e for r in recs for e in r["events"]])
        check_second(self, items)

    def test_up_never_becomes_down_in_one_step(self):
        rng = random.Random(7)
        for _ in range(200):
            items = [round(100 + rng.gauss(0, 1) * 3 + i * rng.choice((-0.2, 0.2)), 0) for i in range(75)]
            _, recs = run(items)
            for a, b in zip(recs, recs[1:]):
                if {a["internal"], b["internal"]} == {"UP", "DOWN"}:
                    self.fail("UP and DOWN switched in one step")

    def test_recovery_after_break(self):
        items = path([100, 110, 104, 115, 107, 120, 105, 125, 112, 130], spacing=6)
        by, recs = run(items)
        names = [e for r in recs for e in r["events"]]
        self.assertIn("BREAK", names)
        self.assertIn("RECOVERY", names)
        check_second(self, items)


class SecondReplayTests(unittest.TestCase):
    def test_random_days_agree(self):
        rng = random.Random(20261204)
        for n in range(400):
            price, items = 5000.0, []
            for i in range(75):
                price += rng.gauss(0, 4)
                c = round(price)
                h, l = c + rng.choice((0, 1, 2, 3)), c - rng.choice((0, 1, 2, 3))
                r = rng.random()
                if r < 0.04:
                    items.append(None)
                elif r < 0.06:
                    items.append((l - 1, h, c))                       # invalid
                else:
                    items.append((h, l, c))
            c = candles(items)
            mismatch = m.compare_replays(m.replay(c), second.replay(c, list(m.GRID)))
            self.assertEqual(mismatch, [], f"day {n}")


def S(minute, second=0):
    return minute * 60 + second


class VixAddTests(unittest.TestCase):
    def test_vix_validation_rejects_jump_and_accepts_new_level(self):
        pts = m.validate_vix([(S(600), 20.0, 1.0), (S(605), 478.0, 2.0), (S(610), 40.0, 3.0), (S(615), 41.0, 4.0)])
        self.assertEqual([p[3] for p in pts], [True, False, False, True])

    def test_asof_and_stale(self):
        pts = m.validate_vix([(S(600), 20.0, 100.0), (S(603), None, 120.0)])
        self.assertEqual(m.asof(pts, 610, "vix"), 20.0)
        self.assertIsNone(m.asof(pts, 611, "vix"))                       # 11 minutes old
        self.assertEqual(m.asof(pts, 613, "add"), 120.0)
        self.assertIsNone(m.asof(pts, 599, "vix"))                       # nothing at or before

    def test_point_seconds_are_not_visible_before_their_time(self):
        pts = m.validate_vix([(S(595), 20.0, 100.0), (S(600, 40), 25.0, 130.0)])
        self.assertEqual(m.asof(pts, 600, "vix"), 20.0)                  # 10:00:40 is after the 10:00 step
        self.assertEqual(m.asof(pts, 605, "add"), 130.0)
        old = m.validate_vix([(S(589, 50), 20.0, 1.0)])
        self.assertEqual(m.asof(old, 600, "vix"), 20.0)                  # 10 min 10 s: 10 whole minutes, not stale

    def test_parse_points_keeps_seconds_and_rejects_disorder(self):
        content = {"market_data": {"other_indexes_history": [{"time": "10:00:00", "vix": 20, "add": 1},
                                                             {"time": "10:00:30", "vix": 20, "add": 2}]}}
        self.assertEqual([p[0] for p in m.parse_points(content)], [S(600), S(600, 30)])
        content["market_data"]["other_indexes_history"].append({"time": "10:00:30", "vix": 20, "add": 3})
        with self.assertRaises(ValueError):
            m.parse_points(content)

    def test_anchor_tolerance(self):
        pts = m.validate_vix([(S(594), 20.0, 1.0), (S(596), 21.0, 2.0), (S(601), 22.0, 3.0)])
        self.assertEqual(m.anchor_value(pts, 600, "vix"), 21.0)
        self.assertIsNone(m.anchor_value(pts, 593, "vix"))

    def test_current_leg_refuses_an_unconfirmed_swing(self):
        rec = {"step": 600, "lastSwing": {"occurrence": 590, "confirmation": 605}}
        with self.assertRaises(m.LookAheadError):
            m.current_leg([], rec, "vix")

    def test_leg_and_efficiency(self):
        pts = m.validate_vix([(S(t), 20.0 + (t - 600) / 5, 0.0) for t in range(600, 621, 5)])
        out = m.leg(pts, 600, 620, "vix", 20.0)
        self.assertAlmostEqual(out["net"], 4 / 20 * 100)
        self.assertAlmostEqual(out["eff"], 1.0)
        flat = m.leg(pts, 600, 620, "add", 0.0)
        self.assertEqual(flat["net"], 0.0)
        self.assertIsNone(flat["eff"])                                     # 0 / 0

    def test_confirmation_classes_and_zero(self):
        self.assertEqual(m.confirmation("up", -1.0, 50.0), "CONFIRMED")
        self.assertEqual(m.confirmation("up", 1.0, -50.0), "NONE")
        self.assertEqual(m.confirmation("up", 0.0, 50.0), "CONFLICT")
        self.assertEqual(m.confirmation("down", 1.0, -5.0), "CONFIRMED")
        self.assertEqual(m.confirmation("down", 1.0, 5.0), "CONFLICT")
        self.assertEqual(m.confirmation("up", None, 5.0), "UNKNOWN")


class OutcomeTests(unittest.TestCase):
    def bars(self, start, prices):
        return {start + 5 * i: (p[0], p[1], p[2]) for i, p in enumerate(prices)}

    def test_path_measures_floor_and_single_normalization(self):
        t = 600
        bars = self.bars(t, [(101, 100.2, 100.5)] * 11 + [(102, 100.2, 101)])   # never below P_T
        out = m.path_measures(bars, t, 100.0, 2.0, 1)
        self.assertAlmostEqual(out["C"], 0.5)
        self.assertAlmostEqual(out["Xtrend"], 1.0)
        self.assertEqual(out["Xcounter"], 0.0)                             # never below P_T: floored
        self.assertAlmostEqual(out["A"], 1.0)

    def test_qa0_row_uses_bars_from_t_and_excludes_missing(self):
        t = 600
        bars = self.bars(t - 5, [(100, 100, 100)] + [(101, 99, 100)] * 12)
        rec = {"step": t, "output": "UP", "reason": None, "breakDir": None, "lastSwing": None, "stateEntry": t}
        facts = {"emDay": 10.0, "spxChange30mEm": -0.3, "openingRangeEm": 1.0}
        row = m.qa0_row("2026-05-01", rec, bars, facts, [])
        self.assertIsNone(row["excluded"])
        self.assertEqual(row["dMom"], -1)
        del bars[t + 30]
        self.assertEqual(m.qa0_row("2026-05-01", rec, bars, facts, [])["excluded"], "outcome bar missing or invalid")
        self.assertEqual(m.qa0_row("2026-05-01", rec, self.bars(t, []), facts, [])["excluded"], "no P_T")

    def test_breach_unresolved(self):
        bars = {m.LAST_LABEL - 5 * i: (100, 99, 99.5) for i in range(3)}
        self.assertIsNone(m.breach(bars, "CALL", 105, m.LAST_LABEL - 15))
        bars[m.LAST_LABEL - 15] = (106, 99, 100)
        self.assertTrue(m.breach(bars, "CALL", 105, m.LAST_LABEL - 15))
        full = {m.LAST_LABEL - 5 * i: (100, 99, 99.5) for i in range(4)}
        self.assertFalse(m.breach(full, "CALL", 105, m.LAST_LABEL - 15))


class StatisticsTests(unittest.TestCase):
    def summary(self, dev, ref, ci):
        return {"development": {"days": dev[0], "mean": dev[1]}, "reference": {"days": ref[0], "mean": ref[1]},
                "combined": {"days": dev[0] + ref[0], "mean": None, "ci": ci}}

    def test_signal_rules(self):
        self.assertEqual(m.signal(self.summary((30, 0.1), (30, 0.2), (0.01, 0.3)), 30), "SIGNAL")
        self.assertEqual(m.signal(self.summary((30, 0.1), (30, 0.2), (-0.01, 0.3)), 30), "WEAK")
        self.assertEqual(m.signal(self.summary((30, 0.1), (30, -0.2), (0.01, 0.3)), 30), "NONE")
        self.assertEqual(m.signal(self.summary((29, 0.1), (30, 0.2), (0.01, 0.3)), 30), "INSUFFICIENT EVIDENCE")

    def test_negative_momentum_difference_is_not_read_as_better(self):
        diff = self.summary((30, -0.1), (30, -0.2), (-0.3, -0.01))
        own = {"combined": {"mean": 0.2}}
        self.assertTrue(m.momentum_reading(diff, own).startswith("WEAKER"))
        self.assertTrue(m.momentum_reading(self.summary((30, 0.1), (30, 0.2), (0.01, 0.3)), own)
                        .startswith("STRONGER"))
        self.assertTrue(m.momentum_reading(self.summary((30, 0.1), (30, -0.2), (0.01, 0.3)), own)
                        .startswith("NOT DISTINGUISHABLE"))

    def test_bootstrap_uses_calendar_order(self):
        groups = m.by_period({"2026-09-02": 2.0, "2026-04-02": 1.0, "2026-04-01": 3.0})
        self.assertEqual([d for d, _ in groups["combined"]], ["2026-04-01", "2026-04-02", "2026-09-02"])
        self.assertEqual(m.block_ci([1.0, 2.0, 3.0]), m.block_ci([1.0, 2.0, 3.0]))

    def test_qva_counts_distinct_days(self):
        rows = []
        for day in range(12):
            date = f"2026-05-{day + 1:02d}"
            for state, orr in (("UP", 0.5), ("UP", 2.0), ("DOWN", 0.5)):
                for conf, c in (("CONFIRMED", 1.0), ("CONFLICT", 0.0)):
                    rows.append({"date": date, "excluded": None, "output": state, "openingRangeEm": orr,
                                 "conf": conf, "C": c, "A": c})
        out = m.qva(rows)
        self.assertEqual(out["tests"]["Q-VA-C"]["summary"]["development"]["days"], 12)
        self.assertEqual(out["tests"]["Q-VA-C"]["answer"], "INSUFFICIENT EVIDENCE")   # no reference days

    def test_qa1_answer(self):
        ok = {"development": {"AGAINST": (5, 10), "WITH": (1, 10)}, "reference": {"AGAINST": (4, 10), "WITH": (1, 10)},
              "combined": {"AGAINST": (9, 20), "WITH": (2, 20)}}
        self.assertEqual(m.qa1_answer(ok), "SIGNAL")
        short = {**ok, "reference": {"AGAINST": (4, 9), "WITH": (1, 10)}}
        self.assertEqual(m.qa1_answer(short), "INSUFFICIENT EVIDENCE")
        small = {**ok, "combined": {"AGAINST": (5, 20), "WITH": (3, 20)}}
        self.assertEqual(m.qa1_answer(small), "WEAK")

    def test_fisher(self):
        self.assertAlmostEqual(m.fisher(3, 1, 1, 3), 0.4857142857, places=6)


class AlignmentTests(unittest.TestCase):
    def test_alignment(self):
        up = {"output": "UP", "breakDir": None}
        self.assertEqual(m.alignment(up, "CALL"), "AGAINST")
        self.assertEqual(m.alignment(up, "PUT"), "WITH")
        broken = {"output": "BROKEN", "breakDir": "down"}
        self.assertEqual(m.alignment(broken, "PUT"), "BROKEN-TOWARD")
        self.assertEqual(m.alignment(broken, "CALL"), "BROKEN-AWAY")


class GuardAndExtractTests(unittest.TestCase):
    def test_read_guard_refuses_sealed_dates(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "2026-11-25.json").write_text("not json", encoding="utf-8")
            Path(d, "2026-11-24.json").write_text(json.dumps({"session": "closed"}), encoding="utf-8")
            self.assertEqual(m.day_dates(d), ["2026-11-24"])               # the later file is not opened
            with self.assertRaises(m.d10.ReadGuardError):
                m.load_content(d, "2026-11-25")
            with self.assertRaises(m.d10.ReadGuardError):
                m.load_candles(d, "2026-11-25")
            self.assertEqual(m.load_day(d, "2026-11-24")["status"], "closed")

    def test_extract_keeps_only_times_and_sides(self):
        run = {"details": {"trades": [
            {"date": "2026-05-04", "entryTime": "10:00:00", "side": "CALL", "exitTime": "10:30:00",
             "exitReason": "STOP_LOSS", "netPnl": -50.0, "shortStrike": 6000.0},
            {"date": "2026-05-05", "entryTime": "11:00:00", "side": "PUT", "exitTime": "15:45:00",
             "exitReason": "TIME_EXIT", "netPnl": 20.0, "shortStrike": 5900.0}]}}
        ex = m.extract(run)
        self.assertEqual(ex["entries"][0], {"date": "2026-05-04", "entryTime": "10:00:00", "side": "CALL"})
        self.assertEqual(ex["stops"], [{"date": "2026-05-04", "entryTime": "10:00:00", "side": "CALL",
                                        "stopTime": "10:30:00"}])
        self.assertEqual(m.extracted_problems(ex), [])
        ex["entries"][0]["netPnl"] = 1.0
        self.assertTrue(m.extracted_problems(ex))

    def test_trace_facts(self):
        run = {"details": {"trace": [{"date": "2026-05-04", "time": "10:30:00",
                                      "facts": {"emDay": 40.0, "spxChange30mEm": "x"}}]}}
        f = m.trace_facts(run)[("2026-05-04", 630)]
        self.assertEqual(f["emDay"], 40.0)
        self.assertIsNone(f["spxChange30mEm"])


class Q0Tests(unittest.TestCase):
    def test_q0_reports_every_step_and_entries(self):
        items = path(UP_PIVOTS + [109, 125, 112, 130, 118, 135, 125, 140, 130, 145, 135, 150, 140, 155, 145])
        c = candles(items)
        recs = m.replay(c)
        day = {"status": "ok", "records": recs, "byStep": {r["step"]: r for r in recs},
               "bars": m.index_bars(c), "points": []}
        ex = {"entries": [{"date": "2026-05-04", "entryTime": "10:00:00", "side": "CALL"},
                          {"date": "2026-05-04", "entryTime": "11:30:00", "side": "CALL"}],
              "stops": [{"date": "2026-05-04", "entryTime": "10:00:00", "side": "CALL", "stopTime": "10:30:00"}]}
        rep = m.q0({"2026-05-04": day, "2026-09-01": {"status": "closed"}}, ex)
        self.assertEqual(len(rep["perStep"]["development"]), len(m.GRID))
        self.assertEqual(rep["perStep"]["development"]["10:00"], {f"UNKNOWN ({m.FORMING_REASON})": 1})
        self.assertEqual(rep["atEntries"]["development"], {f"UNKNOWN ({m.FORMING_REASON})": 1, "AGAINST": 1})
        self.assertEqual(rep["statesAtEntries"]["development"], {f"UNKNOWN ({m.FORMING_REASON})": 1, "UP": 1})
        self.assertEqual(rep["firstKnown"]["development"], {"11:05": 1})
        self.assertEqual(rep["days"]["reference"]["closed"], 1)

    def test_unknown_at_ten_on_every_day(self):
        rng = random.Random(3)
        for _ in range(100):
            items = [100 + rng.gauss(0, 3) for _ in range(75)]
            by, _ = run(items)
            self.assertEqual(by["10:00"]["output"], "UNKNOWN")


def write_day(raw_dir, date, items, vix_step=0.05):
    cs = [{"t": label, "o": c, "h": h, "l": l, "c": c, "vwap": c} for label, h, l, c in candles(items)]
    hist = [{"time": m.hhmm(OPEN + 5 * i), "vix": 20 + vix_step * i, "add": 100 - 3 * i} for i in range(76)]
    Path(raw_dir, f"{date}.json").write_text(json.dumps(
        {"market_data": {"spx": {"candles_5m": cs}, "other_indexes_history": hist}}), encoding="utf-8")


DAY_PIVOTS = UP_PIVOTS + [109, 125, 112, 130, 118, 135, 125, 140, 130, 145, 135, 150, 140, 155, 145]


class EndToEndTests(unittest.TestCase):
    def test_run_q0_on_synthetic_files(self):
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d, "raw")
            raw.mkdir()
            write_day(raw, "2026-05-04", path(DAY_PIVOTS))
            write_day(raw, "2026-09-01", path(DAY_PIVOTS))
            Path(raw, "2026-11-25.json").write_text("sealed", encoding="utf-8")
            ex = {"source": {"runId": m.RUNS[m.BASE]},
                  "entries": [{"date": "2026-05-04", "entryTime": "11:30:00", "side": "PUT"}],
                  "stops": [{"date": "2026-05-04", "entryTime": "11:30:00", "side": "PUT", "stopTime": "12:00:00"}]}
            Path(d, "ex.json").write_text(json.dumps(ex), encoding="utf-8")
            rep = m.run_q0(str(raw), str(Path(d, "ex.json")), str(Path(d, "q0")), require_clean=False)
            self.assertEqual(rep["secondReplay"], {"daysChecked": 2, "mismatchedDays": 0})
            self.assertNotIn("2026-11-25", rep["readDates"])
            self.assertEqual(rep["q0"]["atEntries"]["development"], {"WITH": 1})
            self.assertTrue(Path(d, "q0.json").exists() and Path(d, "q0.md").exists())
            self.assertEqual(sorted(rep["rawFiles"]["files"]), ["2026-05-04", "2026-09-01"])
            with self.assertRaises(FileExistsError):                       # create-only
                m.run_q0(str(raw), str(Path(d, "ex.json")), str(Path(d, "q0")), require_clean=False)

    def test_score_on_synthetic_runs(self):
        with tempfile.TemporaryDirectory() as raw:
            write_day(raw, "2026-05-04", path(DAY_PIVOTS))
            write_day(raw, "2026-09-01", path(DAY_PIVOTS), vix_step=-0.05)
            days = {date: m.load_day(raw, date, second) for date in m.day_dates(raw)}
            self.assertTrue(all(not d["mismatches"] for d in days.values()))
            spx_at = days["2026-05-04"]["bars"][mm("11:25")][2]
            trades = [{"date": "2026-05-04", "entryTime": "11:30:00", "side": "CALL", "shortStrike": spx_at + 5,
                       "longStrike": spx_at + 10, "spxAtEntry": spx_at, "vixAtEntry": 20.0, "exitTime": "11:40:00",
                       "exitReason": "STOP_LOSS", "netPnl": -40.0, "entryFill": 0.5, "distanceAt60mEm": None},
                      {"date": "2026-09-01", "entryTime": "10:00:00", "side": "PUT", "shortStrike": 90.0,
                       "longStrike": 85.0, "spxAtEntry": 104.0, "vixAtEntry": 20.0, "exitTime": "15:45:00",
                       "exitReason": "TIME_EXIT", "netPnl": 20.0, "entryFill": 0.5, "distanceAt60mEm": None}]
            runs = {c: {"details": {"trades": [dict(t) for t in trades]}} for c in m.CELLS}
            facts = {(date, t): {"emDay": 10.0, "spxChange30mEm": 0.2, "openingRangeEm": 1.0, "vixChange30mPct": -1.0,
                                 "addChange15m": 5.0, "vix": 20.0, "add": 100.0, "spx": None}
                     for date in days for t in m.GRID}
            rep = m.score(days, runs, facts)
            self.assertEqual(rep["qa1"]["groups"]["AGAINST"]["development"]["entries"], 1)
            self.assertEqual(rep["qa1"]["groups"][f"UNKNOWN ({m.FORMING_REASON})"]["reference"]["entries"], 1)
            self.assertEqual(rep["qa1"]["answer"], "INSUFFICIENT EVIDENCE")
            self.assertTrue(rep["qa1"]["groups"]["AGAINST"]["development"]["resolved"] == 1)
            stop = rep["qb"]["stops"][0]
            self.assertEqual((stop["entry"], stop["stop"]), ("11:30", "11:40"))
            self.assertEqual(stop["cls"], "L")                              # the strike is touched later (A025)
            self.assertEqual(rep["qa0"]["tests"]["Q-A0-C"]["answer"], "INSUFFICIENT EVIDENCE")
            self.assertEqual(len(rep["qa0"]["perStep"]), 10)
            self.assertIn("Q-VA-A", rep["qva"]["tests"])


def random_items(rng, n=75):
    price, items = 5000.0, []
    for _ in range(n):
        price += rng.gauss(0, 4)
        c = round(price)
        h, l = c + rng.choice((0, 1, 2, 3)), c - rng.choice((0, 1, 2, 3))
        r = rng.random()
        items.append(None if r < 0.03 else (h, l, c))
    return items


class PropertyTests(unittest.TestCase):
    """Rules checked on many random days (main replay; the second replay agrees on every field)."""

    def days(self):
        rng = random.Random(99)
        for _ in range(600):
            yield [r for r in m.replay(candles(random_items(rng)))]

    def test_resolution_needs_retained_post_break_high_and_low(self):
        early_swings_in_broken = {"NEW": 0, "REPLACEMENT": 0}
        for recs in self.days():
            bar, types = None, set()
            for r in recs:
                if "BREAK" in r["events"]:
                    bar, types = r["lastBreak"]["bar"], set()
                    if r["internal"] != "BROKEN":
                        self.fail("BREAK without BROKEN")
                    continue
                if bar is None:
                    continue
                s = r["swing"]
                if s and s["kind"] != "DISCARDED":
                    if s["occurrence"] > bar:
                        types.add(s["type"])
                    else:
                        early_swings_in_broken[s["kind"]] += 1    # at or before the break bar: never counts
                resolved = r["changedFrom"] and r["changedFrom"][-1] == "BROKEN"
                if resolved:
                    self.assertEqual(types, {"H", "L"})
                    bar = None
                elif r["internal"] == "BROKEN":
                    self.assertNotEqual(types, {"H", "L"})
        self.assertGreater(early_swings_in_broken["REPLACEMENT"], 0)
        self.assertGreater(early_swings_in_broken["NEW"], 0)

    def test_broken_resolving_to_a_range_clears_the_parent(self):
        seen = 0
        for recs in self.days():
            for r in recs:
                if r["changedFrom"] and r["changedFrom"][-1] == "BROKEN" and r["internal"] in m.RANGES:
                    seen += 1
                    self.assertEqual(r["parent"], "none")
                    self.assertIn("RANGE ENTRY", r["events"])
        self.assertGreater(seen, 0)

    def test_last_break_is_the_latest_break(self):
        for recs in self.days():
            latest = None
            for r in recs:
                if "BREAK" in r["events"]:
                    latest = r["step"]
                self.assertEqual(None if r["lastBreak"] is None else r["lastBreak"]["step"], latest)

    def test_state_entry_changes_exactly_with_the_internal_state(self):
        for recs in self.days():
            for a, b in zip(recs, recs[1:]):
                changed = a["internal"] != b["internal"] or bool(b["changedFrom"])
                self.assertEqual(b["stateEntry"] == b["step"], changed)
                if b["swingCheck"] == "NO BAR":
                    self.assertEqual((b["stateEntry"], b["internal"]), (a["stateEntry"], a["internal"]))

    def test_records_do_not_depend_on_later_bars(self):
        rng = random.Random(5)
        for _ in range(100):
            c = candles(random_items(rng))
            full = {r["step"]: r for r in m.replay(c)}
            for t in (mm("10:30"), mm("12:00"), mm("14:30")):
                cut = [x for x in c if mm(x[0]) <= t - 5]
                self.assertEqual(m.replay(cut)[m.GRID.index(t)], full[t])


class MoreOutcomeTests(unittest.TestCase):
    def test_horizon_excludes_the_bar_before_t_and_ends_at_t_plus_55(self):
        t = 600
        bars = {t - 5: (200.0, 100.0, 100.0)}                           # a spike before T must not count
        bars.update({t + 5 * i: (101.0, 99.0, 100.0) for i in range(11)})
        bars[t + 55] = (101.0, 99.0, 100.8)
        out = m.path_measures(bars, t, 100.0, 1.0, 1)
        self.assertAlmostEqual(out["Xtrend"], 1.0)
        self.assertAlmostEqual(out["C"], 0.8)

    def test_entry_outcomes(self):
        bars = {mm("14:00") + 5 * i: (100.0 + i * 0.1, 99.0, 100.0) for i in range(21)}
        c = [(m.hhmm(k), v[0], v[1], v[2]) for k, v in sorted(bars.items())] + [("13:55", 100.0, 100.0, 100.0)]
        trade = {"entryTime": "14:00:00", "side": "CALL", "shortStrike": 110.0, "spxAtEntry": 100.0,
                 "vixAtEntry": 20.0}
        trade["distanceAt60mEm"] = m.d12.measures(c, "14:00:00", "CALL", 110.0, 100.0, 20.0)["d60"]
        out = m.entry_outcomes(trade, bars, c, {"emDay": 10.0, "openingRangeEm": 1.5})
        self.assertFalse(out["breach"])
        self.assertAlmostEqual(out["initialEm"], 1.0)
        self.assertAlmostEqual(out["maeEm"], max(0.0, 100.0 + 20 * 0.1 - 100.0) / 10.0)
        self.assertAlmostEqual(out["cushionUsed"], 2.0 / 10.0)
        self.assertAlmostEqual(out["d60EmDay"], 1.0)                     # close of 14:55 is 100
        self.assertTrue(out["d60Parity"])
        late = dict(trade, entryTime="14:50:00")
        self.assertIsNone(m.entry_outcomes(late, bars, c, {"emDay": 10.0})["d60EmDay"])   # after 14:45

    def test_step_of_refuses_off_grid_times(self):
        self.assertEqual(m.step_of("10:05:00"), 605)
        with self.assertRaises(ValueError):
            m.step_of("10:07:00")

    def test_persistence(self):
        bars = {mm("10:55"): (1, 1, 100.0), mm("11:00"): (1, 1, 101.0), mm("11:05"): (1, 1, 100.5),
                mm("11:10"): (1, 1, 101.5), mm("11:15"): (1, 1, 102.5)}
        out = m.persistence(bars, "CALL", mm("11:00"), mm("11:20"))
        self.assertEqual(out["towardRun"], 2)
        self.assertAlmostEqual(out["pathEff"], 2.5 / 3.5)

    def test_qb_stop_uses_only_records_up_to_the_stop(self):
        items = path(DAY_PIVOTS)
        c = candles(items)
        recs = m.replay(c)
        t = {"date": "2026-05-04", "entryTime": "11:30:00", "exitTime": "12:30:00", "side": "CALL",
             "shortStrike": 130.0, "longStrike": 135.0}
        out = m.qb_stop(t, recs, m.index_bars(c), c, {"emDay": 10.0}, [])
        self.assertEqual((out["entry"], out["stop"]), ("11:30", "12:30"))
        self.assertTrue(all(step <= "12:30" for step, _ in out["events"]))
        self.assertIn("stateChanges", out)
        self.assertIsNotNone(out["outputEntry"])


class MoreStatisticsTests(unittest.TestCase):
    def test_interval_must_lie_on_the_shared_sign(self):
        s = {"development": {"days": 30, "mean": 0.1}, "reference": {"days": 30, "mean": 0.2},
             "combined": {"days": 60, "mean": 0.15, "ci": (-0.3, -0.01)}}
        self.assertEqual(m.signal(s, 30), "WEAK")

    def test_qva_median_split_and_unknown_exclusion(self):
        rows = []
        for day in range(10):
            for date in (f"2026-05-{day + 1:02d}", f"2026-09-{day + 1:02d}"):
                for orr, conf, c in ((0.5, "CONFIRMED", 2.0), (0.5, "NONE", 1.0), (3.0, "CONFIRMED", 5.0),
                                     (3.0, "CONFLICT", 1.0), (3.0, "UNKNOWN", 99.0)):
                    rows.append({"date": date, "excluded": None, "output": "UP", "openingRangeEm": orr,
                                 "conf": conf, "C": c, "A": c})
        out = m.qva(rows)
        s = out["tests"]["Q-VA-C"]["summary"]
        self.assertEqual((s["development"]["days"], s["reference"]["days"]), (10, 10))
        self.assertAlmostEqual(s["development"]["mean"], (1.0 + 4.0) / 2)   # equal-weight strata
        self.assertEqual(out["tests"]["Q-VA-C"]["answer"], "SIGNAL")
        self.assertEqual(out["excluded"]["confirmation UNKNOWN"], 20)


class DriverTests(unittest.TestCase):
    def test_provenance_fails_closed(self):
        old = m._git
        try:
            m._git = lambda *a: (128, "")
            prov = m.provenance()
            self.assertFalse(prov["ok"])
            with self.assertRaises(ValueError):
                m.check_provenance(prov, True)
        finally:
            m._git = old

    def test_outputs_are_create_only_and_written_after_rendering(self):
        with tempfile.TemporaryDirectory() as d:
            prefix = str(Path(d, "x"))
            with self.assertRaises(RuntimeError):
                m.write_outputs(prefix, {}, lambda r: (_ for _ in ()).throw(RuntimeError("render")))
            self.assertFalse(Path(d, "x.json").exists())
            Path(d, "x.md").write_text("old", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                m.write_outputs(prefix, {}, lambda r: "new")
            self.assertFalse(Path(d, "x.json").exists())

    def test_run_extract_checks_the_run(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "r.json").write_text(json.dumps({"runId": "other", "details": {"trades": []}}), encoding="utf-8")
            with self.assertRaises(ValueError):
                m.run_extract(str(Path(d, "r.json")), str(Path(d, "ex.json")))
            Path(d, "b.json").write_text(json.dumps({"runId": m.RUNS[m.BASE], "status": "COMPLETED",
                                                     "details": {"trades": []}}), encoding="utf-8")
            with self.assertRaises(ValueError):                           # not 111 entries and 34 stops
                m.run_extract(str(Path(d, "b.json")), str(Path(d, "ex.json")))
            self.assertFalse(Path(d, "ex.json").exists())

    def test_run_q0_stops_on_a_second_replay_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            write_day(d, "2026-05-04", path(DAY_PIVOTS))
            Path(d, "ex.json").write_text(json.dumps({"source": {"runId": m.RUNS[m.BASE]}, "entries": [],
                                                      "stops": []}), encoding="utf-8")

            class Wrong:
                @staticmethod
                def replay(c, steps):
                    out = second.replay(c, steps)
                    out[-1] = dict(out[-1], output="DOWN")
                    return out

            old = m.load_second
            try:
                m.load_second = lambda: Wrong
                with self.assertRaises(ValueError):
                    m.run_q0(d, str(Path(d, "ex.json")), str(Path(d, "q0")), require_clean=False)
            finally:
                m.load_second = old
            self.assertFalse(Path(d, "q0.json").exists())


class RunScoreTests(unittest.TestCase):
    """run_score's guards on synthetic runs that pass M011's run checks."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        d = Path(self.dir.name)
        self.raw = d / "raw"
        self.raw.mkdir()
        write_day(self.raw, "2026-05-04", path(DAY_PIVOTS))
        manifest = {"engineCommit": m.m11.COMMIT, "engineDirty": False, "dataFiles": {}, "dataHash": "h",
                    "closedDates": [], "missingDates": [], "assumptions": {"pricingHash": "p"}}
        trade = {"date": "2026-05-04", "entryTime": "11:30:00", "side": "CALL", "shortStrike": 200.0,
                 "longStrike": 205.0, "spxAtEntry": 110.0, "vixAtEntry": 20.0, "exitTime": "11:40:00",
                 "exitReason": "STOP_LOSS", "netPnl": -40.0, "entryFill": 0.5, "distanceAt60mEm": None}

        def run(cell):
            mf = json.loads(json.dumps(manifest))
            sc = m.m11.CELL_SCENARIOS[cell]
            if sc:
                mf["assumptions"]["priceScenario"] = {"entryMultiplier": sc[0], "markMultiplier": sc[1]}
            return {"runId": m.RUNS[cell], "status": "COMPLETED", "startDate": m.SPAN[0], "endDate": m.SPAN[1],
                    "dataDates": ["2026-05-04"], "manifest": mf,
                    "details": {"trades": [dict(trade)], "trace": [], "days": [], "dataErrors": []}}

        self.paths = {}
        for c in m.CELLS:
            self.paths[c] = str(d / f"{c}.json")
            Path(self.paths[c]).write_text(json.dumps(run(c)), encoding="utf-8")
        self.d015 = str(d / "d015.json")
        Path(self.d015).write_text(json.dumps({**run("1-1"), "runId": m.D015}), encoding="utf-8")
        for name in ("a025", "a026"):
            Path(d, name).write_text(name, encoding="utf-8")
        self.bound = {"A025 result": str(d / "a025"), "A026 result": str(d / "a026")}
        self.commit = m.provenance()["commit"]

    def tearDown(self):
        self.dir.cleanup()

    def q0(self, commit, files):
        path_ = Path(self.dir.name, f"q0-{len(list(Path(self.dir.name).glob('q0-*')))}.json")
        path_.write_text(json.dumps({"provenance": {"commit": commit, "ok": True}, "rawFiles": {"files": files}}),
                         encoding="utf-8")
        return str(path_)

    def score(self, q0):
        return m.run_score(str(self.raw), self.paths, self.d015, str(Path(self.dir.name, "out")), q0, self.bound,
                           require_clean=False)

    def raw_files(self):
        m.load_content(str(self.raw), "2026-05-04")
        return {"2026-05-04": m.RAW_HASHES["2026-05-04"]}

    def test_scripts_must_match_q0s_commit(self):
        with self.assertRaisesRegex(ValueError, "scripts/ differs"):
            self.score(self.q0("0" * 40, self.raw_files()))

    def test_raw_files_must_match_q0s(self):
        with self.assertRaisesRegex(ValueError, "raw files differ"):
            self.score(self.q0(self.commit, {"2026-05-04": "x"}))

    def test_base_classes_must_match_a025(self):
        with self.assertRaisesRegex(ValueError, "differ from A025"):
            self.score(self.q0(self.commit, self.raw_files()))
        self.assertFalse(Path(self.dir.name, "out.json").exists())

    def test_render_score(self):
        days = {"2026-05-04": m.load_day(str(self.raw), "2026-05-04", second)}
        runs = {c: json.loads(Path(self.paths[c]).read_text(encoding="utf-8")) for c in m.CELLS}
        rep = m.score(days, runs, {})
        text = m.render_score({"provenance": {"commit": "c"}, "inputs": {}, "secondReplay": {"mismatches": 0}, **rep})
        self.assertIn("Q-A0-C", text)
        self.assertIn("No SIGNAL and no exit rule follows from Q-B.", text)


if __name__ == "__main__":
    unittest.main()
