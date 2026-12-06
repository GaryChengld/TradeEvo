"""Synthetic tests for scripts/e008-score.py (E008 scoring and classification). No real run file is read."""
import copy
import importlib.util
import unittest
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("e008_score", HERE / "e008-score.py")
s = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s)

CELLS = s.CELLS
BASE = s.BASE
P3 = s.PERIODS3
SETTINGS = {"slippage": 0.05, "commission": 0, "stopLossMultiple": 2.0, "width": 10}


def stats(a=18.5, d=range(20), c=range(20), a_dd=5, d_dd=range(20), c_dd=range(20), cells=None, per=None):
    """Synthetic classification input: the same values in every period and cell unless overridden.
    per: {(cell, period): {"a": .., "a_dd": .., "d": [...], "d_dd": [...], "c": [...]}}"""
    out = {}
    for cell in cells or CELLS:
        out[cell] = {"A": {}, "C": {}, "D": {}}
        for p in P3:
            o = (per or {}).get((cell, p), {})
            out[cell]["A"][p] = {"total": F(str(o.get("a", a))), "dd": F(str(o.get("a_dd", a_dd)))}
            out[cell]["D"][p] = {"totals": [F(str(v)) for v in o.get("d", d)],
                                 "dds": [F(str(v)) for v in o.get("d_dd", d_dd)]}
            out[cell]["C"][p] = {"totals": [F(str(v)) for v in o.get("c", c)],
                                 "dds": [F(str(v)) for v in o.get("c_dd", c_dd)]}
    return out


def label(st, **kw):
    return s.classify(st, **kw)["class"]


class Rank(unittest.TestCase):
    def test_rank_counts_ties_as_half_with_the_tolerance(self):
        vals = [F(v) for v in range(20)]
        self.assertEqual(s.rank(F(37, 2), vals)["rank"], F(19, 20))
        self.assertEqual(s.rank(F(18), vals)["rank"], F(37, 40))
        r = s.rank(F(5), [F(5) + F(1, 10 ** 6), F(5) - F(1, 10 ** 6), F(5) + F(2, 10 ** 6), F(3)])
        self.assertEqual((r["below"], r["ties"]), (1, 2))
        self.assertEqual(r["exceedance"], F(3, 4))
        self.assertEqual(r["tailProportion"], F(4, 5))

    def test_all_identical_seeds(self):
        self.assertEqual(s.rank(F(3), [F(3)] * 10)["rank"], F(1, 2))
        self.assertEqual(s.rank(F(4), [F(3)] * 10)["rank"], 1)

    def test_money_is_exact(self):
        self.assertEqual(s.money(0.1) + s.money(0.2), F(3, 10))
        with self.assertRaises(s.rp.Stop):
            s.money(None)
        with self.assertRaises(s.rp.Stop):
            s.money(float("nan"))

    def test_max_drawdown_from_zero_in_day_order(self):
        self.assertEqual(s.max_drawdown([F(-5), F(10), F(-3), F(-4), F(2)]), F(7))
        self.assertEqual(s.max_drawdown([F(1), F(2)]), 0)


