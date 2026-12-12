"""IR011-S3-C targeted synthetic tests: real-schema adapters and the per-date census pipeline. Invented data only."""
import json
import shutil
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import s3b1_fixtures as fx
from s3c_real_fixture import RealFixture
from iracs import s3_adapters as ad
from iracs import s3_receipts as rc
from iracs import s3_census, s3_stream
from iracs.s3_broker import canonical
from iracs.s3_coordinator import Stager, run_days
from iracs.s3_worker import run_worker
from iracs.s3_broker import AccessDenied, Broker, IntegrityError, manifest_identity
from iracs.s3_runner import exact_quantile_capability
from iracs.seqdecision_policy import VARIANTS

GRANTS = {"FORECAST_SUPPORT", "GEOMETRY", "RELEASED_HISTORICAL_PATH_VALUES"}
CORE, REG = "a" * 64, "b" * 64


def run(fix, days=None):
    manifest = fix.manifest
    cal = tuple(manifest["calendar"])
    capability = exact_quantile_capability(manifest)
    out = []
    for day in (days or cal):
        out.append(s3_census.process_day(Broker(fix.root, manifest, GRANTS), day, cal, fx.SETTING, capability))
    return out


class Adapters(unittest.TestCase):
    def test_clock_conversion_is_exact_and_closed(self):
        self.assertEqual(ad.clock_text(600), "10:00")
        self.assertEqual(ad.clock_text(715), "11:55")
        self.assertEqual(ad.clock_minute("11:30"), 690)
        for bad in (599, 720, 601, "600", True, None, 600.0):
            with self.assertRaises(ad.AdapterError):
                ad.clock_text(bad)

    def test_selected_identity_accepts_exactly_a_side_label_or_a_lowercase_sha256(self):
        self.assertEqual(ad.source_identity(["2026-04-01", 600, "PCS"]), ("2026-04-01", 600, "PCS", "SIDE"))
        self.assertEqual(ad.source_identity(["2026-04-01", 600, "a" * 64]), ("2026-04-01", 600, "a" * 64, "DIGEST"))
        for bad in (["2026-04-01", 600, "A" * 64], ["2026-04-01", 600, "a" * 63], ["2026-04-01", "10:00", "PCS"], ["2026-04-01", 600],
                    ["2026-04-01", 600, "PCS", 1], ["2026-04-01", True, "PCS"], ["2026-04-01", 600, None], ["2026-04-01", 600, "XYZ"]):
            with self.assertRaises(ad.AdapterError):
                ad.source_identity(bad)


class RealFormatPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp1, cls.tmp2 = tempfile.TemporaryDirectory(), tempfile.TemporaryDirectory()
        cls.internal, cls.real = fx.Fixture(Path(cls.tmp1.name)), RealFixture(Path(cls.tmp2.name))
        cls.real_days, cls.internal_days = run(cls.real), run(cls.internal)

    @classmethod
    def tearDownClass(cls):
        cls.tmp1.cleanup()
        cls.tmp2.cleanup()

    def test_real_format_gives_the_same_normalized_records_and_decisions_as_the_internal_format(self):
        for real, internal in zip(self.real_days, self.internal_days):
            self.assertEqual(real["decisions"], internal["decisions"])
            strip = lambda r: {k: v for k, v in r.items() if k not in ("sourceSelectedIdentities", "record_sha256")}
            self.assertEqual([strip(r) for r in real["records"]], [strip(r) for r in internal["records"]])

    def test_counts_match_the_registered_shape(self):
        self.assertEqual(sum(len(d["records"]) for d in self.real_days), 12 * 24 * 2 * 3)
        self.assertEqual(sum(len(d["decisions"]) for d in self.real_days), 12 * len(VARIANTS))
        self.assertTrue(all(d["excluded_forecast_rows"] > 0 for d in self.real_days))  # R1, R2 and other settings never adapted

    def test_original_selected_identity_clock_direction_and_digest_stay_distinct(self):
        record = next(r for d in self.real_days for r in d["records"] if r["selectedPathIdentities"])
        for src, norm in zip(record["sourceSelectedIdentities"], record["selectedPathIdentities"]):
            self.assertEqual((src[0], ad.clock_text(src[1])), (norm["date"], norm["clock"]))
            self.assertIn(src[2], ("PCS", "CCS"))
            self.assertEqual(len(norm["inputDigest"]), 64)
            self.assertNotEqual(src[2], norm["inputDigest"])

    def test_aggregation_seals_all_dates_and_matches_between_representations(self):
        manifest = self.real.manifest
        args = (tuple(manifest["calendar"]), manifest, CORE, REG, {}, {"artifact_tier": "SYNTHETIC"})
        a = s3_census.aggregate_days(self.real_days, *args)
        b = s3_census.aggregate_days(self.internal_days, tuple(self.internal.manifest["calendar"]), self.internal.manifest, CORE, REG, {}, {"artifact_tier": "SYNTHETIC"})
        self.assertEqual(a["result"]["decision_seal_sha256"], b["result"]["decision_seal_sha256"])
        self.assertEqual(a["result"]["decision_record_count"], 12 * len(VARIANTS))
        self.assertEqual(a["result"]["normalized_record_count"], 1728)
        self.assertFalse(a["result"]["outcome_fields_opened"])

    def test_tampered_or_reordered_daily_results_are_refused(self):
        manifest = self.real.manifest
        args = (tuple(manifest["calendar"]), manifest, CORE, REG, {}, {})
        with self.assertRaises(IntegrityError):
            s3_census.aggregate_days(list(reversed(self.real_days)), *args)
        bad = deepcopy(self.real_days)
        bad[3]["decisions"][0]["action"] = "ENTER" if bad[3]["decisions"][0]["action"] != "ENTER" else "NO_TRADE"
        with self.assertRaises(IntegrityError):  # identity no longer recomputes
            s3_census.aggregate_days(bad, *args)
        from hashlib import sha256
        from iracs.s3_broker import canonical
        bad[3].pop("day_sha256")
        bad[3]["day_sha256"] = sha256(canonical(bad[3])).hexdigest()  # re-sealed tamper: decisions now disagree with the records
        with self.assertRaises(IntegrityError):
            s3_census.aggregate_days(bad, *args)

    def test_value_reads_are_strictly_chronological_and_selection_bound(self):
        fix = self.real
        broker = Broker(fix.root, fix.manifest, GRANTS)
        day = fx.CALENDAR[10]
        ctx = broker.begin_decision(day)
        vals = broker.capability("values")
        fcap = broker.capability("forecast")
        rows = fcap.read_forecast_day(ctx)
        row = next(r for r in rows if r["model"] == "REF" and r["state"] == "SUPPORTED")
        token = fcap.issue_selection_token(ctx, "REF", "SHARED", "B", "1.0", row["minute"], row["side"])
        paths = vals.read_selected_paths(ctx, token, row["side"])
        self.assertTrue(all(p.day < day for p in paths))
        with self.assertRaises(AccessDenied):  # an unselected path is denied
            vals.read_selected_paths(ctx, token, row["side"], [(fx.CALENDAR[11], row["minute"], "0" * 64)])
        with self.assertRaises(AccessDenied):  # current date denied
            vals._one(ctx, day, row["minute"], row["side"])
        with self.assertRaises(AccessDenied):  # future date denied
            vals._one(ctx, fx.CALENDAR[11], row["minute"], row["side"])
        ctx2 = broker.begin_decision(fx.CALENDAR[11])
        with self.assertRaises(AccessDenied):  # stale context
            vals.read_selected_paths(ctx, token, row["side"])
        self.assertIsNotNone(ctx2)


