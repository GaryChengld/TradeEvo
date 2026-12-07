"""Covered MR033 feature, timing, integrity and accounting boundaries."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from dual_location_admission import position_key
from dual_location_market import precision_bounds
from entry_risk_admission import CLEAR, UNKNOWN, WARNING, features, initial_buffer, risk_state, select, verify_day
from entry_risk_diagnosis import deferral
from entry_risk_results import market_gates
from risk_discovery_market import completed_range
from sequential_selection_market import capture_day


def row(clock, side, eligible, state=CLEAR):
    return {"day": "2026-04-01", "entry": clock, "side": side, "position_id": f"{clock}/{side}",
            "original_eligible": eligible, "risk_state": state}


class MR033EntryRiskTests(unittest.TestCase):
    def test_initial_buffer_both_sides(self):
        self.assertEqual(initial_buffer(6000.12, 5975, "PUT"), 25.12)
        self.assertEqual(initial_buffer(6000.12, 6025, "CALL"), 24.88)
        self.assertIsNone(initial_buffer(None, 6025, "CALL"))

    def test_exact_causal_range(self):
        t = 37800
        grid = {n: {"at": n+10, "candle": {"high": 100 + j, "low": 90 - j}}
                for j, n in enumerate(range(t-1800, t+1, 300))}
        grid[t-1800]["candle"] = {"high": 1000, "low": -1000}
        self.assertEqual(completed_range(grid, t, 30, t+10), 22)
        self.assertIsNone(completed_range(grid, t, 30, t+9))
        del grid[t-900]
        self.assertIsNone(completed_range(grid, t, 30, t+10))

    def test_warning_boundary_and_invalid_support(self):
        self.assertEqual(risk_state(10., 10.), (1., CLEAR))
        self.assertEqual(risk_state(9., 10.), (.9, WARNING))
        for span in (0, -1, None, float("nan"), float("inf")):
            self.assertEqual(risk_state(10., span), (None, UNKNOWN))
        self.assertEqual(risk_state(0., 10.), (None, UNKNOWN))

    def test_direction_lock_survives_lapse_and_shared_cap(self):
        g = [row(36010, "PUT", True, WARNING), row(36010, "CALL", False),
             row(36310, "PUT", False), row(36310, "CALL", True),
             row(36610, "PUT", True), row(36610, "CALL", False), row(36910, "CALL", True)]
        result, tape = select("2026-04-01", g)
        self.assertEqual(position_key(result), (36610, "PUT", "36610/PUT"))
        self.assertEqual([r["reason"] for r in tape], ["ENTRY_RISK_WARNING", "DIRECTION_LOCKED",
                         "ORIGINAL_ELIGIBILITY_FAILURE", "DIRECTION_LOCKED", "ADMITTED", "DIRECTION_LOCKED",
                         "DAILY_CAP_CONSUMED"])
        self.assertEqual(result["first_locked_clock"], 36010)
        original, _ = select("2026-04-01", g, veto=False)
        self.assertEqual(position_key(original), (36010, "PUT", "36010/PUT"))
        verify_day(original, result, original)
        with self.assertRaisesRegex(ValueError, "disabled-veto"):
            verify_day(original, result, result)

    def test_unknown_veto_and_no_forced_entry(self):
        result, tape = select("2026-04-01", [row(36010, "PUT", True, UNKNOWN), row(36310, "CALL", True)])
        self.assertIsNone(result["admission"])
        self.assertEqual([r["reason"] for r in tape], ["UNSUPPORTED_RISK_STATE", "DIRECTION_LOCKED"])

    def test_exact_archive_identity(self):
        m = row(36010, "PUT", True) | {"ranges": {"30": 25}, "eligible": True, "qualifies": True}
        p = {k: m[k] for k in ("position_id", "day", "entry", "side")} | {"spot": 6000.12, "short": 5975, "distance": 25.12}
        self.assertEqual(features(m, p, 25)["risk_state"], CLEAR)
        with self.assertRaisesRegex(ValueError, "identity|construction"):
            features(m, p | {"position_id": "different"}, 25)
        with self.assertRaisesRegex(ValueError, "range"):
            features(m, p, 26)

    def test_outcome_access_guard(self):
        from entry_risk_evaluation import run

        with patch("entry_risk_evaluation.frozen", side_effect=ValueError("unfrozen")), \
                patch("entry_risk_evaluation.outcomes") as read:
            with self.assertRaisesRegex(ValueError, "unfrozen"):
                run()
            read.assert_not_called()

    def test_deferral_decomposition_and_bounds(self):
        a = {"day": "2026-04-01", "id": "D01", "capture": 1, "status": "admitted"}
        b = a | {"id": "D02", "capture": 0}
        self.assertEqual(deferral(b, a), "C")
        self.assertEqual(deferral(a, b), "A")
        self.assertEqual(deferral(a, a), "F")
        self.assertEqual(deferral(b | {"id": None}, a), "E")
        self.assertEqual(deferral(b | {"capture": None}, a), "G")
        self.assertEqual(precision_bounds([a | {"capture": None}], [a | {"capture": None}]), [0., 0.])
        paired = capture_day(b | {"capture": None}, a)
        self.assertEqual((paired["value"], paired["lower"], paired["upper"]), (None, -1, 0))

    def test_coverage_gate_at_136(self):
        i = dict(dates=148, cap_violations=0, direction_lock_violations=0, position_identity_violations=0,
                 disabled_veto_mismatches=0, future_information_accessed=False)
        cap = dict(scheduled_known_difference=.05, ci_low=.01, directional_p=.01, bounds=(.05,.06), sessions=148,
                   chronology={"1":{"mean":.1},"2":{"mean":.1}})
        q = {"D01":{"capture":cap,"precision":{"mean":0,"bounds":[0,0]},"delayed_delta":0,
                    "tails":{"p95_60":0,"p95_120":0,"over30_120":0}}}
        ref = {"admissions":143,"scheduled":148,"supported":143,"assessment":1}
        a = ref | {"admissions":136}
        self.assertEqual(market_gates({"D01":ref,"D02":a}, q, i)["status"], "PASS")
        self.assertFalse(market_gates({"D01":ref,"D02":a | {"admissions":135}}, q, i)["gates"]["G02_trading_coverage"]["retained_136"])


if __name__ == "__main__":
    unittest.main()
