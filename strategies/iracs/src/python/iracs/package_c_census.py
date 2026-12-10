"""Outcome-blind geometry census contracts and deterministic summaries."""
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256

from .artifacts import canonical, publish, sha as digest
from .package_c import GEOMETRY_FIELDS, GEOMETRY_SCHEMA, absolute_limits, normalize_geometry_record

CENSUS = "IRACS-PKC-C-S2-SUMMARY-0.1"
COMPARISON = "IRACS-PKC-C-S2-DELAY-COMPARISON-0.1"
INPUT = "IRACS-PKC-GEOMETRY-INPUT-0.1"
INPUT_FIELDS = {"schema", "day", "minute", "side", "sessionEligibility", "spot", "vix",
                "observationContract", "pricingConfigIdentity"}
SIDES = ("PCS", "CCS")
CONTRACTS = ("PRIMARY", "DELAY5")
BASELINE_TARGET_IMPOSSIBLE = Fraction(13, 120)
CONSERVATIVE_TARGET_IMPOSSIBLE = Fraction(13, 48)
BASELINE_STOP_UNCHANGED = (Fraction(25, 1000), Fraction(75, 1000))
CONSERVATIVE_STOP_UNCHANGED = (Fraction(625, 10000), Fraction(375, 1000))


def credit_flag_names(raw_credit):
    """Apply exact IR003 valuation-amendment boundaries to a decimal credit."""
    raw = Fraction(Decimal(str(raw_credit)))
    flags = []
    if raw < BASELINE_TARGET_IMPOSSIBLE:
        flags.append("BASELINE_TARGET_STRUCTURALLY_IMPOSSIBLE")
    if raw < CONSERVATIVE_TARGET_IMPOSSIBLE:
        flags.append("CONSERVATIVE_TARGET_STRUCTURALLY_IMPOSSIBLE")
    if BASELINE_STOP_UNCHANGED[0] < raw <= BASELINE_STOP_UNCHANGED[1]:
        flags.append("BASELINE_STOP_ALREADY_MET_AT_UNCHANGED_VALUE")
    if CONSERVATIVE_STOP_UNCHANGED[0] < raw <= CONSERVATIVE_STOP_UNCHANGED[1]:
        flags.append("CONSERVATIVE_STOP_ALREADY_MET_AT_UNCHANGED_VALUE")
    return tuple(flags)


def inventory_record(run_id, snapshot):
    """Persist a full immutable file listing; the final seal binds itself out-of-band."""
    return {"schema": "IRACS-PKC-C-S2-INVENTORY-0.1", "run_id": run_id,
            "inventory_sha256": digest(canonical(snapshot)), "directories": snapshot["directories"],
            "files": snapshot["files"], "file_count": len(snapshot["files"]),
            "scope": "ALL_PUBLISHED_FILES_BEFORE_INVENTORY_AND_FINAL_SEAL"}


def receipt(config, commit, status):
    if len(commit) != 40 or any(x not in "0123456789abcdef" for x in commit):
        raise ValueError("C-S2 receipt requires a full lowercase implementation commit")
    return {"schema": "IRACS-OWNER-PKC-C-S2-EXECUTION-0.1", "status": status,
            "task": "PKC-C-S2", "run_id": config["run_id"], "implementation_commit": commit,
            "configuration_sha256": digest(canonical(config)),
            "research_spec_sha256": config["research_spec_sha256"].lower(),
            "amendment_001_sha256": config["amendment_001_sha256"].lower(),
            "amendment_002_sha256": config["amendment_002_sha256"].lower(),
            "geometry_design_sha256": config["geometry_design_sha256"].lower(),
            "validation_design_sha256": config["validation_design_sha256"].lower(),
            "calendar_sha256": config["calendar_sha256"],
            "source_manifest_sha256": config["source_manifest_sha256"],
            "pricing_config_sha256": config["pricing_config_sha256"],
            "contracts": config["contracts"], "source_root": config["source_root"],
            "artifact_root": config["artifact_root"], "geometry_schema": config["geometry_schema"],
            "output_schema": config["output_schema"], "input_boundary": "SPX_VIX_DECISION_TIME_ONLY"}


