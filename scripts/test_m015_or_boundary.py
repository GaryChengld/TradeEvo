"""Synthetic tests for scripts/m015-or-boundary.py and its second replay (no real data is read)."""
import copy
import importlib.util
import math
import random
import sys
import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


m = _load("m015", "m015-or-boundary.py")
chk = _load("m015check", "m015-or-boundary-check.py")


def bar(h, l, c, v=None):
    return m.Bar(D(str(h)), D(str(l)), D(str(c)), D(str(c if v is None else v)))


def points(vix=20.0, add=0.0):
    return [(sec * 60, vix, add, True) for sec in range(9 * 60 + 30, 16 * 60, 1)]


def mkday(seq, high=110, low=90, status="FULL", date="2026-05-04", gaps=()):
    """Bars 09:30..09:55 inside the range, then seq from the 10:00 label on (None = missing)."""
    bars = {lab: bar(high, low, 100) if lab == 595 else bar(105, 95, 100) for lab in range(570, 600, 5)}
    for i, b in enumerate(seq):
        lab = 600 + 5 * i
        if b is not None and lab not in gaps:
            bars[lab] = b
    return {"status": "ok", "date": date, "points": points(),
            "range": {"or1000Status": status, "or1000Type": status, "or1000High": D(high), "or1000Low": D(low)},
            "bars": bars}


def events(day):
    return [(e["side"], e["type"], m.hhmm(e["usable"])) for e in m.day_events(m.replay(day))]


def rec(day, hh):
    return {r["step"]: r for r in m.replay(day)}[int(hh[:2]) * 60 + int(hh[3:])]


def random_day(rng, n=72, date="2026-05-04", missing=0.05):
    seq, p = [], 100
    for _ in range(n):
        o = p
        c = o + rng.randint(-3, 3)
        c = min(max(c, 80), 120)
        h, l = max(o, c) + rng.randint(0, 2), min(o, c) - rng.randint(0, 2)
        seq.append(None if rng.random() < missing else bar(h, l, c, c + rng.randint(-2, 2)))
        p = c
    return mkday(seq, date=date)


INSIDE = bar(105, 100, 102)


class StateMachine(unittest.TestCase):
    def test_touch_is_a_test_and_a_close_at_the_level_is_not_a_break(self):
        d = mkday([bar(110, 100, 110)])
        self.assertEqual(events(d), [("HIGH", "TEST", "10:05")])
        self.assertEqual(rec(d, "10:05")["location"], "INSIDE")
        self.assertEqual(rec(d, "10:05")["HIGH"]["state"], "TESTED")

    def test_rejection_needs_a_later_close_below_the_test_bar_low(self):
        d = mkday([bar(111, 105, 108), bar(109, 104, 105), bar(107, 103, 104.99)])
        self.assertEqual(events(d), [("HIGH", "TEST", "10:05"), ("HIGH", "REJECTION", "10:15")])
        e = m.day_events(m.replay(d))[1]
        self.assertEqual((e["origin"], e["bar"], e["usable"]), (600, 610, 615))

    def test_pressure_pullbacks_and_rejection_against_the_newest_test_bar(self):
        d = mkday([bar(110, 106, 107), bar(108, 104, 106), bar(110.5, 107, 108), bar(109, 100, 108),
                   bar(110, 108, 109), bar(109, 105, 107.9)])
        ev = [e for e in m.day_events(m.replay(d))]
        self.assertEqual([e["type"] for e in ev], ["TEST", "PRESSURE", "PRESSURE", "REJECTION"])
        pb = lambda e: [(p["depth"], p["status"], p["barsBetween"], p["minutes"]) for p in e["pullbacks"]]
        self.assertEqual(pb(ev[1]), [(D(6), "CONFIRMED", 1, 5)])   # 110 - 104 (between); test lows 106, 107
        self.assertEqual(pb(ev[2]), [(D(6), "CONFIRMED", 1, 5), (D(10), "CONFIRMED", 1, 5)])   # 110 - 100: deeper
        self.assertEqual((ev[1]["shrinking"], ev[2]["shrinking"]), ("NOT_APPLICABLE", "NOT_SHRINKING"))
        self.assertEqual(ev[2]["tests"], 3)
        self.assertEqual(ev[3]["origin"], 600)                     # the cycle's first test bar

    def test_shrinking_pullbacks_confirmed(self):
        # tests at 10:00, 10:10, 10:20 (lows 109, 108, 107); between lows 104 then 106: depths 6, 4
        d = mkday([bar(110, 109, 109.5), bar(109.5, 104, 109.2), bar(110, 108, 109), bar(109.5, 106, 108.5),
                   bar(110, 107, 109)])
        ev = [e for e in m.day_events(m.replay(d)) if e["type"] == "PRESSURE"]
        self.assertEqual([p["depth"] for p in ev[-1]["pullbacks"]], [D(6), D(4)])
        self.assertEqual(ev[-1]["shrinking"], "SHRINKING")


    def test_a_test_bar_closing_far_below_is_pressure_not_rejection(self):
        d = mkday([bar(110, 106, 107), bar(110, 95, 96)])
        self.assertEqual([t for _, t, _ in events(d)], ["TEST", "PRESSURE"])

    def test_close_at_reference_low_is_not_rejection(self):
        d = mkday([bar(110, 106, 107), bar(108, 105, 106)])
        self.assertEqual([t for _, t, _ in events(d)], ["TEST"])

    def test_pressure_then_break_hold_retest_reversal_and_new_cycle(self):
        d = mkday([bar(110, 106, 107), bar(110, 106, 108), bar(112, 108, 111), bar(113, 110.5, 112),
                   bar(112, 109, 111), bar(111, 108, 109), bar(110, 107, 108)])
        ev = m.day_events(m.replay(d))
        self.assertEqual([e["type"] for e in ev],
                         ["TEST", "PRESSURE", "BREAK", "HOLD", "RETEST_HELD", "BREAKOUT_REVERSAL", "TEST"])
        self.assertEqual(ev[2]["testsBefore"], 2)
        self.assertEqual(ev[3]["origin"], 610)                     # the break bar
        self.assertEqual(ev[6]["cycle"], 2)
        self.assertEqual(rec(d, "10:20")["HIGH"]["state"], "HELD")
        self.assertEqual(rec(d, "10:20")["location"], "ABOVE")

    def test_failed_breakout_bar_is_not_also_a_test(self):
        d = mkday([bar(112, 108, 111), bar(112, 105, 106), bar(110, 104, 105)])
        self.assertEqual([t for _, t, _ in events(d)], ["BREAK", "FAILED_BREAKOUT", "TEST"])
        self.assertEqual(rec(d, "10:10")["HIGH"]["state"], "FAILED")

    def test_missing_bar_keeps_a_pending_break_and_records_the_gap(self):
        d = mkday([bar(112, 108, 111), None, bar(113, 110, 112)])
        ev = m.day_events(m.replay(d))
        self.assertEqual([(e["type"], m.hhmm(e["usable"])) for e in ev], [("BREAK", "10:05"), ("HOLD", "10:15")])
        self.assertEqual(ev[1]["gapMinutes"], 5)
        r = rec(d, "10:10")
        self.assertFalse(r["valid"])
        self.assertEqual((r["location"], r["HIGH"]["state"], r["HIGH"]["since"]), ("UNKNOWN", "BREAK_PENDING", 605))

    def test_whole_range_bar_gives_only_close_based_events(self):
        d = mkday([bar(110, 106, 107), bar(111, 89, 100), bar(108, 101, 102)])
        # the whole-range 10:05 bar (step 10:10) gives no pressure, rejection or low-side test, though its close
        # (100) is below the reference low (106) and its low (89) is below Lo; the next normal bar rejects
        self.assertEqual(events(d), [("HIGH", "TEST", "10:05"), ("HIGH", "REJECTION", "10:15")])
        r = rec(d, "10:10")
        self.assertTrue(r["ambiguous"])
        self.assertEqual((r["events"], r["HIGH"]["state"], r["LOW"]["state"]), ([], "TESTED", "UNTESTED"))
        self.assertEqual(rec(d, "10:15")["HIGH"]["state"], "REJECTED")
        d2 = mkday([bar(112, 89, 111)])
        self.assertEqual(events(d2), [("HIGH", "BREAK", "10:05")])   # close-based rules still apply

    def test_both_sides_in_one_bar_and_two_sided(self):
        d = mkday([bar(112, 108, 111), bar(111, 88, 89)])
        self.assertEqual(events(d), [("HIGH", "BREAK", "10:05"), ("HIGH", "FAILED_BREAKOUT", "10:10"),
                                     ("LOW", "BREAK", "10:10")])
        self.assertEqual(rec(d, "10:10")["twoSided"], 610)
        self.assertIsNone(rec(d, "10:05")["twoSided"])

    def test_range_unknown_day_has_no_records(self):
        d = mkday([bar(112, 108, 111)], status="UNKNOWN")
        d["range"]["or1000Status"] = "UNKNOWN"
        self.assertEqual(m.replay(d), [])

    def test_ten_oclock_record_and_earliest_usable_times(self):
        d = mkday([bar(110, 100, 105), bar(111, 101, 102), bar(104, 99, 100)])
        r = rec(d, "10:00")
        self.assertEqual((r["HIGH"]["state"], r["LOW"]["state"], r["events"]), ("UNTESTED", "UNTESTED", []))
        self.assertEqual(events(d)[0][2], "10:05")


