"""Synthetic tests for scripts/e021-identity.py (no real data)."""
import copy
import importlib.util
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("e021id", HERE / "e021-identity.py")
m = importlib.util.module_from_spec(spec)
sys.modules["e021id"] = m
spec.loader.exec_module(m)

COV = {"entryRows": [
    {"date": "2026-05-04", "entryTime": "10:00:00", "side": "CALL", "status": "FULL", "blocked": True},
    {"date": "2026-05-05", "entryTime": "10:30:00", "side": "PUT", "status": "SHORT", "blocked": True},
    {"date": "2026-05-06", "entryTime": "10:00:00", "side": "PUT", "status": "SHORT", "blocked": False}]}


def trade(date, time, side, pnl):
    return {"date": date, "entryTime": time, "side": side, "netPnl": pnl, "entryFacts": {"spx": 6000.0},
            "ruleResults": {"call-below-vwap": "TRUE"}}


V3 = [trade("2026-05-04", "10:00:00", "CALL", 1), trade("2026-05-05", "10:30:00", "PUT", 2),
      trade("2026-05-06", "10:00:00", "PUT", 3)]


def step(date, time, decision, reason=None, typ=None, call="FALSE", put="FALSE"):
    return {"date": date, "time": time, "decision": decision, "reason": reason, "facts": {"or1000Type": typ},
            "ruleResults": {m.CALL_RULE: call, m.PUT_RULE: put}}


TRACE = [step("2026-05-04", "10:00:00", "NO_TRADE", m.REASON, "FULL", call="TRUE"),
         step("2026-05-04", "10:05:00", "NO_TRADE", "OR_MID_DAY_CLOSED", "FULL", call="TRUE"),
         step("2026-05-05", "10:30:00", "NO_TRADE", m.REASON, "SHORT", put="TRUE"),
         step("2026-05-06", "10:00:00", "OPEN", None, "SHORT")]


def guarded(t):
    """v3's trade as v21 writes it: the same, plus the opening-range facts and the guard rule results."""
    g = copy.deepcopy(t)
    g["entryFacts"] = {"spx": 6000.0, "or1000Type": "SHORT", "or1000Mid": 5998.5, "spxVsOr1000Mid": 1.5}
    g["ruleResults"] = {"call-below-vwap": "TRUE", m.CALL_RULE: "TRUE", m.PUT_RULE: "FALSE"}  # a PUT above Mid: kept
    return g


def run(label, trades, trace=None):
    return {"status": "COMPLETED", "strategy": {"version": 3 if label == "v3" else 21}, "dataDates": ["d"],
            "manifest": {"engineCommit": "abc1234", "engineDirty": False, "dataHash": "h",
                         "assumptions": {"pricingHash": "ph"},
                         "strategyClass": m.GUARD_CLASS if label == "v21" else "v3class"},
            "details": {"trades": trades, "trace": trace or []}}


def runs():
    r = {}
    for c in m.CELLS:
        r[("v3", c)] = run("v3", copy.deepcopy(V3))
        r[("v21", c)] = run("v21", [guarded(V3[2])], copy.deepcopy(TRACE) if c == "1-1" else None)
    return r


def check(r, sha="s"):
    return m.check(COV, sha, r, "abc1234", expected_sha="s")


class IdentityTests(unittest.TestCase):
    def test_pass(self):
        self.assertFalse(any(check(runs()).values()))

    def test_wrong_coverage_or_dirty_or_commit(self):
        self.assertTrue(check(runs(), sha="x")["C1"])
        r = runs()
        r[("v21", "0.6-0.6")]["manifest"]["engineDirty"] = True
        self.assertTrue(check(r)["C1"])
        r = runs()
        r[("v3", "1-1")]["manifest"]["engineCommit"] = "zzz"
        self.assertTrue(check(r)["C1"])

    def test_retained_trade_changed(self):
        r = runs()
        r[("v21", "1.0-0.6")]["details"]["trades"][0]["netPnl"] = 99
        self.assertTrue(check(r)["C2"])

    def test_replacement_trade(self):
        r = runs()
        r[("v21", "1-1")]["details"]["trades"].append(trade("2026-05-07", "11:00:00", "CALL", 1))
        self.assertTrue(check(r)["C2"])

    def test_blocked_set_must_match_exactly(self):
        r = runs()
        r[("v21", "0.6-1.0")]["details"]["trades"].append(copy.deepcopy(V3[1]))  # one fewer removed
        self.assertTrue(check(r)["C3"])
        r = runs()
        r[("v21", "0.6-0.6")]["details"]["trades"] = []  # one more removed
        self.assertTrue(check(r)["C3"])

    def test_trace_type_and_reason(self):
        r = runs()
        r[("v21", "1-1")]["details"]["trace"][0]["facts"]["or1000Type"] = "SHORT"
        self.assertTrue(check(r)["C4"])
        r = runs()
        r[("v21", "1-1")]["details"]["trace"][2]["ruleResults"][m.PUT_RULE] = "FALSE"
        self.assertTrue(check(r)["C4"])
        r = runs()
        r[("v21", "1-1")]["details"]["trace"].append(step("2026-05-04", "11:00:00", "OPEN"))
        self.assertTrue(check(r)["C4"])

    def test_retained_count_and_side_switch(self):
        r = runs()
        r[("v21", "1-1")]["details"]["trades"][0]["side"] = "CALL"  # same date, switched side
        self.assertTrue(check(r)["C2"])
        r = runs()
        for c in m.CELLS:
            r[("v3", c)]["details"]["trades"].append(trade("2026-05-08", "10:00:00", "PUT", 4))
        self.assertTrue(check(r)["C2"])  # v3 has 4 trades and 2 blocked: v21 must keep 2, it keeps 1

    def test_pricing_hash_must_match(self):
        r = runs()
        r[("v21", "0.6-1.0")]["manifest"]["assumptions"]["pricingHash"] = "other"
        self.assertTrue(check(r)["C1"])

    def test_added_fields_are_ignored_but_nothing_else(self):
        r = runs()
        self.assertFalse(check(r)["C2"])                       # only E021's added keys differ: PASS
        r[("v21", "1-1")]["details"]["trades"][0]["entryFacts"]["spx"] = 6001.0
        self.assertTrue(check(r)["C2"])                        # a v3 fact differs: FAIL

    def test_a_retained_trade_whose_own_rule_is_true_fails(self):
        r = runs()
        r[("v21", "0.6-0.6")]["details"]["trades"][0]["ruleResults"][m.PUT_RULE] = "FALSE"
        r[("v21", "0.6-0.6")]["details"]["trades"][0]["ruleResults"][m.CALL_RULE] = "TRUE"
        self.assertFalse(check(r)["C2"])                       # a PUT: the call rule does not matter
        r[("v21", "0.6-0.6")]["details"]["trades"][0]["ruleResults"][m.PUT_RULE] = "TRUE"
        self.assertTrue(check(r)["C2"])

    def test_missing_run(self):
        r = runs()
        del r[("v21", "1.0-0.6")]
        self.assertTrue(check(r)["C1"])


if __name__ == "__main__":
    unittest.main()
