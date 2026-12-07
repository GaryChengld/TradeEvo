"""Exit-independent, validated publication of immutable valuation partitions."""
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
import json
import os
from pathlib import Path
import tempfile
from time import perf_counter

from phase1.pricing import bounded
from run_mr013_market import digest
from valuation_archive_prototype import SyntheticArchive, encode, indexed, valuation, verify_refs
from valuation_archive_schema import REASONS, VERSION, validate
from valuation_archive_source import IDENTITY, SCOPE, key, number
from realistic_exit.policy import adjust_debit
from valuation_archive_prototype import schedule


def flush(path, data):
    with path.open("xb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())


def read_partition(path):
    if ".quarantine-" in path.name:
        raise ValueError("quarantined archive partition is not published")
    return verify_files(path)


def verify_files(path):
    marker = json.loads((path / "partition.json").read_bytes())
    if marker["schemaVersion"] not in (VERSION, "1.2.0") or set(marker["artifactHashes"]) != {
            "positions.json", "slots.jsonl", "completeness.json", "provenance.json"}:
        raise ValueError("invalid partition index")
    for name, expected in marker["artifactHashes"].items():
        if digest((path / name).read_bytes()) != expected:
            raise ValueError("published archive hash differs: " + name)
    return marker


def validate_bundle(p, records, provenance, close, capture_delay):
    validate("PositionDefinition", p)
    if provenance["lineage"]["scope"] != SCOPE or not p["sessionDate"].startswith("2000-"):
        raise ValueError("only synthetic publication is enabled")
    selected = provenance["selectedPosition"]
    selected_payload = {k: v for k, v in selected.items() if k != "position_id"}
    if (selected["position_id"] != "MR019-S01/PCV2/" + key(selected_payload)
            or p["positionId"] != selected["position_id"]):
        raise ValueError("immutable position identity diverges from construction")
    if any(
            Decimal(p[name]) != Decimal(number(selected[field])) for name, field in
            (("entrySpot", "spot"), ("shortStrike", "short"), ("longStrike", "long"), ("spreadWidth", "width"),
             ("rawEntryCredit", "raw_credit"))):
        raise ValueError("immutable position geometry diverges from construction")
    if p["archiveIdentity"] != key({f: p[f] for f in IDENTITY}):
        raise ValueError("invalid archive identity")
    if (p["constructionConfigurationHash"] != selected["configuration_hash"]
            or p["pricingModelConfigurationHash"] != key({"lineage": provenance["lineage"], "phase": provenance["phase"]})
            or p["sourceDataVersion"] != key(provenance["sourceObservations"])
            or p["pricingModelVersion"] != provenance["lineage"]["model"]
            or p["sessionDate"] != selected["day"] or p["expirationDate"] != selected["day"]
            or p["side"] != selected["side"] or p["entryAvailableAt"] != selected["entry"]
            or p["entryObservationTime"] != selected["nominal"]):
        raise ValueError("invalid position source and configuration lineage")
    clocks = schedule(p["entryAvailableAt"], close, capture_delay)
    if tuple(indexed(records, "availableAt")) != clocks:
        raise ValueError("expected slot recording differs")
    scenarios = indexed(p["entryScenarioRecords"], "scenarioId")
    registry = {"synthetic-grid": p["sourceDataVersion"]}
    verify_refs(p["definitionSourceReferences"], registry)
    ledger = provenance["requests"]
    if any(k != key(v["request"]) for k, v in ledger.items()):
        raise ValueError("calculator request identity mismatch")
    accepted_requests = set()
    settings = {r["id"]: r for r in provenance["phase"]["scenarios"] if r["id"] in scenarios}
    for row in records:
        valuation(row, p, clocks, registry, scenarios, schema_check=validate)
        if any(row[f] != p[f] for f in (*IDENTITY, "archiveIdentity")):
            raise ValueError("source, construction or archive identity mismatch")
        at = row["availableAt"]
        flags = row["missingReasonCodes"]
        if flags != [r for r in REASONS if r in flags] or row["primaryMissingReason"] != (flags[0] if flags else None):
            raise ValueError("invalid missingness precedence")
        interval = row["intervalValuationSupport"]
        if interval["policyExempt"] != (at in (clocks[0], clocks[-1])):
            raise ValueError("invalid policy-exempt interval")
        requests = row["pricingRequests"]
        if set(requests) != ({"close", "high", "low"} if interval["status"] == "SUPPORTED" else
                             {"close"} if row["rawSpreadDebit"] is not None else set()):
            raise ValueError("invalid close or interval request support")
        for role, hashes in requests.items():
            accepted_requests.update(hashes)
            spot = row[{"close": "underlyingClose", "high": "underlyingHigh", "low": "underlyingLow"}[role]]
            vix = row["vixValue"] if role == "close" else interval["pricingVixValue"]
            bound = row["rawSpreadDebit"] if role == "close" else interval["rawDebitAt" + role.title()]
            legs = []
            for leg, request_hash in zip(("short", "long"), hashes, strict=True):
                request = ledger[request_hash]
                if request["request"] != [at, float(spot), float(vix), float(p[leg + "Strike"]), p["side"], 1.]:
                    raise ValueError("valuation request disagrees with authenticated pricing inputs")
                legs.append(request["response"])
            if float(bound) != bounded(float(legs[0]) - float(legs[1]), float(p["spreadWidth"])):
                raise ValueError("raw spread changed during archive writing")
            if role == "close" and legs != [row["rawShortOptionValue"], row["rawLongOptionValue"]]:
                raise ValueError("raw leg response changed")
        values = indexed(row["scenarioValuations"], "scenarioId")
        bounds = indexed(interval["scenarioBounds"], "scenarioId")
        width = selected["width"]
        raw = row["rawSpreadDebit"]
        for s, cfg in settings.items():
            observed = values[s]
            adjusted = number(adjust_debit(float(raw), cfg, width)) if raw is not None else None
            if (observed["adjustedLiquidationDebit"] != adjusted
                    or observed["appliedExitPriceFactor"] != number(cfg["exit_factor"])
                    or observed["appliedExecutionSlippage"] != number(cfg["slippage_points"])):
                raise ValueError("original close scenario arithmetic differs")
            for field in ("DebitAtHigh", "DebitAtLow"):
                if s in bounds and bounds[s]["adjusted" + field] != number(
                        adjust_debit(float(interval["raw" + field]), cfg, width)):
                    raise ValueError("original interval scenario arithmetic differs")
    if accepted_requests != {k for k,v in ledger.items() if v["response"] is not None}:
        raise ValueError("supported calculator responses were not retained")
    return clocks


@dataclass(frozen=True)
class PublicationContract:
    version: str
    validate_bundle: object
    validate_record: object


def publish(root, bundles, *, close, capture_delay, before_publish=None, contract=None, benchmark=None):
    """Publish a validated partition. A fault leaves a quarantine directory and receipt."""
    contract = contract or PublicationContract(VERSION, validate_bundle, validate)
    positions = [p for p, _, _ in bundles]
    indexed(positions, "positionId")
    if any(p["schemaVersion"] != contract.version for p in positions):
        raise ValueError("partition schema differs from publication contract")
    if not positions:
        raise ValueError("empty valuation partition")
    fields = ("sourceDataVersion", "pricingModelConfigurationHash", "sessionDate")
    identity = tuple(positions[0][f] for f in fields)
    if any(tuple(p[f] for f in fields) != identity for p in positions):
        raise ValueError("multiple source/configuration identities in one partition")
    source, config, day = identity
    from datetime import date
    if len(source) != 64 or len(config) != 64 or any(c not in "0123456789abcdef" for c in source + config):
        raise ValueError("invalid partition source or configuration key")
    if date.fromisoformat(day).isoformat() != day:
        raise ValueError("invalid partition date")
    target = root / "archive" / contract.version / source / config / day
    target.parent.mkdir(parents=True, exist_ok=True)
    lock = target.with_name(day + ".publishing")
    flush(lock, encode({"status": "IN_PROGRESS", "ifInterrupted": "INCOMPLETE_PARTITION_WRITE"}))
    staging = None
    try:
        if target.exists():
            raise FileExistsError("immutable partition already published")
        staging = Path(tempfile.mkdtemp(prefix=day + ".quarantine-", dir=target.parent))
        manifests, lines, proofs = [], [], {}
        for p, records, provenance in sorted(bundles, key=lambda b: b[0]["positionId"]):
            start = perf_counter()
            clocks = contract.validate_bundle(p, records, provenance, close, capture_delay)
            if benchmark is not None:
                benchmark["validationSeconds"] += perf_counter() - start
            start = perf_counter()
            encoded = [encode(row) for row in records]
            if benchmark is not None:
                benchmark["serializationSeconds"] += perf_counter() - start
            lines.extend(encoded)
            archive = SyntheticArchive(encode(p), tuple(encoded), clocks, close, capture_delay)
            reasons = Counter(flag for row in records for flag in row["missingReasonCodes"])
            for scenario in p["entryScenarioRecords"]:
                m = archive.manifest(scenario["scenarioId"], schema_check=None)
                m |= {k: p[k] for k in ("schemaVersion", "archiveIdentity", "constructionConfigurationHash")}
                m |= {"supportedRawCloseCount": sum(row["rawSpreadDebit"] is not None for row in records),
                      "supportedAdjustedCloseCount": m["supportedObservationCount"],
                      "supportedIntervalCount": sum(row["intervalValuationSupport"]["status"] == "SUPPORTED"
                                                    for row in records), "missingnessReasonCounts": dict(reasons)}
                contract.validate_record("ArchiveCompletenessManifest", m)
                manifests.append(m)
            proofs[p["positionId"]] = provenance
        start = perf_counter()
        files = {"positions.json": encode(sorted(positions, key=lambda p: p["positionId"])),
                 "slots.jsonl": b"\n".join(lines) + b"\n",
                 "completeness.json": encode(manifests), "provenance.json": encode(proofs)}
        if benchmark is not None:
            benchmark["serializationSeconds"] += perf_counter() - start
        for name, data in files.items():
            flush(staging / name, data)
        marker = {"schemaVersion": contract.version, "sessionClose": close, "captureDelay": capture_delay,
                  "positionCount": len(positions), "slotCount": len(lines),
                  "artifactHashes": {name: digest(data) for name, data in files.items()}}
        flush(staging / "partition.json", encode(marker))
        if before_publish is not None:
            before_publish(staging)
        if verify_files(staging) != marker:
            raise ValueError("staged manifest mismatch")
        staging.rename(target)
        return target
    except BaseException as failure:
        if staging is not None:
            reason = "SERIALIZATION_FAILURE" if isinstance(failure, (TypeError, UnicodeError)) else "INCOMPLETE_PARTITION_WRITE"
            flush(staging / "failure.json", encode({"status": "FAILED", "reason": reason, "error": str(failure)}))
        raise
    finally:
        lock.unlink()
