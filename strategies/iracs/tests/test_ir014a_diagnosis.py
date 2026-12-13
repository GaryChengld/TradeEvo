"""IR014-A RUN-001 diagnosis tests: synthetic fixtures and hand-calculated cases only. No real data is read.

Every expected number is worked out by hand in a comment. Money is exact Decimal arithmetic.
"""
from decimal import Decimal as D
import hashlib
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "strategies/iracs/tools"))
import ir014a_diagnosis as G  # noqa: E402


def trade(**kw):
    row = {"variant": "V03", "scenario": "BASELINE", "fill": "ZERO_DELAY", "day": "2026-07-01", "entry": "10:00", "side": "PCS",
           "status": "RESOLVED", "reason": "TARGET", "net": "30", "market": "32", "adjustment": "0", "fee": "2", "credit": "0.5", "raw_credit": "0.5",
           "fill_time": "10:15", "fill_debit": "0.1", "gaps_before_exit": 0, "stop_class": None, "stop_at_unchanged_value": False,
           "target_impossible": False, "short_strike": "7000", "long_strike": "6990"}
    row.update(kw)
    return row


def day_row(status="NO_TRADE", entry=None, side=None, net="0", cum="0", reason="X", high=None):
    return {"status": status, "entry": entry, "side": side, "net_low": net, "net_high": high if high is not None else net,
            "cum_low": cum, "cum_high": cum, "reason": reason}


class Category(unittest.TestCase):
    def test_all_six_categories(self):
        none, t1, t2 = day_row(), day_row("RESOLVED", "10:00", "PCS"), day_row("RESOLVED", "10:05", "PCS")
        t3 = day_row("RESOLVED", "10:00", "CCS")
        self.assertEqual(G.category(none, none), "NEITHER_TRADES")
        self.assertEqual(G.category(t1, none), "ONLY_A_TRADES")
        self.assertEqual(G.category(none, t1), "ONLY_B_TRADES")
        self.assertEqual(G.category(t1, t1), "SAME_TRADE")
        self.assertEqual(G.category(t1, t2), "SAME_SIDE_DIFFERENT_CLOCK")
        self.assertEqual(G.category(t1, t3), "DIFFERENT_SIDE")

    def test_unresolved_counts_as_a_trade(self):
        self.assertEqual(G.category(day_row("UNRESOLVED", "10:00", "PCS"), day_row()), "ONLY_A_TRADES")

    def test_minutes_and_clock_buckets(self):
        self.assertEqual(G._minutes("10:15"), 615)
        pick = lambda c: G.clock_bucket(None, {"entry": c})[0]
        # 10:14 -> a, 10:15 -> b, 10:29 -> b, 10:30 -> c, 10:59 -> c, 11:00 -> d
        self.assertEqual([pick(c) for c in ("10:14", "10:15", "10:29", "10:30", "10:59", "11:00")], list("abbccd"))

    def test_wait_buckets(self):
        self.assertEqual([G.wait_bucket({"conflict_waits": n}, None) for n in (0, 1, 2, 5)],
                         ["no conflict wait", "one conflict wait", "two or more conflict waits", "two or more conflict waits"])


def pair_row(day, cat, diff, ma="0", mb="0"):
    return {"day": day, "category": cat, "diff": D(diff), "net_a": D(ma), "net_b": D(mb), "d_market": D(diff), "d_adjustment": D(0), "d_fee": D(0)}


