"""IR011-S3-C minimum mechanical adapters from the real sealed record format to the S3 internal form.

Mechanical only. No value is estimated, substituted, rounded or reinterpreted:

* integer minutes (600..715 in steps of five) become the registered clock text ``HH:MM``;
* the horizon keys ``H15``, ``H30``, ``H60``, ``H120`` become ``15``, ``30``, ``60``, ``120``; ``UNTIL_1545`` is kept;
* a real selected-path identity is the triple ``[historical_date, integer_minute, side]``. The third field is a
  direction label and is never read as an inputDigest. The neighbour's inputDigest is obtained from the authenticated
  support record of that historical date and clock. The original triple is preserved next to the normalized one;
* the registered limit text ``1.0`` and the model name ``REF-ALL`` are kept as sealed (the S3 predictor id RALL maps
  to ``REF-ALL`` in ``s3_normalized``).
"""

from __future__ import annotations

from typing import Any, Callable, Mapping

REAL_REPRESENTATION = "REAL_INTEGER_MINUTE_V1"
CLOCK_MINUTES = tuple(range(600, 720, 5))
SIDES = ("PCS", "CCS")
HORIZON_RENAME = {"H15": "15", "H30": "30", "H60": "60", "H120": "120", "UNTIL_1545": "UNTIL_1545"}
REAL_GATE_KEYS = {15: "H15", 30: "H30", 60: "H60", 120: "H120"}


class AdapterError(ValueError):
    """The real record does not have the inspected sealed format. Fail closed."""


def clock_text(minute: Any) -> str:
    if type(minute) is not int or minute not in CLOCK_MINUTES:
        raise AdapterError(f"minute {minute!r} is not one of the 24 registered integer clocks")
    return f"{minute // 60:02d}:{minute % 60:02d}"


def clock_minute(text: str) -> int:
    hours, minutes = text.split(":")
    value = int(hours) * 60 + int(minutes)
    if clock_text(value) != text:
        raise AdapterError(f"clock {text!r} is not a registered clock")
    return value


def source_identity(item: Any) -> tuple[str, int, str]:
    """Validate one real selected-path triple [date, integer minute, side]; the original is returned unchanged."""
    if not isinstance(item, (list, tuple)) or len(item) != 3:
        raise AdapterError("selected-path identity is not a three-element triple")
    day, minute, third = item
    if type(day) is not str or len(day) != 10 or type(minute) is not int or isinstance(minute, bool):
        raise AdapterError("selected-path identity must be [historical_date, integer_minute, side]")
    clock_text(minute)
    if third not in SIDES:
        raise AdapterError("the third field of a selected-path identity is not a side label; it is never read as an inputDigest")
    return day, minute, third


def adapt_forecast(row: Mapping[str, Any], digest_of: Callable[[str, int], str]) -> tuple[dict[str, Any], list[list[Any]]]:
    """Return (internal row, original selected identities). ``digest_of`` reads authenticated support records."""
    out = dict(row)
    out["minute"] = clock_text(row["minute"])
    original = [list(item) for item in row["selected"]]
    out["selected"] = [(d, clock_text(m), digest_of(d, m)) for d, m, _t in (source_identity(i) for i in original)]
    quantiles = row["quantiles"]
    if type(quantiles) is not dict or set(quantiles) != set(HORIZON_RENAME):
        raise AdapterError("forecast quantile horizons are not the sealed five-horizon set")
    adapted: dict[str, Any] = {}
    for key, levels in quantiles.items():
        cells = {}
        for level, cell in levels.items():
            cell = dict(cell)
            if cell.get("path") is not None:
                d, m, _t = source_identity(cell["path"])
                cell["path"] = [d, clock_text(m), digest_of(d, m)]
            cells[level] = cell
        adapted[HORIZON_RENAME[key]] = cells
    out["quantiles"] = adapted
    return out, original


def adapt_support(row: Mapping[str, Any]) -> dict[str, Any]:
    out = dict(row)
    out["minute"] = clock_text(row["minute"])
    return out


def adapt_geometry(row: Mapping[str, Any]) -> dict[str, Any]:
    out = dict(row)
    out["minute"] = clock_text(row["minute"])
    return out
