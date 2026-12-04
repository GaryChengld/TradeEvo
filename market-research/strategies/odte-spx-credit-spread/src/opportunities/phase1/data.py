"""Read the approved archive and align bar completion with indicator capture."""

from collections import Counter
from datetime import date, datetime, timedelta
from hashlib import sha256
from math import isfinite
from pathlib import Path
import json
import re

BAR = 300
SEALED_AFTER = date(2026, 11, 24)
ARCHIVE_NAME = re.compile(r"\d{4}-\d{2}-\d{2}\.json\Z")


def clock(value):
    hour, minute = map(int, value.split(":"))
    if not 0 <= hour < 24 or not 0 <= minute < 60:
        raise ValueError(f"invalid session clock {value!r}")
    return hour * 3600 + minute * 60


def label(seconds):
    hour, remainder = divmod(seconds, 3600)
    minute, second = divmod(remainder, 60)
    return f"{hour:02}:{minute:02}" + (f":{second:02}" if second else "")


def number(value):
    if isinstance(value, (float, int)) and not isinstance(value, bool) and isfinite(value):
        return value
    return None


def items(value):
    return value if isinstance(value, list) else []


def obj(value):
    return value if isinstance(value, dict) else {}


def indexed(records, time_key):
    records_by_time = {}
    duplicates = set()
    invalid = 0
    for row in records:
        try:
            stamp = clock(row[time_key])
        except (TypeError, KeyError, ValueError, AttributeError):
            invalid += 1
            continue
        if stamp in records_by_time:
            duplicates.add(stamp)
        records_by_time[stamp] = row
    # Identical duplicates are treated as ambiguous too.
    for stamp in duplicates:
        del records_by_time[stamp]
    return records_by_time, duplicates, invalid


def validate_vix(snapshots, limits, max_step):
    accepted = {}
    rejected = {}
    last = pending = None
    for stamp, row in sorted(snapshots.items()):
        value = number(row.get("vix"))
        if value is None:
            rejected[stamp] = "missing_or_non_numeric"
        elif not limits[0] <= value <= limits[1]:
            rejected[stamp] = "out_of_range"
        elif last is None or abs(value / last - 1) <= max_step:
            accepted[stamp] = last = value
            pending = None
        elif pending is not None and abs(value / pending - 1) <= max_step:
            accepted[stamp] = last = value
            pending = None
        else:
            rejected[stamp] = "unconfirmed_step_change"
            pending = value
    return accepted, rejected


def session_paths(raw, start=None, end=None):
    paths = {}
    sealed = []
    for path in sorted(raw.iterdir()):
        if not ARCHIVE_NAME.fullmatch(path.name):
            continue
        try:
            day = date.fromisoformat(path.stem)
        except ValueError:
            continue
        if day > SEALED_AFTER:
            sealed.append(day.isoformat())
        elif (start is None or day >= start) and (end is None or day <= end):
            paths[day.isoformat()] = path
    return paths, sealed


def session_bytes(raw, path):
    if not ARCHIVE_NAME.fullmatch(path.name) or date.fromisoformat(path.stem) > SEALED_AFTER:
        raise ValueError("date is outside the approved archive scope")
    if path.parent != raw or path.is_symlink() or path.resolve() != path or not path.is_file():
        raise ValueError("archive path must be a regular file directly inside the approved raw root")
    return path.read_bytes()


def calendar_gaps(paths, start, end, holidays):
    result = []
    day = start
    while day <= end:
        name = day.isoformat()
        if day.weekday() < 5 and name not in holidays and name not in paths:
            result.append(name)
        day += timedelta(days=1)
    return result