class Classification(unittest.TestCase):
    def test_positive_at_its_boundaries(self):
        self.assertEqual(label(stats()), "POSITIVE INFORMATION VALUE")
        st = stats(a_dd=s.rp.quantile7([F(v) for v in range(20)], F(95, 100)))   # DD == P95 passes (<=)
        self.assertEqual(label(st), "POSITIVE INFORMATION VALUE")

    def test_positive_fails_one_condition_at_a_time_and_becomes_mixed(self):
        cases = {
            "P1": stats(a=18),                                                 # R = 0.925
            "P2": stats(per={(BASE, "development"): {"a": 9.5}}),              # == D median: not strictly greater
            "P4": stats(a_dd=F("18.05") + F(2, 10 ** 6)),                      # DD > P95 beyond the tolerance
            "P5": stats(c=[18.5] * 20),                                        # R_C = 0.5 exactly: not > 0.5
        }
        for name, st in cases.items():
            r = s.classify(st)
            self.assertNotEqual(r["class"], "POSITIVE INFORMATION VALUE", name)
            self.assertFalse(r["checks"][name], name)
        self.assertEqual(label(cases["P2"]), "MIXED / INCONCLUSIVE")
        self.assertEqual(label(cases["P4"]), "MIXED / INCONCLUSIVE")
        self.assertEqual(label(cases["P5"]), "MIXED / INCONCLUSIVE")
        self.assertEqual(label(cases["P1"]), "NO DEMONSTRATED INFORMATION VALUE")

    def test_three_of_four_cells_with_the_base_cell(self):
        low = {(c, "combined"): {"a": 9.5} for c in CELLS[2:]}
        r = s.classify(stats(per=low))
        self.assertFalse(r["checks"]["P3"])
        self.assertEqual(r["class"], "MIXED / INCONCLUSIVE")
        one = {(CELLS[3], "combined"): {"a": 9.5}}
        self.assertTrue(s.classify(stats(per=one))["checks"]["P3"])

    def test_negative_economic_at_its_boundaries(self):
        st = stats(a=0.5, a_dd=F("0.95"), c=[v + 1 for v in range(20)])   # R_D = 0.05, DD == P5, R_C < 0.5
        r = s.classify(st)
        self.assertEqual(r["class"], "POTENTIALLY NEGATIVE INFORMATION VALUE", r["checks"])
        self.assertEqual(r["subtype"], "NEGATIVE ECONOMIC EVIDENCE")
        st = stats(a=0.5, a_dd=F("0.95") - F(2, 10 ** 6), c=[v + 1 for v in range(20)])   # DD < P5
        self.assertEqual(label(st), "MIXED / INCONCLUSIVE")
        st = stats(a=0.5, a_dd=1, c=[0.5] * 20)                                            # R_C == 0.5
        self.assertEqual(label(st), "MIXED / INCONCLUSIVE")

    def test_negative_risk(self):
        per = {(BASE, p): {"a_dd": 30} for p in P3}
        st = stats(a=4.5, per=per)                                    # R_D = 0.25 (inclusive), DD > P95, > medians
        r = s.classify(st)
        self.assertEqual(r["class"], "POTENTIALLY NEGATIVE INFORMATION VALUE")
        self.assertEqual(r["subtype"], "NEGATIVE RISK EVIDENCE")
        per[(BASE, "reference")] = {"a_dd": 9.5}                      # reference DD == median: not strictly greater
        self.assertEqual(label(stats(a=4.5, per=per)), "MIXED / INCONCLUSIVE")
        st = stats(a=4.5, a_dd=F("18.05"))                            # DD == P95: no risk condition, middle rank
        self.assertEqual(label(st), "NO DEMONSTRATED INFORMATION VALUE")

    def test_mixed_triggers(self):
        per = {(BASE, "development"): {"a": 19.5}, (BASE, "reference"): {"a": 0.2}}
        r = s.classify(stats(a=9.5, per=per))
        self.assertEqual(r["class"], "MIXED / INCONCLUSIVE")
        self.assertIn("M2", r["mixedTriggers"])
        r = s.classify(stats(c=[100] * 20))
        self.assertIn("M3", r["mixedTriggers"])
        self.assertIn("M1", r["mixedTriggers"])
        r = s.classify(stats(a=9.5, a_dd=0))
        self.assertEqual(r["mixedTriggers"], ["M4"])
        # a drawdown beyond P5 with a rank outside [0.25, 0.75] and outside the tails is no MIXED trigger
        self.assertEqual(label(stats(a=17, a_dd=0)), "NO DEMONSTRATED INFORMATION VALUE")

    def test_no_demonstrated_value_and_identical_seeds(self):
        self.assertEqual(label(stats(a=9.5, a_dd=9.5)), "NO DEMONSTRATED INFORMATION VALUE")
        st = stats(a=7, d=[7] * 20, c=[7] * 20, a_dd=3, d_dd=[3] * 20, c_dd=[3] * 20)
        self.assertEqual(label(st), "NO DEMONSTRATED INFORMATION VALUE")

    def test_stop_and_incomplete_runs_get_no_classification(self):
        r = s.classify(stats(), stops=["parity P4: C0003 differs"])
        self.assertEqual(r["class"], "STOP")
        self.assertNotIn("checks", r)
        r = s.classify(stats(), complete=False)
        self.assertEqual(r["class"], "STOP")
        self.assertIn("incomplete", r["reasons"][0])

    def test_insufficient_reach_is_reported_next_to_the_label(self):
        r = s.classify(stats(), insufficient_reach={"flag": True, "facts": {"decisionBinding": 3}})
        self.assertEqual(r["class"], "POSITIVE INFORMATION VALUE")
        self.assertTrue(r["insufficientReach"]["flag"])


