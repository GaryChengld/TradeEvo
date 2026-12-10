"""Production-schema invented inputs shared by C-S3 evaluator tests and runner."""
from datetime import date, timedelta
from hashlib import sha256

from iracs.artifacts import canonical
from iracs.package_c import GEOMETRY_SCHEMA, LIMITS
from iracs.package_c_evaluator import (BUNDLE_SCHEMA, CS2_SEAL,
                                       IR010_D02_REPORT,
                                       IR010_INVENTORY_SHA256,
                                       IR010_PREDICTION_SEAL)
from iracs.risk_values import rank

MODELS = ("R0", "REF", "REF-ALL", "R1", "R2")
SIDES = ("PCS", "CCS")
HORIZONS = tuple(LIMITS)
LEVELS = (50, 80, 90)
CONFIG_ID = "5" * 64
PRICER_ID = "6" * 64


def _sha(value):
    return sha256(value).hexdigest()


def synthetic_bundles(days=112):
    """Make 112 dates x 24 clocks x 2 sides in IR010/C-S2 row formats."""
    start = date(2026, 7, 1)
    dates = [(start + timedelta(days=i)).isoformat() for i in range(days)]
    all_bundles, all_geometry = {}, {}
    for condition in ("PRIMARY", "DELAY5"):
        contract = "IRACS-DATA-0.2" if condition == "PRIMARY" else "IRACS-DATA-0.2-DELAY5"
        isd = "10" if condition == "PRIMARY" else "12"
        support_rows, value_rows, forecast_rows, geometry_rows = [], [], [], []
        values, digests, row_artifact = {}, {}, {}
        for di, day in enumerate(dates):
            for ci, minute in enumerate(range(600, 720, 5)):
                input_digest = _sha(f"support|{condition}|{day}|{minute}".encode())
                digests[day, minute] = input_digest
                support_rows.append({"schema": "IRACS-FEATURES-0.4", "day": day, "minute": minute,
                                     "contract": contract, "inputDigest": input_digest,
                                     "opening_complete": di % 4 != 0,
                                     "history_complete": di >= 30})
                source = _sha(f"source|{condition}|{day}|{minute}".encode())
                joint = _sha(canonical(["IRACS-RISK-VALUES-0.1", day, minute, contract, source]))
                mode = (di + ci) % 13 if di >= 30 else 2
                is_false = di % 2 == 1
                base = ["4", "6", "9", "12"] if is_false else ["1", "2", "4", "6"]
                if mode == 0:
                    base = ["1", "2", "4", "6"]
                if mode == 0:
                    states = ["COMPLETE", "COMPLETE", "COMPLETE", "PARTIAL"]
                elif mode == 1:
                    states = ["COMPLETE", "COMPLETE", "PARTIAL", "PARTIAL"]
                else:
                    states = ["COMPLETE"] * 4
                horizon_rows = {}
                for hi, horizon in enumerate(HORIZONS):
                    complete = states[hi] == "COMPLETE"
                    observed = base[hi]
                    if mode == 0 and hi == 3:
                        observed = "8"  # partial, not a proven breach
                    if mode == 1 and hi >= 2:
                        observed = "9"  # proven breach at H60 despite partial path
                    hrow = {"state": states[hi], "end": minute + (15, 30, 60, 120)[hi],
                            "missing": [] if complete else [minute + (15, 30, 60, 120)[hi]],
                            "expected": (3, 6, 12, 24)[hi],
                            "valid": (3, 6, 12, 24)[hi] if complete else (2, 5, 11, 23)[hi],
                            "observedMae": observed,
                            "mae": observed if complete else None,
                            "bp": format(float(observed) * 2, ".1f") if complete else None,
                            "timeToMae": 5 if complete else None}
                    horizon_rows[horizon] = hrow
                value_row = {"schema": "IRACS-RISK-VALUES-0.1", "day": day, "minute": minute,
                             "side": None, "joint": joint, "contract": contract,
                             "source": source, "anchor": "5000", "anchor_status": "AVAILABLE",
                             "horizons": horizon_rows}
                for side in SIDES:
                    side_row = {**value_row, "side": side}
                    values[day, minute, side] = side_row
                    value_rows.append(side_row)
                    is_call = side == "CCS"
                    short = str(5000 + (int(isd) if is_call else -int(isd)))
                    long = str(5020 if is_call else 4980)
                    geometry_rows.append({"schema": GEOMETRY_SCHEMA, "day": day, "minute": minute,
                        "side": side, "sessionEligibility": "ELIGIBLE", "state": "VALID", "reason": None,
                        "spot": "5000", "shortStrike": short, "longStrike": long,
                        "shortPremium": "1.1", "longPremium": "0.1", "rawNetCredit": "1",
                        "normalizedCredit": "1", "boundaryNormalization": "NONE", "ISD": isd,
                        "targetDeviation": "0", "observationContract": contract,
                        "pricingConfigIdentity": "sha256:" + CONFIG_ID,
                        "pricerIdentity": "sha256:" + PRICER_ID})
        for di, day in enumerate(dates):
            for minute in range(600, 720, 5):
                prior_complete = [d for d in dates[:di]
                                  if all(values[d, minute, side]["horizons"][h]["state"] == "COMPLETE"
                                         for side in SIDES for h in HORIZONS)]
                selected_by_model = {
                    "R0": prior_complete[-30:], "REF": prior_complete[-30:],
                    "REF-ALL": prior_complete,
                }
                for side in SIDES:
                    for model in MODELS:
                        selected_days = selected_by_model.get(model, [])
                        supported = model in selected_by_model and len(selected_days) >= 30
                        selected = [[d, minute, digests[d, minute]] for d in selected_days]
                        quantiles = {}
                        for horizon in HORIZONS:
                            levels = {}
                            ranked = sorted(selected,
                                key=lambda selected_path: float(
                                    values[selected_path[0], minute, side]["horizons"][horizon]["bp"]))
                            for level in LEVELS:
                                k = rank(level, len(selected)) if supported else None
                                if supported and k <= len(ranked):
                                    selection = ranked[k-1]
                                    witness_path = values[selection[0], minute, side]
                                    hrow = witness_path["horizons"][horizon]
                                    levels[str(level)] = {"rank": k, "bp": hrow["bp"],
                                        "joint": witness_path["joint"], "path": selection,
                                        "mae": hrow["mae"], "anchor": witness_path["anchor"],
                                        "state": "SUPPORTED"}
                                else:
                                    levels[str(level)] = {"rank": k, "bp": None, "joint": None,
                                        "path": None, "mae": None, "anchor": None, "state": "UNKNOWN"}
                            quantiles[horizon] = levels
                        for di_side in (side,):
                            forecast_rows.append({"schema": "IRACS-PREDICTION-0.1", "day": day,
                                "minute": minute, "side": di_side, "model": model, "pool": "SHARED",
                                "profile": "B", "limit": "1.0", "n": len(selected),
                                "state": "SUPPORTED" if supported else "UNSUPPORTED",
                                "reason": None if supported else "INSUFFICIENT_COMPARABLE_DATES",
                                "comparable_dates": len(selected), "inputDigest": digests[day, minute],
                                "selected": selected if supported else [], "quantiles": quantiles})
        bindings = {kind: {day: _sha(canonical([condition, kind, day])) for day in dates}
                    for kind in ("forecast", "value", "support")}
        official = {side: {"aggregate": "ADEQUATE", "officialAggregate": "ADEQUATE",
                           **{h: "ADEQUATE" for h in HORIZONS}} for side in SIDES}
        all_bundles[condition] = {"schema": BUNDLE_SCHEMA, "runId": "PKC-C-S3-SYNTHETIC",
            "mode": "SYNTHETIC", "condition": condition,
            "predictionSeal": IR010_PREDICTION_SEAL,
            "predictionInventorySha256": IR010_INVENTORY_SHA256,
            "d02ReportIdentity": IR010_D02_REPORT, "cS2Seal": CS2_SEAL,
            "dates": dates, "artifactBindings": bindings,
            "forecastRows": forecast_rows, "valueRows": value_rows,
            "supportRows": support_rows, "officialP90Calibration": official}
        all_geometry[condition] = geometry_rows
    return all_bundles, all_geometry
