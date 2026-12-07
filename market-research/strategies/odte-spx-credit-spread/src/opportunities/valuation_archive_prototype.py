"""Synthetic-only immutable valuation archive with a clock-limited sequential reader."""
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from archive_readiness_source import REL
from location_admission import REPO
from morning.replay import liquidation_time
from phase1.data import BAR
from realistic_exit.policy import Policy, path_result
from run_mr013_market import digest

VERSION = "1.0.0"
MODEL = "synthetic-modeled-fixture-v1"
LINEAGE = ("positionId", "sourceDataVersion", "pricingModelVersion", "pricingModelConfigurationHash")
D = Policy("D", "credit70-stop100-deadline1500", .70, 1., None, "15:00", True)


def encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def checked(type_, data):
    schema_path = REPO / REL / "schemas" / (type_ + ".schema.json")
    validator = Draft202012Validator(json.loads(schema_path.read_bytes()), format_checker=FormatChecker())
    validator.validate(data)


def schedule(entry_available, session_close, capture_delay):
    cutoff = liquidation_time(min(54000, session_close), capture_delay)
    if not 0 <= capture_delay < BAR or entry_available % BAR != capture_delay or entry_available > cutoff:
        raise ValueError("entry or cutoff off the inherited scheduled availability grid")
    return tuple(range(entry_available, cutoff+1, BAR))


def indexed(items, column):
    out = {x[column]: x for x in items}
    if len(out) != len(items):
        raise ValueError(f"duplicate {column}")
    return out


def verify_refs(refs, registry):
    for ref in refs:
        if registry.get(ref["sourceId"]) != ref["sha256"]:
            raise ValueError("source provenance mismatch")


def definition(p, registry, config_hash):
    checked("PositionDefinition", p)
    if (p["pricingModelVersion"] != MODEL or p["sourceDataVersion"] != "synthetic-fixture-v1"
            or p["pricingModelConfigurationHash"] != config_hash):
        raise ValueError("fixture model or configuration differs")
    verify_refs(p["definitionSourceReferences"], registry)
    scenarios = indexed(p["entryScenarioRecords"], "scenarioId")
    if not p["definitionSourceReferences"] or p["entryAvailableAt"] < p["entryObservationTime"]:
        raise ValueError("position has invalid entry clock or source")
    values = {k: Decimal(p[k]) for k in ("entrySpot","shortStrike","longStrike","spreadWidth","initialShortStrikeDistance")}
    s = 1 if p["side"] == "CALL" else -1
    if (s*(values["shortStrike"]-values["entrySpot"]) != values["initialShortStrikeDistance"]
            or s*(values["longStrike"]-values["shortStrike"]) != values["spreadWidth"]
            or values["initialShortStrikeDistance"] <= 0 or values["spreadWidth"] <= 0):
        raise ValueError("invalid immutable strike geometry")
    if any(not 0 < Decimal(r["adjustedEntryCredit"]) < values["spreadWidth"] or
           Decimal(r["transactionCostConfiguration"]["roundTripCost"]) < 0 for r in scenarios.values()):
        raise ValueError("invalid immutable entry accounting")
    return scenarios


def validate_clock_fields(r, p, clocks):
    observed, at = r["observationTime"], r["availableAt"]
    if (at not in clocks or r["elapsedSeconds"] != at-p["entryAvailableAt"]
            or at-observed != p["entryAvailableAt"]-p["entryObservationTime"]):
        raise ValueError("valuation clock is not on the position schedule")
    start, end = r["underlyingIntervalStart"], r["underlyingIntervalEnd"]
    if (start is None) != (end is None) or start is not None and not (start < end == observed):
        raise ValueError("underlying interval clocks invalid")
    groups = [(r["vixValue"], r["vixObservationTime"], r["vixAvailableAt"])]
    i = r["intervalValuationSupport"]
    groups.append((i["pricingVixValue"], i["pricingVixObservationTime"], i["pricingVixAvailableAt"]))
    for value, time, released in groups:
        if (value is None and (time is not None or released is not None)
                or value is not None and (time is None or released is None or not time <= released <= at)):
            raise ValueError("pricing inputs are unavailable at the observation clock")


