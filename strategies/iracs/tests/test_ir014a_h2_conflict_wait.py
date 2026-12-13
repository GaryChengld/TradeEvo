"""H2 conflict-wait study tests: synthetic fixtures and hand-calculated cases only. No real data is read.

Every expected number is worked out by hand in a comment.
"""
from decimal import Decimal as D
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))
sys.path.insert(0, str(ROOT / "strategies/iracs/tools"))
from iracs import conflict_wait as W  # noqa: E402
from iracs import economic as E  # noqa: E402
from iracs import economic_run as R  # noqa: E402
import ir014a_h2_conflict_wait as T  # noqa: E402


def res(net, reason="TARGET", gaps=0, market=None, adjustment="0", fee="2", status="RESOLVED"):
    n = D(net)
    return E.TradeResult(status, reason, credit=D("0.5"), net=n, net_low=n, net_high=n, market=D(market if market is not None else net) + 0,
                         adjustment=D(adjustment), fee=D(fee), gaps_before_exit=gaps)


def unresolved(low, high):
    return E.TradeResult("UNRESOLVED", "DEADLINE_MARK_UNAVAILABLE", credit=D("0.5"), net_low=D(low), net_high=D(high), fee=D(2))


def record(day, supported=True, action="NO_TRADE", clock=None, side=None, waits=0, trace=(), reason=None):
    return {"day": day, "supported": supported, "action": action, "clock": clock, "side": side, "conflict_waits": waits,
            "trace": [{"clock": c, "side": s, "admissible": a} for c, s, a in trace], "reason": reason}


BOTH = lambda clock: [(clock, "PCS", True), (clock, "CCS", True)]


class Selection(unittest.TestCase):
    def test_first_clock_with_both_sides_admissible(self):
        trace = [("10:00", "PCS", True), ("10:00", "CCS", False), ("10:05", "PCS", True), ("10:05", "CCS", True), ("10:10", "PCS", True), ("10:10", "CCS", True)]
        self.assertEqual(W.first_conflict_clock(record("d", trace=trace)), "10:05")

    def test_order_of_the_trace_does_not_matter_and_clocks_compare_as_times(self):
        trace = [("11:00", "PCS", True), ("11:00", "CCS", True), ("09:55", "PCS", True), ("09:55", "CCS", True)]
        self.assertEqual(W.first_conflict_clock(record("d", trace=trace)), "09:55")

    def test_no_conflict_when_only_one_side_is_ever_admissible_or_the_date_is_unsupported(self):
        self.assertIsNone(W.first_conflict_clock(record("d", trace=[("10:00", "PCS", True), ("10:00", "CCS", False)])))
        self.assertIsNone(W.first_conflict_clock(record("d", supported=False, trace=BOTH("10:00"))))
        self.assertIsNone(W.first_conflict_clock(record("d")))

    def decisions(self):
        days = ["2026-07-01", "2026-07-02", "2026-07-03", "2026-07-04"]
        out = {p: {d: record(d) for d in days} for p in W.POLICIES}
        out["V03"][days[0]] = record(days[0], action="ENTER", clock="10:05", side="CCS", waits=1, trace=BOTH("10:00") + [("10:05", "PCS", False), ("10:05", "CCS", True)])
        out["V03"][days[1]] = record(days[1], action="NO_TRADE", waits=2, trace=BOTH("10:00") + BOTH("10:05"), reason="NO_ADMISSIBLE_ENTRY")
        out["V03"][days[2]] = record(days[2], action="ENTER", clock="10:00", side="PCS", trace=[("10:00", "PCS", True), ("10:00", "CCS", False)])
        return days, out

    def test_every_conflict_date_is_kept_including_those_where_c1_never_enters(self):
        days, decisions = self.decisions()
        sel = W.select_conflicts(days, decisions)
        self.assertEqual([(s["policy"], s["day"], s["clock"], s["c1_action"]) for s in sel],
                         [("V03", days[0], "10:00", "ENTER"), ("V03", days[1], "10:00", "NO_TRADE")])
        self.assertEqual(sel[0]["c1_clock"], "10:05")
        self.assertEqual(sel[1]["c1_side"], None)

    def test_a_date_where_c1_entered_before_any_conflict_is_not_eligible(self):
        days, decisions = self.decisions()
        self.assertNotIn(days[2], [s["day"] for s in W.select_conflicts(days, decisions)])

    def test_inconsistent_decisions_are_refused(self):
        days, decisions = self.decisions()
        decisions["V03"][days[0]]["conflict_waits"] = 0                       # a both-admissible clock with no recorded wait
        with self.assertRaises(ValueError):
            W.select_conflicts(days, decisions)
        days, decisions = self.decisions()
        decisions["V03"][days[0]]["clock"] = "10:00"                          # an entry at, not after, the conflict clock
        with self.assertRaises(ValueError):
            W.select_conflicts(days, decisions)

    def test_selection_uses_decisions_only_and_its_digest_depends_on_every_field(self):
        days, decisions = self.decisions()
        a = W.selection_digest(W.select_conflicts(days, decisions))
        self.assertEqual(a, W.selection_digest(W.select_conflicts(days, decisions)))
        decisions["V03"][days[0]]["side"] = "PCS"
        self.assertNotEqual(a, W.selection_digest(W.select_conflicts(days, decisions)))
        import inspect
        self.assertEqual(list(inspect.signature(W.select_conflicts).parameters), ["calendar", "decisions", "policies"])


