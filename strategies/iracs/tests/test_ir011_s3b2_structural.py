"""IR011-S3-B2 targeted synthetic tests: structural receipt, projections, guard reader and the inspector.
Invented data only; no real artifact is read."""
import json
import tempfile
import unittest
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from iracs import s3_receipts as rc
from iracs import s3_guard_reader as gr
from iracs.s3_broker import AccessDenied, Broker, manifest_identity, canonical
from iracs.s3_structural import authorization_identity, build_broker_manifest, inspect_structure
from iracs.seqdecision_protocol import AMENDMENT_001_ID

DAYS = ["2026-04-01", "2026-04-02"]
MINUTES = [600 + 5 * i for i in range(24)]
MODELS = ("R0", "REF", "REF-ALL")
H = "a" * 64


def h(s):
    return sha256(s.encode()).hexdigest()


def cells(supported=True):
    out = {}
    for hz in ("H15", "H30", "H60", "H120", "UNTIL_1545"):
        out[hz] = {p: ({"rank": 3, "path": ["2026-03-30", 600, "CCS"], "joint": H, "mae": "1.25", "anchor": "100.5", "bp": "12.4", "state": "SUPPORTED"}
                       if supported else {k: None for k in ("rank", "path", "joint", "mae", "anchor", "bp")} | {"state": "UNKNOWN"})
                   for p in ("50", "80", "90")}
    return out


def build_tree(base: Path, *, break_digest=False):
    cand = {"artifacts": {"forecast": {}, "support": {}, "value": {}}, "pins": {"s4_input_manifest": {"sha256": H}}, "calendar_sha256": H}
    control = {"files": {}}

    def put(rel, rows):
        path = base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        data = b"".join(json.dumps(r, sort_keys=True).encode() + b"\n" for r in rows)
        path.write_bytes(data)
        return {"path": rel, "bytes": len(data), "sha256": sha256(data).hexdigest()}

    geometry = {"entries": {}, "status": "DERIVED_NOT_AN_INDEPENDENT_HISTORICAL_SEAL", "inherited_identities": {}}
    for i, day in enumerate(DAYS):
        fid, sid, vid = h(f"f{day}"), h(f"s{day}"), h(f"v{day}")
        support, forecast, geom = [], [], []
        for m in MINUTES:
            digest = h(f"{day}{m}")
            support.append({"schema": "IRACS-FEATURES-0.4", "contract": "IRACS-DATA-0.2", "day": day, "minute": m, "inputDigest": digest,
                            "eligible": True, "source_present": True, "anchor": "100", "history_complete": True, "opening_complete": True,
                            "ready": {k: True for k in ("R0", "R1", "R2", "REF", "REF-ALL")}, "raw": {"B1": "SECRET-FEATURE"}})
            for side in ("CCS", "PCS"):
                geom.append({"schema": "IRACS-CANDIDATE-GEOMETRY-0.1", "day": day, "minute": m, "side": side, "state": "VALID", "reason": "OK",
                             "sessionEligibility": "ELIGIBLE", "observationContract": "X", "spot": "5000.25", "ISD": "12.5", "rawNetCredit": "SECRET-CREDIT"})
                for model in MODELS:
                    forecast.append({"schema": "IRACS-PREDICTION-0.1", "day": day, "minute": m, "side": side, "model": model, "pool": "SHARED",
                                     "profile": "B", "limit": "1.0", "state": "SUPPORTED", "reason": None, "n": 3, "comparable_dates": 9,
                                     "inputDigest": digest + ("0" if break_digest and m == 600 and model == "R0" and side == "CCS" else ""),
                                     "selected": [["2026-03-30", 600, "CCS"]] * 3, "quantiles": cells()})
        prefix = f"ledgers/PRIMARY/{H}/{day}"
        cand["artifacts"]["forecast"][day] = {"identity": fid, "files": {"manifest": put(f"{prefix}/predictions/{fid}/manifest.json", [{"k": 1}]),
                                                                          "records": put(f"{prefix}/predictions/{fid}/records.jsonl", forecast)}}
        cand["artifacts"]["support"][day] = {"identity": sid, "files": {"manifest": put(f"support/{day}/{sid}/manifest.json", [{"k": 1}]),
                                                                         "records": put(f"support/{day}/{sid}/records.jsonl", support)}}
        cand["artifacts"]["value"][day] = {"identity": vid, "files": {"manifest": {"path": "v/m", "bytes": 1, "sha256": h("m")},
                                                                       "records": {"path": "v/r", "bytes": 1, "sha256": h("r")}}}
        geometry["entries"][day] = {"files": {"manifest": put(f"geo/{day}/manifest.json", [{"k": 1}]), "records": put(f"geo/{day}/records.jsonl", geom)}}
        ids = {p: h(f"{p}{day}") for p in ("O10", "D10", "R10", "O9", "D9", "R9", "S9")}
        chain = [("IR010-001", "OPEN", ids["O10"], ids["D10"], {"support_open": ids["O9"], "values": vid}),
                 ("IR010-001", "DECIDE", ids["D10"], None, {}), ("IR010-001", "RELEASE", ids["R10"], ids["O10"], {"support_release": ids["R9"], "values": vid}),
                 ("IR009-S01-001/run", "OPEN", ids["O9"], ids["D9"], {}), ("IR009-S01-001/run", "DECIDE", ids["D9"], None, {}),
                 ("IR009-S01-001/run", "RELEASE", ids["R9"], ids["O9"], {"features": sid}), ("IR009-S01-001/run", "SEAL", ids["S9"], ids["R9"], {})]
        for origin, phase, ident, parent, payload in chain:
            rel = f"{origin}/ledgers/PRIMARY/{H}/{day}/{phase}/{ident}/records.jsonl" if origin == "IR010-001" else f"{origin}/journal/{H}/{day}/{phase}/{ident}/records.jsonl"
            meta = put("inputs/" + rel, [{"day": day, "parent": parent, "payload": payload, "phase": phase, "schema": "S"}])
            control["files"][rel] = {"sha256": meta["sha256"], "bytes": meta["bytes"], "day": day, "role": "records"}
    guard = {"files": {}}
    decl = {"value_contract": None, "value_contract_status": "DEFERRED", "exact_quantile_capability": {"R0": True, "REF": True, "RALL": True},
            "exact_quantile_capability_evidence": {}}
    return cand, geometry, control, guard, decl