def validate_projection(rows, dates, *, contract, pricing_config_identity):
    if contract not in CONTRACTS:
        raise ValueError("unknown projection contract")
    observation_contract = {"PRIMARY": "IRACS-DATA-0.2", "DELAY5": "IRACS-DATA-0.2-DELAY5"}[contract]
    expected = {(day, minute, side) for day in dates for minute in range(600, 720, 5) for side in SIDES}
    seen = set()
    for row in rows:
        if set(row) != INPUT_FIELDS or row.get("schema") != INPUT:
            raise ValueError("geometry projection contains a prohibited or unknown field")
        key = (row["day"], row["minute"], row["side"])
        if key in seen or key not in expected or row["observationContract"] != observation_contract:
            raise ValueError("geometry projection identity or contract mismatch")
        if row["pricingConfigIdentity"] != pricing_config_identity:
            raise ValueError("geometry projection pricing identity mismatch")
        if row["sessionEligibility"] not in ("ELIGIBLE", "INELIGIBLE_EARLY_CLOSE"):
            raise ValueError("invalid projected session state")
        for field in ("spot", "vix"):
            if row[field] is not None and (type(row[field]) is not str or not Decimal(row[field]).is_finite()):
                raise ValueError("projection values must be exact finite decimal strings or null")
        seen.add(key)
    if seen != expected:
        raise ValueError("geometry projection is incomplete")
    return sorted(rows, key=lambda r: (r["day"], r["minute"], r["side"]))


def validate_geometry_rows(rows, dates, *, contract, config_identity, pricer_identity):
    """Validate complete immutable census grid; reject any outcome/value field."""
    if contract not in CONTRACTS:
        raise ValueError("unsupported observation contract")
    observation_contract = {"PRIMARY": "IRACS-DATA-0.2", "DELAY5": "IRACS-DATA-0.2-DELAY5"}[contract]
    checked, seen = [], set()
    for row in rows:
        row = normalize_geometry_record(row)
        if set(row) != GEOMETRY_FIELDS or row.get("schema") != GEOMETRY_SCHEMA:
            raise ValueError("geometry schema mismatch or prohibited field")
        key = (row["day"], row["minute"], row["side"])
        if (key in seen or key[0] not in dates or type(key[1]) is not int or
                key[1] not in range(600, 720, 5) or key[2] not in SIDES):
            raise ValueError("duplicate or unauthorized geometry identity")
        if row["observationContract"] != observation_contract or row["pricingConfigIdentity"] != config_identity or \
                row["pricerIdentity"] != pricer_identity:
            raise ValueError("geometry lineage identity mismatch")
        seen.add(key)
        checked.append(row)
    expected = {(day, minute, side) for day in dates for minute in range(600, 720, 5) for side in SIDES}
    if seen != expected:
        raise ValueError("geometry census grid incomplete")
    return sorted(checked, key=lambda x: (x["day"], x["minute"], x["side"]))


def _median(values):
    ordered = sorted(Fraction(Decimal(x)) for x in values)
    if not ordered:
        return None
    mid = len(ordered) // 2
    value = ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2
    # The geometry measures are finite decimals; represent exact half-cent values as decimal text.
    numerator, denominator = value.numerator, value.denominator
    twos = fives = 0
    while denominator % 2 == 0:
        denominator //= 2; twos += 1
    while denominator % 5 == 0:
        denominator //= 5; fives += 1
    if denominator != 1:
        raise ValueError("non-terminating descriptive median")
    scale = max(twos, fives)
    coefficient = abs(numerator) * 2 ** (scale - twos) * 5 ** (scale - fives)
    return str(Decimal((1 if numerator < 0 else 0,
                        tuple(map(int, str(coefficient))), -scale)))


def _period(day):
    month = int(day[5:7])
    return "APR_JUN" if month <= 6 else "JUL_SEP" if month <= 9 else "OCT_NOV"


