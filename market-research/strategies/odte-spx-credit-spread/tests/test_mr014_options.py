"""Check the formal MR014 freeze gate, exact option keys and outcome summaries."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from market_context.analysis import POLICY, SIDES, SPREADS
from run_mr014_options import adapted_matches, concentration, credit_tables, join_policy, run, state_tags

DAY = "2026-04-01"
ENTRY = 36010
MARKET = [{"entry": ENTRY, "market": {"spx": 100}}]


def archived_candidates():
    event = {"assessable": True, "ambiguous": False, "reason": "profit_target", "net_pnl_dollars": 40,
             "mae_dollars": 11, "hold_minutes": 15, "exit_second": ENTRY + 900}
    return [{"policy": POLICY, "policy_key": "D", "entry_second": ENTRY, "date": DAY, "spot": 100,
             "side": s, "spread": w, "candidate_id": f"{s}/{w}", "short": 95, "long": 90,
             "clocks": {"0": {"class": "baseline_only_uncertain",
                              "baseline": {"status": "favorable", "event": event.copy(), "credit_points": 1.2},
                              "conservative": {"status": "unassessable", "event": None, "credit_points": .96}}}}
            for s in SIDES for w in SPREADS]


class MR014OptionsTests(unittest.TestCase):
    def test_freeze_precedes_archived_option_reads(self):
        with patch("run_mr014_options.frozen_market", side_effect=ValueError("missing receipt")), \
                patch("run_mr014_options.read_bytes") as after_freeze:
            with self.assertRaisesRegex(ValueError, "missing receipt"):
                run()
            after_freeze.assert_not_called()

    def test_exact_identity_and_preserved_adjusted_entry_credit(self):
        cells = archived_candidates()
        projected = join_policy(DAY, MARKET, cells)
        self.assertEqual(len(projected), 6)
        for record in projected.values():
            self.assertEqual(record["outcomes"]["baseline"]["entry_credit_points"], 1.2)
            self.assertEqual(record["outcomes"]["conservative"]["entry_credit_points"], .96)
            self.assertIsNone(record["outcomes"]["robust"])
        for key, wrong in (("spot", 101), ("entry_second", ENTRY - 10), ("side", "unknown")):
            mutated = deepcopy(cells)
            mutated[0][key] = wrong
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "provenance"):
                join_policy(DAY, MARKET, mutated)
        with self.assertRaisesRegex(ValueError, "universe"):
            join_policy(DAY, MARKET, cells[1:])

    def test_credit_support_is_separate_from_valid_exit(self):
        cell = next(iter(join_policy(DAY, MARKET, archived_candidates()).values()))
        summaries = list(credit_tables([dict(cell, core=False, states=("complete_all", "L"))]))
        stress = next(s for s in summaries if s["state"] == "L" and s["pricing"] == "conservative")
        self.assertEqual(stress["valid_exits"], 0)
        self.assertEqual(stress["classified"], 0)
        self.assertEqual((stress["entry_credit_points"]["n"], stress["entry_credit_points"]["mean"]), (1, .96))
        self.assertEqual(state_tags({"population": "incomplete_or", "state": "L"}), ("incomplete_or",))

    def test_concentration_weights_days_and_candidates_separately(self):
        sample = [dict(r, states=("L",), day=d)
                  for r in join_policy(DAY, MARKET, archived_candidates()).values()
                  for d in (DAY, "2026-07-01")]
        for record in sample:
            if record["day"] == "2026-07-01" and record["side"] == "CALL":
                record["outcomes"] = deepcopy(record["outcomes"])
                record["outcomes"]["baseline"]["pnl"] = -10
        for row in concentration(sample):
            if row["pricing"] == "baseline":
                self.assertEqual(row["positive_dates"], 1)
                self.assertEqual(row["negative_dates"], 1)
                self.assertEqual(row["equal_date_mean"], 15)
                self.assertEqual(row["positive_pnl_share_top5"], 1)
        matches = [{"scope": "primary", "layer": layer, "vix_control": False, "comparison": "H01",
                    "day": DAY, "entry": ENTRY, "ref_entry": ENTRY + 300} for layer in ("B", "C")]
        links, = adapted_matches(matches)
        self.assertEqual(links["side"], "L")


if __name__ == "__main__":
    unittest.main()
