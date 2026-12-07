"""Versioned extensions to the committed MR035 archive schema."""
from functools import lru_cache
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from valuation_archive_prototype import REPO, REL

VERSION = "1.1.0"
STUDY = Path(REL).parent / "MR036-valuation-archive-writer"
NAMES = ("PositionDefinition", "PositionValuationRecord", "ArchiveCompletenessManifest", "LifecycleResult")
REASONS = (
    "SOURCE_IDENTITY_MISMATCH", "TIMESTAMP_ALIGNMENT_FAILURE", "SPX_ABSENT", "SPX_INVALID",
    "VIX_ABSENT", "VIX_NON_NUMERIC", "VIX_REJECTED", "VIX_NOT_AVAILABLE_AT_CLOCK",
    "PREVIOUS_PRICING_CLOCK_UNAVAILABLE", "REQUIRED_INTERVAL_INPUT_MISSING",
    "CALCULATOR_REQUEST_FAILURE", "CALCULATOR_RESPONSE_FAILURE", "RAW_VALUATION_UNSUPPORTED",
    "SCENARIO_ADJUSTMENT_UNSUPPORTED", "SERIALIZATION_FAILURE", "INCOMPLETE_PARTITION_WRITE",
    "OTHER_VERIFIED_REASON", "UNKNOWN",
)
HASH = {"type": "string", "pattern": "^[a-f0-9]{64}$"}
COUNT = {"type": "integer", "minimum": 0}


def add(schema, extras):
    schema["properties"].update(extras)
    schema["required"].extend(extras)


def derived(name):
    schema = json.loads((REPO / REL / "schemas" / (name + ".schema.json")).read_bytes())
    schema["title"] = name + " " + VERSION
    props = schema["properties"]
    props["schemaVersion"] = {"const": VERSION}
    add(schema, {"archiveIdentity": HASH})
    if name == "PositionValuationRecord":
        add(schema, {"constructionConfigurationHash": HASH,
                     "primaryMissingReason": {"enum": [None, *REASONS]},
                     "pricingRequests": {"type": "object", "additionalProperties": False,
                                         "properties": {key: {"type": "array", "items": HASH,
                                                               "minItems": 2, "maxItems": 2}
                                                        for key in ("close", "high", "low")}}})
        props["missingReasonCodes"]["items"]["enum"] = list(REASONS)
        interval = props["intervalValuationSupport"]
        add(interval, {"policyExempt": {"type": "boolean"}})
    elif name == "ArchiveCompletenessManifest":
        add(schema, {"constructionConfigurationHash": HASH, "supportedRawCloseCount": COUNT,
                     "supportedAdjustedCloseCount": COUNT, "supportedIntervalCount": COUNT})
        props["missingnessReasonCounts"] = {"type": "object", "propertyNames": {"enum": list(REASONS)},
                                            "additionalProperties": COUNT}
    elif name == "LifecycleResult":
        nullable_decimal = props["netPayoff"]
        add(schema, {"grossPayoff": nullable_decimal, "holdMinutes": nullable_decimal,
                     "legacyStatus": {"enum": ["favorable", "unfavorable", "unassessable"]}})
    return schema


@lru_cache(maxsize=len(NAMES))
def validator(name):
    schema = json.loads((REPO / STUDY / "schemas" / (name + ".schema.json")).read_bytes())
    if schema != derived(name):
        raise ValueError("versioned schema differs from its registered MR035 extensions")
    return Draft202012Validator(schema, format_checker=FormatChecker())


def validate(name, data):
    validator(name).validate(data)


if __name__ == "__main__":
    directory = REPO / STUDY / "schemas"
    directory.mkdir(parents=True, exist_ok=True)
    for name in NAMES:
        (directory / (name + ".schema.json")).write_text(
            json.dumps(derived(name), indent=2) + "\n", encoding="utf-8")