class Arithmetic(unittest.TestCase):
    def obs(self, i_pcs, i_ccs, c1, side="CCS", c1_clock="10:10", minute=600):
        return {"policy": "V03", "day": "2026-07-01", "clock": "10:00", "minute": minute, "c1_side": side, "c1_clock": c1_clock,
                "results": {"I_PCS": i_pcs, "I_CCS": i_ccs, "C1": c1},
                "entries": {"I_PCS": E.no_trade("X"), "I_CCS": E.no_trade("X"), "C1": E.no_trade("X")}}

    def test_decomposition_adds_exactly_to_c1_minus_the_mean_of_the_two_sides(self):
        # A: I_PCS +30, I_CCS -60, C1 enters CCS 10 minutes later and makes -20. M = -15.
        #    timing = -20 - (-60) = +40; direction = (-60 - 30) / 2 = -45; sum -5 = C1 - M = -20 + 15.
        # B: I_PCS +30, I_CCS -10, C1 never enters. M = +10, missed = -10.
        # C: I_PCS +30, I_CCS +20, C1 enters PCS 5 minutes later and makes +25. M = 25, timing -5, direction +5, sum 0.
        a = self.obs(res(30), res(-60, "STOP"), res(-20, "STOP"), "CCS", "10:10")
        b = self.obs(res(30), res(-10, "STOP"), E.no_trade("NO_ADMISSIBLE_ENTRY"), None, None)
        c = self.obs(res(30), res(20), res(25), "PCS", "10:05")
        d = W.decompose([a, b, c])
        self.assertEqual((d["timing_total"], d["direction_total"], d["missed_opportunity_total"]), (35.0, -40.0, -10.0))
        self.assertEqual(d["total_c1_minus_mean_of_immediate_sides"], -15.0)             # -5 - 10 + 0
        self.assertEqual((d["c1_entered_later"], d["c1_no_entry"], d["dates_with_an_unresolved_arm"]), (2, 1, 0))
        self.assertEqual((d["c1_side_was_better_immediate_side_dates"], d["c1_side_was_worse_immediate_side_dates"]), (1, 1))
        self.assertEqual(d["timing_by_wait_length"], {"10 min": {"dates": 1, "timing_total": 40.0, "timing_mean": 40.0},
                                                      "5 min": {"dates": 1, "timing_total": -5.0, "timing_mean": -5.0}})
        self.assertEqual((d["timing_mean_per_entering_date"], d["direction_mean_per_entering_date"], d["missed_mean_per_no_entry_date"]), (17.5, -20.0, -10.0))

    def test_a_date_with_an_unresolved_arm_is_excluded_from_the_decomposition_and_counted(self):
        a = self.obs(res(30), unresolved(-900, 5), res(-20, "STOP"))
        d = W.decompose([a])
        self.assertEqual((d["dates_decomposed"], d["dates_with_an_unresolved_arm"], d["total_c1_minus_mean_of_immediate_sides"]), (0, 1, 0.0))

    def test_c1_minus_the_mean_carries_the_contractual_bounds_over_every_date(self):
        # I_PCS unresolved [-900, +5], I_CCS +10, C1 +20.  low = 20 - (5 + 10) / 2 = 12.5;  high = 20 - (-900 + 10) / 2 = 465.
        out = W.analyze([self.obs(unresolved(-900, 5), res(10), res(20), "CCS")])
        self.assertEqual(out["c1_minus_mean_of_immediate_sides_all_dates"]["total_low"], 12.5)
        self.assertEqual(out["c1_minus_mean_of_immediate_sides_all_dates"]["total_high"], 465.0)

    def test_paired_bounds_use_adverse_against_favourable(self):
        # A unresolved [-900, +5] against B resolved +10:  low = -900 - 10 = -910, high = 5 - 10 = -5.
        p = W.paired([unresolved(-900, 5)], [res(10)], ["2026-07-01"])
        self.assertEqual((p["total_low"], p["total_high"], p["dates_both_resolved"]), (-910.0, -5.0, 0))
        # A resolved +10 against B unresolved [-900, +5]:  low = 10 - 5 = 5, high = 10 - (-900) = 910.
        p = W.paired([res(10)], [unresolved(-900, 5)], ["2026-07-01"])
        self.assertEqual((p["total_low"], p["total_high"]), (5.0, 910.0))

    def test_paired_counts_dates_signs_and_a_no_trade_arm(self):
        zero = E.no_trade("X")
        p = W.paired([res(30), res(-40, "STOP"), res(0), res(5)], [zero] * 4, [f"2026-07-0{i}" for i in range(1, 5)])
        self.assertEqual((p["total_low"], p["total_high"], p["dates_a_better"], p["dates_b_better"], p["dates_equal"]), (-5.0, -5.0, 2, 1, 1))
        self.assertEqual(p["sign_test_two_sided_p"], 1.0)                                    # 2 against 1: p = 2 x (3 + 1) / 8 capped at 1
        self.assertEqual(p["resolved_dates_mean"], -1.25)

    def test_hindsight_is_labelled_non_executable_and_is_hand_checked(self):
        a = self.obs(res(30), res(-60, "STOP"), res(-20, "STOP"))
        b = self.obs(res(30), res(-10, "STOP"), E.no_trade("N"), None, None)
        c = self.obs(res(30), res(20), res(25), "PCS")
        h = W.hindsight([a, b, c])
        # best 30 + 30 + 30 = 90, worst -60 - 10 + 20 = -50, C1 = -20 + 0 + 25 = 5
        self.assertTrue(h["NON_EXECUTABLE_HINDSIGHT_DIAGNOSTIC"])
        self.assertEqual((h["ex_post_best_side_total"], h["ex_post_worst_side_total"], h["c1_total"]), (90.0, -50.0, 5.0))
        self.assertEqual((h["c1_minus_best_total"], h["c1_minus_worst_total"], h["pcs_better_dates"], h["ccs_better_dates"]), (-85.0, 55.0, 3, 0))

    def test_arm_stats_hand_arithmetic(self):
        rows = [res(30, "TARGET", market=34, adjustment="-2", fee="2"), res(-60, "STOP", gaps=2, market=-56, adjustment="-2", fee="2"),
                unresolved(-900, 5), E.no_trade("N")]
        s = W.arm_stats(rows)
        self.assertEqual((s["dates"], s["trades"], s["resolved_trades"], s["unresolved"], s["no_trade"]), (4, 3, 2, 1, 1))
        self.assertEqual((s["total_low"], s["total_high"]), (-930.0, -25.0))                      # 30 - 60 - 900 and 30 - 60 + 5
        self.assertEqual((s["mean_per_resolved_trade"], s["win_rate_pct"], s["stop_rate_pct"]), (-15.0, 50.0, 50.0))
        self.assertEqual((s["market_pnl"], s["scenario_adjustments"], s["fees"]), (-22.0, -4.0, -4.0))
        self.assertEqual(s["friction_per_resolved_trade"], 4.0)                                    # (2 + 2 + 2 + 2) / 2
        self.assertEqual((s["gap_exposed_resolved"], s["gap_exposed_total"], s["gap_free_total"], s["gaps_before_exit"]), (1, -60.0, 30.0, 2))

    def test_components_add_up_to_net(self):
        pairs = [(res(30, market=34, adjustment="-2", fee="2"), res(-60, market=-56, adjustment="-2", fee="2"))]
        c = W.component_difference(pairs)
        self.assertEqual(c, {"market": 90.0, "adjustments": 0.0, "fees": 0.0, "net": 90.0})
        self.assertEqual(c["market"] + c["adjustments"] + c["fees"], c["net"])

    def test_sign_test(self):
        self.assertEqual(W.sign_test_p(7, 1), 0.0703)
        self.assertIsNone(W.sign_test_p(0, 0))

    def test_spearman_and_ties(self):
        self.assertEqual(W.spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)
        self.assertIsNone(W.spearman([1, 2], [1, 2]))


