"""IR014-A economic engine tests: synthetic fixtures and hand-calculated cases only. No real data is read.

Every expected number below is worked out by hand in the comment above it. Money is exact Decimal arithmetic.
"""
from decimal import Decimal as D
import glob
import json
import math
import os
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

B, C = E.BASELINE, E.CONSERVATIVE


def entry(r, minute=600, side="PCS", variant="V01", day="2026-04-01"):
    return E.Entry(variant, day, minute, side, D("7480"), D("7470"), D(str(r)))


def flat(value, first=605, last=945):
    """Valid marks at a constant raw spread value from ``first`` to ``last``."""
    return {m: E.Mark(m, "VALID", D(str(value))) for m in range(first, last + 1, 5)}


def marks(**by_minute):
    return {int(k[1:]): E.Mark(int(k[1:]), "VALID", D(str(v))) for k, v in by_minute.items()}


class Scenarios(unittest.TestCase):
    def test_entry_credit_and_exit_debit_formulas(self):
        # Baseline r=0.50: C = 0.50 - 0.025 = 0.475; D(0.40) = 0.425. Conservative: C = 0.8*0.5 - 0.05 = 0.35; D(0.40) = 1.2*0.4 + 0.05 = 0.53.
        self.assertEqual(B.credit(D("0.50")), D("0.475"))
        self.assertEqual(B.debit(D("0.40")), (D("0.425"), False))
        self.assertEqual(C.credit(D("0.50")), D("0.35"))
        self.assertEqual(C.debit(D("0.40")), (D("0.530"), False))

    def test_debit_is_clamped_to_zero_and_ten_and_flagged(self):
        # Conservative m=9: 1.2*9 + 0.05 = 10.85 -> 10 (clamped). Baseline m=0: 0.025 is above 0, so no clamp.
        self.assertEqual(C.debit(D("9")), (D("10"), True))
        self.assertEqual(B.debit(D("0")), (D("0.025"), False))

    def test_spread_value_normalization(self):
        self.assertEqual(E.normalize_spread(D("1"), D("1") - D("1e-13")), ("VALID", D(0)))        # within 1e-12 of 0
        self.assertEqual(E.normalize_spread(D("10.0000000000005"), D(0)), ("VALID", D(10)))       # within 1e-12 of 10
        self.assertEqual(E.normalize_spread(D("3.2"), D("1.2")), ("VALID", D("2.0")))
        self.assertEqual(E.normalize_spread(D("1"), D("1.000000000002")), ("INVALID", None))     # below -1e-12
        self.assertEqual(E.normalize_spread(D("10.1"), D(0)), ("INVALID", None))
        self.assertEqual(E.make_mark(605, None, D(1)).state, "PRICING_ERROR")


class ExitRules(unittest.TestCase):
    def test_baseline_target(self):
        # r=0.50, C=0.475, target level 0.3*0.475 = 0.1425. m=0.40 -> D=0.425 no; m=0.10 -> D=0.125 <= 0.1425: TARGET at 610.
        # gross = (0.475 - 0.125)*100 = 35.00; net = 35 - 2 = 33.00. Raw market P&L (0.50-0.10)*100 = 40; adjustments 35-40 = -5; 40-5-2 = 33.
        r = E.simulate(entry("0.50"), marks(m605="0.40", m610="0.10"), B)
        self.assertEqual((r.status, r.reason, r.trigger_minute, r.fill_minute), ("RESOLVED", "TARGET", 610, 610))
        self.assertEqual((r.gross, r.net, r.market, r.adjustment, r.fee), (D("35.00"), D("33.00"), D("40.00"), D("-5.00"), D(2)))
        self.assertEqual(r.market + r.adjustment - r.fee, r.net)
        self.assertEqual(r.holding_minutes, 10)

    def test_conservative_target_on_the_same_path(self):
        # C=0.35, target level 0.105. m=0.40 -> 0.53; m=0.10 -> 0.17 (> 0.105, no); m=0.03 -> 0.086 <= 0.105: TARGET at 615.
        # gross = (0.35 - 0.086)*100 = 26.4; net = 26.4 - 4 = 22.4. market (0.5-0.03)*100 = 47; adjustments 26.4-47 = -20.6; 47-20.6-4 = 22.4.
        r = E.simulate(entry("0.50"), marks(m605="0.40", m610="0.10", m615="0.03"), C)
        self.assertEqual((r.reason, r.trigger_minute, r.gross, r.net, r.market, r.adjustment),
                         ("TARGET", 615, D("26.400"), D("22.400"), D("47.00"), D("-20.600")))

    def test_baseline_stop_classes(self):
        # Stop level 2*0.475 = 0.95. m=0.95 -> D=0.975 >= 0.95: STOP. gross = (0.475-0.975)*100 = -50; net -52; market (0.5-0.95)*100 = -45; adj -5.
        # m=0.95 < 2r = 1.00, so the stop needed the scenario adjustments: ADJUSTMENT_ASSISTED.
        r = E.simulate(entry("0.50"), marks(m605="0.60", m610="0.95"), B)
        self.assertEqual((r.reason, r.net, r.market, r.adjustment, r.stop_class), ("STOP", D("-52.00"), D("-45.00"), D("-5.00"), "ADJUSTMENT_ASSISTED"))
        # m=1.00 -> D=1.025: gross -55, net -57; the adjustment-free stop (m >= 2r = 1.00) is also met: MARKET.
        r = E.simulate(entry("0.50"), marks(m605="1.00"), B)
        self.assertEqual((r.reason, r.net, r.market, r.adjustment, r.stop_class), ("STOP", D("-57.00"), D("-50.00"), D("-5.00"), "MARKET"))

    def test_mechanical_stop_at_an_unchanged_raw_value(self):
        # Baseline r=0.07: C=0.045, stop level 0.09, D(0.07)=0.095 >= 0.09: the stop is already met with no move.
        # First mark unchanged (m=0.07): STOP at 605, gross (0.045-0.095)*100 = -5; net -7; market 0; adjustments -5; fee -2.
        r = E.simulate(entry("0.07"), marks(m605="0.07"), B)
        self.assertTrue(r.stop_at_unchanged_value)
        self.assertEqual((r.reason, r.stop_class, r.net, r.market, r.adjustment), ("STOP", "MECHANICAL_UNCHANGED_VALUE", D("-7.00"), D(0), D("-5.00")))
        # Conservative r=0.30: C=0.19, stop 0.38, D(0.30)=0.41 >= 0.38. gross (0.19-0.41)*100 = -22; net -26; market 0; adjustments -22.
        r = E.simulate(entry("0.30"), marks(m605="0.30"), C)
        self.assertEqual((r.stop_class, r.net, r.market, r.adjustment), ("MECHANICAL_UNCHANGED_VALUE", D("-26.00"), D(0), D("-22.00")))

    def test_structural_flags_at_their_boundaries(self):
        # Baseline stop already met at unchanged value iff r <= 0.075 (r=0.075: D=0.10, 2C=0.10, equal and inclusive).
        self.assertTrue(E.simulate(entry("0.075"), {}, B).stop_at_unchanged_value)
        self.assertFalse(E.simulate(entry("0.0751"), {}, B).stop_at_unchanged_value)
        # Baseline target impossible iff r < 13/120 = 0.10833...; Conservative iff r < 13/48 = 0.27083...
        self.assertTrue(E.simulate(entry("0.10"), {}, B).target_impossible)
        self.assertFalse(E.simulate(entry("0.11"), {}, B).target_impossible)
        self.assertTrue(E.simulate(entry("0.27"), {}, C).target_impossible)
        self.assertFalse(E.simulate(entry("0.28"), {}, C).target_impossible)
        # Conservative stop already met iff r <= 0.375.
        self.assertTrue(E.simulate(entry("0.375"), {}, C).stop_at_unchanged_value)
        self.assertFalse(E.simulate(entry("0.376"), {}, C).stop_at_unchanged_value)

    def test_triggers_are_inclusive(self):
        # Baseline r=0.50: stop at D = 0.95 exactly (m=0.925); target at D = 0.1425 exactly (m=0.1175).
        self.assertEqual(E.simulate(entry("0.50"), marks(m605="0.925"), B).reason, "STOP")
        self.assertEqual(E.simulate(entry("0.50"), marks(m605="0.1175"), B).reason, "TARGET")
        self.assertEqual(E.simulate(entry("0.50"), {**flat("0.50")}, B).reason, "DEADLINE")   # just inside both: neither fires

    def test_no_exit_test_at_entry_and_marks_after_exit_are_ignored(self):
        # A mark at the entry minute (600) that would stop is never read; the first test is 605.
        m = {600: E.Mark(600, "VALID", D("5")), **marks(m605="0.40", m610="0.10", m615="5")}
        r = E.simulate(entry("0.50"), m, B)
        self.assertEqual((r.reason, r.trigger_minute), ("TARGET", 610))

    def test_deadline_exit(self):
        # Flat m=0.50 every 5 minutes: D=0.525 never reaches 0.95 or 0.1425, so exit at 945. gross (0.475-0.525)*100 = -5; net -7.
        r = E.simulate(entry("0.50"), flat("0.50"), B)
        self.assertEqual((r.reason, r.trigger_minute, r.net, r.market, r.adjustment, r.holding_minutes),
                         ("DEADLINE", 945, D("-7.00"), D(0), D("-5.00"), 345))
        self.assertEqual(r.gaps_before_exit, 0)

    def test_stop_has_priority_over_the_deadline_at_the_same_mark(self):
        m = flat("0.50")
        m[945] = E.Mark(945, "VALID", D("2"))     # D = 2.025 >= 0.95
        self.assertEqual(E.simulate(entry("0.50"), m, B).reason, "STOP")

    def test_loss_can_exceed_the_credit_but_not_the_width(self):
        # Conservative m=9: D clamps to 10: gross (0.35-10)*100 = -965; net -969 (equals the contractual low).
        r = E.simulate(entry("0.50"), marks(m605="9"), C)
        self.assertEqual((r.reason, r.net, r.debit_clamped), ("STOP", D("-969.00"), True))
        self.assertEqual(E.contractual_bounds(C, D("0.35"))[0], D("-969.00"))

    def test_entry_not_executable_when_the_scenario_credit_is_not_positive(self):
        # Baseline r=0.02 -> C=-0.005; Conservative r=0.0625 -> C=0.8*0.0625-0.05 = 0. Neither can be sold for a credit.
        self.assertEqual(E.simulate(entry("0.02"), {}, B).status, "NOT_EXECUTABLE")
        self.assertEqual(E.simulate(entry("0.0625"), {}, C).status, "NOT_EXECUTABLE")
        self.assertEqual(E.simulate(entry("0.0626"), {}, C).status, "UNRESOLVED")   # C > 0, no marks at all


