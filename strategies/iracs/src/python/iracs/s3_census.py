"""IR011-S3-C per-date census processing and deterministic aggregation.

``process_day`` runs inside one fresh confined worker per decision date. It derives that date's normalized risk
records through the broker (the only reader), runs the 26 registered variants on those records and returns a
JSON-safe daily result. ``aggregate_days`` runs afterwards in the trusted coordinator, with no value access: it
rebuilds the policy inputs from the persisted normalized records, recomputes every decision, requires byte-equality
with the worker's own decisions, seals the decisions and builds the outcome-free census report.
"""

from __future__ import annotations

from collections import Counter
from hashlib import sha256
from types import SimpleNamespace
from typing import Any, Iterable, Mapping

from .s3_broker import Broker, IntegrityError, canonical
from .s3_normalized import MODEL_IDS, derive_record, forecast_rows_by_key, geometry_by_key, support_digests
from .s3_runner import (PREDICTORS, _variant_supported, census_report, clock_state, exact_quantile_capability, guard_status)
from .seqdecision_evaluation import decision_record_dict, seal_decisions
from .seqdecision_policy import CLOCKS, VARIANTS, DayInput, evaluate_variant

DAY_SCHEMA = "IRACS-IR011-S3-C-DAILY-RESULT-0.1"


def decision_rows(day_input: DayInput) -> tuple[list, dict[str, bool], list[dict]]:
    decisions = [evaluate_variant(v, day_input) for v in VARIANTS]
    flags = {v.id: _variant_supported(v, day_input) for v in VARIANTS}
    return decisions, flags, [decision_record_dict(d, flags[d.variant_id]) for d in decisions]


def process_day(broker: Broker, day: str, calendar: tuple[str, ...], binding: Mapping[str, str],
                capability: Mapping[str, bool]) -> dict[str, Any]:
    ctx = broker.begin_decision(day)
    forecast_cap, geometry_cap = broker.capability("forecast"), broker.capability("geometry")
    value_cap = broker.capability("values")
    forecast = forecast_rows_by_key(forecast_cap.read_forecast_day(ctx), day, binding)
    support_cache = {day: support_digests(forecast_cap.read_support_day(ctx, day), day)}
    earlier = sorted({e for row in forecast.values() for (e, _m, _d) in row["selected"]})
    for e in earlier:
        support_cache[e] = support_digests(forecast_cap.read_support_day(ctx, e), e)
    geometry = geometry_by_key(geometry_cap.read_geometry_day(ctx), day)
    records, states = [], {}
    for (clock, side, predictor), row in sorted(forecast.items()):
        record = derive_record(ctx=ctx, clock=clock, side=side, predictor=predictor, row=row,
                               geometry=geometry[(clock, side)], support_today=support_cache[day][clock],
                               support_cache=support_cache, forecast_cap=forecast_cap, value_cap=value_cap,
                               binding=binding, quantile_capable=capability[predictor])
        records.append(record)
        states[(clock, side, predictor)] = clock_state(record, geometry[(clock, side)], capability[predictor])
    _decisions, _flags, decision_dicts = decision_rows(DayInput(day, calendar, states, dict(capability)))
    geometry_rows = [dict(v) for (_c, _s), v in sorted(geometry.items())]
    body = {"schema": DAY_SCHEMA, "day": day, "records": records, "geometry": geometry_rows,
            "decisions": decision_dicts, "earlier_dates_read": earlier,
            "excluded_forecast_rows": broker.excluded_forecast_rows,
            "source_representation": dict(sorted(broker.representation_tally.items())), "access_log": broker.access_log}
    body["day_sha256"] = sha256(canonical({k: v for k, v in body.items()})).hexdigest()
    return body