class PairSummary(unittest.TestCase):
    def test_concentration_arithmetic(self):
        # differences 100, 50, 30, -20, 0: total 160; positives 100/50/30; negative -20.
        table = [pair_row("2026-07-01", "DIFFERENT_SIDE", "100"), pair_row("2026-07-02", "DIFFERENT_SIDE", "50"), pair_row("2026-08-01", "ONLY_A_TRADES", "30"),
                 pair_row("2026-08-02", "ONLY_B_TRADES", "-20"), pair_row("2026-08-03", "SAME_TRADE", "0")]
        s = G.summarize_pair(table)
        c = s["concentration"]
        self.assertEqual(s["total_diff"], 160.0)
        self.assertEqual((c["dates_with_nonzero_difference"], c["dates_a_better"], c["dates_b_better"]), (4, 3, 1))
        self.assertEqual((c["sum_of_positive_dates"], c["sum_of_negative_dates"]), (180.0, -20.0))
        self.assertEqual((c["top1_positive_dates_sum"], c["total_without_top1_positive_dates"]), (100.0, 60.0))
        self.assertEqual((c["top3_positive_dates_sum"], c["total_without_top3_positive_dates"]), (180.0, -20.0))
        self.assertEqual(c["total_without_top5_positive_dates"], -20.0)               # only three positives exist
        self.assertEqual(c["worst1_negative_dates_sum"], -20.0)
        self.assertEqual(c["share_of_total_from_top3_positive_dates_pct"], 112.5)       # 180 / 160
        self.assertEqual(c["median_nonzero_diff"], 40.0)                                # (30 + 50) / 2 over -20, 30, 50, 100
        self.assertEqual(s["by_month"], {"2026-07": {"dates": 2, "sum_diff": 150.0}, "2026-08": {"dates": 3, "sum_diff": 10.0}})
        self.assertEqual(s["categories"]["DIFFERENT_SIDE"]["sum_diff"], 150.0)
        self.assertEqual(s["categories"]["NEITHER_TRADES"]["dates"], 0)

    def test_total_without_top_by_absolute_value(self):
        table = [pair_row("2026-07-01", "DIFFERENT_SIDE", "-90"), pair_row("2026-07-02", "DIFFERENT_SIDE", "40")]
        c = G.summarize_pair(table)["concentration"]
        self.assertEqual(c["total_without_top1_by_absolute_value"], 40.0)              # -50 minus (-90)

    def test_category_sums_partition_the_total(self):
        table = [pair_row("2026-07-01", "DIFFERENT_SIDE", "7.5"), pair_row("2026-07-02", "SAME_SIDE_DIFFERENT_CLOCK", "-2.25"), pair_row("2026-07-03", "SAME_TRADE", "0")]
        s = G.summarize_pair(table)
        self.assertAlmostEqual(sum(v["sum_diff"] for v in s["categories"].values()), s["total_diff"])

    def test_pair_table_refuses_unresolved_dates(self):
        daily = {("V06", "BASELINE", "ZERO_DELAY"): {"d": day_row("UNRESOLVED", "10:00", "PCS", net="-900", high="10")},
                 ("V03", "BASELINE", "ZERO_DELAY"): {"d": day_row()}}
        trades = {("V06", "BASELINE", "ZERO_DELAY"): {}, ("V03", "BASELINE", "ZERO_DELAY"): {}}
        with self.assertRaises(SystemExit):
            G.pair_table("V06", "V03", "BASELINE", "ZERO_DELAY", daily, trades, {}, ["d"])

    def test_pair_table_splits_market_adjustment_and_fee(self):
        # A: market 32, adjustment -2, fee 2 -> net 28.  B: no trade.  Differences must equal the parts.
        ta = trade(net="28", market="32", adjustment="-2", fee="2")
        daily = {("A", "BASELINE", "ZERO_DELAY"): {"d": day_row("RESOLVED", "10:00", "PCS", net="28")}, ("B", "BASELINE", "ZERO_DELAY"): {"d": day_row()}}
        trades = {("A", "BASELINE", "ZERO_DELAY"): {"d": ta}, ("B", "BASELINE", "ZERO_DELAY"): {}}
        decisions = {("A", "d"): {"conflict_waits": 1}, ("B", "d"): {"conflict_waits": 0}}
        row = G.pair_table("A", "B", "BASELINE", "ZERO_DELAY", daily, trades, decisions, ["d"])[0]
        self.assertEqual((row["diff"], row["d_market"], row["d_adjustment"], row["d_fee"]), (D(28), D(32), D(-2), D(-2)))
        self.assertEqual(row["d_market"] + row["d_adjustment"] + row["d_fee"], row["diff"])
        self.assertEqual((row["waits_a"], row["waits_b"]), (1, 0))


