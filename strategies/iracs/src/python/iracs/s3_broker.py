"""IR011-S3-B1 restricted artifact broker (deny by default, software enforced).

GUARANTEE (in-process): policy and census modules receive projected records, not paths or readers.
Every file read goes through ``Broker._read``, which accepts only files named in the artifact manifest
inventory with their SHA-256, under a granted capability, and (for released historical path values)
only for a date strictly before the current decision context, with a registered release lineage whose
availability date is not after the decision date, and only for paths in a sealed selection token that
the forecast capability issued for the same decision context. A token is issued only from a forecast record
that this broker itself read and authenticated for that context (F01): callers never supply the selected paths.

LIMITS: this is Python-level enforcement inside one process. It does not stop code that bypasses the
module, and it does not provide OS isolation. Real-artifact execution additionally requires the tested
OS-level isolation named in the receipt (WSL2 with Landlock and seccomp), which S3-B1 does not establish.
Windows ACLs are not used or modified. Evaluation envelopes and DELAY5 are never readable.
"""

from __future__ import annotations

from collections import Counter

from dataclasses import dataclass
from hashlib import sha256
import json
import os
import re
from pathlib import Path
import secrets
from typing import Any, Iterable, Mapping

from .s3_adapters import (REAL_GATE_KEYS, REAL_REPRESENTATION, AdapterError, adapt_forecast, adapt_geometry,
                          adapt_support, clock_minute, clock_text)
from .s3_exact import HORIZONS, ExactError, PathValue, exact_decimal

CAPABILITY_CLASSES = ("STRUCTURAL_METADATA", "STRUCTURAL_FIELDS", "FORECAST_SUPPORT", "GEOMETRY",
                      "RELEASED_HISTORICAL_PATH_VALUES", "GUARD_STATUS")
KIND_TO_CLASS = {"forecast": "FORECAST_SUPPORT", "support": "FORECAST_SUPPORT", "geometry": "GEOMETRY",
                 "control": "STRUCTURAL_FIELDS",
                 "values": "RELEASED_HISTORICAL_PATH_VALUES", "guard": "GUARD_STATUS"}
DENIED_KINDS = frozenset({"evaluation", "delay5", "evidence"})
CELL_FIELDS = frozenset({"state", "end", "missing", "expected", "valid", "observedMae", "mae", "bp", "timeToMae"})
VALUE_ROW_FIELDS = frozenset({"schema", "day", "minute", "side", "joint", "contract", "source", "anchor",
                              "anchor_status", "horizons"})
GATE_HORIZON_KEYS = {h: str(h) for h in HORIZONS}
DIAGNOSTIC_HORIZON = "UNTIL_1545"


class AccessDenied(PermissionError):
    """The request is outside the registered access boundary."""


class IntegrityError(ValueError):
    """Identity, inventory, schema or hash mismatch."""


_DECIMAL = re.compile(r"^-?\d+(\.\d+)?$")


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8") + b"\n"


def manifest_identity(manifest: Mapping[str, Any]) -> str:
    return sha256(canonical({k: v for k, v in manifest.items() if k != "manifest_sha256"})).hexdigest()


@dataclass(frozen=True)
class DecisionContext:
    day: str
    serial: int


@dataclass(frozen=True)
class SelectionToken:
    token_id: str
    day: str
    serial: int
    model: str
    minute: str
    side: str
    pool: str
    profile: str
    limit: str
    forecast_row_sha256: str
    forecast_input_digest: str