def tr(date, time="10:00", side="CALL", net=10.0, reason="TAKE_PROFIT", fill=0.75, exit_fill=None, hold=60, **kw):
    short = 5050.0 if side == "CALL" else 4950.0
    t = {"date": date, "entryTime": time + ":00", "side": side, "shortStrike": short,
         "longStrike": short + (10 if side == "CALL" else -10), "entryPrice": fill + 0.05, "entryFill": fill,
         "exitTime": "11:00:00", "exitFill": exit_fill if exit_fill is not None else fill - net / 100,
         "exitReason": reason, "netPnl": net, "holdMinutes": hold, "callScore": 6, "putScore": 4,
         "ruleResults": {"x": "TRUE"}, "spxAtEntry": 5000.0, "entryEmPts": 25.0, "distanceAt30mEm": 1.5,
         "distanceAt60mEm": 0.4, "horizonMaePts": 12.0, "horizonBreached": False, "nearShortBarCount": 0,
         "maxMoveTowardShortEm": 0.8, "breached": False}
    t.update(kw)
    return t


DAYS = {"development": ["2020-01-02", "2020-01-03", "2020-01-06"], "reference": ["2020-02-03", "2020-02-04"]}
ALL = DAYS["development"] + DAYS["reference"]


class Metrics(unittest.TestCase):
    def test_daily_economics_and_stops(self):
        trades = [tr(ALL[0], net=20), tr(ALL[1], net=-160, reason="STOP_LOSS", fill=0.75, exit_fill=2.35, hold=5),
                  tr(ALL[3], net=10, side="PUT")]
        m = s.run_metrics(trades, DAYS, SETTINGS)["combined"]
        self.assertEqual(m["days"], 5)
        self.assertEqual(m["total"], -130)
        self.assertAlmostEqual(m["meanDaily"], -26)
        self.assertEqual(m["trades"], 3)
        self.assertEqual(m["maxDrawdown"], 160)
        self.assertEqual(m["maxTradeLoss"], -160)
        self.assertEqual(m["sides"], {"CALL": 2, "PUT": 1})
        st = m["stops"]
        self.assertEqual((st["count"], st["first5"], st["first10"]), (1, 1, 1))
        # exit mark 2.30 vs stop level 1.50: overshoot (2.30 - 1.50) x 100 = 80
        self.assertAlmostEqual(st["overshootGross"], 80)
        self.assertAlmostEqual(st["theoreticalLossAtThreshold"], (1.5 + 0.05 - 0.75) * 100)
        self.assertAlmostEqual(st["observedLoss"], 160)
        self.assertAlmostEqual(st["overshootPerDay"], 16)

    def test_path_risk_separates_fixed_horizon_from_holding_period_and_counts_unknown(self):
        trades = [tr(ALL[0]), tr(ALL[1], distanceAt60mEm=None, horizonBreached=None, breached=True)]
        p = s.run_metrics(trades, DAYS, SETTINGS)["combined"]["path"]
        self.assertEqual(p["fixed60"]["distanceAt60mEm"]["n"], 1)
        self.assertEqual(p["fixed60"]["distanceAt60mEm"]["missing"], 1)
        self.assertEqual(p["fixed60"]["nearStrike60"], {"true": 1, "false": 0, "unknown": 1})
        self.assertEqual(p["horizon"]["horizonBreached"], {"true": 0, "false": 1, "unknown": 1})
        self.assertEqual(p["holding"]["breached"], {"true": 1, "false": 1, "unknown": 0})
        self.assertEqual(p["pricingDependent"], ["holding"])
        self.assertAlmostEqual(p["entry"]["initialDistancePts"]["mean"], 50)

    def test_periods_and_combined_drawdown_are_recomputed(self):
        trades = [tr(ALL[2], net=-50), tr(ALL[3], net=-50)]
        m = s.run_metrics(trades, DAYS, SETTINGS)
        self.assertEqual(m["development"]["maxDrawdown"], 50)
        self.assertEqual(m["reference"]["maxDrawdown"], 50)
        self.assertEqual(m["combined"]["maxDrawdown"], 100)

    def test_two_trades_a_day_or_outside_the_days_stop(self):
        with self.assertRaises(s.rp.Stop):
            s.run_metrics([tr(ALL[0]), tr(ALL[0], time="11:00")], DAYS, SETTINGS)
        with self.assertRaises(s.rp.Stop):
            s.run_metrics([tr("2019-12-31")], DAYS, SETTINGS)


