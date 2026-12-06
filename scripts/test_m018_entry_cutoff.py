"""Synthetic tests for scripts/m018-entry-cutoff.py (M018 design revision 1). No real run file is read."""
import copy
import importlib.util
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("m018_entry_cutoff", HERE / "m018-entry-cutoff.py")
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)
m16 = m.m16

SETTINGS = {"slippage": 0.05, "width": 10.0, "commission": 0.0}
FORBIDDEN = ("netPnl", "entryFill", "entryPrice", "exitFill", "exitReason", "exitTime", "mae", "mfe", "breached",
             "holdMinutes", "maxMoveTowardShortEm", "distanceAt60mEm", "belowMinCredit")


def tr(date, time="10:00:00", side="CALL", net=10.0, short=None, **kw):
    """One full synthetic trade record (identity and economic fields)."""
    spx = 5000.0
    short = short if short is not None else (5020.0 if side == "CALL" else 4980.0)
    long_ = short + 10 if side == "CALL" else short - 10
    minute = m.m12.step_of(time)
    em = spx * 0.2 * math.sqrt((960 - minute) / m.EM_DENOM)
    t = {"date": date, "side": side, "entryTime": time, "shortStrike": short, "longStrike": long_,
         "entryPrice": 0.80, "entryFill": 0.75, "exitTime": "15:45:00", "exitFill": 0.65 - net / 100,
         "exitReason": "STOP_LOSS" if net < 0 else "TAKE_PROFIT", "netPnl": net, "holdMinutes": 945 - minute,
         "spxAtEntry": spx, "vixAtEntry": 20.0, "entryEmPts": em, "mae": max(0.0, -net), "mfe": max(0.0, net),
         "breached": net < -50, "maxMoveTowardShortEm": 0.4, "distanceAt60mEm": 0.9, "belowMinCredit": False}
    t.update(kw)
    return t


DEV = ["2026-05-04", "2026-05-05", "2026-05-06", "2026-05-07", "2026-05-08", "2026-05-11"]
REF = ["2026-09-14", "2026-09-15", "2026-09-16", "2026-09-17", "2026-09-18", "2026-09-21"]
DAYS = DEV + REF


def base_trades():
    """10 trades on 12 valid days: 6 removed (14:00, 14:05, 15:00 dev; 14:00, 14:30 ref; one more ref)."""
    return [tr(DEV[0], "10:00:00", net=20.0), tr(DEV[1], "13:55:00", net=-30.0),
            tr(DEV[2], "14:00:00", net=-40.0), tr(DEV[3], "14:05:00", side="PUT", net=15.0),
            tr(DEV[4], "15:00:00", net=-25.0),
            tr(REF[0], "11:30:00", side="PUT", net=12.0), tr(REF[1], "14:00:00", net=-60.0),
            tr(REF[2], "12:00:00", net=8.0), tr(REF[3], "14:30:00", side="PUT", net=-5.0),
            tr(REF[4], "10:05:00", net=18.0)]


# ---------------------------------------------------------------- boundary, grid and groups

class Boundary(unittest.TestCase):
    def test_1355_kept_1400_1405_1500_removed(self):
        self.assertEqual(m.group_of(tr(DEV[0], "13:55:00")), m.RETAINED)
        for t in ("14:00:00", "14:05:00", "15:00:00", "14:00"):
            self.assertEqual(m.group_of(tr(DEV[0], t)), m.REMOVED, t)
        self.assertEqual(m.hhmm(m.LAST_ENTRY), "13:55")
        self.assertEqual(m.hhmm(m.CUTOFF), "14:00")

    def test_illegal_entry_times_stop_with_a_controlled_error(self):
        for bad in ("14:02:00", "14:00:30", "09:55:00", "15:05:00", "abc", None, 840):
            with self.assertRaises(m.InputError, msg=repr(bad)):
                m.entry_minute(bad)

    def test_split_partitions_in_order(self):
        ret, rem = m.split(base_trades())
        self.assertEqual([t["entryTime"] for t in rem], ["14:00:00", "14:05:00", "15:00:00", "14:00:00", "14:30:00"])
        self.assertEqual(len(ret) + len(rem), 10)


class C6(unittest.TestCase):
    def test_boundary_80_percent(self):
        self.assertTrue(m.c6(8, 10)["pass"])
        self.assertFalse(m.c6(7, 10)["pass"])
        self.assertTrue(m.c6(4, 5)["pass"])

    def test_111_remove_22_passes_23_fails(self):
        self.assertEqual(m.c6(89, 111), {"retained": 89, "total": 111, "minRetained": 89, "maxRemoved": 22,
                                         "pass": True})
        self.assertFalse(m.c6(88, 111)["pass"])


# ---------------------------------------------------------------- outcome isolation

class Isolation(unittest.TestCase):
    def test_projection_refuses_every_other_field(self):
        p = m.OutcomeFreeTrade(tr(DEV[0]))
        self.assertEqual(dict(p), {k: tr(DEV[0])[k] for k in m.ALLOWED_TRADE_FIELDS})
        for k in FORBIDDEN:
            with self.assertRaises(m.ForbiddenFieldError):
                p[k]
            with self.assertRaises(m.ForbiddenFieldError):
                p.get(k)
        with self.assertRaises(AttributeError):
            p._x = 1

    def test_projection_requires_the_identity_fields(self):
        t = tr(DEV[0])
        del t["side"]
        with self.assertRaises(m.InputError):
            m.OutcomeFreeTrade(t)

    def test_coverage_output_ignores_planted_economic_values(self):
        def cov(mutate):
            views = World.views(mutate)
            with mock.patch.object(m, "EXPECTED_TRADES", 10), mock.patch.object(m, "EXPECTED_DAYS", 12):
                return m.coverage_report(views, [])
        plain = cov(lambda t: None)
        planted = cov(lambda t: t.update(netPnl=-1e9, entryFill=123.0, exitReason="X", entryPrice=None,
                                         breached=True, mae=7.0, holdMinutes=-3))
        self.assertEqual(plain, planted)
        text = json.dumps(plain)
        for k in FORBIDDEN:
            self.assertNotIn(k, text)

    def test_coverage_logic_touching_an_economic_field_is_detected(self):
        orig = m.coverage_cell

        def leaky(view):
            [t["netPnl"] for t in view["trades"]]
            return orig(view)
        with mock.patch.object(m, "coverage_cell", leaky):
            with self.assertRaises(m.ForbiddenFieldError):
                m.coverage_report(World.views(lambda t: None), [])


