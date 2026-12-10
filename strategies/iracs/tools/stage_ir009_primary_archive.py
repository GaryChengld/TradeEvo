"""Restore the sealed PRIMARY census archive after byte-level verification only."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import zipfile

ARCHIVE_SHA256 = "feb03d91a530cd3c382844117a31e15274d26a99bcd800c71f4da66f5bdab123"
INVENTORY_SHA256 = "97f87247b914bbfaabb77034ce369d896d4837a31be77199820c62e0455aed78"
RELEASE_TIP = "e228210f4c87040250e88b53bda710a356df3786ed4431973c24ebb8d532ba96"


def file_sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def restore(archive, target):
    archive, target = Path(archive).resolve(strict=True), Path(target).resolve()
    if file_sha(archive) != ARCHIVE_SHA256:
        raise ValueError("PRIMARY archive SHA-256 differs from its frozen identity")
    if target.exists():
        raise FileExistsError(f"PRIMARY input root already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    stage = target.parent / (target.name + ".staging-" + ARCHIVE_SHA256[:12])
    if stage.exists():
        raise FileExistsError(f"staging root already exists: {stage}")
    with zipfile.ZipFile(archive, "r") as source:
        infos = source.infolist()
        members, directories, evidence = {}, [], []
        for info in infos:
            name, pure = info.filename, PurePosixPath(info.filename)
            mode = (info.external_attr >> 16) & 0o170000
            if pure.is_absolute() or ".." in pure.parts or "\\" in name or mode == 0o120000:
                raise ValueError(f"unsafe archive path: {name}")
            if name.startswith("run/"):
                if info.is_dir():
                    rel = name[4:].rstrip("/")
                    if rel:
                        directories.append(rel)
                else:
                    members[name[4:]] = info
            elif name.startswith("_evidence/"):
                evidence.append(info)
            elif name.rstrip("/") not in ("run", "_evidence"):
                raise ValueError(f"unexpected archive member: {name}")
        bad = source.testzip()
        if bad:
            raise ValueError(f"ZIP CRC failure: {bad}")
        inventory_bytes = source.read("_evidence/completion-inventory.json")
        if hashlib.sha256(inventory_bytes).hexdigest() != INVENTORY_SHA256:
            raise ValueError("PRIMARY completion inventory identity mismatch")
        inventory = json.loads(inventory_bytes)
        if (set(members) != set(inventory.get("files", {})) or
                set(directories) != set(inventory.get("directories", []))):
            raise ValueError("archive paths differ from the sealed completion inventory")
        stage.mkdir()
        run_stage = stage / "run"
        run_stage.mkdir()
        for rel in sorted(directories):
            (run_stage / PurePosixPath(rel)).mkdir(parents=True, exist_ok=True)
        copied = 0
        total = 0
        for rel, info in sorted(members.items()):
            dest = run_stage / PurePosixPath(rel)
            dest.parent.mkdir(parents=True, exist_ok=True)
            h, size = hashlib.sha256(), 0
            with source.open(info) as src, dest.open("xb") as out:
                for block in iter(lambda: src.read(8 * 1024 * 1024), b""):
                    out.write(block)
                    h.update(block)
                    size += len(block)
            pin = inventory["files"][rel]
            if size != pin["bytes"] or h.hexdigest() != pin["sha256"]:
                raise ValueError(f"restored bytes differ from inventory: {rel}")
            copied += 1
            total += size
        for info in evidence:
            dest = stage / PurePosixPath(info.filename)
            if info.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                with source.open(info) as src, dest.open("xb") as out:
                    shutil.copyfileobj(src, out, 8 * 1024 * 1024)
        (stage / "completion-inventory.json").write_bytes(inventory_bytes)
        if file_sha(archive) != ARCHIVE_SHA256:
            raise ValueError("PRIMARY archive changed during restore")
        os.replace(stage, target)
    return {"archiveSha256": ARCHIVE_SHA256, "inventorySha256": INVENTORY_SHA256,
            "releaseTip": RELEASE_TIP, "files": copied, "bytes": total,
            "crc": "PASS", "fileHashes": "PASS", "archiveModified": False,
            "target": str(target)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True)
    parser.add_argument("--target", required=True)
    args = parser.parse_args()
    print(json.dumps(restore(args.archive, args.target), sort_keys=True, separators=(",", ":")))
