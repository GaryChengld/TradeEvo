"""IR011-S4 Repair 001 decoy roots: invented data in the exact real formats, for the production launcher path. No real artifact is read.

A decoy root holds:
  run006/      a census run produced by the real-format S3-C pipeline on the invented S3-B1/S3-C fixture (worker files, decision seal,
               census result, inventory.sha256), shaped exactly like RUN-006;
  values/      producer-valid IRACS-RISK-VALUES-0.1 value files, full 24 x 2 grid, five horizons, for every decoy date;
  census-manifest.json, registry.json, scoring-manifest.json, owner-authorization.md, decoy-trust.json, and the decoy marker.
The decoy reuses the real guard projection (a guard status, not outcome data) and the real G1 receipt identity check.
"""
from __future__ import annotations

import json
import os
import stat
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

import s3b1_fixtures as fx
from s3c_real_fixture import RealFixture
from iracs import s4_launcher as L
from iracs.artifacts import canonical as producer_canonical, sha as producer_sha
from iracs.data import decimal_text
from iracs.s3_broker import canonical
from iracs.s3_coordinator import Stager, run_days
from iracs.s3_receipts import receipt_identity
from iracs.s3_stream import aggregate_stream
from iracs.s3_worker import run_worker
from iracs.seqdecision_engine import build_stream_registry

CONTRACT = "IRACS-DATA-0.2"
VALUES = "IRACS-RISK-VALUES-0.1"
DECOY_CENSUS_RECEIPT = sha256(b"decoy-census-receipt").hexdigest()
CORE = L.PRODUCTION_PINS["protocol_core_hash"]


