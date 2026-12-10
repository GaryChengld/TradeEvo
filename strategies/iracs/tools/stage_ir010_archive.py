"""Byte-integrity-only restore of the sealed IR010 archive; never parses run records."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import zipfile

ARCHIVE_SHA256 = "3bf12dceff42e2116dcf97c0bf5c6d3c3b93c380b87c6e5cb4ea869543db7aac"
INVENTORY_SHA256 = "71971ce39c92a4f8f8a5ef70cb3f8985e16d7ef3dcf8d86c24fbac3b9e2c7c8f"


def _file_sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def restore(archive, target):
    archive, target = Path(archive).resolve(strict=True), Path(target).resolve()
    if _file_sha(archive) != ARCHIVE_SHA256:
        raise ValueError("IR010 archive SHA-256 mismatch")
    if target.exists():
        raise FileExistsError(f"configured input root already exists: {target}")
    parent = target.parent
    parent.mkdir(parents=True, exist_ok=True)
    stage = parent / (target.name + ".staging-" + ARCHIVE_SHA256[:12])
    if stage.exists():
        raise FileExistsError(f"staging root already exists: {stage}")

    from iracs.windows_runtime import ntfs_preflight
    ntfs_preflight(parent)
    with zipfile.ZipFile(archive, "r") as zf:
        infos = zf.infolist()
        unsafe = []
        run_members = {}
        run_directories = []
        evidence_members = []
        for info in infos:
            name = info.filename
            pure = PurePosixPath(name)
            mode = (info.external_attr >> 16) & 0o170000
            if (pure.is_absolute() or ".." in pure.parts or "\\" in name or mode == 0o120000):
                unsafe.append(name)
                continue
            if name.startswith("run/"):
                if info.is_dir():
                    rel_dir = name[4:].rstrip("/")
                    if rel_dir:
                        run_directories.append(rel_dir)
                else:
                    run_members[name[4:]] = info
            elif name.startswith("_evidence/"):
                evidence_members.append(info)
            elif name.rstrip("/") not in ("run", "_evidence"):
                unsafe.append(name)
        if unsafe:
            raise ValueError(f"unsafe or unexpected archive members: {unsafe[:3]}")
        bad = zf.testzip()
        if bad is not None:
            raise ValueError(f"ZIP CRC failure: {bad}")
        inventory_bytes = zf.read("_evidence/completion-inventory.json")
        if hashlib.sha256(inventory_bytes).hexdigest() != INVENTORY_SHA256:
            raise ValueError("sealed completion inventory SHA-256 mismatch")
        inventory = json.loads(inventory_bytes)
        expected = inventory.get("files")
        expected_directories = inventory.get("directories")
        if (type(expected) is not dict or set(expected) != set(run_members) or
            type(expected_directories) is not list or set(expected_directories) != set(run_directories)):
            raise ValueError("archive run tree does not exactly match completion inventory paths")
        stage.mkdir()
        for rel_dir in sorted(run_directories):
            (stage / PurePosixPath(rel_dir)).mkdir(parents=True, exist_ok=True)
        copied_bytes = 0
        for rel, info in sorted(run_members.items()):
            destination = stage / PurePosixPath(rel)
            destination.parent.mkdir(parents=True, exist_ok=True)
            h = hashlib.sha256()
            size = 0
            with zf.open(info, "r") as source, destination.open("xb") as output:
                for block in iter(lambda: source.read(8 * 1024 * 1024), b""):
                    output.write(block)
                    h.update(block)
                    size += len(block)
            pinned = expected[rel]
            if size != pinned.get("bytes") or h.hexdigest() != pinned.get("sha256"):
                raise ValueError(f"restored file differs from sealed inventory: {rel}")
            copied_bytes += size
        evidence_root = stage / "_evidence"
        for info in evidence_members:
            if info.is_dir():
                (stage / PurePosixPath(info.filename)).mkdir(parents=True, exist_ok=True)
                continue
            destination = stage / PurePosixPath(info.filename)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as source, destination.open("xb") as output:
                shutil.copyfileobj(source, output, 8 * 1024 * 1024)
        (stage / "completion-inventory.json").write_bytes(inventory_bytes)
        if _file_sha(archive) != ARCHIVE_SHA256:
            raise ValueError("archive changed during restore")
        os.replace(stage, target)
    return {"archiveSha256": ARCHIVE_SHA256, "completionInventorySha256": INVENTORY_SHA256,
            "restoredFiles": len(run_members), "restoredBytes": copied_bytes,
            "archiveCrc": "PASS", "inventoryByteChecks": "PASS",
            "archiveModified": False, "target": str(target)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True)
    parser.add_argument("--target", required=True)
    args = parser.parse_args()
    print(json.dumps(restore(args.archive, args.target), sort_keys=True, separators=(",", ":")))

if __name__ == "__main__":
    main()
