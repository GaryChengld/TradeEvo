"""Synthetic validation of the observation, pricing, and retrospective boundaries."""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest

STRATEGY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STRATEGY / "src" / "opportunities"))

from phase1.data import clock, market_session, session_bytes
from phase1.pricing import Calculator, strikes
from phase1.reporting import adjacent, select_representatives, window_records
from phase1.scan import candidate_status, entry_slots, evaluate_path, validate_config


CONFIG = json.loads((STRATEGY / "config" / "phase-01.json").read_bytes())
BASE = CONFIG["scenarios"][0]
DAY = "2026-04-08"
ENTRY = clock("10:00") + 10
CLOSE = clock("16:00")
FORCED = clock("15:50")


def bar(stamp, spot):
    return {"t": stamp, "o": spot, "h": spot + 1, "l": spot - 1, "c": spot, "vwap": spot, "v": 100}


def payload(candles, indicators):
    return json.dumps({"timestamp": DAY + " 16:00 ET", "market_data": {
        "spx": {"candles_5m": candles}, "other_indexes_history": indicators,
    }}).encode()


def path_at(observations):
    return [(ENTRY + offset * 60, ENTRY - 10 + offset * 60, debit, low, high)
            for offset, debit, low, high in observations]


class DataTiming(unittest.TestCase):
    def test_start_labels_missing_open_and_snapshot_delay(self):
        blob = payload([bar("09:35", 6000), bar("09:55", 6010), bar("15:55", 6005), bar("16:00", 9999)],
                       [{"time": "09:35", "vix": 19}, {"time": "09:40", "vix": 20},
                        {"time": "10:00", "vix": 21}, {"time": "16:00", "vix": 100}])
        obs, info, _ = market_session(blob, DAY, CONFIG)
        self.assertIsNone(obs[clock("09:35")]["candle"])
        self.assertEqual(info["first_candle_label_et"], "09:35")
        self.assertEqual(obs[clock("09:40")]["candle"]["spx"], 6000)
        self.assertEqual(obs[clock("09:40")]["at_et"], "09:40:10")
        self.assertEqual(obs[clock("09:40")]["vix"], 20)
        self.assertIsNone(obs[clock("09:45")]["vix"])
        self.assertIsNone(obs[clock("09:55")]["opening_range_observed"])
        self.assertIsNone(obs[clock("10:00")]["opening_range"])
        self.assertEqual(obs[clock("10:00")]["opening_range_observed"]["observed_candles"], 2)
        self.assertEqual(obs[CLOSE]["candle"]["spx"], 6005)
        self.assertTrue(info["separate_close_print"])
        self.assertIsNone(obs[CLOSE]["vix"])

    def test_future_inputs_do_not_change_an_earlier_mark(self):
        candles = [bar("09:30", 6000), bar("09:35", 6010), bar("09:40", 6020)]
        snapshots = [{"time": f"09:{minute}", "vix": 18} for minute in (35, 40, 45)]
        original, _, _ = market_session(payload(candles, snapshots), DAY, CONFIG)
        candles[-1] = bar("09:40", 7000)
        snapshots[-1]["vix"] = 100
        changed, _, _ = market_session(payload(candles, snapshots), DAY, CONFIG)
        self.assertEqual(original[clock("09:40")], changed[clock("09:40")])

    def test_invalid_and_duplicate_inputs_are_not_filled(self):
        candles = [bar("09:30", 6000), bar("09:35", 6001), bar("09:35", 6002), bar("09:40", 6003)]
        rows = [{"time": "09:35", "vix": 999}, {"time": "09:40", "vix": 20}, {"time": "09:40", "vix": 21}]
        obs, meta, _ = market_session(payload(candles, rows), DAY, CONFIG)
        self.assertEqual(meta["duplicate_candle_labels"], ["09:35"])
        self.assertEqual(meta["duplicate_indicator_labels"], ["09:40"])
        self.assertIsNone(obs[clock("09:40")]["candle"])
        self.assertIsNone(obs[clock("09:45")]["vix"])
        self.assertEqual(obs[clock("09:35")]["vix_status"], "out_of_range")

    def test_shortened_session_uses_early_expiration_and_slots(self):
        day = "2026-11-27"
        blob = b'{"timestamp":"2026-11-27 16:00 ET","market_data":{"spx":{"candles_5m":[]}}}'
        obs, meta, _ = market_session(blob, day, CONFIG)
        self.assertTrue(meta["shortened"])
        self.assertEqual(max(obs), clock("13:00"))
        slots, forced = entry_slots(obs, CONFIG, max(obs))
        self.assertEqual(forced, clock("12:50"))
        self.assertEqual(max(slots), clock("12:35"))
        self.assertEqual(min(slots), clock("09:35"))

    def test_read_guard_precedes_file_open(self):
        raw = Path("nonexistent")
        with self.assertRaisesRegex(ValueError, "approved archive"):
            session_bytes(raw, raw / "2026-12-03.json")