def market_session(blob, day, config):
    payload = json.loads(blob)
    root = obj(payload)
    timestamp = root.get("timestamp")
    if not isinstance(timestamp, str) or not timestamp.startswith(day + " "):
        raise ValueError("archive date does not match metadata")
    market = obj(root.get("market_data"))
    bars = items(obj(market.get("spx")).get("candles_5m"))
    snapshots = items(market.get("other_indexes_history"))
    candles, duplicates, bad_labels = indexed(bars, "t")
    indicators, duplicate_indicators, bad_indicator_labels = indexed(snapshots, "time")
    valid_vix, vix_rejections = validate_vix(indicators, config["vix_range"], config["vix_max_step_change"])

    opened = clock(config["session_open"])
    close = clock(config["early_closes"].get(day, config["session_close"]))
    opening_end = opened + config["opening_range_minutes"] * 60
    delay = config["indicator_capture_delay_seconds"]
    regular = {}
    invalid_candles = []
    for start in range(opened, close, BAR):
        row = candles.get(start)
        if row is None:
            continue
        o, h, l, c = (number(row.get(key)) for key in "ohlc")
        if None in (o, h, l, c) or not 0 < l <= min(o, c) <= max(o, c) <= h:
            invalid_candles.append(label(start))
            continue
        regular[start + BAR] = {"open": o, "high": h, "low": l, "spx": c,
                                "vwap": number(row.get("vwap")), "spy_volume": number(row.get("v")),
                                "bar_label": label(start)}

    opening_slots = list(range(opened + BAR, opening_end + 1, BAR))
    range_points = [regular[stamp] for stamp in opening_slots if stamp in regular]
    observed_opening_range = None
    if range_points:
        observed_opening_range = {"high": max(row["high"] for row in range_points),
                                  "low": min(row["low"] for row in range_points),
                                  "available_at_et": label(opening_end),
                                  "observed_candles": len(range_points),
                                  "expected_candles": len(opening_slots)}
    opening_range = observed_opening_range if len(range_points) == len(opening_slots) else None
    summary = obj(root.get("market_summary"))
    gamma = obj(summary.get("gex_data"))
    gamma_stamp = summary.get("timestamp")
    gamma_time = None
    try:
        dt = datetime.fromisoformat(gamma_stamp)
        utc_offset = dt.utcoffset()
        # The archive's summary timestamps already carry the exchange offset.
        if dt.date().isoformat() == day and utc_offset in (timedelta(hours=-4), timedelta(hours=-5)):
            gamma_time = dt.hour * 3600 + dt.minute * 60 + dt.second
    except (TypeError, ValueError):
        pass

    observations = {}
    for stamp in range(opened + BAR, close + 1, BAR):
        candle = regular.get(stamp)
        snapshot = indicators.get(stamp, {})
        at = stamp if stamp == close else stamp + delay
        snapshot_seen = bool(snapshot) and stamp + delay <= at
        spot = None if candle is None else candle["spx"]
        past = regular.get(stamp - 3 * BAR)
        observations[stamp] = {
            "at": at, "at_et": label(at), "candle": candle,
            "vix": valid_vix.get(stamp) if snapshot_seen else None,
            "vix_raw": number(snapshot.get("vix")) if snapshot_seen else None,
            "vix_status": ("accepted" if stamp in valid_vix else vix_rejections.get(stamp, "missing"))
            if snapshot_seen else ("duplicate" if stamp in duplicate_indicators else "missing_or_after_mark"),
            "indicator_label_et": label(stamp) if snapshot_seen else None,
            "indicator_available_et": label(stamp + delay) if snapshot_seen else None,
            "add": number(snapshot.get("add")) if snapshot_seen else None,
            "tick": number(snapshot.get("tick")) if snapshot_seen else None,
            "spx_move_15m_points": spot - past["spx"] if spot is not None and past else None,
            "opening_range": opening_range if stamp >= opening_end else None,
            "opening_range_observed": observed_opening_range if stamp >= opening_end else None,
            "gamma_summary_timestamp_eligible": bool(gamma and gamma_time is not None and gamma_time <= at),
        }

    missing_candles = [label(stamp - BAR) for stamp in observations if stamp not in regular]
    inventory = {
        "date": day, "archive_sha256": sha256(blob).hexdigest(), "archive_bytes": len(blob),
        "session_close_et": label(close), "shortened": close < clock(config["session_close"]),
        "candle_fields": dict(Counter(key for row in bars if isinstance(row, dict) for key in row)),
        "expected_candles": len(observations), "valid_candles": len(regular),
        "first_candle_label_et": label(min(regular) - BAR) if regular else None,
        "first_candle_completion_et": label(min(regular)) if regular else None,
        "last_candle_completion_et": label(max(regular)) if regular else None,
        "missing_candle_labels": missing_candles, "invalid_candle_values": invalid_candles,
        "duplicate_candle_labels": [label(t) for t in sorted(duplicates)],
        "invalid_candle_labels": bad_labels, "off_grid_candle_labels": [
            label(t) for t in sorted(candles) if not (opened <= t < close and (t - opened) % BAR == 0) and t != close],
        "separate_close_print": close in candles,
        "indicator_snapshots": len(snapshots), "duplicate_indicator_labels": [
            label(t) for t in sorted(duplicate_indicators)], "invalid_indicator_labels": bad_indicator_labels,
        "vix_unavailable_marks": [label(t) for t, o in observations.items() if t < close and o["vix"] is None],
        "vix_rejection_reasons": dict(Counter(vix_rejections.values())),
        "field_coverage": {
            "vwap": sum(row["vwap"] is not None for row in regular.values()),
            "spy_volume": sum(row["spy_volume"] is not None for row in regular.values()),
            **{key: sum(row[key] is not None for row in observations.values()) for key in ("vix", "add", "tick")},
        },
        "gamma_snapshot_present": bool(gamma), "gamma_timestamp": gamma_stamp,
        "complete_opening_range": opening_range is not None,
    }
    return observations, inventory, {"timestamp": gamma_stamp, "fields": gamma} if gamma else None