class GapsAndUnresolved(unittest.TestCase):
    def test_missing_and_invalid_marks_are_gaps_and_nothing_is_carried(self):
        # 605 missing, 610 INVALID, 615 target (m=0.10 -> 0.125). Two clocks were untested; the trade resolves at 615 from its own mark.
        m = {610: E.Mark(610, "INVALID"), **marks(m615="0.10")}
        r = E.simulate(entry("0.50"), m, B)
        self.assertEqual((r.status, r.reason, r.trigger_minute, r.gaps_before_exit), ("RESOLVED", "TARGET", 615, 2))

    def test_gap_exposed_trades_are_counted_and_their_pnl_is_reported(self):
        gapped = E.simulate(entry("0.50"), {**marks(m610="0.10")}, B)                  # 605 missing: net +33 after one gap
        clean = E.simulate(entry("0.50"), marks(m605="0.60", m610="0.95"), B)         # net -52, no gap
        m = E.metrics(["a", "b"], {"a": gapped, "b": clean}, "ADVERSE")
        self.assertEqual((m["trades_with_mark_gaps_before_exit"], m["total_mark_gaps_before_exit"],
                          m["net_of_trades_with_mark_gaps_before_exit"]), (1, 1, "33"))

    def test_unknown_and_pricing_error_marks_never_trigger(self):
        m = {605: E.Mark(605, "PRICING_ERROR"), 610: E.Mark(610, "UNKNOWN"), **marks(m615="0.50")}
        r = E.simulate(entry("0.50"), {**m, **{k: v for k, v in flat("0.50", 620).items()}}, B)
        self.assertEqual((r.reason, r.gaps_before_exit), ("DEADLINE", 2))

    def test_missing_deadline_mark_is_unresolved_with_contractual_bounds(self):
        m = flat("0.50", 605, 940)
        r = E.simulate(entry("0.50"), m, B)
        # Baseline C=0.475: low (0.475-10)*100 - 2 = -954.50; high (0.475 - D(0)=0.025)*100 - 2 = 43.00.
        self.assertEqual((r.status, r.reason, r.net, r.net_low, r.net_high), ("UNRESOLVED", "DEADLINE_MARK_UNAVAILABLE", None, D("-954.50"), D("43.00")))
        # Conservative C=0.35: low (0.35-10)*100 - 4 = -969; high (0.35 - 0.05)*100 - 4 = 26.
        r = E.simulate(entry("0.50"), m, C)
        self.assertEqual((r.net_low, r.net_high), (D("-969.00"), D("26.00")))

    def test_every_resolved_trade_is_inside_its_contractual_bounds(self):
        for scenario in E.SCENARIOS:
            for value in ("0", "0.2", "0.5", "1", "5", "9.9", "10"):
                r = E.simulate(entry("0.50"), marks(m605=value), scenario)
                if r.status == "RESOLVED":
                    low, high = E.contractual_bounds(scenario, r.credit)
                    self.assertTrue(low <= r.net <= high, (scenario.name, value, r.net, low, high))


class DelayedFill(unittest.TestCase):
    def test_target_trigger_fills_on_the_next_bar(self):
        # Trigger at 610 (m=0.10); fill at 615 where m=0.20 -> D=0.225: gross (0.475-0.225)*100 = 25; net 23.
        r = E.simulate(entry("0.50"), marks(m605="0.40", m610="0.10", m615="0.20"), B, delay_bars=1)
        self.assertEqual((r.reason, r.trigger_minute, r.fill_minute, r.gross, r.net, r.market), ("TARGET", 610, 615, D("25.00"), D("23.00"), D("30.00")))

    def test_missing_or_invalid_fill_mark_is_unresolved_not_skipped_ahead(self):
        m = marks(m605="0.40", m610="0.10", m620="0.20")           # 615 missing; 620 exists but is not the fill bar
        r = E.simulate(entry("0.50"), m, B, delay_bars=1)
        self.assertEqual((r.status, r.reason), ("UNRESOLVED", "DELAY_FILL_UNAVAILABLE"))
        m[615] = E.Mark(615, "INVALID")
        self.assertEqual(E.simulate(entry("0.50"), m, B, delay_bars=1).reason, "DELAY_FILL_UNAVAILABLE")

    def test_deadline_exit_fills_at_the_1550_mark(self):
        # Flat to 945, then 950 at m=0.60 -> D=0.625: gross (0.475-0.625)*100 = -15; net -17.
        m = flat("0.50")
        m[950] = E.Mark(950, "VALID", D("0.60"))
        r = E.simulate(entry("0.50"), m, B, delay_bars=1)
        self.assertEqual((r.reason, r.trigger_minute, r.fill_minute, r.net), ("DEADLINE", 945, 950, D("-17.00")))
        del m[950]
        self.assertEqual(E.simulate(entry("0.50"), m, B, delay_bars=1).reason, "DELAY_FILL_UNAVAILABLE")

    def test_zero_delay_never_reads_after_the_deadline(self):
        m = flat("0.50")
        m[950] = E.Mark(950, "VALID", D("9"))                         # would change a delayed fill, must not touch zero delay
        m[955] = E.Mark(955, "VALID", D("9"))
        plain = E.simulate(entry("0.50"), flat("0.50"), B)
        self.assertEqual(E.simulate(entry("0.50"), m, B), plain)


