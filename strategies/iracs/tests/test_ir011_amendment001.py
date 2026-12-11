"""IR011 Amendment 001 registration checks: bound to revision 1, tamper-evident, no invented approval."""
import json
from hashlib import sha256
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))
from iracs.seqdecision_protocol import (AMENDMENT_001_RELATIVE_DIR, CORE_RELATIVE_DIR, canonical_json_bytes,  # noqa: E402
                                        load_and_validate_amendment_001, load_and_validate_registration)

REV1_CORE = "0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967"
REV1_REG = "1669a2fa5b40e46e9b78845c715f9ef77b48074ef0ce4933ac83c227daa6df6c"


class Amendment001(unittest.TestCase):
    def test_revision_1_is_preserved_and_amendment_binds_to_it(self):
        rev1 = load_and_validate_registration(ROOT)
        self.assertEqual(rev1["protocol_core_hash"], REV1_CORE)
        self.assertEqual(sha256(canonical_json_bytes(rev1)).hexdigest(), REV1_REG)
        record = load_and_validate_amendment_001(ROOT)
        self.assertNotEqual(record["protocol_core_hash"], REV1_CORE)
        self.assertEqual((record["supersedes_core_hash"], record["supersedes_registration_hash"]), (REV1_CORE, REV1_REG))
        self.assertIsNone(record["authorized_at_utc"])
        self.assertIsNone(record["signature"])

    def test_tampering_with_any_amended_document_or_record_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            for rel in (CORE_RELATIVE_DIR,):
                shutil.copytree(ROOT / rel, Path(tmp) / rel)
            amended = Path(tmp) / AMENDMENT_001_RELATIVE_DIR
            load_and_validate_amendment_001(tmp)
            (amended / "protocol.md").write_bytes((amended / "protocol.md").read_bytes() + b"x\n")
            with self.assertRaises(ValueError):
                load_and_validate_amendment_001(tmp)
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(ROOT / CORE_RELATIVE_DIR, Path(tmp) / CORE_RELATIVE_DIR)
            path = Path(tmp) / AMENDMENT_001_RELATIVE_DIR / "registration_record.json"
            record = json.loads(path.read_text(encoding="utf-8"))
            record["authorized_at_utc"] = "2026-12-11T00:00:00Z"
            path.write_bytes(canonical_json_bytes(record))
            (path.parent / "registration_record.sha256").write_text(sha256(path.read_bytes()).hexdigest() + "\n")
            with self.assertRaises(ValueError):
                load_and_validate_amendment_001(tmp)

    def test_amended_core_changes_only_the_listed_documents(self):
        rev1 = ROOT / CORE_RELATIVE_DIR
        amended = ROOT / AMENDMENT_001_RELATIVE_DIR
        same = [n for n in ("statistical-method.md", "variant-registry.md", "parameter-register.md", "comparison-registry.md")
                if (rev1 / n).read_bytes().replace(b"\r\n", b"\n") == (amended / n).read_bytes()]
        self.assertEqual(len(same), 4)  # variants, parameters, comparisons and statistics are untouched


if __name__ == "__main__":
    unittest.main()
