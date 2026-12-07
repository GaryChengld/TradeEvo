"""Legacy numeric records for the verified MR036 archive publication contract."""
from collections import defaultdict
from functools import lru_cache
import json

from jsonschema import Draft202012Validator, FormatChecker

from historical_archive_inputs import REPO, REL
from phase1.data import BAR
from realistic_exit.policy import adjust_debit
from valuation_archive_source import IDENTITY, SIGNED, key, number, position_definition
from valuation_archive_prototype import indexed, schedule, validate_clock_fields, verify_refs
from valuation_archive_schema import HASH, REASONS, add, derived
from valuation_archive_writer import PublicationContract

VERSION = "1.2.0"
LEGACY = ("DIRECT_ARCHIVED", "DERIVED_ORIGINAL_ADJUSTMENT", "LEGACY_PROVENANCE_UNAVAILABLE",
          "SOURCE_UNSUPPORTED", "UNKNOWN")
REQUIRED = {"SPX_ABSENT", "VIX_ABSENT", "PREVIOUS_PRICING_CLOCK_UNAVAILABLE", "UNKNOWN"}
SCENARIOS = ("baseline", "conservative")
SCHEMAS = ("PositionDefinition", "PositionValuationRecord", "ArchiveCompletenessManifest")


def schema(name):
    obj = derived(name)
    obj["title"] = name + " " + VERSION + " legacy spread archive"
    obj["properties"]["schemaVersion"]["const"] = VERSION
    if name == "PositionDefinition":
        add(obj, {"legacySource": {"type": "object", "required": ["study", "recordId", "rawArtifactSha256"],
                                   "additionalProperties": False, "properties": {
                                       "study": {"enum": ["MR019", "MR019-S01"]},
                                       "recordId": {"type": "string"}, "rawArtifactSha256": HASH}}})
    if name == "PositionValuationRecord":
        props = obj["properties"]
        decimal = props["rawSpreadDebit"]
        interval = props["intervalValuationSupport"]
        for field in ("rawShortOptionValue", "rawLongOptionValue"):
            props[field] = {"type": "null"}
        for field in ("rawDebitAtHigh", "rawDebitAtLow"):
            interval["properties"][field] = {"type": "null"}
        interval["properties"]["scenarioBounds"]["maxItems"] = 0
        props["pricingRequests"]["maxProperties"] = 0
        numeric = {"enum": list(LEGACY)}
        add(obj, {"legacyProvenance": {"type": "object", "properties": {
            f: numeric for f in ("close", "adjustedClose", "interval", "adjustedInterval", "legAndNamedExtrema")},
            "required": ["close", "adjustedClose", "interval", "adjustedInterval", "legAndNamedExtrema"],
            "additionalProperties": False}})
        add(interval, {"rawMinimum": decimal, "rawMaximum": decimal, "legacyScenarioBounds": {
            "type": "array", "items": {"type": "object", "additionalProperties": False,
            "required": ["scenarioId", "adjustedMinimum", "adjustedMaximum"],
            "properties": {"scenarioId": {"enum": list(SCENARIOS)}, "adjustedMinimum": decimal,
                           "adjustedMaximum": decimal}}}})
    return obj


@lru_cache(maxsize=3)
def validator(name):
    saved = json.loads((REPO / REL / "schemas" / (name + ".schema.json")).read_bytes())
    if saved != schema(name):
        raise ValueError("legacy schema differs from the versioned contract")
    return Draft202012Validator(saved, format_checker=FormatChecker())


def checked(name, obj):
    validator(name).validate(obj)


def harvest_reasons(missing_rows, eligible):
    output = defaultdict(dict)
    for row in missing_rows:
        i = row["id"]
        if i not in eligible:
            continue
        flags = row["reason_flags"]
        raw, interval = flags["raw"], flags["interval"]
        if not (raw or interval):
            continue
        result = []
        for s in raw:
            result.append({"RAW_SPX_MISSING": "SPX_ABSENT", "RAW_VIX_MISSING": "VIX_ABSENT",
                           "NORMALIZATION_OR_ALIGNMENT_FAILURE": "TIMESTAMP_ALIGNMENT_FAILURE",
                           "OTHER_VERIFIED_REASON": "VIX_REJECTED"}.get(s, "UNKNOWN"))
        if row["raw"] and "path_builder_omitted_interval_without_previous_mark" in row["detail"]:
            result.append("PREVIOUS_PRICING_CLOCK_UNAVAILABLE")
        if not result:
            result.append("UNKNOWN")
        value = [f for f in REASONS if f in result]
        t = row["at"]
        if t in output[i] and output[i][t] != value:
            raise ValueError("scenario-specific raw input classification differs")
        output[i][t] = value
    return output


def make_position(p, proof):
    phase, lineage = proof["phase"], proof["lineage"]
    ref = {"sourceId": lineage["study"], "sha256": lineage["rawArtifactSha256"], "key": lineage["recordId"]}
    definition = position_definition(p, phase, proof["sourceVersion"], p["pricer_version"], proof["configHash"], ref)
    definition["schemaVersion"] = VERSION
    definition["archiveIdentity"] = key({k: definition[k] for k in IDENTITY})
    return definition | {"legacySource": lineage}


def adjusted(value, setting, width):
    return number(adjust_debit(value, setting, width)) if value is not None else None