# ---------------------------------------------------------------- mechanism and identity

class Mechanism(unittest.TestCase):
    def problems(self, mutate_views):
        views = World.views(lambda t: None)
        mutate_views(views)
        with mock.patch.object(m, "EXPECTED_TRADES", 10), mock.patch.object(m, "EXPECTED_DAYS", 12):
            return m.view_problems(views), m.coverage_report(views, [])

    def test_clean_views_have_no_problem(self):
        probs, cov = self.problems(lambda v: None)
        self.assertEqual(probs, [])
        self.assertEqual(cov["status"], m.COMPLETE)

    def test_two_trades_on_a_day_stop(self):
        def two(v):
            v["0.6-0.6"]["trades"].insert(1, m.OutcomeFreeTrade(tr(DEV[0], "11:00:00")))
        probs, cov = self.problems(two)
        self.assertTrue(any("at most one per day" in x for x in probs))
        self.assertEqual(cov["status"], m.STOPPED)

    def test_identity_differences_stop(self):
        for field, value in (("entryTime", "10:05:00"), ("shortStrike", 5025.0), ("side", "PUT")):
            def change(v, field=field, value=value):
                raw = dict(v["1.0-0.6"]["trades"][0])
                raw[field] = value
                v["1.0-0.6"]["trades"][0] = m.OutcomeFreeTrade(raw)
            probs, cov = self.problems(change)
            self.assertTrue(any("identities" in x for x in probs), field)
            self.assertEqual(cov["status"], m.STOPPED)

    def test_off_grid_trade_withholds_counts_and_stops(self):
        def off(v):
            raw = dict(v["1-1"]["trades"][0])
            raw["entryTime"] = "10:02:00"
            v["1-1"]["trades"][0] = m.OutcomeFreeTrade(raw)
        probs, cov = self.problems(off)
        self.assertTrue(any("grid" in x for x in probs))
        self.assertIsNone(cov["cells"]["1-1"])
        self.assertEqual(cov["status"], m.STOPPED)

    def test_trade_outside_the_valid_days_and_wrong_run_fields(self):
        def bad(v):
            v["0.6-1.0"]["trades"][-1] = m.OutcomeFreeTrade(tr("2026-09-22", "10:00:00"))
            v["0.6-1.0"]["status"] = "FAILED"
            v["1-1"]["scenario"] = (1.0, 1.0)
        probs, _ = self.problems(bad)
        text = " ".join(probs)
        self.assertIn("not a valid day", text)
        self.assertIn("status FAILED", text)
        self.assertIn("price scenario", text)

    def test_no_removed_trade_in_the_base_cell_stops(self):
        def early(v):
            for c in m.CELLS:
                v[c]["trades"] = [m.OutcomeFreeTrade(dict(dict(t), entryTime="10:00:00")) for t in v[c]["trades"]]
        _, cov = self.problems(early)
        self.assertEqual(cov["status"], m.STOPPED)
        self.assertTrue(any("NO_REMOVED_TRADE" in x for x in cov["stopReasons"]))

    def test_c6_fail_by_construction_is_recorded_not_a_stop(self):
        _, cov = self.problems(lambda v: None)
        self.assertTrue(cov["c6FailByConstruction"])        # 5 of 10 removed
        self.assertEqual(cov["status"], m.COMPLETE)

    def test_config_mechanism_checks(self):
        cfgs = m.load_configs()
        self.assertEqual(m.config_mechanism_problems(cfgs), [])
        for key, value, word in (("maxEntriesPerDay", 2, "maxEntriesPerDay"), ("entryEnd", "13:55", "entryEnd"),
                                 ("entryConfirmationSteps", 2, "entryConfirmationSteps")):
            bad = copy.deepcopy(cfgs)
            for c in m.CELLS:
                bad[c]["settings"][key] = value
            self.assertTrue(any(word in x for x in m.config_mechanism_problems(bad)), key)
        bad = copy.deepcopy(cfgs)
        for c in m.CELLS:
            bad[c]["strategyClass"] = "x.Gated"
        self.assertTrue(any("strategyClass" in x for x in m.config_mechanism_problems(bad)))


# ---------------------------------------------------------------- measures

