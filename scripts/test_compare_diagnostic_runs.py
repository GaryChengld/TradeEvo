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


HORIZON = {"horizonExpectedBars": 68, "horizonObservedBars": 68, "horizonComplete": True, "horizonBreached": False,
           "horizonMinDistancePts": 30.0, "horizonMinDistanceEm": 1.5, "horizonMaePts": 20.0, "horizonMaeEm": 1.0,
           "horizonMfePts": 20.0, "horizonMfeEm": 1.0, "nearShortBarCount": 0, "distanceAt60mEm": 2.0,
           "closeDistancePts": 40.0, "closeOtm": True}


def summary_of(trades):
    breached = [t["horizonBreached"] for t in trades]
    return {"total": len(trades), "horizonComplete": sum(t["horizonComplete"] is True for t in trades),
            "horizonBreached": {"true": breached.count(True), "false": breached.count(False),
                                "unknown": sum(b is None for b in breached)},
            "closeOtmAvailable": len(trades)}


def v3_run():
    """A version 3 style run: horizon fields on every trade and a consistent factCoverage summary."""
    r = candidate_run()
    for t in r["details"]["trades"]:
        t.update(copy.deepcopy(HORIZON))
    r["details"]["factCoverage"] = {"trades": summary_of(r["details"]["trades"])}
    return r


def corrected(run, **changes):
    """The D015 candidate: one new engine commit, trade 0 changed as given, summaries recomputed."""
    c = copy.deepcopy(run)
    c["runId"] = "run-d015"
    c["manifest"]["engineCommit"] = "c4"
    c["details"]["trades"][0].update(changes)
    c["details"]["factCoverage"]["trades"] = summary_of(c["details"]["trades"])
    return c


