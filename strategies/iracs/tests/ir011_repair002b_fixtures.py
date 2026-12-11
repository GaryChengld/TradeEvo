"""Repair 002-B bounded synthetic fixtures. Every value is invented.

The fixtures are deterministic functions of SHA-256 digests of small tags, so a
reviewer can regenerate them byte for byte. No research artifact is read.

Exact decimals are built from integer units of 1e-32 and the string
constructor, because Decimal arithmetic would round at 28 digits.
"""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
from typing import Any

from iracs.seqdecision_inputs import ClockState, NeighborIdentity, missing_clock_state
from iracs.seqdecision_policy import CLOCKS, DayInput, required_passes

MODELS = ("R0", "REF", "RALL")
SIDES = ("PCS", "CCS")
HORIZONS = (15, 30, 60, 120)
QUANTILE_KEY = {15: (90, 15), 30: (80, 30), 60: (90, 60), 120: (90, 120)}
LIMIT_NUMERATOR = {15: 40, 30: 50, 60: 80, 120: 100}  # hundredths of ISD
UNIT_EXPONENT = 32
CENT = 10 ** (UNIT_EXPONENT - 2)
TINY = 1  # 1e-32, below the 28-digit default context
ISD_TINY = 1000  # 1e-29, a 31-significant-digit difference near 20

POOL = tuple(
    NeighborIdentity(f"2031-{1 + i // 28:02d}-{1 + i % 28:02d}", f"09:{(i % 12) * 5:02d}",
                     sha256(f"ir011-repair002b-path-{i}".encode()).hexdigest())
    for i in range(200))

MAIN_CALENDAR = (tuple(f"2026-04-{d:02d}" for d in range(1, 21)) +
                 tuple(f"2026-05-{d:02d}" for d in range(1, 6)) +
                 tuple(f"2026-06-{d:02d}" for d in range(1, 4)))
SMALL_CALENDAR = (tuple(f"2026-03-{d:02d}" for d in range(26, 32)) +
                  tuple(f"2026-04-{d:02d}" for d in range(1, 7)))
CLOSED_DAY_INDEX = {"main": 12, "small": 9}


def hv(*parts: Any) -> int:
    return int(sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:12], 16)


def dec(units: int) -> Decimal:
    if units < 0:
        raise ValueError("fixture decimals are nonnegative")
    return Decimal(f"{units}E-{UNIT_EXPONENT}")


def _isd_series(tag: str, day_index: int, side: str) -> list[int]:
    state = hv(tag, "isd0", day_index, side) % 3
    values = {0: 20 * 10 ** UNIT_EXPONENT, 1: 20 * 10 ** UNIT_EXPONENT + 5 * 10 ** (UNIT_EXPONENT - 1),
              2: 20 * 10 ** UNIT_EXPONENT + ISD_TINY, 3: 19 * 10 ** UNIT_EXPONENT + 5 * 10 ** (UNIT_EXPONENT - 1)}
    out = []
    for ci in range(len(CLOCKS)):
        r = hv(tag, "isd", day_index, side, ci) % 100
        if r < 60:
            pass
        elif r < 80:
            state = 1
        elif r < 90:
            state = 3
        elif r < 96:
            state = 2
        else:
            state = 0
        out.append(values[state])
    return out


def _spot(tag: str, day_index: int, side: str, ci: int) -> Decimal:
    r = hv(tag, "spot", day_index, side, ci) % 100
    return Decimal("5000") if r < 85 else Decimal("5000.5") if r < 93 else Decimal("4999.5")


