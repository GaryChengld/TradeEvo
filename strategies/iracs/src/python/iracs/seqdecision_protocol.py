"""IRACS-SEQDECISION-0.1 registration identity and S2 receipt checks.

This module handles protocol identities and authorization metadata only. It
does not read research data or execute policies.
"""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import struct
from typing import Any, Mapping


PROTOCOL_FAMILY = "IRACS-SEQDECISION-0.1"
METHOD_ID = "IRACS-JDMB-1"
CORE_RELATIVE_DIR = Path("strategies/iracs/research/IR011-S1-protocol-preparation")
CORE_DOCUMENTS = (
    "protocol.md",
    "statistical-method.md",
    "variant-registry.md",
    "parameter-register.md",
    "comparison-registry.md",
    "verification-and-traceability.md",
    "confirmation-plan.md",
)
CORE_PREFIX = bytes.fromhex(
    "49524143532d5345514445434953494f4e2d302e3100434f524500763100"
)


def canonical_json_bytes(value: Any) -> bytes:
    """Canonical registration/identity JSON: sorted UTF-8 keys and one LF."""
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                        ensure_ascii=False) + "\n").encode("utf-8")


def canonical_document_bytes(raw: bytes, *, name: str = "document") -> bytes:
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ValueError(f"UTF-8 BOM is forbidden: {name}")
    normalized = raw.replace(b"\r\n", b"\n")
    if b"\r" in normalized:
        raise ValueError(f"bare CR is forbidden: {name}")
    text = normalized.decode("utf-8")
    return text.rstrip("\n").encode("utf-8") + b"\n"


def compute_protocol_core_hash(repo_root: str | Path) -> tuple[str, list[dict[str, Any]]]:
    root = Path(repo_root) / CORE_RELATIVE_DIR
    frame = bytearray(CORE_PREFIX)
    frame.extend(struct.pack(">I", len(CORE_DOCUMENTS)))
    manifest_rows: list[dict[str, Any]] = []
    for name in CORE_DOCUMENTS:
        path_bytes = name.encode("utf-8")
        content = canonical_document_bytes((root / name).read_bytes(), name=name)
        frame.extend(struct.pack(">I", len(path_bytes)))
        frame.extend(path_bytes)
        frame.extend(struct.pack(">Q", len(content)))
        frame.extend(content)
        manifest_rows.append({
            "path": name,
            "canonical_byte_length": len(content),
            "canonical_content_sha256": sha256(content).hexdigest(),
        })
    return sha256(frame).hexdigest(), manifest_rows


def load_and_validate_registration(repo_root: str | Path) -> dict[str, Any]:
    root = Path(repo_root) / CORE_RELATIVE_DIR
    manifest = json.loads((root / "core-manifest.json").read_text(encoding="utf-8"))
    core_hash, rows = compute_protocol_core_hash(repo_root)
    if manifest.get("document_order") != rows or manifest.get("protocol_core_hash") != core_hash:
        raise ValueError("registered core manifest mismatch")
    record_path = root / "registration_record.json"
    record_bytes = record_path.read_bytes()
    record = json.loads(record_bytes.decode("utf-8"))
    if record_bytes != canonical_json_bytes(record):
        raise ValueError("registration record is not in canonical byte form")
    recorded_hash = (root / "registration_record.sha256").read_text(encoding="ascii").strip()
    if sha256(record_bytes).hexdigest() != recorded_hash:
        raise ValueError("registration record hash mismatch")
    if record.get("protocol_core_hash") != core_hash:
        raise ValueError("registration is bound to a different protocol core")
    if record.get("protocol_family") != PROTOCOL_FAMILY:
        raise ValueError("wrong protocol family")
    if {x.get("id") for x in record.get("approved_decisions", [])} != {
            f"F-{i:02d}" for i in range(1, 18)}:
        raise ValueError("owner approval does not cover F-01 through F-17")
    if "S2 synthetic implementation" not in record.get("authorized_scope", []):
        raise PermissionError("registration does not authorize S2 synthetic implementation")
    return record


def validate_synthetic_receipt(receipt: Mapping[str, Any], registration: Mapping[str, Any]) -> None:
    """Fail closed unless a receipt is explicitly synthetic and S2-scoped."""
    required = {
        "schema": "IRACS-SEQDECISION-0.1-SYNTHETIC-RECEIPT-1",
        "receipt_class": "SYNTHETIC_S2",
        "data_tier": "SYNTHETIC",
        "scope": "S2_SYNTHETIC_IMPLEMENTATION_AND_VERIFICATION",
        "protocol_core_hash": registration["protocol_core_hash"],
        "registration_hash": sha256(canonical_json_bytes(registration)).hexdigest(),
    }
    for key, expected in required.items():
        if receipt.get(key) != expected:
            raise PermissionError(f"synthetic S2 receipt mismatch: {key}")
    if receipt.get("historical_access") is not False or receipt.get("scoring_tier") != "SYNTHETIC_ONLY":
        raise PermissionError("receipt does not prohibit historical access and scoring")
    if receipt.get("owner_authorized") is not True:
        raise PermissionError("synthetic S2 authorization is absent")