class Measures(unittest.TestCase):
    def test_no_trade_and_removed_days_are_zero_on_all_valid_days(self):
        trades = base_trades()
        ret, rem = m.split(trades)
        p = m.paired(ret, trades, DAYS)
        self.assertEqual(p["days"], 12)
        removed_sum = math.fsum(t["netPnl"] for t in rem)
        self.assertAlmostEqual(p["sum"], -removed_sum, places=12)
        self.assertAlmostEqual(p["mean"], -removed_sum / 12, places=12)
        self.assertEqual(m.daily(ret, DAYS)[DAYS.index(DEV[2])], 0.0)     # removed day
        self.assertEqual(m.daily(trades, DAYS)[DAYS.index(REF[5])], 0.0)  # no-trade day

    def test_removed_winners_and_losers(self):
        _, rem = m.split(base_trades())
        x = m.removed_contribution(rem)
        self.assertEqual((x["count"], x["winners"], x["losers"]), (5, 1, 4))
        self.assertAlmostEqual(x["grossProfit"], 15.0)
        self.assertAlmostEqual(x["grossLoss"], 130.0)
        self.assertAlmostEqual(x["net"], -115.0)
        self.assertEqual((x["lossAvoided"], x["profitGivenUp"]), (130.0, 15.0))

    def test_metrics_edge_cases_are_explicit(self):
        none = m.metrics([], DAYS)
        self.assertEqual((none["trades"], none["winRate"], none["expectancy"], none["profitFactor"],
                          none["profitFactorStatus"], none["maxDrawdown"], none["maxLoss"]),
                         (0, None, None, None, "NO_WINS_OR_LOSSES", 0.0, None))
        wins = m.metrics([tr(DEV[0], net=5.0)], DAYS)
        self.assertEqual((wins["profitFactor"], wins["profitFactorStatus"], wins["avgLoss"]), (None, "NO_LOSSES", None))
        mixed = m.metrics([tr(DEV[0], net=30.0), tr(DEV[1], net=-10.0), tr(DEV[2], net=0.0)], DAYS)
        self.assertEqual((mixed["profitFactor"], mixed["flat"], mixed["winRate"]), (3.0, 1, 1 / 3))
        self.assertEqual((mixed["worst5"], mixed["worst5Trades"]), (20.0, 3))

    def test_max_drawdown_is_recomputed_on_the_day_order(self):
        trades = [tr(DEV[0], net=10.0), tr(DEV[1], net=-30.0), tr(DEV[2], "14:00:00", net=-20.0),
                  tr(DEV[3], net=25.0), tr(DEV[4], net=-15.0)]
        v3 = m.max_drawdown(m.daily(trades, DAYS))
        self.assertEqual(v3, 50.0)
        self.assertEqual(v3, m.m11x.max_drawdown(trades))
        ret, rem = m.split(trades)
        self.assertEqual(m.max_drawdown(m.daily(ret, DAYS)), 30.0)
        # removing a loss that sits before a recovery: the candidate's drawdown is not v3's minus the loss
        path = [tr(DEV[0], net=10.0), tr(DEV[1], "14:00:00", net=-30.0), tr(DEV[2], net=40.0), tr(DEV[3], net=-20.0)]
        v3 = m.max_drawdown(m.daily(path, DAYS))
        cand = m.max_drawdown(m.daily(m.split(path)[0], DAYS))
        self.assertEqual((v3, cand), (30.0, 20.0))
        self.assertNotEqual(cand, v3 - 30.0)

    def test_credit_cost_time_and_distance(self):
        d = m.trade_descriptives(tr(DEV[0], "14:00:00", entryPrice=0.50, entryFill=0.45), SETTINGS)
        self.assertTrue(d["creditVerified"])
        self.assertAlmostEqual(d["grossCreditPts"], 0.50)
        self.assertAlmostEqual(d["netCreditUsd"], 45.0)
        self.assertAlmostEqual(d["grossCreditToWidth"], 0.05)
        self.assertEqual(d["roundTripCostUsd"], 10.0)
        self.assertAlmostEqual(d["costToGrossCredit"], 0.2)
        self.assertAlmostEqual(d["costToNetCredit"], 10 / 45)
        self.assertEqual((d["minutesToExpiration"], d["minutesToExitBy"]), (120, 105))
        self.assertEqual(d["rawSignedDistancePts"], 20.0)
        self.assertTrue(d["emAgree"])
        self.assertAlmostEqual(d["distanceToEntryEm"], d["distanceToRemainingEm"])
        self.assertAlmostEqual(d["recordMinShortStrikeDistancePts"], 20.0 - 0.4 * d["entryEmPts"])
        put = m.trade_descriptives(tr(DEV[0], side="PUT", short=4970.0), SETTINGS)
        self.assertEqual(put["rawSignedDistancePts"], 30.0)
        fee = m.trade_descriptives(tr(DEV[0]), dict(SETTINGS, commission=0.65))
        self.assertAlmostEqual(fee["roundTripCostUsd"], 10.0 + 4 * 0.65)    # per contract per leg per fill: 2 legs x 2 fills

    def test_unknown_inputs_give_unknown_not_numbers(self):
        d = m.trade_descriptives(tr(DEV[0], entryFill=-0.05, spxAtEntry=None, entryEmPts=0.0,
                                    distanceAt60mEm=None, breached="yes"), SETTINGS)
        self.assertIsNone(d["costToGrossCredit"])            # gross credit 0
        self.assertIsNone(d["costToNetCredit"])
        for k in ("rawSignedDistancePts", "distanceToEntryEm", "remainingEmPts", "recordMinShortStrikeDistancePts",
                  "nearStrikeAt60m", "touchedShortStrike", "emAgree"):
            self.assertIsNone(d[k], k)

    def test_fisher(self):
        self.assertAlmostEqual(m.fisher_two_sided(3, 1, 1, 3), 0.4857142857, places=8)
        self.assertIsNone(m.fisher_two_sided(0, 0, 2, 3))

    def test_leave_one_out_and_concentration(self):
        one = [tr(DEV[0], "14:00:00", net=-40.0)]
        self.assertEqual(m.leave_one_out(one), 0.0)
        two = [tr(DEV[0], "14:00:00", net=-40.0), tr(DEV[1], "14:00:00", net=-5.0)]
        self.assertEqual(m.leave_one_out(two), -5.0)
        self.assertIsNone(m.leave_one_out([tr(DEV[0], "14:00:00", net=5.0)]))
        c = m.concentration(two + [tr(DEV[2], "14:00:00", net=15.0)])
        self.assertEqual((c["largestLoss"]["date"], c["netWithoutLargestLoss"], c["netWithoutLargestWin"]),
                         (DEV[0], 10.0, -45.0))
        self.assertAlmostEqual(c["top1AbsShare"], 40 / 60)

    def test_all_trades_removed(self):
        trades = [tr(DEV[i], "14:00:00", net=-10.0) for i in range(3)]
        ret, rem = m.split(trades)
        self.assertEqual((len(ret), len(rem)), (0, 3))
        self.assertFalse(m.c6(0, 3)["pass"])
        self.assertEqual(m.metrics(ret, DAYS)["profitFactorStatus"], "NO_WINS_OR_LOSSES")

    def test_period_split_and_cells_scored_independently(self):
        cov_removed = [m.removed_identity(t) for t in m.split(base_trades())[1]]
        a = m.score_cell(base_trades(), DAYS, SETTINGS, cov_removed)
        other = base_trades()
        for t in other:
            t["netPnl"] *= 2
        b = m.score_cell(other, DAYS, SETTINGS, cov_removed)
        self.assertEqual(a["periods"]["development"]["removed"]["count"], 3)
        self.assertEqual(a["periods"]["reference"]["removed"]["count"], 2)
        self.assertAlmostEqual(a["periods"]["development"]["removed"]["net"], -50.0)
        self.assertAlmostEqual(a["periods"]["reference"]["removed"]["net"], -65.0)
        self.assertAlmostEqual(b["periods"]["combined"]["removed"]["net"], -230.0)
        self.assertEqual(a["periods"]["development"]["paired"]["days"], 6)
        self.assertEqual(a["frequency"]["candidate"], 5)