class TradeChanges(unittest.TestCase):
    def test_attributes_by_category(self):
        a = trade(entry="10:05", side="PCS", raw_credit="0.4", net="20", reason="TARGET", short_strike="7000")
        b = trade(entry="10:15", side="PCS", raw_credit="0.6", net="-50", reason="STOP", short_strike="6990")
        row = {"category": "SAME_SIDE_DIFFERENT_CLOCK", "a": {"entry": "10:05"}, "b": {"entry": "10:15"}, "trade_a": a, "trade_b": b, "net_a": D(20), "net_b": D(-50)}
        out = G.trade_attributes([row])["SAME_SIDE_DIFFERENT_CLOCK"]
        self.assertEqual((out["dates"], out["mean_raw_credit_a"], out["mean_raw_credit_b"]), (1, 0.4, 0.6))
        self.assertEqual((out["mean_clock_shift_minutes_a_minus_b"], out["a_enters_earlier_dates"], out["a_enters_later_dates"]), (-10.0, 1, 0))
        self.assertEqual(out["mean_short_strike_shift_a_minus_b"], 10.0)
        self.assertEqual(out["exit_reason_b_to_a"], {"STOP -> TARGET": 1})
        self.assertEqual(out["outcome_b_to_a"], {"B loss -> A win": 1})

    def test_strike_shift_is_not_reported_across_sides(self):
        a = trade(side="PCS", short_strike="7000")
        b = trade(side="CCS", short_strike="7100")
        row = {"category": "DIFFERENT_SIDE", "a": {"entry": "10:00"}, "b": {"entry": "10:00"}, "trade_a": a, "trade_b": b, "net_a": D(1), "net_b": D(1)}
        self.assertIsNone(G.trade_attributes([row])["DIFFERENT_SIDE"]["mean_short_strike_shift_a_minus_b"])

    def test_gate_view_reads_the_sealed_trace(self):
        trace = [{"clock": "10:00", "side": "PCS", "admissible": False, "reason": "EVOLUTION_NOT_MET", "recovery": None},
                 {"clock": "10:30", "side": "CCS", "admissible": True, "reason": None, "recovery": "X"}]
        decisions = {("A", "d1"): {"trace": trace}, ("A", "d2"): {"trace": trace}, ("A", "d3"): {"trace": trace}}
        mk = lambda day, cat, tb, diff: {"day": day, "category": cat, "diff": D(diff), "trade_b": tb, "a": {"entry": "10:30", "side": "CCS"}}
        table = [mk("d1", "DIFFERENT_SIDE", trade(entry="10:00", side="PCS"), "5"), mk("d2", "ONLY_B_TRADES", trade(entry="11:00", side="PCS"), "-3"),
                 mk("d3", "ONLY_A_TRADES", None, "9")]
        out = G.gate_view(table, decisions, "A")
        self.assertEqual(out["DIFFERENT_SIDE; B's entry vetoed: EVOLUTION_NOT_MET"], {"dates": 1, "sum_diff": 5.0})
        self.assertEqual(out["ONLY_B_TRADES; B's entry not in A's trace"], {"dates": 1, "sum_diff": -3.0})
        self.assertEqual(out["ONLY_A_TRADES; A entry recovery=X"], {"dates": 1, "sum_diff": 9.0})

    def test_clock_state_view_separates_conflict_from_gate(self):
        both = [{"clock": "10:10", "side": "PCS", "admissible": True}, {"clock": "10:10", "side": "CCS", "admissible": True}]
        one = [{"clock": "10:10", "side": "PCS", "admissible": True}, {"clock": "10:10", "side": "CCS", "admissible": False}]
        decisions = {("A", "d1"): {"trace": one}, ("B", "d1"): {"trace": both},        # A's gate removed CCS, B saw a conflict
                     ("A", "d2"): {"trace": one}, ("B", "d2"): {"trace": []},          # B never reached the clock
                     ("A", "d3"): {"trace": one}, ("B", "d3"): {"trace": both}}
        mk = lambda day, cat, diff: {"day": day, "category": cat, "diff": D(diff), "a": {"entry": "10:10"}}
        table = [mk("d1", "DIFFERENT_SIDE", "40"), mk("d2", "ONLY_A_TRADES", "-5"), mk("d3", "DIFFERENT_SIDE", "10"), mk("d4", "SAME_TRADE", "0")]
        out = G.clock_state_view(table, decisions, "A", "B")
        self.assertEqual(out["DIFFERENT_SIDE; at A's entry clock: A admits PCS, B admits CCS+PCS"], {"dates": 2, "sum_diff": 50.0})
        self.assertEqual(out["ONLY_A_TRADES; at A's entry clock: A admits PCS, B admits clock not reached"], {"dates": 1, "sum_diff": -5.0})
        self.assertEqual(len(out), 2)                                                  # same-trade dates are not listed

    def test_sign_test_exact(self):
        self.assertEqual(G.sign_test_p(7, 1), 0.0703)                    # 2 x (8 + 1) / 256
        self.assertEqual(G.sign_test_p(4, 4), 1.0)                       # symmetric split is capped at 1
        self.assertEqual(G.sign_test_p(5, 0), 0.0625)                    # 2 x 1 / 32
        self.assertEqual(G.sign_test_p(0, 3), 0.25)                      # 2 x 1 / 8
        self.assertIsNone(G.sign_test_p(0, 0))

    def test_no_side_admissible_is_distinct_from_clock_not_reached(self):
        trace = [{"clock": "10:10", "side": "PCS", "admissible": False}, {"clock": "10:10", "side": "CCS", "admissible": False}]
        self.assertEqual(G.admissible_sides({"trace": trace}, "10:10"), "no side")
        self.assertEqual(G.admissible_sides({"trace": trace}, "10:15"), "clock not reached")

    def test_conflict_view(self):
        rows = [dict(pair_row("d1", "DIFFERENT_SIDE", "10"), waits_b=1), dict(pair_row("d2", "DIFFERENT_SIDE", "-4"), waits_b=0)]
        out = G.conflict_view(rows)
        self.assertEqual(out["B had conflict wait / DIFFERENT_SIDE"]["sum_diff"], 10.0)
        self.assertEqual(out["B no conflict wait / DIFFERENT_SIDE"]["sum_diff"], -4.0)