class World:
    """Two conflict dates for V03 on a flat market. PCS legs price 1.00 / 0.50 (spread value 0.50); CCS legs 0.30 / 0.10 (value 0.20)."""
    days = ["2026-07-01", "2026-07-02"]

    def decisions(self):
        out = {v: {d: record(d, supported=False) for d in self.days} for v in R.VARIANTS}
        for p in W.POLICIES:
            for d in self.days:
                out[p][d] = record(d)
        out["V03"][self.days[0]] = record(self.days[0], action="ENTER", clock="10:05", side="CCS", waits=1,
                                          trace=BOTH("10:00") + [("10:05", "PCS", False), ("10:05", "CCS", True)])
        out["V03"][self.days[1]] = record(self.days[1], action="NO_TRADE", waits=2, trace=BOTH("10:00") + BOTH("10:05"), reason="NO_ADMISSIBLE_ENTRY")
        return out

    def geometry(self):
        pcs = {"state": "VALID", "reason": "OK", "shortStrike": "7480", "longStrike": "7470", "normalizedCredit": "0.50", "spot": "7500",
               "shortPremium": "1.00", "longPremium": "0.50"}
        ccs = dict(pcs, shortStrike="7520", longStrike="7530", shortPremium="0.30", longPremium="0.10")
        return {(d, m, side): row for d in self.days for m in (600, 605, 610) for side, row in (("PCS", pcs), ("CCS", ccs))}

    def market(self):
        return {d: {m: (D("7500"), D("16")) for m in range(575, 951, 5)} for d in self.days}

    @staticmethod
    def stub(requests):
        table = {"7480": D("1.00"), "7470": D("0.50"), "7520": D("0.30"), "7530": D("0.10")}
        return {r["id"]: table[r["strike"]] for r in requests}

    def run001(self, change=None):
        # RUN-001's own row for V03 on day 1: CCS at 10:05, flat marks, deadline exit. CCS value 0.20 -> Baseline debit 0.225,
        # credit 0.475, net = (0.475 - 0.225) x 100 - 2 = 23; Conservative credit 0.35, debit 0.29, net = (0.35 - 0.29) x 100 - 4 = 2.
        rows = {("V03", self.days[0], "BASELINE"): {"status": "RESOLVED", "reason": "DEADLINE", "net_low": "23", "net_high": "23"},
                ("V03", self.days[0], "CONSERVATIVE"): {"status": "RESOLVED", "reason": "DEADLINE", "net_low": "2", "net_high": "2"}}
        rows.update(change or {})
        return rows