class D015ModeTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()
        self.base = v3_run()

    def d015(self, candidate, baseline=None):
        return self.m.compare(baseline or self.base, candidate, mode="d015")

    def test_d015_mode_allows_horizon_changes(self):
        c = corrected(self.base, horizonExpectedBars=69, horizonObservedBars=69, horizonBreached=True,
                      horizonMinDistancePts=-1.0, horizonMinDistanceEm=-0.05, horizonMaePts=51.0, nearShortBarCount=1)
        r = self.d015(c)
        self.assertTrue(r.passed, r.lines)

    def test_d015_mode_rejects_fixed_horizon_change(self):
        r = self.d015(corrected(self.base, horizonExpectedBars=69, distanceAt60mEm=1.9))
        self.assertFalse(r.passed)
        self.assertTrue(any("distanceAt60mEm" in path for _, _, path, _ in r.unexpected))

    def test_d015_mode_rejects_close_change(self):
        self.assertFalse(self.d015(corrected(self.base, closeOtm=False)).passed)

    def test_d015_mode_rejects_pnl_change(self):
        self.assertFalse(self.d015(corrected(self.base, pnl=99.0)).passed)

    def test_d015_mode_rejects_decision_change(self):
        c = corrected(self.base)
        c["details"]["trace"][0]["decision"] = "ENTER"
        self.assertFalse(self.d015(c).passed)

    def test_d015_mode_summary_mismatch_fails(self):
        c = corrected(self.base, horizonBreached=True)
        c["details"]["factCoverage"]["trades"]["horizonBreached"]["true"] = 0  # inconsistent with its trades
        r = self.d015(c)
        self.assertFalse(r.passed)
        self.assertFalse(r.checks["Candidate Horizon Summary Consistent"])

    def test_d015_mode_baseline_summary_mismatch_fails(self):
        base = v3_run()
        base["details"]["factCoverage"]["trades"]["horizonComplete"] = 0
        r = self.d015(corrected(base), baseline=base)
        self.assertFalse(r.checks["Baseline Horizon Summary Consistent"])
        self.assertFalse(r.passed)

    def test_d015_mode_breached_false_to_null_with_consistent_summary_passes(self):
        c = corrected(self.base, horizonExpectedBars=69, horizonComplete=False, horizonBreached=None)
        self.assertTrue(self.d015(c).passed)

    def test_d015_mode_near_count_null_to_int_passes(self):
        base = v3_run()
        base["details"]["trades"][0].update(horizonObservedBars=0, horizonComplete=False, horizonBreached=None,
                                            horizonMinDistancePts=None, horizonMinDistanceEm=None,
                                            horizonMaePts=None, horizonMaeEm=None, horizonMfePts=None,
                                            horizonMfeEm=None, nearShortBarCount=None)
        base["details"]["factCoverage"]["trades"] = summary_of(base["details"]["trades"])
        c = corrected(base, horizonExpectedBars=69, horizonObservedBars=1, horizonMinDistancePts=30.0,
                      horizonMinDistanceEm=1.5, horizonMaePts=0.0, horizonMaeEm=0.0, horizonMfePts=1.0,
                      horizonMfeEm=0.05, nearShortBarCount=0)
        self.assertTrue(self.m.compare(base, c, mode="d015").passed)
        self.assertFalse(self.m.compare(base, c).passed)  # the default mode stays strict

    def test_d015_mode_rejects_unrelated_type_change(self):
        self.assertFalse(self.d015(corrected(self.base, horizonBreached="yes")).passed)

    def test_d015_mode_rejects_null_to_wrong_type(self):
        base = v3_run()
        base["details"]["trades"][0].update(horizonComplete=False, horizonBreached=None, horizonMaePts=None)
        base["details"]["factCoverage"]["trades"] = summary_of(base["details"]["trades"])
        for change in ({"horizonBreached": "yes"}, {"horizonMaePts": True}, {"nearShortBarCount": None},
                       {"horizonBreached": 1}):
            c = corrected(base, **change)
            if change == {"nearShortBarCount": None}:
                c["details"]["trades"][0]["nearShortBarCount"] = "3"
                base2 = copy.deepcopy(base)
                base2["details"]["trades"][0]["nearShortBarCount"] = None
                self.assertFalse(self.m.compare(base2, c, mode="d015").passed, change)
                continue
            self.assertFalse(self.m.compare(base, c, mode="d015").passed, change)

    def test_d015_mode_rejects_bar_count_jump(self):
        r = self.d015(corrected(self.base, horizonExpectedBars=5))
        self.assertFalse(r.passed)
        self.assertFalse(r.checks["Bar Counts Change By 0 Or +1"])
        self.assertFalse(self.d015(corrected(self.base, horizonObservedBars=70)).passed)
        self.assertTrue(self.d015(corrected(self.base, horizonExpectedBars=69, horizonObservedBars=69)).passed)

    def test_d015_mode_prints_no_values(self):
        c = corrected(self.base, horizonExpectedBars=69, horizonMaePts=123.456, horizonBreached=True)
        r = self.d015(c)
        text = "\n".join(r.lines)
        self.assertTrue(r.passed)
        self.assertIn("horizonMaePts: 1", text)
        self.assertNotIn("123.456", text)
        self.assertNotIn("True", text)

    def test_d015_mode_rejects_new_field(self):
        c = corrected(self.base)
        c["details"]["trades"][0]["newThing"] = 1
        self.assertFalse(self.d015(c).passed)

    def test_default_mode_still_rejects_horizon_change(self):
        self.assertFalse(self.m.compare(self.base, corrected(self.base, horizonExpectedBars=69)).passed)

    def test_cli_mode(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "b.json").write_text(json.dumps(self.base))
            (d / "c.json").write_text(json.dumps(corrected(self.base, horizonExpectedBars=69)))

            def run(*args):
                return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)
            self.assertEqual(run(d / "b.json", d / "c.json", "--mode", "d015").returncode, 0)
            self.assertEqual(run(d / "b.json", d / "c.json").returncode, 1)
            self.assertEqual(run(d / "b.json", d / "c.json", "--mode", "other").returncode, 2)


def rule_counts(trace):
    out = {}
    for step in trace:
        for name, r in step["ruleResults"].items():
            c = out.setdefault(name, {"matched": 0, "notMatched": 0, "unknown": 0})
            c[{"TRUE": "matched", "FALSE": "notMatched", "UNKNOWN": "unknown"}[r]] += 1
    return out


def unknown_warnings(stats):
    return [f"rule '{n}' was UNKNOWN for {c['unknown']} of {c['matched'] + c['notMatched'] + c['unknown']} "
            "evaluations (missing or incompatible facts)" for n, c in stats.items() if c["unknown"] > 0]


