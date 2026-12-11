"""IR011-S3 dedicated outcome-free census runner (S3-B1: synthetic artifacts only).

Not ``run_synthetic``. This module has no outcome argument, classifies nothing as SAFE or UNSAFE and
computes no yield, bootstrap, interval or verdict. It joins forecast, support and geometry records,
derives causal normalized risk records through the broker, runs the 26 registered variants, seals the
decisions and reports outcome-free census counts.
"""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from typing import Any, Mapping

from .s3_broker import Broker, IntegrityError, canonical
from .s3_normalized import (EXACT_Q_DECISION_USE, MODEL_IDS, derive_record, forecast_rows_by_key,
                            geometry_by_key, support_digests)
from .s3_receipts import CENSUS, STRUCTURAL, validate_receipt
from .seqdecision_evaluation import seal_decisions
from .seqdecision_inputs import ClockState, NeighborIdentity, adapt_clock_state
from .seqdecision_policy import CLOCKS, VARIANTS, DayInput, evaluate_variant, gate_admissible

SCHEMA = "IRACS-IR011-S3-OUTCOME-FREE-CENSUS-RESULT-0.1"
PREDICTORS = ("R0", "REF", "RALL")
GATES = ("AD1", "AD2", "NS1", "NS2")
GUARD_CELLS = tuple(f"{s}:H{h}" for s in ("PCS", "CCS") for h in (15, 30, 60, 120))
GUARD_STATUSES = frozenset({"ADEQUATE", "INADEQUATE", "UNRESOLVED", "NOT_RECORDED"})
GUARD_MODELS = ("R0", "REF", "REF-ALL")


def calendar_hash(ordered_dates) -> str:
    """Same definition as the registered SD-HASH calendar identity (checked against it in the tests)."""
    dates = tuple(ordered_dates)
    if not dates or dates != tuple(sorted(set(dates))):
        raise IntegrityError("calendar must be nonempty, unique, and ascending")
    return sha256(("\n".join(dates) + "\n").encode("utf-8")).hexdigest()


def guard_status(data: Mapping[str, Any] | None) -> dict[str, dict[str, str]]:
    """Recorded cells only. Missing cells are NOT_RECORDED; no model inherits another model's status."""
    out = {m: {c: "NOT_RECORDED" for c in GUARD_CELLS} for m in GUARD_MODELS}
    for model, cells in (data or {}).items():
        if model not in out or type(cells) is not dict:
            raise IntegrityError("guard status names an unregistered model or malformed cells")
        for cell, status in cells.items():
            if cell not in GUARD_CELLS or status not in GUARD_STATUSES:
                raise IntegrityError("guard status cell or value is not registered")
            out[model][cell] = status
    return out


def clock_state(record: Mapping[str, Any], geometry: Mapping[str, Any]) -> ClockState:
    session_valid = bool(record["sessionValid"])
    geo = {"session_valid": session_valid, "state": geometry["state"],
           "spot": geometry["spot"], "ISD": geometry["ISD"]}
    status = record["normalizedEstimateStatus"]
    if status == "ESTIMATED" and geometry["state"] != "VALID":
        return ClockState(record["day"], record["clock"], record["side"], record["predictor"], session_valid,
                          geometry["state"], None, None, status, None, bool(record["causalAvailable"]),
                          record["n"], None, {}, {}, tuple(
                              NeighborIdentity(i["date"], i["clock"], i["inputDigest"])
                              for i in record["selectedPathIdentities"]), False)
    prediction = {"normalizedEstimateStatus": status, "reason": record["reasonCode"], "n": record["n"],
                  "J": record["J"], "marginalPassingCounts": {int(h): v for h, v in record["marginalPassingCounts"].items()},
                  "quantilesBp": {},  # exact Q is not a decision input until SD-STA-1 is amended (D2)
                  "selectedPathIdentities": record["selectedPathIdentities"],
                  "causalAvailable": bool(record["causalAvailable"])}
    if geometry["state"] != "VALID":
        geo["spot"] = geo["ISD"] = None
    return adapt_clock_state(day=record["day"], clock=record["clock"], side=record["side"],
                             predictor=record["predictor"], geometry=geo, prediction=prediction)


def _variant_supported(variant, day_input: DayInput) -> bool:
    if variant.predictor is None:
        if variant.family != "P1":
            return False
        return any(s.geometry_valid for (c, _sd, _m), s in day_input.states.items() if c == str(variant.setting))
    return any(s.causal_available and s.geometry_valid for (_c, _sd, m), s in day_input.states.items()
               if m == variant.predictor)