def hv(*parts) -> int:
    return int(sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def money(units: int) -> str:
    return decimal_text(Decimal(units) / 100)


def value_rows(day: str) -> list[dict]:
    """Producer-valid rows (risk_values.labels relations). About one path in nine is PARTIAL from H120 on."""
    rows = []
    for minute in range(600, 720, 5):
        source = sha256(f"decoy-source|{day}|{minute}".encode()).hexdigest()
        joint = producer_sha(producer_canonical([VALUES, day, minute, CONTRACT, source]))
        anchor = money(500000 + hv("anchor", day, minute) % 400 * 25)
        for side in ("CCS", "PCS"):
            partial = hv("partial", day, minute, side) % 9 == 0
            total, horizons = 0, {}
            for key, offset in (("H15", 15), ("H30", 30), ("H60", 60), ("H120", 120), ("UNTIL_1545", None)):
                end = minute + offset if offset else 945
                grid = list(range(minute + 5, end + 1, 5))
                missing = [grid[-1]] if partial and key in ("H120", "UNTIL_1545") else []
                scale = 6 if hv("large", day, minute, side) % 4 == 0 else 1  # about one path in four breaches a limit
                total += scale * (hv("inc", day, minute, side, key) % (420 if key == "H15" else 260))
                observed = money(total)
                complete = not missing
                horizons[key] = {"state": "COMPLETE" if complete else "PARTIAL", "end": end, "missing": missing,
                                 "expected": len(grid), "valid": len(grid) - len(missing), "observedMae": observed,
                                 "mae": observed if complete else None,
                                 "bp": repr((float(observed) / float(anchor)) * 10000) if complete else None,
                                 "timeToMae": 5 if complete and observed != "0" else None}
            rows.append({"schema": VALUES, "day": day, "minute": minute, "side": side, "joint": joint, "contract": CONTRACT,
                         "source": source, "anchor": anchor, "anchor_status": "VALID", "horizons": horizons})
    return rows


def jsonl(rows: list[dict]) -> bytes:
    return b"".join(json.dumps(r, sort_keys=True, separators=(",", ":")).encode() + b"\n" for r in rows)


def _sha(data: bytes) -> str:
    return sha256(data).hexdigest()


def make_writable(root: Path) -> None:
    """Published files are read-only; tests call this before their temporary directory is removed."""
    for dirpath, _dirs, files in os.walk(root):
        if os.name != "nt":
            os.chmod(dirpath, 0o700)                      # a published run directory is 0500 on POSIX
        for name in files:
            os.chmod(Path(dirpath) / name, stat.S_IWRITE | stat.S_IREAD)


class DecoyRoot:
    def __init__(self, base: Path):
        self.base = Path(base)
        self.base.mkdir(parents=True, exist_ok=True)
        (self.base / L.DECOY_MARKER).write_text("invented decoy data only\n", encoding="ascii")
        source = RealFixture(self.base / "source")
        manifest = source.manifest
        self.calendar = tuple(manifest["calendar"])
        mpath = self.base / "census-input-manifest.json"
        mpath.write_text(json.dumps(manifest))
        run006 = self.base / "run006"
        (run006 / "workers").mkdir(parents=True)

        def launch(day, grants, outdir):
            return run_worker(str(mpath), str(self.base / "stage"), grants, str(outdir), day, fx.SETTING, None)

        meta, _log = run_days(manifest, Stager(source.root, self.base / "stage", manifest), run006 / "workers", launch)
        aggregate_stream(meta, self.calendar, manifest, "a" * 64, "b" * 64, {}, {"artifact_tier": "SYNTHETIC"}, run006,
                         extra_result={"census_receipt_identity_sha256": DECOY_CENSUS_RECEIPT})
        self.write_run_inventory()
        values = {}
        for day in self.calendar:
            rel = f"ledger/{day}/values/records.jsonl"
            path = self.base / "values" / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            data = jsonl(value_rows(day))
            path.write_bytes(data)
            values[rel] = {"bytes": len(data), "day": day, "role": "records", "sha256": _sha(data)}
        census_manifest = {"calendar": list(self.calendar), "inventory": {"values": values}}
        self.write("census-manifest.json", canonical(census_manifest))
        registry = {"calendar_hash": _calendar_hash(self.calendar), "protocol_core_hash": CORE,
                    "streams": build_stream_registry(CORE, self.calendar, "EXPLORATORY"), "tier": "EXPLORATORY"}
        self.write("registry.json", canonical(registry))
        inventory = L.value_inventory(census_manifest, self.calendar)
        self.write("scoring-manifest.json", canonical({"outcome_inputs": {"files": inventory}, "status": "DECOY"}))
        self.write("owner-authorization.md", b"DECOY owner authorization record for tests only. Not an authorization.\n")
        result = json.loads((run006 / "census-result.json").read_bytes())
        pins = {"calendar_hash": _calendar_hash(self.calendar), "calendar_dates": len(self.calendar),
                "stream_registry_hash": _sha(canonical(registry)),
                "census_decision_seal_sha256": _sha((run006 / "decision-seal.json").read_bytes()),
                "normalized_record_chain_sha256": result["normalized_record_chain_sha256"],
                "normalized_record_count": result["normalized_record_count"],
                "decision_record_count": result["decision_record_count"],
                "census_receipt_identity_sha256": DECOY_CENSUS_RECEIPT,
                "run006_inventory_sha256": _sha((run006 / "inventory.sha256").read_bytes()),
                "value_inventory_sha256": _sha(canonical(inventory))}
        self.spec = {"pins": pins, "files": {"registry": "registry.json", "census_manifest": "census-manifest.json",
                                             "scoring_manifest": "scoring-manifest.json", "owner_authorization": "owner-authorization.md"}}
        self.write("decoy-trust.json", canonical(self.spec))
        self.roots = L.Roots(run006=run006, values=self.base / "values", runs=self.base / "runs", decoy=self.base, work=self.base / "work")
        for private in (self.roots.runs, self.roots.work):
            private.mkdir(mode=0o700, exist_ok=True)
        if os.name != "nt":                                     # every root of a locked launch is private to the launching account
            for private in (self.roots.run006, self.roots.values, self.roots.runs, self.roots.work):
                os.chmod(private, 0o700)

    def write(self, rel: str, data: bytes) -> None:
        (self.base / rel).write_bytes(data)

    def write_run_inventory(self) -> None:
        run006 = self.base / "run006"
        lines = []
        for path in sorted(p for p in run006.rglob("*") if p.is_file() and p.name != "inventory.sha256"):
            rel = path.relative_to(run006).as_posix()
            lines.append(f"{_sha(path.read_bytes())} *./{rel}")
        (run006 / "inventory.sha256").write_text("\n".join(lines) + "\n", encoding="ascii")

    def refresh_pins(self) -> None:
        """After a test deliberately changes a decoy artifact, re-pin it (so the test exercises a later check, not the pin)."""
        self.write("decoy-trust.json", canonical(self.spec))

    def receipt(self, run_id: str, locked: bool = False, **override) -> dict:
        trusted = L.derive_trusted("DECOY", self.roots, locked=locked)
        bindings = L.public_trusted(trusted)
        receipt = {"schema": L.RECEIPT_SCHEMA, "class": L.RECEIPT_CLASS["DECOY"], "status": "AUTHORIZED", "run_id": run_id,
                   "authorization": {"authorized": True, "role": "PROJECT_OWNER", "approval": "EXPLICIT_OWNER_WRITTEN_APPROVAL",
                                     "authorization_record_sha256": bindings["owner_authorization_record_sha256"]},
                   "grants": list(L.GRANTS), "field_scope": dict(L.FIELD_SCOPE), "bindings": bindings}
        for key, value in override.items():
            if key in bindings:
                receipt["bindings"][key] = value
            else:
                receipt[key] = value
        receipt["receipt_identity_sha256"] = receipt_identity(receipt)
        return receipt


def _calendar_hash(calendar) -> str:
    return sha256(("\n".join(calendar) + "\n").encode()).hexdigest()