class Study(World, unittest.TestCase):
    def go(self, run001=None):
        decisions = self.decisions()
        sel = W.select_conflicts(self.days, decisions)
        return T.study_run(self.days, decisions, self.geometry(), self.market(), self.stub, sel, run001 or self.run001()), sel

    def test_end_to_end_with_the_stub_pricer_hand_checked(self):
        (out, arms, simulated, evidence), sel = self.go()
        self.assertEqual([(s["day"], s["clock"]) for s in sel], [(self.days[0], "10:00"), (self.days[1], "10:00")])
        base = out["policies"]["V03"]["BASELINE"]
        # PCS: value 0.50 -> debit 0.525 at the deadline, net (0.475 - 0.525) x 100 - 2 = -7 on both dates.  CCS: +23 on both dates.
        self.assertEqual((base["arms"]["I_PCS"]["total_low"], base["arms"]["I_CCS"]["total_low"], base["arms"]["C1"]["total_low"]), (-14.0, 46.0, 23.0))
        d = base["decomposition"]
        # day 1: C1 +23 on CCS, same side immediate +23 -> timing 0; direction (23 - (-7)) / 2 = 15.  day 2: no entry, M = 8, missed -8.
        self.assertEqual((d["timing_total"], d["direction_total"], d["missed_opportunity_total"], d["total_c1_minus_mean_of_immediate_sides"]), (0.0, 15.0, -8.0, 7.0))
        self.assertEqual(d["total_c1_minus_mean_of_immediate_sides"], 23.0 - 16.0)                  # C1 total minus the mean-of-sides total
        p = base["paired"]["C1_minus_I_CCS"]
        self.assertEqual((p["total_low"], p["dates_a_better"], p["dates_b_better"]), (-23.0, 0, 1))
        self.assertEqual(base["paired"]["C1_minus_NO_TRADE"]["total_low"], 23.0)
        self.assertEqual(base["hindsight"]["ex_post_best_side_total"], 46.0)
        self.assertEqual(base["clocks"]["c1_entered"], 1)
        cons = out["policies"]["V03"]["CONSERVATIVE"]
        # Conservative: PCS (0.35 - 0.65) x 100 - 4 = -34, CCS (0.35 - 0.29) x 100 - 4 = +2; day 1 direction (2 + 34) / 2 = 18, day 2 missed -(-34 + 2) / 2 = +16.
        self.assertEqual((cons["decomposition"]["direction_total"], cons["decomposition"]["missed_opportunity_total"]), (18.0, 16.0))
        for policy in ("V06", "V11", "V17", "V21"):
            self.assertEqual(out["policies"][policy]["BASELINE"]["conflict_dates"], 0)
        self.assertEqual(evidence["run001_reproduction"], {"c1_rows_checked": 4, "mismatches": []})

    def test_credit_view_is_descriptive_and_equal_credits_give_zero(self):
        (out, *_), _ = self.go()
        c = out["policies"]["V03"]["BASELINE"]["credit_and_geometry"]
        self.assertEqual((c["entering_dates"], c["mean_credit_change_from_waiting"], c["mean_raw_credit_pcs_minus_ccs_at_conflict_clock"]), (1, 0.0, 0.0))

    def test_the_c1_arm_must_reproduce_run001_or_the_run_stops(self):
        with self.assertRaises(ValueError):
            self.go(self.run001({("V03", self.days[0], "BASELINE"): {"status": "RESOLVED", "reason": "DEADLINE", "net_low": "24", "net_high": "24"}}))
        with self.assertRaises(ValueError):                                                       # a trade RUN-001 does not have
            self.go(self.run001({("V03", self.days[1], "BASELINE"): {"status": "RESOLVED", "reason": "TARGET", "net_low": "1", "net_high": "1"}}))

    def test_a_pricer_that_disagrees_with_the_sealed_premiums_stops_the_run(self):
        bad = lambda requests: {r["id"]: D("0.99") for r in requests}
        decisions = self.decisions()
        sel = W.select_conflicts(self.days, decisions)
        with self.assertRaisesRegex(ValueError, "differ from the sealed geometry"):
            T.study_run(self.days, decisions, self.geometry(), self.market(), bad, sel, self.run001())

    def test_geometry_that_is_not_valid_keeps_the_arm_as_not_executable_and_the_date(self):
        geometry = self.geometry()
        geometry[(self.days[1], 600, "PCS")] = dict(geometry[(self.days[1], 600, "PCS")], state="UNKNOWN", reason="NO_VIX")
        decisions = self.decisions()
        sel = W.select_conflicts(self.days, decisions)
        arms = W.build_arms(sel, decisions, geometry)
        self.assertEqual(arms[("V03", self.days[1])]["I_PCS"].reason, "GEOMETRY_UNKNOWN_NO_VIX")
        self.assertEqual(len(arms), 2)                                                              # the date stays in the study

    def test_observation_rows_keep_every_policy_date_and_scenario(self):
        (out, arms, simulated, _), sel = self.go()
        rows = W.observation_rows(sel, arms, simulated)
        self.assertEqual(len(rows), 2 * 2)
        self.assertEqual({r["scenario"] for r in rows}, {"BASELINE", "CONSERVATIVE"})
        self.assertEqual(rows[0]["C1"]["net"], 23.0)

    def test_pooled_unique_clocks_count_each_date_and_clock_once(self):
        decisions = self.decisions()
        decisions["V06"][self.days[0]] = dict(decisions["V03"][self.days[0]])                       # another policy with the same conflict clock
        sel = W.select_conflicts(self.days, decisions)
        run001 = {**self.run001(), ("V06", self.days[0], "BASELINE"): {"status": "RESOLVED", "reason": "DEADLINE", "net_low": "23", "net_high": "23"},
                  ("V06", self.days[0], "CONSERVATIVE"): {"status": "RESOLVED", "reason": "DEADLINE", "net_low": "2", "net_high": "2"}}
        out = T.study_run(self.days, decisions, self.geometry(), self.market(), self.stub, sel, run001)[0]
        self.assertEqual(out["pooled_unique_conflict_clocks"]["BASELINE"]["unique_conflict_clocks"], 2)