class Broker:
    """One broker per run. Capabilities are handed out per granted class."""

    def __init__(self, root: str | os.PathLike, manifest: Mapping[str, Any], grants: Iterable[str]):
        self._root = Path(root).resolve()
        self._manifest = dict(manifest)
        self._kind_roots = dict(manifest.get("roots") or {})  # per-kind roots, relative to the base root
        if manifest.get("manifest_sha256") != manifest_identity(manifest):
            raise IntegrityError("artifact manifest identity does not match its content")
        self._grants = frozenset(grants)
        if not self._grants <= set(CAPABILITY_CLASSES):
            raise AccessDenied("unknown capability class requested")
        self._calendar = tuple(manifest["calendar"])
        if self._calendar != tuple(sorted(set(self._calendar))):
            raise IntegrityError("manifest calendar must be unique and ascending")
        self._inventory = manifest["inventory"]
        for kind in self._inventory:
            if kind in DENIED_KINDS:
                raise AccessDenied(f"artifact kind {kind!r} may never appear in an S3 manifest")
            if kind not in KIND_TO_CLASS:
                raise IntegrityError(f"unregistered artifact kind {kind!r}")
        if manifest.get("scope") == "STRUCTURAL_INSPECTION_NON_VALUE_ARTIFACTS_ONLY" and "values" in self._inventory:
            raise AccessDenied("a structural manifest may never list value files")
        self._release = manifest["release_index"]
        self._lineage = manifest["registered_lineage"]
        self._serial = 0
        self._current: DecisionContext | None = None
        self._tokens: dict[str, tuple[SelectionToken, tuple]] = {}
        self._served: dict[tuple, dict[str, Any]] = {}
        self._value_contract = manifest.get("value_contract")
        if "values" in self._inventory and (type(self._value_contract) is not str or not self._value_contract):
            raise IntegrityError("the manifest must declare the value-row contract")
        self._value_cache: dict[tuple[str, str, str], PathValue] = {}
        self._real = manifest.get("representation") == REAL_REPRESENTATION
        self._hkeys = dict(REAL_GATE_KEYS) if self._real else dict(GATE_HORIZON_KEYS)
        self._support_digest_cache: dict[str, dict[int, str]] = {}
        self._source_identities: dict[tuple, list] = {}
        self.excluded_forecast_rows = 0
        self.representation_tally: Counter = Counter()
        self.access_log: list[dict[str, Any]] = []

    # ------------------------------------------------------------------ capabilities
    def capability(self, name: str):
        classes = {"structural": (StructuralCapability, "STRUCTURAL_METADATA"),
                   "fields": (StructuralFieldsCapability, "STRUCTURAL_FIELDS"),
                   "forecast": (ForecastCapability, "FORECAST_SUPPORT"),
                   "geometry": (GeometryCapability, "GEOMETRY"),
                   "values": (PathValueCapability, "RELEASED_HISTORICAL_PATH_VALUES"),
                   "guard": (GuardCapability, "GUARD_STATUS")}
        if name not in classes:
            raise AccessDenied("unknown capability")
        cls, needed = classes[name]
        if needed not in self._grants:
            raise AccessDenied(f"capability class {needed} is not granted")
        return cls(self)

    # ------------------------------------------------------------------ chronology
    def begin_decision(self, day: str) -> DecisionContext:
        """Decision dates must advance strictly; an earlier or repeated date is refused."""
        if day not in self._calendar:
            raise AccessDenied("decision date is not in the registered calendar")
        if self._current is not None and day <= self._current.day:
            raise AccessDenied("decision contexts must advance chronologically")
        self._serial += 1
        self._current = DecisionContext(day, self._serial)
        return self._current

    def _check_context(self, ctx: DecisionContext) -> None:
        if self._current is None or ctx != self._current:
            raise AccessDenied("stale or foreign decision context")

    # ------------------------------------------------------------------ the only file reader
    def _read(self, kind: str, rel: str, purpose: str, ctx_day: str | None) -> bytes:
        if kind in DENIED_KINDS or kind not in self._inventory:
            raise AccessDenied(f"artifact kind {kind!r} is denied")
        entry = self._inventory[kind].get(rel)
        if entry is None:
            raise AccessDenied("file is not in the exact manifest inventory")
        if (not isinstance(rel, str) or rel.startswith(("/", "\\")) or ".." in Path(rel).parts or
                ":" in rel or "\\" in rel):
            raise AccessDenied("path traversal or absolute path")
        kind_root = self._kind_root(kind)
        path = kind_root / rel
        walk = self._root
        for part in (*Path(self._kind_roots.get(kind, kind)).parts, *Path(rel).parts):
            walk = walk / part
            if os.path.islink(walk) or _is_reparse(walk):
                raise AccessDenied("symbolic link or reparse point in artifact path")
        real = path.resolve()
        if kind_root.resolve() not in real.parents:
            raise AccessDenied("path escapes the allowed root")
        data = real.read_bytes()
        if sha256(data).hexdigest() != entry["sha256"] or len(data) != entry["bytes"]:
            raise IntegrityError(f"{kind}/{rel} does not match its inventory identity")
        self.access_log.append({"kind": kind, "file": rel, "purpose": purpose, "ctx_day": ctx_day,
                                "sha256": entry["sha256"]})
        return data

    def _kind_root(self, kind: str) -> Path:
        """Per-kind root declared in the hash-bound manifest, relative to the base root; never absolute."""
        declared = self._kind_roots.get(kind, kind)
        if (not isinstance(declared, str) or declared.startswith(("/", "\\")) or ":" in declared or
                "\\" in declared or ".." in Path(declared).parts):
            raise AccessDenied("artifact root must be a relative path inside the base root")
        return self._root / declared

    def _file_for(self, kind: str, day: str) -> str:
        """The single records file of a date. Entries may carry role 'records' or 'manifest' (real layout)."""
        found = [(rel, entry) for rel, entry in self._inventory[kind].items()
                 if entry.get("day") == day and entry.get("role", "records") == "records"]
        if len(found) > 1:
            raise IntegrityError(f"more than one {kind} records file in the manifest for {day}")
        if found:
            return found[0][0]
        raise IntegrityError(f"no {kind} file in the manifest for {day}")

    def _support_digest(self, ctx_day: str, day: str, minute: int) -> str:
        """inputDigest of an EARLIER historical date and clock, from the authenticated support record."""
        if day >= ctx_day:
            raise IntegrityError("a selected path must be strictly earlier than the decision date")
        table = self._support_digest_cache.get(day)
        if table is None:
            rows = _jsonl(self._read("support", self._file_for("support", day), "SUPPORT_DIGEST_LOOKUP", ctx_day))
            table = {}
            for row in rows:
                if row.get("day") != day or row.get("minute") in table:
                    raise IntegrityError("support record date mismatch or duplicate clock")
                table[row["minute"]] = row["inputDigest"]
            self._support_digest_cache[day] = table
        digest = table.get(minute)
        if digest is None:
            raise IntegrityError("selected path has no authenticated support record")
        return digest

    def _register_forecast(self, ctx: DecisionContext, rows: list[dict], file_sha256: str) -> None:
        """Remember the authenticated forecast records served for this context (F01)."""
        self._served = {k: v for k, v in self._served.items() if k[0] == ctx.serial}
        for row in rows:
            try:
                key = (ctx.serial, row["model"], row["pool"], row["profile"], row["limit"], row["minute"], row["side"])
                selected = tuple(tuple(item) for item in row["selected"])
                digest = row["inputDigest"]
            except (KeyError, TypeError) as exc:
                raise IntegrityError("forecast record lacks its identity fields") from exc
            if key in self._served:
                raise IntegrityError("duplicate forecast record identity within one decision date")
            self._source_identities[key] = row.pop("_source_selected", None)
            self._served[key] = {"row_sha256": sha256(canonical(row)).hexdigest(), "selected": selected,
                                 "input_digest": digest, "file_sha256": file_sha256, "state": row.get("state")}

    def _issue_token(self, ctx: DecisionContext, model: str, pool: str, profile: str, limit: str,
                     minute: str, side: str) -> SelectionToken:
        record = self._served.get((ctx.serial, model, pool, profile, limit, minute, side))
        if record is None:
            raise AccessDenied("no authenticated sealed forecast record for this decision context and key")
        if record["state"] != "SUPPORTED" or not record["selected"]:
            raise AccessDenied("the sealed forecast record carries no selected paths")
        token = SelectionToken(secrets.token_hex(16), ctx.day, ctx.serial, model, minute, side, pool, profile, limit,
                               record["row_sha256"], record["input_digest"])
        self._tokens[token.token_id] = (token, record["selected"])
        return token