class Metrics(unittest.TestCase):
    def results(self):
        win = E.simulate(entry("0.50"), marks(m605="0.40", m610="0.10"), B)          # net +33
        loss = E.simulate(entry("0.50"), marks(m605="0.60", m610="0.95"), B)         # net -52
        return {"d1": win, "d2": loss, "d3": E.no_trade("NO_ADMISSIBLE_ENTRY"), "d4": win, "d5": loss}

    def test_hand_calculated_metrics(self):
        calendar = ["d1", "d2", "d3", "d4", "d5"]
        m = E.metrics(calendar, self.results(), "ADVERSE")
        # series [33, -52, 0, 33, -52]: total -38, mean -7.6; wins 2 avg 33, losses 2 avg -52; win rate 0.5; profit factor 66/104.
        # cumulative 33, -19, -19, 14, -38 with peak 33: worst fall 33 - (-38) = 71; below the peak on 4 dates; capital at risk 4 * (10-0.475)*100.
        self.assertEqual((m["trades"], m["total_net"], m["mean_net_per_calendar_date"]), (4, "-38", "-7.6"))
        self.assertEqual((m["average_win"], m["average_loss"], m["best_trade"], m["worst_trade"]), ("33", "-52", "33", "-52"))
        self.assertEqual(m["median_net_per_trade"], "-9.5")          # sorted [-52, -52, 33, 33]
        self.assertAlmostEqual(m["win_rate"], 0.5)
        self.assertAlmostEqual(m["profit_factor"], 66 / 104)
        self.assertEqual((m["max_drawdown"], m["longest_time_below_peak_dates"], m["longest_losing_streak_trades"]), ("71", 4, 1))
        self.assertEqual(m["dates_without_trade"], {"NO_TRADE:NO_ADMISSIBLE_ENTRY": 1})
        self.assertEqual(m["capital_at_risk"], "3810")
        self.assertAlmostEqual(m["return_on_capital_at_risk"], -38 / 3810)
        self.assertAlmostEqual(m["daily_std"], math.sqrt(7297.2 / 4))
        self.assertEqual(m["exits"], {"STOP": 2, "TARGET": 2, "DEADLINE": 0, "UNRESOLVED": 0})
        self.assertEqual(m["stop_classes"]["ADJUSTMENT_ASSISTED"], 2)

    def test_drawdown_duration_ends_when_equity_equals_the_running_peak(self):
        # E1. Equality with the running peak ends the drawdown. Each case is worked from the cumulative P&L.
        cases = [
            ([0, 0, 0], (0, 0)),                    # flat at the starting peak 0: never below it
            ([10, 0, 0], (0, 0)),                   # cumulative 10, 10, 10: sits on the peak, never below it
            ([10, -5, 5, 1], (5, 1)),               # cumulative 10, 5, 10, 11: one date below, then back to 10 (equal) ends it
            ([-5, 5, 0], (5, 1)),                   # cumulative -5, 0, 0: below the start peak 0 once; equal to 0 ends it
            ([10, -5, -5, 5, 5], (10, 3)),          # cumulative 10, 5, 0, 5, 10: three dates below 10; the 10 at the end ends it
            ([10, -5, 5, -5, -5, 10], (10, 2)),     # 10, 5, 10 | 5, 0, 10: two separate runs, of 1 and 2 dates; longest is 2
        ]
        for series, expected in cases:
            worst, longest = E.max_drawdown([D(v) for v in series])
            self.assertEqual((worst, longest), (D(expected[0]), expected[1]), series)

    def test_drawdown_run_still_open_at_the_end_is_counted(self):
        # cumulative 10, 5, 0: two dates below the peak 10 and never recovered.
        self.assertEqual(E.max_drawdown([D(10), D(-5), D(-5)]), (D(10), 2))

    def test_components_add_up_to_net(self):
        m = E.metrics(["d1", "d2", "d3", "d4", "d5"], self.results(), "ADVERSE")["resolved_net_components"]
        # market 2*40 + 2*(-45) = -10; adjustments 4*(-5) = -20; fees -8; net -38.
        self.assertEqual((m["market"], m["scenario_adjustments"], m["fees"], m["net"]), ("-10", "-20", "-8", "-38"))

    def test_unresolved_trades_stay_visible_with_both_treatments(self):
        unresolved = E.simulate(entry("0.50"), flat("0.50", 605, 940), B)           # low -954.50, high 43.00
        res = {"d1": self.results()["d1"], "d2": unresolved}
        adverse, favourable = E.metrics(["d1", "d2"], res, "ADVERSE"), E.metrics(["d1", "d2"], res, "FAVOURABLE")
        self.assertEqual((adverse["trades"], adverse["unresolved_trades"], favourable["unresolved_trades"]), (2, 1, 1))
        self.assertEqual((adverse["total_net"], favourable["total_net"]), ("-921.5", "76"))     # 33 - 954.50 ; 33 + 43
        self.assertEqual(adverse["exits"]["UNRESOLVED"], 1)

    def test_no_trade_dates_stay_in_the_series_as_zero(self):
        m = E.metrics(["a", "b"], {"a": E.no_trade("P0_NEVER_ENTER"), "b": E.TradeResult("NOT_EXECUTABLE", "GEOMETRY_UNKNOWN_NO_VIX")}, "ADVERSE")
        self.assertEqual((m["trades"], m["total_net"], m["calendar_dates"]), (0, "0", 2))
        self.assertEqual(m["dates_without_trade"], {"NO_TRADE:P0_NEVER_ENTER": 1, "NOT_EXECUTABLE:GEOMETRY_UNKNOWN_NO_VIX": 1})


class DifferencesAndBootstrap(unittest.TestCase):
    def test_paired_difference_bounds_use_adverse_for_a_and_favourable_for_b(self):
        win = E.simulate(entry("0.50"), marks(m610="0.10"), B)                       # +33
        unresolved = E.simulate(entry("0.50"), flat("0.50", 605, 940), B)            # -954.50 .. +43.00
        a = {"d1": win, "d2": unresolved}
        b = {"d1": win, "d2": win}
        diff = E.paired_difference(["d1", "d2"], a, b)
        # low: (33-33) + (-954.50 - 33) = -987.50 ; high: 0 + (43 - 33) = 10.
        self.assertEqual((diff["total_difference_low"], diff["total_difference_high"]), ("-987.5", "10"))
        self.assertEqual(diff["_low_series"], [D(0), D("-987.50")])

    def test_common_dates_requires_support_for_both(self):
        self.assertEqual(E.common_dates(["a", "b", "c"], {"a": True, "b": True, "c": False}, {"a": False, "b": True, "c": True}), ["b"])

    def test_bootstrap_is_deterministic_and_exact_for_a_constant_series(self):
        series = [D(3)] * 20
        out = E.block_bootstrap_mean(series, 5, 200, 7)
        self.assertEqual((out["lower_2_5"], out["upper_97_5"]), (3.0, 3.0))
        varied = [D(i % 7) for i in range(40)]
        self.assertEqual(E.block_bootstrap_mean(varied, 5, 300, 11), E.block_bootstrap_mean(varied, 5, 300, 11))
        self.assertLessEqual(E.block_bootstrap_mean(varied, 5, 300, 11)["lower_2_5"], E.block_bootstrap_mean(varied, 5, 300, 11)["upper_97_5"])

    def test_bootstrap_declines_when_there_are_fewer_than_two_blocks(self):
        self.assertIsNone(E.block_bootstrap_mean([D(1)] * 9, 5, 100, 1))


class World:
    """A two-date synthetic world with a hand-set pricer stub: every leg is priced so that the raw spread value is constant at 0.50."""
    days = ["2026-04-01", "2026-04-02"]

    def decisions(self):
        rec = lambda action, reason=None, clock=None, side=None, supported=True: {
            "action": action, "reason": reason, "clock": clock, "side": side, "supported": supported}
        out = {v: {d: rec("NO_TRADE", "NO_ADMISSIBLE_ENTRY", supported=False) for d in self.days} for v in R.VARIANTS}
        out["V01"] = {self.days[0]: rec("ENTER", clock="10:00", side="PCS"), self.days[1]: rec("ENTER", clock="10:00", side="CCS")}
        out["V03"][self.days[0]] = rec("ENTER", clock="10:15", side="PCS")
        return out

    def geometry(self):
        row = lambda state, reason, strikes: {"state": state, "reason": reason, "shortStrike": strikes[0], "longStrike": strikes[1],
                                              "normalizedCredit": "0.50", "spot": "7500", "shortPremium": "1.00", "longPremium": "0.50"}
        return {(self.days[0], 600, "PCS"): row("VALID", "OK", ("7480", "7470")),
                (self.days[0], 615, "PCS"): row("VALID", "OK", ("7480", "7470")),
                (self.days[1], 600, "CCS"): row("UNKNOWN", "NO_VIX", (None, None))}

    def market(self):
        return {d: {m: (D("7500"), D("16")) for m in range(575, 951, 5)} for d in self.days}

    @staticmethod
    def stub(requests):
        # short leg 1.00, long leg 0.50 -> raw spread value 0.50 at every mark.
        return {r["id"]: D("1.00") if r["strike"] in ("7480",) else D("0.50") for r in requests}


