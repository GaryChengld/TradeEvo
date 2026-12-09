"""Canonical data and write-once publication for support research."""
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import tempfile

from .data import decimal_text


def canonical(value):
    def default(obj):
        if isinstance(obj, Decimal) and obj.is_finite():
            return decimal_text(obj)
        raise TypeError(f"not a canonical value: {type(obj).__name__}")

    def check(obj):
        if isinstance(obj, dict):
            if any(type(key) is not str for key in obj):
                raise TypeError("JSON keys must be strings")
            for child in obj.values():
                check(child)
        elif isinstance(obj, (list, tuple)):
            for child in obj:
                check(child)
        elif isinstance(obj, float):
            raise TypeError("binary64 diagnostic values must be strings")
    check(value)
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                       allow_nan=False, default=default) + "\n").encode("utf-8")


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def strict_json(payload):
    def pairs(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError("duplicate JSON key")
        return result
    def reject(token):
        raise ValueError(f"unsupported JSON numeric token: {token}")
    return json.loads(payload, object_pairs_hook=pairs, parse_constant=reject, parse_float=reject)


def publish(root, records, *, schema, key_fields, lineage):
    if not schema or not key_fields or len(set(key_fields)) != len(key_fields):
        raise ValueError("missing schema or invalid key")
    checked = []
    for row in records:
        if row.get("schema") != schema:
            raise ValueError("record schema mismatch")
        key = tuple(row[name] for name in key_fields)
        if any(type(value) not in (str, int) or value == "" for value in key):
            raise ValueError("invalid or missing semantic key")
        checked.append((key, canonical(row)))
    checked.sort(key=lambda item: item[0])
    if len({key for key, _ in checked}) != len(checked):
        raise ValueError("duplicate semantic identity")
    rows = b"".join(value for _, value in checked)
    manifest = canonical({"schema": "IRACS-MANIFEST-0.1", "recordSchema": schema, "keyFields": key_fields,
                          "rowsSha256": sha(rows), "bytes": len(rows), "count": len(checked), "lineage": lineage})
    identity = sha(manifest)
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    target = root / identity
    stage = Path(tempfile.mkdtemp(prefix=".quarantine-", dir=root))
    staged_rows = stage / "records.jsonl"
    staged_manifest = stage / "manifest.json"
    for path, value in ((staged_rows, rows), (staged_manifest, manifest)):
        with path.open("xb") as stream:
            stream.write(value)
            stream.flush()
            import os
            os.fsync(stream.fileno())
    try:
        # Published directories are nonempty. Windows rename refuses replacement;
        # POSIX rename likewise refuses a nonempty target directory.
        if target.exists():
            raise FileExistsError(target)
        stage.rename(target)
    except OSError:
        if not target.is_dir() or (target / "manifest.json").read_bytes() != manifest or (
                target / "records.jsonl").read_bytes() != rows:
            raise
        staged_rows.unlink()
        staged_manifest.unlink()
        stage.rmdir()
    return identity


def read_verified(root, identity, schema, *, key_fields=None):
    if not re.fullmatch(r"[0-9a-f]{64}", identity):
        raise ValueError("invalid artifact identity")
    path = Path(root) / identity
    raw_manifest = (path / "manifest.json").read_bytes()
    if sha(raw_manifest) != identity:
        raise ValueError("bad manifest identity")
    manifest = strict_json(raw_manifest)
    if (set(manifest) != {"schema", "recordSchema", "keyFields", "rowsSha256", "bytes", "count", "lineage"}
            or manifest["schema"] != "IRACS-MANIFEST-0.1" or manifest["recordSchema"] != schema
            or (key_fields is not None and list(key_fields) != manifest["keyFields"])):
        raise ValueError("wrong artifact schema")
    data = (path / "records.jsonl").read_bytes()
    if sha(data) != manifest["rowsSha256"] or len(data) != manifest["bytes"]:
        raise ValueError("bad rows hash")
    rows = [strict_json(line) for line in data.splitlines()]
    keys = [tuple(row[key] for key in manifest["keyFields"]) for row in rows]
    if (keys != sorted(set(keys)) or len(rows) != manifest["count"] or any(row["schema"] != schema for row in rows)
            or data != b"".join(canonical(row) for row in rows)):
        raise ValueError("bad record identity or serialization")
    return manifest, rows
