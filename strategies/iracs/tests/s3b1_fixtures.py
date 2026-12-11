"""S3-B1 invented artifact fixtures. Every value is invented; no historical artifact is read.

Layout (synthetic stand-in for the real manifest roots):
  <root>/forecast/<day>.jsonl     IRACS-PREDICTION-0.1 rows, models R0 R1 R2 REF REF-ALL, SHARED B 1.0
  <root>/support/<day>.jsonl      day, minute, inputDigest, eligible, source_present
  <root>/geometry/<day>.jsonl     day, minute, side, state, spot, ISD (+ a credit field that must be dropped)
  <root>/values/<day>.jsonl       IRACS-RISK-VALUES-0.1 rows for all clocks and sides
  <root>/guard/status.json        recorded guard status cells
  <root>/evaluation/<day>.jsonl   decoy outcome file, never listed in the manifest
"""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Callable

from iracs.s3_broker import canonical, manifest_identity
from iracs.seqdecision_policy import CLOCKS

CALENDAR = tuple(f"2026-04-{d:02d}" for d in range(1, 13))
LINEAGE = sha256(b"s3b1-synthetic-lineage").hexdigest()
HISTORY_MIN = 9
SIDES = ("PCS", "CCS")
MODELS = ("R0", "R1", "R2", "REF", "REF-ALL")
SETTING = {"pool": "SHARED", "profile": "B", "limit": "1.0"}
HORIZONS = (15, 30, 60, 120)
LIM = {15: "0.40", 30: "0.50", 60: "0.80", 120: "1.00"}


