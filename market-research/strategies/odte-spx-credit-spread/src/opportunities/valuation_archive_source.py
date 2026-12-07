"""Use inherited pricing and scenario adjustments on scoped synthetic inputs."""
from collections.abc import Mapping
from decimal import Decimal
from math import isfinite
from subprocess import SubprocessError
from time import perf_counter

from pattern_discovery.pricing_clock import delayed_marks, value
from phase1.data import BAR
from phase1.scan import leg_prices
from practical_selection import pricing_settings
from practical_valuation import POLICY, order, valuations
from realistic_exit.policy import adjust_debit, prepare
from run_mr013_market import digest
from valuation_archive_prototype import LINEAGE, encode, schedule
from valuation_archive_schema import REASONS, VERSION

SCOPE = "MR036/synthetic"
SIGNED = {"PUT": -1, "CALL": 1}
IDENTITY = (*LINEAGE, "constructionConfigurationHash", "schemaVersion")


def key(data):
    return digest(encode(data))


def number(value):
    if value is None:
        return None
    if not isfinite(value):
        raise ValueError("nonfinite modeled number")
    return format(Decimal(repr(value)), "f")


def positive(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


class BatchFailure(Exception):
    pass


class CaptureCalculator:
    """Keep the calculator requests and responses before spread-level reduction."""
    def __init__(self, calculator):
        self.calculator = calculator
        self.requests = {}
        self.elapsed = 0.
        self.failure = None

    def price(self, requests, opened, close):
        start = perf_counter()
        try:
            values = self.calculator.price(requests, opened, close)
        except (ValueError, TypeError, UnicodeError) as failure:
            self.failure = "CALCULATOR_RESPONSE_FAILURE"
            self.requests = {r: None for r in requests}
            raise BatchFailure(self.failure) from failure
        except (OSError, SubprocessError) as failure:
            self.failure = "CALCULATOR_REQUEST_FAILURE"
            self.requests = {r: None for r in requests}
            raise BatchFailure(self.failure) from failure
        finally:
            self.elapsed += perf_counter() - start
        if not isinstance(values, Mapping) or set(values) != set(requests) or any(
                type(v) not in (float, int) or not isfinite(v) or v < 0 for v in values.values()):
            self.failure = "CALCULATOR_RESPONSE_FAILURE"
            self.requests = {r: None for r in requests}
            raise BatchFailure(self.failure)
        self.requests = values
        return values


def close_inputs(row, stamp, at, delay):
    """Return the normalized original input and only verified missingness flags."""
    reasons = set()
    if row is None:
        return None, {"UNKNOWN"}
    candle = row.get("candle")
    if candle is None:
        reasons.add("SPX_ABSENT" if row.get("spx_status") == "absent" else "UNKNOWN")
    elif not positive(candle.get("spx")):
        reasons.add("SPX_INVALID")
        candle = None
    vix = row.get("vix")
    if vix is None or row.get("vix_status") not in (None, "available", "accepted"):
        status = {"absent": "VIX_ABSENT", "non_numeric": "VIX_NON_NUMERIC",
                  "rejected": "VIX_REJECTED", "not_released": "VIX_NOT_AVAILABLE_AT_CLOCK"}
        reasons.add(status.get(row.get("vix_status"), "UNKNOWN"))
        vix = None
    elif not positive(vix):
        reasons.add("VIX_REJECTED" if type(vix) in (int, float) else "VIX_NON_NUMERIC")
        vix = None
    if row.get("at") != at:
        reasons.add("TIMESTAMP_ALIGNMENT_FAILURE")
        return None, reasons
    if vix is not None:
        observed, released = row.get("vix_stamp"), row.get("vix_at")
        if type(observed) is not int or type(released) is not int or observed != stamp or released < observed:
            reasons.add("TIMESTAMP_ALIGNMENT_FAILURE")
            vix = None
        elif released > at:
            reasons.add("VIX_NOT_AVAILABLE_AT_CLOCK")
            vix = None
        elif released != stamp + delay:
            reasons.add("TIMESTAMP_ALIGNMENT_FAILURE")
            vix = None
    return {"at": at, "candle": candle, "vix": vix, "vix_status": row.get("vix_status", "unconfirmed")}, reasons


def valid_interval(candle):
    return bool(candle and all(positive(candle.get(k)) for k in ("low", "high"))
                and candle["low"] <= candle["spx"] <= candle["high"])


def position_definition(p, phase, source, model, config_hash, reference):
    settings = pricing_settings(phase)
    width, raw = p["width"], p["raw_credit"]
    entry = []
    for scenario, params in settings.items():
        credit, _ = prepare([(p["entry"], p["nominal"], raw, None, None)], params, width,
                            phase["quality"]["maximum_observation_gap_minutes"] * 60, phase["contract_multiplier"])
        if credit is None or credit != p[scenario + "_credit"]:
            raise ValueError("selected scenario entry credit differs from the inherited adjustment")
        entry.append({"scenarioId": scenario, "adjustedEntryCredit": number(credit),
                      "entryPriceFactor": number(params["entry_factor"]),
                      "entryExecutionSlippage": number(params["slippage_points"]),
                      "transactionCostConfiguration": {"id": scenario, "roundTripCost": number(params["round_trip_cost"]),
                                                       "currency": "USD", "costBasis": "per_spread_round_trip"},
                      "numericPrecision": "legacy_binary64_roundtrip"})
    if p["method"] != "PCV2" or width != 10 or not 1 <= p["baseline_credit"] <= 1.20:
        raise ValueError("selected PCV2 position violates the inherited construction contract")
    # Same payload as unconstrained_selection.select, whose authenticated identity is passed unchanged.
    payload = {k: v for k, v in p.items() if k != "position_id"}
    if p["position_id"] != "MR019-S01/PCV2/" + key(payload) or p["schema"] != "PCV2/1":
        raise ValueError("selected PCV2 identity differs from its source payload")
    sign = SIGNED[p["side"]]
    distance = Decimal(number(p["short"])) - Decimal(number(p["spot"]))
    if sign * distance <= 0 or sign * (p["long"] - p["short"]) != width or float(sign * distance) != p["distance"]:
        raise ValueError("invalid fixed strike geometry")
    identity = {"schemaVersion": VERSION, "positionId": p["position_id"], "sourceDataVersion": source,
                "pricingModelVersion": model, "pricingModelConfigurationHash": config_hash,
                "constructionConfigurationHash": p["configuration_hash"]}
    return identity | {"archiveIdentity": key(identity), "sessionDate": p["day"], "instrument": "SPX",
                       "expirationDate": p["day"], "side": p["side"], "entryObservationTime": p["nominal"],
                       "entryAvailableAt": p["entry"], "entrySpot": number(p["spot"]),
                       "shortStrike": number(p["short"]), "longStrike": number(p["long"]), "spreadWidth": number(width),
                       "quantity": 1, "contractMultiplier": phase["contract_multiplier"],
                       "initialShortStrikeDistance": format(sign * distance, "f"), "constructionPolicyId": "PCV2",
                       "rawEntryCredit": number(raw), "entryScenarioRecords": entry, "definitionSourceReferences": [reference]}


def build(p, grid, calculator, phase, opened, close, lineage):
    """Return archive material, trusted schedule and comparator raw path. No exit inputs."""
    if lineage["scope"] != SCOPE or not p["day"].startswith("2000-"):
        raise ValueError("MR036 generator is enabled only for the registered synthetic fixture namespace")
    delay = phase["indicator_capture_delay_seconds"]
    clocks = schedule(p["entry"], close, delay)
    settings = pricing_settings(phase)
    if {s: (q["entry_factor"], q["exit_factor"], q["slippage_points"], q["round_trip_cost"], q["iv_factor"])
        for s, q in settings.items()} != {"baseline": (1., 1., .025, 2., 1.),
                                          "conservative": (.8, 1.2, .05, 4., 1.)}:
        raise ValueError("unexpected original scenario settings")
    source = key([[t, row] for t, row in sorted(grid.items())])
    reference = {"sourceId": "synthetic-grid", "sha256": source, "key": str(p["nominal"])}
    model_config = key({"lineage": lineage, "phase": phase})
    definition = position_definition(p, phase, source, lineage["model"], model_config, reference)
    cleaned, reasons = {}, {}
    for at in clocks:
        stamp = at - delay
        row, flags = close_inputs(grid.get(stamp), stamp, at, delay)
        if row:
            cleaned[stamp] = row
        reasons[stamp] = flags
    marks, _ = delayed_marks(cleaned, 0, delay, clocks[-1])
    interval_ok = lambda stamp: valid_interval(cleaned[stamp]["candle"])
    capture = CaptureCalculator(calculator)
    raw = []
    if p["nominal"] in marks:
        try:
            raw = valuations(cleaned, marks, [p], capture, opened, close,
                             interval_available=interval_ok)[p["position_id"]]
        except BatchFailure:
            pass
    funded_entry = bool(raw)
    if funded_entry and raw[0][2] != p["raw_credit"]:
        raise ValueError("unchanged raw pricing does not reproduce exact selected credit")
    prices = capture.requests
    raw_by_stamp = {row[1]: row for row in raw}
    records = []
    for at in clocks:
        stamp = at - delay
        mark, prior = marks.get(stamp), marks.get(stamp - BAR)
        slot = cleaned.get(stamp, {})
        current = raw_by_stamp.get(stamp)
        flags = reasons[stamp].copy()
        exempt = at in (clocks[0], clocks[-1])
        candle = slot.get("candle")
        if at != clocks[0] and not prior:
            flags.add("PREVIOUS_PRICING_CLOCK_UNAVAILABLE")
        if at != clocks[0] and not valid_interval(candle):
            flags.add("REQUIRED_INTERVAL_INPUT_MISSING")
        if mark and capture.failure:
            flags.add(capture.failure)
        if current is None and not flags:
            flags.add("RAW_VALUATION_UNSUPPORTED")
        record = make_record(definition, p, at, stamp, close, current, mark, prior, candle,
                             exempt, flags, prices, settings, reference, delay, slot.get('vix'))
        records.append(record)
    ledger = {key(r): {"request": list(r), "response": number(v)} for r, v in prices.items()}
    return definition, records, {"lineage": lineage, "phase": phase, "requests": ledger,
                                 "selectedPosition": p,
                                 "sourceObservations": [[t, row] for t, row in sorted(grid.items())]}, raw, capture.elapsed


def make_record(definition, p, at, stamp, close, current, mark, prior, candle, exempt,
                flags, prices, settings, reference, delay, accepted_vix):
    requests = {}
    scenario_bounds = []
    interval_supported = bool(current and current[3] is not None)
    close_debit = current[2] if current else None
    short = long = raw_high = raw_low = None
    if current:
        short, long = leg_prices(prices, mark, p["short"], p["long"], p["side"], 1.)
        requests["close"] = [key(mark.request(strike, p["side"], 1.)) for strike in (p["short"], p["long"])]
    if interval_supported:
        raw_high, raw_low = (value(mark, order(p), prices, candle[k], prior.vix) for k in ("high", "low"))
        if sorted((raw_high, raw_low)) != list(current[3:]):
            raise ValueError("captured named extremes differ from the original spread bounds")
        for k in ("high", "low"):
            requests[k] = [key(mark.request(strike, p["side"], 1., candle[k], prior.vix))
                           for strike in (p["short"], p["long"])]
        scenario_bounds = [{"scenarioId": s, "adjustedDebitAtHigh": number(adjust_debit(raw_high, cfg, p["width"])),
                            "adjustedDebitAtLow": number(adjust_debit(raw_low, cfg, p["width"]))}
                           for s, cfg in settings.items()]
    references = [reference | {"key": str(stamp)}] if candle or mark else []
    interval = {"status": "SUPPORTED" if interval_supported else "NOT_REQUIRED" if exempt else "MISSING",
                "policyExempt": exempt, "rawDebitAtHigh": number(raw_high), "rawDebitAtLow": number(raw_low),
                "pricingVixValue": number(prior.vix) if interval_supported else None,
                "pricingVixObservationTime": prior.stamp if interval_supported else None,
                "pricingVixAvailableAt": prior.at if interval_supported else None,
                "scenarioBounds": scenario_bounds,
                "sourceObservationReferences": [*references, reference | {"key": str(prior.stamp)}]
                if interval_supported else []}
    ordered = [r for r in REASONS if r in flags]
    return {f: definition[f] for f in (*IDENTITY, "archiveIdentity")} | {
        "observationTime": stamp, "availableAt": at, "elapsedSeconds": at - p["entry"],
        "underlyingClose": number(candle["spx"]) if candle else None,
        "underlyingHigh": number(candle["high"]) if valid_interval(candle) else None,
        "underlyingLow": number(candle["low"]) if valid_interval(candle) else None,
        "underlyingIntervalStart": stamp - BAR if valid_interval(candle) else None,
        "underlyingIntervalEnd": stamp if valid_interval(candle) else None,
        "vixValue": number(accepted_vix), "vixObservationTime": stamp if accepted_vix is not None else None,
        "vixAvailableAt": stamp + delay if accepted_vix is not None else None, "remainingTimeToExpiration": close - stamp,
        "remainingShortStrikeDistance": number(SIGNED[p["side"]] * (p["short"] - candle["spx"])) if candle else None,
        "rawShortOptionValue": number(short), "rawLongOptionValue": number(long), "rawSpreadDebit": number(close_debit),
        "scenarioValuations": [{"scenarioId": s, "adjustedLiquidationDebit":
                               number(adjust_debit(close_debit, cfg, p["width"])) if current else None,
                               "appliedExitPriceFactor": number(cfg["exit_factor"]),
                               "appliedExecutionSlippage": number(cfg["slippage_points"]),
                               "clippingSemantics": "clip_adjusted_to_0_width",
                               "valuationSupportStatus": "SUPPORTED" if current else "MISSING"}
                              for s, cfg in settings.items()],
        "intervalValuationSupport": interval,
        "valuationStatus": "MISSING" if not current else "PARTIAL" if interval["status"] == "MISSING" else "SUPPORTED",
        "missingReasonCodes": ordered, "primaryMissingReason": ordered[0] if ordered else None,
        "pricingRequests": requests, "sourceObservationReferences": references}