def _is_reparse(path: Path) -> bool:
    try:
        return bool(os.lstat(path).st_file_attributes & 0x400)  # FILE_ATTRIBUTE_REPARSE_POINT (Windows only)
    except (AttributeError, OSError):
        return False


def _jsonl(data: bytes) -> list[dict]:
    rows = []
    for line in data.decode("utf-8").split("\n"):
        if line:
            row = json.loads(line, parse_constant=_reject_constant)
            if type(row) is not dict:
                raise IntegrityError("record is not an object")
            rows.append(row)
    return rows


def _reject_constant(name: str):
    raise IntegrityError(f"non-finite JSON constant {name} is rejected")


# ---------------------------------------------------------------------- capabilities
class _Capability:
    def __init__(self, broker: Broker):
        self._b = broker


class StructuralCapability(_Capability):
    """Metadata only: identities, counts, key sets. No record content, no values."""

    def manifest_identity(self) -> str:
        return self._b._manifest["manifest_sha256"]

    def inventory_counts(self) -> dict[str, int]:
        return {kind: len(files) for kind, files in sorted(self._b._inventory.items())}

    def verify_hash(self, kind: str, rel: str) -> str:
        """Hash a non-value artifact file. The value ledger is authenticated only inside a decision context."""
        if kind == "values":
            raise AccessDenied("value files are authenticated only at their permitted access boundary")
        data = self._b._read(kind, rel, "STRUCTURAL_HASH", None)
        return sha256(data).hexdigest()


