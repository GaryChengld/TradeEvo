"""IR011-S3-B2 restricted reader for the registered D02 guard source (file-specific owner exception).

Only the registered file pair is ever opened: ``evaluation/<D02 identity>/manifest.json`` and ``records.jsonl`` under
the sealed IR010 run. Both are verified against the sealed completion inventory (identity, size, SHA-256) before use.
Nothing else under ``evaluation/`` is listed or opened. Two entry points leave the reader:

* ``describe_shape`` returns field NAMES and counts only (no values), so a projection can be designed;
* ``project`` returns only the rows and fields named in an explicit projection, and refuses any field that is
  not in ``PERMITTED_OUTPUT_FIELDS``.

It never recomputes calibration, never derives a new statistic, and never moves a status between predictors.
"""

from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Iterable, Mapping

D02_IDENTITY = "559d1fe18e1324f586b71607ac1f161729f9b8fe1ff72ce6dc29ead75b400b79"
INVENTORY_SHA256 = "71971ce39c92a4f8f8a5ef70cb3f8985e16d7ef3dcf8d86c24fbac3b9e2c7c8f"
INVENTORY_REL = "completion-inventory.json"
D02_REL = f"evaluation/{D02_IDENTITY}"
PREDICTORS = ("R0", "REF", "REF-ALL")


class GuardSourceError(ValueError):
    """The guard source or its projection is outside what the owner exception allows."""


def _verified_pair(run_root: str | Path, inventory_sha256: str = INVENTORY_SHA256,
                   d02_identity: str = D02_IDENTITY) -> tuple[bytes, bytes, dict]:
    root = Path(run_root)
    inventory_bytes = (root / INVENTORY_REL).read_bytes()
    if sha256(inventory_bytes).hexdigest() != inventory_sha256:
        raise GuardSourceError("sealed IR010 inventory identity mismatch")
    files = json.loads(inventory_bytes)["files"]
    out, meta = {}, {}
    for name in ("manifest.json", "records.jsonl"):
        rel = f"evaluation/{d02_identity}/{name}"
        entry = files.get(rel)
        if entry is None:
            raise GuardSourceError(f"{rel} is absent from the sealed inventory")
        data = (root / rel).read_bytes()
        if len(data) != entry["bytes"] or sha256(data).hexdigest() != entry["sha256"]:
            raise GuardSourceError(f"{rel} does not match its sealed identity")
        out[name], meta[name] = data, {"path": rel, "bytes": entry["bytes"], "sha256": entry["sha256"]}
    if meta["manifest.json"]["sha256"] != d02_identity:
        raise GuardSourceError("the manifest hash is not the registered D02 identity")
    return out["manifest.json"], out["records.jsonl"], meta


def _rows(records: bytes) -> list[dict]:
    rows = [json.loads(line) for line in records.decode("utf-8").splitlines() if line.strip()]
    if any(type(r) is not dict for r in rows):
        raise GuardSourceError("the D02 source contains a non-object row")
    return rows


def describe_shape(run_root: str | Path) -> dict[str, Any]:
    """Field names and counts only. No row values leave this function."""
    manifest_bytes, records, meta = _verified_pair(run_root)
    rows = _rows(records)
    shapes = Counter(tuple(sorted(r)) for r in rows)
    manifest = json.loads(manifest_bytes)
    return {"identity": meta, "row_count": len(rows),
            "manifest_keys": sorted(manifest),
            "shapes": [{"fields": list(fields), "rows": n} for fields, n in shapes.most_common()]}


def project(run_root: str | Path, selector: Mapping[str, Any], fields: Iterable[str],
            permitted_output_fields: Iterable[str]) -> dict[str, Any]:
    """Return rows whose discriminator fields equal ``selector`` with only ``fields``.

    ``fields`` must be a subset of ``permitted_output_fields``. A projection naming any other field is refused,
    so the reader cannot be widened by the caller.
    """
    fields, permitted = tuple(fields), frozenset(permitted_output_fields)
    if not fields or not set(fields) <= permitted:
        raise GuardSourceError("projection names a field outside the permitted guard output")
    _m, records, meta = _verified_pair(run_root)
    kept = []
    for row in _rows(records):
        if all(row.get(k) == v for k, v in selector.items()):
            kept.append({k: row.get(k) for k in fields})
    return {"identity": meta, "selector": dict(selector), "rows": kept}


