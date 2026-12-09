"""Exercise the bounded missing-VIX decoder change with invented input only."""
from dataclasses import replace
import json
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

from iracs.artifacts import canonical, sha
from iracs.calendar import Session, clock_text
from iracs.data import DELAY, PRIMARY, extract_raw, input_digest, validate
from iracs.features import build
from iracs.matching import Candidate, matching
from iracs.storage_recovery import COMMITTED_CLOCK_DEFECTS, RUN_ID, decoder_claim, verify_decoder_authority
from iracs.support import project
from test_foundation import DAY, history, synthetic_rows

ABSENT = object()


def raw_payload(vix=ABSENT):
    bars, _ = synthetic_rows()
    market = {"spx": {"candles_5m": [{"t": bar["time"], **{k: bar[k] for k in ("o", "h", "l", "c")}}
                                      for bar in bars]}}
    if vix is not ABSENT:
        market["other_indexes_history"] = vix
    return json.dumps({"market_data": market}).encode()


class DecoderCorrection(unittest.TestCase):
    def test_absent_and_empty_both_use_missing_slots_but_only_absent_is_audited(self):
        for version in (PRIMARY, DELAY):
            with self.subTest(version=version):
                missing_audit, empty_audit = [], []
                absent = extract_raw(raw_payload(), source_audit=missing_audit)
                empty = extract_raw(raw_payload([]), source_audit=empty_audit)
                self.assertEqual(absent, empty)
                self.assertEqual(missing_audit, ["VIX_CHANNEL_ABSENT"])
                self.assertEqual(empty_audit, [])
                prefix = validate(Session(DAY), 605, *absent, version)
                self.assertEqual(prefix.session.source_status, "AVAILABLE")
                self.assertEqual(set(slot.status for slot in prefix.vix.values()), {"ROW_MISSING"})
                self.assertEqual(max(prefix.vix), 605 if version == PRIMARY else 600)
                self.assertEqual(input_digest(prefix), input_digest(validate(Session(DAY), 605, *empty, version)))

    def test_missing_observation_row_and_missing_value_keep_separate_statuses(self):
        _, vix = synthetic_rows()
        for version, requested in ((PRIMARY, 605), (DELAY, 600)):
            with self.subTest(version=version):
                label = clock_text(requested)
                without_row = [row for row in vix if row["time"] != label]
                without_value = [row if row["time"] != label else {"time": label} for row in vix]
                explicit_null = [row if row["time"] != label else {"time": label, "vix": None} for row in vix]
                for rows, status in ((without_row, "ROW_MISSING"), (without_value, "VALUE_MISSING"),
                                     (explicit_null, "VALUE_MISSING")):
                    audit = []
                    prefix = validate(Session(DAY), 605, *extract_raw(raw_payload(rows), source_audit=audit), version)
                    self.assertEqual(prefix.vix[requested].status, status)
                    self.assertEqual(audit, [])

    def test_malformed_container_or_row_is_not_empty_history(self):
        for value in (None, {}, "", "data", 0, True, [None], ["data"], [[]]):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "other_indexes_history"):
                extract_raw(raw_payload(value), source_audit=[])

    def test_previously_supported_inputs_keep_exact_values_and_digests(self):
        bars, vix = synthetic_rows()
        audit = []
        decoded = extract_raw(raw_payload(vix), source_audit=audit)
        self.assertEqual(decoded, (bars, vix))
        self.assertEqual(audit, [])
        for version in (PRIMARY, DELAY):
            original = validate(Session(DAY), 605, bars, vix, version)
            corrected = validate(Session(DAY), 605, *decoded, version)
            self.assertEqual(original, corrected)
            self.assertEqual(input_digest(original), input_digest(corrected))
            self.assertEqual(build(original), build(corrected))

    def test_spx_features_and_support_are_independent_of_vix(self):
        bars, vix = synthetic_rows()
        absent = extract_raw(raw_payload())
        for version in (PRIMARY, DELAY):
            missing = build(validate(Session(DAY), 605, *absent, version))
            original = build(validate(Session(DAY), 605, bars, vix, version))
            self.assertEqual({k: v for k, v in missing.raw.items() if k != "VIXLevel"},
                             {k: v for k, v in original.raw.items() if k != "VIXLevel"})
            self.assertIsNone(missing.raw["VIXLevel"])
            self.assertEqual(project(validate(Session(DAY), 960, *absent, version)),
                             project(validate(Session(DAY), 960, bars, vix, version)))

    def test_reference_eligibility_and_shared_own_historical_pools(self):
        current, days, records = history(60)
        missing = build(validate(Session(DAY), 605, *extract_raw(raw_payload())))
        changed = records[:-1] + [Candidate(replace(missing, day=days[-1]), True)]
        for pool in ("OWN", "SHARED"):
            for model in ("R0", "R1", "R2"):
                with self.subTest(pool=pool, model=model):
                    self.assertEqual(matching(missing, records, model, pool, released_dates=days)["reason"],
                                     "FEATURE_UNAVAILABLE")
        for model in ("REF", "REF-ALL"):
            own = matching(missing, changed, model, "OWN", released_dates=days)
            shared = matching(missing, changed, model, "SHARED", released_dates=days)
            self.assertEqual((own["state"], own["supported_dates"]), ("SUPPORTED", 60))
            self.assertEqual((shared["reason"], shared["supported_dates"]), ("INSUFFICIENT_SUPPORTED_DATES", 59))
            self.assertEqual(matching(missing, records, model, "SHARED", released_dates=days)["state"], "SUPPORTED")
        for model in ("R0", "R1", "R2"):
            self.assertEqual(matching(current, changed, model, "OWN", released_dates=days)["supported_dates"], 59)

    def test_schema_tool_distinguishes_optional_absence_from_bad_structures(self):
        tools = Path(__file__).resolve().parents[2] / "tools"
        with patch.object(sys, "path", [str(tools), *sys.path]):
            inspect = runpy.run_path(str(tools / "ir009_s01_schema_preflight.py"))["inspect_channels"]
        for value, code, outcome in ((ABSENT, "MISSING_ARRAY", "EXPECTED_MISSINGNESS"),
                                     ([], "EMPTY_ARRAY", "EXPECTED_MISSINGNESS"),
                                     (None, "UNEXPECTED_FIELD_TYPE", "MALFORMED_INPUT"),
                                     ([[]], "INVALID_ROW_STRUCTURE", "MALFORMED_INPUT")):
            with self.subTest(code=code):
                finding, = inspect(raw_payload(value))
                self.assertEqual((finding["code"], finding["class"]), (code, outcome))

    def test_authority_requires_corrected_commit_and_rejects_unresolved_schema(self):
        migration = {key: "example" for key in ("configuration_sha256", "effective_configuration_sha256",
                     "source_manifest_sha256", "journal_lineage", "new_storage_root")}
        schema = {"schema": "IRACS-SOURCE-SCHEMA-PREFLIGHT-0.1", "run_id": RUN_ID, "checked": 148,
                  "authenticated": 148, "scientific_configuration_sha256": "example",
                  "source_manifest_sha256": "example", "summary": [COMMITTED_CLOCK_DEFECTS]}
        payload = canonical(schema)
        token = decoder_claim(migration, "migration", "corrected", sha(payload))
        with self.assertRaises(PermissionError):
            verify_decoder_authority(token, migration, "migration", "earlier", payload, {}, None, None)
        changed = canonical({**schema, "summary": [{**COMMITTED_CLOCK_DEFECTS, "occurrences": 7}]})
        with self.assertRaisesRegex(ValueError, "unresolved"):
            verify_decoder_authority(decoder_claim(migration, "migration", "corrected", sha(changed)),
                                     migration, "migration", "corrected", changed, {}, None, None)
