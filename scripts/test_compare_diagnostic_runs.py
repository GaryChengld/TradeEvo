import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parent / "compare-diagnostic-runs.py"


def load_module():
    spec = importlib.util.spec_from_file_location("compare_diagnostic_runs", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def base_run():
    return {
        "runId": "run-v2",
        "startedAt": "2026-11-30T04:00:00Z",
        "finishedAt": "2026-11-30T04:10:00Z",
        "startDate": "2026-04-01",
        "endDate": "2026-11-24",
        "strategy": {"id": "odte", "version": 2, "settings": {"minScore": 3, "maxLoss": 100}},
        "metrics": {"totalPnl": 12.5, "count": 2},
        "ruleStats": {"gate": {"true": 5, "unknown": 0}},
        "manifest": {
            "dataHash": "abc",
            "strategyHash": "s2",
            "engineCommit": "c2",
            "engineDirty": False,
            "assumptions": {"pricing": {"fill": "mid", "fee": 1}},
        },
        "details": {
            "trades": [
                {"date": "2026-04-01", "pnl": 1.5, "version": 1},
                {"date": "2026-04-02", "pnl": -2.0, "version": 1},
            ],
            "trace": [
                {"date": "2026-04-01", "time": "10:00", "decision": "NONE", "callScore": 1,
                 "ruleResults": {"a": "TRUE"}, "facts": {"vix": 15.5}},
                {"date": "2026-04-01", "time": "10:05", "decision": "ENTER", "callScore": 3,
                 "ruleResults": {"a": "TRUE"}, "facts": {"vix": 15.6}},
            ],
        },
        "warnings": [],
    }


def candidate_run():
    c = copy.deepcopy(base_run())
    c["runId"] = "run-v3"
    c["startedAt"] = "later"
    c["finishedAt"] = "later2"
    c["strategy"]["version"] = 3
    c["manifest"]["strategyHash"] = "s3"
    c["manifest"]["engineCommit"] = "c3"
    c["manifest"]["assumptions"]["pricingHash"] = "ph"
    c["details"]["factCoverage"] = {"vixChange15mPct": {"present": 1}}
    for step in c["details"]["trace"]:
        step["facts"]["vixChange15mPct"] = 0.5
        step["facts"]["openingRangeEm"] = 1.0
    for t in c["details"]["trades"]:
        t["entryEmPts"] = 12.0
        t["closeOtm"] = True
        t["entryFacts"] = {"vix": 15.5}
    return c


class CompareTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def run_compare(self, candidate, baseline=None):
        return self.m.compare(baseline if baseline is not None else base_run(), candidate)

    def test_identical_runs_pass(self):
        r = self.run_compare(base_run())
        self.assertTrue(r.passed, r.lines)

    def test_allowed_new_fact_and_trade_fields_pass(self):
        c = base_run()
        c["details"]["factCoverage"] = {"x": 1}
        c["details"]["trace"][0]["facts"]["spxChange30mPts"] = 1.0
        c["details"]["trades"][0]["horizonMaeEm"] = None
        c["details"]["trades"][0]["entryFacts"] = {"vix": 15.5}
        self.assertTrue(self.run_compare(c).passed)

    def test_allowed_metadata_changes_pass(self):
        r = self.run_compare(candidate_run())
        self.assertTrue(r.passed, r.lines)
        self.assertTrue(any("Regression Result" in l and "PASS" in l for l in r.lines))

    def test_dirty_candidate_fails(self):
        c = candidate_run()
        c["manifest"]["engineDirty"] = True
        r = self.run_compare(c)
        self.assertFalse(r.passed)
        self.assertIn("Candidate Clean Commit: FAIL", r.lines)

    def test_candidate_without_engine_dirty_fails(self):
        c = candidate_run()
        del c["manifest"]["engineDirty"]
        self.assertFalse(self.run_compare(c).passed)

    def test_dataset_hash_difference_fails(self):
        c = base_run()
        c["manifest"]["dataHash"] = "other"
        r = self.run_compare(c)
        self.assertFalse(r.passed)
        self.assertTrue(any(l.startswith("Dataset Match") and "FAIL" in l for l in r.lines))

    def test_pricing_configuration_difference_fails(self):
        c = base_run()
        c["manifest"]["assumptions"]["pricing"]["fee"] = 2
        r = self.run_compare(c)
        self.assertFalse(r.passed)
        self.assertTrue(any(l.startswith("Pricing Configuration Match") and "FAIL" in l for l in r.lines))

    def test_trading_setting_difference_fails(self):
        c = base_run()
        c["strategy"]["settings"]["minScore"] = 4
        r = self.run_compare(c)
        self.assertFalse(r.passed)
        self.assertTrue(any(l.startswith("Trading Configuration Match") and "FAIL" in l for l in r.lines))

    def test_duplicate_trace_key_fails(self):
        c = base_run()
        c["details"]["trace"].append(copy.deepcopy(c["details"]["trace"][0]))
        self.assertFalse(self.run_compare(c).passed)
        b = base_run()
        b["details"]["trace"].append(copy.deepcopy(b["details"]["trace"][0]))
        self.assertFalse(self.run_compare(base_run(), baseline=b).passed)

    def test_missing_and_extra_trace_step_fails(self):
        c = base_run()
        del c["details"]["trace"][1]
        self.assertFalse(self.run_compare(c).passed)
        c = base_run()
        c["details"]["trace"].append({"date": "2026-04-02", "time": "10:00"})
        self.assertFalse(self.run_compare(c).passed)

    def test_trace_aligned_by_key_not_index(self):
        c = base_run()
        c["details"]["trace"].reverse()
        self.assertTrue(self.run_compare(c).passed)

    def test_missing_original_fact_fails(self):
        c = base_run()
        del c["details"]["trace"][0]["facts"]["vix"]
        r = self.run_compare(c)
        self.assertFalse(r.passed)
        self.assertTrue(any("facts.vix" in l for l in r.lines))

    def test_changed_original_fact_value_fails(self):
        c = base_run()
        c["details"]["trace"][0]["facts"]["vix"] = 15.51
        r = self.run_compare(c)
        self.assertFalse(r.passed)
        self.assertTrue(any(l.startswith("Original Fact Differences") and l.endswith("1") for l in r.lines))

    def test_type_change_fails(self):
        c = base_run()
        c["details"]["trace"][0]["callScore"] = 1.0
        self.assertFalse(self.run_compare(c).passed)

    def test_unlisted_new_field_fails(self):
        c = base_run()
        c["details"]["trades"][0]["foo"] = 1
        r = self.run_compare(c)
        self.assertFalse(r.passed)
        self.assertTrue(any("details.trades[0].foo" in l for l in r.lines))

    def test_version_field_elsewhere_is_not_ignored(self):
        c = base_run()
        c["details"]["trades"][0]["version"] = 2
        self.assertFalse(self.run_compare(c).passed)

    def test_preconditions_absent_on_both_sides_fail(self):
        r = self.run_compare({}, baseline={})
        self.assertFalse(r.passed)
        for name in ("Dataset Match", "Pricing Configuration Match", "Trading Configuration Match"):
            self.assertTrue(any(l.startswith(name) and "FAIL" in l for l in r.lines), name)

    def test_precondition_absent_in_candidate_fails(self):
        c = base_run()
        del c["manifest"]["assumptions"]["pricing"]
        r = self.run_compare(c)
        self.assertFalse(r.passed)
        self.assertTrue(any(l.startswith("Pricing Configuration Match") and "FAIL" in l for l in r.lines))

    def test_precondition_null_in_baseline_fails(self):
        b = base_run()
        b["strategy"]["settings"] = None
        c = copy.deepcopy(b)
        self.assertFalse(self.run_compare(c, baseline=b).passed)

    def test_dotted_key_does_not_bypass_allowlist(self):
        c = base_run()
        c["details"]["trace"][0]["facts.vixChange15mPct"] = 1.0
        self.assertFalse(self.run_compare(c).passed)
        c = base_run()
        c["details"]["trades"][0]["a.b"] = 1
        c["details"]["trace"][0]["facts"]["x.y"] = 1
        self.assertFalse(self.run_compare(c).passed)
        c = base_run()
        c["details.factCoverage"] = {}
        self.assertFalse(self.run_compare(c).passed)

    def test_extra_and_missing_trade_fail(self):
        c = base_run()
        c["details"]["trades"].append({"date": "2026-04-03", "pnl": 0.0, "version": 1})
        self.assertFalse(self.run_compare(c).passed)
        c = base_run()
        del c["details"]["trades"][1]
        self.assertFalse(self.run_compare(c).passed)

    def test_bool_vs_int_fails(self):
        c = base_run()
        c["manifest"]["engineDirty"] = 0
        self.assertFalse(self.run_compare(c).passed)

    def test_cli_malformed_input_exits_2(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "a.json").write_text("[1, 2]")
            (d / "b.json").write_text(json.dumps(base_run()))
            for args in ((d / "a.json", d / "b.json"), (d / "b.json", d / "a.json")):
                r = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 2, r.stderr)

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "b.json").write_text(json.dumps(base_run()))
            (d / "ok.json").write_text(json.dumps(candidate_run()))
            bad = base_run()
            bad["metrics"]["totalPnl"] = 99
            (d / "bad.json").write_text(json.dumps(bad))

            def run(*args):
                return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                                      capture_output=True, text=True)
            self.assertEqual(run(d / "b.json", d / "ok.json").returncode, 0)
            self.assertEqual(run(d / "b.json", d / "bad.json").returncode, 1)
            self.assertEqual(run(d / "b.json", d / "missing.json").returncode, 2)
            self.assertEqual(run().returncode, 2)


if __name__ == "__main__":
    unittest.main()