class RetainedIdentity(unittest.TestCase):
    def removed(self):
        return [m.removed_identity(t) for t in m.split(base_trades())[1]]

    def test_a_changed_record_stops(self):
        orig = m.trade_descriptives

        def tamper(t, s, sc=None):
            if t["entryTime"] == "10:00:00":
                t["netPnl"] += 1
            return orig(t, s, sc)
        with mock.patch.object(m, "trade_descriptives", tamper):
            with self.assertRaisesRegex(m.InputError, "R1"):
                m.score_cell(base_trades(), DAYS, SETTINGS, self.removed())

    def test_a_changed_removed_record_stops(self):
        orig = m.trade_descriptives

        def tamper(t, s, sc=None):
            if t["entryTime"] == "14:05:00":
                t["netPnl"] = 999.0
            return orig(t, s, sc)
        with mock.patch.object(m, "trade_descriptives", tamper):
            with self.assertRaisesRegex(m.InputError, "R1: a trade record was changed"):
                m.score_cell(base_trades(), DAYS, SETTINGS, self.removed())

    def test_removed_set_must_equal_the_coverage_record(self):
        rec = self.removed()[:-1]
        with self.assertRaisesRegex(m.InputError, "R1"):
            m.score_cell(base_trades(), DAYS, SETTINGS, rec)

    def test_missing_net_or_bad_exit_is_listed(self):
        bad = [tr(DEV[0], netPnl=None), tr(DEV[1], exitTime="09:00:00"), tr(DEV[2], exitTime="16:30:00"),
               tr(DEV[3], netPnl=float("nan"))]
        probs = m.resolved_problems("1-1", bad)
        self.assertEqual(len(probs), 4)


# ---------------------------------------------------------------- criteria and classification

DD_OK = {"development": (100.0, 100.0), "reference": (50.0, 60.0), "combined": (120.0, 130.0)}


def crit_in(nets, loo=-1.0, dd=None, retained=95, total=111, rates=(0.5, 0.4, 0.5, 0.4)):
    """nets: {cell: (dev, ref)} removed net; rates: (removed stop, retained stop, removed touch, retained touch)."""
    dd = dd or DD_OK

    def r(x):
        return {"rate": x}
    pr = {"holdingPeriod": {"stop": {"removed": r(rates[0]), "retained": r(rates[1])},
                            "touch": {"removed": r(rates[2]), "retained": r(rates[3])}}}
    return {c: {"removedNet": {"development": d, "reference": f, "combined": d + f}, "looCombined": loo, "dd": dd,
                "retained": retained, "total": total, "pathRisk": pr} for c, (d, f) in nets.items()}


ALL_NEG = {c: (-10.0, -5.0) for c in m.CELLS}


class Criteria(unittest.TestCase):
    def label(self, ci):
        crit = m.criteria(ci)
        return crit, m.classify(crit, ci[m.BASE]["removedNet"]["combined"])

    def test_all_formal_pass_is_advantage(self):
        crit, lab = self.label(crit_in(ALL_NEG))
        self.assertEqual(lab, m.ADVANTAGE)
        self.assertEqual(m.FORMAL_CRITERIA, ("R2", "R3", "R4", "R5", "R6"))
        self.assertTrue(all(crit[k]["pass"] for k in m.FORMAL_CRITERIA))

    def test_r2_needs_each_base_period_strictly(self):
        nets = dict(ALL_NEG, **{"1-1": (-10.0, 0.0)})
        crit, lab = self.label(crit_in(nets))
        self.assertFalse(crit["R2"]["reference"])
        self.assertTrue(crit["R2"]["combined"])
        self.assertEqual(lab, m.MIXED)

    def test_r3_three_of_four_with_the_base(self):
        nets = dict(ALL_NEG, **{"0.6-1.0": (0.0, 0.0)})          # zero is not an improvement
        crit, lab = self.label(crit_in(nets))
        self.assertTrue(crit["R3"]["pass"])
        self.assertEqual(crit["R3"]["cellsImproved"], ["1-1", "0.6-0.6", "1.0-0.6"])
        nets = dict(nets, **{"1.0-0.6": (5.0, -1.0)})
        self.assertFalse(m.criteria(crit_in(nets))["R3"]["pass"])
        nets = dict(ALL_NEG, **{"1-1": (1.0, 0.0)})
        crit, lab = self.label(crit_in(nets))
        self.assertFalse(crit["R3"]["pass"])                       # three cells, but not the base
        self.assertEqual(lab, m.NO_ADVANTAGE)

    def test_r4_leave_one_out(self):
        self.assertFalse(m.criteria(crit_in(ALL_NEG, loo=0.0))["R4"]["pass"])
        self.assertFalse(m.criteria(crit_in(ALL_NEG, loo=None))["R4"]["pass"])
        self.assertTrue(m.criteria(crit_in(ALL_NEG, loo=-0.01))["R4"]["pass"])

    def test_r5_judges_development_reference_and_combined(self):
        crit = m.criteria(crit_in(ALL_NEG))
        self.assertEqual(set(crit["R5"]) - {"pass"}, {"development", "reference", "combined"})
        # both periods hold but the combined curve is worse: R5 fails, MIXED
        comb_worse = dict(DD_OK, combined=(140.0, 130.0))
        crit, lab = self.label(crit_in(ALL_NEG, dd=comb_worse))
        self.assertTrue(crit["R5"]["development"]["pass"] and crit["R5"]["reference"]["pass"])
        self.assertFalse(crit["R5"]["combined"]["pass"])
        self.assertFalse(crit["R5"]["pass"])
        self.assertEqual(lab, m.MIXED)
        # combined holds but one period is worse: R5 fails
        ref_worse = dict(DD_OK, reference=(61.0, 60.0))
        crit, lab = self.label(crit_in(ALL_NEG, dd=ref_worse))
        self.assertTrue(crit["R5"]["combined"]["pass"])
        self.assertFalse(crit["R5"]["pass"])
        self.assertEqual(lab, m.MIXED)

    def test_r5_tolerance_boundary(self):
        def r5(cand):
            return m.criteria(crit_in(ALL_NEG, dd=dict(DD_OK, combined=(cand, 130.0))))["R5"]["pass"]
        self.assertTrue(r5(130.0))
        self.assertTrue(r5(130.0 + 0.5e-9))
        self.assertFalse(r5(130.0 + 1e-6))

    def test_r5_all_zero_series(self):
        self.assertEqual(m.max_drawdown([0.0] * 12), 0.0)
        zero = {p: (0.0, 0.0) for p in m.PERIOD_NAMES}
        self.assertTrue(m.criteria(crit_in(ALL_NEG, dd=zero))["R5"]["pass"])

    def test_combined_drawdown_spans_the_period_boundary(self):
        # development ends 10 below its peak, reference starts 5 lower: each period 10 and 5, combined 15
        dev, ref = [20.0, -10.0], [-5.0, 2.0]
        self.assertEqual((m.max_drawdown(dev), m.max_drawdown(ref), m.max_drawdown(dev + ref)), (10.0, 5.0, 15.0))

    def test_r6_c6(self):
        self.assertTrue(m.criteria(crit_in(ALL_NEG, retained=89))["R6"]["pass"])
        crit, lab = self.label(crit_in(ALL_NEG, retained=88))
        self.assertFalse(crit["R6"]["pass"])
        self.assertEqual(lab, m.MIXED)

    def test_r7_is_descriptive_and_never_classifies(self):
        self.assertEqual(m.R7_ROLE, "descriptive")
        for rates in ((0.0, 0.9, 0.0, 0.9), (0.9, 0.0, 0.9, 0.0), (None, None, None, None)):
            crit, lab = self.label(crit_in(ALL_NEG, rates=rates))
            self.assertEqual(lab, m.ADVANTAGE)
            self.assertNotIn("pass", crit["R7"])
            self.assertEqual(crit["R7"]["role"], "descriptive")
        crit, lab = self.label(crit_in(dict(ALL_NEG, **{"1-1": (-10.0, 0.0)}), rates=(0.9, 0.0, 0.9, 0.0)))
        self.assertEqual(lab, m.MIXED)                              # worse path risk does not rescue R2

    def test_base_not_improved_is_no_advantage(self):
        nets = {c: (5.0, 1.0) for c in m.CELLS}
        self.assertEqual(self.label(crit_in(nets))[1], m.NO_ADVANTAGE)
        zero = {c: (0.0, 0.0) for c in m.CELLS}
        self.assertEqual(self.label(crit_in(zero))[1], m.NO_ADVANTAGE)


