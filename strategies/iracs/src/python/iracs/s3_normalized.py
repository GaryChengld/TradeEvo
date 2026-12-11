"""IR011-S3-B1 normalized risk adapter (inherits the IR006 normalized-risk contract, derived form).

Builds, per (day, clock, side, predictor), a causal risk record from sealed forecast identities, exact
geometry and released earlier-date path values obtained through the broker. The records are NEW DERIVED
records; they are not original sealed IR010 artifacts and are labelled so.
"""

from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
from typing import Any, Mapping

from .s3_broker import (DecisionContext, ForecastCapability, GeometryCapability, IntegrityError,
                        PathValueCapability, canonical)
from .s3_exact import (HORIZONS, INTEGRITY, LOCAL_ABSENCE, QUANTILE_LEVELS, VALID, ExactError, PathValue,
                       derive_counts, exact_decimal, exact_q, witness_check)
from .s3_reasons import ESTIMATED, map_source_status
from .seqdecision_policy import CLOCKS

SCHEMA = "IRACS-S3-NORMALIZED-RISK-DERIVED-0.1"
PREDICTION_SCHEMA = "IRACS-PREDICTION-0.1"
PREDICTION_ROW_FIELDS = frozenset({"schema", "day", "minute", "side", "inputDigest", "n", "selected",
                                   "quantiles", "model", "pool", "profile", "limit", "state", "reason",
                                   "comparable_dates"})
SOURCE_HORIZONS = frozenset({"15", "30", "60", "120", "UNTIL_1545"})
LEVEL_KEYS = frozenset({"50", "80", "90"})
MODEL_IDS = {"R0": "R0", "REF": "REF", "REF-ALL": "RALL"}
EXCLUDED_MODELS = frozenset({"R1", "R2"})
SIDES = ("PCS", "CCS")
GEOMETRY_FIELDS = ("day", "minute", "side", "state", "spot", "ISD")
HEX64 = frozenset("0123456789abcdef")
EXACT_Q_DECISION_USE = True  # Amendment 001 (SD-STA-1, SD-STA-7): exact rational Q is a decision input
PREDICTOR_MODEL = {"R0": "R0", "REF": "REF", "RALL": "REF-ALL"}  # S2 predictor id -> forecast model name
QUANTILE_CELL_FIELDS = frozenset({"rank", "bp", "joint", "path", "mae", "anchor", "state"})
SCHEMA_MODELS = ("R0", "REF", "REF-ALL")

class JoinError(IntegrityError):
    """Duplicate or missing join keys; the population is never shrunk silently."""


def record_identity(record: Mapping[str, Any]) -> str:
    return sha256(canonical({k: v for k, v in record.items() if k != "record_sha256"})).hexdigest()


def _digest(value: Any) -> str:
    if type(value) is not str or len(value) != 64 or not set(value) <= HEX64:
        raise IntegrityError("inputDigest must be lowercase SHA-256 hex")
    return value


def forecast_rows_by_key(rows: list[dict], day: str, binding: Mapping[str, str]) -> dict[tuple[str, str, str], dict]:
    """Validate and index forecast rows for the registered models. R1 and R2 rows are ignored unread."""
    out: dict[tuple[str, str, str], dict] = {}
    for row in rows:
        model = row.get("model")
        if model in EXCLUDED_MODELS:
            continue
        if model not in MODEL_IDS:
            raise IntegrityError(f"unregistered model in forecast rows: {model!r}")
        if set(row) != PREDICTION_ROW_FIELDS or row["schema"] != PREDICTION_SCHEMA:
            raise IntegrityError("forecast row does not match the sealed IRACS-PREDICTION-0.1 schema")
        if (row["pool"], row["profile"], row["limit"]) != (binding["pool"], binding["profile"], binding["limit"]):
            continue  # another registered setting of the same ledger; not an S3 input
        if row["day"] != day:
            raise IntegrityError("forecast row date differs from the decision date")
        if row["minute"] not in CLOCKS or row["side"] not in SIDES:
            raise IntegrityError("forecast row clock or side is not registered")
        quantiles = row["quantiles"]
        if type(quantiles) is not dict or set(quantiles) != SOURCE_HORIZONS or any(
                type(v) is not dict or set(v) != LEVEL_KEYS for v in quantiles.values()):
            raise IntegrityError("forecast quantile schema is not the five-horizon source schema")
        key = (row["minute"], row["side"], MODEL_IDS[model])
        if key in out:
            raise JoinError(f"duplicate forecast key {key}")
        out[key] = row
    expected = {(c, s, m) for c in CLOCKS for s in SIDES for m in MODEL_IDS.values()}
    if set(out) != expected:
        raise JoinError(f"forecast coverage differs from 24 clocks x 2 sides x 3 models for {day}")
    for clock in CLOCKS:  # selected identities are identical for PCS and CCS (IR006)
        for model in MODEL_IDS.values():
            if out[(clock, "PCS", model)]["selected"] != out[(clock, "CCS", model)]["selected"]:
                raise IntegrityError("selected path identities differ between PCS and CCS")
    return out