def valuation(r, p, clocks, registry, scenarios, *, schema_check=checked):
    schema_check("PositionValuationRecord", r)
    if any(r[k] != p[k] for k in LINEAGE):
        raise ValueError("position/source/model identity mismatch")
    validate_clock_fields(r, p, clocks)
    i = r["intervalValuationSupport"]
    verify_refs([*r["sourceObservationReferences"], *i["sourceObservationReferences"]], registry)
    close = indexed(r["scenarioValuations"], "scenarioId")
    bounds = indexed(i["scenarioBounds"], "scenarioId")
    if set(close) != set(scenarios) or (set(bounds) != set(scenarios) if i["status"] == "SUPPORTED" else bool(bounds)):
        raise ValueError("incorrect scenario separation")
    width = Decimal(p["spreadWidth"])
    valid_close = True
    for s, q in close.items():
        debit = q["adjustedLiquidationDebit"]
        known = q["valuationSupportStatus"] == "SUPPORTED"
        if (known and (debit is None or not 0 <= Decimal(debit) <= width)) or (not known and debit is not None):
            raise ValueError(f"invalid valuation knownness for {s}")
        valid_close &= known
    if any(not 0 <= Decimal(x[c]) <= width for x in bounds.values() for c in ("adjustedDebitAtHigh", "adjustedDebitAtLow")):
        raise ValueError("invalid adjusted interval")
    if i["status"] == "SUPPORTED" and (None in (r["underlyingHigh"], r["underlyingLow"], i["pricingVixValue"],
                                                i["rawDebitAtHigh"], i["rawDebitAtLow"])
                                        or not i["sourceObservationReferences"]):
        raise ValueError("missing interval provenance")
    if r["valuationStatus"] == "SUPPORTED" and (not valid_close or not r["sourceObservationReferences"]
            or None in (r["underlyingClose"], r["vixValue"], r["rawSpreadDebit"])):
        raise ValueError("supported close lacks core modeled values or provenance")
    if (not valid_close or i["status"] == "MISSING") and not r["missingReasonCodes"]:
        raise ValueError("missing valuation lacks explicit reason")
    return r


@dataclass(frozen=True, slots=True)
class SyntheticArchive:
    """Storage-side fixture. A lifecycle receives only a restricted reader."""
    position: bytes
    records: tuple
    clocks: tuple
    session_close: int
    capture_delay: int

    @classmethod
    def create(cls, p, records, session_close, capture_delay, registry, config_hash):
        scenarios = definition(p, registry, config_hash)
        clocks = schedule(p["entryAvailableAt"], session_close, capture_delay)
        grid = indexed(records, "availableAt")
        for r in grid.values():
            valuation(r, p, clocks, registry, scenarios)
        return cls(encode(p), tuple(encode(grid[t]) if t in grid else None for t in clocks),
                   clocks, session_close, capture_delay)

    def sequence_hash(self):
        return digest(encode([r.decode("utf-8") if r is not None else None for r in self.records]))

    def reader(self, position_id, scenario_id):
        p = json.loads(self.position)
        if p["positionId"] != position_id:
            raise ValueError("unknown position identity")
        scenario = indexed(p["entryScenarioRecords"], "scenarioId")[scenario_id]
        return SequentialReader(iter(zip(self.clocks, self.records, strict=True)), scenario_id, p["entryAvailableAt"],
                                len(self.clocks), encode(scenario))

    def manifest(self, s, *, schema_check=checked):
        p = json.loads(self.position)
        indexed(p["entryScenarioRecords"], "scenarioId")[s]
        reason, supported, intervals = Counter(), [], []
        for n, r in enumerate(self.records):
            row = json.loads(r) if r is not None else None
            close = indexed(row["scenarioValuations"], "scenarioId")[s] if row else None
            ok = close is not None and close["valuationSupportStatus"] == "SUPPORTED"
            requires_interval = 0 < n < len(self.clocks)-1
            interval = ok and (not requires_interval or row["intervalValuationSupport"]["status"] == "SUPPORTED")
            supported.append(ok)
            intervals.append(interval)
            if not interval:
                reason.update(row["missingReasonCodes"] or ["UNKNOWN"] if row else ["UNKNOWN"])
        first = next((n for n,v in enumerate(intervals) if not v), len(intervals))
        classification = ("COMPLETE" if all(intervals) else "UNSUPPORTED" if sum(intervals) < 2
                          else "DISCONTINUOUS" if any(intervals[first:]) else "PARTIAL_CONTIGUOUS")
        gap = longest = 0
        for v in intervals:
            gap = 0 if v else gap+BAR
            longest = max(longest, gap)
        def prefix(flags):
            n = next((i for i,v in enumerate(flags) if not v), len(flags))
            return self.clocks[n-1]-self.clocks[0] if n else None
        m = {k:p[k] for k in LINEAGE} | {"schemaVersion": VERSION, "scenarioId":s,
            "expectedObservationSchedule":list(self.clocks), "originalEntryClock":self.clocks[0],
            "researchCutoff":self.clocks[-1], "expectedObservationCount":len(self.clocks),
            "presentObservationCount":sum(x is not None for x in self.records),
            "supportedObservationCount":sum(supported), "firstMissingObservation":self.clocks[first] if first < len(self.clocks) else None,
            "longestUnsupportedGap":longest,"completePrefixDuration":prefix(supported),
            "completeIntervalSupportDuration":prefix(intervals),"missingnessReasonCounts":dict(reason),
            "sourceLineage":p["definitionSourceReferences"],"classification":classification,
            "artifactHashes":{"positionDefinition":digest(self.position),"valuationSequence":self.sequence_hash()}}
        if schema_check is not None:
            schema_check("ArchiveCompletenessManifest", m)
        return m


