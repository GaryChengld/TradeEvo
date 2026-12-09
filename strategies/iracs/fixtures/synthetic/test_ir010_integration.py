"""Frozen configuration and authorization tests without historical value inputs."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from iracs.artifacts import canonical, sha
from iracs.census_contract import configuration, decision_keys, forecast_configuration, validation_configuration
import ir010


class IR010Integration(unittest.TestCase):
    def test_frozen_candidate_projection(self):
        expected = ir010.config()
        self.assertEqual(expected["conditions"], ["PRIMARY_1.00","PRIMARY_1.25","PRIMARY_0.75","DELAY5_1.00"])
        self.assertEqual(expected["unsupported"], ["PRIMARY_0.75/C2","PRIMARY_0.75/C3","PRIMARY_0.75/ALL"])
        subset = decision_keys(forecast_configuration(validation_configuration()))
        self.assertEqual(len(subset),15)
        self.assertTrue(set(subset)<set(decision_keys(configuration())))
        self.assertEqual({row[2] for row in subset},{"B"})
        self.assertEqual({row[1] for row in subset},{"SHARED"})

    def test_draft_receipt_rejected_before_data_access(self):
        commit = "a"*40
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            auth = root/"authorization"
            auth.mkdir(mode=0o700)
            frozen = {**ir010.config(),"artifact_root":str(root)}
            draft = ir010.receipt(frozen,commit,"OWNER_AUTHORIZATION_REQUIRED")
            raw = canonical(draft)
            receipt = auth/(ir010.RUN+".json")
            receipt.write_bytes(raw)
            receipt.chmod(0o600)
            with (patch.object(ir010,"config",return_value=frozen),
                  patch.object(ir010,"checkout",return_value=commit),
                  patch.object(ir010,"preflight_inputs") as census,
                  patch.object(ir010,"checked_directory") as sources,
                  patch("sys.argv",["ir010.py","--authorization-sha256",sha(raw)])):
                with self.assertRaises(PermissionError):
                    ir010.main()
                census.assert_not_called()
                sources.assert_not_called()