def support_digests(rows: list[dict], day: str) -> dict[str, dict[str, Any]]:
    """Per-clock current-input facts from the released support (feature) records. Typed and never inferred."""
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        if row.get("day") != day:
            continue
        minute = row.get("minute")
        if minute in out:
            raise JoinError(f"duplicate support key {(day, minute)}")
        if any(type(row.get(k)) is not bool for k in ("eligible", "source_present")):
            raise IntegrityError("support record eligibility flags must be booleans")
        anchor = row.get("anchor")
        if anchor is not None and type(anchor) is not str:
            raise IntegrityError("support record anchor must be exact decimal text or null")
        ready = row.get("ready")
        if type(ready) is not dict or not set(SCHEMA_MODELS) <= set(ready) or any(type(v) is not bool for v in ready.values()):
            raise IntegrityError("support record readiness map must give one boolean per registered model")
        out[minute] = {"inputDigest": _digest(row.get("inputDigest")), "eligible": row["eligible"],
                       "source_present": row["source_present"], "anchor_present": anchor is not None,
                       "ready": {m: ready[m] for m in SCHEMA_MODELS}}
    if set(out) != set(CLOCKS):
        raise JoinError(f"support coverage differs from 24 clocks for {day}")
    return out


def geometry_by_key(rows: list[dict], day: str) -> dict[tuple[str, str], dict]:
    out: dict[tuple[str, str], dict] = {}
    for row in rows:
        key = (row.get("minute"), row.get("side"))
        if row.get("day") != day:
            raise IntegrityError("geometry row date differs from the decision date")
        if key in out:
            raise JoinError(f"duplicate geometry key {key}")
        out[key] = {k: row.get(k) for k in GEOMETRY_FIELDS}  # projection: credit and other fields dropped
    if set(out) != {(c, s) for c in CLOCKS for s in SIDES}:
        raise JoinError(f"geometry coverage differs from 24 clocks x 2 sides for {day}")
    return out


def current_inputs_expected(support: Mapping[str, Any], model: str) -> tuple[bool, str | None]:
    """Current inputs available (F04) and the producer reason a record without them must carry."""
    if not support["eligible"]:
        return False, "EARLY_CLOSE"
    if not support["source_present"]:
        return False, "SOURCE_MISSING"
    if not support["anchor_present"]:
        return False, "NO_ANCHOR"
    if not support["ready"][model]:
        return False, "FEATURE_UNAVAILABLE"
    return True, None