def key_tree(run_root: str | Path, max_depth: int = 6, max_children: int = 40) -> dict[str, Any]:
    """Nested field NAMES with leaf type names and list lengths. Never a leaf value."""
    _m, records, meta = _verified_pair(run_root)

    def walk(node: Any, depth: int) -> Any:
        if isinstance(node, dict):
            if depth >= max_depth:
                return f"dict[{len(node)}]"
            keys = sorted(node)
            tree = {k: walk(node[k], depth + 1) for k in keys[:max_children]}
            if len(keys) > max_children:
                tree["..."] = f"{len(keys) - max_children} more keys"
            return tree
        if isinstance(node, list):
            return {"list": len(node), "item": walk(node[0], depth + 1) if node else None}
        return type(node).__name__

    return {"identity": meta, "rows": [walk(row, 0) for row in _rows(records)]}


REGISTERED_PATH = ("conditions", "PRIMARY_1.00", "comparisons", "C1", "six_clock", "calibration")
LEVEL = "90"
SIDES = ("PCS", "CCS")
HORIZONS = ("H15", "H30", "H60", "H120")
REQUIRED_CELLS = tuple(f"{s}_{h}" for s in SIDES for h in HORIZONS)
STATUS_VOCABULARY = frozenset({"ADEQUATE", "INADEQUATE", "UNRESOLVED", "NOT_RECORDED", "UNDEFINED", "INSUFFICIENT"})


def read_guard_statuses(run_root: str | Path, *, inventory_sha256: str = INVENTORY_SHA256,
                        d02_identity: str = D02_IDENTITY) -> dict[str, Any]:
    """The only data that leaves the reader: status strings for the registered P90 aggregate and eight cells.

    Source: parameter register PRM-GUARD, field ``comparisons.C1.six_clock.calibration.<model>.90`` of the sealed
    IR010-D02 result, PRIMARY B/1.00 only. A model with no entry is NOT_RECORDED; a missing or unrecognized cell is
    UNRESOLVED. Nothing is recomputed and no model's status is copied to another model.
    """
    _m, records, meta = _verified_pair(run_root, inventory_sha256, d02_identity)
    rows = _rows(records)
    if len(rows) != 1:
        raise GuardSourceError("the D02 source must hold exactly one result row")
    node: Any = rows[0]
    for key in REGISTERED_PATH:
        if type(node) is not dict or key not in node:
            raise GuardSourceError(f"registered guard path is absent at {key!r}")
        node = node[key]
    out: dict[str, Any] = {}
    for model in PREDICTORS:
        per_level = node.get(model)
        entry = per_level.get(LEVEL) if type(per_level) is dict else None
        if type(entry) is not dict:
            out[model] = {"aggregate": "NOT_RECORDED", "cells": {c: "NOT_RECORDED" for c in REQUIRED_CELLS},
                          "source_present": False}
            continue
        agg = entry.get("aggregate")
        agg_status = agg.get("status") if type(agg) is dict else None
        cells = entry.get("cells")
        cell_status = {}
        for cell in REQUIRED_CELLS:
            value = cells.get(cell) if type(cells) is dict else None
            status = value.get("status") if type(value) is dict else None
            cell_status[cell] = status if isinstance(status, str) and status in STATUS_VOCABULARY else "UNRESOLVED"
        out[model] = {"aggregate": agg_status if isinstance(agg_status, str) and agg_status in STATUS_VOCABULARY else "UNRESOLVED",
                      "cells": cell_status, "source_present": True}
    return {"identity": meta, "source_path": ".".join(REGISTERED_PATH) + ".<model>." + LEVEL,
            "required_cells": list(REQUIRED_CELLS), "models": out}
