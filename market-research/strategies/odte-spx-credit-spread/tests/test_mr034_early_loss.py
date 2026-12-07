"""MR034 synthetic checkpoint tests and the archive support stop contract."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from early_loss_capability import capability, project
from early_loss_checkpoint import EXIT, adjusted_mark, payoff, tick_decision, warning


def tape(debits, exit_at=None):
    for i, price in enumerate(debits, 1):
        yield {"at": 36010 + 300*i, "debit": price, "policy_exit": i == exit_at}


class MR034EarlyLossTests(unittest.TestCase):
    def test_inclusive_boundary_and_original_cost(self):
        self.assertTrue(warning(.8, 1.2))
        self.assertFalse(warning(.8, 1.1999))
        r = tick_decision(36010, .8, tape([.9]*5 + [1.23]))
        self.assertEqual((r["action"], r["at"], r["debit"]), (EXIT, 37810, 1.23))
        gross, net = payoff(.8, r["debit"], 4.)
        self.assertAlmostEqual(gross, -43.)
        self.assertAlmostEqual(net, -47.)

    def test_inherited_adjusted_headroom(self):
        debit, flag = adjusted_mark(1., .4, 10)
        self.assertEqual(debit, 1.6)
        self.assertIs(flag, True)
        self.assertIsNone(adjusted_mark(1., .5, 10)[1])

    def test_original_exit_precedes_checkpoint(self):
        for i in (1, 6):
            result = tick_decision(36010, .8, tape([1.4]*6, exit_at=i))
            self.assertEqual((result["action"], result["at"]), ("ORIGINAL_EXIT", 36010+300*i))

    def test_missing_checkpoint_or_prefix_preserves_policy(self):
        for g in ([.9]*5+[None], [None]+[.9]*4+[1.3]):
            self.assertEqual(tick_decision(36010, .8, tape(g))["action"], "UNSUPPORTED")

    def test_one_time_and_future_not_opened(self):
        def source():
            yield from tape([1.5]*5 + [1.1])
            self.fail("observations after checkpoint were read")
        result = tick_decision(36010, .8, source())
        self.assertEqual(result["action"], "KEEP_POLICY_D")

    def test_disabled_module_preserves_d(self):
        self.assertEqual(tick_decision(36010, .8, tape([1.4]*6), enabled=False)["action"], "KEEP_POLICY_D")
        self.assertEqual(tick_decision(36010, .8, tape([1.4]*6, exit_at=2), enabled=False)["action"], "ORIGINAL_EXIT")

    def test_unknown_status_projects_no_valuation(self):
        p = {"day": "2026-04-01", "position_id": "x", "entry": 36010, "side": "PUT", "width": 10}
        f = {"end": None, "outcome": {"resolved": False, "credit": 1.1, "explicit_fee": 2},
             "headroom": [(36310, .35), (38110, .1)], "scenario": "baseline"}
        a, prefix = project(f, p)
        self.assertEqual(a["applicability"], "UNKNOWN_LIFECYCLE")
        self.assertEqual(prefix["id"], p["position_id"])
        self.assertTrue(all(r["debit"] is None and r["at"] <= 37810 for r in prefix["observations"]))

    def test_gate_regular_and_boundary_support(self):
        records = [{"day": str(i), "scenario": s, "applicability": "KNOWN_OPEN",
                    "checkpoint_valuation_present": True, "supported": i < 9, "supported_warning": False}
                   for s in ("baseline", "conservative") for i in range(10)]
        self.assertEqual(capability(records)["status"], "PASS")
        records[0]["supported"] = False
        self.assertEqual(capability(records)["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
