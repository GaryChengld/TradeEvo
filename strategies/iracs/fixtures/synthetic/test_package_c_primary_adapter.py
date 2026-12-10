"""Regression tests for independently inventoried PRIMARY source artifacts."""
import tempfile
import unittest
from pathlib import Path

from iracs.artifacts import canonical, sha
from iracs.package_c_evaluator import authenticate_artifact_binding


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


if __name__ == "__main__":
    unittest.main()
