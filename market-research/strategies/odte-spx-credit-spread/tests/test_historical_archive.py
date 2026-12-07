"""Focused MR037 regressions using synthetic spread-only records."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from historical_archive_inputs import stage_a_gate
from historical_archive_legacy import CONTRACT, make_position, make_records
from historical_archive_parity import candidate_fields, compare_life, compare_mark
from historical_archive_replay import run_one, services
from historical_archive_run import checkpoint_row
from practical_selection import pricing_settings
from practical_valuation import raw_outcome
from valuation_archive_integration import EARLY, material
from valuation_archive_prototype import schedule
from valuation_archive_writer import publish, read_partition


def example(mode, study="MR019"):
    (_, _, provenance, raw, _), phase = material(mode)
    p = provenance["selectedPosition"]
    close = EARLY
    definition_source = {"study":study,"recordId":p["position_id"],"rawArtifactSha256":"a"*64}
    proof = {"position":p,"phase":phase,"sourceVersion":"b"*64,"configHash":"c"*64,"lineage":definition_source,
             "flags":{},"sessionClose":close,"rawPath":raw}
    d = make_position(p,proof)
    clocks = schedule(p["entry"],close,10)
    return d,list(make_records(d,proof,clocks)),proof,clocks


class HistoricalArchiveTest(TestCase):
    def test_legacy_source_lineage_and_absent_provenance(self):
        for study in ("MR019","MR019-S01"):
            d, rows, proof, clocks = example("incomplete",study)
            self.assertEqual(CONTRACT.validate_bundle(d,rows,proof,EARLY,10),clocks)
            self.assertEqual(d["legacySource"]["study"],study)
            self.assertTrue(all(r["rawShortOptionValue"] is None and r["rawLongOptionValue"] is None for r in rows))
            self.assertTrue(any(r["rawSpreadDebit"] is None for r in rows))
            self.assertTrue(any(r["valuationStatus"]=="PARTIAL" for r in rows))
            self.assertTrue(any(r["rawSpreadDebit"] is not None for r in rows))
            self.assertTrue(all(r["intervalValuationSupport"]["rawDebitAtHigh"] is None for r in rows))
            self.assertTrue(all(r["intervalValuationSupport"]["rawDebitAtLow"] is None for r in rows))

    def test_raw_bounds_and_clipping(self):
        d, rows, proof, _ = example("deadline")
        last = rows[-1]
        self.assertEqual(float(last["rawSpreadDebit"]),10.)
        interval = last["intervalValuationSupport"]
        self.assertEqual((float(interval["rawMinimum"]),float(interval["rawMaximum"])),(10.,10.))
        self.assertTrue(all(float(r["adjustedLiquidationDebit"])==10. for r in last["scenarioValuations"]))
        bad = deepcopy(rows)
        bad[-1]["intervalValuationSupport"]["legacyScenarioBounds"][0]["adjustedMaximum"] = "9"
        with self.assertRaisesRegex(ValueError,"provenance differs"):
            CONTRACT.validate_bundle(d,bad,proof,EARLY,10)

    def test_exact_observable_headroom(self):
        credit = 1.10
        debit = 1.60300000001
        headroom = 2 * credit - debit
        self.assertEqual(compare_mark(credit,str(debit),headroom,"headroom")[0],"STORED_HEADROOM_EXACT")
        self.assertEqual(compare_mark(credit,str(debit),headroom+1e-13,"headroom")[0],"DIFFERENT")
        self.assertEqual(compare_mark(credit,None,headroom,"headroom")[0],"UNSUPPORTED")

    def test_causal_policy_preserves_resolved_and_unresolved(self):
        d, rows, proof, clocks = example("ambiguity")
        with TemporaryDirectory() as directory:
            root=publish(Path(directory),[(d,rows,proof)],close=EARLY,capture_delay=10,contract=CONTRACT)
            marker=read_partition(root)
            with services(proof["phase"]) as service:
                for s in ("baseline","conservative"):
                    cfg=pricing_settings(proof["phase"])[s]
                    as_original=raw_outcome(proof["rawPath"],10,cfg,proof["phase"],EARLY)
                    found=run_one(root,d["positionId"],s,clocks,EARLY,service)
                    ref=candidate_fields(as_original,cfg["round_trip_cost"])
                    differences,_=compare_life(found,ref,cfg["round_trip_cost"])
                    self.assertEqual(differences,{})
                    self.assertEqual(ref["resolved"],s == "conservative")
            self.assertEqual(marker,read_partition(root))

    def test_gate_refuses_full_scope_without_pilot_receipt(self):
        with patch("historical_archive_inputs.git",return_value=""):
            with self.assertRaisesRegex(ValueError,"committed independent Stage A PASS"):
                stage_a_gate()
        with patch("historical_archive_inputs.git",side_effect=["commit","9030b03f90418ad1bd8be877b5ae10ae86913254"]), (
                patch("historical_archive_inputs.pinned",return_value=b'{"gates":{"G06":"FAIL"}}')):
            with self.assertRaisesRegex(ValueError,"Stage A parity gate"):
                stage_a_gate()

    def test_checkpoint_preserves_original_applicability_and_defers_missing(self):
        d, rows, _, clocks = example("incomplete")
        orig={"checkpoint":clocks[6],"scenario":"baseline","applicability":"KNOWN_OPEN",
              "prefix_marks":0,"supported":False,"checkpoint_valuation_present":False}
        val=checkpoint_row(orig,1.1,{r["availableAt"]:r for r in rows})
        self.assertFalse(val["supported"])
        self.assertEqual(val["applicability"],orig["applicability"])
        self.assertIsNone(val["supported_warning"])
        _, rows, _, clocks = example("complete")
        known={r["availableAt"]:r for r in rows}
        known[clocks[6]]["scenarioValuations"][0]["adjustedLiquidationDebit"]="1.650000"
        val=checkpoint_row(orig,1.1,known)
        self.assertTrue(val["supported_warning"])
        self.assertEqual(len(val["new_source_clocks"]),6)