_IDENTITY = {"day", "minute", "side", "model", "pool", "profile", "limit", "state", "reason", "schema", "inputDigest"}
STRUCTURAL_PROJECTIONS = {
    # kind -> the only top-level fields whose values may leave a structural read (all non-value, non-outcome)
    "forecast": _IDENTITY | {"n", "comparable_dates"},
    "support": {"day", "minute", "schema", "contract", "inputDigest", "eligible", "source_present", "history_complete",
                "opening_complete"},
    "geometry": {"day", "minute", "side", "schema", "state", "reason", "sessionEligibility", "observationContract"},
}
WITNESS_FIELDS = ("rank", "path", "joint", "mae", "anchor", "bp", "state")


class StructuralFieldsCapability(_Capability):
    """Field-projected structural reads of forecast, support and geometry records (S3-B2).

    A projection returns identity fields, presence flags and format classes, never feature, quantile, path,
    price or value content. Value files, evaluation, DELAY5 and ledger control files are not reachable here.
    """

    def read_projected(self, kind: str, day: str) -> list[dict]:
        if kind not in STRUCTURAL_PROJECTIONS:
            raise AccessDenied(f"{kind!r} is not a structurally inspectable artifact kind")
        if day not in self._b._calendar:
            raise AccessDenied("date is not in the registered calendar")
        rel = self._b._file_for(kind, day)
        rows = _jsonl(self._b._read(kind, rel, "STRUCTURAL_FIELDS", None))
        allowed = STRUCTURAL_PROJECTIONS[kind]
        out = []
        for row in rows:
            item = {k: row.get(k) for k in allowed if k in row}
            item["_keys"] = sorted(row)
            if kind == "forecast":
                sel = row.get("selected")
                item["selected_shape"] = {"type": type(sel).__name__, "length": len(sel) if isinstance(sel, list) else None,
                                          "element_arity": sorted({len(e) for e in sel if isinstance(e, list)}) if isinstance(sel, list) else None,
                                          "element_types": sorted({tuple(type(x).__name__ for x in e) for e in sel if isinstance(e, list)}, key=str) if isinstance(sel, list) else None}
                cells = {}
                for h, levels in (row.get("quantiles") or {}).items():
                    for pct, cell in levels.items():
                        cells[f"{h}/{pct}"] = {"state": cell.get("state"),
                                               "witness_present": {f: cell.get(f) is not None for f in WITNESS_FIELDS},
                                               "keys": sorted(cell)}
                item["quantile_cells"] = cells
            elif kind == "support":
                ready = row.get("ready")
                item["ready_keys"] = sorted(ready) if isinstance(ready, dict) else None
                item["ready"] = {k: v for k, v in ready.items() if isinstance(v, bool)} if isinstance(ready, dict) else None
                item["ready_types"] = sorted({type(v).__name__ for v in ready.values()}) if isinstance(ready, dict) else None
                item["anchor_present"] = row.get("anchor") is not None
            else:
                for f in ("spot", "ISD"):
                    v = row.get(f)
                    item[f"{f}_format"] = ("null" if v is None else "decimal" if isinstance(v, str) and _DECIMAL.fullmatch(v) else type(v).__name__)
            out.append(item)
        return out

    def read_control(self, rel: str) -> list[dict]:
        """Ledger phase control records (identities and parent links only), exact manifest files only."""
        if rel not in self._b._inventory.get("control", {}):
            raise AccessDenied("control file is not in the exact manifest inventory")
        rows = _jsonl(self._b._read("control", rel, "STRUCTURAL_FIELDS", None))
        return [{k: row.get(k) for k in ("day", "parent", "payload", "phase", "schema")} for row in rows]


