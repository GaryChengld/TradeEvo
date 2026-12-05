"""Accounting, boundary, chronology and checkpoint regressions for MR006-S01."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"/"opportunities"))

from phase1.data import BAR, clock
from phase1.scan import Mark, evaluate_path
from realistic_exit.policy import Policy, path_result, prepare
from realistic_exit.valuation import gamma_marks
from signal_experiments.engine import Order, Quote, simulate

T = clock("10:00")+10
END = clock("12:00")
LATE = clock("15:00")
CLOSE = clock("16:00")
D = Policy("D","credit70-stop100-deadline1500",.70,1,None,"15:00",True)
INC = Policy("D-inclusive","credit70-stop100-inclusive-deadline1500",.70,1,None,"15:00",False)
PRICE = {"entry_factor":1,"exit_factor":1,"slippage_points":0,"round_trip_cost":2}
CFG = {"contract_multiplier":100,"indicator_capture_delay_seconds":10,
       "quality":{"maximum_observation_gap_minutes":15,"minimum_credit_points":.2,
                  "minimum_net_return_on_risk":.01,"minimum_hold_minutes":5,"maximum_mae_multiple_of_credit":1,
                  "maximum_oracle_hold_minutes":100},"profit_targets":[],"loss_thresholds":[],
       "policies":[{"id":"old","profit_target":.50,"stop_loss":1,"max_hold_minutes":60}]}


def mark(t,debit,lo=None,hi=None):
    return (t,t-10,debit,lo,hi)


def evaluation(path,policy=D):
    credit,marks = prepare(path,PRICE,5,900,100)
    return path_result(path,credit,marks,policy,5,PRICE,CFG,CLOSE)


class ExitBoundary(unittest.TestCase):
    def test_strict_stop_equality_and_observable_debit(self):
        values=[mark(T,1),mark(T+BAR,2),mark(T+2*BAR,.3)]
        out=evaluation(values)["event"]
        self.assertEqual((out["exit_second"],out["reason"],out["net_pnl_dollars"]),(T+2*BAR,"profit_target",68))
        old=evaluate_path(1,5,values,PRICE,CFG,clock("15:50"),CLOSE,liquidation_mark=clock("12:55")+10)
        self.assertEqual(old["fixed"]["old"]["exit_second"],T+BAR)
        self.assertEqual(evaluation(values,INC)["event"]["exit_second"],T+BAR)
        adverse=evaluation([mark(T,1),mark(T+BAR,2.51)])["event"]
        self.assertAlmostEqual(adverse["net_pnl_dollars"],-153)

    def test_ambiguous_range_and_largest_gap(self):
        path=[mark(T,1),mark(T+BAR,.25,.25,2)]
        one=evaluation(path,INC)
        self.assertTrue(one["event"]["ambiguous"])
        self.assertEqual(one["event"]["debit_points"],2)
        self.assertEqual(one["status"],"unassessable")
        self.assertEqual(evaluation(path)["event"]["reason"],"profit_target")
        gap=evaluation([mark(T,1),mark(T+4*BAR,.2)])
        self.assertFalse(gap["event"]["assessable"])
        self.assertEqual(gap["status"],"unassessable")

    def test_deadline_cutoff_never_uses_later_mark_or_carry(self):
        proxy=clock("14:55")+10
        path=[mark(t,1.2) for t in range(T+BAR,proxy+1,BAR)]
        output=evaluation([mark(T,1),*path,mark(LATE+10,.1)])["event"]
        self.assertEqual((output["exit_second"],output["reason"]),(proxy,"deadline_liquidation"))
        self.assertEqual(output["hold_minutes"],295)
        self.assertAlmostEqual(output["net_pnl_dollars"],-22)
        no_final=evaluation([mark(T,1),*path[:-1],mark(LATE+10,.1)])
        self.assertIsNone(no_final["event"])
        self.assertEqual(no_final["status"],"unassessable")

    def test_no_hold_limit_resolves_after_two_hours(self):
        path=[mark(T,1)]
        path.extend(mark(t,1.1) for t in range(T+BAR,T+26*BAR,BAR))
        path.append(mark(T+26*BAR,.2))
        self.assertEqual(evaluation(path)["event"]["hold_minutes"],130)


class Chronology(unittest.TestCase):
    def test_extending_hold_can_block_another_valid_order(self):
        t2=T+2*BAR
        entries={T:Quote("a",1,5,6000,6010,6015),t2:Quote("b",1,5,6000,6010,6015)}
        orders=[Order(t,t,"ready") for t in entries]
        ticks=list(range(T,T+5*BAR,BAR))
        opts={"start":clock("10:00"),"end":END,"deadline":LATE,"multiplier":100}
        early=simulate(orders,entries,{T+BAR:{"a":{"exit_second":T+BAR}}},ticks,2,2,**opts)
        late=simulate(orders,entries,{T+3*BAR:{"a":{"exit_second":T+3*BAR}}},ticks,2,2,**opts)
        self.assertEqual(len(early[1]),2)
        self.assertEqual(late[0][1]["decision"],"active_position")
        self.assertEqual(len(late[1]),1)

    def test_gamma_is_negative_curvature_of_adjusted_debit(self):
        at=clock("12:55")+10
        call={"policy_key":"D","clock":"0","pricing":"baseline","entry":T,"side":"CALL","spread":"d10w5",
              "risk":{"open_at":{str(clock("13:00")):True,str(clock("14:00")):False},
                      "proxy_exit":False,"unresolved_cutoff":False}}
        book={(T,"CALL","d10w5"):{"direction":"CALL","short_strike":6010,"long_strike":6015,"width":5}}
        class Pricer:
            def price(self,requests,opened,close):
                return {r:(1.5+.1*(r[1]-6000)**2 if r[3]==6010 else .5) for r in requests}
        self.assertEqual(gamma_marks([call],book,{"0":{at-10:Mark(at,6000,17,at-10)}},{"baseline":PRICE},
                                  Pricer(),CLOSE,clock("09:30"),1,100),6)
        self.assertAlmostEqual(call["gamma"][str(clock("13:00"))],-20)