class PullbackOrderUnknown(unittest.TestCase):
    """No pullback depth or flag may depend on the order of high and low inside one bar."""

    def pullbacks(self, seq):
        ev = [e for e in m.day_events(m.replay(mkday(seq))) if e["type"] == "PRESSURE"]
        return ev[-1]["pullbacks"], ev[-1]["shrinking"]

    def test_consecutive_test_bars_have_no_confirmed_depth(self):
        p, s = self.pullbacks([bar(110, 104, 106), bar(110.5, 103, 107)])
        self.assertEqual((p[-1]["depth"], p[-1]["status"], p[-1]["barsBetween"]), (None, "AMBIGUOUS", 0))
        self.assertEqual(s, "NOT_APPLICABLE")

    def test_a_test_bar_low_below_the_between_low_is_ambiguous(self):
        # the new test bar's own low (103) is below the bar between (104): it may come before or after its high
        p, _ = self.pullbacks([bar(110, 106, 107), bar(108, 104, 106), bar(110.5, 103, 107)])
        self.assertEqual((p[-1]["depth"], p[-1]["status"]), (D(6), "AMBIGUOUS"))   # 6 is a lower bound

    def test_an_ambiguous_bar_between_gives_no_event_and_an_ambiguous_pullback(self):
        d = mkday([bar(110, 106, 107), bar(111, 89, 106.5), bar(110.5, 107, 108)])
        ev = m.day_events(m.replay(d))
        self.assertEqual([(e["side"], e["type"]) for e in ev], [("HIGH", "TEST"), ("HIGH", "PRESSURE")])
        self.assertEqual((ev[1]["pullbacks"][0]["depth"], ev[1]["pullbacks"][0]["status"]), (D(21), "AMBIGUOUS"))

    def test_a_missing_bar_between_is_incomplete(self):
        p, _ = self.pullbacks([bar(110, 106, 107), bar(108, 104, 106), None, bar(110.5, 107, 108)])
        self.assertEqual((p[-1]["depth"], p[-1]["status"], p[-1]["barsBetween"], p[-1]["minutes"]),
                         (D(6), "INCOMPLETE", 1, 10))

    def test_unknown_pullback_makes_the_flag_unknown_never_shrinking(self):
        _, s = self.pullbacks([bar(110, 109, 109.5), bar(109.5, 104, 109.2), bar(110, 108, 109), None,
                               bar(110, 108.5, 109)])
        self.assertEqual(s, "UNKNOWN")

    def test_the_low_side_mirrors(self):
        seq = [bar(110, 109, 109.5), bar(109.5, 104, 109.2), bar(110, 108, 109), bar(109.5, 106, 108.5),
               bar(110, 107, 109)]
        flipped = [m.Bar(200 - b.l, 200 - b.h, 200 - b.c, 200 - b.vwap) for b in seq]
        ev = [e for e in m.day_events(m.replay(mkday(flipped))) if e["type"] == "PRESSURE"]
        self.assertEqual(ev[-1]["side"], "LOW")
        self.assertEqual(([p["depth"] for p in ev[-1]["pullbacks"]], ev[-1]["shrinking"]),
                         ([D(6), D(4)], "SHRINKING"))


