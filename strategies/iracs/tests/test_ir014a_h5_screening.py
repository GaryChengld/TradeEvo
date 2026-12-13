"""H5 limited-screening tests: synthetic fixtures and hand-calculated cases only. No real data is read.

Stub model: a PUT is worth max(K - S, 0) / 10 and a CALL max(S - K, 0) / 10 per point of spot, so the PCS 7480/7470 spread is worth
m = min(max(7480 - S, 0), 10) / 10. Baseline credit C = 0.50 - 0.025 = 0.475, stop level 0.95, target level 0.1425, debit D = m + 0.025:
stop when S <= 7470.75, target when S >= 7478.825. Conservative C = 0.8 x 0.5 - 0.05 = 0.35, stop 0.70, target 0.105, D = 1.2 m + 0.05.
"""
from decimal import Decimal as D
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))
sys.path.insert(0, str(ROOT / "strategies/iracs/tools"))
from iracs import economic as E  # noqa: E402
from iracs import economic_run as R  # noqa: E402
from iracs import excursion as X  # noqa: E402
from iracs.calendar import clock_text  # noqa: E402
import ir014a_h5_screening as T  # noqa: E402

DAY = "2026-07-01"
ENTRY = E.Entry("V01", DAY, 600, "PCS", D(7480), D(7470), D("0.50"))


def stub(requests):
    out = {}
    for r in requests:
        k, s = D(r["strike"]), D(r["spot"])
        out[r["id"]] = max(k - s, D(0)) / 10 if r["type"] == "PUT" else max(s - k, D(0)) / 10
    return out


def bar(high, low, close, vix="16"):
    return X.Bar(D(str(high)), D(str(low)), D(str(close)), D(vix))


def world():
    """Every mark has close 7474 (spread 0.6). 10:05: high 7480, low 7470. 10:10: high 7477, low 7472. 10:15: close 7479 (target), low 7469."""
    bars = {m: bar(7476, 7473, 7474) for m in range(575, 951, 5)}
    bars[605] = bar(7480, 7470, 7474)
    bars[610] = bar(7477, 7472, 7474)
    bars[615] = bar(7480, 7469, 7479)
    return {DAY: bars}, {DAY: {}}


def geometry():
    row = {"state": "VALID", "reason": "OK", "shortStrike": "7480", "longStrike": "7470", "normalizedCredit": "0.50", "spot": "7474",
           "shortPremium": "0.6", "longPremium": "0"}
    return {(DAY, 600, "PCS"): dict(row)}


def entries():
    return {("V01", DAY): ENTRY}


def run001():
    return {("V01", DAY, "BASELINE"): {"status": "RESOLVED", "reason": "TARGET", "net_low": "33", "net_high": "33", "gaps_before_exit": 0, "trigger": "10:15"},
            ("V01", DAY, "CONSERVATIVE"): {"status": "RESOLVED", "reason": "STOP", "net_low": "-46", "net_high": "-46", "gaps_before_exit": 0, "trigger": "10:05"}}


def go(bars=None, reasons=None, run=None, geo=None):
    b, r = world()
    return T.screen_run(entries(), geo or geometry(), bars or b, reasons or r, stub, run or run001(), clock_text)


