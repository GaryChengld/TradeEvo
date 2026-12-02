import contextlib
import importlib.util
import io
import json
import math
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parent


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m = _load("d013_impact_counts", "d013-impact-counts.py")
d10 = m.d10

EM_UNIT = math.sqrt(1 / 252)


def label(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


def candles(start, end, price=6000.0):
    return [{"t": label(x), "o": price, "h": price + 1, "l": price - 1, "c": price, "vwap": price}
            for x in range(start, end + 1, 5)]


def raw(cands=None, daily_open=None, daily_price=None, summary="absent"):
    spx = {"candles_5m": cands if cands is not None else candles(570, 955)}
    stats = {}
    if daily_open is not None:
        stats["o"] = daily_open
    if daily_price is not None:
        stats["price"] = daily_price
    if stats:
        spx["daily_stats"] = stats
    content = {"market_data": {"spx": spx}}
    if summary != "absent":
        content["market_summary"] = summary
    return content


def good_summary(date, stamp="08:00:00-04:00", prev_close=None):
    s = {"timestamp": f"{date}T{stamp}", "gex_data": {"call_wall": 6100, "put_wall": 5900}}
    if prev_close is not None:
        s["previous_day"] = {"spx": {"close": prev_close}}
    return s


def write(directory, date, content):
    Path(directory, f"{date}.json").write_text(json.dumps(content), encoding="utf-8")


class EngineCandles(unittest.TestCase):
    def test_engine_candles_drop_bar_without_vwap(self):
        cs = candles(570, 600)
        del cs[0]["vwap"]
        self.assertEqual(m.first_label(raw(cs)), 575)

    def test_first_label_930(self):
        self.assertEqual(m.first_label(raw(candles(570, 600))), 570)

    def test_first_label_none_without_candles(self):
        self.assertIsNone(m.first_label(raw([])))

    def test_official_open(self):
        self.assertEqual(m.official_open(raw(daily_open=6001.5)), 6001.5)
        self.assertIsNone(m.official_open(raw(daily_open=0)))
        self.assertIsNone(m.official_open(raw()))


class SummaryCategory(unittest.TestCase):
    D = "2026-08-03"

    def cat(self, summary):
        return m.summary_category(raw(summary=summary), self.D)

    def test_usable(self):
        self.assertEqual(self.cat(good_summary(self.D)), "USABLE")

    def test_utc_stamp_converted(self):
        self.assertEqual(self.cat(good_summary(self.D, stamp="12:30:00Z")), "USABLE")  # 08:30 EDT

    def test_late(self):
        self.assertEqual(self.cat(good_summary(self.D, stamp="10:05:00-04:00")), "LATE")

    def test_late_last_entry_step(self):
        self.assertEqual(self.cat(good_summary(self.D, stamp="15:00:00-04:00")), "LATE")

    def test_wrong_stamp_after_last_entry_step(self):
        self.assertEqual(self.cat(good_summary(self.D, stamp="15:05:00-04:00")), "WRONG_STAMP")

    def test_space_separator_rejected(self):
        self.assertEqual(self.cat(dict(good_summary(self.D), timestamp=f"{self.D} 08:00:00-04:00")), "NO_TIMESTAMP")

    def test_wrong_stamp_after_window(self):
        self.assertEqual(self.cat(good_summary(self.D, stamp="16:00:00-04:00")), "WRONG_STAMP")

    def test_wrong_stamp_next_day(self):
        s = good_summary("2026-08-21", stamp="08:00:00-04:00")
        self.assertEqual(m.summary_category(raw(summary=s), "2026-08-20"), "WRONG_STAMP")

    def test_est_after_dst_end(self):
        # 2026-11-02 13:00 UTC is 08:00 EST
        s = good_summary("2026-11-02", stamp="13:00:00Z")
        self.assertEqual(m.summary_category(raw(summary=s), "2026-11-02"), "USABLE")

    def test_not_object(self):
        self.assertEqual(self.cat("text"), "NOT_OBJECT")

    def test_no_timestamp(self):
        s = good_summary(self.D)
        del s["timestamp"]
        self.assertEqual(self.cat(s), "NO_TIMESTAMP")

    def test_naive_timestamp(self):
        self.assertEqual(self.cat(dict(good_summary(self.D), timestamp=f"{self.D}T08:00:00")), "NO_TIMESTAMP")

    def test_unparsable_timestamp(self):
        self.assertEqual(self.cat(dict(good_summary(self.D), timestamp="soon")), "NO_TIMESTAMP")

    def test_no_summary(self):
        self.assertEqual(self.cat("absent"), "NO_SUMMARY")
        self.assertEqual(self.cat(None), "NO_SUMMARY")

    def test_no_walls(self):
        s = good_summary(self.D)
        s["gex_data"]["put_wall"] = None
        self.assertEqual(self.cat(s), "NO_WALLS")


class PrevClose(unittest.TestCase):
    def check(self, prev_price, write_prev=True):
        with tempfile.TemporaryDirectory() as d:
            if write_prev:
                write(d, "2026-08-03", raw(daily_price=prev_price))
            r = raw(summary=good_summary("2026-08-04", prev_close=6000.0))
            return m.prev_close_disputed(d, "2026-08-04", r)

    def test_prev_close_disputed(self):
        self.assertTrue(self.check(6001.5))
        self.assertFalse(self.check(6000.5))
        self.assertIsNone(self.check(None, write_prev=False))

    def test_no_prev_close(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(m.prev_close_disputed(d, "2026-08-04", raw(summary=good_summary("2026-08-04"))))


def row(time, **facts):
    return {"date": "2026-08-04", "time": time, "decision": "NO_TRADE", "reason": "", "facts": facts,
            "ruleResults": {}}


class StepClass(unittest.TestCase):
    def setUp(self):
        self.r = raw(candles(575, 955), daily_open=6000.0)

    def test_step_class_high_moves_to_open(self):
        em_old = 6010 * 20 / 100 * EM_UNIT
        em_new = 6000 * 20 / 100 * EM_UNIT
        price = 5990.0
        low = price - 0.6 * em_new - 1  # rally from min(L, O) = L above 0.5 em'
        rw = row("10:30:00", spx=price, dayHigh=5995.0, dayLow=low, minutesSinceHigh=0.0, minutesSinceLow=5.0,
                 emDay=em_old, vixOpen=20.0)
        out = m.step_class(rw, self.r)
        self.assertEqual(out["call"], "PROVABLY_TRUE")  # O 6000 > H: high at 09:30, msh' = 625 - 570 = 55
        self.assertAlmostEqual(out["emRatio"], 6000 / 6010)

    def test_put_low_moves_to_open(self):
        em = 6000 * 20 / 100 * EM_UNIT
        price = 6010.0
        high = price + 0.6 * em
        rw = row("10:30:00", spx=price, dayHigh=high, dayLow=6005.0, minutesSinceHigh=10.0, minutesSinceLow=0.0,
                 emDay=em, vixOpen=20.0)
        self.assertEqual(m.step_class(rw, self.r)["put"], "PROVABLY_TRUE")  # O < L: msl' = 55

    def test_rally_reaches_threshold_only_from_open(self):
        em = 6000 * 20 / 100 * EM_UNIT
        price = 6000 + 0.55 * em  # from L 6005: below 0.5 em; from O 6000: 0.55 em
        rw = row("10:30:00", spx=price, dayHigh=price + 1, dayLow=6005.0, minutesSinceHigh=25.0,
                 minutesSinceLow=5.0, emDay=em, vixOpen=20.0)
        self.assertEqual(m.step_class(rw, self.r)["call"], "PROVABLY_TRUE")

    def test_drop_reaches_threshold_only_from_open(self):
        em = 6000 * 20 / 100 * EM_UNIT
        price = 6000 - 0.55 * em  # from H 5995: below 0.5 em; from O 6000: 0.55 em
        rw = row("10:30:00", spx=price, dayHigh=5995.0, dayLow=price - 1, minutesSinceHigh=5.0,
                 minutesSinceLow=25.0, emDay=em, vixOpen=20.0)
        self.assertEqual(m.step_class(rw, self.r)["put"], "PROVABLY_TRUE")

    def test_open_equal_high_keeps_observed_minutes(self):
        em = 6000 * 20 / 100 * EM_UNIT
        rw = row("10:30:00", spx=6000.0 - 5, dayHigh=6000.0, dayLow=6000.0 - 5 - em, minutesSinceHigh=10.0,
                 minutesSinceLow=30.0, emDay=em, vixOpen=20.0)
        self.assertEqual(m.step_class(rw, self.r)["call"], "UNDETERMINED")

    def test_last_read_label_cutoff(self):
        self.assertEqual(m.last_read_label(self.r, "10:30:00"), 625)  # label <= T - 5
        self.assertEqual(m.last_read_label(self.r, "10:29:00"), 620)

    def test_several_missing_bars(self):
        em = 6000 * 20 / 100 * EM_UNIT
        facts = dict(spx=5990.0, dayHigh=5995.0, dayLow=5990.0 - 0.6 * em, minutesSinceHigh=0.0,
                     minutesSinceLow=5.0, emDay=em, vixOpen=20.0)
        # first valid bar 09:45: the high may be in the 09:30, 09:35 or 09:40 bar; at 10:00 (last 09:55) the
        # lower bound of minutesSinceHigh is 595 - 580 = 15 < 20
        late = raw(candles(585, 955), daily_open=6000.0)
        self.assertEqual(m.step_class(row("10:00:00", **facts), late)["call"], "UNDETERMINED")
        # first valid bar 09:35: lower bound 595 - 570 = 25
        self.assertEqual(m.step_class(row("10:00:00", **facts), self.r)["call"], "PROVABLY_TRUE")

    def test_step_class_undetermined(self):
        em = 6000 * 20 / 100 * EM_UNIT
        rw = row("10:30:00", spx=6000.0, dayHigh=6005.0, dayLow=5995.0, minutesSinceHigh=30.0,
                 minutesSinceLow=30.0, emDay=em, vixOpen=20.0)
        out = m.step_class(rw, self.r)
        self.assertEqual((out["call"], out["put"]), ("UNDETERMINED", "UNDETERMINED"))

    def test_minutes_bound_not_met(self):
        em = 6000 * 20 / 100 * EM_UNIT
        # O inside [L, H]: msh lower bound stays 10 < 20, though the rally is large
        rw = row("10:30:00", spx=6000.0, dayHigh=6005.0, dayLow=6000.0 - em, minutesSinceHigh=10.0,
                 minutesSinceLow=30.0, emDay=em, vixOpen=20.0)
        self.assertEqual(m.step_class(rw, self.r)["call"], "UNDETERMINED")

    def test_last_candle_label(self):
        # candles end at 10:10: at T 10:30 the last read candle is 10:10 (610), so msh' = 610 - 570 = 40
        r = raw(candles(575, 610), daily_open=6000.0)
        em = 6000 * 20 / 100 * EM_UNIT
        rw = row("10:30:00", spx=5990.0, dayHigh=5995.0, dayLow=5990.0 - 0.6 * em, minutesSinceHigh=0.0,
                 minutesSinceLow=5.0, emDay=em, vixOpen=20.0)
        self.assertEqual(m.last_read_label(r, rw["time"]), 610)
        self.assertEqual(m.step_class(rw, r)["call"], "PROVABLY_TRUE")

    def test_step_class_no_vix_open(self):
        rw = row("10:30:00", spx=6000.0, dayHigh=6005.0, dayLow=5995.0, minutesSinceHigh=30.0,
                 minutesSinceLow=30.0, emDay=None)
        out = m.step_class(rw, self.r)
        self.assertEqual((out["call"], out["put"], out["emRatio"]), ("NOT_EVALUABLE", "NOT_EVALUABLE", None))

    def test_no_official_open(self):
        rw = row("10:30:00", spx=6000.0, dayHigh=6005.0, dayLow=5995.0, minutesSinceHigh=30.0,
                 minutesSinceLow=30.0, emDay=1.0, vixOpen=20.0)
        out = m.step_class(rw, raw(candles(575, 955)))
        self.assertEqual(out["call"], "NOT_EVALUABLE")

    def test_no_spx(self):
        self.assertIsNone(m.step_class(row("10:30:00"), self.r))

    def test_vwap_flag(self):
        rw = row("10:30:00", spx=6000.0, dayHigh=6005.0, dayLow=5995.0, minutesSinceHigh=30.0,
                 minutesSinceLow=30.0, spxVsVwapPct=0.1)
        self.assertTrue(m.step_class(rw, self.r)["vwap"])


class Explode:
    """A details.trades stand-in that fails on any access."""

    def __getattr__(self, name):
        raise AssertionError("details.trades must not be read")

    def __iter__(self):
        raise AssertionError("details.trades must not be read")

    def __len__(self):
        raise AssertionError("details.trades must not be read")


def trace_row(date, time, reason="", decision="NO_TRADE", **facts):
    return {"date": date, "time": time, "decision": decision, "reason": reason, "facts": facts,
            "ruleResults": {"call-up-exhaustion": "FALSE", "put-down-exhaustion": "FALSE",
                            "call-below-vwap": "TRUE", "put-above-vwap": "FALSE"}}


FLAT = dict(spx=6000.0, spxOpen=6000.0, dayHigh=6001.0, dayLow=5999.0, minutesSinceHigh=20.0,
            minutesSinceLow=20.0, spxVsVwapPct=0.0)

FIXTURE_EXPECTED = {
    "files": 3, "start935": 1, "bar930": 2,
    "categories": {"USABLE": 2, "LATE": 0, "NO_WALLS": 0, "WRONG_STAMP": 0, "NOT_OBJECT": 0, "NO_TIMESTAMP": 0,
                   "NO_SUMMARY": 1},
    "wallsSteps": 1, "wallsOnlySteps": 1, "wallsOtherSteps": 0, "wallsDates": 1,
    "disputed": [], "holidaysWithoutFile": 0, "otherWithoutFile": 2,
}


def fixture(d):
    write(d, "2026-08-03", raw(candles(570, 955), daily_open=6000.0, daily_price=6000.0,
                               summary=good_summary("2026-08-03")))
    write(d, "2026-08-04", raw(candles(575, 955), daily_open=6000.0, daily_price=6000.0,
                               summary=good_summary("2026-08-04", prev_close=6000.0)))
    write(d, "2026-08-05", raw(candles(570, 955), daily_open=6000.0))
    write(d, "2026-11-25", raw())
    trace = [trace_row("2026-08-03", "10:00:00", **FLAT),
             trace_row("2026-08-04", "10:00:00", reason="BELOW_THRESHOLD", vixOpen=20.0,
                       emDay=6000 * 0.2 * EM_UNIT, **FLAT),
             trace_row("2026-08-04", "10:05:00", decision="OPEN", vixOpen=20.0, emDay=6000 * 0.2 * EM_UNIT,
                       **FLAT),
             trace_row("2026-08-04", "10:10:00", decision="HOLD", vixOpen=20.0, emDay=6000 * 0.2 * EM_UNIT,
                       **FLAT),
             trace_row("2026-08-05", "10:00:00", reason="DATA_INSUFFICIENT: walls=MISSING", **FLAT)]
    return {"manifest": {"missingDates": ["2026-08-06", "2026-08-07", "2026-08-08"]}, "details": {"trace": trace, "trades": Explode()}}


class Analyse(unittest.TestCase):
    def run_fixture(self, expected=FIXTURE_EXPECTED, last="2026-08-07"):
        with tempfile.TemporaryDirectory() as d:
            run = fixture(d)
            return m.analyse(run, d, expected=expected, first="2026-08-03", last=last)

    def test_analyse_counts_on_fixture(self):
        rep = self.run_fixture()
        self.assertTrue(rep["ok"], rep["checks"])
        a = rep["d013a"]
        self.assertEqual(a["days"], ["2026-08-04"])
        self.assertEqual(a["decisions"], {"NO_TRADE": 1, "OPEN": 1, "HOLD": 1})
        self.assertEqual(a["scored"], 2)  # the HOLD row is not a scored entry step
        self.assertEqual(a["entries"], 1)
        self.assertEqual(a["call"][("FALSE", "UNDETERMINED")], 2)
        self.assertEqual(a["vwap"][("call-below-vwap", "TRUE")], 2)
        self.assertEqual(a["emDays"], 1)
        self.assertEqual(rep["d013b"]["categories"]["NO_SUMMARY"], ["2026-08-05"])
        self.assertEqual(rep["d013b"]["walls"], {"2026-08-05": (1, 0)})
        self.assertEqual(rep["d013d"]["otherWithoutFile"], ["2026-08-06", "2026-08-07"])

    def test_failed_check_prints_no_tables(self):
        rep = self.run_fixture(expected=dict(FIXTURE_EXPECTED, files=99))
        self.assertFalse(rep["ok"])
        text = m.render(rep)
        self.assertIn("FAIL", text)
        self.assertNotIn("## D013a", text)

    def test_render_ok_has_tables(self):
        text = m.render(self.run_fixture())
        for heading in ("## D013a", "## D013b", "## D013c", "## D013d"):
            self.assertIn(heading, text)

    def test_render_is_ascii(self):
        self.assertTrue(m.render(self.run_fixture()).isascii())

    def test_parity_failure(self):
        with tempfile.TemporaryDirectory() as d:
            run = fixture(d)
            run["details"]["trace"][0]["facts"]["spxOpen"] = 6005.0
            rep = m.analyse(run, d, expected=FIXTURE_EXPECTED, first="2026-08-03", last="2026-08-07")
        self.assertFalse(rep["ok"])
        self.assertIn("parity", " ".join(name for name, status, _ in rep["checks"] if status == "FAIL"))

    def test_file_after_last_date_not_read(self):
        d10.READ_DATES.clear()
        self.run_fixture()
        self.assertTrue(d10.READ_DATES)
        self.assertTrue(all(x <= d10.LAST_DATA_DATE for x in d10.READ_DATES))

    def test_previous_session_after_last_date_raises(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "2026-11-25", raw(daily_price=6000.0))
            r = raw(summary=good_summary("2026-11-26", prev_close=6000.0))
            with self.assertRaises(d10.ReadGuardError):
                m.prev_close_disputed(d, "2026-11-26", r)

    def test_missing_file_not_in_manifest_fails(self):
        with tempfile.TemporaryDirectory() as d:
            run = fixture(d)
            run["manifest"]["missingDates"] = ["2026-08-06"]
            rep = m.analyse(run, d, expected=FIXTURE_EXPECTED, first="2026-08-03", last="2026-08-07")
        failed = [name for name, status, _ in rep["checks"] if status == "FAIL"]
        self.assertEqual(failed, ["weekdays without a file are in the manifest missingDates"])

    def test_range_past_last_data_date_refused(self):
        with self.assertRaises(d10.ReadGuardError):
            self.run_fixture(last="2026-11-25")

    def test_trace_after_last_date_fails(self):
        with tempfile.TemporaryDirectory() as d:
            run = fixture(d)
            run["details"]["trace"].append(trace_row("2026-08-10", "10:00:00", **FLAT))
            rep = m.analyse(run, d, expected=FIXTURE_EXPECTED, first="2026-08-03", last="2026-08-07")
        self.assertFalse(rep["ok"])


class Cli(unittest.TestCase):
    def quiet(self, argv):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            code = m.main(argv)
        return code, out.getvalue()

    def test_cli_usage_error(self):
        self.assertEqual(self.quiet(["--control", "x.json"])[0], 2)
        self.assertEqual(self.quiet(["--help"])[0], 0)

    def test_cli_missing_file(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.quiet(["--control", str(Path(d, "none.json")), "--raw-dir", d])[0], 2)

    def test_cli_check_failure_exit_1(self):
        with tempfile.TemporaryDirectory() as d:
            run = fixture(d)
            run["details"]["trades"] = []
            control = Path(d, "run.json")
            control.write_text(json.dumps(run), encoding="utf-8")
            code, text = self.quiet(["--control", str(control), "--raw-dir", d])  # real EXPECTED: fails
        self.assertEqual(code, 1)
        self.assertNotIn("## D013a", text)


if __name__ == "__main__":
    unittest.main()