class TradeEvaluation(unittest.TestCase):
    def test_strike_rounding_and_configuration(self):
        validate_config(CONFIG)
        self.assertEqual(strikes(6002, "PUT", 10, 5, 5), (5990, 5985))
        self.assertEqual(strikes(6002, "CALL", 10, 5, 5), (6015, 6020))
        invalid = deepcopy(CONFIG)
        invalid["spreads"][0]["width"] = 2
        with self.assertRaisesRegex(ValueError, "spread width"):
            validate_config(invalid)

    def test_oracle_and_fixed_stop_are_separate(self):
        path = path_at([(0, 1, None, None), (5, 2.10, None, None), (10, .4, None, None),
                        (15, .1, None, None)])
        result = evaluate_path(1, 5, path, BASE, CONFIG, FORCED, CLOSE)
        self.assertEqual(result["oracle"]["hold_minutes"], 15)
        self.assertEqual(result["oracle"]["minutes_to_mae"], 5)
        self.assertEqual(result["oracle"]["minutes_to_mfe"], 15)
        self.assertAlmostEqual(result["oracle"]["mae_dollars"], 115)
        self.assertAlmostEqual(result["oracle"]["net_pnl_dollars"], 83)
        self.assertEqual(result["fixed"]["half-credit-60m"]["reason"], "stop_loss")
        self.assertEqual(result["fixed"]["three-quarter-credit-120m"]["reason"], "profit_target")
        self.assertEqual(result["profit_targets_minutes"]["0.5"], 10)
        self.assertEqual(result["loss_thresholds_minutes"]["1.0"], 5)
        self.assertEqual(candidate_status(result["entry_credit_points"], result["oracle"], CONFIG["quality"]),
                         "unfavorable")

    def test_ambiguous_intrabar_is_conservative(self):
        path = path_at([(0, 1, None, None), (5, .2, .1, 2.30)])
        result = evaluate_path(1, 5, path, BASE, CONFIG, FORCED, CLOSE)
        event = result["fixed"]["half-credit-60m"]
        self.assertTrue(event["ambiguous"])
        self.assertEqual(event["reason"], "ambiguous_target_and_stop")
        self.assertLess(event["net_pnl_dollars"], 0)
        self.assertEqual(candidate_status(result["entry_credit_points"], event, CONFIG["quality"]), "unassessable")

    def test_missing_marks_and_zero_credit(self):
        result = evaluate_path(1, 5, path_at([(0, 1, None, None), (25, .1, None, None)]),
                               BASE, CONFIG, FORCED, CLOSE)
        self.assertFalse(result["oracle"]["assessable"])
        result = evaluate_path(0, 5, path_at([(0, 0, None, None), (5, 0, None, None)]),
                               BASE, CONFIG, FORCED, CLOSE)
        self.assertEqual(result["assessment"], "non_positive_credit_or_risk")

    def test_expiry_payoff_unchanged_and_no_fictitious_fixed_liquidation(self):
        path = path_at([(0, 1, None, None)]) + [(CLOSE, CLOSE, 2, None, None)]
        adverse = CONFIG["scenarios"][1]
        result = evaluate_path(1, 5, path, adverse, CONFIG, FORCED, CLOSE)
        self.assertEqual(result["session_close"]["debit_points"], 2)
        self.assertIsNone(result["forced_mark"])
        self.assertIsNone(result["fixed"]["half-credit-60m"])
        self.assertLess(result["oracle"]["net_pnl_dollars"], 0)

    def test_spread_sensitivity_is_bounded(self):
        path = path_at([(0, 1, None, None), (5, 4.90, None, None)])
        adverse = evaluate_path(1, 5, path, CONFIG["scenarios"][1], CONFIG, FORCED, CLOSE)
        favorable = evaluate_path(1, 5, path, CONFIG["scenarios"][2], CONFIG, FORCED, CLOSE)
        self.assertEqual(adverse["oracle"]["debit_points"], 5)
        self.assertGreater(favorable["oracle"]["net_pnl_dollars"], adverse["oracle"]["net_pnl_dollars"])


class WindowAggregation(unittest.TestCase):
    def test_missing_middle_slot_breaks_window_and_empty_day_stays_empty(self):
        self.assertEqual(list(adjacent([5, 10, 20, 25], 5, int)), [[5, 10], [20, 25]])
        self.assertEqual(window_records([], CONFIG), ([], []))

    def test_daily_examples_do_not_overlap(self):
        def window(name, start, end, size):
            return {"mode": "fixed", "direction": "PUT", "spread_id": name, "policy": "half",
                    "representative_entry_second": start, "representative_exit_second": end, "eligible_entries": size,
                    "scenario_favorable_fractions": {"conservative": 1}, "return_on_risk": {"median": .12}}
        windows = [window("a", 0, 30, 3), window("b", 15, 35, 2), window("c", 31, 50, 1)]
        self.assertEqual([item["spread_id"] for item in select_representatives(windows)], ["a", "c"])


@unittest.skipUnless(shutil.which("java") and shutil.which("javac"), "JDK unavailable")
class ExistingCalculatorIntegration(unittest.TestCase):
    def test_production_calculator_entry_and_expiration_both_sides(self):
        with TemporaryDirectory(prefix="tradeevo-phase1-test-") as folder:
            repo = STRATEGY.parents[2]
            calculator = Calculator(repo, Path(folder) / "classes")
            rows = [
                (ENTRY, 6000, 20, 5990, "PUT", 1), (ENTRY, 6000, 20, 5985, "PUT", 1),
                (ENTRY, 6000, 20, 6010, "CALL", 1), (ENTRY, 6000, 20, 6015, "CALL", 1),
                (CLOSE, 5988, 0, 5990, "PUT", 1), (CLOSE, 5988, 0, 5985, "PUT", 1),
                (CLOSE, 6012, 0, 6010, "CALL", 1), (CLOSE, 6012, 0, 6015, "CALL", 1),
                (clock("13:00"), 6012, 0, 6010, "CALL", 1),
            ]
            priced = calculator.price(rows[:-1], clock("09:30"), CLOSE)
            self.assertTrue(0 < priced[rows[0]] - priced[rows[1]] < 5)
            self.assertTrue(0 < priced[rows[2]] - priced[rows[3]] < 5)
            self.assertEqual([priced[row] for row in rows[4:-1]], [2, 0, 2, 0])
            early = calculator.price(rows[-1:], clock("09:30"), clock("13:00"))
            self.assertEqual(early[rows[-1]], 2)


if __name__ == "__main__":
    unittest.main()