class DigestRepresentation(unittest.TestCase):
    """Representation B ([date, minute, inputDigest]) and mixed dates produce the same census as representation A."""

    @classmethod
    def setUpClass(cls):
        cls.tmp1, cls.tmp2 = tempfile.TemporaryDirectory(), tempfile.TemporaryDirectory()
        cls.side = RealFixture(Path(cls.tmp1.name))
        cls.mixed = RealFixture(Path(cls.tmp2.name), digest_days=fx.CALENDAR[9:11])
        cls.a, cls.b = run(cls.side), run(cls.mixed)

    @classmethod
    def tearDownClass(cls):
        cls.tmp1.cleanup()
        cls.tmp2.cleanup()

    def test_decisions_and_records_are_equivalent_across_representations(self):
        strip = lambda r: {k: v for k, v in r.items() if k not in ("sourceSelectedIdentities", "record_sha256")}
        for x, y in zip(self.a, self.b):
            self.assertEqual(x["decisions"], y["decisions"])
            self.assertEqual([strip(r) for r in x["records"]], [strip(r) for r in y["records"]])

    def test_original_digest_triples_are_preserved_and_tallied(self):
        digest_day = next(d for d in self.b if d["day"] == fx.CALENDAR[9])
        rec = next(r for r in digest_day["records"] if r["selectedPathIdentities"])
        for src, norm in zip(rec["sourceSelectedIdentities"], rec["selectedPathIdentities"]):
            self.assertEqual(src[2], norm["inputDigest"])
        t = digest_day["source_representation"]
        self.assertGreater(t["selected_digest"], 0)
        self.assertEqual(t["selected_digest_equality_verified"], t["selected_digest"])
        self.assertEqual(t.get("selected_side", 0), 0)
        self.assertGreater(t["witness_digest"], 0)
        side_day = next(d for d in self.b if d["day"] == fx.CALENDAR[11])
        self.assertEqual(side_day["source_representation"].get("selected_digest", 0), 0)

    def test_aggregation_reports_dates_by_representation(self):
        manifest = self.mixed.manifest
        agg = s3_census.aggregate_days(self.b, tuple(manifest["calendar"]), manifest, CORE, REG, {}, {"artifact_tier": "SYNTHETIC"})
        rep = agg["result"]["source_representation"]
        self.assertEqual(rep["dates_digest_only"], list(fx.CALENDAR[9:11]))
        self.assertTrue(set(rep["dates_side_only"]).isdisjoint(rep["dates_digest_only"]))
        self.assertGreater(rep["totals"]["selected_side"], 0)
        self.assertGreater(rep["totals"]["selected_digest"], 0)

    def test_a_single_row_mixing_both_forms_is_accepted_and_counted(self):
        from collections import Counter
        digest = lambda d, m: fx.input_digest(d, ad.clock_text(m))
        row = {"minute": 600, "selected": [["2026-04-01", 600, "PCS"], ["2026-04-02", 600, digest("2026-04-02", 600)]],
               "quantiles": {k: {"50": {"path": None}} for k in ad.HORIZON_RENAME}}
        tally = Counter()
        new, original = ad.adapt_forecast(row, digest, tally)
        self.assertEqual(original, [list(i) for i in row["selected"]])
        self.assertEqual(tally["rows_mixed_form"], 1)
        self.assertEqual([i[2] for i in new["selected"]], [digest("2026-04-01", 600), digest("2026-04-02", 600)])