class SequentialReader:
    __slots__ = ("__source", "__scenario", "__next", "__remaining", "__entry", "__current")

    def __init__(self, source, scenario, first, count, entry):
        self.__source, self.__scenario, self.__next, self.__remaining = source, scenario, first, count
        self.__entry, self.__current = entry, None

    def entry_accounting(self):
        return json.loads(self.__entry)

    def next_observation(self, decision_clock):
        if not self.__remaining:
            raise StopIteration
        if not isinstance(decision_clock, int) or decision_clock != self.__next:
            raise ValueError("advance one exact causal decision clock")
        at, encoded = next(self.__source)
        if at != decision_clock:
            raise ValueError("unexpected archived observation clock")
        self.__next += BAR
        self.__remaining -= 1
        data = json.loads(encoded) if encoded is not None else None
        if data:
            data["scenarioValuations"] = [indexed(data["scenarioValuations"], "scenarioId")[self.__scenario]]
            bounds = data["intervalValuationSupport"]["scenarioBounds"]
            data["intervalValuationSupport"]["scenarioBounds"] = [r for r in bounds if r["scenarioId"] == self.__scenario]
        self.__current = encode({"availableAt":at,"valuation":data})
        return self.current_observation()

    def current_observation(self):
        return json.loads(self.__current) if self.__current is not None else None

    def close_reader(self):
        self.__remaining = 0
        self.__source = None


def policy_d_fixture(reader, clocks, width, quantity, cfg, session_close):
    """Use the legacy evaluator on released adjusted prefixes only, without pricing."""
    first, marks = clocks[0], []
    entry = reader.entry_accounting()
    credit = float(entry["adjustedEntryCredit"])
    settings = {"round_trip_cost":float(entry["transactionCostConfiguration"]["roundTripCost"])}
    greatest_gap, last = 0, first
    for at in clocks:
        row = reader.next_observation(at)["valuation"]
        if at == first:
            continue
        if not row or row["scenarioValuations"][0]["valuationSupportStatus"] == "MISSING":
            if at == clocks[-1]:
                return None, "missing_deadline"
            continue
        debit = float(row["scenarioValuations"][0]["adjustedLiquidationDebit"])
        interval = row["intervalValuationSupport"]
        extrema = interval["scenarioBounds"]
        if at != clocks[-1] and not extrema:
            return None, "unresolved_interval"
        vals = sorted(float(extrema[0][k]) for k in ("adjustedDebitAtHigh", "adjustedDebitAtLow")) if extrema else (None,None)
        greatest_gap = max(greatest_gap, at-last)
        last = at
        within = greatest_gap <= 60*cfg["quality"]["maximum_observation_gap_minutes"]
        marks.append((at,row["observationTime"],debit,*vals,greatest_gap,within))
        event = path_result([(first,)], credit, marks, D, width, settings, cfg, session_close)["event"]
        if event:
            if not event["assessable"] or event["ambiguous"]:
                return None, event["reason"]
            return event | {"net_pnl_dollars": event["net_pnl_dollars"]*quantity}, event["reason"]
    return None, "unresolved"