class TwoSidedAndVix(unittest.TestCase):
    def test_two_sided_is_known_only_from_the_second_break(self):
        d = mkday([bar(112, 108, 111), bar(111, 100, 101), bar(101, 95, 96), bar(95, 88, 89)] + [INSIDE] * 3)
        recs = {r["step"]: r for r in m.replay(d)}
        for t in (605, 610, 615):
            self.assertIsNone(recs[t]["twoSided"])
            self.assertIsNone(recs[t]["twoSidedInfo"])
        self.assertEqual(recs[620]["twoSidedInfo"], {"available": 620, "first": {"side": "HIGH", "bar": 600,
                                                                                   "usable": 605},
                                                     "second": {"side": "LOW", "bar": 615, "usable": 620}})
        self.assertEqual(recs[635]["twoSided"], 620)

    def test_vix_unknown_never_changes_the_replay(self):
        rng = random.Random(17)
        for _ in range(30):
            d = random_day(rng)
            a = m.replay(d)
            d["points"] = []
            self.assertEqual(a, m.replay(d))

    def test_vix_unknown_skips_only_the_statistical_observation(self):
        d = mkday([bar(110, 106, 107), bar(108, 104, 105)] + [INSIDE] * 70)
        d["points"] = [p for p in points() if not 600 * 60 <= p[0] <= 640 * 60]  # stale 10:51-10:55 -> known again
        d["records"] = m.replay(d)
        d["byStep"] = {r["step"]: r for r in d["records"]}
        self.assertEqual([e["type"] for e in m.day_events(d["records"])], ["TEST", "REJECTION"])
        self.assertEqual(m.day_events(d["records"])[1]["usable"], 610)
        f = m.facts_at(d, 610)
        self.assertEqual((f["em60"], f["spx"], f["vwapSign"]), (None, 105.0, 0))   # price facts kept, EM UNKNOWN
        obs, skipped = m.observations({"2026-05-04": d}, with_outcomes=False)
        self.assertNotIn(610, {o["t"] for o in obs})
        self.assertGreater(skipped["VIX unknown"], 0)
        self.assertEqual(m.first_event_funnel({"2026-05-04": d}, obs, "REJECTION"), {"VIX unknown at T": 1})

    def test_vwap_side_exact_and_equal(self):
        d = mkday([bar(105, 100, 102, v=102)] + [bar(105, 100, 102, v=101.99)] * 71)
        f = m.facts_at(d, 605)
        self.assertEqual(f["vwapSign"], 0)
        hi = m.side_facts(f, d, "HIGH")
        self.assertEqual(m.stratum_keys({"facts": hi, "type": "FULL", "bucket": None},
                                        {"widthEm": {}, "vix": None})["vwapSide"], "close at or away")
        f2 = m.facts_at(d, 610)
        self.assertEqual((m.side_facts(f2, d, "HIGH")["vwapSide"], m.side_facts(f2, d, "LOW")["vwapSide"]), (1, -1))
        keys = m.stratum_keys({"facts": {**hi, "vwapSide": None}, "type": "FULL", "bucket": None},
                              {"widthEm": {}, "vix": None})
        self.assertEqual((keys["vwapSide"], keys["width"], keys["vix"]), ("UNKNOWN", "UNKNOWN", "UNKNOWN"))

    def test_duplicate_and_invalid_labels_are_recorded_and_missing(self):
        content = {"market_data": {"spx": {"candles_5m": [
            {"t": "10:00", "o": 1, "h": 2, "l": 1, "c": 1.5, "vwap": 1.5},
            {"t": "10:00", "o": 1, "h": 2, "l": 1, "c": 1.6, "vwap": 1.5},
            {"t": "10:05", "o": 1, "h": 1, "l": 2, "c": 1.5, "vwap": 1.5},
            {"t": "1010", "o": 1, "h": 2, "l": 1, "c": 1.5, "vwap": 1.5},
            {"t": "10:15", "o": 1, "h": 2, "l": 1, "c": 1.5, "vwap": 1.5}]}}}
        probs = []
        bars = m.parse_bars(json_decimal(content), probs)
        self.assertEqual(sorted(bars), [615])
        self.assertEqual(probs, [{"label": None, "index": 3, "reason": "UNPARSABLE_LABEL", "records": 1},
                                 {"label": "10:00", "reason": "DUPLICATE_LABEL", "records": 2},
                                 {"label": "10:05", "reason": "INVALID_BAR", "records": 1}])


def json_decimal(content):
    import json
    return json.loads(json.dumps(content), parse_float=D)


def mirror(day):
    """Reflect every price about 100: high <-> low exchanged."""
    out = copy.deepcopy(day)
    out["range"]["or1000High"], out["range"]["or1000Low"] = 200 - day["range"]["or1000Low"], \
        200 - day["range"]["or1000High"]
    out["bars"] = {k: m.Bar(200 - b.l, 200 - b.h, 200 - b.c, 200 - b.vwap) for k, b in day["bars"].items()}
    return out