class Screening(unittest.TestCase):
    def test_baseline_trade_hand_checked(self):
        # Baseline: close 7474 at 10:05 and 10:10 (m 0.6, D 0.625: no exit), 10:15 close 7479 (m 0.1, D 0.125 <= 0.1425): TARGET at 10:15.
        # 10:05 high 7480 gives m 0 (D 0.025, target level) and low 7470 gives m 1.0 (D 1.025 >= 0.95, stop level): both possible.
        # 10:10 high 7477 (m 0.3, D 0.325) and low 7472 (m 0.8, D 0.825): neither. 10:15 is the exit bar; its low 7469 gives m 1.0: stop possible.
        agg, records, evidence = go()
        r = [x for x in records if x["scenario"] == "BASELINE"][0]
        self.assertEqual((r["bars_open"], r["pre_exit_bars"], r["pre_exit_assessable"], r["unassessable_bars"]), (3, 2, 2, 0))
        self.assertEqual((r["stop_possible_bars"], r["target_possible_bars"], r["both_possible_bars"]), (1, 1, 1))
        self.assertEqual((r["first_stop_possible"], r["first_target_possible"], r["exit_bar_assessable"], r["exit_bar_opposite_possible"]), (605, 605, True, True))
        self.assertEqual((r["status"], r["reason"], r["net"]), ("RESOLVED", "TARGET", D(33)))      # the original result, untouched
        self.assertEqual(evidence["rebuilt_run001"], {"trades_checked": 2, "mismatches": []})

    def test_conservative_trade_exits_at_the_first_bar_and_only_the_exit_bar_is_examined(self):
        # Conservative: close 7474 at 10:05 gives m 0.6, D 1.2 x 0.6 + 0.05 = 0.77 >= 0.70: STOP at 10:05, the exit bar.
        # Its high 7480 gives m 0, D 0.05 <= 0.105: the target level is possible inside the exit bar.
        _, records, _ = go()
        r = [x for x in records if x["scenario"] == "CONSERVATIVE"][0]
        self.assertEqual((r["bars_open"], r["pre_exit_bars"], r["pre_exit_assessable"], r["stop_possible_bars"]), (1, 0, 0, 0))
        self.assertEqual((r["exit_bar_assessable"], r["exit_bar_opposite_possible"], r["reason"], r["net"]), (True, True, "STOP", D(-46)))

    def test_levels_are_inclusive(self):
        # Low 7470.75: m 0.925, D 0.95 equals the stop level: possible. Low 7470.76: m 0.924, D 0.949: not possible.
        for low, expected in (("7470.75", 1), ("7470.76", 0)):
            bars, reasons = world()
            bars[DAY][610] = bar(7477, low, 7474)
            _, records, _ = go(bars, reasons)
            r = [x for x in records if x["scenario"] == "BASELINE"][0]
            # the 10:05 bar already counts one possible stop bar
            self.assertEqual(r["stop_possible_bars"], 1 + expected)

    def test_target_level_is_inclusive(self):
        # High 7478.825: m 0.1175, D 0.1425 equals the target level: possible. High 7478.824: m 0.1176, D 0.1426: not possible.
        # The 10:05 bar already counts one possible target bar.
        for high, expected in (("7478.825", 1), ("7478.824", 0)):
            bars, reasons = world()
            bars[DAY][610] = bar(high, 7472, 7474)
            _, records, _ = go(bars, reasons)
            r = [x for x in records if x["scenario"] == "BASELINE"][0]
            self.assertEqual(r["target_possible_bars"], 1 + expected)

    def test_a_bar_that_can_only_reach_the_stop_is_not_a_both_levels_bar(self):
        # 10:10 low 7470 (m 1.0, D 1.025: stop) with high 7477 (D 0.325: no target): stop bars 2, target bars 1, both bars 1 (10:05 only).
        bars, reasons = world()
        bars[DAY][610] = bar(7477, 7470, 7474)
        _, records, _ = go(bars, reasons)
        r = [x for x in records if x["scenario"] == "BASELINE"][0]
        self.assertEqual((r["stop_possible_bars"], r["target_possible_bars"], r["both_possible_bars"]), (2, 1, 1))

    def test_the_exit_bar_reports_only_the_opposite_level(self):
        # Baseline TARGET exit at 10:15: with low 7475 (m 0.5, D 0.525) the stop level is not reachable inside the exit bar.
        # Conservative STOP exit at 10:05: with high 7476 (m 0.4, D 0.53) the target level (0.105) is not reachable inside the exit bar.
        bars, reasons = world()
        bars[DAY][615] = bar(7480, 7475, 7479)
        bars[DAY][605] = bar(7476, 7470, 7474)
        _, records, _ = go(bars, reasons)
        base = [x for x in records if x["scenario"] == "BASELINE"][0]
        cons = [x for x in records if x["scenario"] == "CONSERVATIVE"][0]
        self.assertEqual((base["exit_bar_opposite_possible"], cons["exit_bar_opposite_possible"]), (False, False))

    def test_a_pricer_that_disagrees_with_the_sealed_premium_stops_the_run(self):
        geo = geometry()
        geo[(DAY, 600, "PCS")] = dict(geo[(DAY, 600, "PCS")], shortPremium="0.7")
        with self.assertRaisesRegex(ValueError, "differ from the sealed geometry"):
            go(geo=geo)

    def test_a_missing_bar_or_vix_is_unassessable_and_never_imputed(self):
        bars, reasons = world()
        del bars[DAY][610]
        reasons[DAY][610] = "BAR_BAR_MISSING"
        published = run001()
        published[("V01", DAY, "BASELINE")] = dict(published[("V01", DAY, "BASELINE")], gaps_before_exit=1)
        _, records, _ = go(bars, reasons, published)
        r = [x for x in records if x["scenario"] == "BASELINE"][0]
        # the close mark at 10:10 is missing too, so the original run counted one gap; the rebuilt run must still equal the published rows
        self.assertEqual((r["unassessable"], r["unassessable_bars"], r["pre_exit_assessable"], r["gaps_before_exit"]), ({"BAR_BAR_MISSING": 1}, 1, 1, 1))

    def test_rebuilt_run_must_equal_the_published_rows(self):
        bars, reasons = world()
        del bars[DAY][610]
        with self.assertRaises(ValueError):                    # the published rows say zero gaps, the rebuilt run has one
            go(bars, reasons)
        bad = run001()
        bad[("V01", DAY, "BASELINE")] = dict(bad[("V01", DAY, "BASELINE")], net_low="34", net_high="34")
        with self.assertRaises(ValueError):
            go(run=bad)
        short = run001()
        del short[("V01", DAY, "CONSERVATIVE")]
        with self.assertRaises(ValueError):
            go(run=short)

    def test_unresolved_and_deadline_trades_examine_every_bar_to_the_deadline(self):
        # Entry 15:30 (930): marks 15:35, 15:40, 15:45 are three open bars and all are pre-exit (no exit bar) for an unresolved trade
        # and for a deadline exit.
        entry = E.Entry("V01", DAY, 930, "PCS", D(7480), D(7470), D("0.50"))
        bars, reasons = world()
        vals = stub(X.extreme_requests([entry], bars))
        for result in (E.TradeResult("UNRESOLVED", "DEADLINE_MARK_UNAVAILABLE", credit=D("0.475")),
                       E.TradeResult("RESOLVED", "DEADLINE", credit=D("0.475"), trigger_minute=945, net=D(0))):
            s = X.screen(entry, E.BASELINE, result, bars, reasons, vals)
            self.assertEqual((s["bars_open"], s["pre_exit_bars"], s["pre_exit_assessable"], s["exit_bar_assessable"]), (3, 3, 3, None))
            self.assertEqual((s["stop_possible_bars"], s["target_possible_bars"]), (0, 0))     # bars 7473 to 7476: D 0.425 to 0.625

    def test_a_pricing_failure_is_unassessable(self):
        bars, reasons = world()
        vals = stub(X.extreme_requests([ENTRY], bars))
        del vals[X.extreme_id(DAY, 610, "PUT", D(7480), "L")]
        result = E.simulate(ENTRY, R.marks_for(ENTRY, X.market_from_bars(bars), stub(R.mark_requests({"k": ENTRY}, X.market_from_bars(bars)))), E.BASELINE)
        s = X.screen(ENTRY, E.BASELINE, result, bars, reasons, vals)
        self.assertEqual(s["unassessable"], {"PRICING_PRICING_ERROR": 1})

    def test_requests_use_high_and_low_with_the_close_vix_and_stop_at_the_deadline(self):
        bars, _ = world()
        bars[DAY][605] = bar(7480, 7470, 7474, vix="21")                 # the VIX of the bar-close mark, not a neighbour's
        reqs = {r["id"]: r for r in X.extreme_requests([ENTRY], bars)}
        r = reqs[X.extreme_id(DAY, 605, "PUT", D(7480), "H")]
        self.assertEqual((r["spot"], r["vix"], r["minute"]), ("7480", "21", 605))
        self.assertEqual(reqs[X.extreme_id(DAY, 610, "PUT", D(7480), "L")]["vix"], "16")
        self.assertEqual(reqs[X.extreme_id(DAY, 605, "PUT", D(7470), "L")]["spot"], "7470")
        self.assertEqual(min(r["minute"] for r in reqs.values()), 605)
        self.assertEqual(max(r["minute"] for r in reqs.values()), 945)
        self.assertEqual(len(reqs), 2 * 2 * ((945 - 600) // 5))          # two legs, two extremes, 69 bars

    def test_dates_after_the_cutoff_are_refused(self):
        with self.assertRaises(PermissionError):
            X.bar_day("unused", "2026-11-25")


def day_file(missing_bar=(), missing_vix=()):
    def clk(m):
        return f"{m // 60:02d}:{m % 60:02d}"
    candles = [{"t": clk(m - 5), "o": 7502, "h": 7503, "l": 7499, "c": 7502} for m in range(575, 951, 5) if m not in missing_bar]
    vix = [{"time": clk(m), "vix": 16} for m in range(570, 956, 5) if m not in missing_vix]
    return json.dumps({"market_data": {"spx": {"candles_5m": candles}, "other_indexes_history": vix}}).encode()


class Bars(unittest.TestCase):
    def test_bar_day_reads_high_low_close_and_vix_and_names_each_gap(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            (tmp / f"{DAY}.json").write_bytes(day_file(missing_bar=(610,), missing_vix=(620,)))
            bars, reasons = X.bar_day(tmp, DAY)
            self.assertEqual((bars[605].high, bars[605].low, bars[605].close, bars[605].vix), (D(7503), D(7499), D(7502), D(16)))
            self.assertEqual((reasons[610], reasons[620]), ("BAR_BAR_MISSING", "VIX_ROW_MISSING"))
            self.assertEqual(len(bars) + len(reasons), 76)
            self.assertEqual(X.market_from_bars({DAY: bars})[DAY], R.market_day(tmp, DAY))      # the same market view as the original run
            self.assertEqual(X.bar_day(tmp, "2026-07-02")[1][605], "SOURCE_FILE_MISSING")
        finally:
            shutil.rmtree(tmp)


class Aggregation(unittest.TestCase):
    def rec(self, **kw):
        base = {"variant": "V06", "day": DAY, "side": "PCS", "entry": 600, "scenario": "BASELINE", "status": "RESOLVED", "reason": "TARGET", "net": D(30),
                "gaps_before_exit": 0, "bars_open": 4, "pre_exit_bars": 3, "pre_exit_assessable": 3, "unassessable": {}, "unassessable_bars": 0,
                "exit_bar_assessable": True, "stop_possible_bars": 0, "target_possible_bars": 0, "both_possible_bars": 0, "first_stop_possible": None,
                "first_target_possible": None, "exit_bar_opposite_possible": False}
        base.update(kw)
        return base

    def test_counts_and_exposure_hand_checked(self):
        rows = [self.rec(target_possible_bars=1),                                                                # a winner that may have touched the target earlier
                self.rec(stop_possible_bars=2, both_possible_bars=1, target_possible_bars=1, net=D(25), gaps_before_exit=2),   # winner exposed, gap-exposed
                self.rec(reason="STOP", net=D(-60), target_possible_bars=1, exit_bar_opposite_possible=True),    # stop with an earlier possible target
                self.rec(status="UNRESOLVED", reason="DEADLINE_MARK_UNAVAILABLE", net=None, stop_possible_bars=1, exit_bar_assessable=None, exit_bar_opposite_possible=None),
                self.rec(unassessable={"BAR_BAR_MISSING": 2}, unassessable_bars=2, pre_exit_assessable=1, side="CCS")]
        s = X.aggregate(rows, ["V06"])["BASELINE"]["V06"]
        a = s["ALL"]
        self.assertEqual((a["trades"], a["original_exits"]), (5, {"STOP": 1, "TARGET": 3, "UNRESOLVED": 1}))
        self.assertEqual((a["trades_with_possible_stop_crossing"], a["trades_with_possible_target_crossing"], a["trades_with_a_bar_where_both_levels_possible"]), (2, 3, 1))
        self.assertEqual((a["target_exits"], a["target_exits_with_possible_earlier_stop_crossing"], a["stop_exits_with_possible_earlier_target_crossing"]), (3, 1, 1))
        self.assertEqual((a["gap_exposed_target_exits"], a["gap_exposed_target_exits_with_possible_stop_crossing"], a["exit_bar_opposite_level_possible"]), (1, 1, 1))
        self.assertEqual((a["unassessable_bars"], a["unassessable_by_reason"], a["trades_fully_assessable"], a["trades_with_any_unassessable_bar"]), (2, {"BAR_BAR_MISSING": 2}, 4, 1))
        self.assertEqual((a["deadline_or_unresolved_with_possible_stop_crossing"], a["pre_exit_bars"], a["pre_exit_bars_assessable"]), (1, 15, 13))
        # original net of resolved trades 30 + 25 - 60 + 30 = 25; of the exposed target exits 25; of the gap-exposed target exits 25
        self.assertEqual((a["original_net_of_resolved_trades"], a["original_net_of_target_exits_with_possible_stop_crossing"], a["original_net_of_gap_exposed_target_exits"]), (25.0, 25.0, 25.0))
        self.assertEqual((s["PCS"]["trades"], s["CCS"]["trades"]), (4, 1))
        self.assertEqual(X.aggregate(rows, ["V06"])["CONSERVATIVE"]["V06"]["ALL"]["trades"], 0)


class Runner(unittest.TestCase):
    def test_an_existing_output_directory_fails_first_and_a_failure_leaves_a_record(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            (tmp / "taken").mkdir()
            base = ["--decision-seal", str(tmp / "nope"), "--expected-decision-seal-sha256", "0" * 64, "--geometry-root", str(tmp), "--raw-dir", str(tmp),
                    "--pricing-file", str(tmp), "--java-classpath", "x", "--run001-dir", str(tmp), "--expected-run001-manifest-sha256", "0" * 64]
            with self.assertRaises(FileExistsError):
                T.main(base + ["--output-dir", str(tmp / "taken")])
            with self.assertRaises(BaseException):
                T.main(base + ["--allow-dirty-tree", "--output-dir", str(tmp / "fresh")])
            self.assertEqual(sorted(p.name for p in (tmp / "fresh").iterdir()), ["FAILED.json"])
            self.assertEqual(json.loads((tmp / "fresh/FAILED.json").read_text())["label"], "EXPLORATORY - NOT CONFIRMED, MODEL-PRICED")
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