def hv(*parts: Any) -> int:
    return int(sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def input_digest(day: str, minute: str) -> str:
    return sha256(f"input|{day}|{minute}".encode()).hexdigest()


CONTRACT = "PRIMARY"
VALUES = "IRACS-RISK-VALUES-0.1"


def source_id(day: str, minute: str) -> str:
    return sha256(f"source|{day}|{minute}".encode()).hexdigest()


def joint_id(day: str, minute: str) -> str:
    """Registered derivation (risk_values.validate_values): sha(canonical([VALUES, day, minute, contract, source]))."""
    return sha256(canonical([VALUES, day, minute, CONTRACT, source_id(day, minute)])).hexdigest()


def money(units: int, scale: int = 2) -> str:
    return f"{units // 10 ** scale}.{units % 10 ** scale:0{scale}d}"


def value_row(day: str, minute: str, side: str) -> dict[str, Any]:
    x = hv("anchor", day, minute) % 800  # both sides of one path share the anchor (registered)
    anchor = money(500000 + x * 25)  # 5000.00 .. 5019.75 in quarter points
    large = hv("large", day, minute, side) % 15 == 0
    base = hv("m15", day, minute, side) % (1200 if large else 700)
    cells, total = {}, base
    for h in HORIZONS:
        total += hv("inc", h, day, minute, side) % 250
        cells[str(h)] = {"state": "COMPLETE", "end": "t", "missing": 0, "expected": 3, "valid": 3,
                         "observedMae": money(total), "mae": money(total), "bp": "0.0", "timeToMae": 1}
    cells["UNTIL_1545"] = dict(cells["120"], mae=money(total + 5), observedMae=money(total + 5))
    return {"schema": "IRACS-RISK-VALUES-0.1", "day": day, "minute": minute, "side": side,
            "joint": joint_id(day, minute), "contract": CONTRACT, "source": source_id(day, minute), "anchor": anchor,
            "anchor_status": "VALID", "horizons": cells}


def geometry_row(day: str, minute: str, side: str) -> dict[str, Any]:
    bad = hv("geo", day, minute, side) % 40 == 0
    return {"day": day, "minute": minute, "side": side, "state": "UNPRICEABLE" if bad else "VALID",
            "spot": money(500000 + hv("spot", day, minute) % 100 * 5, 2),
            "ISD": money(1900 + hv("isd", day, minute, side) % 2 * 100 + 75 * (hv("isd2", day) % 2), 2),
            "rawNetCredit": "0.55"}


def _float_bp(mae: str, anchor: str) -> str:  # the producer's float text (a sealed fact of the fixture)
    return repr((float(mae) / float(anchor)) * 10000)


def selection_for(model: str, day_index: int, minute: str) -> list[list[str]]:
    earlier = CALENDAR[:day_index]
    chosen = earlier if model != "R0" else earlier[-HISTORY_MIN:] if day_index != 11 else earlier[1:]
    return [[d, minute, input_digest(d, minute)] for d in chosen]


def status_for(model: str, day_index: int, minute: str) -> tuple[str, str | None]:
    day = CALENDAR[day_index]
    r = hv("status", model, day, minute) % 100
    if day_index == 3:
        return "INELIGIBLE", "EARLY_CLOSE"
    if day_index < HISTORY_MIN:
        return "UNKNOWN", "FEATURE_UNAVAILABLE" if r < 15 else "INSUFFICIENT_SUPPORTED_DATES"
    if r < 10:
        return "UNKNOWN", "INSUFFICIENT_COMPARABLE_DATES"
    if r < 15:
        return "UNKNOWN", "FEATURE_UNAVAILABLE"
    return "SUPPORTED", None


def support_row(day_index: int, minute: str) -> dict[str, Any]:
    """Real feature-record facts: ready[model] is False exactly when the producer reports a missing current input."""
    day = CALENDAR[day_index]
    ready = {m: status_for(m, day_index, minute)[1] not in ("EARLY_CLOSE", "FEATURE_UNAVAILABLE")
             for m in ("R0", "REF", "REF-ALL")}
    return {"day": day, "minute": minute, "inputDigest": input_digest(day, minute), "eligible": day_index != 3,
            "source_present": True, "anchor": "5000.00", "ready": ready}


def forecast_row(model: str, day_index: int, minute: str, side: str, values: dict) -> dict[str, Any]:
    day = CALENDAR[day_index]
    state, reason = status_for(model, day_index, minute)
    selected: list = selection_for(model, day_index, minute) if state == "SUPPORTED" else []
    quantiles: dict[str, Any] = {}
    n = len(selected)
    for h in (*HORIZONS, "UNTIL_1545"):
        levels = {}
        for p in (50, 80, 90):
            k = (p * (n + 1) + 99) // 100
            if selected and k <= n:
                rows = [values[(e, m, side)] for e, m, _ in selected]
                key = str(h)
                ranked = sorted(enumerate(rows), key=lambda x: float(_float_bp(x[1]["horizons"][key]["mae"],
                                                                                x[1]["anchor"])))
                j, path = ranked[k - 1]
                cell = path["horizons"][key]
                levels[str(p)] = {"rank": k, "bp": _float_bp(cell["mae"], path["anchor"]), "joint": path["joint"],
                                  "path": selected[j], "mae": cell["mae"], "anchor": path["anchor"],
                                  "state": "SUPPORTED"}
            else:
                levels[str(p)] = {"rank": k if n else None, "bp": None, "joint": None, "path": None,
                                  "mae": None, "anchor": None, "state": "UNKNOWN"}
        quantiles[str(h)] = levels
    return {"schema": "IRACS-PREDICTION-0.1", "day": day, "minute": minute, "side": side,
            "inputDigest": input_digest(day, minute), "n": n, "selected": selected, "quantiles": quantiles,
            "model": model, "pool": "SHARED", "profile": "B", "limit": "1.0", "state": state, "reason": reason,
            "comparable_dates": n}


def dumps(rows: list[dict]) -> bytes:
    return b"".join(json.dumps(r, sort_keys=True, separators=(",", ":")).encode() + b"\n" for r in rows)


class Fixture:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.values = {(d, m, s): value_row(d, m, s) for d in CALENDAR for m in CLOCKS for s in SIDES}
        files: dict[str, dict[str, bytes]] = {"forecast": {}, "support": {}, "geometry": {}, "values": {}, "guard": {}}
        for i, day in enumerate(CALENDAR):
            forecast = [forecast_row(model, i, m, s, self.values) for model in MODELS for m in CLOCKS for s in SIDES]
            forecast += [dict(forecast_row("REF", i, m, "PCS", self.values), pool="OWN", selected=[["2099-01-01", m, "0" * 64]],
                              n=1, state="SUPPORTED", reason=None) for m in CLOCKS[:2]]  # OWN decoys, filtered out
            files["forecast"][f"{day}.jsonl"] = dumps(forecast)
            files["support"][f"{day}.jsonl"] = dumps([support_row(i, m) for m in CLOCKS])
            files["geometry"][f"{day}.jsonl"] = dumps([geometry_row(day, m, s) for m in CLOCKS for s in SIDES])
            files["values"][f"{day}.jsonl"] = dumps([self.values[(day, m, s)] for m in CLOCKS for s in SIDES])
        cells = [f"{s}:H{h}" for s in SIDES for h in HORIZONS]
        guard = {"R0": {c: "ADEQUATE" for c in cells}, "REF": {c: "UNRESOLVED" for c in cells}}
        files["guard"]["status.json"] = json.dumps(guard, sort_keys=True).encode()
        self.manifest: dict[str, Any] = {
            "schema": "IRACS-IR011-S3-ARTIFACT-MANIFEST-0.1", "tier": "SYNTHETIC", "calendar": list(CALENDAR),
            "registered_lineage": LINEAGE, "value_contract": CONTRACT,
            "exact_quantile_capability": {"R0": True, "REF": True, "RALL": True},
            "release_index": {d: {"lineage": LINEAGE, "available_from": CALENDAR[min(i + 1, len(CALENDAR) - 1)]}
                              for i, d in enumerate(CALENDAR)},
            "inventory": {}}
        for kind, group in files.items():
            for rel, data in group.items():
                path = self.root / kind / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        (self.root / "evaluation").mkdir(exist_ok=True)
        (self.root / "evaluation" / f"{CALENDAR[0]}.jsonl").write_bytes(b'{"decoy":"outcome"}\n')
        self.reinventory()

    def reinventory(self) -> None:
        inv = {}
        for kind in ("forecast", "support", "geometry", "values", "guard"):
            inv[kind] = {}
            for path in sorted((self.root / kind).iterdir()):
                data = path.read_bytes()
                day = path.stem if path.suffix == ".jsonl" else None
                inv[kind][path.name] = {"sha256": sha256(data).hexdigest(), "bytes": len(data), "day": day}
        self.manifest["inventory"] = inv
        self.manifest["manifest_sha256"] = manifest_identity(self.manifest)

    def rewrite(self, kind: str, day: str, transform: Callable[[list[dict]], list[dict]]) -> None:
        path = self.root / kind / f"{day}.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        path.write_bytes(dumps(transform(rows)))
        self.reinventory()
