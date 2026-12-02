import importlib.util
import math
import unittest
from fractions import Fraction
from pathlib import Path

SCRIPTS = Path(__file__).parent


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m = _load("d014_strike_selection", "d014-strike-selection.py")
d10 = m.d10

TIME = {"open": "09:30", "expiration": "16:00", "tradingDaysPerYear": 252, "sessionMinutes": 390}
PARAMS = {"ivMultiplier": 0.42, "vixRef": 20, "multiplierMin": 0.35, "multiplierMax": 1.0, "timeSlope": 0.35,
          "putSkew": 0.23, "callSkew": 0.0, "skew": 0.0, "rate": 0.0, "dividend": 0.0}
TIME2 = {"open": "09:00", "expiration": "15:00", "tradingDaysPerYear": 250, "sessionMinutes": 300}
PARAMS2 = {"ivMultiplier": 0.5, "vixRef": 0, "multiplierMin": 0.35, "multiplierMax": 1.0, "timeSlope": 0.2,
           "putSkew": 0.3, "callSkew": 0.1, "skew": 0.1, "rate": 0.05, "dividend": 0.02}
EPS = 1e-10


def N(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def hand_bs(s, k, sig, years, r, q, call):
    """Textbook Black-Scholes with rate and dividend: (price, delta). Independent of the port."""
    d1 = (math.log(s / k) + (r - q + sig * sig / 2) * years) / (sig * math.sqrt(years))
    d2 = d1 - sig * math.sqrt(years)
    if call:
        return s * math.exp(-q * years) * N(d1) - k * math.exp(-r * years) * N(d2), math.exp(-q * years) * N(d1)
    return (k * math.exp(-r * years) * N(-d2) - s * math.exp(-q * years) * N(-d1),
            math.exp(-q * years) * (N(d1) - 1))


class PricerTest(unittest.TestCase):

    def test_shipped_call_at_noon(self):
        years = 240 / (252 * 390)
        sig = 0.20 * 0.42 * (1 + 0.35 * 240 / 390)  # m = 0.42 * 20/20; call above spot: callSkew 0, skew 0
        want = hand_bs(6000, 6050, sig, years, 0, 0, True)
        got = m.option(TIME, PARAMS, 6000.0, 6050.0, 20.0, "12:00:00", True)
        self.assertAlmostEqual(got[0], want[0], delta=EPS)
        self.assertAlmostEqual(got[1], want[1], delta=EPS)

    def test_shipped_put_skew_below_spot(self):
        years = 240 / (252 * 390)
        z = math.log(5950 / 6000) / (0.20 * math.sqrt(years))
        sig = 0.20 * 0.42 * (1 + 0.35 * 240 / 390) * (1 - 0.23 * z)
        want = hand_bs(6000, 5950, sig, years, 0, 0, False)
        got = m.option(TIME, PARAMS, 6000.0, 5950.0, 20.0, "12:00", False)
        self.assertAlmostEqual(got[0], want[0], delta=EPS)
        self.assertAlmostEqual(got[1], want[1], delta=EPS)

    def test_non_default_parameters(self):
        years = 180 / (250 * 300)  # 12:00 to a 15:00 expiration, 250 x 300-minute days
        for k, call in ((6060.0, True), (5940.0, False)):
            z = math.log(k / 6000) / (0.18 * math.sqrt(years))
            zs = 1 + 0.1 * z if z >= 0 else 1 - 0.3 * z
            sig = 0.18 * 0.5 * (1 + 0.1 * abs(k / 6000 - 1) * 100) * (1 + 0.2 * 180 / 300) * zs  # vixRef 0: m = 0.5
            want = hand_bs(6000, k, sig, years, 0.05, 0.02, call)
            got = m.option(TIME2, PARAMS2, 6000.0, k, 18.0, "12:00", call)
            self.assertAlmostEqual(got[0], want[0], delta=EPS, msg=f"price {k}")
            self.assertAlmostEqual(got[1], want[1], delta=EPS, msg=f"delta {k}")  # includes e^(-q*years)

    def test_multiplier_clip_at_low_vix(self):
        years = 240 / (252 * 390)
        sig = 0.14 * 0.35 * (1 + 0.35 * 240 / 390)  # 0.42 * 14/20 = 0.294 is clipped up to multiplierMin 0.35
        want = hand_bs(6000, 6040, sig, years, 0, 0, True)
        got = m.option(TIME, PARAMS, 6000.0, 6040.0, 14.0, "12:00", True)
        self.assertAlmostEqual(got[0], want[0], delta=EPS)
        self.assertAlmostEqual(got[1], want[1], delta=EPS)

    def test_zero_sigma_gives_forward_bound_and_carry_step(self):
        p = dict(PARAMS2, ivMultiplier=0.0)  # vixRef 0: m = 0, so sigma = 0
        years = 180 / (250 * 300)
        carry, disc = math.exp(-0.02 * years), math.exp(-0.05 * years)
        price, delta = m.option(TIME2, p, 6000.0, 5900.0, 18.0, "12:00", True)
        self.assertAlmostEqual(price, max(6000 * carry - 5900 * disc, 0), delta=EPS)
        self.assertAlmostEqual(delta, carry * 1, delta=EPS)
        price, delta = m.option(TIME2, p, 6000.0, 6100.0, 18.0, "12:00", True)
        self.assertEqual((price, delta), (0.0, 0.0))

    def test_minutes_left(self):
        self.assertEqual(m.minutes_left(TIME2, "08:50"), 360.0)  # before the open: priced like the open
        self.assertEqual(m.minutes_left(TIME, "15:59:30"), 0.5)
        self.assertEqual(m.minutes_left(TIME, "16:00"), 0.0)
        self.assertEqual(m.minutes_left(TIME, "16:10"), 0.0)

    def test_at_expiry_is_intrinsic(self):
        self.assertEqual(m.option(TIME, PARAMS, 6000.0, 5990.0, 20.0, "16:00", True), (10.0, 1))
        self.assertEqual(m.option(TIME, PARAMS, 6000.0, 6010.0, 20.0, "16:00", True), (0.0, 0))
        self.assertEqual(m.option(TIME, PARAMS, 6000.0, 6010.0, 20.0, "16:00", False), (10.0, -1))

    def test_spread_clamped_to_width(self):
        self.assertEqual(m.spread(TIME, PARAMS, 6000.0, 20.0, "16:00", True, 5900.0, 10.0), 10.0)
        self.assertEqual(m.spread(TIME, PARAMS, 6000.0, 20.0, "16:00", True, 6100.0, 10.0), 0.0)
        mid = m.spread(TIME, PARAMS, 6000.0, 20.0, "12:00", True, 6050.0, 10.0)
        want = (m.option(TIME, PARAMS, 6000.0, 6050.0, 20.0, "12:00", True)[0]
                - m.option(TIME, PARAMS, 6000.0, 6060.0, 20.0, "12:00", True)[0])
        self.assertAlmostEqual(mid, want, delta=EPS)


def pricing_run(trace=None, trades=None, slippage=0.05):
    return {"runId": "run-t", "strategy": {"settings": {"slippage": slippage, "width": 10}},
            "manifest": {"assumptions": {"pricing": {"model": "black-scholes", "time": TIME, "params": PARAMS}}},
            "details": {"trace": trace or [], "trades": trades or []}}


def candidate(side, short, spx=6000.0, vix=20.0, time="10:00:00"):
    call = side == "call"
    long = short + 10 if call else short - 10
    return {"direction": "BEAR_CALL" if call else "BULL_PUT", "shortStrike": short, "longStrike": long,
            "price": m.spread(TIME, PARAMS, spx, vix, time, call, short, 10.0),
            "shortDelta": m.option(TIME, PARAMS, spx, short, vix, time, call)[1]}


def open_row(date="2026-08-04", time="10:00:00", side="call", short=6050.0):
    c = candidate(side, short)
    other = candidate("put" if side == "call" else "call", 5950.0 if side == "call" else 6050.0)
    return {"date": date, "time": time, "decision": "OPEN", "side": side.upper(), "facts": {"spx": 6000.0, "vix": 20.0},
            "candidate": dict(c), "candidates": {side: c, ("put" if side == "call" else "call"): other}}


def s_trade(row, side="CALL"):
    c = row["candidate"]
    return {"date": row["date"], "entryTime": row["time"], "side": side, "shortStrike": c["shortStrike"],
            "longStrike": c["longStrike"], "entryPrice": c["price"], "entryFill": c["price"] - 0.05,
            "shortDelta": c["shortDelta"], "spxAtEntry": 6000.0, "vixAtEntry": 20.0}


class ParityTest(unittest.TestCase):

    def test_pricer_parity(self):
        row = open_row()
        self.assertEqual(m.pricer_parity_problems(pricing_run([row])), [])
        row["candidates"]["call"]["price"] += 1e-6
        self.assertEqual(len(m.pricer_parity_problems(pricing_run([row]))), 1)

    def test_pricer_parity_counts_and_missing_inputs(self):
        row = open_row()
        problems, checked = m.pricer_parity(pricing_run([row]))
        self.assertEqual((problems, checked), ([], 2))
        row["facts"] = {"spx": 6000.0}  # candidates present, VIX missing: a failure, not a skip
        problems, checked = m.pricer_parity(pricing_run([row]))
        self.assertEqual((len(problems), checked), (1, 0))
        quiet = {"date": "2026-08-04", "time": "10:05:00", "facts": {}, "candidates": {}}  # no candidates: nothing
        self.assertEqual(m.pricer_parity(pricing_run([quiet])), ([], 0))

    def test_s_parity_ok(self):
        row = open_row()
        run = pricing_run([row], [s_trade(row)])
        time, params = m.pricing_of(run)
        self.assertEqual(m.s_parity_problems(run, time, params, 0.05), [])

    def test_s_parity_failures(self):
        cases = {
            "long": lambda t, r: t.update(longStrike=t["longStrike"] + 5),
            "price": lambda t, r: t.update(entryPrice=t["entryPrice"] + 0.01),
            "fill": lambda t, r: t.update(entryFill=t["entryPrice"]),
            "spxAtEntry": lambda t, r: t.update(spxAtEntry=6001.0),
            "no facts": lambda t, r: r[0].update(facts={}),
            "two rows": lambda t, r: r.append(dict(r[0])),
            "no row": lambda t, r: r.clear(),
        }
        for name, change in cases.items():
            row = open_row()
            trace = [row]
            trade = s_trade(row)
            change(trade, trace)
            run = pricing_run(trace, [trade])
            time, params = m.pricing_of(run)
            self.assertEqual(len(m.s_parity_problems(run, time, params, 0.05)), 1, name)


def trade(date, side, short, wall, spx=6000.0, vix=20.0, time="10:00:00"):
    key = "callWall" if side == "CALL" else "putWall"
    return {"date": date, "entryTime": time, "side": side, "shortStrike": short,
            "longStrike": short + 10 if side == "CALL" else short - 10, "spxAtEntry": spx, "vixAtEntry": vix,
            "entryFacts": {key: wall, "spx": spx, "vix": vix}}


class GroupTest(unittest.TestCase):

    def test_group_and_tie(self):
        self.assertEqual(m.group(trade("2026-08-04", "CALL", 6050.0, 6050.0)), "beyond")  # tie
        self.assertEqual(m.group(trade("2026-08-04", "CALL", 6050.0, 6040.0)), "beyond")
        self.assertEqual(m.group(trade("2026-08-04", "CALL", 6050.0, 6060.0)), "inside")
        self.assertEqual(m.group(trade("2026-08-04", "PUT", 5950.0, 5950.0)), "beyond")  # tie
        self.assertEqual(m.group(trade("2026-08-04", "PUT", 5950.0, 5960.0)), "beyond")
        self.assertEqual(m.group(trade("2026-08-04", "PUT", 5950.0, 5940.0)), "inside")
        self.assertIsNone(m.group(trade("2026-08-04", "PUT", 5950.0, None)))

    def test_far_side(self):
        self.assertTrue(m.far_side(trade("2026-08-04", "CALL", 6050.0, 5990.0)))   # call wall below spot
        self.assertFalse(m.far_side(trade("2026-08-04", "CALL", 6050.0, 6020.0)))
        self.assertTrue(m.far_side(trade("2026-08-04", "PUT", 5950.0, 6010.0)))    # put wall above spot
        self.assertFalse(m.far_side(trade("2026-08-04", "PUT", 5950.0, 5980.0)))

    def test_w_strike(self):
        self.assertEqual(m.w_strike(trade("2026-08-04", "CALL", 6050.0, 6060.0)), 6055.0)  # inside: farther
        self.assertEqual(m.w_strike(trade("2026-08-04", "CALL", 6050.0, 6040.0)), 6045.0)  # beyond: closer
        self.assertEqual(m.w_strike(trade("2026-08-04", "PUT", 5950.0, 5940.0)), 5945.0)   # inside: farther
        self.assertEqual(m.w_strike(trade("2026-08-04", "PUT", 5950.0, 5960.0)), 5955.0)   # beyond: closer
        self.assertEqual(m.w_strike(trade("2026-08-04", "PUT", 5950.0, None)), 5950.0)     # no wall: S kept


def binding_fixture():
    trades = [trade("2026-08-04", "CALL", 6050.0, 6060.0), trade("2026-08-05", "CALL", 6050.0, 6050.0),
              trade("2026-08-06", "PUT", 5950.0, 6010.0), trade("2026-08-07", "PUT", 5950.0, 5940.0),
              trade("2026-09-02", "CALL", 6050.0, 6045.0)]
    run = pricing_run(trades=trades)
    return run, m.entry_rows(run, TIME, PARAMS)


class BindingTest(unittest.TestCase):

    def test_entry_rows(self):
        run, rows = binding_fixture()
        r = rows[0]
        self.assertEqual((r["period"], r["side"], r["group"], r["S"], r["W"]), ("dev", "CALL", "inside", 6050.0, 6055.0))
        self.assertAlmostEqual(r["creditS"], m.spread(TIME, PARAMS, 6000.0, 20.0, "10:00:00", True, 6050.0, 10.0))
        self.assertAlmostEqual(r["creditW"], m.spread(TIME, PARAMS, 6000.0, 20.0, "10:00:00", True, 6055.0, 10.0))
        self.assertEqual(r["creditOut"], r["creditW"])
        self.assertTrue(rows[1]["tie"])
        self.assertTrue(rows[2]["far"])
        self.assertTrue(rows[4]["crosses"] is False)  # 6050 -> 6045 against a 6045 wall: still beyond

    def test_crossing(self):
        run = pricing_run(trades=[trade("2026-08-04", "CALL", 6050.0, 6052.0)])  # inside; W 6055 is beyond
        self.assertTrue(m.entry_rows(run, TIME, PARAMS)[0]["crosses"])

    def test_binding_counts(self):
        run, rows = binding_fixture()
        b = m.binding(rows, 0.05)
        self.assertEqual(b["groups"][("dev", "CALL")], {"inside": 1, "beyond": 1})
        self.assertEqual(b["groups"][("dev", "PUT")], {"inside": 1, "beyond": 1})
        self.assertEqual(b["combined"]["ref"], {"inside": 0, "beyond": 1})
        self.assertEqual(b["far"][("dev", "PUT")], 1)
        self.assertEqual(b["ties"][("dev", "CALL")], 1)
        self.assertFalse(b["referenceThresholdMet"])
        self.assertTrue(b["allTradable"])
        self.assertEqual(b["noWall"], 0)

    def test_null_keeps_cell_counts_and_is_reproducible(self):
        run, rows = binding_fixture()
        a = m.null_assignments(rows, 50, 20261202)
        self.assertEqual(a, m.null_assignments(rows, 50, 20261202))
        w = [m.w_shift(r) for r in rows]
        for draw in a:
            for cell in (("dev", "CALL"), ("dev", "PUT"), ("ref", "CALL")):
                idx = [i for i, r in enumerate(rows) if (r["period"], r["side"]) == cell]
                self.assertEqual(sorted(draw[i] for i in idx), sorted(w[i] for i in idx))
        self.assertTrue(any(d != w for d in a))  # the dev cells have one of each, so draws differ from W

    def test_single_group_cell_gives_identical_draws(self):
        run = pricing_run(trades=[trade("2026-08-04", "CALL", 6050.0, 6060.0), trade("2026-08-05", "CALL", 6050.0, 6070.0)])
        rows = m.entry_rows(run, TIME, PARAMS)
        self.assertTrue(all(d == [5, 5] for d in m.null_assignments(rows, 20, 1)))

    def test_null_credit(self):
        run, rows = binding_fixture()
        nc = m.null_credit(rows, m.null_assignments(rows, 40, 7))
        dev_s = sum(r["creditS"] for r in rows if r["period"] == "dev")
        self.assertAlmostEqual(nc["dev"]["S"], dev_s)
        self.assertLessEqual(nc["dev"]["p10"], nc["dev"]["median"])
        self.assertLessEqual(nc["dev"]["median"], nc["dev"]["p90"])


def unit(breached=False, complete=True, near60=None, itm=False):
    return {"breached": breached if complete else (True if breached else None), "complete": complete,
            "near60": near60, "itmClose": itm}


class MeasureTest(unittest.TestCase):

    def test_double_count(self):
        units = {(0, s): unit(breached=True, near60=True) for s in (0, 5, -5)}
        breach, near, mismatch = m.sets(units, [0])
        self.assertEqual(m.m_value(units, {0: 0}, breach, near), 2)

    def test_outside_breach_set_counts_zero(self):
        units = {(0, 0): unit(breached=True, complete=False), (0, 5): unit(breached=True, complete=False),
                 (0, -5): unit(breached=True, complete=False)}
        breach, near, mismatch = m.sets(units, [0])
        self.assertEqual(breach, set())
        self.assertEqual(mismatch, [])
        for shift in (0, 5, -5):
            self.assertEqual(m.m_value(units, {0: shift}, breach, near), 0)

    def test_set_mismatch(self):
        units = {(0, 0): unit(), (0, 5): unit(complete=False), (0, -5): unit()}
        self.assertEqual(len(m.sets(units, [0])[2]), 1)
        units = {(0, 0): unit(near60=False), (0, 5): unit(near60=None), (0, -5): unit(near60=False)}
        self.assertEqual(len(m.sets(units, [0])[2]), 1)

    def test_p_share_with_ties(self):
        self.assertEqual(m.p_share(20, [20, 20, 21, 21, 21]), Fraction(3, 6))
        self.assertEqual(m.p_share(19, [20, 20, 21]), Fraction(1, 4))


def dev_result(**kw):
    base = {"combined": {"inside": 12, "beyond": 12}, "mS": 12, "mW": 3, "p": Fraction(1, 2001),
            "creditS": 10.0, "creditW": 9.6, "sideS": {"CALL": 6, "PUT": 6}, "sideW": {"CALL": 1, "PUT": 2},
            "itmS": 4, "itmW": 3}
    base.update(kw)
    return base


class DescribeTest(unittest.TestCase):

    def test_descriptives(self):
        rows = [{"side": "CALL", "deltaS": 0.09, "deltaW": 0.07}, {"side": "PUT", "deltaS": -0.08, "deltaW": -0.10}]

        def u(initial, em, min_pts, min_em, near_bars, complete=True, near60=None, itm=None):
            return {"initialPts": initial, "emPts": em, "minDistPts": min_pts, "minDistEm": min_em,
                    "nearBars": near_bars, "complete": complete, "breached": False if complete else None,
                    "near60": near60, "itmClose": itm}
        units = {(0, 0): u(50.0, 100.0, 20.0, 0.2, 1, near60=False, itm=False),
                 (0, 5): u(55.0, 100.0, 25.0, 0.25, 0, near60=False, itm=False),
                 (1, 0): u(60.0, 120.0, None, None, None, complete=False, itm=None),
                 (1, -5): u(55.0, 120.0, None, None, None, complete=False, itm=None)}
        breach, near = {0}, {0}
        d = m.describe(rows, units, [0, 1], {0: 0, 1: 0}, breach, near, "deltaS")
        self.assertEqual(d["initialPtsMedian"], 55.0)
        self.assertAlmostEqual(d["initialEmMedian"], 0.5)
        self.assertEqual(d["minDistPtsMedian"], 20.0)    # complete paths only
        self.assertEqual(d["minDistEmMedian"], 0.2)
        self.assertAlmostEqual(d["absDeltaMedian"], 0.085)
        self.assertEqual(d["nearBars"], 1)               # over the breach set
        self.assertEqual(d["closeObservable"], 1)
        self.assertEqual(d["closeExcluded"], 1)
        self.assertEqual(d["sides"]["CALL"], {"trades": 1, "breachSet": 1, "nearSet": 1})
        self.assertEqual(d["sides"]["PUT"], {"trades": 1, "breachSet": 0, "nearSet": 0})
        w = m.describe(rows, units, [0, 1], {0: 5, 1: -5}, breach, near, "deltaW")
        self.assertEqual(w["initialPtsMedian"], 55.0)
        self.assertEqual(w["minDistPtsMedian"], 25.0)
        self.assertAlmostEqual(w["absDeltaMedian"], 0.085)


class ClassifyTest(unittest.TestCase):

    def test_rows_in_order(self):
        self.assertEqual(m.classify(dev_result(combined={"inside": 11, "beyond": 30}))[0], "INSUFFICIENT")
        self.assertEqual(m.classify(dev_result(mS=9))[0], "INSUFFICIENT")
        self.assertEqual(m.classify(dev_result(p=Fraction(1001, 2001)))[0], "NOT SUPPORTED")
        self.assertEqual(m.classify(dev_result())[0], "SUPPORTED")
        self.assertEqual(m.classify(dev_result(p=Fraction(300, 2001)))[0], "INCONCLUSIVE")       # B1
        self.assertEqual(m.classify(dev_result(creditW=9.4))[0], "INCONCLUSIVE")                 # B2 credit
        self.assertEqual(m.classify(dev_result(mW=13))[0], "INCONCLUSIVE")                       # B2 M
        self.assertEqual(m.classify(dev_result(sideW={"CALL": 7, "PUT": 0}))[0], "INCONCLUSIVE")  # B3
        self.assertEqual(m.classify(dev_result(itmW=5))[0], "INCONCLUSIVE")                      # B4

    def test_boundaries(self):
        self.assertEqual(m.classify(dev_result(p=Fraction(1000, 2000)))[0], "INCONCLUSIVE")  # p = 0.5 is not > 0.5
        self.assertEqual(m.classify(dev_result(p=Fraction(1, 10)))[0], "SUPPORTED")         # p = 0.10 meets B1
        self.assertEqual(m.classify(dev_result(creditW=9.5))[0], "SUPPORTED")               # exactly 0.95

    def test_reference_check(self):
        self.assertEqual(m.reference_check({"mS": 4, "mW": 4, "p": Fraction(1, 2)})[0], "PASS")
        self.assertEqual(m.reference_check({"mS": 4, "mW": 5, "p": Fraction(1, 10)})[0], "FAIL")
        self.assertEqual(m.reference_check({"mS": 4, "mW": 3, "p": Fraction(51, 100)})[0], "FAIL")


# ---- the reference gate at the raw-candle read layer

def gate_run(directory, ref_inside=6, risky=True):
    """Development: 12 inside and 12 beyond CALL trades; reference: ref_inside inside and 6 beyond CALL trades.
    Inside trades are risky (when risky): they breach under S and one step closer, not one step farther."""
    trades = []
    days = [f"2026-07-{d:02d}" for d in range(1, 32)] + [f"2026-08-{d:02d}" for d in range(1, 32)]
    days = [x for x in days if __import__("datetime").date.fromisoformat(x).weekday() < 5]
    rdays = [x for x in (f"2026-10-{d:02d}" for d in range(1, 32))
             if __import__("datetime").date.fromisoformat(x).weekday() < 5]
    for i in range(24):
        trades.append(trade(days[i], "CALL", 6050.0, 6060.0 if i < 12 else 6040.0))
    for i in range(ref_inside + 6):
        trades.append(trade(rdays[i], "CALL", 6050.0, 6060.0 if i < ref_inside else 6040.0))
    for t in trades:
        t["entryEmPts"] = 30.0
        d10_raw(directory, t["date"])
    return pricing_run(trades=trades), risky


def d10_raw(directory, day):
    bars = [{"t": f"{x // 60:02d}:{x % 60:02d}", "o": 6000, "h": 6001, "l": 5999, "c": 6000, "vwap": 6000}
            for x in range(570, 956, 5)]
    Path(directory, f"{day}.json").write_text(__import__("json").dumps({"market_data": {"spx": {"candles_5m": bars}}}),
                                              encoding="utf-8")


class GateTest(unittest.TestCase):

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.read = []
        self.parity = []
        for module, name in ((d10, "load_candles"), (d10.d12, "load_candles")):
            original = getattr(module, name)

            def wrapped(raw_dir, date, _o=original):
                self.read.append(date)
                return _o(raw_dir, date)
            setattr(module, name, wrapped)
            self.addCleanup(setattr, module, name, original)
        for module, name in ((d10, "parity_problems"), (d10.d12, "parity_problems")):
            original = getattr(module, name)

            def rec(run, raw_dir, _n=name):
                self.parity.append(sorted({t["date"] for t in run["details"]["trades"]}))
                return []
            setattr(module, name, rec)
            self.addCleanup(setattr, module, name, original)

    def run_stage(self, ref_inside=6, risky=True):
        run, risky = gate_run(self.tmp.name, ref_inside, risky)
        rows = m.entry_rows(run, TIME, PARAMS)
        trades = run["details"]["trades"]
        original = m.unit_for

        def fake(t, short, candles):
            inside = t["entryFacts"]["callWall"] > t["shortStrike"]
            breach = risky and inside and short <= t["shortStrike"]
            return unit(breached=breach)
        m.unit_for = fake
        self.addCleanup(setattr, m, "unit_for", original)
        return m.stage_a(rows, run, self.tmp.name, m.binding(rows, 0.05), draws=200, seed=3)

    def ref_dates_read(self):
        return [x for x in self.read if x >= "2026-09-01"]

    def test_gate_closed_not_supported(self):
        a = self.run_stage(risky=False)
        self.assertNotEqual(a["dev"]["classification"][0], "SUPPORTED")
        self.assertEqual(self.ref_dates_read(), [])
        self.assertTrue(all(all(d < "2026-09-01" for d in call) for call in self.parity))
        self.assertIsNone(a["reference"]["result"])
        self.assertIn("not run", a["reference"]["status"])

    def test_gate_closed_reference_group_of_five(self):
        a = self.run_stage(ref_inside=5)
        self.assertEqual(a["dev"]["classification"][0], "SUPPORTED")
        self.assertEqual(self.ref_dates_read(), [])
        self.assertTrue(all(all(d < "2026-09-01" for d in call) for call in self.parity))
        self.assertIn("threshold", a["reference"]["status"])
        self.assertTrue(a["outcome"].startswith("NOTHING ADVANCES"))

    def test_gate_open_runs_reference(self):
        a = self.run_stage()
        self.assertEqual(a["dev"]["classification"][0], "SUPPORTED")
        self.assertTrue(self.ref_dates_read())
        self.assertTrue(any(any(d >= "2026-09-01" for d in call) for call in self.parity))
        self.assertEqual(a["reference"]["result"][0], "PASS")
        self.assertEqual(a["outcome"], "ADVANCE W to the E014 design")


# ---- Task 4: analyse, render, CLI

def consistent_run(directory, ref_inside=6):
    """gate_run's trades plus an OPEN trace row each, priced by the port, so the S parity holds."""
    run, _ = gate_run(directory, ref_inside)
    trace = []
    for t in run["details"]["trades"]:
        row = open_row(date=t["date"], time=t["entryTime"], side="call", short=t["shortStrike"])
        trace.append(row)
        c = row["candidate"]
        t.update(entryPrice=c["price"], entryFill=c["price"] - 0.05, shortDelta=c["shortDelta"])
    run["details"]["trace"] = trace
    return run


def expected_of(run):
    rows = m.entry_rows(run, TIME, PARAMS)
    return m.expected_values(m.binding(rows, 0.05), len(rows), m.pricer_parity(run)[1])


class AnalyseTest(unittest.TestCase):

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def patch(self, module, name, fn):
        original = getattr(module, name)
        setattr(module, name, fn)
        self.addCleanup(setattr, module, name, original)

    def test_preview_reads_no_outcome(self):
        run = consistent_run(self.tmp.name)

        def forbidden(*a, **k):
            raise AssertionError("an outcome input was read in preview")
        for module, name in ((d10, "_unit"), (d10, "measures"), (d10, "full_horizon"), (d10, "load_candles"),
                             (d10, "parity_problems"), (d10.d12, "parity_problems"), (d10.d12, "load_candles"),
                             (m, "unit_for"), (m, "stage_a")):
            self.patch(module, name, forbidden)
        report = m.analyse(run, self.tmp.name, preview=True, expected=expected_of(run), draws=50)
        self.assertTrue(report["ok"], report["checks"])
        text = m.render(report)
        self.assertIn("## Binding preview", text)
        self.assertNotIn("## Development", text)
        for word in ("breach", "M(S)", "SUPPORTED", "near-60"):
            self.assertNotIn(word, text)

    def test_expected_value_mismatch_hides_tables(self):
        run = consistent_run(self.tmp.name)
        exp = expected_of(run)
        exp["crossings"] = {"dev": 99, "ref": 0}
        report = m.analyse(run, self.tmp.name, preview=True, expected=exp, draws=50)
        self.assertFalse(report["ok"])
        self.assertNotIn("## Binding preview", m.render(report))

    def test_s_parity_failure_fails(self):
        run = consistent_run(self.tmp.name)
        exp = expected_of(run)
        run["details"]["trades"][0]["entryPrice"] += 0.5
        self.assertFalse(m.analyse(run, self.tmp.name, preview=True, expected=exp, draws=50)["ok"])

    def test_data_after_last_date_fails(self):
        run = consistent_run(self.tmp.name)
        exp = expected_of(run)
        run["details"]["trades"][-1]["date"] = "2026-11-25"
        report = m.analyse(run, self.tmp.name, preview=True, expected=exp, draws=50)
        self.assertFalse(report["ok"])
        self.assertNotIn("2026-11-25", d10.READ_DATES)

    def test_full_run_sections_in_order(self):
        run = consistent_run(self.tmp.name)
        exp = expected_of(run)
        self.patch(d10, "parity_problems", lambda run, raw: [])
        self.patch(d10.d12, "parity_problems", lambda run, raw: [])

        def fake(t, short, candles):
            inside = t["entryFacts"]["callWall"] > t["shortStrike"]
            return unit(breached=inside and short <= t["shortStrike"])
        self.patch(m, "unit_for", fake)
        report = m.analyse(run, self.tmp.name, expected=exp, draws=200)
        self.assertTrue(report["ok"], report["checks"])
        text = m.render(report)
        order = ["## Inputs", "## Checks", "## Binding preview", "## Development", "## Reference", "## Outcome"]
        self.assertEqual([text.index(s) for s in order], sorted(text.index(s) for s in order))
        self.assertIn("ADVANCE W to the E014 design", text)
        dev = text[text.index("## Development"):text.index("## Reference")]
        for label in ("initial distance, points (median)", "minimum distance, points (median, complete paths)",
                      "short |delta| (median)", "near-strike bars (<= 0.25 EM, complete paths)",
                      "close observable / excluded", "CALL trades / breach set / near-60 set"):
            self.assertIn(label, dev)

    def test_reference_parity_failure_is_a_failed_check(self):
        run = consistent_run(self.tmp.name)
        exp = expected_of(run)

        def parity(run, raw):
            return (["ref problem"] if any(t["date"] >= "2026-09-01" for t in run["details"]["trades"]) else [])
        self.patch(d10, "parity_problems", parity)
        self.patch(d10.d12, "parity_problems", lambda run, raw: [])

        def fake(t, short, candles):
            inside = t["entryFacts"]["callWall"] > t["shortStrike"]
            return unit(breached=inside and short <= t["shortStrike"])
        self.patch(m, "unit_for", fake)
        report = m.analyse(run, self.tmp.name, expected=exp, draws=200)
        self.assertFalse(report["ok"])
        self.assertIn("S reference horizon and measures parity",
                      " ".join(c[0] for c in report["checks"] if c[1] == "FAIL"))
        self.assertNotIn("## Development", m.render(report))

    def test_d12_loader_guarded_during_analyse(self):
        with m._guarded_d12_loader():
            with self.assertRaises(d10.ReadGuardError):
                d10.d12.load_candles(self.tmp.name, "2026-11-25")
        self.assertIs(d10.d12.load_candles, m._D12_LOAD_CANDLES)

    def test_cli_exit_codes(self):
        import contextlib
        import io
        import json
        run = consistent_run(self.tmp.name)
        self.patch(m, "EXPECTED", expected_of(run))
        good = Path(self.tmp.name, "run.json")
        good.write_text(json.dumps(run), encoding="utf-8")
        bad = dict(run)
        bad["details"] = dict(run["details"], trades=[dict(run["details"]["trades"][0], entryPrice=99.0)]
                              + run["details"]["trades"][1:])
        badf = Path(self.tmp.name, "bad.json")
        badf.write_text(json.dumps(bad), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(m.main(["--control", str(good), "--raw-dir", self.tmp.name, "--preview"]), 0)
            self.assertEqual(m.main(["--control", str(badf), "--raw-dir", self.tmp.name, "--preview"]), 1)
            self.assertEqual(m.main(["--control", str(Path(self.tmp.name, "none.json")), "--raw-dir",
                                     self.tmp.name]), 2)
            self.assertEqual(m.main(["--control", str(good)]), 2)
            self.assertEqual(m.main(["--help"]), 0)


if __name__ == "__main__":
    unittest.main()
