"""Copy the blocked run's published evidence. This tool cannot resume the census."""
import json
import os
from pathlib import Path

from iracs.artifacts import canonical, publish, sha, strict_json
from iracs.calendar import authorized_calendar
from iracs.release import Journal
from iracs.runtime import preflight
from iracs.storage_recovery import (MIGRATION, ORIGINAL_AUTH, ORIGINAL_ROOT, PARTIAL_AUDIT, RUN_ID,
                                    checkpoint, copy_verified, inventory, linux_root, native_storage,
                                    private_directory, published_inventory, verify_inventory)

IRACS = Path(__file__).resolve().parents[1]
CONFIG = "79b657c582e1ddcee398892908778229ce4651af92d87489acc0038c517a88d9"
REVIEW = "4987ff10725225e37078e8ec1dac2bc2380742ac"


def main():
    os.umask(0o077)
    runtime = preflight()
    root = linux_root()
    storage = native_storage(root, create=True)
    source = ORIGINAL_ROOT / "runs" / RUN_ID
    destination = private_directory(root / "runs", create=True) / RUN_ID
    cfg_path = IRACS / "config/ir009-s01-support.json"
    config_bytes = cfg_path.read_bytes().replace(b"\r\n", b"\n")
    cfg = strict_json(config_bytes)
    source_manifest = (cfg_path.parent / cfg["source_manifest"]).read_bytes().replace(b"\r\n", b"\n")
    partial = (source / "audit/partial-audit.json").read_bytes()
    approval_bytes = (source / "audit/owner-authorization.json").read_bytes()
    if (sha(config_bytes) != CONFIG or sha(partial) != PARTIAL_AUDIT or sha(approval_bytes) != ORIGINAL_AUTH
            or sha(source_manifest) != cfg["source_manifest_sha256"]):
        raise ValueError("original execution pins do not match")
    failed = strict_json(partial)
    approval = strict_json(approval_bytes)
    dates = authorized_calendar(cfg_path.parent / cfg["calendar"])

    def journal(path):
        return Journal(path / "journal", dates, cfg["effective"], cfg["observation_contract"],
                       approval["specification_sha256"], source_manifest=cfg["source_manifest_sha256"])

    original = journal(source)
    preserved = checkpoint(original, failed["failed_open_date"], failed["last_support_artifact"])
    if (original.root.name != failed["journal_lineage"] or preserved["last_release_date"] != failed["last_released_date"]
            or preserved["decide"] != failed["last_decide_receipt"]
            or preserved["availability"] != failed["last_availability_artifact"]):
        raise ValueError("original blocked checkpoint mismatch")
    contents = inventory(source)
    published = published_inventory(contents)
    if (len(contents["files"]) != 260 or sum(f["bytes"] for f in contents["files"].values()) != 9420128
            or len(published) != failed["immutable_journal_files_verified"]
            or sha(canonical(published)) != failed["immutable_journal_inventory_sha256"]):
        raise ValueError("original run inventory differs from the blocked review")
    for staged in failed["retained_quarantines"]:
        folder = staged["path"]
        if (contents["files"][folder + "/manifest.json"]["sha256"] != staged["would_publish_as"]
                or contents["files"][folder + "/records.jsonl"]["sha256"] != staged["records_sha256"]):
            raise ValueError("failure quarantine identity mismatch")
    if destination.exists():
        verify_inventory(destination, contents)
    else:
        copy_verified(source, destination, contents)
    verify_inventory(source, contents)
    migrated = journal(destination)
    if checkpoint(migrated, preserved["decide_date"], preserved["support"]) != preserved:
        raise ValueError("migrated checkpoint or identities changed")

    # Preserve a private, byte-identical operational copy of the old receipt.
    # It cannot authorize the new storage location.
    auth = private_directory(root / "authorization", create=True)
    copy = auth / "ir009-s01-authorization.json"
    if copy.exists():
        if copy.is_symlink() or copy.read_bytes() != approval_bytes or copy.stat().st_mode & 0o777 != 0o600:
            raise ValueError("unexpected staged copy of original authority")
    else:
        with copy.open("xb") as stream:
            stream.write(approval_bytes)
    receipts = private_directory(root / "recovery", create=True)
    receipt_root = private_directory(receipts / RUN_ID, create=True)
    row = {"schema": MIGRATION, "status": "COPIED_AND_VERIFIED", "run_id": RUN_ID, "blocked_review_commit": REVIEW,
           "original_authorization_sha256": ORIGINAL_AUTH, "configuration_sha256": CONFIG,
           "effective_configuration_sha256": original.lineage["configuration"],
           "source_manifest_sha256": cfg["source_manifest_sha256"], "journal_lineage": original.root.name,
           "published_inventory_sha256": sha(canonical(published)), "complete_inventory_sha256": sha(canonical(contents)),
           "source_run": str(source), "destination_run": str(destination), "new_storage_root": str(root),
           "checkpoint": preserved, "inventory": contents}
    migration_id = publish(receipt_root, [row], schema=MIGRATION, key_fields=("run_id",), lineage=original.lineage)
    preview = {k: v for k, v in row.items() if k != "inventory"}
    print(json.dumps({**preview, "verified_migration_id": migration_id, "migration_receipt_sha256": sha(canonical(row)),
                      "files": len(contents["files"]), "directories": len(contents["directories"]),
                      "bytes": sum(f["bytes"] for f in contents["files"].values()), "storage": storage,
                      "runtime": runtime}, sort_keys=True))


if __name__ == "__main__":
    main()
