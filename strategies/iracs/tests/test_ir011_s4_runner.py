"""IR011-S4 pure helpers (s4_runner): S4 config binding, sealed-decision reuse, no scoring bypass. Invented data only."""
import copy
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "strategies/iracs/src/python"), str(HERE), str(ROOT)]

import ir011_repair002b_fixtures as fixtures  # noqa: E402
from iracs import s4_runner  # noqa: E402
from iracs.seqdecision_config import load_engine_config, validate_engine_config  # noqa: E402
from iracs.seqdecision_engine import build_stream_registry  # noqa: E402

class NoBypass(unittest.TestCase):
    """Repair 001 (Audit 001 A01): the caller-constructible authority path is removed; s4_runner holds pure helpers only."""

    def test_s4_runner_has_no_scoring_authority_or_publisher(self):
        for name in ("Authority", "execute_authorized", "run_scoring", "publish_result", "verify_published", "outcomes_from_value_files",
                     "SCORING_EXECUTION_ENABLED"):
            self.assertFalse(hasattr(s4_runner, name), name)
        public = sorted(n for n in dir(s4_runner) if not n.startswith("_") and callable(getattr(s4_runner, n))
                        and getattr(getattr(s4_runner, n), "__module__", "") == s4_runner.__name__)
        self.assertEqual(public, ["SealedReuseError", "load_s4_context", "rebuild_day_inputs", "verify_sealed_reuse"])

    def test_the_launcher_is_enabled_but_grants_nothing_without_the_owner_record(self):
        """Activation change 001 (implementation only): the flag is on, and a production launch still needs the owner's record and receipt."""
        from iracs import s4_launcher
        self.assertTrue(s4_launcher.SCORING_EXECUTION_ENABLED)
        self.assertFalse((ROOT / "strategies/iracs" / s4_launcher.REPO_PATHS["owner_authorization"]).exists())   # no owner record exists


class S4Config(unittest.TestCase):
    def test_s4_config_differs_from_s2_only_in_scope_flags_and_amendment_identities(self):
        s2, s4 = load_engine_config(ROOT), s4_runner.load_s4_context(ROOT)[0]
        self.assertEqual({k for k in s2 if s2[k] != s4[k]},
                         {"execution_scope", "historical_access", "historical_scoring", "protocol_core_hash", "registration_hash"})
        self.assertEqual(s4["protocol_core_hash"], "aa0a236aeda22070db5df548eb9ad00e55330cfd27aa9e1387efdd381beda200")
        with self.assertRaises(ValueError):
            validate_engine_config(s4)  # an S4 config never validates as the synthetic S2 scope
        with self.assertRaises(ValueError):
            validate_engine_config(s2, scope="S4")  # and the synthetic S2 config never validates as S4


class SealedReuse(unittest.TestCase):
    CAL = ("2026-04-01", "2026-04-02")
    CAPABILITY = {"R0": False, "REF": False, "RALL": False}

    def body(self, day):
        clocks = [f"{m // 60:02d}:{m % 60:02d}" for m in range(600, 720, 5)]
        records, geometry = [], []
        for clock in clocks:
            for side in ("PCS", "CCS"):
                geometry.append({"minute": clock, "side": side, "state": "VALID", "spot": "5000", "ISD": "20"})
                for predictor in ("R0", "REF", "RALL"):
                    records.append({"day": day, "clock": clock, "side": side, "predictor": predictor, "sessionValid": True,
                                    "normalizedEstimateStatus": "PREDICTION_UNKNOWN", "reasonCode": "FEATURE_UNAVAILABLE", "n": None, "J": None,
                                    "marginalPassingCounts": {}, "selectedPathIdentities": [], "causalAvailable": False, "exactQ": {}})
        return {"day": day, "records": records, "geometry": geometry}

    def test_decisions_recomputed_from_worker_bodies_equal_the_sealed_file_and_tampering_is_caught(self):
        from iracs.s3_census import decision_rows
        data = s4_runner.rebuild_day_inputs([self.body(d) for d in self.CAL], self.CAL, self.CAPABILITY)
        records = sorted([r for item in data for r in decision_rows(item)[2]], key=lambda r: (r["day"], r["variant_id"]))
        sealed = {"calendar": list(self.CAL), "records": records}
        raw = json.dumps(sealed, sort_keys=True).encode()
        import hashlib
        digest = hashlib.sha256(raw).hexdigest()
        report = s4_runner.verify_sealed_reuse(data, raw, digest)
        self.assertTrue(report["decisions_equal_sealed"])
        self.assertEqual(report["dates"], 2)
        bad = copy.deepcopy(sealed)
        bad["records"][3]["action"] = "ENTER" if bad["records"][3]["action"] != "ENTER" else "NO_TRADE"
        raw_bad = json.dumps(bad, sort_keys=True).encode()
        with self.assertRaises(s4_runner.SealedReuseError):
            s4_runner.verify_sealed_reuse(data, raw_bad, hashlib.sha256(raw_bad).hexdigest())
        with self.assertRaises(s4_runner.SealedReuseError):
            s4_runner.verify_sealed_reuse(data, raw, "0" * 64)
        with self.assertRaises(s4_runner.SealedReuseError):
            s4_runner.rebuild_day_inputs([self.body(self.CAL[1]), self.body(self.CAL[0])], self.CAL, self.CAPABILITY)


class ExploratoryStreams(unittest.TestCase):
    """The production launcher path itself is exercised on decoy roots in test_ir011_s4_repair001 (EndToEndDecoyLaunch)."""

    def test_stream_identities_use_the_exploratory_tier_and_differ_from_synthetic(self):
        calendar = fixtures.SMALL_CALENDAR
        core = s4_runner.load_s4_context(ROOT)[1]["protocol_core_hash"]
        explore = build_stream_registry(core, calendar, "EXPLORATORY")
        synthetic = build_stream_registry(core, calendar)
        self.assertEqual(set(explore), set(synthetic))
        self.assertTrue(all(explore[k] != synthetic[k] for k in explore))


if __name__ == "__main__":
    unittest.main()