class Credit(unittest.TestCase):
    def test_bucket_boundaries(self):
        c13_120, c13_48 = D(13) / D(120), D(13) / D(48)
        rows = [trade(raw_credit=str(x)) for x in (D("0.1"), c13_120, D("0.27"), c13_48, D("0.375"), D("0.3750001"), D("0.4999"), D("0.5"), D("0.69"))]
        got = {k[0]: [D(r["raw_credit"]) for r in v] for k, v in ((label, g) for label, g in G.bucketize(rows).items())}
        self.assertEqual(got["1"], [D("0.1")])                                    # below 13/120
        self.assertEqual(got["2"], [c13_120, D("0.27")])                          # 13/120 belongs to the upper bucket
        self.assertEqual(got["3"], [c13_48, D("0.375")])                          # both 13/48 and 0.375 are inside bucket 3
        self.assertEqual(got["4"], [D("0.3750001"), D("0.4999")])
        self.assertEqual(got["5"], [D("0.5"), D("0.69")])
        self.assertEqual(sum(len(v) for v in got.values()), len(rows))            # a partition

    def test_credit_above_every_bucket_is_refused_not_dropped(self):
        with self.assertRaises(SystemExit):
            G.bucketize([trade(raw_credit="150")])

    def test_credit_block_classes_and_friction(self):
        # three resolved trades: STOP mechanical (net -60), STOP market (-40), TARGET (30); one unresolved. adjustments -10, -5, -3; fees 4 each.
        rows = [trade(reason="STOP", net="-60", market="-46", adjustment="-10", fee="4", stop_class="MECHANICAL_UNCHANGED_VALUE", stop_at_unchanged_value=True),
                trade(reason="STOP", net="-40", market="-31", adjustment="-5", fee="4", stop_class="MARKET"),
                trade(reason="TARGET", net="30", market="37", adjustment="-3", fee="4"),
                trade(status="UNRESOLVED", reason="DEADLINE_MARK_UNAVAILABLE", net=None, market="0", adjustment="0", fee="4")]
        b = G.credit_block(rows)
        self.assertEqual((b["trades"], b["resolved"], b["unresolved"], b["stops"], b["targets"]), (4, 3, 1, 2, 1))
        self.assertEqual((b["stops_mechanical"], b["stops_market"], b["stops_adjustment_assisted"]), (1, 1, 0))
        self.assertEqual(b["stop_met_at_unchanged_value_at_entry"], 1)
        self.assertEqual((b["total_net"], b["market"], b["adjustments"], b["fees"]), (-70.0, -40.0, -18.0, -12.0))
        self.assertEqual(b["total_net"], b["market"] + b["adjustments"] + b["fees"])                 # net identity
        self.assertEqual(b["friction_per_trade"], 10.0)                              # (18 + 12) / 3
        self.assertEqual(b["friction_pct_of_mean_credit_dollars"], 20.0)             # 10 / (100 x 0.5)
        self.assertEqual(b["win_rate_pct"], 33.3)

    def test_empty_bucket_is_reported_as_none_not_zero_rate(self):
        b = G.credit_block([])
        self.assertEqual((b["trades"], b["stop_pct"], b["mean_net"], b["mean_raw_credit"], b["friction_per_trade"]), (0, None, None, None, None))

    def test_spearman(self):
        self.assertEqual(G.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertEqual(G.spearman([1, 2, 3, 4], [40, 30, 20, 10]), -1.0)
        self.assertIsNone(G.spearman([1, 2, 3], [5, 5, 5]))                          # constant series has no rank correlation
        self.assertIsNone(G.spearman([1, 2], [1, 2]))                                # fewer than three points
        self.assertEqual(G.rank([5, 5, 7]), [1.5, 1.5, 3.0])                         # ties share the average rank


class Gaps(unittest.TestCase):
    def test_gap_block_marks_and_rates(self):
        # 10:00 -> 10:15 is three scheduled 5-minute marks; one is a gap, so two were observed; one STOP exit -> 50% per observed mark.
        b = G.gap_block([trade(reason="STOP", net="-50", gaps_before_exit=1)])
        self.assertEqual((b["scheduled_marks_to_exit"], b["gaps_before_exit"], b["gap_rate_per_scheduled_mark_pct"], b["stop_exits_per_observed_mark_pct"]), (3, 1, 33.3, 50.0))
        self.assertEqual(G.expected_hidden_stops([trade(reason="STOP", net="-50", gaps_before_exit=1)])["expected_hidden_stops_if_gaps_were_ordinary_marks"], 0.5)

    def test_stress_hidden_stops_hand_arithmetic(self):
        # exposed TARGET: net 30, credit 0.5, fee 2 -> replaced by -100 x 0.5 - 2 = -52, damage 82.
        # a gap-free TARGET (net 10) and an exposed STOP (net -60) are untouched. total 30 + 10 - 60 = -20 -> -20 - 82 = -102.
        rows = [trade(net="30", gaps_before_exit=2), trade(net="10", gaps_before_exit=0), trade(reason="STOP", net="-60", gaps_before_exit=1)]
        s = G.stress_hidden_stops(rows)
        self.assertEqual((s["exposed_target_or_deadline_trades"], s["mean_damage_per_replacement"]), (1, 82.0))
        self.assertEqual((s["total_as_reported"], s["total_if_all_replaced_by_minimum_stop_loss"]), (-20.0, -102.0))
        self.assertIsNone(s["replacements_needed_to_erase_total"])                      # total is not positive

    def test_stress_replacements_needed_when_total_positive(self):
        rows = [trade(net="30", gaps_before_exit=1), trade(net="64", gaps_before_exit=0)]      # total 94, damage 82 -> 94 / 82 = 1.1
        self.assertEqual(G.stress_hidden_stops(rows)["replacements_needed_to_erase_total"], 1.1)

    def test_fill_depth_is_debit_over_credit(self):
        rows = [trade(fill_debit="0.1", credit="0.5"), trade(reason="STOP", net="-50", fill_debit="1.2", credit="0.5")]
        d = G.fill_depth(rows)
        self.assertEqual(d["target_debit_over_credit"]["median"], 0.2)
        self.assertEqual(d["stop_debit_over_credit"]["median"], 2.4)
        self.assertEqual(d["target_fills_at_or_below_0.15_of_credit"], 0)               # 0.2 > 0.15

    def test_holding_time_strata_boundaries(self):
        # holding 30 min -> "<= 30"; 31 -> "31-60".  Only gap-free here.
        tr = {("V01", s, "ZERO_DELAY"): {} for s in G.SCENARIOS}
        for v in G.VARIANTS:
            for s in G.SCENARIOS:
                tr[(v, s, "ZERO_DELAY")] = {}
        tr[("V01", "BASELINE", "ZERO_DELAY")] = {"a": trade(day="a", fill_time="10:30"), "b": trade(day="b", fill_time="10:31", gaps_before_exit=1)}
        out = G.gap_by_holding(tr)["BASELINE"]["V01"]
        self.assertEqual(out["<= 30 min"]["gap_free"]["n"], 1)
        self.assertEqual(out["31-60 min"]["gap_exposed"]["n"], 1)
        self.assertEqual(out["<= 30 min"]["gap_exposed"]["n"], 0)


class Concentration(unittest.TestCase):
    def test_hand_arithmetic(self):
        # nets 50, 30, -20, -60: wins 50/30, losses -60/-20; total 0; GP 80; GL -80; average win 40, average loss -40; payoff 1.0; break-even 50%.
        rows = [trade(day=f"2026-07-0{i}", net=n) for i, n in enumerate(("50", "30", "-20", "-60"), 1)]
        rows[2]["reason"] = rows[3]["reason"] = "STOP"
        cal = [f"2026-07-0{i}" for i in range(1, 5)]
        daily = {d: {"cum_low": c, "cum_high": c} for d, c in zip(cal, ("50", "80", "60", "0"))}
        c = G.concentration(rows, daily, cal)
        self.assertEqual((c["total_net"], c["gross_profit"], c["gross_loss"]), (0.0, 80.0, -80.0))
        self.assertEqual((c["average_win"], c["average_loss"], c["payoff_ratio"], c["break_even_win_rate_at_this_payoff_pct"]), (40.0, -40.0, 1.0, 50.0))
        self.assertEqual((c["total_without_top1_winners"], c["total_without_top3_winners"]), (-50.0, -80.0))   # only two winners exist
        self.assertEqual((c["total_without_worst1_losers"], c["total_without_worst5_losers"]), (60.0, 80.0))
        self.assertEqual((c["top5_winners_share_of_gross_profit_pct"], c["worst5_losers_share_of_gross_loss_pct"]), (100.0, 100.0))
        self.assertEqual(c["by_exit"], {"STOP": {"trades": 2, "total_net": -80.0}, "TARGET": {"trades": 2, "total_net": 80.0}})
        self.assertEqual(c["win_rate_minus_break_even_pp"], 0.0)
        self.assertEqual(c["win_rate_standard_error_pct"], 25.0)                      # sqrt(0.5 x 0.5 / 4)
        self.assertEqual(c["drawdown_adverse_series"]["max_drawdown"], 80.0)           # peak 80 -> 0
        self.assertEqual([x["net"] for x in c["largest_winners"]][:2], [50.0, 30.0])

    def test_unresolved_trades_are_excluded_from_resolved_statistics(self):
        rows = [trade(net="10"), trade(status="UNRESOLVED", net=None, reason="DEADLINE_MARK_UNAVAILABLE")]
        c = G.concentration(rows, {"d": {"cum_low": "10", "cum_high": "10"}}, ["d"])
        self.assertEqual(c["trades"], 1)

    def test_drawdown_peak_and_equality(self):
        cal = ["d1", "d2", "d3", "d4", "d5"]
        mk = lambda path: {d: {"cum_low": str(c), "cum_high": str(c)} for d, c in zip(cal, path)}
        # 10, 5, 0, 12, 3: the first drawdown (peak 10 -> 0) is 10, the second (12 -> 3) is 9; the largest is 10 from d1 to d3.
        d = G.drawdown_detail(mk([10, 5, 0, 12, 3]), cal)
        self.assertEqual((d["max_drawdown"], d["peak_date"], d["trough_date"], d["peak_value"]), (10.0, "d1", "d3", 10.0))
        self.assertEqual((d["highest_cumulative"], d["lowest_cumulative"], d["final_cumulative"]), (12.0, 0.0, 3.0))
        # a recovery to exactly the old peak ends the drawdown and moves the peak (E1 convention)
        d = G.drawdown_detail(mk([10, 4, 10, 8, 7]), cal)
        self.assertEqual((d["max_drawdown"], d["peak_date"], d["trough_date"]), (6.0, "d1", "d2"))
        # 10, 4, 10, 2, 9: recovery to 10 on d3 re-sets the peak, so the 8-point fall is measured from d3, not d1
        d = G.drawdown_detail(mk([10, 4, 10, 2, 9]), cal)
        self.assertEqual((d["max_drawdown"], d["peak_date"], d["trough_date"]), (8.0, "d3", "d4"))
        # all losses from the zero start: peak is the zero start (no date)
        d = G.drawdown_detail(mk([-5, -9, -9, -2, -7]), cal)
        self.assertEqual((d["max_drawdown"], d["peak_date"], d["peak_value"]), (9.0, None, 0.0))

    def test_adverse_and_favourable_series_can_differ(self):
        d = {"a": {"cum_low": "-100", "cum_high": "5"}, "b": {"cum_low": "-100", "cum_high": "5"}}
        self.assertEqual(G.drawdown_detail(d, ["a", "b"], "cum_low")["max_drawdown"], 100.0)
        self.assertEqual(G.drawdown_detail(d, ["a", "b"], "cum_high")["max_drawdown"], 0.0)


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj))