def derive_record(*, ctx: DecisionContext, clock: str, side: str, predictor: str, row: Mapping[str, Any],
                  geometry: Mapping[str, Any], support_today: Mapping[str, Any],
                  support_cache: Mapping[str, Mapping[str, Any]], forecast_cap: ForecastCapability,
                  value_cap: PathValueCapability, binding: Mapping[str, str],
                  quantile_capable: bool) -> dict[str, Any]:
    """Derive one normalized causal record. Raises rather than shrinking n or substituting paths."""
    model = PREDICTOR_MODEL[predictor]
    status, reason, expects_inputs = map_source_status(row["state"], row["reason"], len(row["selected"]))
    inputs_available, required_reason = current_inputs_expected(support_today, model)
    if inputs_available != expects_inputs or (required_reason is not None and reason_of(row) != required_reason):
        raise IntegrityError("the forecast reason differs from the current support record; reason alone is not trusted")
    if _digest(row["inputDigest"]) != support_today["inputDigest"]:  # F02
        raise IntegrityError("forecast inputDigest differs from its support-record digest")
    geometry_valid = geometry["state"] == "VALID"
    spot = isd = None
    if geometry_valid:
        try:
            spot, isd = exact_decimal(geometry["spot"], "spot"), exact_decimal(geometry["ISD"], "ISD")
        except ExactError as exc:
            raise IntegrityError(str(exc)) from exc
        if spot <= 0 or isd <= 0:
            raise IntegrityError("VALID geometry requires positive spot and ISD")
    session_valid = bool(support_today["eligible"] and support_today["source_present"]) and \
        status != "DATA_MISSING_OR_CLOSED"
    valid_estimate = status == ESTIMATED
    record: dict[str, Any] = {
        "schema": SCHEMA, "provenance": "DERIVED_S3B1_NOT_A_SEALED_IR010_ARTIFACT",
        "day": ctx.day, "clock": clock, "side": side, "predictor": predictor,
        "normalizedEstimateStatus": status, "reasonCode": reason, "sourceState": row["state"],
        "sourceReason": row["reason"], "sessionValid": session_valid, "geometryState": geometry["state"],
        # F04: four separate facts. The registered supported-population flag is the valid estimate with its inputs.
        "currentInputsAvailable": bool(inputs_available and session_valid), "validEstimateAvailable": valid_estimate,
        "geometryAvailable": geometry_valid, "causalAvailable": bool(valid_estimate and inputs_available and session_valid),
        "forecastInputDigest": row["inputDigest"], "n": None, "J": None,
        "marginalPassingCounts": {}, "selectedPathIdentities": [],
        "quantileWitness": {}, "exactQ": {}, "quantileAvailability": "NOT_APPLICABLE",
        "exactQDecisionUse": EXACT_Q_DECISION_USE, "sourcePathFiles": [], "sourceSelectedIdentities": [],
    }
    if not valid_estimate:
        record["record_sha256"] = record_identity(record)
        return record
    token = forecast_cap.issue_selection_token(ctx, model, binding["pool"], binding["profile"], binding["limit"],
                                               clock, side)  # F01: authority is the authenticated sealed record
    sealed = forecast_cap.sealed_selection(ctx, token)
    record["sourceSelectedIdentities"] = forecast_cap.source_identities(ctx, token)  # original sealed triples, kept distinct
    if tuple(tuple(item) for item in row["selected"]) != sealed or \
            sha256(canonical(dict(row))).hexdigest() != token.forecast_row_sha256:
        raise IntegrityError("the supplied forecast record differs from the authenticated sealed record")
    selected = list(sealed)
    n = row["n"]
    if type(n) is not int or n != len(selected):
        raise IntegrityError("n differs from the sealed selected-path count")
    seen = set()
    for (e, minute, digest) in selected:
        if e >= ctx.day:
            raise IntegrityError("selected path is not strictly earlier than the decision date")
        if (e, minute) in seen:
            raise IntegrityError("duplicate selected path identity")
        seen.add((e, minute))
        _digest(digest)
        theirs = support_cache.get(e, {}).get(minute)
        if theirs is None or theirs["inputDigest"] != digest:
            raise IntegrityError("selected path inputDigest differs from the released support record")
    record["n"] = n
    record["selectedPathIdentities"] = [{"date": e, "clock": m, "inputDigest": d} for e, m, d in selected]
    if not geometry_valid:
        record["quantileAvailability"] = "LOCAL_ABSENCE_GEOMETRY_NOT_VALID" if quantile_capable else "STRUCTURAL_ABSENCE"
        record["record_sha256"] = record_identity(record)
        return record
    paths = value_cap.read_selected_paths(ctx, token, side)
    _n, marginal, joint = derive_counts(paths, spot, isd, n)
    record["J"], record["marginalPassingCounts"] = joint, {str(h): marginal[h] for h in HORIZONS}
    record["sourcePathFiles"] = sorted({p.day for p in paths})
    if not quantile_capable:
        record["quantileAvailability"] = "STRUCTURAL_ABSENCE"
        record["record_sha256"] = record_identity(record)
        return record
    by_path = {(p.day, p.minute): p for p in paths}
    absent = []
    for h in HORIZONS:
        level = QUANTILE_LEVELS[h]
        stored = row["quantiles"][str(h)][str(level)]
        if type(stored) is not dict or set(stored) != QUANTILE_CELL_FIELDS:
            raise IntegrityError("stored quantile cell does not carry the exact witness fields")
        entries = [((e, m, d), exact_q(by_path[(e, m)].mae[h], by_path[(e, m)].anchor)) for (e, m, d) in selected]
        result = witness_check(level, entries, stored)
        if result["status"] in ("CONSISTENT", "ORDER_MISMATCH"):
            witness = by_path[(stored["path"][0], stored["path"][1])]
            try:
                same = (exact_decimal(stored["mae"], "witness mae") == witness.mae[h] and
                        exact_decimal(stored["anchor"], "witness anchor") == witness.anchor)
            except ExactError as exc:
                raise IntegrityError(str(exc)) from exc
            if not same:
                result = {**result, "status": "WITNESS_VALUE_MISMATCH", "class": INTEGRITY}
            elif stored["joint"] != witness.joint:
                result = {**result, "status": "JOINT_MISMATCH", "class": INTEGRITY}
        if result["class"] == INTEGRITY:
            raise IntegrityError(f"quantile witness integrity violation at h={h}: {result['status']}")
        record["quantileWitness"][str(h)] = {"level": level, **result}
        if result["class"] == VALID:
            record["exactQ"][str(h)] = result["exact_value"]
        else:
            absent.append(h)
    record["quantileAvailability"] = "COMPLETE" if not absent else "LOCAL_ABSENCE"
    record["quantileLocalAbsentHorizons"] = absent
    record["record_sha256"] = record_identity(record)
    return record


def reason_of(row: Mapping[str, Any]) -> str | None:
    return row["reason"]