def run_census(*, root: str | Path, manifest: Mapping[str, Any], census_receipt: Mapping[str, Any],
               structural_receipt: Mapping[str, Any], registration: Mapping[str, Any],
               expected: Mapping[str, Any], binding: Mapping[str, str]) -> dict[str, Any]:
    """Execute the outcome-free census. Returns the result plus the sealed bundle and derived records."""
    structural_grants = validate_receipt(structural_receipt, STRUCTURAL, expected)
    structural_id = structural_receipt["receipt_identity_sha256"]
    grants = validate_receipt(census_receipt, CENSUS, expected, structural_identity=structural_id)
    if census_receipt["bindings"]["artifact_manifest_sha256"] != manifest.get("manifest_sha256"):
        raise IntegrityError("receipt manifest identity differs from the supplied manifest")
    if census_receipt["bindings"]["calendar_hash"] != calendar_hash(manifest["calendar"]) or \
            structural_receipt["bindings"]["calendar_hash"] != census_receipt["bindings"]["calendar_hash"]:
        raise IntegrityError("receipt calendar identity differs from the manifest calendar")
    broker = Broker(root, manifest, grants | (structural_grants & {"GUARD_STATUS"}))
    forecast_cap, geometry_cap = broker.capability("forecast"), broker.capability("geometry")
    value_cap = broker.capability("values")
    guards = guard_status(broker.capability("guard").read_status_cells()) if "GUARD_STATUS" in grants else \
        guard_status(None)
    calendar = tuple(manifest["calendar"])
    support_cache: dict[str, dict] = {}
    day_inputs, records = [], []
    for day in calendar:
        ctx = broker.begin_decision(day)
        forecast = forecast_rows_by_key(forecast_cap.read_forecast_day(ctx), day, binding)
        support_cache[day] = support_digests(forecast_cap.read_support_day(ctx, day), day)
        geometry = geometry_by_key(geometry_cap.read_geometry_day(ctx), day)
        states = {}
        for (clock, side, predictor), row in sorted(forecast.items()):
            record = derive_record(ctx=ctx, clock=clock, side=side, predictor=predictor, row=row,
                                   geometry=geometry[(clock, side)], support_today=support_cache[day][clock],
                                   support_cache=support_cache, forecast_cap=forecast_cap, value_cap=value_cap)
            records.append(record)
            states[(clock, side, predictor)] = clock_state(record, geometry[(clock, side)])
        day_inputs.append(DayInput(day, calendar, states, {m: EXACT_Q_DECISION_USE for m in PREDICTORS}))
    decisions = [evaluate_variant(v, item) for item in day_inputs for v in VARIANTS]
    flags = {(item.day, v.id): _variant_supported(v, item) for item in day_inputs for v in VARIANTS}
    bundle = seal_decisions(calendar, decisions, registration["protocol_core_hash"],
                            census_receipt["bindings"]["registration_hash"], support_flags=flags)
    result = census_report(day_inputs, decisions, flags, records, bundle, guards, broker, expected)
    return {"result": result, "decision_bundle": bundle, "records": records}


def census_report(day_inputs, decisions, flags, records, bundle, guards, broker, expected) -> dict[str, Any]:
    taxonomy: dict[str, Counter] = {p: Counter() for p in PREDICTORS}
    gate_counts: dict[str, dict] = {}
    for item in day_inputs:
        for (clock, side, predictor), state in item.states.items():
            taxonomy[predictor][state.taxonomy_state or "AVAILABLE"] += 1
            if state.taxonomy_state is None:
                for gate in GATES:
                    cell = gate_counts.setdefault(f"{predictor}|{gate}|{side}", {"estimated": 0, "admissible": 0})
                    cell["estimated"] += 1
                    cell["admissible"] += int(gate_admissible(state, gate))
    variants: dict[str, dict] = {}
    for d in decisions:
        v = variants.setdefault(d.variant_id, {"actions": Counter(), "entry_clock": Counter(),
                                               "entry_side": Counter(), "conflict_waits": 0,
                                               "dates_with_wait": 0, "evolution": Counter(),
                                               "not_evaluable_reasons": Counter()})
        v["actions"][d.action] += 1
        v["conflict_waits"] += d.conflict_waits
        v["dates_with_wait"] += int(d.conflict_waits > 0)
        if d.action == "ENTER":
            v["entry_clock"][d.clock] += 1
            v["entry_side"][d.side] += 1
        if d.action == "NOT_EVALUABLE":
            v["not_evaluable_reasons"][str(d.reason)] += 1
        for item in d.evolution:
            v["evolution"][f"{item.get('status')}|{item.get('reason')}"] += 1
    supported = {vid: sum(flag for (day, v), flag in flags.items() if v == vid) for vid in sorted({v for _d, v in flags})}
    common = sum(all(any(s.causal_available and s.geometry_valid for (_c, _sd, m), s in item.states.items() if m == p)
                     for p in PREDICTORS) for item in day_inputs)
    chain = sha256(b"".join(r["record_sha256"].encode() + b"\n" for r in records)).hexdigest()
    log = broker.access_log
    return {
        "schema": SCHEMA, "phase": "OUTCOME_FREE_CENSUS", "tier": expected.get("artifact_tier"),
        "dates": len(day_inputs), "variants": len(VARIANTS), "predictors": list(PREDICTORS),
        "normalized_record_count": len(records), "normalized_record_chain_sha256": chain,
        "decision_seal_sha256": bundle["payload_sha256"], "decision_record_count": len(bundle["body"]["records"]),
        "predictor_taxonomy_counts": {p: dict(sorted(c.items())) for p, c in taxonomy.items()},
        "gate_admissibility": dict(sorted(gate_counts.items())),
        "supported_dates_by_variant": supported, "common_supported_dates_all_predictors": common,
        "variant_reports": {k: {kk: (dict(sorted(vv.items())) if isinstance(vv, Counter) else vv)
                                for kk, vv in v.items()} for k, v in sorted(variants.items())},
        "guard_status_recorded": guards,
        "exact_quantile_decision_use": EXACT_Q_DECISION_USE,
        "access_log_sha256": sha256(canonical(log)).hexdigest(), "access_log_entries": len(log),
        "outcome_fields_opened": False, "evaluation_artifacts_opened": False,
        "safe_unsafe_classified": False, "bootstrap_run": False, "scoring_started": False,
    }


def write_census_outputs(run: Mapping[str, Any], outdir: str | Path) -> None:
    """Exclusive-create writes; refuses to overwrite."""
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=False)
    for name, data in (("census-result.json", canonical(run["result"])),
                       ("decision-seal.json", run["decision_bundle"]["payload_bytes"]),
                       ("normalized-records.jsonl", b"".join(canonical(r) for r in run["records"]))):
        with open(out / name, "xb") as handle:
            handle.write(data)