def _levels(tag: str, day_index: int, model: str, side: str) -> list[int]:
    probability = {"R0": 58, "REF": 42, "RALL": 36}[model]
    out, previous = [], None
    for ci in range(len(CLOCKS)):
        r = hv(tag, "adm", day_index, model, side, ci)
        if previous is not None and r % 10 < 7:
            level = previous
        else:
            level = 0 if (r // 10) % 100 >= probability else 1 + (r // 1000) % 4
        out.append(level)
        previous = level
    return out


def _regime(tag: str, day_index: int) -> str:
    r = hv(tag, "regime", day_index) % 100
    return "quiet" if r < 12 else "pcs_only" if r < 35 else "conflict" if r < 60 else "mixed"


def _counts(level: int, n: int) -> tuple[dict[int, int], int]:
    if level == 0:
        return {h: 0 for h in HORIZONS}, 0
    r80 = required_passes(80, n)
    if level == 1:
        return {15: n, 30: r80, 60: n, 120: n}, n // 2
    if level == 2:
        return {h: n for h in HORIZONS}, n // 2
    if level == 3:
        return {15: n, 30: r80, 60: n, 120: n}, (4 * n + 4) // 5
    return {h: n for h in HORIZONS}, n


def _quantile_series(tag: str, day_index: int, model: str, side: str) -> list[dict[int, int]]:
    base = {15: 100, 30: 150, 60: 250, 120: 350}
    cents = {h: (base[h] + hv(tag, "q0", day_index, model, side) % 30) * CENT for h in HORIZONS}
    out = []
    for ci in range(len(CLOCKS)):
        r = hv(tag, "q", day_index, model, side, ci) % 1000
        if r < 330:
            delta = {h: -CENT for h in HORIZONS}
        elif r < 560:
            delta = {h: 0 for h in HORIZONS}
        elif r < 700:
            delta = {h: CENT for h in HORIZONS}
        elif r < 770:
            delta = {h: TINY for h in HORIZONS}
        elif r < 840:
            delta = {h: -TINY for h in HORIZONS}
        elif r < 940:
            odd = HORIZONS[r % 4]
            delta = {h: (CENT if h == odd else -CENT) for h in HORIZONS}
        else:
            delta = {h: -cents[h] for h in HORIZONS}  # reset to exact zero
        cents = {h: max(0, cents[h] + delta[h]) for h in HORIZONS}
        out.append(dict(cents))
    return out


def _path_series(tag: str, day_index: int, model: str, side: str) -> list[tuple[int, int]]:
    """(n, pool offset) per clock: same, partial overlap, disjoint or sample-size change."""
    n, offset, out = 30, hv(tag, "off", day_index, model, side) % 60, []
    for ci in range(len(CLOCKS)):
        r = hv(tag, "path", day_index, model, side, ci) % 100
        if r < 58:
            pass
        elif r < 78:
            offset = (offset + 5) % 100
        elif r < 88:
            offset = (offset + 70) % 100
        else:
            n = 31 if n == 30 else 30
        out.append((n, offset))
    return out


def build_days(tag: str, calendar: tuple[str, ...], *, r0_exact_quantiles: bool = True,
               unavailable_prefix: dict[str, int] | None = None) -> tuple[DayInput, ...]:
    """Build one DayInput per calendar date with the full 24 x 2 x 3 state grid."""
    unavailable_prefix = unavailable_prefix or {"R0": 3, "REF": 5, "RALL": 5}
    closed = CLOSED_DAY_INDEX[tag]
    capability = {"R0": r0_exact_quantiles, "REF": True, "RALL": True}
    days = []
    for di, day in enumerate(calendar):
        regime = _regime(tag, di)
        states: dict[tuple[str, str, str], ClockState] = {}
        for side in SIDES:
            isd = _isd_series(tag, di, side)
            for model in MODELS:
                levels = _levels(tag, di, model, "PCS" if regime == "conflict" else side)
                if regime == "pcs_only" and side == "CCS":
                    levels = [0] * len(CLOCKS)
                if regime == "quiet":
                    levels = [0 if ci < 10 else lvl for ci, lvl in enumerate(levels)]
                quantiles = _quantile_series(tag, di, model, side)
                paths = _path_series(tag, di, model, side)
                for ci, clock in enumerate(CLOCKS):
                    key = (clock, side, model)
                    if di == closed:
                        states[key] = missing_clock_state(day, clock, side, model)
                        continue
                    r = hv(tag, "status", di, model, side, ci) % 100
                    geometry_state = "UNPRICEABLE" if hv(tag, "geo", di, side, ci) % 100 < 4 else "VALID"
                    causal = di >= unavailable_prefix.get(model, 0)
                    status = ("MISSING" if not causal else "NO_SUPPORT_POOL" if r < 3 else
                              "NO_SUPPORT_NEIGHBOURS" if r < 5 else "MISSING" if r < 7 else "ESTIMATED")
                    spot = _spot(tag, di, side, ci)
                    if status != "ESTIMATED":
                        states[key] = ClockState(
                            day, clock, side, model, True, geometry_state, spot, dec(isd[ci]),
                            status, status, causal, None, None, {}, {}, (), False)
                        continue
                    n, offset = paths[ci]
                    marginal, joint = _counts(levels[ci], n)
                    qvalues = {QUANTILE_KEY[h]: dec(quantiles[ci][h]) for h in HORIZONS}
                    complete, permitted = True, False
                    if model == "R0" and not r0_exact_quantiles:
                        qvalues, complete = {}, False
                    elif model == "R0" and hv(tag, "qmiss", di, side, ci) % 100 < 2:
                        qvalues = {k: v for k, v in qvalues.items() if k != QUANTILE_KEY[60]}
                        complete, permitted = False, True
                    states[key] = ClockState(
                        day, clock, side, model, True, geometry_state, spot, dec(isd[ci]),
                        "ESTIMATED", None, causal, n, joint, marginal, qvalues,
                        POOL[offset:offset + n], complete, permitted)
        days.append(DayInput(day, calendar, states, capability))
    return tuple(days)


def to_units(value: Decimal) -> int:
    """Exact integer count of 1e-32 units (Decimal.scaleb would round at 28 digits)."""
    sign, digits, exponent = value.as_tuple()
    if sign or not isinstance(exponent, int) or exponent + UNIT_EXPONENT < 0:
        raise ValueError("fixture decimal is not a nonnegative multiple of 1e-32")
    return int("".join(map(str, digits)) or "0") * 10 ** (exponent + UNIT_EXPONENT)


def build_outcomes(tag: str, days: tuple[DayInput, ...]) -> dict[tuple[str, str, str], Any]:
    """Outcome rows keyed (date, clock, side), derived from the geometry ISD.

    Mix: SAFE, exact-equality SAFE, 1e-32 beyond the limit (UNSAFE), a large breach,
    an incomplete horizon (UNKNOWN), a breach with missing horizons (UNSAFE) and a
    wholly absent record (UNKNOWN).
    """
    outcomes: dict[tuple[str, str, str], Any] = {}
    for di, item in enumerate(days):
        for clock in CLOCKS:
            for side in SIDES:
                geometry = next((s for (c, sd, _m), s in item.states.items()
                                 if c == clock and sd == side and s.geometry_valid), None)
                if geometry is None:
                    continue
                isd_units = to_units(geometry.isd)
                r = hv(tag, "out", di, clock, side) % 100
                if r >= 95:
                    continue  # no outcome record at all -> UNKNOWN
                rows = {}
                for h in HORIZONS:
                    limit_units = isd_units * LIMIT_NUMERATOR[h] // 100
                    mae, status = limit_units // 2, "COMPLETE"
                    if 55 <= r < 63:
                        mae = limit_units
                    elif 63 <= r < 73 and h == 60:
                        mae = limit_units + TINY
                    elif 73 <= r < 80 and h == 15:
                        mae = limit_units * 2
                    elif 80 <= r < 90 and h == 120:
                        status = "PENDING"
                    elif 90 <= r < 95 and h == 15:
                        mae = limit_units * 2
                    elif 90 <= r < 95 and h in (30, 120):
                        status = "MISSING"
                    rows[h] = ({"status": status, "observedMae": str(Decimal(f"{mae}E-{UNIT_EXPONENT}"))}
                               if status == "COMPLETE" else {"status": status})
                outcomes[(item.day, clock, side)] = rows
    return outcomes


def registered_guard_statuses() -> dict[str, dict[str, str]]:
    cells = [f"{s}:H{h}" for s in SIDES for h in HORIZONS]
    return {"R0": {c: "ADEQUATE" for c in cells},
            "REF": {c: "UNRESOLVED" for c in cells},
            "REF-ALL": {c: "NOT_RECORDED" for c in cells}}


def export_inputs(days: tuple[DayInput, ...]) -> dict[str, Any]:
    """Outcome-free per-state flags for the independent verifier (support and hindsight)."""
    rows = []
    for item in days:
        for (clock, side, model), state in sorted(item.states.items()):
            rows.append([item.day, clock, side, model, int(bool(state.causal_available)),
                         int(bool(state.geometry_valid)),
                         str(state.isd) if state.isd is not None else None,
                         state.taxonomy_state or "AVAILABLE"])
    return {"schema": "IRACS-SEQDECISION-0.1-REPAIR-002B-VERIFIER-INPUTS-1",
            "columns": ["day", "clock", "side", "predictor", "causal_available",
                        "geometry_valid", "isd", "taxonomy"],
            "calendar": list(days[0].calendar), "rows": rows}


def export_outcomes(outcomes: dict[tuple[str, str, str], Any]) -> dict[str, Any]:
    return {"schema": "IRACS-SEQDECISION-0.1-REPAIR-002B-VERIFIER-OUTCOMES-1",
            "records": [{"day": d, "clock": c, "side": s,
                         "horizons": {str(h): dict(v) for h, v in rows.items()}}
                        for (d, c, s), rows in sorted(outcomes.items())]}