class RealFormatNegatives(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.fix = RealFixture(Path(self.tmp.name))

    def rewrite(self, kind, day, fn):
        path = self.fix.root / kind / f"{day}.jsonl"
        rows = [json.loads(l) for l in path.read_text().splitlines() if l]
        path.write_bytes(fx.dumps([fn(r) for r in rows]))
        self.fix.reinventory()

    def day_result(self, i):
        return run(self.fix, [fx.CALENDAR[i]])[0]

    def test_a_wrong_digest_in_the_third_selected_field_is_refused(self):
        self.rewrite("forecast", fx.CALENDAR[10], lambda r: dict(r, selected=[[s[0], s[1], "a" * 64] for s in r["selected"]]))
        with self.assertRaises(ad.AdapterError):
            self.day_result(10)

    def test_a_mismatched_digest_in_a_quantile_witness_path_is_refused(self):
        def tweak(r):
            if r["model"] != "R0" or not r["selected"]:
                return r
            sel = [[s[0], s[1], fx.input_digest(s[0], ad.clock_text(s[1]))] for s in r["selected"]]
            q = deepcopy(r["quantiles"])
            for lv in q.values():
                for cell in lv.values():
                    if cell["path"] is not None:
                        cell["path"] = [cell["path"][0], cell["path"][1], "b" * 64]
            return dict(r, selected=sel, quantiles=q)
        self.rewrite("forecast", fx.CALENDAR[10], tweak)
        with self.assertRaises(ad.AdapterError):
            self.day_result(10)

    def test_duplicate_identities_after_normalization_are_refused(self):
        def dup(r):
            if r["model"] == "R0" and len(r["selected"]) > 1:
                first = r["selected"][0]
                return dict(r, selected=[first, [first[0], first[1], fx.input_digest(first[0], ad.clock_text(first[1]))]] + r["selected"][2:])
            return r
        self.rewrite("forecast", fx.CALENDAR[10], dup)
        with self.assertRaises(ad.AdapterError):
            self.day_result(10)

    def test_pcs_and_ccs_selected_paths_that_differ_after_normalization_are_refused(self):
        done = []

        def drop(r):
            if not done and r["model"] == "REF" and r["side"] == "PCS" and r["selected"]:
                done.append(1)
                return dict(r, selected=r["selected"][:-1], n=r["n"] - 1, comparable_dates=r["comparable_dates"] - 1)
            return r
        self.rewrite("forecast", fx.CALENDAR[10], drop)
        with self.assertRaises(IntegrityError):
            self.day_result(10)

    def test_a_selected_path_without_an_authenticated_support_record_is_refused(self):
        self.rewrite("forecast", fx.CALENDAR[10], lambda r: dict(r, selected=[["2026-03-15", 600, r["side"]]] + r["selected"][1:])
                     if r["model"] == "REF" and r["selected"] else r)
        with self.assertRaises(Exception):
            self.day_result(10)

    def test_a_value_row_with_the_wrong_contract_or_joint_fails_closed(self):
        self.rewrite("values", fx.CALENDAR[2], lambda r: dict(r, contract="OTHER"))
        with self.assertRaises(IntegrityError):
            self.day_result(10)

    def test_a_value_file_altered_after_inventory_fails_closed(self):
        path = self.fix.root / "values" / f"{fx.CALENDAR[2]}.jsonl"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaises(IntegrityError):
            self.day_result(10)

    def test_integer_minute_outside_the_registered_clocks_is_refused(self):
        self.rewrite("geometry", fx.CALENDAR[10], lambda r: dict(r, minute=601))
        with self.assertRaises(ad.AdapterError):
            self.day_result(10)


class Coordinator(unittest.TestCase):
    """Chronological staging: the coordinator never stages a current- or future-date value file."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        cls.fix = RealFixture(cls.base / "real")
        cls.grants_seen = {}

        def launch(day, grants, outdir):
            cls.grants_seen[day] = list(grants)
            mpath = cls.base / "manifest.json"
            mpath.write_text(json.dumps(cls.fix.manifest))
            return run_worker(str(mpath), str(cls.base / "stage"), grants, str(outdir), day, fx.SETTING, None)

        cls.stager = Stager(cls.fix.root, cls.base / "stage", cls.fix.manifest)
        cls.meta, cls.log = run_days(cls.fix.manifest, cls.stager, cls.base / "out", launch)
        cls.days = [json.loads(Path(m["path"]).read_bytes()) for m in cls.meta]  # full bodies, for the in-memory reference only

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_value_files_are_staged_only_for_strictly_later_decisions(self):
        for entry in self.log:
            if entry["kind"] == "values":
                self.assertLess(entry["day"], entry["staged_for_decision_date"])

    def test_each_value_file_is_staged_and_hashed_exactly_once(self):
        keys = [(e["kind"], e["relative_path"]) for e in self.log]
        self.assertEqual(len(keys), len(set(keys)))

    def test_grant_lists_hold_no_current_or_future_value_file(self):
        for day, grants in self.grants_seen.items():
            values = [g for g in grants if "values" in Path(g).parts]
            self.assertTrue(all(Path(g).stem < day for g in values))
            self.assertEqual(len(values), fx.CALENDAR.index(day))
            self.assertFalse([g for g in grants if Path(g).stem > day])

    def test_decisions_equal_the_single_process_path(self):
        expected = run(self.fix)
        for a, b in zip(self.days, expected):
            self.assertEqual(a["decisions"], b["decisions"])

    def test_independent_verifier_reproduces_the_pipeline_exactly(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("s3c_verify", Path(__file__).resolve().parents[1] / "tools" / "s3c_independent_verify.py")
        verify = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(verify)
        manifest = self.fix.manifest
        agg = s3_census.aggregate_days(self.days, tuple(manifest["calendar"]), manifest, CORE, REG, {}, {"artifact_tier": "SYNTHETIC"})
        out = self.base / "census-out"
        out.mkdir(exist_ok=True)
        s3_census.write_outputs(agg, self.log, out)
        mpath = self.base / "verify-manifest.json"
        mpath.write_text(json.dumps(manifest))
        report = self.base / "verification.json"
        verdict = verify.main(str(self.fix.root), str(mpath), str(out), str(report))
        self.assertEqual(verdict["mismatch_counts"], {}, verdict)
        self.assertEqual(verdict["result"], "PASS")

    def test_decision_seal_verification_returns_the_calendar_and_raises_on_tampering(self):
        from iracs.seqdecision_evaluation import verify_decision_seal
        manifest = self.fix.manifest
        agg = s3_census.aggregate_days(self.days, tuple(manifest["calendar"]), manifest, CORE, REG, {}, {"artifact_tier": "SYNTHETIC"})
        self.assertEqual(tuple(verify_decision_seal(agg["decision_bundle"], CORE, REG)), tuple(manifest["calendar"]))
        with self.assertRaises(PermissionError):
            verify_decision_seal(agg["decision_bundle"], "0" * 64, REG)
        src = (Path(__file__).resolve().parents[1] / "tools" / "s3c_run_census.py").read_text(encoding="utf-8")
        self.assertIn("verify_seal_file(", src)  # the run tool checks the streamed seal file; the bundle check above covers the in-memory contract
        self.assertNotIn("if problems", src)

    def test_summary_reports_a_to_e_without_outcomes(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("s3c_sum", Path(__file__).resolve().parents[1] / "tools" / "s3c_summarize.py")
        summ = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(summ)
        manifest = self.fix.manifest
        agg = s3_census.aggregate_days(self.days, tuple(manifest["calendar"]), manifest, CORE, REG, {}, {"artifact_tier": "SYNTHETIC"})
        out = self.base / "census-out-sum"
        out.mkdir(exist_ok=True)
        s3_census.write_outputs(agg, self.log, out)
        summ.main(str(out), str(self.base / "summary.json"))
        data = json.loads((self.base / "summary.json").read_text())
        self.assertEqual(sorted(k for k in data if k[1:2] == "_"), ["A_predictor_availability", "B_risk_admission", "C_sequential_policies",
                                                                    "D_primary_comparisons", "E_exact_q_diagnostics"])
        self.assertEqual(len(data["C_sequential_policies"]), 26)
        self.assertEqual(set(data["D_primary_comparisons"]), {"PCMP1", "PCMP2", "PCMP3", "PCMP4", "PCMP5"})
        self.assertFalse(data["outcome_fields_used"])
        text = json.dumps(data)
        for banned in ("SAFE_RATE", "bootstrap", "verdict_value", "SEY"):
            self.assertNotIn(banned, text)

    def test_independent_verifier_detects_a_tampered_normalized_record(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("s3c_verify2", Path(__file__).resolve().parents[1] / "tools" / "s3c_independent_verify.py")
        verify = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(verify)
        manifest = self.fix.manifest
        agg = s3_census.aggregate_days(self.days, tuple(manifest["calendar"]), manifest, CORE, REG, {}, {"artifact_tier": "SYNTHETIC"})
        agg["records"] = deepcopy(agg["records"])
        victim = next(r for r in agg["records"] if r["J"])
        victim["J"] -= 1
        out = self.base / "census-out-bad"
        out.mkdir(exist_ok=True)
        s3_census.write_outputs(agg, self.log, out)
        mpath = self.base / "verify-manifest-bad.json"
        mpath.write_text(json.dumps(manifest))
        verdict = verify.main(str(self.fix.root), str(mpath), str(out), str(self.base / "verification-bad.json"))
        self.assertEqual(verdict["result"], "FAIL")
        self.assertIn("J", verdict["mismatch_counts"])

    def test_unreleased_history_is_refused(self):
        m = deepcopy(self.fix.manifest)
        m["release_index"][fx.CALENDAR[2]]["available_from"] = fx.CALENDAR[9]
        m["manifest_sha256"] = manifest_identity(m)
        stager = Stager(self.fix.root, self.base / "stage2", m)
        with self.assertRaises(AccessDenied):
            run_days(m, stager, self.base / "out2", lambda d, g, o: {"day": d})


BINDINGS = {"protocol_core_hash": "a" * 64, "registration_hash": "b" * 64, "registration_commit": "1" * 40, "s2_implementation_commit": "2" * 40,
     "s3_integration_commit": "3" * 40, "artifact_manifest_sha256": "d" * 64, "authorization_record_sha256": "c" * 64,
     "calendar_hash": "e" * 64, "traceability_identity": "f" * 64, "guard_projection_sha256": "9" * 64,
     "amendment_id": rc.AMENDMENT_001_ID, "reason_map_identity": "8" * 64, "artifact_tier": "HISTORICAL",
     "execution_environment": {"name": "WSL2", "os_isolation_tested": True}}
EXPECTED_IDS = {k: BINDINGS[k] for k in ("protocol_core_hash", "registration_hash", "authorization_record_sha256", "artifact_manifest_sha256",
                              "s3_integration_commit", "traceability_identity", "calendar_hash", "reason_map_identity")}


class CensusAuthorization(unittest.TestCase):
    """Negative authorization cases for the dedicated census path (invented identities)."""

    B = BINDINGS
    EXPECTED = EXPECTED_IDS
    ACCESS = {"field_level_grants": {"x": ["y"]}, "forbidden_fields": ["evaluation"], "denied_artifacts": ["evaluation", "delay5"],
              "release_restrictions": dict(rc.REQUIRED_RELEASE)}

    def census(self, grants=("FORECAST_SUPPORT", "GEOMETRY", "RELEASED_HISTORICAL_PATH_VALUES"), **over):
        r = rc.draft_receipt(rc.CENSUS, self.B, list(grants), access=self.ACCESS, structural_receipt_identity="5" * 64, preflight_hash="6" * 64)
        r["status"] = "AUTHORIZED"
        r["authorization"] = {"authorized": True, "method": rc.WRITTEN_APPROVAL, "owner_identity": "Owner", "authorized_at_utc": "2026-12-11T19:00:01Z",
                              "signature": None, "acknowledgement": "written", "scope": "OUTCOME_FREE_CENSUS_ONLY"}
        for k, v in over.items():
            r[k] = v
        r["receipt_identity_sha256"] = rc.receipt_identity(r)
        return r

    def check(self, receipt, expected=None):
        return rc.validate_receipt(receipt, rc.CENSUS, expected or self.EXPECTED, structural_identity="5" * 64)

    def test_valid_census_receipt_under_written_approval_grants_exactly_the_census_classes(self):
        self.assertEqual(self.check(self.census()), {"FORECAST_SUPPORT", "GEOMETRY", "RELEASED_HISTORICAL_PATH_VALUES"})

    def test_every_mismatched_trusted_identity_is_refused(self):
        for key, bad in (("protocol_core_hash", "0" * 64), ("registration_hash", "0" * 64), ("artifact_manifest_sha256", "0" * 64),
                         ("authorization_record_sha256", "0" * 64), ("s3_integration_commit", "0" * 40),
                         ("traceability_identity", "0" * 64), ("calendar_hash", "0" * 64), ("reason_map_identity", "0" * 64)):
            with self.subTest(key=key), self.assertRaises(rc.ReceiptError):
                self.check(self.census(), dict(self.EXPECTED, **{key: bad}))

    def test_missing_trusted_identities_and_a_signature_are_refused(self):
        for drop in ("protocol_core_hash", "registration_hash", "authorization_record_sha256", "artifact_manifest_sha256"):
            with self.subTest(drop=drop), self.assertRaises(rc.ReceiptError):
                self.check(self.census(), {k: v for k, v in self.EXPECTED.items() if k != drop})
        signed = self.census()
        signed["authorization"]["signature"] = "invented"
        signed["receipt_identity_sha256"] = rc.receipt_identity(signed)
        with self.assertRaises(rc.ReceiptError):
            self.check(signed)

    def test_receipt_authority_and_class_cannot_be_swapped(self):
        r = self.census()
        r["authority"] = rc.AUTHORITY[rc.STRUCTURAL]
        r["receipt_identity_sha256"] = rc.receipt_identity(r)
        with self.assertRaises(rc.ReceiptError):
            self.check(r)
        with self.assertRaises(rc.ReceiptError):  # a structural receipt cannot be used as a census receipt
            rc.validate_receipt(self.census(grants=("STRUCTURAL_METADATA",)), rc.CENSUS, self.EXPECTED, structural_identity="5" * 64)

    def test_preflight_structural_binding_and_release_restrictions_are_required(self):
        for field, bad in (("preflight_hash", "not-a-hash"), ("structural_receipt_identity", "4" * 64)):
            with self.subTest(field=field), self.assertRaises(rc.ReceiptError):
                self.check(self.census(**{field: bad}))
        weak = dict(self.ACCESS, release_restrictions=dict(rc.REQUIRED_RELEASE, earlier_dates_only=False))
        with self.assertRaises(rc.ReceiptError):
            self.check(self.census(access=weak))

    def test_scoring_authority_is_never_enabled_and_no_scoring_entry_point_is_reachable_from_census_code(self):
        self.assertFalse(rc.HISTORICAL_EXECUTION_ENABLED)
        with self.assertRaises(rc.ReceiptError):
            rc.validate_receipt(self.census(), rc.SCORING, self.EXPECTED)
        root = Path(__file__).resolve().parents[1]
        forbidden = ("join_outcomes", "classify_outcome", "evaluate_comparison", "verdict_from_intervals", "date_level_metrics",
                     "seqdecision_resampler", "read_outcomes", "evaluation/", "DELAY5")
        files = [root / "src/python/iracs" / n for n in ("s3_census.py", "s3_coordinator.py", "s3_worker.py", "s3_adapters.py")]
        files += [root / "tools" / n for n in ("s3c_run_census.py", "s3c_worker.py", "s3c_build_manifest.py")]
        for path in files:
            text = path.read_text(encoding="utf-8")
            for name in forbidden:
                if name in text and name not in ("evaluation/", "DELAY5"):
                    self.fail(f"{path.name} references scoring entry point {name}")
            self.assertNotIn("import seqdecision_resampler", text)


if __name__ == "__main__":
    unittest.main()


class StreamingEquivalence(unittest.TestCase):
    """The streaming aggregator must reproduce the accepted in-memory reference byte for byte (invented synthetic data only)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        cls.fix = RealFixture(cls.base / "real")
        mpath = cls.base / "manifest.json"
        mpath.write_text(json.dumps(cls.fix.manifest))

        def launch(day, grants, outdir):
            return run_worker(str(mpath), str(cls.base / "stage"), grants, str(outdir), day, fx.SETTING, None)

        cls.stager = Stager(cls.fix.root, cls.base / "stage", cls.fix.manifest)
        cls.meta, cls.log = run_days(cls.fix.manifest, cls.stager, cls.base / "workers", launch)
        cls.bodies = [json.loads(Path(m["path"]).read_bytes()) for m in cls.meta]
        manifest = cls.fix.manifest
        cls.calendar = tuple(manifest["calendar"])
        cls.agg = s3_census.aggregate_days(cls.bodies, cls.calendar, manifest, CORE, REG, {}, {"artifact_tier": "SYNTHETIC"})
        cls.ref = cls.base / "ref"
        cls.ref.mkdir()
        s3_census.write_outputs(cls.agg, cls.log, cls.ref)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def stream(self, name, meta=None, **kw):
        out = self.base / name
        out.mkdir()
        return out, s3_stream.aggregate_stream(meta or self.meta, self.calendar, self.fix.manifest, CORE, REG, {}, {"artifact_tier": "SYNTHETIC"}, out, **kw)

    def test_outputs_are_byte_identical_to_the_in_memory_reference(self):
        out, got = self.stream("s1")
        for name in ("normalized-records.jsonl", "access-audit-log.jsonl", "decision-seal.json", "census-result.json"):
            self.assertEqual((out / name).read_bytes(), (self.ref / name).read_bytes(), name)
        self.assertEqual(got["decision_seal_sha256"], self.agg["decision_bundle"]["payload_sha256"])
        self.assertEqual(got["result"]["normalized_record_chain_sha256"], self.agg["result"]["normalized_record_chain_sha256"])
        self.assertEqual(got["flags"], self.agg["flags"])
        self.assertTrue((out / "census-complete.json").exists())
        self.assertFalse(list(out.glob("*.tmp")))

    def test_the_streamed_seal_verifies_as_a_file(self):
        out, got = self.stream("s2")
        s3_stream.verify_seal_file(out / "decision-seal.json", CORE, REG, self.calendar, got["decision_seal_sha256"])
        with self.assertRaises(PermissionError):
            s3_stream.verify_seal_file(out / "decision-seal.json", "0" * 64, REG, self.calendar, got["decision_seal_sha256"])

    def test_interrupted_finalization_leaves_no_final_names_and_no_marker(self):
        out = self.base / "s3"
        out.mkdir()
        with self.assertRaises(RuntimeError):
            s3_stream.aggregate_stream(self.meta, self.calendar, self.fix.manifest, CORE, REG, {}, {"artifact_tier": "SYNTHETIC"}, out, fail_after=5)
        names = {p.name for p in out.iterdir()}
        self.assertFalse(names & {"census-complete.json", "census-result.json", "decision-seal.json", "normalized-records.jsonl", "access-audit-log.jsonl"})
        self.assertTrue(names)  # only *.tmp remain

    def test_final_names_are_exclusive(self):
        out, _ = self.stream("s4")
        with self.assertRaises(FileExistsError):
            s3_stream.aggregate_stream(self.meta, self.calendar, self.fix.manifest, CORE, REG, {}, {"artifact_tier": "SYNTHETIC"}, out)

    def test_missing_corrupted_swapped_or_misordered_daily_files_are_rejected(self):
        def fresh(name):
            out = self.base / name
            out.mkdir()
            return out
        cal, man, kw = self.calendar, self.fix.manifest, {"artifact_tier": "SYNTHETIC"}
        missing = [dict(m) for m in self.meta]
        missing[3]["path"] = str(self.base / "does-not-exist.json")
        with self.assertRaises(IntegrityError):
            s3_stream.aggregate_stream(missing, cal, man, CORE, REG, {}, kw, fresh("m1"))
        corrupted = self.base / "corrupt.json"
        data = bytearray(Path(self.meta[4]["path"]).read_bytes())
        data[40] ^= 1
        corrupted.write_bytes(bytes(data))
        bad = [dict(m) for m in self.meta]
        bad[4]["path"] = str(corrupted)
        with self.assertRaises(IntegrityError):
            s3_stream.aggregate_stream(bad, cal, man, CORE, REG, {}, kw, fresh("m2"))
        swapped = [dict(m) for m in self.meta]
        swapped[1], swapped[2] = swapped[2], swapped[1]
        with self.assertRaises(IntegrityError):
            s3_stream.aggregate_stream(swapped, cal, man, CORE, REG, {}, kw, fresh("m3"))
        forged = self.base / "forged.json"
        body = dict(self.bodies[6])
        body["excluded_forecast_rows"] = body["excluded_forecast_rows"] + 1  # identity no longer matches
        forged.write_bytes(canonical(body))
        fm = [dict(m) for m in self.meta]
        fm[6] = {"day": fm[6]["day"], **s3_stream.file_meta(forged)}
        with self.assertRaises(IntegrityError):
            s3_stream.aggregate_stream(fm, cal, man, CORE, REG, {}, kw, fresh("m4"))

    def test_streaming_verifier_and_summary_match_the_reference_outputs(self):
        import importlib.util
        tools = Path(__file__).resolve().parents[1] / "tools"
        out, _ = self.stream("s6")
        shutil.copy(self.ref / "staging-log.json", out / "staging-log.json")
        spec = importlib.util.spec_from_file_location("s3c_verify_stream", tools / "s3c_independent_verify.py")
        verify = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(verify)
        mpath = self.base / "vm.json"
        mpath.write_text(json.dumps(self.fix.manifest))
        verdict = verify.main(str(self.fix.root), str(mpath), str(out), str(self.base / "vr.json"))
        self.assertEqual(verdict["mismatch_counts"], {}, verdict)
        self.assertEqual(verdict["result"], "PASS")
        spec = importlib.util.spec_from_file_location("s3c_sum_stream", tools / "s3c_summarize.py")
        summ = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(summ)
        summ.main(str(out), str(self.base / "sum-stream.json"))
        summ.main(str(self.ref), str(self.base / "sum-ref.json"))
        self.assertEqual((self.base / "sum-stream.json").read_bytes(), (self.base / "sum-ref.json").read_bytes())
        spec = importlib.util.spec_from_file_location("s3c_sum_reference", Path(__file__).resolve().parent / "s3c_summarize_reference.py")
        old = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(old)
        old.main(str(self.ref), str(self.base / "sum-old.json"))  # the accepted all-in-memory summarizer
        # the corrected summary differs from the original ONLY in the registered-floor block D and the schema version
        got, was = (json.loads((self.base / n).read_bytes()) for n in ("sum-stream.json", "sum-old.json"))
        self.assertEqual({k: v for k, v in got.items() if k not in ("D_primary_comparisons", "schema")},
                         {k: v for k, v in was.items() if k not in ("D_primary_comparisons", "schema")})
        for cid, old_d in was["D_primary_comparisons"].items():
            new_d = got["D_primary_comparisons"][cid]
            self.assertEqual(new_d["decision_discordant_dates_common_support"], old_d["decision_discordant_dates_common_support"])
            self.assertEqual(new_d["decision_discordant_dates_full_calendar"], old_d["decision_discordant_dates_full_calendar"])
            self.assertEqual(new_d["common_support_coverage_diagnostic"]["a"], old_d["observable_coverage_floor_0.15"]["a"])
            self.assertEqual(new_d["common_support_coverage_diagnostic"]["b"], old_d["observable_coverage_floor_0.15"]["b"])


class StreamingStress(unittest.TestCase):
    """Peak memory must not grow with the total retained daily volume (separate processes; invented data)."""

    HARNESS = Path(__file__).resolve().parent / "s3c_stress.py"

    def run_stage(self, *args):
        import subprocess
        import sys
        proc = subprocess.run([sys.executable, "-B", "-X", "utf8", str(self.HARNESS), *map(str, args)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr[-1500:])
        return json.loads(proc.stdout.strip().splitlines()[-1])

    def test_aggregation_and_summary_memory_is_flat_while_volume_quadruples(self):
        measured = {}
        with tempfile.TemporaryDirectory() as tmp:
            for n in (16, 64):
                base = Path(tmp) / f"n{n}"
                self.run_stage("gen", base, n, 256)
                agg = self.run_stage("agg", base)
                summ = self.run_stage("sum", base)
                measured[n] = (agg, summ)
        small, large = measured[16], measured[64]
        self.assertEqual(large[0]["decisions"], 64 * 26)
        self.assertEqual(large[0]["records"], 64 * 144)
        self.assertGreater(large[0]["input_bytes"], 3.5 * small[0]["input_bytes"])
        self.assertLess(large[0]["peak_rss_mb"], small[0]["peak_rss_mb"] * 1.2 + 6)
        self.assertLess(large[1]["peak_rss_mb"], small[1]["peak_rss_mb"] * 1.2 + 6)

    def test_bounded_readers_equal_whole_file_parsing_and_do_not_grow_with_file_size(self):
        import sys
        import tracemalloc
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
        from s3c_streamutil import iter_jsonl, read_seal
        peaks = {}
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for count in (4000, 16000):
                rows = [{"day": f"2030-01-{i % 28 + 1:02d}", "variant_id": f"V{i % 26:02d}", "blob": "y" * 2000, "n": i} for i in range(count)]
                body = {"calendar": ["2030-01-01"], "phase": "DECISIONS_ONLY", "protocol_core_hash": CORE, "records": rows, "registration_hash": REG, "schema": "S"}
                seal = base / f"seal{count}.json"
                seal.write_bytes(canonical(body))
                lines = base / f"rows{count}.jsonl"
                lines.write_bytes(b"".join(canonical(r) + b"\n" for r in rows))
                tracemalloc.start()
                header, it, trailer = read_seal(seal)
                got = sum(1 for _ in it)
                seal_peak = tracemalloc.get_traced_memory()[1]
                tracemalloc.reset_peak()
                n_lines = sum(1 for _ in iter_jsonl(lines))
                line_peak = tracemalloc.get_traced_memory()[1]
                tracemalloc.stop()
                self.assertEqual((got, n_lines), (count, count))
                self.assertEqual((header["phase"], trailer["registration_hash"], trailer["schema"]), ("DECISIONS_ONLY", REG, "S"))
                if count == 4000:
                    self.assertEqual(list(read_seal(seal)[1]), rows)
                peaks[count] = (seal_peak, line_peak, seal.stat().st_size)
                del rows, body
        self.assertGreater(peaks[16000][2], 3.5 * peaks[4000][2])
        self.assertLess(peaks[16000][0], peaks[4000][0] * 1.3 + 1_000_000)
        self.assertLess(peaks[16000][1], peaks[4000][1] * 1.3 + 100_000)
        self.assertLess(peaks[16000][0], peaks[16000][2] / 5)


class VerifierDigestForm(unittest.TestCase):
    """The independent verifier accepts the sealed digest form (equal to the authenticated support inputDigest) and rejects a wrong digest."""

    def build(self, name, digest_days):
        base = Path(self.tmp.name) / name
        fix = RealFixture(base / "real", digest_days=digest_days)
        mpath = base / "manifest.json"
        mpath.write_text(json.dumps(fix.manifest))

        def launch(day, grants, outdir):
            return run_worker(str(mpath), str(base / "stage"), grants, str(outdir), day, fx.SETTING, None)

        stager = Stager(fix.root, base / "stage", fix.manifest)
        meta, log = run_days(fix.manifest, stager, base / "workers", launch)
        out = base / "out"
        out.mkdir()
        s3_stream.aggregate_stream(meta, tuple(fix.manifest["calendar"]), fix.manifest, CORE, REG, {}, {"artifact_tier": "SYNTHETIC"}, out)
        (out / "staging-log.json").write_bytes(canonical(log))
        return fix, mpath, out

    def verify(self, fix, mpath, out, tag):
        import importlib.util
        spec = importlib.util.spec_from_file_location("s3c_verify_digest_" + tag, Path(__file__).resolve().parents[1] / "tools" / "s3c_independent_verify.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.main(str(fix.root), str(mpath), str(out), str(out.parent / "report.json"))

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_digest_form_dates_verify(self):
        fix, mpath, out = self.build("ok", fx.CALENDAR[9:11])
        verdict = self.verify(fix, mpath, out, "ok")
        self.assertEqual(verdict["mismatch_counts"], {}, verdict)
        self.assertEqual(verdict["result"], "PASS")

    def test_a_wrong_digest_is_refused_by_the_verifier(self):
        fix, mpath, out = self.build("bad", fx.CALENDAR[9:11])
        # the earlier date's support file is altered AND re-inventoried, so its identity still matches the (new) manifest:
        # only the digest equality can catch it
        sup = fix.root / "support" / f"{fx.CALENDAR[0]}.jsonl"
        rows = [json.loads(x) for x in sup.read_text(encoding="utf-8").splitlines() if x]
        for r in rows:
            r["inputDigest"] = "0" * 64
        sup.write_bytes(b"".join(canonical(r) for r in rows))
        fix.reinventory()
        mpath.write_text(json.dumps(fix.manifest))
        with self.assertRaises(AssertionError):
            self.verify(fix, mpath, out, "bad")

    def test_a_file_altered_after_sealing_is_refused_by_identity(self):
        fix, mpath, out = self.build("ident", fx.CALENDAR[9:11])
        sup = fix.root / "support" / f"{fx.CALENDAR[0]}.jsonl"
        sup.write_bytes(sup.read_bytes() + b" \n")
        with self.assertRaises(SystemExit):
            self.verify(fix, mpath, out, "ident")

    def test_a_manifest_that_does_not_match_its_identity_is_flagged(self):
        fix, mpath, out = self.build("manid", fx.CALENDAR[9:11])
        m = json.loads(mpath.read_text())
        m["scope"] = "ALTERED"
        mpath.write_text(json.dumps(m))
        verdict = self.verify(fix, mpath, out, "manid")
        self.assertIn("manifest_identity", verdict["mismatch_counts"])
        self.assertEqual(verdict["result"], "FAIL")

    def test_value_files_without_the_registered_lineage_or_availability_are_refused(self):
        fix, mpath, out = self.build("lineage", fx.CALENDAR[9:11])
        m = json.loads(mpath.read_text())
        m["release_index"][fx.CALENDAR[0]]["lineage"] = "f" * 64
        mpath.write_text(json.dumps(m))
        with self.assertRaises(SystemExit):
            self.verify(fix, mpath, out, "lineage")
        m = json.loads(mpath.read_text())
        m["release_index"][fx.CALENDAR[0]]["lineage"] = m["registered_lineage"]
        m["release_index"][fx.CALENDAR[0]]["available_from"] = fx.CALENDAR[10]  # not yet available to the first digest-form decision
        mpath.write_text(json.dumps(m))
        with self.assertRaises(SystemExit):
            self.verify(fix, mpath, out, "lineage2")

    def test_reports_projection_cache_and_audit_completeness(self):
        fix, mpath, out = self.build("report", fx.CALENDAR[9:11])
        verdict = self.verify(fix, mpath, out, "report")
        self.assertEqual(verdict["result"], "PASS", verdict)
        report = json.loads((out.parent / "report.json").read_text())
        access = report["access_control"]
        self.assertTrue(access["manifest_identity_recomputed_and_matched"])
        self.assertEqual(access["audit"]["issues"], {})
        self.assertTrue(access["audit"]["value_file_sets_equal_to_verifier_derivation_per_date"])
        self.assertIn("compact only", access["value_rows_retained"])
        self.assertGreater(access["authenticated_reads_by_kind"]["values"], 0)

    def test_an_audit_log_missing_a_value_read_or_reading_beyond_the_boundary_is_flagged(self):
        fix, mpath, out = self.build("audit", fx.CALENDAR[9:11])
        log = out / "access-audit-log.jsonl"
        entries = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x]
        first = next(e for e in entries if e["kind"] == "values")
        log.write_bytes(b"".join(canonical(e) for e in entries
                                 if not (e["kind"] == "values" and e["file"] == first["file"] and e["worker_day"] == first["worker_day"])))
        verdict = self.verify(fix, mpath, out, "audit")
        self.assertIn("audit_value_files", verdict["mismatch_counts"])
        # a value read of the decision date itself is outside the boundary
        entries.append(dict(next(e for e in entries if e["kind"] == "values"), worker_day=fx.CALENDAR[0], ctx_day=fx.CALENDAR[0]))
        log.write_bytes(b"".join(canonical(e) for e in entries))
        verdict = self.verify(fix, mpath, out, "audit2")
        self.assertIn("audit_boundary", verdict["mismatch_counts"])
        self.assertEqual(verdict["result"], "FAIL")

    def test_the_projected_load_drops_unlisted_fields_and_keeps_names_only(self):
        fix, mpath, out = self.build("proj", fx.CALENDAR[9:11])
        geo = fix.root / "geometry" / f"{fx.CALENDAR[9]}.jsonl"
        rows = [json.loads(x) for x in geo.read_text(encoding="utf-8").splitlines() if x]
        for r in rows:
            r["rawNetCredit"] = "123.45"
        geo.write_bytes(b"".join(canonical(r) for r in rows))
        fix.reinventory()
        mpath.write_text(json.dumps(fix.manifest))
        import importlib.util
        spec = importlib.util.spec_from_file_location("s3c_verify_proj", Path(__file__).resolve().parents[1] / "tools" / "s3c_independent_verify.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        real = mod.Real(str(fix.root), fix.manifest)
        loaded = real.rows("geometry", fx.CALENDAR[9])
        self.assertTrue(all("rawNetCredit" not in r for r in loaded))
        self.assertEqual(real.dropped["geometry"]["rawNetCredit"], len(rows))
        with self.assertRaises(SystemExit):
            real.rows("values", fx.CALENDAR[0])  # complete value rows are never loadable through the generic reader