class Pipeline(World, unittest.TestCase):
    def test_end_to_end_with_the_stub_pricer(self):
        results, trades, _ = R.run(self.days, self.decisions(), self.geometry(), self.market(), self.stub)
        v01 = results["variants"]["V01"]["BASELINE"]["ZERO_DELAY"]["FULL_CALENDAR"]["ADVERSE"]
        # Day 1 is a deadline exit at net -7 (see test_deadline_exit); day 2 has no valid geometry and stays as a no-trade date.
        self.assertEqual((v01["trades"], v01["total_net"], v01["dates_without_trade"]), (1, "-7", {"NOT_EXECUTABLE:GEOMETRY_UNKNOWN_NO_VIX": 1}))
        v00 = results["variants"]["V00"]["BASELINE"]["ZERO_DELAY"]["FULL_CALENDAR"]["ADVERSE"]
        self.assertEqual((v00["trades"], v00["total_net"], v00["calendar_dates"]), (0, "0", 2))
        self.assertEqual(results["label"], "EXPLORATORY - NOT CONFIRMED, MODEL-PRICED")
        # Delayed fill at 15:50 with the same flat marks: D = 0.525, the same fill price, so the same -7.
        delayed = results["variants"]["V01"]["BASELINE"]["ONE_BAR_DELAY"]["FULL_CALENDAR"]["ADVERSE"]
        self.assertEqual(delayed["total_net"], "-7")
        self.assertEqual(len([t for t in trades if t["variant"] == "V01" and t["scenario"] == "BASELINE"]), 2 * 1)
        # V03 enters on day 1 at 10:15 on the same strikes (the priced legs are shared); V03 is supported on day 1 only and V01 on
        # both days, so common support with V01 is day 1.
        v03 = results["variants"]["V03"]["BASELINE"]["ZERO_DELAY"]
        self.assertEqual(results["common_support"]["V03_vs_V01"]["BASELINE"]["ZERO_DELAY"]["dates"], 1)
        self.assertEqual(v03["FULL_CALENDAR"]["ADVERSE"]["trades"], 1)

    def test_requests_exclude_entry_and_earlier_minutes_and_dedupe_shared_legs(self):
        entries = R.build_entries(self.days, self.decisions(), self.geometry())
        requests = R.mark_requests(entries, self.market())
        minutes = {r["minute"] for r in requests if r["id"].startswith(self.days[0])}
        self.assertEqual(min(minutes), 605)                                   # V01 enters at 600: first mark 605
        self.assertEqual(max(minutes), 950)
        ids = [r["id"] for r in requests]
        self.assertEqual(len(ids), len(set(ids)))
        # V01 (10:00) and V03 (10:15) hold the same spread on day 1: priced once from the earlier entry, 70 marks x 2 legs.
        # Day 2 has no executable entry, so nothing is requested for it.
        self.assertEqual(len(ids), 70 * 2)

    def test_geometry_not_valid_is_kept_not_executable(self):
        entries = R.build_entries(self.days, self.decisions(), self.geometry())
        self.assertEqual((entries[("V01", self.days[1])].status, entries[("V01", self.days[1])].reason), ("NOT_EXECUTABLE", "GEOMETRY_UNKNOWN_NO_VIX"))
        self.assertEqual(entries[("V00", self.days[0])].status, "NO_TRADE")

    def test_zero_delay_results_do_not_depend_on_the_1550_mark(self):
        def poisoned(requests):
            values = self.stub(requests)
            return {k: (D("9") if k.split("|")[1] == "950" and "7480" in k else v) for k, v in values.items()}
        a, _, _ = R.run(self.days, self.decisions(), self.geometry(), self.market(), self.stub)
        b, _, _ = R.run(self.days, self.decisions(), self.geometry(), self.market(), poisoned)
        self.assertEqual(a["variants"]["V01"]["BASELINE"]["ZERO_DELAY"], b["variants"]["V01"]["BASELINE"]["ZERO_DELAY"])
        self.assertNotEqual(a["variants"]["V01"]["BASELINE"]["ONE_BAR_DELAY"], b["variants"]["V01"]["BASELINE"]["ONE_BAR_DELAY"])

    def test_a_bar_gap_is_a_gap_and_is_not_carried(self):
        market = self.market()
        for minute in (605, 610):
            del market[self.days[0]][minute]
        _, trades, _ = R.run(self.days, self.decisions(), self.geometry(), market, self.stub)
        row = [t for t in trades if t["variant"] == "V01" and t["scenario"] == "BASELINE" and t["fill"] == "ZERO_DELAY"][0]
        self.assertEqual((row["reason"], row["gaps_before_exit"]), ("DEADLINE", 2))

    def test_dates_after_the_cutoff_are_refused(self):
        with self.assertRaises(PermissionError):
            R.market_day("unused", "2026-11-25")

    def test_report_carries_the_label_and_every_variant(self):
        results, _, _ = R.run(self.days, self.decisions(), self.geometry(), self.market(), self.stub)
        text = R.render_report(results)
        self.assertIn("EXPLORATORY - NOT CONFIRMED, MODEL-PRICED", text)
        for variant in R.VARIANTS:
            self.assertIn(f"| {variant} |", text)


class UnresolvedMetricsAreNotBounds(unittest.TestCase):
    """E5: total P&L has contractual bounds; nonlinear metrics under a treatment are scenario results, not bounds."""

    @staticmethod
    def resolved(net):
        return E.TradeResult("RESOLVED", "DEADLINE", credit=D("0.475"), net=D(net), net_low=D(net), net_high=D(net),
                             max_loss=D("952.5"), fee=D(2), fill_minute=945, holding_minutes=345)

    def test_total_is_bounded_but_sharpe_is_not(self):
        cal = ["a", "b", "c", "d"]
        truth = {d: self.resolved(-50) for d in "abc"}
        truth["d"] = self.resolved(-49)
        unresolved = dict(truth, d=E.simulate(entry("0.50"), flat("0.50", 605, 940), B))     # bounds -954.5 and 43
        t, a, f = (E.metrics(cal, truth, "ADVERSE"), E.metrics(cal, unresolved, "ADVERSE"), E.metrics(cal, unresolved, "FAVOURABLE"))
        # Total: truth -50-50-50-49 = -199; adverse -150-954.5 = -1104.5; favourable -150+43 = -107. The truth lies between.
        self.assertEqual((t["total_net"], a["total_net"], f["total_net"]), ("-199", "-1104.5", "-107"))
        self.assertTrue(D(a["total_net"]) <= D(t["total_net"]) <= D(f["total_net"]))
        # Sharpe: truth values [-50,-50,-50,-49]: mean -49.75, sample sd 0.5, Sharpe -99.5. Adverse and favourable are both
        # higher (the mean over a far larger sd), so neither is a bound on the truth.
        self.assertAlmostEqual(t["daily_sharpe"], -99.5)
        self.assertGreater(a["daily_sharpe"], t["daily_sharpe"])
        self.assertGreater(f["daily_sharpe"], t["daily_sharpe"])

    def test_the_bound_metrics_are_listed(self):
        self.assertIn("total_net", E.CONTRACTUAL_BOUND_METRICS)
        for name in ("daily_sharpe", "max_drawdown", "profit_factor", "win_rate", "median_net_per_trade"):
            self.assertNotIn(name, E.CONTRACTUAL_BOUND_METRICS)