class StructuralFixture:
    def __init__(self, tmp, **kw):
        self.base = Path(tmp)
        cand, geometry, control, guard, decl = build_tree(self.base, **kw)
        # real-layout roots are fixed in the builder; mirror them under the temporary base
        self.manifest = build_broker_manifest(cand, geometry, control, guard, decl)
        for kind, root in self.manifest["roots"].items():
            for rel in self.manifest["inventory"][kind]:
                src = self.base / rel
                if not src.exists() and kind == "control":
                    src = self.base / "inputs" / rel
                dst = self.base / root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                if src.exists() and src != dst:
                    dst.write_bytes(src.read_bytes())

    def broker(self):
        return Broker(self.base, self.manifest, {"STRUCTURAL_METADATA", "STRUCTURAL_FIELDS"})


class ProjectionAndInspection(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_projection_never_returns_feature_quantile_or_credit_content(self):
        fx = StructuralFixture(self.tmp.name)
        fields = fx.broker().capability("fields")
        blob = json.dumps([fields.read_projected(k, DAYS[0]) for k in ("forecast", "support", "geometry")])
        for secret in ("SECRET-FEATURE", "SECRET-CREDIT", "1.25", "100.5", "5000.25", "12.5", "12.4"):
            self.assertNotIn(secret, blob)
        self.assertIn("witness_present", blob)

    def test_projection_refuses_value_kind_and_unknown_dates(self):
        fields = StructuralFixture(self.tmp.name).broker().capability("fields")
        with self.assertRaises(AccessDenied):
            fields.read_projected("values", DAYS[0])
        with self.assertRaises(AccessDenied):
            fields.read_projected("forecast", "2026-01-01")

    def test_a_structural_manifest_cannot_list_value_files(self):
        fx = StructuralFixture(self.tmp.name)
        m = deepcopy(fx.manifest)
        m["inventory"]["values"] = {}
        m["manifest_sha256"] = manifest_identity(m)
        with self.assertRaises(AccessDenied):
            Broker(fx.base, m, {"STRUCTURAL_METADATA"})

    def test_a_structural_capability_set_cannot_read_forecast_or_values(self):
        broker = StructuralFixture(self.tmp.name).broker()
        for name in ("forecast", "values", "geometry"):
            with self.assertRaises(AccessDenied):
                broker.capability(name)

    def test_inspection_counts_and_joins_on_a_complete_synthetic_tree(self):
        report = inspect_structure(StructuralFixture(self.tmp.name).broker())
        cov = report["coverage"]
        self.assertEqual(report["findings"], [])
        self.assertEqual(cov["dates"], 2)
        self.assertEqual(cov["registered_binding"]["expected_keys"], 2 * 24 * 2 * 3)
        self.assertEqual(cov["registered_binding"]["missing_keys"], 0)
        self.assertEqual(cov["joins"]["forecast_input_digest_differs"] if "forecast_input_digest_differs" in cov["joins"] else 0, 0)
        self.assertTrue(cov["clocks"]["identical_across_kinds"])
        self.assertEqual(report["lineage"]["findings"], [])
        c = cov["quantile_cells_by_model"]["R0"]
        self.assertEqual(c["cells"], c["all_witness_fields_present"])

    def test_an_input_digest_mismatch_is_reported_not_repaired(self):
        report = inspect_structure(StructuralFixture(self.tmp.name, break_digest=True).broker())
        self.assertEqual(report["coverage"]["joins"]["forecast_input_digest_differs"], 2)  # two dates, one broken row each
        self.assertTrue(any("joins are incomplete" in f for f in report["findings"]))

    def test_a_broken_lineage_link_is_reported(self):
        fx = StructuralFixture(self.tmp.name)
        m = deepcopy(fx.manifest)
        day = DAYS[0]
        m["lineage_expect"][day]["value"] = "f" * 64
        m["manifest_sha256"] = manifest_identity(m)
        report = inspect_structure(Broker(fx.base, m, {"STRUCTURAL_METADATA", "STRUCTURAL_FIELDS"}))
        self.assertTrue(any("values identity" in f for f in report["lineage"]["findings"]))


class GuardReader(unittest.TestCase):
    def make(self, tmp, calibration):
        root = Path(tmp)
        rec = json.dumps({"conditions": {"PRIMARY_1.00": {"comparisons": {"C1": {"six_clock": {"calibration": calibration}}}},
                          "DELAY5_1.00": {"never": "read"}}, "run_id": "r"}).encode() + b"\n"
        man = b'{"k":1}\n'
        ident = sha256(man).hexdigest()
        d = root / "evaluation" / ident
        d.mkdir(parents=True)
        (d / "manifest.json").write_bytes(man)
        (d / "records.jsonl").write_bytes(rec)
        inv = json.dumps({"files": {f"evaluation/{ident}/manifest.json": {"bytes": len(man), "sha256": ident},
                                    f"evaluation/{ident}/records.jsonl": {"bytes": len(rec), "sha256": sha256(rec).hexdigest()}}}).encode()
        (root / "completion-inventory.json").write_bytes(inv)
        return root, sha256(inv).hexdigest(), ident

    def cal(self, status="ADEQUATE"):
        cell = {f"{s}_{hz}": {"status": status, "coverage": "SECRET-STAT"} for s in ("PCS", "CCS") for hz in ("H15", "H30", "H60", "H120")}
        return {"R0": {"90": {"aggregate": {"status": "ADEQUATE"}, "cells": cell}}, "REF": {"90": {"aggregate": {"status": "ADEQUATE"},
                "cells": {**cell, "PCS_H15": {"status": "UNRESOLVED"}}}}}

    def test_only_status_strings_leave_the_reader_and_missing_models_stay_not_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, inv, ident = self.make(tmp, self.cal())
            out = gr.read_guard_statuses(root, inventory_sha256=inv, d02_identity=ident)
            self.assertNotIn("SECRET-STAT", json.dumps(out))
            self.assertEqual(out["models"]["R0"]["cells"]["CCS_H120"], "ADEQUATE")
            self.assertEqual(out["models"]["REF"]["cells"]["PCS_H15"], "UNRESOLVED")  # per cell, not transferred from R0
            self.assertEqual(out["models"]["REF-ALL"]["aggregate"], "NOT_RECORDED")
            self.assertFalse(out["models"]["REF-ALL"]["source_present"])

    def test_a_tampered_source_or_wrong_identity_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, inv, ident = self.make(tmp, self.cal())
            (root / "evaluation" / ident / "records.jsonl").write_bytes(b'{"x":1}\n')
            with self.assertRaises(gr.GuardSourceError):
                gr.read_guard_statuses(root, inventory_sha256=inv, d02_identity=ident)
            with self.assertRaises(gr.GuardSourceError):
                gr.read_guard_statuses(root, inventory_sha256="0" * 64, d02_identity=ident)

    def test_an_unrecognized_status_is_unresolved_never_adequate(self):
        with tempfile.TemporaryDirectory() as tmp:
            cal = self.cal()
            cal["R0"]["90"]["cells"]["PCS_H30"] = {"status": "FINE"}
            root, inv, ident = self.make(tmp, cal)
            out = gr.read_guard_statuses(root, inventory_sha256=inv, d02_identity=ident)
            self.assertEqual(out["models"]["R0"]["cells"]["PCS_H30"], "UNRESOLVED")

    def test_projection_refuses_fields_outside_the_permitted_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, inv, ident = self.make(tmp, self.cal())
            with self.assertRaises(gr.GuardSourceError):
                gr.project(root, {}, ["conditions"], ["status"])


class StructuralReceipt(unittest.TestCase):
    def expected(self):
        return {"protocol_core_hash": "a" * 64, "registration_hash": "b" * 64, "authorization_record_sha256": "c" * 64,
                "artifact_manifest_sha256": "d" * 64}

    def receipt(self, **over):
        b = {"protocol_core_hash": "a" * 64, "registration_hash": "b" * 64, "registration_commit": "1" * 40,
             "s2_implementation_commit": "2" * 40, "s3_integration_commit": "3" * 40, "artifact_manifest_sha256": "d" * 64,
             "authorization_record_sha256": "c" * 64, "calendar_hash": "e" * 64, "traceability_identity": "t", "amendment_id": AMENDMENT_001_ID,
             "reason_map_identity": "f" * 64, "artifact_tier": "HISTORICAL",
             "execution_environment": {"name": "WSL2", "os_isolation_tested": True}}
        r = rc.draft_receipt(rc.STRUCTURAL, b, ["STRUCTURAL_METADATA", "STRUCTURAL_FIELDS", "GUARD_STATUS"])
        r["status"] = "AUTHORIZED"
        r["authorization"] = {"authorized": True, "method": rc.WRITTEN_APPROVAL, "owner_identity": "Owner", "authorized_at_utc": "2026-12-11T19:43:00Z",
                              "signature": None, "acknowledgement": "written approval", "scope": "structural inspection only"}
        r.update(over)
        r["receipt_identity_sha256"] = rc.receipt_identity(r)
        return r

    def test_valid_written_approval_with_null_signature_is_accepted_for_structural_use(self):
        grants = rc.validate_receipt(self.receipt(), rc.STRUCTURAL, self.expected())
        self.assertEqual(grants, {"STRUCTURAL_METADATA", "STRUCTURAL_FIELDS", "GUARD_STATUS"})

    def test_a_signature_or_missing_trusted_identity_or_wrong_hash_is_refused(self):
        r = self.receipt()
        r["authorization"]["signature"] = "made-up"
        r["receipt_identity_sha256"] = rc.receipt_identity(r)
        with self.assertRaises(rc.ReceiptError):
            rc.validate_receipt(r, rc.STRUCTURAL, self.expected())
        exp = self.expected()
        del exp["authorization_record_sha256"]
        with self.assertRaises(rc.ReceiptError):
            rc.validate_receipt(self.receipt(), rc.STRUCTURAL, exp)
        exp = self.expected()
        exp["authorization_record_sha256"] = "9" * 64
        with self.assertRaises(rc.ReceiptError):
            rc.validate_receipt(self.receipt(), rc.STRUCTURAL, exp)

    def test_untested_isolation_and_value_grants_are_refused(self):
        r = self.receipt()
        r["bindings"]["execution_environment"]["os_isolation_tested"] = None
        r["receipt_identity_sha256"] = rc.receipt_identity(r)
        with self.assertRaises(rc.ReceiptError):
            rc.validate_receipt(r, rc.STRUCTURAL, self.expected())
        r = self.receipt()
        r["grants"] = ["RELEASED_HISTORICAL_PATH_VALUES"]
        r["receipt_identity_sha256"] = rc.receipt_identity(r)
        with self.assertRaises(rc.ReceiptError):
            rc.validate_receipt(r, rc.STRUCTURAL, self.expected())

    def test_written_approval_cannot_authorize_a_census_and_historical_census_stays_disabled(self):
        self.assertFalse(rc.HISTORICAL_EXECUTION_ENABLED)
        census = rc.draft_receipt(rc.CENSUS, self.receipt()["bindings"], ["FORECAST_SUPPORT", "GEOMETRY", "RELEASED_HISTORICAL_PATH_VALUES"])
        census["status"] = "AUTHORIZED"
        census["authorization"] = self.receipt()["authorization"]
        census["receipt_identity_sha256"] = rc.receipt_identity(census)
        with self.assertRaises(rc.ReceiptError):
            rc.validate_receipt(census, rc.CENSUS, self.expected(), structural_identity="x")

    def test_authorization_identity_covers_both_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a.md", Path(tmp) / "b.md"
            a.write_text("one")
            b.write_text("two")
            first = authorization_identity(a, b)["authorization_record_sha256"]
            b.write_text("three")
            self.assertNotEqual(first, authorization_identity(a, b)["authorization_record_sha256"])


if __name__ == "__main__":
    unittest.main()
