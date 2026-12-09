"""Synthetic Package B checks. No paths to historical sources or values."""
from datetime import date, timedelta
from hashlib import sha256
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from iracs.artifacts import sha
from iracs.calendar import CLOCKS, Session
from iracs.census_contract import AVAILABILITY, decision_keys, delay_configuration
from iracs.data import validate
from iracs.evaluation import (coverage_value, draw_indices, evaluate, inference, paired, pinball,
                              sensitivity_status, verdict)
from iracs.risk_values import SIDES, labels, rank, validate_values
from iracs.provision import _run_role
from iracs.release import Journal
from iracs.support import HORIZONS, build, project, read_validity
from iracs.value_release import ValueJournal


class PackageB(unittest.TestCase):
    def test_excursion_is_exact_and_excludes_anchor_extrema(self):
        day = "2000-01-03"
        rows = [{"time":"09:55","o":100,"c":100,"h":199,"l":1},
                {"time":"10:00","o":100,"c":100,"h":"101.000000000000000000000000000291","l":"98.1"},
                {"time":"10:10","o":100,"c":100,"h":101,"l":"97.2"}]
        prefix = validate(Session(day),960,rows)
        path = list(labels(prefix,sha(b"test")))
        schedules = [build(read_validity(project(prefix),(day,)),r) for r in range(600,720,5)]
        validate_values(path,schedules,day,prefix.version)
        ccs,pcs = path[:2]
        self.assertEqual(ccs["joint"],pcs["joint"])
        self.assertEqual(ccs["horizons"]["H15"]["observedMae"],"1.000000000000000000000000000291")
        self.assertEqual(pcs["horizons"]["H15"]["observedMae"],"2.8")
        self.assertEqual(ccs["horizons"]["H15"]["state"],"PARTIAL")
        self.assertIsNone(ccs["horizons"]["H15"]["mae"])
        self.assertEqual(ccs["horizons"]["H15"]["missing"],[610])
        self.assertEqual(path[4]["horizons"]["H15"]["state"],"UNKNOWN")
        self.assertIsNone(path[4]["horizons"]["H15"]["observedMae"])
        schedules[0]["horizons"]["H15"]["state"] = "COMPLETE"
        with self.assertRaises(ValueError):
            validate_values(path,schedules,day,prefix.version)

    def test_ranks_and_exact_boundary(self):
        self.assertEqual([rank(p,30) for p in (50,80,90)],[16,25,28])
        self.assertEqual([rank(p,40) for p in (50,80,90)],[21,33,37])
        self.assertGreater(rank(90,3),3)
        just_over = "1.00000000000000000000000000000000001"
        q = {"anchor":"100","mae":"1","bp":"100.0"}
        self.assertEqual(coverage_value(just_over,"100",q),(False,False,True))
        self.assertEqual(coverage_value("1","100",q),(True,False,False))

    def test_bootstrap_and_zero_reference(self):
        sequence = list(draw_indices(11,5,"test",3))
        self.assertEqual(sequence,list(draw_indices(11,5,"test",3)))
        self.assertEqual(sha256(repr(sequence).encode()).hexdigest(),
                         "46b03dcc9a06561c2ecc1f730f6f753d81c221e6476f4b69bbf12a0f7bee5d64")
        self.assertTrue(all(len(r)==11 and all(i in range(11) for i in r) for r in sequence))
        self.assertEqual(pinball(4,5,80),0.19999999999999996)
        self.assertIsNone(paired([[(0,0)]*16]))
        rows = [[(0,1)]*16]+[[(0,0)]*16 for _ in range(9)]
        self.assertGreater(inference(rows,"zero-reference",5)["degenerate"],0)
        self.assertIsNone(inference(rows,"zero-reference",5)["interval"])

    def test_verdict_and_sensitivity(self):
        good = {"status":"SUSPECTED","inclusive":0.86}
        options = dict(points=.03,theta_j=.03,theta_o=.03,theta_all=.03,lower10=.01,tail_a=good,tail_b=good)
        self.assertEqual(verdict(60,20,20,.02,(.001,.10),**options),("PASS",None))
        self.assertEqual(verdict(60,20,20,.02,(0.0,.10),**options)[0],"INCONCLUSIVE")
        self.assertEqual(verdict(60,20,20,.019,(.01,.019),**options)[0],"FAIL")
        self.assertEqual(verdict(60,19,30,None,None),("INCONCLUSIVE","INSUFFICIENT_SUPPORT"))
        self.assertEqual(sensitivity_status(.025,.03,False),"INSUFFICIENT_SUPPORT")
        self.assertEqual(sensitivity_status(.025,.01,True),"CONFIGURATION-SENSITIVE")

    @unittest.skipUnless(os.environ.get("IRACS_ISOLATION_TEST") == "1", "requires reviewed WSL2")
    def test_current_future_and_nested_value_inputs_are_rejected(self):
        day = "2000-01-03"
        config = delay_configuration()
        decisions = [dict(zip(("model","pool","profile","limit"),key), selected=[])
                     for key in decision_keys(config)]
        availability = [{"schema":AVAILABILITY,"day":day,"minute":minute,"inputDigest":sha(b"invented"),
                         "opening_complete":True,"availability":decisions} for minute in CLOCKS]
        envelope = {"schema":"IRACS-ESTIMATE-INPUT-0.1","day":day,"config":config,
                    "availability":availability,"selected":[]}
        with TemporaryDirectory(dir="/home/gary/iracs-data/work") as directory:
            root = Path(directory)
            ledger = ValueJournal(root/"value",Journal(root/"support",(day,),config,"IRACS-DATA-0.2",sha(b"scope")))
            with self.assertRaisesRegex(ValueError,"requires committed prediction"):
                ledger.open(day,lambda: self.fail("OPEN callback must not execute"))
            invalid = [{"selected":[{"day":date,"minute":600,"side":"PCS","mae":"999"}]}
                       for date in (day,"2000-01-04")]
            invalid.append({"current_values":[{"mae":"999"}]})
            for fields in invalid:
                with self.assertRaises(subprocess.CalledProcessError):
                    _run_role("iracs.value_worker",dict(envelope,**fields),[],root,"predictions.jsonl",())
            errors = [p.read_text() for p in root.glob("iracs-role-*/worker.stderr")]
            self.assertEqual(sum("unreleased, duplicate or unselected risk path" in s for s in errors),2)
            self.assertEqual(sum("unexpected estimator envelope fields" in s for s in errors),1)


def synthetic_evaluation(a,b,dates=60):
    forecasts, observations = [], []
    for i in range(dates):
        day = ((date(2000,7,1) if i<30 else date(2000,10,1))+timedelta(days=i%30)).isoformat()
        for minute in range(600,630,5):
            for side in SIDES:
                observations.append({"day":day,"minute":minute,"side":side,"joint":f"{day}-{minute}","anchor":"100",
                                     "horizons":{h:{"state":"COMPLETE","mae":"10","bp":"1000"} for h in HORIZONS}})
                for model in ("REF","REF-ALL","R0","R1","R2"):
                    q = a if model=="R0" else b
                    estimates = {str(p):{"mae":str(q),"bp":str(q*100),"anchor":"100","rank":rank(p,30),
                                         "state":"SUPPORTED"} for p in (50,80,90)}
                    forecasts.append({"day":day,"minute":minute,"side":side,"pool":"SHARED","profile":"B","limit":"1.0",
                                      "model":model,"state":"SUPPORTED","n":30,"quantiles":{h:estimates for h in HORIZONS}})
    return evaluate(forecasts,observations,"C1")


if __name__ == "__main__":
    unittest.main()
