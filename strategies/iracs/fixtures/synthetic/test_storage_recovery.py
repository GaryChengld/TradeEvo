"""Native-storage recovery checks using only the existing invented fixtures."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from iracs.artifacts import canonical, publish, read_verified, sha
from iracs.pipeline import decide_session
from iracs.storage_recovery import (MIGRATION, RUN_ID, checkpoint, copy_verified, inventory, linux_root,
                                    native_storage, open_existing_support, published_inventory, resume_claim,
                                    validate_resume, verify_inventory)
from test_foundation import CONFIG, DAY, NEXT, availability, supported_rows
from test_readiness import journal


@skipUnless(os.environ.get("IRACS_ISOLATION_TEST") == "1", "requires reviewed WSL2")
class StorageRecovery(TestCase):
    def setUp(self):
        self.root = linux_root()
        native_storage(self.root, create=True)
        case = TemporaryDirectory(prefix="synthetic-recovery-", dir=self.root)
        self.addCleanup(case.cleanup)
        self.home = Path(case.name)

    def test_native_publication_repeated_and_no_overwrite(self):
        path = self.home / "publish"
        for index in range(256):
            row = {"schema": "IRACS-SYNTHETIC-RECOVERY-0.1", "k": index}
            key = publish(path, [row], schema=row["schema"], key_fields=("k",), lineage={})
            self.assertEqual(read_verified(path, key, row["schema"])[1], [row])
        self.assertEqual(len(list(path.iterdir())), 256)

        source = self.home / "source"
        source.mkdir(mode=0o700)
        target = self.home / "empty_destination"
        target.mkdir(mode=0o700)
        with self.assertRaises(FileExistsError):
            copy_verified(source, target, inventory(source))
        self.assertEqual(list(target.iterdir()), [])

    def test_reject_wrong_root_and_corrupt_copy(self):
        with self.assertRaisesRegex(PermissionError, "outside"):
            native_storage(Path("/tmp"))
        source = self.home / "source"
        source.mkdir(mode=0o700)
        (source / "evidence.json").write_bytes(b"original")
        alias = source / "alias"
        alias.symlink_to(source / "evidence.json")
        with self.assertRaisesRegex(ValueError, "unsupported"):
            inventory(source)
        alias.unlink()
        expected = inventory(source)
        target = self.home / "migrated"
        copy_verified(source, target, expected)
        (target / "evidence.json").write_bytes(b"modified")
        with self.assertRaisesRegex(ValueError, "inventory mismatch"):
            verify_inventory(target, expected, allow_extensions=True)
        self.assertEqual(inventory(source), expected)

    def test_atomic_copy_failure_keeps_quarantine_and_allows_verified_restart(self):
        source = self.home / "source"
        source.mkdir(mode=0o700)
        (source / "evidence").write_bytes(b"invented")
        target = self.home / "target"
        expected = inventory(source)
        with patch("iracs.storage_recovery._publish_directory", side_effect=PermissionError("injected rename failure")):
            with self.assertRaisesRegex(PermissionError, "injected"):
                copy_verified(source, target, expected)
        self.assertFalse(target.exists())
        (failed,) = self.home.glob(".quarantine-migration-*")
        verify_inventory(failed, expected)
        copy_verified(source, target, expected)
        verify_inventory(target, expected)
        verify_inventory(failed, expected)

    def test_migrate_and_resume_synthetic_pending_open(self):
        source = self.home / "source"
        j = journal(source / "journal")
        decide_session(j, DAY, availability(), self.home / "roles")
        j.open_support(DAY, supported_rows)
        earlier = j.release(DAY)
        decided = decide_session(j, NEXT, availability(NEXT), self.home / "roles")
        rename = Path.rename

        def deny_open(path, destination):
            dest = Path(destination)
            if dest.parent == j.root / NEXT / "OPEN":
                raise PermissionError("injected OPEN publication failure")
            return rename(path, destination)

        with patch.object(Path, "rename", deny_open):
            with self.assertRaisesRegex(PermissionError, "injected OPEN"):
                j.open_support(NEXT, lambda: supported_rows(NEXT))
        (support,) = (j.root / NEXT / "support").iterdir()
        (failed,) = (j.root / NEXT / "OPEN").glob(".quarantine-*/manifest.json")
        expected_open = sha(failed.read_bytes())
        expected = checkpoint(j, NEXT, support.name)
        self.assertEqual((expected["last_release"], expected["decide"], expected["availability"]),
                         (earlier, *decided))
        contents = inventory(source)
        destination = self.home / "native_run"
        copy_verified(source, destination, contents)
        migrated = journal(destination / "journal")
        self.assertEqual(j.lineage, migrated.lineage)
        self.assertEqual(checkpoint(migrated, NEXT, support.name), expected)
        with patch("iracs.pipeline.run_matching", side_effect=AssertionError("recomputed DECIDE")):
            self.assertEqual(decide_session(migrated, NEXT, availability(NEXT), self.home / "roles"), decided)
        self.assertEqual(open_existing_support(migrated, NEXT, support.name), expected_open)
        migrated.release(NEXT)
        self.assertEqual(checkpoint(migrated, NEXT, support.name, blocked=False), expected)
        self.assertIsNone(j._receipt(NEXT, "OPEN"))
        self.assertIsNone(j._receipt(NEXT, "RELEASE"))
        verify_inventory(source, contents)
        verify_inventory(destination, contents, allow_extensions=True)

    def test_supplement_binds_config_commit_and_storage(self):
        j = journal(self.home / "journal")
        approval = {"run_id": RUN_ID, "configuration_sha256": CONFIG, "source_manifest_sha256": CONFIG}
        contents = inventory(self.home)
        migration = {"schema": MIGRATION, "status": "COPIED_AND_VERIFIED", "run_id": RUN_ID,
                     "original_authorization_sha256": sha(canonical(approval)), "configuration_sha256": CONFIG,
                     "source_manifest_sha256": CONFIG, "effective_configuration_sha256": j.lineage["configuration"],
                     "published_inventory_sha256": sha(canonical(published_inventory(contents))),
                     "complete_inventory_sha256": sha(canonical(contents)), "inventory": contents,
                     "journal_lineage": j.root.name, "new_storage_root": str(self.root),
                     "destination_run": str(self.root / "runs" / RUN_ID)}
        claim = resume_claim(migration, CONFIG, "a" * 40)
        with patch("iracs.storage_recovery.ORIGINAL_AUTH", migration["original_authorization_sha256"]):
            validate_resume(claim, migration, CONFIG, approval, j, self.root, "a" * 40)
            for changes in ({"effective_configuration_sha256": "b" * 64},
                            {"configuration_sha256": "b" * 64}, {"new_storage_root": "/tmp"},
                            {"recovery_implementation_commit": "b" * 40}):
                with self.assertRaises(PermissionError):
                    validate_resume({**claim, **changes}, migration, CONFIG, approval, j, self.root, "a" * 40)
            changed_migration = {**migration, "effective_configuration_sha256": "c" * 64}
            with self.assertRaises(PermissionError):
                validate_resume(resume_claim(changed_migration, CONFIG, "a" * 40), changed_migration,
                                CONFIG, approval, j, self.root, "a" * 40)