class ForecastCapability(_Capability):
    """Forecast and support records. Forecast and geometry only for the current context day."""

    def read_forecast_day(self, ctx: DecisionContext) -> list[dict]:
        self._b._check_context(ctx)
        rel = self._b._file_for("forecast", ctx.day)
        data = self._b._read("forecast", rel, "FORECAST_DAY", ctx.day)
        rows = _jsonl(data)
        if self._b._real:
            binding = self._b._manifest["registered_binding"]
            kept = [r for r in rows if r.get("model") in ("R0", "REF", "REF-ALL") and
                    (r.get("pool"), r.get("profile"), r.get("limit")) == (binding["pool"], binding["profile"], binding["limit"])]
            self._b.excluded_forecast_rows += len(rows) - len(kept)  # R1, R2 and other settings are never adapted or read further
            rows = kept
            adapted = []
            for row in rows:
                new, original = adapt_forecast(row, lambda d, m: self._b._support_digest(ctx.day, d, m), self._b.representation_tally)
                new["_source_selected"] = original
                adapted.append(new)
            rows = adapted
        self._b._register_forecast(ctx, rows, sha256(data).hexdigest())
        return rows

    def source_identities(self, ctx: DecisionContext, token: SelectionToken) -> list:
        """Original sealed selected-path triples, kept distinct from the normalized clock and digest."""
        self._b._check_context(ctx)
        key = (ctx.serial, token.model, token.pool, token.profile, token.limit, token.minute, token.side)
        return [list(i) for i in (self._b._source_identities.get(key) or [])]

    def read_support_day(self, ctx: DecisionContext, day: str) -> list[dict]:
        self._b._check_context(ctx)
        if day > ctx.day:
            raise AccessDenied("future support records are denied")
        rel = self._b._file_for("support", day)
        rows = _jsonl(self._b._read("support", rel, "SUPPORT_DAY", ctx.day))
        return [adapt_support(r) for r in rows] if self._b._real else rows

    def issue_selection_token(self, ctx: DecisionContext, model: str, pool: str, profile: str, limit: str,
                              minute: str, side: str) -> SelectionToken:
        """The selected set comes from the sealed forecast record this broker authenticated, never from the caller."""
        self._b._check_context(ctx)
        return self._b._issue_token(ctx, model, pool, profile, limit, minute, side)

    def sealed_selection(self, ctx: DecisionContext, token: SelectionToken) -> tuple[tuple[str, str, str], ...]:
        self._b._check_context(ctx)
        registered = self._b._tokens.get(token.token_id)
        if registered is None or registered[0] != token or token.serial != ctx.serial:
            raise AccessDenied("selection token is forged, stale or issued for another decision context")
        return registered[1]


class GeometryCapability(_Capability):
    def read_geometry_day(self, ctx: DecisionContext) -> list[dict]:
        self._b._check_context(ctx)
        rel = self._b._file_for("geometry", ctx.day)
        rows = _jsonl(self._b._read("geometry", rel, "GEOMETRY_DAY", ctx.day))
        return [adapt_geometry(r) for r in rows] if self._b._real else rows


class GuardCapability(_Capability):
    """Sealed recorded status cells only. No calibration inputs."""

    def read_status_cells(self) -> dict:
        rel = next(iter(self._b._inventory["guard"]))
        data = json.loads(self._b._read("guard", rel, "GUARD_STATUS", None).decode("utf-8"))
        return data