# ---------------------------------------------------------------- end to end on synthetic runs

class World:
    """Four synthetic runs with the same identities and different economics per cell."""

    FACTOR = {"1-1": 1.0, "0.6-0.6": 0.6, "0.6-1.0": 0.4, "1.0-0.6": 1.2}

    @staticmethod
    def cell_trades(c):
        out = base_trades()
        for t in out:
            t["netPnl"] = t["netPnl"] * World.FACTOR[c]
            sc = m.CELL_SCENARIOS[c]
            if sc:
                t["entryFill"] = min(10.0, sc[0] * t["entryPrice"]) - 0.05
        return out

    @staticmethod
    def run(c, mutate=lambda t: None):
        trades = World.cell_trades(c)
        for t in trades:
            mutate(t)
        sc = m.CELL_SCENARIOS[c]
        a = {"pricingHash": "h"}
        if sc:
            a["priceScenario"] = {"entryMultiplier": sc[0], "markMultiplier": sc[1]}
        r = {"runId": m.RUNS[c], "status": "COMPLETED", "dataDates": DAYS, "manifest": {"assumptions": a},
             "details": {"trades": trades, "dataErrors": []}}
        if c == m.BASE:
            r["details"]["trace"] = [{"date": d} for d in DAYS]
        return r

    @staticmethod
    def views(mutate):
        return {c: m.outcome_free_view(c, World.run(c, mutate)) for c in m.CELLS}

    def __init__(self, d, mutate=lambda t: None):
        self.runs = Path(d, "runs")
        self.runs.mkdir()
        for c in m.CELLS:
            Path(self.runs, f"{m.RUNS[c]}.json").write_text(json.dumps(World.run(c, mutate)), encoding="utf-8")

    def pins(self):
        rec = m16.inputs_record(self.runs, m.CELL_CONFIGS)
        return {"runs": {c: v["sha256"] for c, v in rec["runs"].items()},
                "configs": {c: v["sha256"] for c, v in rec["configs"].items()},
                "pricingConfig": rec["pricingConfig"]["sha256"]}

    def patches(self):
        stops = sum(1 for t in World.cell_trades("1-1") if t["exitReason"] == "STOP_LOSS")
        return [mock.patch.object(m, "PINNED", self.pins()), mock.patch.object(m, "EXPECTED_TRADES", 10),
                mock.patch.object(m, "EXPECTED_DAYS", 12), mock.patch.object(m16, "EXPECTED_TRADES", 10),
                mock.patch.object(m16, "EXPECTED_STOPS", stops)]


class Patched:
    def __init__(self, patches):
        self.p = patches

    def __enter__(self):
        for x in self.p:
            x.start()

    def __exit__(self, *a):
        for x in reversed(self.p):
            x.stop()


