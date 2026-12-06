"""MR023 mechanism contracts and outcome-stage guard."""
from datetime import date, timedelta
import unittest
from unittest.mock import patch

from movement_geometry import aligned_paths, bin_id, components, evaluate_window, pair_order, select_primary, stage
from movement_market import interaction, practical
from movement_outcomes import run
from pattern_discovery.stats import BlockSummary


class MovementGeometryTest(unittest.TestCase):
    def test_directional_geometry_and_touch(self):
        for side, spot, edge, values in (
            ("PUT", 6806, 6800, (6808, 6804, 6800, 6796)),
            ("CALL", 6800, 6806, (6798, 6802, 6806, 6810)),
        ):
            for price, expected in zip(values, ((0, 0, 0), (2, 0, 2), (6, 0, 6), (10, 4, 6))):
                v = components({"side": side, "spot": spot, "extreme": edge}, price)
                self.assertEqual(tuple(v[k] for k in ("entry", "expansion", "retracement")), expected)
                self.assertEqual(v["touch"], expected[0] >= 6)
                self.assertEqual(v["break"], expected[0] > 6)
        self.assertIsNone(components({"side": "PUT", "spot": 6806, "extreme": None}, 6796))
        with self.assertRaises(ValueError):
            components({"side": "PUT", "spot": 6800, "extreme": 6806}, 6796)

    def test_observation_ids_and_strict_threshold(self):
        observed = {300: {"low": 6800}, 600: {"low": 6795}, 900: {"low": 6794}}
        v = evaluate_window({"side": "PUT", "spot": 6806, "extreme": 6800}, [300, 600, 900], observed)
        self.assertEqual(v["first_touch"], 300)
        self.assertEqual(v["first_exceedance"]["0"], 600)
        self.assertEqual(v["first_exceedance"]["5"], 900)
        self.assertIsNone(evaluate_window({"side": "PUT", "spot": 6806, "extreme": 6800}, [], observed))

    def test_shared_and_earlier_only_paths(self):
        early = [300, 600, 900]
        late = [900, 1200, 1500]
        expected = {"intersection": [900], "common_later": late, "earlier_only": [300, 600]}
        self.assertEqual(aligned_paths(0, 600, early, late), expected)
        self.assertEqual(aligned_paths(600, 0, late, early), expected)
        self.assertEqual(aligned_paths(0, 900, early, [1200, 1500, 1800])["intersection"], [])
        self.assertEqual(aligned_paths(0, 900, [], [1200, 1500, 1800])["earlier_only"], [])

    def test_episode_stage_knownness_and_bounds(self):
        self.assertEqual([stage(i, False) for i in (None, 0, 5, 10, 15, 25, 30)],
                         ["D5", "D1", "D2", "D2", "D3", "D3", "D4"])
        self.assertEqual(stage(5, True), "D5")
        self.assertEqual([bin_id(x) for x in (None, -1, 0, 10, 20, 40)], [None, None, 0, 1, 2, 3])

    def test_ordering_and_selection(self):
        earlier, later = {"entry": 300, "new": True}, {"entry": 600, "new": False}
        self.assertEqual(pair_order(later, earlier), "O1")
        self.assertEqual(pair_order(earlier | {"new": False}, later | {"new": True}), "O2")
        self.assertEqual(pair_order(later, later | {"new": True}), "O3")
        self.assertEqual(pair_order(later | {"new": None}, earlier), "O3")
        base = {"day": "2026-05-01", "side": "PUT", "exposure": 900, "cost": 1}
        pairs = [base | {"reference": t, "nominal_minutes": n} for t, n in [(1200, 5), (300, 10), (600, 5)]]
        self.assertEqual(select_primary(pairs), [pairs[-1]])
        self.assertEqual(select_primary(reversed(pairs)), [pairs[-1]])

    def test_interaction_equal_dates_and_support(self):
        days = [(date(2026, 4, 1)+timedelta(days=i)).isoformat() for i in range(148)]
        a = [{"day": d, "own": {"entry": 4}} for d in days[:30]]
        b = [{"day": d, "own": {"entry": 1}} for d in days[10:40]]
        blocks = BlockSummary(days)
        result = interaction(a+a[:20], b, blocks, primary=True)
        self.assertEqual(result["delta"], 3)
        self.assertEqual(result["days"], [30, 30])
        self.assertEqual(result["ci"], [3, 3])
        self.assertEqual(result["common_date"]["sessions"], 20)
        self.assertEqual(set(practical({"supported_pairs": 31, "dates": 20},
                                       {"supported_pairs": 30, "dates": 20}, result)["gates"].values()), {True})

    def test_outcome_source_is_not_opened_before_market_guard(self):
        with patch("movement_outcomes.guard", side_effect=ValueError("freeze required")), \
                patch("movement_outcomes.sources") as source:
            with self.assertRaisesRegex(ValueError, "freeze required"):
                run()
            source.assert_not_called()