class RunnerControls(unittest.TestCase):
    def make(self, tmp, **tamper):
        run = Path(tmp) / "run"
        run.mkdir()
        (run / "trades.jsonl").write_text(json.dumps({"variant": "V03", "day": "d", "scenario": "BASELINE", "fill": "ZERO_DELAY", "status": "RESOLVED"}) + "\n"
                                          + json.dumps({"variant": "V03", "day": "d", "scenario": "BASELINE", "fill": "ONE_BAR_DELAY", "status": "UNRESOLVED"}) + "\n")
        (run / "results.json").write_text("{}")
        outputs = {n: hashlib.sha256((run / n).read_bytes()).hexdigest() for n in ("trades.jsonl", "results.json")}
        (run / "manifest.json").write_text(json.dumps({"outputs": outputs}))
        return run, hashlib.sha256((run / "manifest.json").read_bytes()).hexdigest()

    def test_run001_is_read_only_after_its_hashes_check_and_only_zero_delay_rows_are_kept(self):
        tmp = tempfile.mkdtemp()
        try:
            run, digest = self.make(tmp)
            rows, got = T.load_run001(run, digest)
            self.assertEqual(list(rows), [("V03", "d", "BASELINE")])
            self.assertEqual(got, digest)
            with self.assertRaises(SystemExit):
                T.load_run001(run, "0" * 64)
            (run / "trades.jsonl").write_text("changed\n")
            with self.assertRaises(SystemExit):
                T.load_run001(run, digest)
        finally:
            shutil.rmtree(tmp)

    def test_only_the_selected_days_are_hashed_and_a_missing_one_is_an_error(self):
        tmp = tempfile.mkdtemp()
        try:
            for d in ("2026-07-01", "2026-07-02"):
                (Path(tmp) / f"{d}.json").write_text("{}")
            self.assertEqual(T.subset_raw_files(tmp, ["2026-07-01"])["files"], 1)
            with self.assertRaises(ValueError):
                T.subset_raw_files(tmp, ["2026-07-03"])
        finally:
            shutil.rmtree(tmp)

    def test_dates_after_the_cutoff_are_refused_by_the_market_reader(self):
        with self.assertRaises(PermissionError):
            R.market_day("unused", "2026-11-25")

    def test_an_existing_output_directory_fails_before_anything_is_read_and_a_failure_leaves_a_record(self):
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