class Parity(unittest.TestCase):
    def test_the_cache_keeps_one_record_per_identity_and_all_seed_metadata(self):
        a = tr(ALL[0])
        b = dict(a, callScore=7, ruleResults={"x": "FALSE"})        # seed-specific fields may differ
        cache = s.trade_cache({"C0000": [a], "C0001": [b], "D0000": [tr(ALL[1])]})
        self.assertEqual(len(cache["records"]), 2)
        self.assertEqual(cache["seedMeta"]["C0001"][ALL[0]]["callScore"], 7)
        self.assertEqual(cache["seedMeta"]["C0000"][ALL[0]]["callScore"], 6)
        self.assertEqual(cache["identities"]["C0001"], {ALL[0]: s.identity(a)})

    def test_a_recurring_identity_with_a_different_outcome_stops(self):
        a = tr(ALL[0])
        with self.assertRaises(s.rp.Stop) as e:
            s.trade_cache({"C0000": [a], "C0001": [dict(a, exitFill=0.6)]})
        self.assertIn("exitFill", str(e.exception))

    def test_cells_must_share_identities_and_the_replay_must_match(self):
        ids = {"C0000": {ALL[0]: ("10:00:00", "CALL", 5050.0, 5060.0), ALL[1]: None}}
        s.check_cells({c: copy.deepcopy(ids) for c in CELLS})
        bad = {c: copy.deepcopy(ids) for c in CELLS}
        bad[CELLS[2]]["C0000"][ALL[1]] = ("10:05:00", "PUT", 4950.0, 4940.0)
        with self.assertRaises(s.rp.Stop):
            s.check_cells(bad)
        s.check_replay(ids, ids)
        with self.assertRaises(s.rp.Stop):
            s.check_replay(ids, {"C0000": {ALL[0]: None, ALL[1]: None}})

    def test_seed_completeness(self):
        exp = {"C": ["C0000", "C0001"], "D": ["D0000"]}
        self.assertEqual(s.missing_seeds({"C": {"C0000": [], "C0001": []}, "D": {"D0000": []}}, exp), [])
        self.assertEqual(s.missing_seeds({"C": {"C0000": []}, "D": {"D0000": []}}, exp), ["C:C0001"])
        self.assertEqual(s.missing_seeds({"C": {"C0000": [], "C0001": [], "C9": []}, "D": {"D0000": []}}, exp),
                         ["C:unexpected C9"])


class Decomposition(unittest.TestCase):
    def test_parts_sum_to_the_total_difference(self):
        a = [tr(ALL[0], net=20), tr(ALL[1], net=-30), tr(ALL[2], time="10:30", net=5), tr(ALL[4], net=7)]
        b = [tr(ALL[1], time="11:00", net=12), tr(ALL[2], time="10:00", net=-8), tr(ALL[3], net=4),
             tr(ALL[4], net=7)]
        binding = {ALL[0]: True, ALL[1]: True, ALL[2]: False, ALL[4]: False}
        d = s.decomposition(a, b, binding, DAYS)
        self.assertEqual(d["categories"]["REMOVED"], {"days": 1, "net": -20})
        self.assertEqual(d["categories"]["LATER"], {"days": 1, "net": 42})
        self.assertEqual(d["categories"]["EARLIER"], {"days": 1, "net": -13})
        self.assertEqual(d["categories"]["ADDED"], {"days": 1, "net": 4})
        self.assertEqual(d["filterEffect"], -(20 - 30))           # removing both binding trades
        self.assertEqual(d["reselectionEffect"], 12 + (-8 - 5) + 4)
        self.assertEqual(d["filterEffect"] + d["reselectionEffect"], d["totalDifference"])
        self.assertEqual(d["filterOnly"]["addDependent"], {"trades": 2, "net": -10})
        self.assertEqual(d["filterOnly"]["addIndependent"], {"trades": 2, "net": 12})

    def test_a_removed_trade_that_was_not_binding_stops(self):
        with self.assertRaises(s.rp.Stop):
            s.decomposition([tr(ALL[0])], [], {ALL[0]: False}, DAYS)

    def test_a_non_binding_trade_replaced_by_an_earlier_open_is_reselection(self):
        a = [tr(ALL[0], time="10:30", net=5), tr(ALL[1], net=-30)]
        b = [tr(ALL[0], time="10:00", net=-8)]
        d = s.decomposition(a, b, {ALL[0]: False, ALL[1]: True}, DAYS)
        self.assertEqual(d["filterEffect"], 30)                        # F - A: only the binding trade is removed
        self.assertEqual(d["reselectionEffect"], -8 - 5)               # B - F
        self.assertEqual(d["filterEffect"] + d["reselectionEffect"], d["totalDifference"])
        t = d["v3TradeTransitions"]
        self.assertEqual(t["notBinding"]["identityDisappeared"], 1)
        self.assertEqual(t["notBinding"]["replacedByEarlierOpen"], 1)
        self.assertEqual(t["notBinding"]["dayBecameNoTrade"], 0)
        self.assertEqual(t["binding"]["dayBecameNoTrade"], 1)
        self.assertEqual(d["definitions"]["filterEffect"], "F - A")

    def test_a_non_binding_trade_replaced_by_a_later_or_same_time_open_stops(self):
        for time in ("11:00", "10:30"):
            with self.assertRaises(s.rp.Stop):
                s.decomposition([tr(ALL[0], time="10:30")], [tr(ALL[0], time=time, side="PUT")], {ALL[0]: False},
                                DAYS)


