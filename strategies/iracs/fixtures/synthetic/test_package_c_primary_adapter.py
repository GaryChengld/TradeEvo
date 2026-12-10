"""Regression tests for independently inventoried PRIMARY source artifacts."""
import tempfile
import unittest
from pathlib import Path

from iracs.artifacts import canonical, sha
from iracs.package_c_evaluator import (HORIZONS, _project_ir010_prediction_rows,
    _project_ir010_value_rows, authenticate_artifact_binding)
from package_c_s4_primary_windows import load_primary_calendar
from iracs.artifacts import strict_json


class PrimaryMultiSourceAdapterTest(unittest.TestCase):
    def _source(self, root, name, schema, row, keys):
        artifact_root = root / name
        records = canonical(row)
        manifest = canonical({"schema": "IRACS-MANIFEST-0.1", "recordSchema": schema,
            "keyFields": keys, "rowsSha256": sha(records), "bytes": len(records),
            "count": 1, "lineage": {"source": name}})
        identity = sha(manifest)
        artifact_dir = artifact_root / identity
        artifact_dir.mkdir(parents=True)
        (artifact_dir / "manifest.json").write_bytes(manifest)
        (artifact_dir / "records.jsonl").write_bytes(records)
        files = {}
        for filename in ("manifest.json", "records.jsonl"):
            path = artifact_root / identity / filename
            files[f"{name}/{identity}/{filename}"] = {"sha256": sha(path.read_bytes()),
                                                         "bytes": path.stat().st_size}
        return {"root": str(artifact_root), "identity": identity}, {"files": files}

    def test_support_artifact_uses_its_original_ir009_inventory(self):
        with tempfile.TemporaryDirectory(prefix="iracs-primary-multisource-") as temp:
            root = Path(temp)
            ir009_entry, ir009_inventory = self._source(root / "ir009", "features",
                "IRACS-FEATURES-0.4", {"schema": "IRACS-FEATURES-0.4", "day": "2026-04-01",
                "minute": 600, "inputDigest": "a" * 64}, ("day", "minute"))
            ir010_entry, ir010_inventory = self._source(root / "ir010", "predictions",
                "IRACS-PREDICTION-0.1", {"schema": "IRACS-PREDICTION-0.1", "day": "2026-04-01",
                "minute": 600, "side": "PCS"}, ("day", "minute", "side"))
            feature_manifest, feature_rows = authenticate_artifact_binding(ir009_entry,
                source_root=root / "ir009", inventory=ir009_inventory,
                schema="IRACS-FEATURES-0.4", key_fields=("day", "minute"))
            forecast_manifest, forecast_rows = authenticate_artifact_binding(ir010_entry,
                source_root=root / "ir010", inventory=ir010_inventory,
                schema="IRACS-PREDICTION-0.1", key_fields=("day", "minute", "side"))
            self.assertEqual(feature_manifest["lineage"], {"source": "features"})
            self.assertEqual(forecast_manifest["lineage"], {"source": "predictions"})
            self.assertEqual(len(feature_rows), 1)
            self.assertEqual(len(forecast_rows), 1)

    def test_cross_source_inventory_substitution_fails(self):
        with tempfile.TemporaryDirectory(prefix="iracs-primary-cross-inventory-") as temp:
            root = Path(temp)
            entry, inventory = self._source(root, "features", "IRACS-FEATURES-0.4",
                {"schema": "IRACS-FEATURES-0.4", "day": "2026-04-01", "minute": 600,
                 "inputDigest": "b" * 64}, ("day", "minute"))
            wrong = {"files": {}}
            with self.assertRaisesRegex(ValueError, "own source inventory"):
                authenticate_artifact_binding(entry, source_root=root, inventory=wrong,
                    schema="IRACS-FEATURES-0.4", key_fields=("day", "minute"))

    def test_source_root_escape_fails(self):
        with tempfile.TemporaryDirectory(prefix="iracs-primary-root-escape-") as temp:
            root = Path(temp)
            (root / "features").mkdir()
            entry = {"root": str(root.parent), "identity": "d" * 64}
            with self.assertRaisesRegex(ValueError, "outside its declared sealed source root"):
                authenticate_artifact_binding(entry, source_root=root / "features",
                    inventory={"files": {}}, schema="IRACS-FEATURES-0.4", key_fields=("day", "minute"))

    def test_production_entry_resolves_calendar_from_repository_root(self):
        config_path = Path(__file__).resolve().parents[2] / "config/package-c-s4-primary.json"
        config = strict_json(config_path.read_bytes())
        dates = load_primary_calendar(config)
        self.assertEqual(len(dates), 148)
        self.assertEqual(list(dates), sorted(set(dates)))

    def test_original_ir010_five_horizons_project_and_preserve_until_1545(self):
        horizons = {}
        for index, horizon in enumerate((*HORIZONS, "UNTIL_1545")):
            horizons[horizon] = {"state": "COMPLETE", "end": 600 + (index + 1) * 5,
                "missing": [], "expected": index + 1, "valid": index + 1,
                "observedMae": "1", "mae": "1", "bp": "2", "timeToMae": 5}
        original = {"schema": "IRACS-RISK-VALUES-0.1", "day": "2026-04-01",
            "minute": 600, "side": "PCS", "joint": "a" * 64,
            "contract": "IRACS-DATA-0.2", "source": "b" * 64,
            "anchor": "5000", "anchor_status": "AVAILABLE", "horizons": horizons}
        (projected,) = _project_ir010_value_rows([original])
        self.assertEqual(set(projected["horizons"]), set(HORIZONS))
        self.assertEqual(projected["diagnosticHorizons"]["UNTIL_1545"], horizons["UNTIL_1545"])

    def test_original_forecast_quantile_schema_projects_four_and_preserves_diagnostic(self):
        quantiles = {h: {level: {"rank": 1, "bp": "2", "joint": "a" * 64,
                    "path": ["2026-03-31", 600, "b" * 64], "mae": "1",
                    "anchor": "5000", "state": "SUPPORTED"}
                    for level in ("50", "80", "90")} for h in (*HORIZONS, "UNTIL_1545")}
        original = {"schema": "IRACS-PREDICTION-0.1", "day": "2026-04-01",
            "minute": 600, "side": "PCS", "inputDigest": "c" * 64, "n": 1,
            "selected": [["2026-03-31", 600, "b" * 64]], "quantiles": quantiles,
            "model": "R0", "pool": "SHARED", "profile": "B", "limit": "1.0",
            "state": "SUPPORTED", "reason": None, "comparable_dates": 40}
        (projected,) = _project_ir010_prediction_rows([original])
        self.assertEqual(set(projected["quantiles"]), set(HORIZONS))
        self.assertEqual(projected["diagnosticQuantiles"]["UNTIL_1545"], quantiles["UNTIL_1545"])

    def test_original_forecast_schema_rejects_missing_until_1545(self):
        row = {"schema": "IRACS-PREDICTION-0.1", "day": "2026-04-01",
            "minute": 600, "side": "PCS", "inputDigest": "e" * 64, "n": 0,
            "selected": [], "quantiles": {h: {lvl: {} for lvl in ("50", "80", "90")}
                for h in HORIZONS}, "model": "R0", "pool": "SHARED", "profile": "B",
            "limit": "1.0", "state": "UNKNOWN", "reason": "NO_SUPPORT", "comparable_dates": 0}
        with self.assertRaisesRegex(ValueError, "original five-horizon schema"):
            _project_ir010_prediction_rows([row])

    def test_original_ir010_schema_rejects_missing_or_malformed_until_1545(self):
        row = {"schema": "IRACS-RISK-VALUES-0.1", "day": "2026-04-01",
            "minute": 600, "side": "PCS", "joint": "c" * 64,
            "contract": "IRACS-DATA-0.2", "source": "d" * 64,
            "anchor": "5000", "anchor_status": "AVAILABLE",
            "horizons": {h: {"state": "COMPLETE", "end": 600, "missing": [],
                "expected": 1, "valid": 1, "observedMae": "1", "mae": "1",
                "bp": "2", "timeToMae": 5} for h in HORIZONS}}
        with self.assertRaisesRegex(ValueError, "original five-horizon schema"):
            _project_ir010_value_rows([row])
        row["horizons"]["UNTIL_1545"] = {"state": "COMPLETE"}
        with self.assertRaisesRegex(ValueError, "horizon cell schema"):
            _project_ir010_value_rows([row])


if __name__ == "__main__":
    unittest.main()