class PathValueCapability(_Capability):
    """Released historical path values, projected to state, anchor and exact MAE of the four gate horizons."""

    def read_selected_paths(self, ctx: DecisionContext, token: SelectionToken, side: str,
                            paths: Iterable[tuple[str, str, str]] | None = None) -> list[PathValue]:
        self._b._check_context(ctx)
        registered = self._b._tokens.get(token.token_id)
        if registered is None or registered[0] != token or token.serial != ctx.serial or token.day != ctx.day:
            raise AccessDenied("selection token is forged, stale or issued for another decision context")
        if side != token.side:
            raise AccessDenied("side differs from the sealed selection")
        wanted = list(registered[1] if paths is None else paths)
        if len(set(wanted)) != len(wanted) or not set(wanted) <= set(registered[1]):
            raise AccessDenied("requested path is not a member of the sealed selected set")
        out = []
        for (day, minute, digest) in wanted:
            out.append(self._one(ctx, day, minute, side))
        return out

    def _check_provenance(self, rows: list[dict], row: dict, day: str, minute: str) -> None:
        """F02: registered value-row identity relation (risk_values.validate_values) checked at the boundary."""
        source = row["source"]
        if type(source) is not str or len(source) != 64 or not set(source) <= set("0123456789abcdef"):
            raise IntegrityError("value row source identity is not a SHA-256 digest")
        if row["contract"] != self._b._value_contract or row["day"] != day:
            raise IntegrityError("value row contract or date differs from the manifest")
        expected = sha256(canonical(["IRACS-RISK-VALUES-0.1", day, row["minute"], row["contract"], source])).hexdigest()
        if row["joint"] != expected:
            raise IntegrityError("value row joint identity differs from its registered derivation")
        twins = [r for r in rows if r.get("day") == day and r.get("minute") == (clock_minute(minute) if self._b._real else minute)]
        if len(twins) != 2 or {r.get("side") for r in twins} != {"PCS", "CCS"} or any(
                (r.get("anchor"), r.get("source"), r.get("joint")) != (row["anchor"], source, row["joint"]) for r in twins):
            raise IntegrityError("directional value rows of one path disagree on anchor, source or joint identity")
        previous = None
        for key in self._b._hkeys.values():  # only the granted gate-horizon mae is inspected, never observedMae
            cell = row["horizons"][key]
            if cell.get("state") == "COMPLETE":
                magnitude = exact_decimal(cell["mae"], "mae")
                if previous is not None and magnitude < previous:
                    raise IntegrityError("MAE is not monotone across the gate horizons")
                previous = magnitude

    def _one(self, ctx: DecisionContext, day: str, minute: str, side: str) -> PathValue:
        if day >= ctx.day:
            raise AccessDenied("current-date or future-date realized values are denied")
        release = self._b._release.get(day)
        if release is None or release.get("lineage") != self._b._lineage:
            raise AccessDenied("no valid registered release lineage for the historical date")
        if release.get("available_from", "9999-12-31") > ctx.day:
            raise AccessDenied("historical release was not available before the decision")
        key = (day, minute, side)
        if key in self._b._value_cache:
            return self._b._value_cache[key]
        rel = self._b._file_for("values", day)
        rows = _jsonl(self._b._read("values", rel, "RELEASED_HISTORICAL_VALUES", ctx.day))
        raw_minute = clock_minute(minute) if self._b._real else minute
        found = [r for r in rows if r.get("day") == day and r.get("minute") == raw_minute and r.get("side") == side]
        if len(found) != 1:
            raise IntegrityError("selected historical path is missing or duplicated in its released file")
        row = found[0]
        if set(row) != VALUE_ROW_FIELDS or row["schema"] != "IRACS-RISK-VALUES-0.1":
            raise IntegrityError("historical value row schema mismatch")
        self._check_provenance(rows, row, day, minute)
        horizons = row["horizons"]
        if type(horizons) is not dict or set(horizons) != set(self._b._hkeys.values()) | {DIAGNOSTIC_HORIZON}:
            raise IntegrityError("value row does not carry the five-horizon source schema")
        mae = {}
        for h in HORIZONS:
            cell = horizons[self._b._hkeys[h]]
            if type(cell) is not dict or set(cell) != CELL_FIELDS:
                raise IntegrityError("value horizon cell schema mismatch")
            if cell["state"] != "COMPLETE":
                raise IntegrityError("selected historical path is incomplete at a gate horizon; n is not changed")
            mae[h] = exact_decimal(cell["mae"], "mae")
        try:
            value = PathValue(day, minute, side, exact_decimal(row["anchor"], "anchor"), mae, row["joint"])
        except ExactError as exc:
            raise IntegrityError(str(exc)) from exc
        self._b._value_cache[key] = value
        return value