class EndToEnd(unittest.TestCase):
    def test_coverage_then_score(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            with Patched(w.patches()):
                cov = m.run_coverage(w.runs, Path(d, "cov"), require_clean=False)
                self.assertEqual(cov["coverage"]["status"], m.COMPLETE)
                base = cov["coverage"]["cells"]["1-1"]["periods"]
                self.assertEqual((base["combined"]["retained"], base["combined"]["removed"]), (5, 5))
                self.assertEqual(base["development"]["removedEntryTimes"], {"14:00": 1, "14:05": 1, "15:00": 1})
                text = Path(d, "cov.json").read_text(encoding="utf-8")
                for k in FORBIDDEN:
                    self.assertNotIn(f'"{k}"', text)
                md = Path(d, "cov.md").read_text(encoding="utf-8")
                self.assertIn(f"| {DEV[2]} | development | CALL | 14:00:00 | 5020.0 | 5030.0 |", md)
                for k in FORBIDDEN:
                    self.assertNotIn(k, md)
                sha = m.m12.sha256(Path(d, "cov.json"))
                sc = m.run_score(w.runs, Path(d, "cov.json"), sha, Path(d, "score"), require_clean=False)
                self.assertEqual(sc["provenanceRecord"]["coverage"]["sha256"], sha)
                for c in m.CELLS:
                    want = -115.0 * World.FACTOR[c]
                    self.assertAlmostEqual(sc["cells"][c]["periods"]["combined"]["removed"]["net"], want)
                    self.assertAlmostEqual(sc["cells"][c]["periods"]["combined"]["paired"]["mean"], -want / 12)
                self.assertFalse(sc["criteria"]["R6"]["pass"])           # 5 of 10 removed
                self.assertEqual(sc["classification"], m.MIXED)
                self.assertIn("C6_FAIL_BY_CONSTRUCTION", sc["flags"])
                self.assertEqual((sc["r7Role"], sc["criteria"]["R7"]["role"]), ("descriptive", "descriptive"))
                self.assertNotIn("pass", sc["criteria"]["R7"])
                self.assertIn("not the fee actually charged", sc["costBasis"])
                self.assertEqual(set(sc["criteria"]["R5"]) - {"pass"}, {"development", "reference", "combined"})
                for c in m.CELLS:
                    cc = sc["cells"][c]["periods"]["combined"]["groups"]
                    for g in (m.RETAINED, m.REMOVED):
                        self.assertEqual(cc[g]["creditAndCost"]["creditVerified"]["false"], 0, (c, g))
                self.assertEqual(sc["cells"]["1-1"]["periods"]["combined"]["removed"]["count"], 5)
                self.assertEqual(cov["coverage"]["cells"]["1-1"]["removedIdentities"][0],
                                 {"date": DEV[2], "side": "CALL", "entryTime": "14:00:00", "shortStrike": 5020.0,
                                  "longStrike": 5030.0})
                for p in ("cov.json", "cov.md", "score.json", "score.md"):
                    b = Path(d, p).read_bytes()
                    self.assertNotIn(b"\r", b)
                    self.assertFalse(b.startswith(b"\xef\xbb\xbf"))
                with self.assertRaises(FileExistsError):                  # create-only
                    m.run_coverage(w.runs, Path(d, "cov"), require_clean=False)

    def test_scoring_cannot_bypass_the_coverage_record(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            with Patched(w.patches()):
                m.run_coverage(w.runs, Path(d, "cov"), require_clean=False)
                cov_path = Path(d, "cov.json")
                sha = m.m12.sha256(cov_path)
                with self.assertRaisesRegex(m.InputError, "approved one"):
                    m.run_score(w.runs, cov_path, "0" * 64, Path(d, "s1"), require_clean=False)
                with self.assertRaisesRegex(m.InputError, "does not exist"):
                    m.run_score(w.runs, Path(d, "none.json"), sha, Path(d, "s2"), require_clean=False)
                rec = json.loads(cov_path.read_text(encoding="utf-8"))
                for change, word in ((lambda r: r["code"]["scripts"][0].update(sha256="0" * 64), "script differs"),
                                     (lambda r: r["coverage"].update(status=m.STOPPED), "coverage status"),
                                     (lambda r: r["provenanceRecord"]["inputs"]["runs"]["1-1"].update(sha256="x"),
                                      "differ from the coverage run")):
                    bad = copy.deepcopy(rec)
                    change(bad)
                    p = Path(d, f"bad-{word[:5]}.json")
                    p.write_text(json.dumps(bad), encoding="utf-8")
                    with self.assertRaisesRegex(m.InputError, word):
                        m.run_score(w.runs, p, m.m12.sha256(p), Path(d, "s3"), require_clean=False)
                self.assertFalse(Path(d, "s3.json").exists())

    def test_pin_mismatch_stops_before_any_run_is_parsed(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            with mock.patch.object(m.m12, "_read_json", side_effect=AssertionError("parsed")):
                with self.assertRaisesRegex(m.InputError, "pinned manifest"):
                    m.run_coverage(w.runs, Path(d, "cov"), require_clean=False)

    def test_failed_provenance_stops_before_reading(self):
        bad = {"commit": "x", "clean": False, "autocrlf": "true", "ok": False}
        with mock.patch.object(m.m12, "provenance", return_value=bad), \
                mock.patch.object(m.m12, "_read_json", side_effect=AssertionError("data read")):
            with self.assertRaisesRegex(ValueError, "provenance not confirmed"):
                m.run_coverage("nowhere", "p")
            with self.assertRaisesRegex(ValueError, "provenance not confirmed"):
                m.run_score("nowhere", "c.json", "0" * 64, "p")

    def test_missing_net_stops_scoring_with_a_controlled_error(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            with Patched(w.patches()):
                m.run_coverage(w.runs, Path(d, "cov"), require_clean=False)
                sha = m.m12.sha256(Path(d, "cov.json"))
            f = Path(w.runs, f"{m.RUNS['0.6-0.6']}.json")
            run = json.loads(f.read_text(encoding="utf-8"))
            run["details"]["trades"][0]["netPnl"] = None
            f.write_text(json.dumps(run), encoding="utf-8")
            with Patched(w.patches()):
                with self.assertRaisesRegex(m.InputError, "differ from the coverage run"):
                    m.run_score(w.runs, Path(d, "cov.json"), sha, Path(d, "s"), require_clean=False)
            # the same defect with matching pins and coverage: the input check stops, not a TypeError
            with tempfile.TemporaryDirectory() as d2:
                w2 = World(d2, mutate=lambda t: t.update(netPnl=None) if t["date"] == DEV[0] else None)
                with Patched(w2.patches()), mock.patch.object(m16, "check_runs", return_value=[]):
                    m.run_coverage(w2.runs, Path(d2, "cov"), require_clean=False)
                    sha2 = m.m12.sha256(Path(d2, "cov.json"))
                    with self.assertRaisesRegex(m.InputError, "not finite"):
                        m.run_score(w2.runs, Path(d2, "cov.json"), sha2, Path(d2, "s"), require_clean=False)

    def test_binding_names_the_design_and_loaded_scripts(self):
        b = m.code_binding()
        paths = [s["path"] for s in b["scripts"]]
        self.assertEqual(paths, sorted(paths))
        for p in ("scripts/m018-entry-cutoff.py", "scripts/m017-late-session-risk.py",
                  "scripts/m016-conditional-early-exit.py"):
            self.assertIn(p, paths)
        self.assertEqual(b["design"]["path"], "strategies/odte-spx-credit-spread/research/M018-entry-cutoff-1400.md")
        self.assertEqual(m.PINNED, {k: m16.PINNED[k] for k in ("runs", "configs", "pricingConfig")})


# ---------------------------------------------------------------- implementation review decisions 5-10, isolation

class ScenarioCredit(unittest.TestCase):
    def test_scenario_credit_is_the_recorded_fill_verified_by_the_engine_formula(self):
        # entryPrice is the unscaled model price in every cell; the fill holds min(width, a x model) - slippage
        t = tr(DEV[0], entryPrice=0.80, entryFill=min(10.0, 0.6 * 0.80) - 0.05)
        d = m.trade_descriptives(t, SETTINGS, (0.6, 0.6))
        self.assertTrue(d["creditVerified"])
        self.assertAlmostEqual(d["grossCreditPts"], 0.48)          # not 0.6 x 0.48: no second multiplier
        self.assertAlmostEqual(d["netCreditPts"], 0.43)
        self.assertAlmostEqual(d["costToGrossCredit"], 10 / 48)

    def test_width_cap(self):
        t = tr(DEV[0], entryPrice=20.0, entryFill=9.95)
        d = m.trade_descriptives(t, SETTINGS, (1.0, 0.6))
        self.assertTrue(d["creditVerified"])
        self.assertAlmostEqual(d["grossCreditPts"], 10.0)

    def test_a_fill_that_does_not_match_is_not_available(self):
        t = tr(DEV[0], entryPrice=0.80, entryFill=0.75)               # unscaled fill in a 0.6 cell
        d = m.trade_descriptives(t, SETTINGS, (0.6, 1.0))
        self.assertFalse(d["creditVerified"])
        for k in ("grossCreditPts", "netCreditPts", "grossCreditUsd", "netCreditUsd", "grossCreditToWidth",
                  "netCreditToWidth", "costToGrossCredit", "costToNetCredit"):
            self.assertIsNone(d[k], k)
        self.assertEqual(d["roundTripCostUsd"], 10.0)
        s = m.summarize([d])
        self.assertEqual(s["creditAndCost"]["creditVerified"], {"true": 0, "false": 1, "unknown": 0})
        self.assertEqual(s["creditAndCost"]["grossCreditPts"]["unknown"], 1)

    def test_base_cell_credit_mismatch_stops_scoring(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d, mutate=lambda t: t.update(entryFill=0.70) if t["date"] == DEV[0] else None)
            with Patched(w.patches()):
                m.run_coverage(w.runs, Path(d, "cov"), require_clean=False)
                sha = m.m12.sha256(Path(d, "cov.json"))
                with self.assertRaisesRegex(m.InputError, "credit definition"):
                    m.run_score(w.runs, Path(d, "cov.json"), sha, Path(d, "s"), require_clean=False)
            self.assertFalse(Path(d, "s.json").exists())


class EntryEmAndDistance(unittest.TestCase):
    def test_engine_entry_em_equals_remaining_em_at_entry(self):
        # BacktestReplay: spx x vix / 100 x sqrt(max(1, minutes to the 16:00 close) / (252 x 390))
        for time in ("10:00:00", "13:55:00", "15:00:00"):
            t = tr(DEV[0], time)
            d = m.trade_descriptives(t, SETTINGS)
            self.assertTrue(d["emAgree"], time)
            self.assertAlmostEqual(d["entryEmPts"], d["remainingEmPts"], places=9)

    def test_a_different_scale_is_reported_separately_not_forced(self):
        full_day = 5000.0 * 0.2 * math.sqrt(390 / m.EM_DENOM)
        d = m.trade_descriptives(tr(DEV[0], "14:00:00", entryEmPts=full_day), SETTINGS)
        self.assertFalse(d["emAgree"])
        self.assertAlmostEqual(d["distanceToEntryEm"], 20.0 / full_day)
        self.assertAlmostEqual(d["distanceToRemainingEm"], 20.0 / d["remainingEmPts"])
        self.assertNotAlmostEqual(d["distanceToEntryEm"], d["distanceToRemainingEm"])

    def test_record_minimum_distance_and_touch_consistency(self):
        em = tr(DEV[0])["entryEmPts"]
        far = m.trade_descriptives(tr(DEV[0], maxMoveTowardShortEm=0.0, breached=False), SETTINGS)
        self.assertEqual(far["recordMinShortStrikeDistancePts"], 20.0)   # the engine clamps the move at 0
        self.assertTrue(far["recordMinDistanceAgreesWithTouch"])
        hit = m.trade_descriptives(tr(DEV[0], maxMoveTowardShortEm=25.0 / em, breached=True), SETTINGS)
        self.assertAlmostEqual(hit["recordMinShortStrikeDistancePts"], -5.0)
        self.assertTrue(hit["recordMinDistanceAgreesWithTouch"])
        odd = m.trade_descriptives(tr(DEV[0], maxMoveTowardShortEm=25.0 / em, breached=False), SETTINGS)
        self.assertFalse(odd["recordMinDistanceAgreesWithTouch"])        # reported; breached is not replaced
        self.assertFalse(odd["touchedShortStrike"])


class HoldingVersusHorizon(unittest.TestCase):
    def test_sections_are_separate(self):
        self.assertIn("distanceAt60mEm", m.SECTIONS["fixedHorizonMarketPath"][0])
        self.assertIn("nearStrikeAt60m", m.SECTIONS["fixedHorizonMarketPath"][1])
        holding = set(m.SECTIONS["holdingPeriodRisk"][0]) | set(m.SECTIONS["holdingPeriodRisk"][1])
        self.assertFalse(holding & {"distanceAt60mEm", "nearStrikeAt60m"})
        names = {k: [n for n, _ in v] for k, v in m.PATH_RATES.items()}
        self.assertEqual(names, {"holdingPeriod": ["stop", "touch"], "fixedHorizonMarketPath": ["nearStrikeAt60m"]})

    def test_rates_report_denominators_and_unknown(self):
        rem = [m.trade_descriptives(tr(DEV[0], "14:00:00", net=-60.0), SETTINGS),
               m.trade_descriptives(tr(DEV[1], "14:05:00", breached=None, distanceAt60mEm=None), SETTINGS)]
        ret = [m.trade_descriptives(tr(DEV[2], net=5.0), SETTINGS)]
        pr = m.path_risk(rem, ret)
        touch = pr["holdingPeriod"]["touch"]["removed"]
        self.assertEqual((touch["hits"], touch["known"], touch["unknown"], touch["total"]), (1, 1, 1, 2))
        near = pr["fixedHorizonMarketPath"]["nearStrikeAt60m"]["removed"]
        self.assertEqual((near["known"], near["unknown"]), (1, 1))
        none = m.path_risk([m.trade_descriptives(tr(DEV[0], "14:00:00", breached=None), SETTINGS)], ret)
        self.assertIsNone(none["holdingPeriod"]["touch"]["removed"]["rate"])   # not 0: no data is not no risk
        self.assertIsNone(none["holdingPeriod"]["touch"]["fisherP"])


class _Guarded(dict):
    """A raw record that fails on any key other than those allowed."""

    def __init__(self, raw, allowed):
        super().__init__(raw)
        self.allowed = allowed

    def __getitem__(self, k):
        if k not in self.allowed:
            raise AssertionError(f"read {k}")
        return super().__getitem__(k)

    def get(self, k, default=None):
        if k not in self.allowed:
            raise AssertionError(f"read {k}")
        return super().get(k, default)


class MetadataIsolation(unittest.TestCase):
    def run_doc(self, mutate=lambda t: None):
        return World.run("1-1", mutate)

    def test_projection_holds_only_dates(self):
        meta = m.run_metadata(self.run_doc())
        self.assertEqual(set(meta), {"dataDates", "manifest", "details"})
        self.assertEqual(set(meta["manifest"]), {"missingDates", "closedDates"})
        self.assertEqual(set(meta["details"]), set(m.DATED_LISTS))
        for k, items in meta["details"].items():
            self.assertTrue(all(set(x) == {"date"} for x in items), k)
        self.assertEqual(len(meta["details"]["trades"]), 10)

    def test_projection_reads_only_dates_of_the_raw_entries(self):
        run = self.run_doc()
        run["details"]["trades"] = [_Guarded(t, {"date"}) for t in run["details"]["trades"]]
        meta = m.run_metadata(run)                                     # no AssertionError
        self.assertEqual([x["date"] for x in meta["details"]["trades"]],
                         [t["date"] for t in World.cell_trades("1-1")])

    def test_planted_economics_do_not_change_the_metadata(self):
        plain = m.run_metadata(self.run_doc())
        planted = m.run_metadata(self.run_doc(lambda t: t.update(netPnl=-1e9, exitReason="X", entryFill=99.0)))
        self.assertEqual(plain, planted)

    def test_shared_helpers_receive_the_projection_not_the_raw_run(self):
        seen = []
        with mock.patch.object(m.m11, "_seal_problems", side_effect=lambda w, r: seen.append(r) or []), \
                mock.patch.object(m.m16, "valid_days", side_effect=lambda r: seen.append(r) or sorted(DAYS)):
            m.outcome_free_view("1-1", self.run_doc())
        self.assertEqual(len(seen), 2)
        for r in seen:
            self.assertEqual(r, m.run_metadata(self.run_doc()))
            self.assertNotIn("netPnl", json.dumps(r))

    def test_helpers_give_the_same_answer_on_the_projection(self):
        run = self.run_doc()
        run["dataDates"] = DAYS + ["2026-11-25"]
        run["details"]["dataErrors"] = [{"date": DEV[0], "reason": "x"}]
        meta = m.run_metadata(run)
        self.assertEqual(m.m16.valid_days(meta), m.m16.valid_days(run))
        self.assertEqual(m.m11._seal_problems("1-1", meta), m.m11._seal_problems("1-1", run))
        self.assertTrue(m.m11._seal_problems("1-1", meta))

    def test_coverage_view_holds_no_full_trade_record(self):
        v = m.outcome_free_view("1-1", self.run_doc())
        self.assertEqual(set(v), {"runId", "status", "scenario", "pricingHash", "sealProblems", "validDays",
                                  "trades"})
        self.assertTrue(all(type(t) is m.OutcomeFreeTrade for t in v["trades"]))

    def test_malformed_metadata_is_a_controlled_error(self):
        run = self.run_doc()
        run["details"]["dataErrors"] = "oops"
        with self.assertRaises(m.InputError):
            m.run_metadata(run)
        run["details"]["dataErrors"] = [3]
        with self.assertRaises(m.InputError):
            m.run_metadata(run)


class TradeRecordVerification(unittest.TestCase):
    def test_exit_time_needs_no_grid_but_must_lie_in_entry_to_1600(self):
        ok = [tr(DEV[0], exitTime="15:47:30"), tr(DEV[1], exitTime="16:00:00"), tr(DEV[2], "14:00:00",
                                                                                     exitTime="14:00:00")]
        self.assertEqual(m.resolved_problems("1-1", ok), [])
        bad = [tr(DEV[0], "14:00:00", exitTime="13:59:59"), tr(DEV[1], exitTime="16:00:01"),
               tr(DEV[2], exitTime="later")]
        self.assertEqual(len(m.resolved_problems("1-1", bad)), 3)

    def test_an_exit_date_field_must_equal_the_trade_date(self):
        self.assertEqual(m.resolved_problems("1-1", [tr(DEV[0], exitDate=DEV[0])]), [])
        self.assertEqual(len(m.resolved_problems("1-1", [tr(DEV[0], exitDate=DEV[1])])), 1)

    def test_illegal_entry_time_names_the_trade(self):
        views = World.views(lambda t: t.update(entryTime="10:02:00") if t["date"] == DEV[0] else None)
        with mock.patch.object(m, "EXPECTED_TRADES", 10), mock.patch.object(m, "EXPECTED_DAYS", 12):
            probs = m.view_problems(views)
        hit = [x for x in probs if "10:02:00" in x and "grid" in x]
        self.assertEqual(len(hit), 4)                                  # once per cell
        self.assertIn(f"1-1 {DEV[0]} CALL '10:02:00' short 5020.0 long 5030.0", hit[0])


if __name__ == "__main__":
    unittest.main()
