"""Focused regressions for the dual-side shared daily cap."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from dual_location_admission import choices, parity, position_key
from dual_location_economics import exit_status, partition
from dual_location_market import precision_bounds, structure
from dual_location_opportunities import diagnose, reason
from sequential_selection_market import capture_day


def pair(t, loc, put=True, call=True):
    return [{"entry": t, "location": loc, "side": side,
             "qualifies": loc <= .25 if side == "PUT" else loc >= .75,
             "eligible": ok, "support": True, "position_id": f"{side}/{t}" if ok else None}
            for side, ok in (("PUT", put), ("CALL", call))]


class MR032DualLocationTests(unittest.TestCase):
    def test_combined_cap_and_earliest_chronology(self):
        tape, (control, candidate) = choices("2026-04-01", 1, [pair(36010, .5), pair(36310, .8), pair(36610, .1)])
        self.assertEqual(position_key(control), (36010, "PUT", "PUT/36010"))
        self.assertEqual(position_key(candidate), (36310, "CALL", "CALL/36310"))
        self.assertEqual([r["D01"]["reason"] for r in tape[-2:]], ["CAP_CONSUMED", "CAP_CONSUMED"])
        self.assertEqual(sum(r["D01"]["reason"] == "ADMITTED" for r in tape), 1)

    def test_neutral_even_tie_and_no_fallback(self):
        tape, (control, candidate) = choices("2026-04-02", 2, [pair(36010, .5), pair(36310, .8, True, False)])
        self.assertEqual(position_key(control), (36010, "CALL", "CALL/36010"))
        self.assertEqual(tape[0]["C"]["reason"], "CLOCK_TIE_PRIORITY")
        self.assertIsNone(position_key(candidate))

    def test_earliest_feasible_and_inclusive_threshold(self):
        _, (_, actual) = choices("2026-04-02", 2, [pair(36010, .25, False), pair(36310, .75)])
        self.assertEqual(position_key(actual), (36310, "CALL", "CALL/36310"))

    def test_mutual_exclusivity(self):
        inconsistent = pair(36010, .25)
        inconsistent[1]["qualifies"] = True
        with self.assertRaisesRegex(ValueError, "overlap"):
            choices("2026-04-01", 1, [inconsistent])

    def test_parity_and_mismatch(self):
        _, (_, actual) = choices("2026-04-02", 2, [pair(36010, .75), pair(36310, .25)])
        a = actual | {"book": "A", "admission": pair(36310, .25)[0], "side": "PUT"}
        b = actual | {"book": "B"}
        self.assertTrue(parity([a, b, actual])["parity"])
        with self.assertRaisesRegex(ValueError, "earlier"):
            parity([a, b, actual | {"admission": None}])

    def test_outcome_access_fails_before_read(self):
        from dual_location_evaluation import run

        with patch("dual_location_evaluation.frozen", side_effect=ValueError("unfrozen")), \
                patch("dual_location_evaluation.evaluation_inputs") as archive:
            with self.assertRaisesRegex(ValueError, "unfrozen"):
                run()
            archive.assert_not_called()

    def test_missing_outcomes_and_shared_identity(self):
        a = {"id": "x", "capture": None, "day": "2026-04-02", "status": "admitted"}
        b = a | {"id": "y", "capture": 1}
        self.assertEqual(precision_bounds([a], [a]), [0., 0.])
        self.assertEqual(precision_bounds([a], [b]), [-1., 0.])
        p = capture_day(a, b)
        self.assertEqual((p["value"], p["lower"], p["upper"]), (None, -1, 0))
        self.assertEqual(capture_day(a, a)["value"], 0)

    def test_later_cross_side_exit_accounting(self):
        day = "2026-04-01"
        marks = [r | {"day": day} for t, location in ((36010, .1), (36310, .1), (36610, .8))
                 for r in pair(t, location)]
        risk = {(day, r["entry"], r["side"]): {"label": {"slr": r["entry"] > 36010, "complete": True}} for r in marks}
        selected = {"entry": 36010, "side": "PUT", "id": "PUT/36010", "capture": 0}
        outcomes = {(day, s): {"outcome": {"resolved": True, "exit_event": {"exit_second": 36310}}}
                    for s in ("baseline", "conservative")}
        summary, days, ledger = diagnose([day], [selected], marks, risk, outcomes)
        self.assertEqual(summary["non_slr_by_later_side"], {"both": 1})
        self.assertEqual(days[0]["later_same"]["exit_order"]["baseline"], "at_exit")
        self.assertEqual(days[0]["later_opposite"]["exit_order"]["baseline"], "after_exit")
        self.assertEqual(days[0]["later_opposite"]["minutes"], 10)
        self.assertEqual(exit_status(outcomes[day, "baseline"], 36010), "while_open")
        self.assertEqual(reason(marks[0], None, selected), "unknown_support")
        self.assertEqual(sum(r["reason"] == "cap_consumed" for r in ledger), 2)

    def test_disjoint_reconciliation(self):
        a, b = {"id": "a", "side": "PUT"}, {"id": "b", "side": "CALL"}
        self.assertEqual(structure(a, b), "different_direction")
        self.assertEqual(structure(a, a | {"id": "b"}), "same_side_timing")
        rows = [{"structure": k, "delta": v, "known_component": v, "both_resolved": True,
                 "candidate_entry": 36010, "reference_entry": 36010}
                for k, v in (("same_position", 0), ("same_side_timing", 27), ("different_direction", -13))]
        self.assertEqual(sum(r["known_component"] for r in partition(rows).values()), 14)


if __name__ == "__main__":
    unittest.main()