class MirrorCausalityAndSecondReplay(unittest.TestCase):
    def test_exact_mirror(self):
        rng = random.Random(7)
        for i in range(150):
            d = random_day(rng)
            a = [(e["side"], e["type"], e["bar"], e["origin"]) for e in m.day_events(m.replay(d))]
            b = [({"HIGH": "LOW", "LOW": "HIGH"}[e["side"]], e["type"], e["bar"], e["origin"])
                 for e in m.day_events(m.replay(mirror(d)))]
            self.assertEqual(sorted(a), sorted(b))

    def test_records_do_not_depend_on_later_bars(self):
        rng = random.Random(11)
        for i in range(60):
            d = random_day(rng)
            full = m.replay(d)
            for cut in (605, 700, 830):
                part = copy.deepcopy(d)
                part["bars"] = {k: v for k, v in d["bars"].items() if k <= cut}
                trunc = m.replay(part)
                for a, b in zip(full, trunc):
                    if a["step"] <= cut + 5:
                        self.assertEqual(a, b)

    def test_second_replay_agrees_on_random_days(self):
        rng = random.Random(3)
        for i in range(400):
            d = random_day(rng, missing=0.08)
            d["records"] = m.replay(d)
            self.assertEqual(m.compare_second(d, chk), [], i)

    def test_compare_second_reports_a_difference(self):
        d = mkday([bar(110, 100, 105)])
        d["records"] = m.replay(d)

        class Fake:
            @staticmethod
            def replay(day):
                out = chk.replay(day)
                out["events"] = []
                return out
        self.assertTrue(m.compare_second(d, Fake))


class FactsAndOutcomes(unittest.TestCase):
    def setUp(self):
        self.d = mkday([INSIDE] * 72)
        self.d["bars"][700] = bar(106, 101, 103)

    def test_em60_and_mirrored_distance(self):
        f = m.facts_at(self.d, 705)
        self.assertAlmostEqual(f["em60"], 103 * 20 / 100 * math.sqrt(60 / (252 * 390)))
        hi, lo = m.side_facts(f, self.d, "HIGH"), m.side_facts(f, self.d, "LOW")
        self.assertAlmostEqual(hi["dist"], 7 / f["em60"])
        self.assertAlmostEqual(lo["dist"], 13 / f["em60"])

    def test_facts_read_only_the_bar_before_the_step(self):
        a = m.facts_at(self.d, 705)
        self.d["bars"][705] = bar(150, 50, 140)
        self.assertEqual(a, m.facts_at(self.d, 705))

    def test_outcomes_start_after_the_step_and_mirror(self):
        em = 1.0
        base = m.outcomes(self.d, 700, "HIGH", em)
        self.d["bars"][700] = bar(160, 40, 103)                        # bar T: only its close is used
        self.assertEqual(base, m.outcomes(self.d, 700, "HIGH", em))
        self.d["bars"][760] = bar(120, 101, 111)                        # the 60th-minute bar, closes above H
        o = m.outcomes(self.d, 700, "HIGH", em)["60"]
        self.assertEqual((o["U"], o["B"]), (17.0, 1))
        self.assertEqual(m.outcomes(self.d, 700, "HIGH", em)["30"]["B"], 0)
        lo = m.outcomes(self.d, 700, "LOW", em)["60"]
        self.assertEqual((lo["U"], lo["D"]), (3.0, 17.0))               # toward the low boundary = downward
        del self.d["bars"][730]
        o = m.outcomes(self.d, 700, "HIGH", em)
        self.assertIsNone(o["60"])
        self.assertIsNotNone(o["15"])

    def test_observation_window(self):
        d = mkday([INSIDE] * 72)
        d["records"] = m.replay(d)
        d["byStep"] = {r["step"]: r for r in d["records"]}
        obs, _ = m.observations({"2026-05-04": d}, with_outcomes=True)
        steps = sorted({o["t"] for o in obs})
        self.assertEqual((steps[0], steps[-1]), (605, 880))


def ob(date, t, side="HIGH", loc="INSIDE", dist=0.5, first=None, now=(), y=0.0, b=0, period=None, vwap=0.0,
       mom=0.0, typ="FULL"):
    return {"date": date, "period": period or m.period_of(date), "t": t, "bucket": m.bucket_of(t), "side": side,
            "type": typ, "location": loc, "state": "UNTESTED", "stateAge": 0, "first": dict(first or {}),
            "now": list(now), "nowEvents": [], "facts": {"dist": dist, "vwapDev": vwap, "mom30": mom, "widthEm": 1.0,
                                                          "vix": 20.0},
            "outcomes": {"60": {"U": y, "D": 0.0, "R": 0.0, "B": b}}}


DEV = [f"2026-05-{d:02d}" for d in range(4, 29)]
REF = [f"2026-10-{d:02d}" for d in range(1, 29)]


class Matching(unittest.TestCase):
    def test_cutpoints_use_development_only_and_ties_go_lower(self):
        obs = [ob(DEV[i], 700, dist=float(i)) for i in range(9)] + [ob(REF[0], 700, dist=1000.0)]
        cuts = m.tercile_cutpoints(obs)
        self.assertEqual(cuts["INSIDE"]["11:00-12:55"], [8 / 3, 16 / 3])
        self.assertEqual(m.tercile(ob(DEV[0], 700, dist=8 / 3), cuts), 0)
        self.assertEqual(m.tercile(ob(DEV[0], 700, dist=5.4), cuts), 2)

    def test_control_rules(self):
        ev = ob(DEV[0], 700, first={"REJECTION": 700}, now=["REJECTION"], y=1.0)
        good = [ob(DEV[i], 700, y=0.0) for i in (1, 2, 3)]
        bad = [ob(DEV[4], 705), ob(DEV[5], 700, side="LOW"), ob(REF[0], 700), ob(DEV[6], 700, loc="BEYOND"),
               ob(DEV[7], 700, dist=9.0), ob(DEV[8], 700, first={"REJECTION": 650}), ob(DEV[0], 700)]
        obs = [ev] + good + bad + [ob(DEV[i], 700, dist=d) for i, d in ((9, 0.0), (10, 9.0), (11, 4.0))]
        cuts = m.tercile_cutpoints(obs)
        items, counts = m.matched_sets(obs, "H1", cuts, "U60")
        self.assertEqual(len(items), 1)
        # development INSIDE distances at 11:00-12:55: cutpoints (0.5, 0.5), so 0.0 is in the event's tercile, 4.0 not
        self.assertEqual(cuts["INSIDE"]["11:00-12:55"], [0.5, 0.5])
        self.assertEqual(sorted(d for d, _, _ in items[0]["controls"]), sorted(DEV[i] for i in (1, 2, 3, 9)))
        obs2 = [o for o in obs if o["date"] not in (DEV[2], DEV[3], DEV[9])]
        items, counts = m.matched_sets(obs2, "H1", cuts, "U60")
        self.assertEqual((len(items), counts["fewer than 3 controls"]), (0, 1))

    def test_point_stat_averages_sides_within_a_day(self):
        c = [("x", 0.0, None), ("y", 1.0, None), ("z", 2.0, None)]
        items = [{"date": "a", "y": 3.0, "controls": c, "side": "HIGH", "period": "development"},
                 {"date": "a", "y": 1.0, "controls": c, "side": "LOW", "period": "development"},
                 {"date": "b", "y": 0.0, "controls": c, "side": "HIGH", "period": "development"}]
        self.assertEqual(m.point_stat(items), ((1.0 + -1.0) / 2, 2))


