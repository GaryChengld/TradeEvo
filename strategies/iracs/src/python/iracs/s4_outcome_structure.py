"""IR011-S4 G1 structural inspection of the registered outcome (value-ledger) artifacts.

Authority: structure only. The inspector reads each per-date value records file and emits ONLY structural facts: counts, booleans, field
and vocabulary NAMES, and the presence pattern of the outcome fields. It never emits, compares or returns an outcome value: no observedMae,
mae, bp, timeToMae or anchor value, no per-state count, no SAFE, UNSAFE or UNKNOWN, no relation between a value and a limit or an
entry geometry. It does not import the evaluator (``seqdecision_evaluation``), the outcome classifier or the scoring runner, and it has no
output channel other than ``inspect_outcome_structure``'s whitelisted report, which is checked by ``assert_structural_only`` before it
leaves the module.

Join coverage is existence only: whether the (day, clock, side) key of an entered decision has a row in the value ledger.
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from typing import Any

SCHEMA = "IRACS-IR011-S4-G1-OUTCOME-STRUCTURAL-INSPECTION-0.1"
PRODUCER_SCHEMA = "IRACS-RISK-VALUES-0.1"  # risk_values.VALUES: the producer's row schema name (RUN-001 observed it)
CLOCK_MINUTES = tuple(range(600, 720, 5))
SIDES = ("CCS", "PCS")  # producer order of risk_values.SIDES; the registered side SET is {PCS, CCS}
EXPECTED_ROW_FIELDS = frozenset({"schema", "day", "minute", "side", "joint", "contract", "source", "anchor", "anchor_status", "horizons"})
EXPECTED_CELL_FIELDS = frozenset({"state", "end", "missing", "expected", "valid", "observedMae", "mae", "bp", "timeToMae"})
PRODUCER_HORIZON_KEYS = frozenset({"H15", "H30", "H60", "H120", "UNTIL_1545"})  # observed in RUN-001; classify_outcome resolves H{h} itself
OUTCOME_VALUE_FIELDS = ("observedMae", "mae", "bp", "timeToMae")
_DECIMAL = re.compile(r"^(0|[1-9][0-9]*)(\.[0-9]+)?$")  # exact nonnegative decimal text; syntax only
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_NAME = re.compile(r"^[A-Za-z0-9_.:\-]{1,48}$")
_NUMBER_LIKE = re.compile(r"^-?[0-9]+(\.[0-9]+)?$")

PERMITTED_OUTPUT_FACTS = (
    "file identity (sha256, length) as already bound by the manifest", "row and key counts and key-grid equality", "field and vocabulary names",
    "types and decimal-text syntax class of outcome fields (never the value)", "presence-pattern consistency between a cell state and its outcome fields",
    "existence of the (day, clock, side) key of each entered decision", "contract, schema and joint-identity equality booleans")
PROHIBITED_OUTPUT = (
    "any observedMae, mae, bp or timeToMae value", "any anchor value", "any per-state or per-date count of COMPLETE, PARTIAL or other states",
    "any comparison of a value with a risk limit, an ISD or another value (including monotonicity)", "SAFE, UNSAFE or UNKNOWN classification",
    "SEY, UEY, any yield, interval, bootstrap or verdict", "any value attributed to a variant, comparison or entered decision")


class StructuralLeak(AssertionError):
    """The report would carry something other than a structural fact."""


def _canon(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def _is_decimal_text(value: Any) -> bool:
    return type(value) is str and bool(_DECIMAL.fullmatch(value))


def _kind(value: Any) -> str:
    """Type class of an outcome field. Never the content."""
    if value is None:
        return "null"
    if type(value) is str:
        return "decimal_text" if _is_decimal_text(value) else "other_text"
    if type(value) is bool:
        return "bool"
    if type(value) is int:
        return "int"
    if type(value) is float:
        return "float"
    return type(value).__name__


def entered_keys(decision_records: Iterable[Mapping[str, Any]]) -> frozenset[tuple[str, str, str]]:
    return frozenset((r["day"], r["clock"], r["side"]) for r in decision_records if r.get("action") == "ENTER")


def inspect_day(day: str, raw: bytes, entered: frozenset[tuple[str, str, str]], support_contract: str) -> dict[str, Any]:
    """Structural facts of one value records file. ``entered`` holds this date's entered (clock, side) keys; support_contract is a name."""
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    expected_grid = [(m, s) for m in CLOCK_MINUTES for s in SIDES]
    grid = [(r.get("minute"), r.get("side")) for r in rows]
    row_fields = {frozenset(r) for r in rows}
    cell_fields: set[frozenset] = set()
    horizon_keys: set[tuple] = set()
    states: set[str] = set()
    kinds = {name: set() for name in OUTCOME_VALUE_FIELDS}
    consistent = {"mae_present_iff_complete": True, "observed_present_iff_complete_or_partial": True, "bp_present_iff_complete": True,
                  "outcome_text_is_exact_decimal_syntax": True, "no_binary_float_in_any_outcome_field": True}
    joint_pairs = anchor_pairs = source_pairs = True
    for index, row in enumerate(rows):
        horizons = row.get("horizons")
        if type(horizons) is not dict:
            horizon_keys.add(("NOT_AN_OBJECT",))
            continue
        horizon_keys.add(tuple(sorted(str(k) for k in horizons)))
        for cell in horizons.values():
            if type(cell) is not dict:
                continue
            cell_fields.add(frozenset(cell))
            state = cell.get("state")
            if type(state) is str and _NAME.fullmatch(state):
                states.add(state)
            for name in OUTCOME_VALUE_FIELDS:
                kinds[name].add(_kind(cell.get(name)))
            present = {name: cell.get(name) is not None for name in OUTCOME_VALUE_FIELDS}
            complete, partial = state == "COMPLETE", state == "PARTIAL"
            consistent["mae_present_iff_complete"] &= present["mae"] == complete
            consistent["observed_present_iff_complete_or_partial"] &= present["observedMae"] == (complete or partial)
            consistent["bp_present_iff_complete"] &= present["bp"] == complete
            consistent["outcome_text_is_exact_decimal_syntax"] &= all(
                cell.get(n) is None or _is_decimal_text(cell.get(n)) for n in ("observedMae", "mae"))
            consistent["no_binary_float_in_any_outcome_field"] &= not any(type(cell.get(n)) is float for n in OUTCOME_VALUE_FIELDS)
        if index % 2 == 1:
            pcs = rows[index - 1]
            joint_pairs &= pcs.get("joint") == row.get("joint") and type(row.get("joint")) is str and bool(_HEX64.fullmatch(row["joint"]))
            anchor_pairs &= pcs.get("anchor") == row.get("anchor")
            source_pairs &= pcs.get("source") == row.get("source")
    day_keys = {(f"{m // 60:02d}:{m % 60:02d}", s) for (m, s) in grid if type(m) is int}
    wanted = {(c, s) for (d, c, s) in entered if d == day}
    return {
        "day": day, "rows": len(rows), "key_grid_equals_24_clocks_x_2_sides": grid == expected_grid,
        "all_rows_have_the_expected_field_set": row_fields == {EXPECTED_ROW_FIELDS},
        "row_field_names": sorted(set().union(*row_fields)) if row_fields else [],
        "row_schema_names": sorted({r.get("schema") for r in rows if type(r.get("schema")) is str and _NAME.fullmatch(r["schema"])}),
        "day_field_equals_file_day": all(r.get("day") == day for r in rows),
        "contract_equals_support_contract": all(r.get("contract") == support_contract for r in rows),
        "minutes_are_integers": all(type(r.get("minute")) is int for r in rows),
        "sides_are_registered": all(r.get("side") in SIDES for r in rows),
        "key_set_equals_24_clocks_x_2_sides": sorted(grid, key=str) == sorted(expected_grid, key=str),
        "row_schema_is_the_producer_schema": all(r.get("schema") == PRODUCER_SCHEMA for r in rows),
        "horizon_keys_are_the_producer_set": bool(rows) and all(type(r.get("horizons")) is dict and set(r["horizons"]) == PRODUCER_HORIZON_KEYS for r in rows),
        "cells_use_state_not_status": bool(cell_fields) and all("state" in f and "status" not in f for f in cell_fields),
        "joint_is_sha256_and_equal_across_the_two_sides": bool(joint_pairs),
        "anchor_and_source_equal_across_the_two_sides": bool(anchor_pairs and source_pairs),
        "horizon_key_sets": sorted("|".join(k) for k in horizon_keys),
        "all_cells_have_the_expected_field_set": cell_fields == {EXPECTED_CELL_FIELDS},
        "cell_field_names": sorted(set().union(*cell_fields)) if cell_fields else [],
        "state_vocabulary": sorted(states),
        "outcome_field_type_classes": {name: sorted(values) for name, values in kinds.items()},
        "outcome_field_presence_and_syntax": {k: bool(v) for k, v in consistent.items()},
        "entered_keys_for_day": len(wanted), "entered_keys_with_a_ledger_row": len(wanted & day_keys),
    }