def sha_of(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Fixture:
    """A miniature RUN-001: three dates, all six variants, only ZERO_DELAY, both scenarios."""
    DAYS = ["2026-07-01", "2026-07-02", "2026-07-03"]

    def __init__(self, root):
        self.root = Path(root)
        self.run = self.root / "run"
        self.run.mkdir()
        trades, daily, records = [], [], []
        for v in G.VARIANTS:
            for sc in G.SCENARIOS:
                cum = D(0)
                for day in self.DAYS:
                    entry = None
                    if day == "2026-07-01":
                        entry = ("10:00", "PCS", "10")                    # every variant trades the same
                    elif day == "2026-07-02" and v == "V06":
                        entry = ("10:30", "CCS", "20")                    # only V06 trades
                    if entry:
                        t = trade(variant=v, scenario=sc, day=day, entry=entry[0], side=entry[1], net=entry[2], market=entry[2], fee="0")
                        trades.append(t)
                        cum += D(entry[2])
                    daily.append({"variant": v, "scenario": sc, "fill": "ZERO_DELAY", "day": day, "status": "RESOLVED" if entry else "NO_TRADE",
                                  "entry": entry[0] if entry else None, "side": entry[1] if entry else None, "net_low": entry[2] if entry else "0",
                                  "net_high": entry[2] if entry else "0", "cum_low": str(cum), "cum_high": str(cum), "reason": "R", "supported": True})
        for v in G.VARIANTS:
            for day in self.DAYS:
                records.append({"variant_id": v, "day": day, "supported": True, "conflict_waits": 0, "trace": []})
        with open(self.run / "trades.jsonl", "w") as f:
            f.write("\n".join(json.dumps(t) for t in trades) + "\n")
        with open(self.run / "daily.jsonl", "w") as f:
            f.write("\n".join(json.dumps(d) for d in daily) + "\n")
        write_json(self.run / "results.json", {"x": 1})
        self.seal = self.root / "decision-seal.json"
        write_json(self.seal, {"records": records})
        self.seal_sha = sha_of(self.seal)
        write_json(self.run / "manifest.json", {"outputs": {n: sha_of(self.run / n) for n in ("trades.jsonl", "daily.jsonl", "results.json")},
                                                "inputs": {"decision_seal_sha256": self.seal_sha}})
        self.manifest_sha = sha_of(self.run / "manifest.json")

    def args(self, out):
        return ["--run-dir", str(self.run), "--decision-seal", str(self.seal), "--expected-manifest-sha256", self.manifest_sha,
                "--expected-decision-seal-sha256", self.seal_sha, "--output-dir", str(out)]

    def snapshot(self):
        return {p.name: sha_of(p) for p in sorted(self.run.iterdir())}


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.fx = Fixture(self.tmp.name)

    def invoke(self, out):
        with redirect_stdout(io.StringIO()):
            G.main(self.fx.args(out))

    def test_run_produces_hand_computed_pair_results_and_leaves_inputs_untouched(self):
        before = self.fx.snapshot()
        out = Path(self.tmp.name) / "diag"
        self.invoke(out)
        self.assertEqual(self.fx.snapshot(), before)                                   # RUN-001 files byte-identical
        d = json.loads((out / "diagnosis.json").read_text())
        self.assertEqual(d["label"], "EXPLORATORY - NOT CONFIRMED, MODEL-PRICED")
        p = d["pairs"]["V06_vs_V03"]["BASELINE"]
        # day 1 identical (0), day 2 only V06 trades +20, day 3 nobody.
        self.assertEqual((p["total_diff"], p["categories"]["SAME_TRADE"]["dates"], p["categories"]["ONLY_A_TRADES"]["sum_diff"],
                          p["categories"]["NEITHER_TRADES"]["dates"], p["common_support_dates"]), (20.0, 1, 20.0, 1, 3))
        self.assertEqual(d["pairs"]["V21_vs_V03"]["BASELINE"]["total_diff"], 0.0)
        self.assertEqual(d["concentration"]["BASELINE"]["V06"]["total_net"], 30.0)
        self.assertEqual(d["concentration"]["BASELINE"]["V03"]["total_net"], 10.0)
        detail = json.loads((out / "pair-dates.json").read_text())
        self.assertEqual([r["diff"] for r in detail["V06_vs_V03|BASELINE"]], [0.0, 20.0, 0.0])
        manifest = json.loads((out / "manifest.json").read_text())
        for name, digest in manifest["outputs"].items():
            self.assertEqual(sha_of(out / name), digest)
        self.assertEqual(manifest["inputs"]["run001_manifest_sha256"], self.fx.manifest_sha)

    def test_run_is_deterministic(self):
        a, b = Path(self.tmp.name) / "a", Path(self.tmp.name) / "b"
        self.invoke(a)
        self.invoke(b)
        for name in ("diagnosis.json", "pair-dates.json"):
            self.assertEqual(sha_of(a / name), sha_of(b / name))

    def test_existing_output_directory_is_refused(self):
        out = Path(self.tmp.name) / "diag"
        out.mkdir()
        with self.assertRaises(FileExistsError):
            self.invoke(out)

    def test_wrong_manifest_hash_is_refused(self):
        self.fx.manifest_sha = "0" * 64
        with self.assertRaises(SystemExit):
            self.invoke(Path(self.tmp.name) / "diag")

    def test_tampered_artifact_is_refused(self):
        with open(self.fx.run / "trades.jsonl", "a") as f:
            f.write("\n")
        # manifest itself is untouched, so only the artifact hash can catch it
        with self.assertRaises(SystemExit) as ctx:
            self.invoke(Path(self.tmp.name) / "diag")
        self.assertIn("trades.jsonl", str(ctx.exception))

    def test_wrong_decision_seal_is_refused(self):
        self.fx.seal_sha = "f" * 64
        with self.assertRaises(SystemExit):
            self.invoke(Path(self.tmp.name) / "diag")


if __name__ == "__main__":
    unittest.main()