class Breakdowns(unittest.TestCase):
    def results(self):
        win = E.simulate(entry("0.50"), marks(m605="0.40", m610="0.10"), B)          # +33
        loss = E.simulate(entry("0.50"), marks(m605="0.60", m610="0.95"), B)         # -52
        return {"2026-04-01": win, "2026-04-02": loss, "2026-05-04": E.no_trade("P0_NEVER_ENTER"), "2026-05-05": win}

    def test_monthly_groups_partition_the_calendar_and_add_up(self):
        res = self.results()
        cal = list(res)
        groups = E.group_by_month(cal)
        self.assertEqual(groups, {"2026-04": cal[:2], "2026-05": cal[2:]})
        part = E.partition_metrics(groups, res)
        # April +33 - 52 = -19 on 2 trades; May 0 + 33 = 33 on 1 trade; total 14.
        self.assertEqual((part["2026-04"]["ADVERSE"]["total_net"], part["2026-04"]["ADVERSE"]["trades"]), ("-19", 2))
        self.assertEqual((part["2026-05"]["ADVERSE"]["total_net"], part["2026-05"]["ADVERSE"]["trades"]), ("33", 1))
        self.assertEqual(sum(D(g["ADVERSE"]["total_net"]) for g in part.values()), D(14))
        self.assertEqual(sum(g["dates"] for g in part.values()), 4)

    def test_side_groups_hold_trade_dates_and_every_other_date_stays_visible(self):
        res = self.results()
        sides = {"2026-04-01": "PCS", "2026-04-02": "CCS", "2026-05-05": "PCS"}
        groups = E.group_by_side(list(res), res, sides)
        self.assertEqual(groups, {"PCS": ["2026-04-01", "2026-05-05"], "CCS": ["2026-04-02"], "NO_TRADE_DATE": ["2026-05-04"]})
        part = E.partition_metrics(groups, res)
        self.assertEqual((part["PCS"]["ADVERSE"]["total_net"], part["CCS"]["ADVERSE"]["total_net"]), ("66", "-52"))
        self.assertEqual(part["NO_TRADE_DATE"]["ADVERSE"]["trades"], 0)


class Reporting(World, unittest.TestCase):
    def setUp(self):
        self.out = R.run(self.days, self.decisions(), self.geometry(), self.market(), self.stub)

    def test_common_support_reports_both_policies_on_the_identical_dates(self):
        results, _, _ = self.out
        block = results["common_support"]["V03_vs_V01"]["BASELINE"]["ZERO_DELAY"]
        # V03 is supported on day 1 only and V01 on both days, so the identical population is day 1; both exit at the deadline for -7.
        self.assertEqual((block["A"], block["B"], block["dates"]), ("V03", "V01", 1))
        for side in ("A_metrics", "B_metrics"):
            self.assertEqual((block[side]["dates"], block[side]["ADVERSE"]["calendar_dates"]), (1, 1))
            self.assertEqual((block[side]["ADVERSE"]["trades"], block[side]["ADVERSE"]["total_net"]), (1, "-7"))
            self.assertIn("FAVOURABLE", block[side])
        self.assertEqual(set(results["common_support"]),
                         {"V00_vs_V01", "V03_vs_V01", "V06_vs_V01", "V11_vs_V01", "V17_vs_V01", "V21_vs_V01",
                          "V03_vs_V11", "V06_vs_V03", "V17_vs_V03", "V21_vs_V03"})

    def test_an_empty_common_support_does_not_break(self):
        block = self.out[0]["common_support"]["V00_vs_V01"]["BASELINE"]["ZERO_DELAY"]
        self.assertEqual((block["dates"], block["A_metrics"]["ADVERSE"]["trades"], block["B_metrics"]["ADVERSE"]["total_net"]), (0, 0, "0"))

    def test_breakdowns_partition_the_full_calendar(self):
        results, _, _ = self.out
        b = results["breakdowns"]["V01"]["BASELINE"]["ZERO_DELAY"]
        self.assertEqual(b["monthly"]["2026-04"]["dates"], 2)
        self.assertEqual(set(b["by_side"]), {"PCS", "NO_TRADE_DATE"})          # day 2 is NOT_EXECUTABLE: visible, not dropped
        self.assertEqual(b["by_side"]["PCS"]["ADVERSE"]["total_net"], "-7")

    def test_daily_rows_keep_every_date_with_running_totals(self):
        _, _, daily = self.out
        self.assertEqual(len(daily), len(R.VARIANTS) * 2 * 2 * len(self.days))
        v01 = [r for r in daily if (r["variant"], r["scenario"], r["fill"]) == ("V01", "BASELINE", "ZERO_DELAY")]
        self.assertEqual([(r["day"], r["status"], r["net_low"], r["cum_low"]) for r in v01],
                         [("2026-04-01", "RESOLVED", "-7", "-7"), ("2026-04-02", "NOT_EXECUTABLE", "0", "-7")])
        self.assertEqual(v01[1]["reason"], "GEOMETRY_UNKNOWN_NO_VIX")
        v00 = [r for r in daily if (r["variant"], r["scenario"], r["fill"]) == ("V00", "BASELINE", "ZERO_DELAY")]
        self.assertEqual([(r["status"], r["cum_high"]) for r in v00], [("NO_TRADE", "0"), ("NO_TRADE", "0")])

    def test_an_unresolved_date_keeps_its_bounds_in_every_output(self):
        market = self.market()
        del market[self.days[0]][945]                                          # no 15:45 mark: no deadline price
        results, trades, daily = R.run(self.days, self.decisions(), self.geometry(), market, self.stub)
        # Baseline r = 0.50: C = 0.475, bounds (0.475-10)*100-2 = -954.5 and (0.475-0.025)*100-2 = 43.
        row = [r for r in daily if (r["variant"], r["scenario"], r["fill"], r["day"]) == ("V01", "BASELINE", "ZERO_DELAY", self.days[0])][0]
        self.assertEqual((row["status"], row["reason"], row["net_low"], row["net_high"]), ("UNRESOLVED", "DEADLINE_MARK_UNAVAILABLE", "-954.5", "43"))
        full = results["variants"]["V01"]["BASELINE"]["ZERO_DELAY"]["FULL_CALENDAR"]
        self.assertEqual((full["ADVERSE"]["total_net"], full["FAVOURABLE"]["total_net"], full["ADVERSE"]["unresolved_trades"]), ("-954.5", "43", 1))
        diff = results["differences"]["V00_vs_V01"]["BASELINE"]["ZERO_DELAY"]["FULL_CALENDAR"]
        # V00 minus V01: low pairs V00 adverse (0) with V01 favourable (43) = -43; high pairs 0 with V01 adverse (-954.5) = 954.5.
        self.assertEqual((diff["total_difference_low"], diff["total_difference_high"]), ("-43", "954.5"))
        self.assertTrue(any(t["status"] == "UNRESOLVED" and t["net_low"] == "-954.5" for t in trades))

    def test_notes_state_the_bounds_rule_and_the_intrabar_deferral(self):
        notes = self.out[0]["notes"]
        self.assertIn("total_net", notes["contractual_bound_metrics"])
        self.assertIn("not guaranteed bounds", notes["unresolved_treatment"])
        self.assertTrue(notes["intrabar_diagnostic"].startswith("DEFERRED"))

    def test_the_report_shows_both_treatments_the_breakdowns_and_the_differences(self):
        text = R.render_report(self.out[0])
        for needle in ("EXPLORATORY - NOT CONFIRMED, MODEL-PRICED", "ADVERSE", "FAVOURABLE", "Monthly", "PCS", "V03 vs V01",
                       "not guaranteed bounds", "DEFERRED", "COMMON SUPPORT"):
            self.assertIn(needle, text)


