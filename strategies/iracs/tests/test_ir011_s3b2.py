"""IR011-S3-B2 targeted synthetic tests: per-kind artifact roots and the real-layout manifest adapter."""
import json
import os
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

from iracs.s3_broker import AccessDenied, Broker, IntegrityError, manifest_identity

DAY = "2026-04-01"
DATA = b'{"a":1}\n'


def make(tmp, roots=None, extra_inventory=None, kind_dir="runA/ledgers/2026-04-01/p"):
    root = Path(tmp)
    d = root / kind_dir
    d.mkdir(parents=True, exist_ok=True)
    (d / "records.jsonl").write_bytes(DATA)
    entry = {"sha256": sha256(DATA).hexdigest(), "bytes": len(DATA), "day": DAY, "role": "records"}
    m = {"calendar": [DAY], "registered_lineage": "L", "release_index": {DAY: {"lineage": "L", "available_from": DAY}},
         "inventory": {"forecast": {"2026-04-01/p/records.jsonl": entry}}, "roots": roots if roots is not None else {"forecast": "runA/ledgers"}}
    if extra_inventory:
        m["inventory"].update(extra_inventory)
    m["manifest_sha256"] = manifest_identity(m)
    return root, m


class PerKindRoots(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def read(self, root, m, rel="2026-04-01/p/records.jsonl"):
        return Broker(root, m, {"FORECAST_SUPPORT"})._read("forecast", rel, "t", None)

    def test_valid_per_kind_root_reads_the_sealed_file(self):
        root, m = make(self.tmp.name)
        self.assertEqual(self.read(root, m), DATA)

    def test_absolute_and_drive_and_backslash_roots_are_refused(self):
        for bad in ("/etc", "C:/x", "C:\\x", "runA\\ledgers", "\\\\server\\share"):
            root, m = make(self.tmp.name, roots={"forecast": bad})
            with self.assertRaises(AccessDenied, msg=bad):
                self.read(root, m)

    def test_parent_traversal_root_is_refused(self):
        root, m = make(self.tmp.name, roots={"forecast": "runA/../runA/ledgers"})
        with self.assertRaises(AccessDenied):
            self.read(root, m)

    def test_parent_traversal_in_a_file_path_is_refused(self):
        root, m = make(self.tmp.name)
        e = m["inventory"]["forecast"].pop("2026-04-01/p/records.jsonl")
        m["inventory"]["forecast"]["../x/records.jsonl"] = e
        m["manifest_sha256"] = manifest_identity(m)
        with self.assertRaises(AccessDenied):
            self.read(root, m, "../x/records.jsonl")

    def test_symbolic_link_inside_the_root_is_refused(self):
        root, m = make(self.tmp.name)
        outside = Path(self.tmp.name) / "outside"
        outside.mkdir()
        (outside / "records.jsonl").write_bytes(DATA)
        link = Path(self.tmp.name) / "runA/ledgers/2026-04-01/q"
        try:
            os.symlink(outside, link, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symbolic links are not available here")
        e = m["inventory"]["forecast"]["2026-04-01/p/records.jsonl"]
        m["inventory"]["forecast"]["2026-04-01/q/records.jsonl"] = dict(e)
        m["manifest_sha256"] = manifest_identity(m)
        with self.assertRaises(AccessDenied):
            self.read(root, m, "2026-04-01/q/records.jsonl")

    def test_a_sibling_root_cannot_be_reached_from_another_kind_root(self):
        root, m = make(self.tmp.name)
        sib = Path(self.tmp.name) / "runB"
        sib.mkdir()
        (sib / "secret.jsonl").write_bytes(DATA)
        m["inventory"]["forecast"]["../../../runB/secret.jsonl"] = {"sha256": sha256(DATA).hexdigest(), "bytes": len(DATA), "day": None}
        m["manifest_sha256"] = manifest_identity(m)
        with self.assertRaises(AccessDenied):
            self.read(root, m, "../../../runB/secret.jsonl")

    def test_two_records_files_for_one_date_are_rejected(self):
        root, m = make(self.tmp.name)
        e = dict(m["inventory"]["forecast"]["2026-04-01/p/records.jsonl"])
        (Path(self.tmp.name) / "runA/ledgers/2026-04-01/p/more.jsonl").write_bytes(DATA)
        m["inventory"]["forecast"]["2026-04-01/p/more.jsonl"] = e
        m["manifest_sha256"] = manifest_identity(m)
        with self.assertRaises(IntegrityError):
            Broker(root, m, {"FORECAST_SUPPORT"})._file_for("forecast", DAY)

    def test_a_manifest_role_file_is_not_a_records_file(self):
        root, m = make(self.tmp.name)
        m["inventory"]["forecast"]["2026-04-01/p/records.jsonl"]["role"] = "manifest"
        m["manifest_sha256"] = manifest_identity(m)
        with self.assertRaises(IntegrityError):
            Broker(root, m, {"FORECAST_SUPPORT"})._file_for("forecast", DAY)

    def test_unauthorized_artifact_kinds_are_rejected(self):
        for kind in ("evaluation", "delay5", "evidence"):
            root, m = make(self.tmp.name, extra_inventory={kind: {}})
            with self.assertRaises(AccessDenied, msg=kind):
                Broker(root, m, {"FORECAST_SUPPORT"})
        root, m = make(self.tmp.name, extra_inventory={"ledger_open": {}})
        with self.assertRaises(IntegrityError):
            Broker(root, m, {"FORECAST_SUPPORT"})

    def test_content_tamper_is_detected_under_a_kind_root(self):
        root, m = make(self.tmp.name)
        (Path(self.tmp.name) / "runA/ledgers/2026-04-01/p/records.jsonl").write_bytes(b'{"a":2}\n')
        with self.assertRaises(IntegrityError):
            self.read(root, m)


if __name__ == "__main__":
    unittest.main()
