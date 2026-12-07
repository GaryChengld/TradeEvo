"""MR035 synthetic-only contracts and observational classification."""
from copy import deepcopy
from dataclasses import FrozenInstanceError
import json
from pathlib import Path
import sys
import unittest

from jsonschema import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from archive_readiness_audit import A,B,F,G,J,cause
from realistic_exit.policy import stop_hit
from valuation_archive_fixtures import CONFIG_HASH, REGISTRY, SESSION_CLOSE, demonstration, fixture, outcome
from valuation_archive_prototype import SyntheticArchive, encode, schedule


def build(p, rows, config=CONFIG_HASH):
    return SyntheticArchive.create(p,rows,SESSION_CLOSE,10,REGISTRY,config)


class MR035ArchiveTests(unittest.TestCase):
    def test_immutable_identity_and_copy(self):
        p,rows,_=fixture()
        a=build(p,rows)
        with self.assertRaises(FrozenInstanceError):
            a.clocks=()
        p["shortStrike"]="6060"
        self.assertEqual(json.loads(a.position)["shortStrike"],"6030")
        with self.assertRaisesRegex(ValueError,"strike"):
            build(p,rows)

    def test_version_and_no_strategy_fields(self):
        p,rows,_=fixture()
        with self.assertRaises(ValidationError):
            build(p | {"schemaVersion":"2.0.0"},rows)
        bad=deepcopy(rows)
        bad[0]["futureSLR"]=True
        with self.assertRaises(ValidationError):
            build(p,bad)

    def test_deterministic_numeric_precision_and_order(self):
        p,rows,_=fixture()
        a=build(p,rows)
        self.assertEqual(a.sequence_hash(),build(p,list(reversed(rows))).sequence_hash())
        self.assertEqual(json.loads(a.position)["entrySpot"],"6000.00")
        self.assertNotEqual(encode({"amount":"0.10"}),encode({"amount":"0.1"}))

    def test_early_close_schedule(self):
        self.assertEqual(schedule(36010,46800,10)[-1],46510)
        self.assertEqual(schedule(36010,57600,10)[-1],53710)
        with self.assertRaises(ValueError):
            schedule(36000,46800,10)

    def test_missing_slot_prefix_and_interval(self):
        p,rows,_=fixture("missing")
        a=build(p,rows)
        m=a.manifest("baseline")
        self.assertEqual((m["expectedObservationCount"],m["presentObservationCount"],m["classification"]),
                         (4,3,"DISCONTINUOUS"))
        self.assertEqual((m["firstMissingObservation"],m["completePrefixDuration"]),(a.clocks[1],0))
        p,rows,_=fixture("missing_interval")
        a=build(p,rows)
        m=a.manifest("baseline")
        self.assertEqual((m["completePrefixDuration"],m["completeIntervalSupportDuration"]),(900,0))
        self.assertEqual(outcome(a,"baseline","probe")[0]["reason"],"unresolved_interval")

    def test_source_version_config_and_duplicate_rejection(self):
        p,rows,_=fixture()
        with self.assertRaisesRegex(ValueError,"configuration"):
            build(p,rows,"0"*64)
        with self.assertRaisesRegex(ValueError,"provenance"):
            bad=deepcopy(rows)
            bad[2]["sourceObservationReferences"][0]["sha256"]="0"*64
            build(p,bad)
        with self.assertRaisesRegex(ValueError,"duplicate"):
            build(p,rows+[rows[-1]])
        with self.assertRaisesRegex(ValueError,"position/source/model"):
            build(p,[r | {"positionId":"wrong"} for r in rows])

    def test_clock_guard_and_independent_reader(self):
        p,rows,_=fixture()
        a=build(p,rows)
        x=a.reader(p["positionId"],"baseline")
        y=a.reader(p["positionId"],"conservative")
        self.assertIsNone(x.current_observation())
        with self.assertRaisesRegex(ValueError,"causal"):
            x.next_observation(a.clocks[1])
        first=x.next_observation(a.clocks[0])
        self.assertEqual([r["scenarioId"] for r in first["valuation"]["scenarioValuations"]],["baseline"])
        first["valuation"]["scenarioValuations"][0]["adjustedLiquidationDebit"]="9.99"
        self.assertNotEqual(first,x.current_observation())
        x.close_reader()
        with self.assertRaises(StopIteration):
            x.next_observation(a.clocks[1])
        y.next_observation(a.clocks[0])
        self.assertEqual(y.next_observation(a.clocks[1])["availableAt"],a.clocks[1])

    def test_future_vix_rejected(self):
        p,rows,_=fixture()
        bad=deepcopy(rows)
        bad[1]["vixAvailableAt"]=bad[1]["availableAt"]+1
        with self.assertRaisesRegex(ValueError,"unavailable"):
            build(p,bad)

    def test_d_and_ambiguity_fee_parity(self):
        _,_,results,parity=demonstration()
        self.assertEqual(len(parity),6)
        self.assertFalse(stop_hit(2.,2.,True))
        self.assertTrue(stop_hit(2.01,2.,True))
        by={(r["fixture"],r["scenarioId"]):r for r in results}
        self.assertEqual(by["deadline","baseline"]["reason"],"deadline_liquidation")
        self.assertEqual(by["ambiguous","baseline"]["status"],"UNRESOLVED")
        self.assertIsNone(by["ambiguous","baseline"]["netPayoff"])
        self.assertEqual(by["complete","baseline"]["adjustedExitDebit"],"0.275")
        self.assertAlmostEqual(float(by["complete","baseline"]["netPayoff"]),80.5)

    def test_cause_precedence_avoids_unknown_inference(self):
        self.assertEqual(cause({B,A,F}),A)
        self.assertEqual(cause({G,F}),F)
        self.assertEqual(cause(set()),J)


if __name__=="__main__":
    unittest.main()
