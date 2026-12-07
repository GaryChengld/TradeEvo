"""Synthetic tests of the coverage definitions in analyze.py (no historical data)."""
import unittest

import analyze as a


def entry(date, time="10:00", side="CALL", short=6050.0, long=6060.0, credit=1.10, spx=6000.0):
    return {"date": date, "time": time, "side": side, "shortStrike": short, "longStrike": long, "adjustedCredit": credit,
            "spxAtEntry": spx}


class StatisticsTest(unittest.TestCase):
    def test_percentiles_interpolate_linearly(self):
        s = a.stats([4.0, 1.0, 3.0, 2.0, 5.0])
        self.assertEqual((s["n"], s["min"], s["max"], s["median"], s["mean"]), (5, 1.0, 5.0, 3.0, 3.0))
        self.assertAlmostEqual(s["p10"], 1.4)
        self.assertAlmostEqual(s["p25"], 2.0)
        self.assertAlmostEqual(s["p90"], 4.6)

    def test_empty_sample(self):
        self.assertEqual(a.stats([]), {"n": 0})


class ReselectionTest(unittest.TestCase):
    def test_every_class(self):
        base = entry("d")
        self.assertEqual(a.classify(None, None), "NO_TRADE_BOTH")
        self.assertEqual(a.classify(base, dict(base)), "UNCHANGED")
        self.assertEqual(a.classify(base, None), "REMOVED")
        self.assertEqual(a.classify(None, base), "NEW")
        self.assertEqual(a.classify(base, entry("d", short=6045.0, long=6055.0)), "SAME_SIDE_STRIKE_ONLY")
        self.assertEqual(a.classify(base, entry("d", time="10:05")), "SAME_SIDE_TIME_CHANGED")
        self.assertEqual(a.classify(base, entry("d", side="PUT")), "OPPOSITE_SIDE")

    def test_a_different_credit_alone_is_not_a_new_identity(self):
        self.assertEqual(a.classify(entry("d"), entry("d", credit=1.15)), "UNCHANGED")

    def test_reach_thresholds_and_periods(self):
        dev = [f"2026-05-{i:02d}" for i in range(1, 8)]
        ref = ["2026-09-01", "2026-09-02", "2026-09-03"]
        old = {d: entry(d) for d in dev + ref}
        r = a.reach(old, {}, dev + ref + ["2026-09-04"])
        self.assertEqual((r["combined"], r["development"], r["reference"]), (10, 7, 3))
        self.assertEqual(r["verdictE6"], "REACH ADEQUATE")
        del old["2026-09-03"]
        self.assertEqual(a.reach(old, {}, dev + ref)["verdictE6"], "INSUFFICIENT REACH")


class PreliminaryG2Test(unittest.TestCase):
    def test_no_entry_is_not_assessed(self):
        self.assertEqual(a.g2([], "10:00", "12:00")["verdict"], "NOT ASSESSED")

    def test_band_and_window_are_inclusive(self):
        rows = [entry("d1", time="10:00", credit=1.0), entry("d2", time="12:00", credit=1.2)]
        self.assertEqual(a.g2(rows, "10:00", "12:00")["verdict"], "PASS")

    def test_each_violation_fails(self):
        bad = [entry("d", credit=0.999999), entry("d", credit=1.2000001), entry("d", long=6065.0),
               entry("d", short=6000.0, long=6010.0), entry("d", short=6051.0, long=6061.0), entry("d", time="12:05"),
               entry("d", side="PUT", short=6000.0, long=5990.0)]
        for row in bad:
            self.assertEqual(a.g2([row], "10:00", "12:00")["verdict"], "FAIL", row)
        self.assertEqual(a.g2([entry("d"), entry("d", time="10:05")], "10:00", "12:00")["verdict"], "FAIL")


if __name__ == "__main__":
    unittest.main()