def rt_baseline():
    """A run with a real-trade comparison: one extra evaluation per real trade in ruleStats."""
    r = candidate_run()
    r["details"]["trace"][1]["ruleResults"]["a"] = "UNKNOWN"
    stats = rule_counts(r["details"]["trace"])
    stats["a"]["unknown"] += 1  # the real trade's evaluation
    r["ruleStats"] = stats
    r["warnings"] = ["2 date(s) have no data file"] + unknown_warnings(stats)
    r["details"]["realTrades"] = [{"date": "2026-04-01"}]
    return r


def rt_candidate(base):
    c = copy.deepcopy(base)
    c["runId"] = "run-rt"
    c["manifest"]["engineCommit"] = "c5"
    c["details"].pop("realTrades", None)
    c["ruleStats"] = rule_counts(c["details"]["trace"])
    c["warnings"] = ["2 date(s) have no data file"] + unknown_warnings(c["ruleStats"])
    return c


class RealTradesModeTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()
        self.base = rt_baseline()

    def rt(self, cand):
        return self.m.compare(self.base, cand, mode="real-trades")

    def test_real_trades_mode_passes(self):
        r = self.rt(rt_candidate(self.base))
        self.assertTrue(r.passed, r.lines)

    def test_real_trades_mode_requires_realtrades_removed(self):
        c = rt_candidate(self.base)
        c["details"]["realTrades"] = []
        self.assertFalse(self.rt(c).passed)
        base = copy.deepcopy(self.base)
        del base["details"]["realTrades"]
        self.assertFalse(self.m.compare(base, rt_candidate(base), mode="real-trades").passed)

    def test_real_trades_mode_rulestats_mismatch_fails(self):
        c = rt_candidate(self.base)
        c["ruleStats"]["a"]["matched"] += 1
        c["warnings"] = ["2 date(s) have no data file"] + unknown_warnings(c["ruleStats"])
        r = self.rt(c)
        self.assertFalse(r.passed)
        self.assertFalse(r.checks["RuleStats Recomputed From Trace"])

    def test_real_trades_mode_unknown_warning_mismatch_fails(self):
        c = rt_candidate(self.base)
        c["warnings"] = ["2 date(s) have no data file"]  # the UNKNOWN warning is missing
        self.assertFalse(self.rt(c).checks["Unknown Warnings Regenerated"])

    def test_real_trades_mode_other_warning_change_fails(self):
        c = rt_candidate(self.base)
        c["warnings"][0] = "3 date(s) have no data file"
        self.assertFalse(self.rt(c).checks["Other Warnings Unchanged"])

    def test_real_trades_mode_trade_change_fails(self):
        c = rt_candidate(self.base)
        c["details"]["trades"][0]["pnl"] = 9.9
        self.assertFalse(self.rt(c).passed)

    def test_real_trades_mode_drops_removed_positions_warning(self):
        base = copy.deepcopy(self.base)
        base["warnings"].insert(1, "2026-04-03: positions[0].strike: bad (real trades not compared)")
        self.assertTrue(self.m.compare(base, rt_candidate(self.base), mode="real-trades").passed)

    def test_real_trades_mode_missing_trace_fails_not_crashes(self):
        c = rt_candidate(self.base)
        del c["details"]["trace"]
        r = self.rt(c)
        self.assertFalse(r.passed)
        self.assertFalse(r.checks["RuleStats Recomputed From Trace"])
        c = rt_candidate(self.base)
        c["details"]["trace"][0]["ruleResults"] = ["TRUE"]  # not an object
        self.assertFalse(self.rt(c).checks["RuleStats Recomputed From Trace"])

    def test_real_trades_mode_prints_counts(self):
        text = "\n".join(self.rt(rt_candidate(self.base)).lines)
        self.assertIn("Rules recomputed from trace: 1", text)
        self.assertIn("Unknown warnings regenerated: 1", text)

    def test_default_mode_rejects_missing_realtrades(self):
        self.assertFalse(self.m.compare(self.base, rt_candidate(self.base)).passed)

    def test_cli_real_trades_mode(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "b.json").write_text(json.dumps(self.base))
            (d / "c.json").write_text(json.dumps(rt_candidate(self.base)))
            r = subprocess.run([sys.executable, str(SCRIPT), str(d / "b.json"), str(d / "c.json"), "--mode",
                                "real-trades"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