def summarize_geometry(rows, *, run_id, contract, config_identity, pricer_identity,
                       vix_state_by_key=None):
    vix_state_by_key = vix_state_by_key or {}
    states = Counter((r["side"], r["minute"], r["day"][5:7], _period(r["day"]),
                      vix_state_by_key.get((r["day"], r["minute"], r["side"]), "UNKNOWN"),
                      r["state"], r["reason"] or "-") for r in rows)
    grouped = defaultdict(list)
    vix_grouped = defaultdict(list)
    credit_flags = Counter()
    limit_records = []
    for row in rows:
        if row["state"] != "VALID":
            continue
        group = (row["side"], row["minute"])
        grouped[group].append(row)
        vix_grouped[(row["side"], row["minute"],
                     vix_state_by_key.get((row["day"], row["minute"], row["side"]), "UNKNOWN"))].append(row)
        raw = Decimal(row["rawNetCredit"])
        for flag in credit_flag_names(raw):
            credit_flags[(row["side"], row["minute"], flag)] += 1
        limit_records.append({"day": row["day"], "minute": row["minute"], "side": row["side"],
                              "limits": absolute_limits(row["ISD"])})
    distributions = []
    for (side, minute), records in sorted(grouped.items()):
        isd = [x["ISD"] for x in records]
        deviations = [x["targetDeviation"] for x in records]
        credits = [x["rawNetCredit"] for x in records]
        distributions.append({"side": side, "minute": minute, "valid": len(records),
                              "isd": {"min": str(min(map(Decimal, isd))), "median": _median(isd),
                                      "max": str(max(map(Decimal, isd)))},
                              "targetDeviation": {"min": str(min(map(Decimal, deviations)),),
                                                  "median": _median(deviations),
                                                  "max": str(max(map(Decimal, deviations)))},
                              "rawNetCredit": {"min": str(min(map(Decimal, credits))),
                                               "median": _median(credits),
                                               "max": str(max(map(Decimal, credits)))}})
    return {"schema": CENSUS, "run_id": run_id, "contract": contract,
            "configurationIdentity": config_identity, "pricerIdentity": pricer_identity,
            "rowCount": len(rows), "expectedRows": len(rows),
            "stateReasonCounts": [{"side": k[0], "minute": k[1], "month": k[2], "period": k[3],
                                   "vixAvailability": k[4], "state": k[5], "reason": k[6], "count": v}
                                  for k, v in sorted(states.items())],
            "distributions": distributions,
            "vixAvailabilityDistributions": [{"side": key[0], "minute": key[1], "vixAvailability": key[2],
                "valid": len(values), "isd": {"min": str(min(Decimal(x["ISD"]) for x in values)),
                "median": _median([x["ISD"] for x in values]),
                "max": str(max(Decimal(x["ISD"]) for x in values))}}
                for key, values in sorted(vix_grouped.items())],
            "creditFlags": [{"side": k[0], "minute": k[1], "flag": k[2], "count": v}
                            for k, v in sorted(credit_flags.items())],
            "absoluteRiskLimits": limit_records,
            "outcomeAccess": "NONE", "breachFrequencies": "NOT_COMPUTED"}


def publish_summary(root, summary, *, lineage):
    return publish(root, [summary], schema=CENSUS, key_fields=("run_id", "contract"), lineage=lineage)


def compare_contracts(primary, delay5, *, run_id):
    left = {(r["day"], r["minute"], r["side"]): r for r in primary}
    right = {(r["day"], r["minute"], r["side"]): r for r in delay5}
    if left.keys() != right.keys():
        raise ValueError("PRIMARY and DELAY5 geometry populations differ")
    rows = []
    for key in sorted(left):
        a, b = left[key], right[key]
        isd_delta = None
        if a["state"] == "VALID" and b["state"] == "VALID":
            isd_delta = str(Decimal(b["ISD"]) - Decimal(a["ISD"]))
        rows.append({"day": key[0], "minute": key[1], "side": key[2],
                     "primaryState": a["state"], "delay5State": b["state"],
                     "primaryReason": a["reason"], "delay5Reason": b["reason"],
                     "bothValid": a["state"] == b["state"] == "VALID", "delay5MinusPrimaryISD": isd_delta})
    return {"schema": COMPARISON, "run_id": run_id, "populationRows": len(rows),
            "stateChanges": sum(r["primaryState"] != r["delay5State"] for r in rows),
            "jointValidRows": sum(r["bothValid"] for r in rows),
            "isdDeltas": rows, "outcomeAccess": "NONE"}