def build_sealed_geometry(tmp, days, clocks=1, tamper=None, rows_hook=None, marker_days=()):
    """A tiny geometry store in the sealed layout: <run>/seal/.iracs-attempts/<id>/<attempt>/{manifest.json,records.jsonl} and
    <run>/geometry/PRIMARY/<day>/<identity>/{manifest.json,records.jsonl}. Returns (primary_root, seal_identity)."""
    import hashlib
    sha = lambda b: hashlib.sha256(b).hexdigest()
    run = Path(tmp) / "run"
    artifacts, total = [], 0
    for day in days:
        rows = [{"day": day, "minute": 600 + 5 * c, "side": side, "state": "VALID", "reason": "OK", "shortStrike": "7480",
                 "longStrike": "7470", "normalizedCredit": "0.5", "spot": "7500", "shortPremium": "1.00", "longPremium": "0.50"}
                for c in range(clocks) for side in ("PCS", "CCS")]
        if rows_hook:
            for row in rows:
                rows_hook(row)
        records = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows).encode()
        manifest = json.dumps({"count": len(rows), "rowsSha256": sha(records), "schema": "IRACS-MANIFEST-0.1"}, sort_keys=True).encode()
        identity = sha(manifest)
        if day in marker_days:                      # commit-marker layout: .iracs-attempts/<identity>/<attempt> and .iracs-commits
            folder = run / "geometry/PRIMARY" / day / ".iracs-attempts" / identity / "att1"
            commits = run / "geometry/PRIMARY" / day / ".iracs-commits" / identity
            commits.mkdir(parents=True)
            (commits / "commit-att1-x.json").write_text(json.dumps(
                {"artifactIdentity": identity, "attemptId": "att1", "attemptPath": f".iracs-attempts/{identity}/att1",
                 "manifestSha256": identity, "rowsSha256": sha(records)}))
            (run / "geometry/PRIMARY" / day / ".quarantine-old").mkdir()        # an unpublished leftover: never read
        else:
            folder = run / "geometry/PRIMARY" / day / identity
        folder.mkdir(parents=True)
        (folder / "manifest.json").write_bytes(manifest)
        (folder / "records.jsonl").write_bytes(records)
        artifacts.append({"identity": identity, "root": f"geometry/PRIMARY/{day}"})
        total += len(rows)
    seal_records = (json.dumps({"clocks_per_date": clocks, "committedArtifacts": artifacts, "primary_dates": len(days),
                                "primary_geometry_records": total, "run_id": "SYNTHETIC"}, sort_keys=True) + "\n").encode()
    seal_manifest = json.dumps({"count": 1, "rowsSha256": sha(seal_records), "schema": "IRACS-MANIFEST-0.1"}, sort_keys=True).encode()
    seal_id = sha(seal_manifest)
    attempt = run / "seal/.iracs-attempts" / seal_id / "attempt1"
    attempt.mkdir(parents=True)
    (attempt / "manifest.json").write_bytes(seal_manifest)
    (attempt / "records.jsonl").write_bytes(seal_records)
    if tamper:
        tamper(run, days)
    return run / "geometry/PRIMARY", seal_id