def aggregate_days(days: Iterable[Mapping[str, Any]], calendar: tuple[str, ...], manifest: Mapping[str, Any],
                   protocol_core_hash: str, registration_hash: str, guards: Mapping[str, Any],
                   expected: Mapping[str, Any]) -> dict[str, Any]:
    days = list(days)
    if [d["day"] for d in days] != list(calendar):
        raise IntegrityError("daily results do not cover the registered calendar in order")
    capability = exact_quantile_capability(manifest)
    day_inputs, decisions, records, flags, log = [], [], [], {}, []
    for body in days:
        check = dict(body)
        stored = check.pop("day_sha256")
        if sha256(canonical(check)).hexdigest() != stored:
            raise IntegrityError(f"daily result {body['day']} does not match its identity")
        geometry = {(g["minute"], g["side"]): g for g in body["geometry"]}
        states = {(r["clock"], r["side"], r["predictor"]): clock_state(r, geometry[(r["clock"], r["side"])], capability[r["predictor"]])
                  for r in body["records"]}
        item = DayInput(body["day"], calendar, states, dict(capability))
        day_decisions, day_flags, dicts = decision_rows(item)
        if canonical(dicts) != canonical(body["decisions"]):
            raise IntegrityError(f"worker decisions for {body['day']} differ from the aggregator recomputation")
        day_inputs.append(item)
        decisions += day_decisions
        flags.update({(body["day"], vid): f for vid, f in day_flags.items()})
        records += body["records"]
        log += [dict(e, worker_day=body["day"]) for e in body["access_log"]]
    bundle = seal_decisions(calendar, decisions, protocol_core_hash, registration_hash, support_flags=flags)
    report = census_report(day_inputs, decisions, flags, records, bundle, guards, SimpleNamespace(access_log=log),
                           expected, capability)
    report["tier"] = manifest.get("tier")
    report["architecture"] = "TRUSTED_COORDINATOR_AND_ONE_CONFINED_WORKER_PER_DECISION_DATE"
    report["worker_days"] = len(days)
    report["excluded_forecast_rows_total"] = sum(d["excluded_forecast_rows"] for d in days)
    tally: Counter = Counter()
    per_day = {}
    for d in days:
        tally.update(d["source_representation"])
        forms = {k.split("_")[1] for k in d["source_representation"] if k.startswith(("selected_side", "selected_digest"))}
        per_day[d["day"]] = sorted(forms)
    report["source_representation"] = {
        "totals": dict(sorted(tally.items())),
        "dates_side_only": [k for k, v in per_day.items() if v == ["side"]], "dates_digest_only": [k for k, v in per_day.items() if v == ["digest"]],
        "dates_mixed": [k for k, v in per_day.items() if len(v) > 1], "dates_without_selected_paths": [k for k, v in per_day.items() if not v]}
    return {"result": report, "decision_bundle": bundle, "records": records, "access_log": log, "day_inputs": day_inputs,
            "decisions": decisions, "flags": flags}


def guards_from_projection(projection: Mapping[str, Any]) -> dict[str, dict[str, str]]:
    """Owner-accepted sealed D02 projection to the runner's guard cells (PCS_H15 becomes PCS:H15). The raw D02 source is never opened."""
    models = projection["models"]
    return guard_status({m: {c.replace("_", ":"): st for c, st in entry["cells"].items()} for m, entry in models.items()})


def write_outputs(agg: Mapping[str, Any], staging_log: list, outdir) -> None:
    """Exclusive-create persistence of the census outputs (the complete audit log and staging log are retained)."""
    from pathlib import Path
    out = Path(outdir)
    for name, data in (("census-result.json", canonical(agg["result"])), ("decision-seal.json", agg["decision_bundle"]["payload_bytes"]),
                       ("normalized-records.jsonl", b"".join(canonical(r) + b"\n" for r in agg["records"])),
                       ("access-audit-log.jsonl", b"".join(canonical(e) + b"\n" for e in agg["access_log"])),
                       ("staging-log.json", canonical(staging_log))):
        with open(out / name, "xb") as handle:
            handle.write(data)