def make_records(definition, proof, clocks):
    p, phase, lineage = proof["position"], proof["phase"], proof["lineage"]
    width = p["width"]
    settings = [s for s in phase["scenarios"] if s["id"] in SCENARIOS]
    delay = phase["indicator_capture_delay_seconds"]
    ref = definition["definitionSourceReferences"][0]
    raw = indexed([{"at": r[0], "data": r} for r in proof["rawPath"]], "at")
    if not raw or list(raw) != sorted(raw) or not raw.keys() <= set(clocks):
        raise ValueError("raw tape is outside the exact inherited schedule")
    if raw[clocks[0]]["data"][2] != p["raw_credit"]:
        raise ValueError("archived raw opening credit differs")
    for at in clocks:
        stamp = at - delay
        row = raw.get(at)
        value = lo = hi = None
        if row:
            _, observed, value, lo, hi = row["data"]
            if (observed != stamp or value is None or not 0 <= value <= width
                    or (lo is None) != (hi is None) or (lo is not None and not 0 <= lo <= hi <= width)):
                raise ValueError("raw tape clock or range invalid")
        exempt = at in (clocks[0], clocks[-1])
        supported = value is not None
        interval_supported = lo is not None
        if interval_supported and not supported:
            raise ValueError("archived bounds are missing their raw close")
        reasons = (proof["flags"].get(str(at), ["UNKNOWN"])
                   if not supported or not interval_supported and not exempt else [])
        refs = [ref | {"key": lineage["recordId"] + "/" + str(at)}] if supported else []
        missing = "SOURCE_UNSUPPORTED"
        yield {k:definition[k] for k in (*IDENTITY, "archiveIdentity")} | {
            "observationTime": stamp, "availableAt": at, "elapsedSeconds": at - clocks[0],
            "underlyingClose": number(p["spot"]) if at == clocks[0] else None,
            "underlyingHigh": None, "underlyingLow": None, "underlyingIntervalStart": None, "underlyingIntervalEnd": None,
            "vixValue": number(p["vix"]) if at == clocks[0] else None,
            "vixObservationTime": stamp if at == clocks[0] else None,
            "vixAvailableAt": at if at == clocks[0] else None,
            "remainingTimeToExpiration": proof["sessionClose"] - stamp,
            "remainingShortStrikeDistance": number(p["distance"]) if at == clocks[0] else None,
            "rawShortOptionValue": None, "rawLongOptionValue": None, "rawSpreadDebit": number(value),
            "scenarioValuations": [{"scenarioId": s["id"], "adjustedLiquidationDebit": adjusted(value,s,width),
                                    "appliedExitPriceFactor": number(s["exit_factor"]),
                                    "appliedExecutionSlippage": number(s["slippage_points"]),
                                    "clippingSemantics": "clip_adjusted_to_0_width",
                                    "valuationSupportStatus": "SUPPORTED" if supported else "MISSING"}
                                   for s in settings],
            "intervalValuationSupport": {"status": "SUPPORTED" if interval_supported else
                                         "NOT_REQUIRED" if exempt else "MISSING", "policyExempt": exempt,
                                         "rawDebitAtHigh": None, "rawDebitAtLow": None, "pricingVixValue": None,
                                         "pricingVixObservationTime": None, "pricingVixAvailableAt": None,
                                         "scenarioBounds": [], "sourceObservationReferences": refs if interval_supported else [],
                                         "rawMinimum": number(lo), "rawMaximum": number(hi),
                                         "legacyScenarioBounds": [{"scenarioId":s["id"], "adjustedMinimum":adjusted(lo,s,width),
                                                                   "adjustedMaximum":adjusted(hi,s,width)} for s in settings]
                                         if interval_supported else []},
            "valuationStatus": "MISSING" if not supported else "SUPPORTED" if interval_supported or exempt else "PARTIAL",
            "missingReasonCodes": reasons, "primaryMissingReason": reasons[0] if reasons else None,
            "pricingRequests": {}, "sourceObservationReferences": refs,
            "legacyProvenance": {"close":"DIRECT_ARCHIVED" if supported else missing,
                                 "adjustedClose":"DERIVED_ORIGINAL_ADJUSTMENT" if supported else missing,
                                 "interval":"DIRECT_ARCHIVED" if interval_supported else missing,
                                 "adjustedInterval":"DERIVED_ORIGINAL_ADJUSTMENT" if interval_supported else missing,
                                 "legAndNamedExtrema":"LEGACY_PROVENANCE_UNAVAILABLE"}}


def validate_legacy(definition, records, proof, close, capture_delay):
    checked("PositionDefinition", definition)
    clocks = schedule(definition["entryAvailableAt"], close, capture_delay)
    if close != proof["sessionClose"] or definition != make_position(proof["position"], proof):
        raise ValueError("position identity or original close metadata differs")
    if tuple(indexed(records, "availableAt")) != clocks:
        raise ValueError("legacy slot census differs")
    registry = {proof["lineage"]["study"]: proof["lineage"]["rawArtifactSha256"]}
    for row, expected in zip(records, make_records(definition, proof, clocks), strict=True):
        checked("PositionValuationRecord", row)
        validate_clock_fields(row, definition, clocks)
        verify_refs(row["sourceObservationReferences"], registry)
        if row != expected:
            raise ValueError("legacy source values, adjustment or provenance differs")
    return clocks


CONTRACT = PublicationContract(VERSION, validate_legacy, checked)


if __name__ == "__main__":
    path = REPO / REL / "schemas"
    path.mkdir(parents=True, exist_ok=True)
    for name in SCHEMAS:
        (path / (name + ".schema.json")).write_text(json.dumps(schema(name),indent=2)+"\n", encoding="utf-8")
