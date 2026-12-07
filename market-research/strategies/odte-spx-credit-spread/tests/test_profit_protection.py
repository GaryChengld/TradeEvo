"""Focused MR038 regression tests."""
import unittest

from profit_protection import Protection
from profit_protection_diagnostics import giveback
from profit_protection_metrics import classify, paired_day
from realistic_exit.policy import path_result
from valuation_archive_prototype import D


START = 36010
STEP = 300
PHASE = {"contract_multiplier":100,"indicator_capture_delay_seconds":10,"quality":{
    "minimum_credit_points":0.0,"maximum_observation_gap_minutes":15,
    "minimum_net_return_on_risk":0.,"maximum_mae_multiple_of_credit":1.,"minimum_hold_minutes":0.}}
OPEN = {"event":None}


def row(n, debit, interval="SUPPORTED"):
    return {"availableAt":START+n*STEP,"debit":debit,"intervalStatus":interval,
            "status":"OBSERVATION" if debit is not None else "GAP","missingReasonCodes":[]}


class ProtectionTest(unittest.TestCase):
    def test_inclusive_boundaries_and_earlier_activation(self):
        state = Protection()
        for n, debit in ((0,.1),(1,.75),(2,.5000000000000001)):
            self.assertIsNone(state.observe(row(n,debit),START,1.,OPEN)["action"])
        self.assertEqual(state.observe(row(3,.50),START,1.,OPEN)["action"],"ACTIVATED")
        self.assertIsNone(state.observe(row(4,.7499999999999999),START,1.,OPEN)["action"])
        self.assertEqual(state.observe(row(5,.75),START,1.,OPEN)["action"],"PROFIT_PROTECTION")

    def test_current_terminal_original_has_priority(self):
        state = Protection()
        state.observe(row(1,.5),START,1.,OPEN)
        for reason in ("profit_target","stop_loss","ambiguous_target_and_stop","deadline_liquidation"):
            result = state.observe(row(2,2.5),START,1.,{"event":{"reason":reason}})
            self.assertEqual(result["action"],"POLICY_D")

    def test_unsupported_close_permanently_disables_before_activation(self):
        state = Protection()
        self.assertEqual(state.observe(row(1,None),START,1.,OPEN)["state"],"DISABLED")
        self.assertIsNone(state.observe(row(2,.5),START,1.,OPEN)["action"])
        self.assertIsNone(state.activation)

    def test_missing_interval_permanently_disables_after_activation(self):
        state = Protection()
        state.observe(row(1,.5),START,1.,OPEN)
        gap = state.observe(row(2,.85,"MISSING"),START,1.,OPEN)
        self.assertEqual(gap["action"],"PROTECTION_DISABLED_UNSUPPORTED_HISTORY")
        self.assertEqual(state.observe(row(3,1.2),START,1.,OPEN)["state"],"DISABLED")
        self.assertEqual(state.activation,START+STEP)

    def test_intrabar_extrema_do_not_activate(self):
        state = Protection()
        mark = row(1,.8) | {"bounds":{"adjustedMinimum":.1,"adjustedMaximum":1.9}}
        self.assertIsNone(state.observe(mark,START,1.,OPEN)["action"])

    def test_policy_uses_actual_debit_and_single_fee(self):
        mark = (START+STEP,START+STEP-10,1.25,1.,1.4,STEP,True)
        outcome = path_result([(START,)],1.,[mark],D,10.,{"round_trip_cost":4},
                              PHASE,57600,additional_exit=(mark[0],"PROFIT_PROTECTION"))
        self.assertEqual(outcome["event"]["net_pnl_dollars"],-29.)
        self.assertEqual(outcome["event"]["debit_points"],1.25)
        self.assertEqual(outcome["event"]["mae_dollars"],25.)
        no_module = path_result([(START,)],1.,[mark],D,10.,{"round_trip_cost":4},PHASE,57600)
        self.assertIsNone(no_module["event"])

    def test_original_strict_stop_and_target_preempt_module(self):
        for debit, reason in ((2.,"PROFIT_PROTECTION"),(2.01,"stop_loss"),(.30,"profit_target")):
            mark = (START+STEP,START+STEP-10,debit,None,None,STEP,True)
            event = path_result([(START,)],1.,[mark],D,10.,{"round_trip_cost":2},
                                PHASE,57600,additional_exit=(mark[0],"PROFIT_PROTECTION"))["event"]
            self.assertEqual(event["reason"],reason)

    def test_policy_deadline_and_ambiguity_preempt_module(self):
        at = D.proxy(57600,10)
        for when, reason in ((START+STEP,"ambiguous_target_and_stop"),(at,"deadline_liquidation")):
            mark = (when,when-10,.9,.2,2.5,STEP,True)
            event = path_result([(START,)],1.,[mark],D,10.,{"round_trip_cost":2},
                                PHASE,57600,additional_exit=(when,"PROFIT_PROTECTION"))["event"]
            self.assertEqual(event["reason"],reason)

    def test_exact_unchanged_cancellation_and_unknown_bounds(self):
        unresolved = {"pnl":None,"low":-900.,"high":100.}
        self.assertEqual(paired_day(unresolved,unresolved,False)["delta"],0.)
        self.assertEqual(paired_day(unresolved,unresolved,False)["downside_bounds"],(0.,0.))
        identified = paired_day({"pnl":10.,"low":10.,"high":10.},unresolved,True)
        self.assertEqual(identified["bounds"],(-90.,910.))
        self.assertEqual(identified["downside_bounds"],(0.,900.))
        self.assertIsNone(identified["delta"])

    def test_signed_payoff_classification(self):
        sample = ((3,-10,"A_LOSS_AVOIDED"),(-3,-10,"B_LOSS_REDUCED"),(8,2,"C_PROFIT_PRESERVED"),
                  (2,8,"D_PROFIT_SACRIFICED"),(-2,8,"E_PROFIT_TO_LOSS"),(-8,-2,"F_LOSS_INCREASED"),
                  (0,0,"G_EQUAL"))
        for a,b,expected in sample:
            bounds = lambda value: {"pnl":value,"low":value,"high":value}
            result = paired_day(bounds(a),bounds(b),True)
            self.assertEqual(classify(a,b,True),expected)
            self.assertEqual(result["delta"],result["upside"]+result["downside"])

    def test_giveback_never_reads_after_original_exit(self):
        def archived(n,debit):
            return {"availableAt":START+n*STEP,"missingReasonCodes":[],
                    "intervalValuationSupport":{"status":"SUPPORTED"},
                    "scenarioValuations":[{"scenarioId":"baseline","adjustedLiquidationDebit":debit}]}
        diag = giveback([archived(0,1.),archived(1,.8),archived(2,.1)],"baseline",
                        {"exit_event":{"exit_second":START+STEP},"resolved":True,
                         "exit_reason":"deadline_liquidation","pnl":18.},START,1.)
        self.assertIsNone(diag["first_observed_50"])
        self.assertEqual(len(diag["original_path"]),2)
