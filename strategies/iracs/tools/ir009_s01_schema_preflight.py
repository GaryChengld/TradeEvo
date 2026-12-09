"""Authenticate and inspect only approved source-channel structure, without a research run."""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import json
import os
from pathlib import Path

from ir009_s01 import ROOT, authorize, authenticated_payload, checked_directory
from iracs.artifacts import canonical, sha
from iracs.data import clock, exact
from iracs.runtime import preflight
from iracs.storage_recovery import ORIGINAL_AUTH, RUN_ID, linux_root, private_directory

MISSING = "EXPECTED_MISSINGNESS"
MALFORMED = "MALFORMED_INPUT"
INTEGRITY = "INTEGRITY_ERROR"
DECISION = "REQUIRES_OWNER_DECISION"


def inspect_channels(payload):
    """Return field paths and counts only. Never retain market observations."""
    market = json.loads(payload, parse_float=Decimal)
    issues = Counter()

    def add(category, code, path):
        issues[category, code, path] += 1

    def container(parent, key, path, kind, *, optional=False):
        if key not in parent:
            add(MISSING if optional else DECISION,
                "MISSING_ARRAY" if kind is list else "MISSING_CONTAINER", path)
            return None
        value = parent[key]
        if type(value) is not kind:
            add(MALFORMED, "UNEXPECTED_FIELD_TYPE", path + ":" + type(value).__name__)
            return None
        if kind is list and not value:
            add(MISSING, "EMPTY_ARRAY", path)
        return value

    def inspect_rows(rows, path, timestamp, fields, *, optional_value=False):
        for row in rows:
            if type(row) is not dict:
                add(MALFORMED, "INVALID_ROW_STRUCTURE", path + "[]:" + type(row).__name__)
                continue
            label = path + "[]." + timestamp
            if timestamp not in row:
                add(MALFORMED, "MISSING_REQUIRED_ROW_FIELD", label)
            elif not isinstance(row[timestamp], str):
                add(MALFORMED, "UNEXPECTED_FIELD_TYPE", label + ":" + type(row[timestamp]).__name__)
            else:
                try:
                    clock(row[timestamp])
                except ValueError:
                    add(MALFORMED, "INVALID_CLOCK_STRUCTURE", label)
            for field in fields:
                value_path = path + "[]." + field
                if field not in row:
                    add(MISSING if optional_value else MALFORMED,
                        "MISSING_VIX_VALUE" if optional_value else "MISSING_REQUIRED_ROW_FIELD", value_path)
                elif row[field] is None and optional_value:
                    add(MISSING, "NULL_VIX_VALUE", value_path)
                elif type(row[field]) not in (str, int, Decimal):
                    add(MALFORMED, "UNEXPECTED_FIELD_TYPE", value_path + ":" + type(row[field]).__name__)
                elif exact(row[field]) is None:
                    add(MALFORMED, "INVALID_NUMERIC_STRUCTURE", value_path)

    market = container(market, "market_data", "market_data", dict)
    if market is not None:
        spx = container(market, "spx", "market_data.spx", dict)
        if spx is not None:
            bars_path = "market_data.spx.candles_5m"
            bars = container(spx, "candles_5m", bars_path, list)
            if bars is not None:
                inspect_rows(bars, bars_path, "t", ("o", "h", "l", "c"))
        vix_path = "market_data.other_indexes_history"
        vix = container(market, "other_indexes_history", vix_path, list, optional=True)
        if vix is not None:
            inspect_rows(vix, vix_path, "time", ("vix",), optional_value=True)
    return [{"class": outcome, "code": code, "field": path, "count": count}
            for (outcome, code, path), count in sorted(issues.items())]


def main():
    os.umask(0o077)
    preflight()
    root = linux_root()
    config_path = ROOT / "config/ir009-s01-support.json"
    args = argparse.Namespace(run_id=RUN_ID, config=config_path,
                              authorization=root / "authorization/ir009-s01-authorization.json",
                              authorization_sha256=ORIGINAL_AUTH)
    cfg, dates, entries, approval = authorize(args)
    source = checked_directory(cfg["source_root"], os.R_OK)
    audit = private_directory(private_directory(root / "recovery") / RUN_ID)
    report_path = audit / "decoder-schema-preflight.json"
    days = []
    with report_path.open("xb") as report:
        fd = os.open(source, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            for item in entries:
                row = {"date": item["date"], "filename": item["filename"], "sha256": item["sha256"]}
                try:
                    raw = authenticated_payload(fd, item, dates)
                except (OSError, ValueError, KeyError, TypeError) as error:
                    # Never decode a failed identity or an unauthenticated source.
                    row.update(authenticated=False, issues=[{"class": INTEGRITY, "code": type(error).__name__,
                                                             "field": "source_identity", "count": 1}])
                else:
                    row.update(authenticated=True, issues=inspect_channels(raw))
                days.append(row)
        finally:
            os.close(fd)
        group = defaultdict(list)
        counts = Counter()
        for row in days:
            for issue in row["issues"]:
                k = (issue["class"], issue["code"], issue["field"])
                group[k].append(row["date"])
                counts[k] += issue["count"]
        summary = [{"class": key[0], "code": key[1], "field": key[2], "dates": group[key],
                    "affected_dates": len(group[key]), "occurrences": counts[key]} for key in sorted(group)]
        payload = canonical({"schema": "IRACS-SOURCE-SCHEMA-PREFLIGHT-0.1", "run_id": RUN_ID,
                             "scientific_configuration_sha256": approval["configuration_sha256"],
                             "source_manifest_sha256": cfg["source_manifest_sha256"], "sessions": days,
                             "checked": len(days), "authenticated": sum(r["authenticated"] for r in days),
                             "summary": summary})
        report.write(payload)
        report.flush()
        os.fsync(report.fileno())
    print(canonical({"path": str(report_path), "sha256": sha(payload), "checked": len(days),
                     "authenticated": sum(r["authenticated"] for r in days), "summary": summary}).decode())


if __name__ == "__main__":
    main()