def inspect_outcome_structure(files: Mapping[str, bytes], calendar: Iterable[str], entered: frozenset[tuple[str, str, str]],
                              support_contract: str) -> dict[str, Any]:
    """files: day -> raw bytes of that date's value records. Returns the whitelisted structural report."""
    calendar = tuple(calendar)
    days = [inspect_day(day, files[day], entered, support_contract) for day in calendar if day in files]
    findings: list[str] = []
    if len(days) != len(calendar):
        findings.append("a registered date has no value records file")
    flags = ("key_grid_equals_24_clocks_x_2_sides", "all_rows_have_the_expected_field_set", "day_field_equals_file_day",
             "contract_equals_support_contract", "minutes_are_integers", "sides_are_registered", "joint_is_sha256_and_equal_across_the_two_sides",
             "anchor_and_source_equal_across_the_two_sides", "all_cells_have_the_expected_field_set",
             "key_set_equals_24_clocks_x_2_sides", "row_schema_is_the_producer_schema", "horizon_keys_are_the_producer_set", "cells_use_state_not_status")
    for flag in flags:
        bad = [d["day"] for d in days if not d[flag]]
        if bad:
            findings.append(f"{flag}: false on {len(bad)} date(s)")
    for flag in days[0]["outcome_field_presence_and_syntax"] if days else ():
        bad = [d["day"] for d in days if not d["outcome_field_presence_and_syntax"][flag]]
        if bad:
            findings.append(f"{flag}: false on {len(bad)} date(s)")
    total_entered = sum(d["entered_keys_for_day"] for d in days)
    covered = sum(d["entered_keys_with_a_ledger_row"] for d in days)
    if covered != total_entered:
        findings.append("an entered decision key has no value-ledger row")
    report = {
        "schema": SCHEMA, "scope": "STRUCTURE_ONLY",
        "dates_inspected": len(days), "dates_expected": len(calendar), "rows_total": sum(d["rows"] for d in days),
        "row_schema_names": sorted({n for d in days for n in d["row_schema_names"]}),
        "row_field_names": sorted({n for d in days for n in d["row_field_names"]}),
        "cell_field_names": sorted({n for d in days for n in d["cell_field_names"]}),
        "horizon_key_sets": sorted({k for d in days for k in d["horizon_key_sets"]}),
        "state_vocabulary": sorted({n for d in days for n in d["state_vocabulary"]}),
        "outcome_field_type_classes": {name: sorted({k for d in days for k in d["outcome_field_type_classes"][name]}) for name in OUTCOME_VALUE_FIELDS},
        "checks": {flag: all(d[flag] for d in days) and len(days) == len(calendar) for flag in flags},
        "outcome_field_presence_and_syntax": {flag: all(d["outcome_field_presence_and_syntax"][flag] for d in days) for flag in (
            days[0]["outcome_field_presence_and_syntax"] if days else {})},
        "entered_keys_total": total_entered, "entered_keys_with_a_ledger_row": covered,
        "entered_key_join_coverage_complete": covered == total_entered,
        "per_date": [{k: d[k] for k in ("day", "rows", "key_grid_equals_24_clocks_x_2_sides", "entered_keys_for_day", "entered_keys_with_a_ledger_row")} for d in days],
        "findings": findings, "outcome_values_emitted": False, "evaluator_or_classifier_invoked": False}
    assert_structural_only(report)
    return report


_KEY = re.compile(r"^[A-Za-z0-9_.:|<>=,() \-]{1,160}$")


def assert_structural_only(report: Any, path: str = "report") -> None:
    """Every leaf must be a bool, an int, None, or a short name that is not number-like. Anything else is a leak."""
    if isinstance(report, Mapping):
        for key, value in report.items():
            if type(key) is not str or not _KEY.fullmatch(key):
                raise StructuralLeak(f"{path}: unexpected key {key!r}")
            assert_structural_only(value, f"{path}.{key}")
    elif isinstance(report, (list, tuple)):
        for index, value in enumerate(report):
            assert_structural_only(value, f"{path}[{index}]")
    elif report is None or type(report) in (bool, int):
        return
    elif type(report) is str:
        if _NUMBER_LIKE.fullmatch(report) or len(report) > 160:
            raise StructuralLeak(f"{path}: text looks like a value")
    else:
        raise StructuralLeak(f"{path}: {type(report).__name__} is not a structural fact")