def synthetic(effect, n_dev=25, n_ref=28, seed=5, event="REJECTION", hyp_outcome="U"):
    """Days with one event (HIGH side) at 11:00 and many same-step controls; the event's outcome is shifted."""
    rng = random.Random(seed)
    obs = []
    for days in (DEV[:n_dev], REF[:n_ref]):
        for i, d in enumerate(days):
            for t in (660, 665):
                y = rng.gauss(1.0, 0.3)
                is_event = t == 660 and i % 2 == 0
                first = {event: 660} if is_event else {}
                o = ob(d, t, first=first, now=[event] if is_event else [], y=y + (effect if is_event else 0.0),
                       vwap=rng.gauss(0, 1), mom=rng.gauss(0, 1), dist=0.5)
                obs.append(o)
    return obs


class Statistics(unittest.TestCase):
    def test_boot_counts_follow_the_m007_scheme(self):
        import numpy as np
        counts = m.boot_counts(13, b=50)
        self.assertTrue((counts.sum(axis=1) == 13).all())
        starts = np.random.default_rng(m.BOOT_SEED).integers(0, 13, size=(50, 3))
        idx = ((starts[:, :, None] + np.arange(5)) % 13).reshape(50, 15)[:, :13]
        for r in range(50):
            self.assertEqual(list(np.bincount(idx[r], minlength=13)), list(counts[r].astype(int)))

    def test_holm(self):
        adj = m.holm({"H1": 0.01, "H2": 0.04, "H3": 0.03, "H4": None})
        self.assertEqual(adj, {"H1": 0.04, "H3": 0.09, "H2": 0.09, "H4": 1.0})

    def test_spearman_with_ties(self):
        self.assertAlmostEqual(m.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(m.spearman([1, 1, 2], [1, 2, 3]), math.sqrt(3) / 2)
        self.assertIsNone(m.spearman([1, 1, 1], [1, 2, 3]))

    def test_supported_and_holm_with_stopped_hypotheses(self):
        obs = synthetic(-0.5)
        cuts = m.tercile_cutpoints(obs)
        res = m.primaries(obs, cuts, b=2000)
        self.assertEqual(res["H1"]["reading"], "SUPPORTED")
        self.assertAlmostEqual(res["H1"]["pHolm"], min(1.0, 4 * res["H1"]["pRaw"]))
        for h in ("H2", "H3", "H4"):
            self.assertEqual(res[h]["reading"], "INSUFFICIENT EVIDENCE")
        ci = res["H1"]["periods"]["combined"]["ci"]
        self.assertLess(ci[1], 0)

    def test_no_effect_is_no_signal(self):
        res = m.primaries(synthetic(0.0), m.tercile_cutpoints(synthetic(0.0)), b=2000)
        self.assertEqual(res["H1"]["reading"], "NO SIGNAL")
        self.assertGreater(res["H1"]["pRaw"], 0.05)

    def test_below_minimum_effect_is_no_signal(self):
        obs = synthetic(-0.05, seed=9)
        res = m.primaries(obs, m.tercile_cutpoints(obs), b=2000)
        self.assertNotEqual(res["H1"]["reading"], "SUPPORTED")


def res_of(dev, ref, comb, days=(12, 12), red=False, conflict=False):
    return {"periods": {"development": {"theta": dev, "days": days[0]}, "reference": {"theta": ref, "days": days[1]},
                        "combined": {"theta": comb, "days": sum(days)}}, "notEstimable": red,
            "sideConflict": conflict}


class Readings(unittest.TestCase):
    h = m.HYPOTHESES["H1"]

    def test_rules_in_order(self):
        self.assertEqual(m.reading(res_of(-0.2, -0.2, -0.2, days=(9, 12)), self.h, 0.001)[0], "INSUFFICIENT EVIDENCE")
        self.assertEqual(m.reading(res_of(-0.2, -0.2, -0.2, red=True), self.h, 0.001)[0], "NOT ESTIMABLE")
        self.assertEqual(m.reading(res_of(-0.2, -0.2, -0.2), self.h, 0.025)[0], "SUPPORTED")
        self.assertEqual(m.reading(res_of(-0.2, -0.2, -0.10), self.h, 0.001)[0], "SUPPORTED")
        self.assertEqual(m.reading(res_of(-0.2, -0.2, -0.099), self.h, 0.001),
                         ("NO SIGNAL", "direction consistent, not established"))
        self.assertEqual(m.reading(res_of(-0.2, 0.01, -0.2), self.h, 0.001), ("NO SIGNAL", None))
        self.assertEqual(m.reading(res_of(-0.2, -0.2, -0.2), self.h, 0.026)[0], "NO SIGNAL")
        self.assertEqual(m.reading(res_of(-0.2, -0.2, -0.2, conflict=True), self.h, 0.001)[0], "NO SIGNAL")

    def test_side_conflict(self):
        h = self.h
        self.assertTrue(m.side_conflict({"HIGH": {"theta": -0.3, "days": 10}, "LOW": {"theta": 0.1, "days": 10}}, h))
        self.assertFalse(m.side_conflict({"HIGH": {"theta": -0.3, "days": 10}, "LOW": {"theta": 0.09, "days": 10}},
                                         h))
        self.assertIsNone(m.side_conflict({"HIGH": {"theta": -0.3, "days": 10}, "LOW": {"theta": 0.5, "days": 9}}, h))

    def test_redundancy_screen(self):
        obs = synthetic(0.0)
        for o in obs:
            o["facts"]["vwapDev"] = 1.0 if o["now"] else 0.0
        items, _ = m.matched_sets(obs, "H1", m.tercile_cutpoints(obs), "U60")
        red = m.redundancy(items)
        self.assertTrue(m.not_estimable(red))


class Descriptive(unittest.TestCase):
    def test_resolutions(self):
        seq = ["TEST", "PRESSURE", "REJECTION", "TEST", "BREAK", "HOLD", "RETEST_HELD", "BREAKOUT_REVERSAL", "TEST",
               "BREAK", "FAILED_BREAKOUT", "BREAK"]
        evs = [{"type": t, "usable": 700} for t in seq]
        c, b, h = m.resolutions(evs)
        self.assertEqual(c, [("11:00-12:55", 2, "REJECTION"), ("11:00-12:55", 1, "BREAK"),
                             ("11:00-12:55", 1, "BREAK")])
        self.assertEqual(b, [("11:00-12:55", "HOLD"), ("11:00-12:55", "FAILED_BREAKOUT"),
                             ("11:00-12:55", "unresolved")])
        self.assertEqual(h, [("11:00-12:55", True, True)])

    def test_strike_protection(self):
        d = mkday([INSIDE] * 72)
        e = {"side": "CALL", "spx": 102, "shortStrike": 115, "entryEmPts": 10}
        self.assertTrue(m.protected_entry(e, d))
        self.assertFalse(m.protected_entry({**e, "shortStrike": 109}, d))
        self.assertTrue(m.protected_entry({"side": "PUT", "spx": 102, "shortStrike": 85, "entryEmPts": 10}, d))
        dist = m.strike_distances([e, {**e, "shortStrike": 122}, {**e, "shortStrike": 107}])
        self.assertEqual((dist["k"], dist["kPts"]), (1.3, 13.0))

    def test_q5b_protected_definition(self):
        d = mkday([INSIDE] * 72)
        d["bars"][685] = bar(109, 101, 108)                  # S_T at 11:30 = 108: H = 110 lies 2 points above
        d["records"] = m.replay(d)
        d["byStep"] = {r["step"]: r for r in d["records"]}
        rows = m.q5b({"2026-05-04": d}, {"k": 0.5, "kPts": 5.0})
        r = {(x["version"], x["step"], x["side"]): x for x in rows}
        self.assertTrue(r[("points", "11:30", "HIGH")]["protected"])     # strike 113 > 110 > 108
        self.assertFalse(r[("points", "11:30", "LOW")]["protected"])     # strike 103 > 90
        self.assertEqual(r[("points", "11:30", "HIGH")]["reach60"]["missing"], 0)
        del d["bars"][720]                                          # an outcome bar of 11:30's 60 minutes
        r = {(x["version"], x["step"], x["side"]): x for x in m.q5b({"2026-05-04": d}, {"k": 0.5, "kPts": 5.0})}
        self.assertEqual((r[("points", "11:30", "HIGH")]["reach60"]["missing"],
                          r[("points", "11:30", "HIGH")]["reach60"]["n"]), (1, 0))

    def test_stop_groups_and_q6(self):
        d = mkday([bar(112, 108, 111)] + [bar(113, 110.5, 112)] * 71, gaps=(695,))
        d["records"] = m.replay(d)
        d["byStep"] = {r["step"]: r for r in d["records"]}
        stop = lambda side, t: {"date": "2026-05-04", "entryTime": "10:00:00", "side": side, "stopTime": t}
        rows = m.stop_states([stop("CALL", "11:00:00"), stop("PUT", "11:00:00"), stop("CALL", "11:40:00"),
                              stop("PUT", "11:20:00")], {"2026-05-04": d})
        self.assertEqual([r["group"] for r in rows], ["BROKEN-TOWARD", "UNTESTED", "UNKNOWN (no current bar)",
                                                      "UNTESTED"])
        for r, c in zip(rows, ("L", "M", "L", "L")):
            r["cls"] = c
        q = m.q6(rows)
        self.assertEqual((q["stops"], q["identified"], q["unidentified"]), (4, 3, 1))
        self.assertEqual(q["fisherTable"], {"brokenTowardL": 1, "brokenTowardM": 0, "otherL": 1, "otherM": 1})
        self.assertEqual(q["brokenTowardFisherP"], 1.0)

    def test_vix_add_anchor_uses_only_points_up_to_the_step(self):
        d = mkday([bar(110, 106, 107), bar(108, 104, 105)] + [INSIDE] * 70)
        d["points"] = [(s * 60, 20.0 - 0.01 * (s - 600), 100 + (s - 600), True) for s in range(570, 960)]
        d["records"] = m.replay(d)
        d["byStep"] = {r["step"]: r for r in d["records"]}
        obs, _ = m.observations({"2026-05-04": d}, with_outcomes=False)
        e = next(o for o in obs if "REJECTION" in o["now"])
        c = m.vix_add_classes(e, "REJECTION", d["points"])
        self.assertEqual(c["anchored"], "CONFIRMED")                # VIX falling, ADD rising, toward the high side
        later = [p for p in d["points"] if p[0] <= e["t"] * 60] + [(e["t"] * 60 + 60, 99.0, -999.0, True)]
        self.assertEqual(m.vix_add_classes(e, "REJECTION", later), c)


class ReportedExtras(unittest.TestCase):
    def test_percent_outcomes(self):
        d = mkday([INSIDE] * 72)
        d["bars"][760] = bar(120, 101, 111)
        o = m.outcomes(d, 700, "HIGH", 2.0, spx=100.0)["60"]
        self.assertEqual((o["U"], o["UPct"]), (9.0, 18.0))           # 120 - S0 102 = 18 points: 9 EM60 of 2, 18 %
        self.assertNotIn("UPct", m.outcomes(d, 700, "HIGH", 2.0)["60"])

    def test_benchmarks(self):
        e = ob(DEV[0], 700, y=3.0, vwap=1.0)
        cs = [ob(DEV[i], 700, y=float(i), vwap=0.0) for i in (1, 2, 3)]
        items = [{"date": DEV[0], "y": 3.0, "event": e, "controls": [(c["date"], c["outcomes"]["60"]["U"], c)
                                                                    for c in cs]}]
        b = m.benchmarks(items)
        self.assertEqual((b["eventMean"], b["controlMean"]), (3.0, 2.0))
        self.assertEqual(b["facts"]["vwapDev"], {"events": 1.0, "controls": 0.0})
        self.assertEqual(b["buckets"], {"11:00-12:55": 1})

    def test_shrinking(self):
        c = lambda *ds: [{"depth": D(x), "status": "CONFIRMED"} for x in ds]
        self.assertEqual(m.shrinking([]), "NOT_APPLICABLE")
        self.assertEqual(m.shrinking(c(5)), "NOT_APPLICABLE")
        self.assertEqual(m.shrinking(c(6, 4, 1)), "SHRINKING")
        self.assertEqual(m.shrinking(c(6, 10)), "NOT_SHRINKING")
        self.assertEqual(m.shrinking(c(6, 6)), "NOT_SHRINKING")
        self.assertEqual(m.shrinking(c(6) + [{"depth": D(1), "status": "AMBIGUOUS"}]), "UNKNOWN")
        self.assertEqual(m.shrinking(c(6) + [{"depth": None, "status": "INCOMPLETE"}]), "UNKNOWN")

    def test_companions(self):
        # tests 10:00, 10:10, 10:20 with confirmed pullbacks 6 then 4: the second PRESSURE is SHRINKING
        d = mkday([bar(110, 109, 109.5), bar(109.5, 104, 109.2), bar(110, 108, 109), bar(109.5, 106, 108.5),
                   bar(110, 107, 109)] + [INSIDE] * 67)
        d2 = mkday([bar(112, 108, 111), bar(111, 88, 89)] + [INSIDE] * 70, date="2026-05-05")
        days = {}
        for x in (d, d2):
            x["records"] = m.replay(x)
            x["byStep"] = {r["step"]: r for r in x["records"]}
            days[x["date"]] = x
        obs, _ = m.observations(days, with_outcomes=True)
        c = m.companions(obs, days)
        self.assertEqual({(r["shrinking"], r["outcome"]) for r in c["pullbackShrinkage"]},
                         {(s, k) for s in ("NOT_APPLICABLE", "SHRINKING") for k in ("U60", "B60")})
        rows = {(r["status"], r["tests"]): r for r in c["pullbacks"]}
        self.assertEqual(set(rows), {("CONFIRMED", 2), ("CONFIRMED", 3)})
        self.assertEqual((rows[("CONFIRMED", 3)]["medianDepthPts"], rows[("CONFIRMED", 3)]["medianDepthWidth"],
                          rows[("CONFIRMED", 3)]["medianMinutes"]), (4.0, 0.2, 5))    # width 20
        self.assertEqual(c["twoSided"], [{"key": ["development", "FULL", "10:05-10:55"], "n": 1},
                                         {"key": ["development", "FULL", "no"], "n": 1}])

    def test_q5a_groups_by_entry_bucket(self):
        d = mkday([INSIDE] * 72)
        d["records"] = m.replay(d)
        d["byStep"] = {r["step"]: r for r in d["records"]}
        es = [{"date": "2026-05-04", "entryTime": t, "side": "CALL", "spx": 102, "shortStrike": 115, "entryEmPts": 10,
               "exitReason": "TIME_EXIT"} for t in ("10:00:00", "10:30:00", "11:15:00")]
        rows = m.q5a(es, {"2026-05-04": d}, {"terciles": [1.0, 2.0]})
        self.assertEqual(sorted(r["time"] for r in rows), ["10:00", "10:05-10:55", "11:00-12:55"])
        self.assertTrue(all(r["protected"] and r["throughRate"] == 0.0 for r in rows))


class Inputs(unittest.TestCase):
    def test_read_guard(self):
        with self.assertRaises(m.ReadGuardError):
            m.guard("2026-11-25")
        with self.assertRaises(m.ReadGuardError):
            m.load_day("nowhere", "2026-11-30")

    def test_extract_whitelist(self):
        run = {"details": {"trades": [{"date": "2026-05-04", "entryTime": "10:00:00", "side": "CALL",
                                       "spxAtEntry": 1, "shortStrike": 2, "entryEmPts": 3, "netPnl": 9,
                                       "exitReason": "STOP_LOSS", "exitTime": "11:00:00"}],
                           "dataErrors": [{"date": "2026-04-01"}]}}
        ex = m.extract(run)
        self.assertEqual(m.extracted_problems(ex), [])
        self.assertNotIn("netPnl", ex["entries"][0])
        ex["entries"][0]["netPnl"] = 9
        self.assertTrue(m.extracted_problems(ex))

    def test_outputs_are_create_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            prefix = str(Path(tmp) / "x")
            m.m12.write_outputs(prefix, {"a": 1}, lambda r: "x\n")
            with self.assertRaises(FileExistsError):
                m.m12.write_outputs(prefix, {"a": 1}, lambda r: "x\n")

    def test_observations_assert_usable_times(self):
        d = mkday([bar(110, 100, 105)] + [INSIDE] * 71)
        d["records"] = m.replay(d)
        d["byStep"] = {r["step"]: r for r in d["records"]}
        d["records"][2]["HIGH"]["first"]["HOLD"] = 900               # a planted future event
        with self.assertRaises(m.LookAheadError):
            m.observations({"2026-05-04": d}, with_outcomes=False)


def write_raw(raw_dir, date, rng):
    """A synthetic raw day: 5-minute candles 09:30..15:55 (random walk) and one VIX / ADD point per minute."""
    import json
    price, cs = 5000.0, []
    for i in range(78):
        lab = 570 + 5 * i
        o = price
        price += rng.gauss(0, 4)
        c = round(price, 2)
        h, l = round(max(o, c) + rng.random() * 2, 2), round(min(o, c) - rng.random() * 2, 2)
        cs.append({"t": m.hhmm(lab), "o": round(o, 2), "h": h, "l": l, "c": c, "vwap": round((h + l + c) / 3, 2)})
    hist = [{"time": f"{m.hhmm(570 + i)}:00", "vix": round(18 + 0.001 * i + rng.random() * 0.05, 3),
             "add": rng.randint(-500, 500)} for i in range(390)]
    Path(raw_dir, f"{date}.json").write_text(json.dumps(
        {"market_data": {"spx": {"candles_5m": cs}, "other_indexes_history": hist}}), encoding="utf-8")


class EndToEnd(unittest.TestCase):
    def test_coverage_is_outcome_free_and_score_runs(self):
        import json
        rng = random.Random(21)
        dev = [f"2026-05-{d:02d}" for d in range(4, 30)]
        ref = [f"2026-10-{d:02d}" for d in range(1, 27)]
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d, "raw")
            raw.mkdir()
            for date in dev + ref:
                write_raw(raw, date, rng)
            Path(raw, "2026-05-30.json").write_text('{"session": "closed"}', encoding="utf-8")
            Path(raw, "2026-11-25.json").write_text("sealed", encoding="utf-8")
            entries = [{"date": dev[0], "entryTime": "10:00:00", "side": "CALL", "spx": 5000, "shortStrike": 5030,
                        "entryEmPts": 20}, {"date": ref[0], "entryTime": "10:30:00", "side": "PUT", "spx": 5000,
                                            "shortStrike": 4975, "entryEmPts": 20}]
            stops = [{"date": dev[0], "entryTime": "10:00:00", "side": "CALL", "stopTime": "11:00:00"}]
            ex = {"entries": entries, "stops": stops, "dataErrors": [dev[1]], "source": {"runId": m.BASE_RUN}}
            Path(d, "ex.json").write_text(json.dumps(ex), encoding="utf-8")
            m.READ_DATES.clear()
            m.RAW_HASHES.clear()
            real_outcomes = m.outcomes

            def forbidden(*a, **k):
                raise AssertionError("an outcome was computed in coverage")
            m.outcomes = forbidden
            try:
                cov = m.run_coverage(str(raw), str(Path(d, "ex.json")), str(Path(d, "cov")), require_clean=False)
            finally:
                m.outcomes = real_outcomes
            self.assertNotIn("2026-11-25", cov["readDates"])
            self.assertEqual(cov["secondReplay"], {"daysChecked": len(dev + ref) - 1, "mismatchDays": 0})
            self.assertEqual(cov["readGuard"]["maxDateRead"], ref[-1])
            self.assertEqual(cov["rangeCoverage"]["days"],
                             [{"key": ["development", "FULL"], "n": 25}, {"key": ["development", "closed"], "n": 1},
                              {"key": ["development", "engine data error"], "n": 1},
                              {"key": ["reference", "FULL"], "n": 26}])
            self.assertIn("m015-or-boundary.py", cov["code"]["scripts"])
            self.assertIn("m015-or-boundary-check.py", cov["code"]["scripts"])
            self.assertEqual(list(cov["code"]["design"].values()), [m.m12.sha256(m.DESIGN)])
            self.assertEqual(set(cov["matching"]), set(m.HYPOTHESES))
            for h in cov["matching"].values():
                self.assertIn(h["stopRule"], ("INSUFFICIENT EVIDENCE", "NOT ESTIMABLE", "proceed"))
                self.assertEqual(h["eligibleForScoring"], h["stopRule"] == "proceed")
            ent = {tuple(r["key"]): r["n"] for r in cov["entryCoverage"]["entries"]}
            self.assertEqual(ent, {("10:00", "CALL"): 1, ("after 10:00", "PUT"): 1})
            self.assertFalse([r for r in cov["entryCoverage"]["eventsUsableAtEntry"] if r["key"][0] == "10:00"])
            self.assertEqual(cov["atStops"]["stops"], 1)
            self.assertEqual(cov["strikeDistance"]["kPts"], 27.5)
            self.assertTrue(Path(d, "cov.json").exists() and Path(d, "cov.md").exists())
            with self.assertRaises(FileExistsError):
                m.run_coverage(str(raw), str(Path(d, "ex.json")), str(Path(d, "cov")), require_clean=False)

            cov = json.loads(Path(d, "cov.json").read_text(encoding="utf-8"))   # as phase 3 reads it
            days = m.load_days(str(raw), {dev[1]})
            self.assertEqual(m.prepare(days, chk), {})
            trades = [{"date": e["date"], "entryTime": e["entryTime"], "side": e["side"], "spxAtEntry": e["spx"],
                       "shortStrike": e["shortStrike"], "entryEmPts": e["entryEmPts"], "exitTime": "11:00:00",
                       "exitReason": "STOP_LOSS" if i == 0 else "TIME_EXIT", "maxMoveTowardShortEm": 0.5,
                       "distanceAt60mEm": 1.0} for i, e in enumerate(entries)]
            rep = m.score(days, cov, {"details": {"trades": trades}}, lambda t: "L", b=300)
            readings = {"SUPPORTED", "NO SIGNAL", "INSUFFICIENT EVIDENCE", "NOT ESTIMABLE"}
            for name, r in rep["primaries"].items():
                self.assertIn(r["reading"], readings, name)
                self.assertGreaterEqual(r["pHolm"], r["pRaw"] or 0)
            self.assertEqual(rep["stopClasses"], {"L": 1})
            self.assertEqual(len(rep["q6Stops"]), 1)
            self.assertEqual({r["version"] for r in rep["q5b"]}, {"standardized", "points"})
            self.assertTrue(rep["q1"]["durations"])
            self.assertIn("TEST/both", rep["q2"])
            self.assertTrue(m.render_score({"provenance": {"commit": "x"}, **rep}))


if __name__ == "__main__":
    unittest.main()
