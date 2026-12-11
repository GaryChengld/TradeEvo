"""S3-C invented fixture that reproduces the INSPECTED real source format (integer minutes, H-keyed horizons,
[date, integer minute, side] selected-path triples). It converts the S3-B1 fixture in place. Every value is invented."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

import s3b1_fixtures as fx
from iracs.s3_adapters import REAL_REPRESENTATION, clock_minute
from iracs.s3_broker import canonical, manifest_identity

H_KEYS = {"15": "H15", "30": "H30", "60": "H60", "120": "H120", "UNTIL_1545": "UNTIL_1545"}


def _lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _triple(item, side, digest=False):
    return [item[0], clock_minute(item[1]), fx.input_digest(item[0], item[1]) if digest else side]


def to_real_forecast(row: dict, digest: bool = False) -> dict:
    out = dict(row, minute=clock_minute(row["minute"]))
    out["selected"] = [_triple(i, row["side"], digest) for i in row["selected"]]
    quantiles = {}
    for key, levels in row["quantiles"].items():
        cells = {}
        for level, cell in levels.items():
            cell = dict(cell)
            if cell["path"] is not None:
                cell["path"] = _triple(cell["path"], row["side"], digest)
                cell["joint"] = JOINT_MAP[cell["joint"]]
            cells[level] = cell
        quantiles[H_KEYS[key]] = cells
    out["quantiles"] = quantiles
    return out


JOINT_MAP: dict[str, str] = {}


def real_joint(row: dict) -> str:
    """Real producer derivation: sha(canonical([VALUES, day, INTEGER minute, contract, source]))."""
    return sha256(canonical(["IRACS-RISK-VALUES-0.1", row["day"], clock_minute(row["minute"]), row["contract"], row["source"]])).hexdigest()


def to_real_value(row: dict) -> dict:
    joint = real_joint(row)
    JOINT_MAP[row["joint"]] = joint
    return dict(row, minute=clock_minute(row["minute"]), joint=joint, horizons={H_KEYS[k]: v for k, v in row["horizons"].items()})


class RealFixture(fx.Fixture):
    def __init__(self, root, digest_days=()):
        super().__init__(root)
        for day in fx.CALENDAR:
            dig = day in digest_days
            for kind, convert in (("values", to_real_value), ("forecast", lambda r, dig=dig: to_real_forecast(r, dig)),
                                  ("support", lambda r: dict(r, minute=clock_minute(r["minute"]))),
                                  ("geometry", lambda r: dict(r, minute=clock_minute(r["minute"])))):
                path = self.root / kind / f"{day}.jsonl"
                path.write_bytes(fx.dumps([convert(r) for r in _lines(path)]))
        self.manifest["representation"] = REAL_REPRESENTATION
        self.manifest["registered_binding"] = dict(fx.SETTING)
        self.reinventory()

    def reinventory(self) -> None:
        super().reinventory()
        if "representation" in self.manifest:
            self.manifest["manifest_sha256"] = manifest_identity(self.manifest)