class RequiredMetrics(unittest.TestCase):
    def inputs(self, net):
        seeds = {"C": ["C0000", "C0001"], "D": ["D0000", "D0001"]}
        settings = {"slippage": 0.05, "stopLossMultiple": 2.0, "commission": 0.65}
        runs = {c: {"A": [tr(ALL[0], net=net, exit_fill=0.6)], "B": [], "C": {k: [] for k in seeds["C"]},
                    "D": {k: [] for k in seeds["D"]}} for c in CELLS}
        return {"periods": DAYS, "settings": {c: settings for c in CELLS}, "runs": runs, "expectedSeeds": seeds,
                "binding": {ALL[0]: True}, "stops": [], "insufficientReach": None}

    def test_a_missing_or_non_finite_required_metric_is_a_stop_not_a_label(self):
        self.assertNotEqual(s.score(self.inputs(10.0))["classification"]["class"], "STOP")
        for bad in (float("nan"), float("inf"), None, "12"):
            rec = s.score(self.inputs(bad))
            self.assertEqual(rec["classification"]["class"], "STOP", bad)
            self.assertIn("required metric", " ".join(rec["classification"]["reasons"]))
            self.assertNotIn("ranks", rec)

    def test_period_frequency_bands_use_their_own_v3_counts(self):
        rec = s.score(self.inputs(10.0))
        fb = rec["distributions"][BASE]["D"]["frequencyBand"]
        self.assertEqual(fb["byPeriod"]["development"]["v3Trades"], 1)
        self.assertEqual(fb["byPeriod"]["reference"]["v3Trades"], 0)
        self.assertEqual(fb["byPeriod"]["reference"]["band"], [0, 0])


class Reading(unittest.TestCase):
    def test_arm_b_reading_and_practical_deltas(self):
        a = {c: [tr(ALL[0], net=10), tr(ALL[3], net=10)] for c in CELLS}
        b = {c: [tr(ALL[0], net=12), tr(ALL[3], net=11)] for c in CELLS}
        r = s.arm_b_reading(a, b, DAYS)
        self.assertEqual(r["reading"], "REMOVAL BETTER")
        b[BASE] = [tr(ALL[0], net=12), tr(ALL[3], net=10)]
        self.assertEqual(s.arm_b_reading(a, b, DAYS)["reading"], "NOT DISTINGUISHED")
        st = stats(a=10, d=[0, 10, 20], c=[5, 5, 5])
        p = s.practical(st, {"development": 3, "reference": 2, "combined": 5})
        self.assertEqual(p[BASE]["combined"]["D"]["cumulativeVsMean"], 0)
        self.assertEqual(p[BASE]["combined"]["C"]["perDayVsMedian"], 1)
        self.assertIn("reference only", p["note"])

    def test_frequency_band(self):
        self.assertEqual(s.frequency_band(111), (106, 116))
        self.assertEqual(s.frequency_band(100), (95, 105))


if __name__ == "__main__":
    unittest.main()