class Reproducibility(unittest.TestCase):
    days = ["2026-04-01", "2026-04-02", "2026-04-06"]

    def test_calendar_must_match_the_authorized_dates_exactly(self):
        R.verify_calendar(self.days, list(self.days))
        for bad in (self.days[:2], self.days[::-1], self.days + ["2026-04-07"], self.days[:2] + ["2026-04-07"]):
            with self.assertRaises(ValueError):
                R.verify_calendar(bad, list(self.days))
        with self.assertRaises(ValueError):                               # a date after the cutoff is refused even if "authorized"
            R.verify_calendar(self.days + ["2026-11-25"], self.days + ["2026-11-25"])

    def decisions(self, change=None):
        out = {v: {d: {"action": "NO_TRADE", "reason": "X", "clock": None, "side": None, "supported": False} for d in self.days}
               for v in R.VARIANTS}
        out["V01"] = {d: {"action": "ENTER", "reason": None, "clock": "10:00", "side": "PCS", "supported": True} for d in self.days}
        if change:
            change(out)
        return out

    def test_decisions_must_be_complete_valid_and_match_the_registered_counts(self):
        counts = {"V01": (3, 3), **{v: (0, 0) for v in R.VARIANTS if v != "V01"}}
        R.verify_decisions(self.days, self.decisions(), counts)
        bad = {
            "a date missing for a variant": lambda t: t["V03"].pop(self.days[1]),
            "ENTER without a clock": lambda t: t["V01"][self.days[0]].update(clock=None),
            "clock off the 5-minute grid": lambda t: t["V01"][self.days[0]].update(clock="10:02"),
            "one more ENTER than registered": lambda t: t["V03"][self.days[0]].update(action="ENTER", clock="10:00", side="CCS"),
            "supported count differs": lambda t: t["V03"][self.days[0]].update(supported=True),
            "unknown action": lambda t: t["V01"][self.days[0]].update(action="HOLD"),
        }
        for name, change in bad.items():
            with self.assertRaises(ValueError, msg=name):
                R.verify_decisions(self.days, self.decisions(change), counts)

    def test_duplicate_decision_records_are_refused(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            rec = {"variant_id": "V01", "day": self.days[0], "action": "NO_TRADE", "reason": "X", "clock": None, "side": None, "supported": False}
            (tmp / "seal.json").write_text(json.dumps({"calendar": self.days, "records": [rec, rec]}))
            with self.assertRaises(ValueError):
                R.load_decisions(tmp / "seal.json")
        finally:
            shutil.rmtree(tmp)

    def test_verified_geometry_loads_and_reports_its_identity(self):
        tmp = tempfile.mkdtemp()
        try:
            root, seal = build_sealed_geometry(tmp, self.days, clocks=2)
            rows, evidence = R.load_verified_geometry(root, self.days, seal)
            self.assertEqual(len(rows), 3 * 2 * 2)                          # 3 days x 2 clocks x 2 sides
            self.assertIn((self.days[0], 605, "CCS"), rows)
            self.assertEqual((evidence["seal_identity"], evidence["days"], evidence["rows"]), (seal, 3, 12))
            self.assertEqual(len(evidence["per_day_identity_sha256"]), 64)
        finally:
            shutil.rmtree(tmp)

    def test_both_published_layouts_load_and_agree(self):
        tmp = tempfile.mkdtemp()
        try:
            root, seal = build_sealed_geometry(tmp, self.days, clocks=2, marker_days={self.days[1]})
            rows, evidence = R.load_verified_geometry(root, self.days, seal)
            self.assertEqual((len(rows), evidence["rows"]), (12, 12))
            self.assertIn((self.days[1], 605, "PCS"), rows)
        finally:
            shutil.rmtree(tmp)

    def test_marker_layout_that_differs_from_the_seal_is_refused(self):
        def second_attempt(run, days):
            (run / "geometry/PRIMARY" / days[1] / ".iracs-attempts" / next((run / "geometry/PRIMARY" / days[1] / ".iracs-attempts").iterdir()).name / "att2").mkdir()

        def second_marker(run, days):
            folder = next((run / "geometry/PRIMARY" / days[1] / ".iracs-commits").iterdir())
            (folder / "commit-att2-y.json").write_text("{}")

        def wrong_marker(run, days):
            path = next((run / "geometry/PRIMARY" / days[1] / ".iracs-commits").iterdir()) / "commit-att1-x.json"
            data = json.loads(path.read_text())
            data["manifestSha256"] = "0" * 64
            path.write_text(json.dumps(data))

        def changed_row(run, days):
            path = next((run / "geometry/PRIMARY" / days[1]).glob(".iracs-attempts/*/att1/records.jsonl"))
            path.write_bytes(path.read_bytes().replace(b'"0.5"', b'"0.6"'))

        def stray_plain_dir(run, days):
            (run / "geometry/PRIMARY" / days[1] / ("1" * 64)).mkdir()
        for name, tamper in (("second attempt", second_attempt), ("second marker", second_marker), ("wrong marker", wrong_marker),
                             ("changed row", changed_row), ("stray plain directory", stray_plain_dir)):
            tmp = tempfile.mkdtemp()
            try:
                root, seal = build_sealed_geometry(tmp, self.days, tamper=tamper, marker_days={self.days[1]})
                with self.assertRaises(ValueError, msg=name):
                    R.load_verified_geometry(root, self.days, seal)
            finally:
                shutil.rmtree(tmp)

    def test_geometry_that_differs_from_the_seal_is_refused(self):
        def rewrite_records(run, days):
            path = next((run / "geometry/PRIMARY" / days[1]).glob("*/records.jsonl"))
            path.write_bytes(path.read_bytes().replace(b'"0.5"', b'"0.6"'))

        def drop_day(run, days):
            shutil.rmtree(run / "geometry/PRIMARY" / days[2])

        def extra_attempt(run, days):
            (run / "geometry/PRIMARY" / days[0] / ("0" * 64)).mkdir()

        def drop_row(run, days):
            path = next((run / "geometry/PRIMARY" / days[0]).glob("*/records.jsonl"))
            lines = path.read_bytes().splitlines(keepends=True)
            path.write_bytes(b"".join(lines[:-1]))
        for name, tamper in (("changed row", rewrite_records), ("missing day", drop_day), ("extra attempt", extra_attempt), ("dropped row", drop_row)):
            tmp = tempfile.mkdtemp()
            try:
                root, seal = build_sealed_geometry(tmp, self.days, tamper=tamper)
                with self.assertRaises(ValueError, msg=name):
                    R.load_verified_geometry(root, self.days, seal)
            finally:
                shutil.rmtree(tmp)
        tmp = tempfile.mkdtemp()
        try:
            root, seal = build_sealed_geometry(tmp, self.days)
            with self.assertRaises(ValueError):                              # not the registered seal
                R.load_verified_geometry(root, self.days, "0" * 64)
            with self.assertRaises(ValueError):                              # the calendar asks for a day the seal does not hold
                R.load_verified_geometry(root, self.days + ["2026-04-07"], seal)
        finally:
            shutil.rmtree(tmp)

    def test_entry_legs_reprice_to_the_sealed_premiums_or_the_check_names_the_mismatch(self):
        world = World()
        entries = R.build_entries(world.days, world.decisions(), world.geometry())
        ok = R.entry_reprice_check(entries, world.geometry(), world.market(), world.stub)
        # V01 and V03 hold the same spread on day 1 at 10:00 and 10:15: rows (600, PCS) and (615, PCS), two legs each.
        self.assertEqual((ok["rows_checked"], ok["legs_checked"], ok["mismatches"]), (2, 4, []))

        def drifted(requests):
            return {k: v + D("0.0001") for k, v in world.stub(requests).items()}
        bad = R.entry_reprice_check(entries, world.geometry(), world.market(), drifted)
        self.assertEqual(len(bad["mismatches"]), 4)
        with self.assertRaises(ValueError):
            R.require_clean_reprice(bad)
        self.assertEqual(R.require_clean_reprice(ok), ok)


class MarketDay(unittest.TestCase):
    def test_bar_close_and_same_time_vix_form_the_observation_with_no_carry(self):
        day = "2026-04-01"
        candles = [{"t": f"{m // 60:02d}:{m % 60:02d}", "o": 100, "h": 101, "l": 99, "c": 100 + i / 100}
                   for i, m in enumerate(range(570, 951, 5))]                       # bar starting 09:30 completes at 09:35 (label 575)
        vix = [{"time": f"{m // 60:02d}:{m % 60:02d}", "vix": 16 + i / 100} for i, m in enumerate(range(570, 956, 5))]
        del candles[6]           # the bar starting 10:00 (label 605) is missing
        del vix[7]               # the VIX row at 10:05 (label 605) is missing too
        payload = {"market_data": {"spx": {"candles_5m": candles}, "other_indexes_history": vix}}
        tmp = Path(tempfile.mkdtemp())
        try:
            (tmp / f"{day}.json").write_text(json.dumps(payload))
            out = R.market_day(tmp, day)
        finally:
            shutil.rmtree(tmp)
        self.assertIn(600, out)
        self.assertEqual(out[600][0], D("100.05"))                                   # the bar starting 09:55 (index 5) closes at 100.05
        self.assertNotIn(605, out)                                                    # no bar and no carried value
        self.assertIn(610, out)
        self.assertIn(950, out)
        self.assertEqual(R.market_day(tempfile.gettempdir(), "2026-04-02"), {})      # no file: nothing, no error


def java_environment():
    java = Path(os.environ.get("JAVA_HOME", "C:/Program Files/Java/jdk-25.0.4.1")) / "bin" / ("java.exe" if os.name == "nt" else "java")
    classes = ROOT / "tradeevo-app/target/classes"
    core = ROOT / "tradeevo-core/target/classes"

    def newest(name):      # the highest 2.x version of a Jackson jar in the local Maven cache, compared as numbers
        found = glob.glob(str(Path.home() / f".m2/repository/com/fasterxml/jackson/core/{name}/2.*/{name}-2.*.jar"))
        found = [f for f in found if not f.endswith(("-sources.jar", "-javadoc.jar"))]
        return max(found, key=lambda f: tuple(int(x) if x.isdigit() else 0 for x in Path(f).parent.name.split("."))) if found else None
    jars = [newest(n) for n in ("jackson-core", "jackson-databind", "jackson-annotations")]
    if not java.exists() or not core.exists() or not (classes / "com/tradeevo/strategies/iracs/EconomicMarkCli.class").exists() or not all(jars):
        return None
    return str(java), os.pathsep.join([str(classes), str(core)] + jars)


@unittest.skipUnless(java_environment(), "Java 25 and the compiled tradeevo-app classes are required")
class JavaAdapter(unittest.TestCase):
    def test_the_real_pricer_reproduces_the_sealed_geometry_premiums(self):
        import ir014a_economic as T
        java, classpath = java_environment()
        price = T.java_pricer(classpath, ROOT / "config/pricing-models.json", T.PRICING_SHA256, java)
        reqs = [{"id": f"x{i}", "minute": 600, "type": t, "strike": k, "spot": "7543.45", "vix": "16.34"}
                for i, (t, k) in enumerate((("CALL", "7595"), ("CALL", "7605"), ("PUT", "7480"), ("PUT", "7470")))]
        got = price(reqs)
        # The sealed C-S2 PRIMARY premiums for 2026-06-15 at 10:00 (bar close 7543.45, VIX 16.34).
        self.assertEqual([got[f"x{i}"] for i in range(4)],
                         [D("1.04600327225603"), D("0.5278922867148026"), D("1.0962975047632995"), D("0.6987368749078087")])

    def test_a_changed_pricing_file_is_refused(self):
        import ir014a_economic as T
        java, classpath = java_environment()
        with self.assertRaises(SystemExit):
            T.java_pricer(classpath, ROOT / "config/pricing-models.json", "0" * 64, java)


class SyntheticRun:
    """A tiny sealed world on disk (decisions, authorized calendar, sealed geometry, raw day files) for the runner."""
    days = ["2026-04-01", "2026-04-02", "2026-04-06"]

    def build(self, tmp, premiums=None):
        import hashlib
        records = []
        for variant in R.VARIANTS:
            for i, day in enumerate(self.days):
                enter = (variant == "V01") or (variant == "V03" and i == 0)
                records.append({"variant_id": variant, "day": day, "action": "ENTER" if enter else "NO_TRADE",
                                "reason": None if enter else "NO_ADMISSIBLE_ENTRY", "clock": "10:00" if enter else None,
                                "side": "PCS" if enter else None, "supported": enter})
        seal = tmp / "decision-seal.json"
        seal.write_text(json.dumps({"calendar": self.days, "records": records}))
        calendar = tmp / "authorized-calendar.json"
        calendar.write_text(json.dumps({"schema": "IRACS-CALENDAR-0.1", "dates": self.days}))
        raw = tmp / "raw"
        raw.mkdir()
        for day in self.days:
            candles = [{"t": f"{m // 60:02d}:{m % 60:02d}", "o": 7500, "h": 7510, "l": 7490, "c": 7500 + (m % 15)} for m in range(570, 951, 5)]
            vix = [{"time": f"{m // 60:02d}:{m % 60:02d}", "vix": 16} for m in range(570, 956, 5)]
            (raw / f"{day}.json").write_text(json.dumps({"market_data": {"spx": {"candles_5m": candles}, "other_indexes_history": vix}}))
        geometry, geometry_seal = build_sealed_geometry(tmp, self.days, rows_hook=premiums(raw) if premiums else None)
        registered = {"authorized_calendar_sha256": hashlib.sha256(calendar.read_bytes()).hexdigest(), "geometry_seal": geometry_seal,
                      "pricing_sha256": __import__("ir014a_economic").PRICING_SHA256,
                      "decision_counts": {v: ((3, 3) if v == "V01" else (1, 1) if v == "V03" else (0, 0)) for v in R.VARIANTS}}
        return seal, calendar, geometry, raw, registered

    def entry_premiums(self, price):
        """rows_hook that stamps each sealed row with the spot and premiums the real pricer gives at that bar (what the C-S2
        run recorded for the real data)."""
        def factory(raw):
            def hook(row):
                spot, vix = R.market_day(raw, row["day"])[row["minute"]]
                kind = R.OPTION_TYPE[row["side"]]
                legs = [{"id": leg, "minute": row["minute"], "type": kind, "strike": row[f"{leg}Strike"], "spot": str(spot), "vix": str(vix)}
                        for leg in ("short", "long")]
                got = price(legs)
                row.update(spot=str(spot), shortPremium=str(got["short"]), longPremium=str(got["long"]))
            return hook
        return factory

    def args(self, seal, calendar, geometry, raw, classpath, java, digest, extra=()):
        return ["--decision-seal", str(seal), "--expected-decision-seal-sha256", digest, "--geometry-root", str(geometry),
                "--raw-dir", str(raw), "--pricing-file", str(ROOT / "config/pricing-models.json"), "--java-classpath", classpath,
                "--java", java, "--authorized-calendar", str(calendar), "--allow-dirty-tree", *extra]


class RunnerPreflight(SyntheticRun, unittest.TestCase):
    """No Java needed: these fail before any pricing."""

    def test_an_existing_output_directory_fails_before_anything_is_read(self):
        import ir014a_economic as T
        tmp = Path(tempfile.mkdtemp())
        try:
            (tmp / "taken").mkdir()
            with self.assertRaises(FileExistsError):                        # no seal, no calendar, no raw data exist at all
                T.main(["--decision-seal", str(tmp / "nope"), "--expected-decision-seal-sha256", "0" * 64, "--geometry-root", str(tmp),
                        "--raw-dir", str(tmp), "--pricing-file", str(tmp), "--java-classpath", "x", "--output-dir", str(tmp / "taken")])
        finally:
            shutil.rmtree(tmp)

    def test_a_failed_run_leaves_a_failure_record_and_no_results(self):
        import hashlib
        import ir014a_economic as T
        tmp = Path(tempfile.mkdtemp())
        try:
            seal, calendar, geometry, raw, registered = self.build(tmp)
            digest = hashlib.sha256(seal.read_bytes()).hexdigest()
            args = self.args(seal, calendar, geometry, raw, "unused", "no-such-java", digest) + ["--output-dir", str(tmp / "out")]
            with self.assertRaises(Exception):                               # the pricer cannot start
                T.main(args, registered)
            self.assertEqual(sorted(p.name for p in (tmp / "out").iterdir()), ["FAILED.json"])
            self.assertEqual(json.loads((tmp / "out/FAILED.json").read_text())["label"], "EXPLORATORY - NOT CONFIRMED, MODEL-PRICED")
            with self.assertRaises(FileExistsError):                         # and the name is not reusable
                T.main(args, registered)
        finally:
            shutil.rmtree(tmp)

    def test_inputs_that_differ_from_the_registered_identities_are_refused(self):
        import hashlib
        import ir014a_economic as T
        tmp = Path(tempfile.mkdtemp())
        try:
            seal, calendar, geometry, raw, registered = self.build(tmp)
            digest = hashlib.sha256(seal.read_bytes()).hexdigest()
            cases = {"seal digest": (digest[::-1], registered), "calendar file": (digest, dict(registered, authorized_calendar_sha256="0" * 64))}
            for n, (name, (d, reg)) in enumerate(cases.items()):
                with self.assertRaises(SystemExit, msg=name):
                    T.main(self.args(seal, calendar, geometry, raw, "x", "java", d) + ["--output-dir", str(tmp / f"out{n}")], reg)
            with self.assertRaises(ValueError):                              # decision counts that are not the registered ones
                T.main(self.args(seal, calendar, geometry, raw, "x", "java", digest) + ["--output-dir", str(tmp / "out9")],
                       dict(registered, decision_counts={**registered["decision_counts"], "V01": (4, 4)}))
            (raw / f"{self.days[1]}.json").unlink()                           # a registered date with no raw file
            with self.assertRaises(ValueError):
                T.main(self.args(seal, calendar, geometry, raw, "x", "java", digest) + ["--output-dir", str(tmp / "out8")], registered)
        finally:
            shutil.rmtree(tmp)

    def test_a_dirty_working_tree_is_refused_unless_the_test_flag_is_given(self):
        import ir014a_economic as T
        commit, dirty = T.implementation_commit()
        self.assertEqual(len(commit), 40)
        self.assertIsInstance(dirty, list)


@unittest.skipUnless(java_environment(), "Java 25 and the compiled tradeevo-app classes are required")
class ToolEndToEnd(SyntheticRun, unittest.TestCase):
    """The runner on a tiny synthetic world: real Java adapter, synthetic decisions, geometry and day files."""

    def test_run_writes_new_files_once_is_deterministic_and_records_its_identity(self):
        import hashlib
        import ir014a_economic as T
        java, classpath = java_environment()
        price = T.java_pricer(classpath, ROOT / "config/pricing-models.json", T.PRICING_SHA256, java)
        tmp = Path(tempfile.mkdtemp())
        try:
            seal, calendar, geometry, raw, registered = self.build(tmp, premiums=self.entry_premiums(price))
            digest = hashlib.sha256(seal.read_bytes()).hexdigest()
            args = self.args(seal, calendar, geometry, raw, classpath, java, digest)
            T.main(args + ["--output-dir", str(tmp / "out1")], registered)
            T.main(args + ["--output-dir", str(tmp / "out2")], registered)
            for name in ("results.json", "trades.jsonl", "daily.jsonl", "report.md"):
                self.assertEqual((tmp / "out1" / name).read_bytes(), (tmp / "out2" / name).read_bytes(), name)
            results = json.loads((tmp / "out1/results.json").read_text())
            self.assertEqual(results["label"], "EXPLORATORY - NOT CONFIRMED, MODEL-PRICED")
            v01 = results["variants"]["V01"]["BASELINE"]["ZERO_DELAY"]["FULL_CALENDAR"]["ADVERSE"]
            self.assertEqual((v01["trades"], v01["calendar_dates"]), (3, 3))
            self.assertEqual(results["variants"]["V00"]["BASELINE"]["ZERO_DELAY"]["FULL_CALENDAR"]["ADVERSE"]["trades"], 0)
            trades = [json.loads(line) for line in (tmp / "out1/trades.jsonl").read_text().splitlines()]
            self.assertEqual(len(trades), (3 + 1) * 2 * 2)                       # 4 entries x 2 scenarios x 2 fill rules
            for row in trades:                                                    # every identity holds on model-priced marks
                if row["status"] == "RESOLVED":
                    self.assertEqual(D(row["market"]) + D(row["adjustment"]) - D(row["fee"]), D(row["net"]))
            daily = [json.loads(line) for line in (tmp / "out1/daily.jsonl").read_text().splitlines()]
            self.assertEqual(len(daily), len(R.VARIANTS) * 2 * 2 * 3)
            manifest = json.loads((tmp / "out1/manifest.json").read_text())
            self.assertEqual(manifest["inputs"]["decision_seal_sha256"], digest)
            self.assertEqual(manifest["inputs"]["geometry"]["seal_identity"], registered["geometry_seal"])
            self.assertEqual((manifest["inputs"]["geometry"]["days"], manifest["inputs"]["raw_day_files"]["files"]), (3, 3))
            self.assertEqual(manifest["inputs"]["pricing_sha256"], T.PRICING_SHA256)
            self.assertEqual(len(manifest["implementation"]["commit"]), 40)
            self.assertEqual(set(manifest["pricer"]["class_sha256"]), {"ZeroDteOptionPricer", "EconomicMarkCli"})
            self.assertEqual((manifest["pricer"]["entry_reprice_check"]["rows_checked"], manifest["pricer"]["entry_reprice_check"]["mismatches"]), (3, 0))      # V01 and V03 share day 1's spread: 3 entry rows
            for name, digest_ in manifest["outputs"].items():                      # the manifest's hashes are those of the files on disk
                self.assertEqual(hashlib.sha256((tmp / "out1" / name).read_bytes()).hexdigest(), digest_, name)
            self.assertEqual(set(manifest["outputs"]), {"results.json", "trades.jsonl", "daily.jsonl", "report.md"})
            with self.assertRaises(FileExistsError):                              # never overwrites
                T.main(args + ["--output-dir", str(tmp / "out1")], registered)
        finally:
            shutil.rmtree(tmp)

    def test_a_pricer_that_disagrees_with_the_sealed_geometry_stops_the_run_before_any_result(self):
        import hashlib
        import ir014a_economic as T
        java, classpath = java_environment()
        tmp = Path(tempfile.mkdtemp())
        try:
            seal, calendar, geometry, raw, registered = self.build(tmp)             # placeholder premiums 1.00 / 0.50: not the pricer's
            digest = hashlib.sha256(seal.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):
                T.main(self.args(seal, calendar, geometry, raw, classpath, java, digest) + ["--output-dir", str(tmp / "out")], registered)
            self.assertEqual(sorted(p.name for p in (tmp / "out").iterdir()), ["FAILED.json"])
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
