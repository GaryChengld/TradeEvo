"""IR011-S3-B2 structural inspection of the authorized non-value artifacts.

Everything here is metadata and field-availability work. The broker manifest built here lists forecast, support,
geometry, ledger control records and the registered D02 guard source. Value files are NOT in the inventory, so the
broker cannot read them; their sealed identities travel as ``value_metadata`` and are never opened or hashed (D10).
No quantile value, path, price, feature or value-row content is read into a report. Counts and identities only.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Mapping

from .s3_broker import (AccessDenied, Broker, IntegrityError, canonical, manifest_identity)
from .s3_normalized import PREDICTOR_MODEL
from .s3_reasons import REASON_MAP, reason_map_identity

SCHEMA = "IRACS-IR011-S3-B2-STRUCTURAL-INSPECTION-0.1"
MANIFEST_SCHEMA = "IRACS-IR011-S3-ARTIFACT-MANIFEST-0.3"
REGISTERED = {"pool": "SHARED", "profile": "B", "limit": "1.0", "models": ("R0", "REF", "REF-ALL")}
EXPECTED_CLOCKS, EXPECTED_SIDES = 24, ("CCS", "PCS")
EXPECTED_READY = ("R0", "R1", "R2", "REF", "REF-ALL")
WITNESS = ("rank", "path", "joint", "mae", "anchor", "bp", "state")
GATE_HORIZONS = ("H15", "H30", "H60", "H120")


def authorization_identity(preparation: Path, continuation: Path) -> dict[str, str]:
    """Integrity hash of the preserved owner authorization text. Not independent authentication of the owner."""
    parts = {"preparation": sha256(Path(preparation).read_bytes()).hexdigest(),
             "continuation": sha256(Path(continuation).read_bytes()).hexdigest()}
    return {**parts, "authorization_record_sha256": sha256(canonical(parts)).hexdigest()}


def _entries(files: Mapping[str, Any], role: str, day: str | None) -> dict[str, Any]:
    return {f["path"]: {"sha256": f["sha256"], "bytes": f["bytes"], "day": day, "role": role} for f in files}


def build_broker_manifest(candidate: Mapping[str, Any], geometry: Mapping[str, Any], control: Mapping[str, Any],
                          guard: Mapping[str, Any], declarations: Mapping[str, Any]) -> dict[str, Any]:
    """Structural manifest for the broker. ``candidate`` and ``geometry`` come from the sealed-metadata builders."""
    calendar = sorted(candidate["artifacts"]["forecast"])
    inventory: dict[str, dict] = {"forecast": {}, "support": {}, "geometry": {}, "control": {}, "guard": {}}
    for kind in ("forecast", "support"):
        for day, entry in candidate["artifacts"][kind].items():
            inventory[kind].update(_entries([entry["files"]["manifest"]], "manifest", day))
            inventory[kind].update(_entries([entry["files"]["records"]], "records", day))
    for day, entry in geometry["entries"].items():
        inventory["geometry"].update(_entries([entry["files"]["manifest"]], "manifest", day))
        inventory["geometry"].update(_entries([entry["files"]["records"]], "records", day))
    for rel, meta in control["files"].items():
        inventory["control"][rel] = {"sha256": meta["sha256"], "bytes": meta["bytes"], "day": meta["day"], "role": meta["role"]}
    for rel, meta in guard["files"].items():
        inventory["guard"][rel] = {"sha256": meta["sha256"], "bytes": meta["bytes"], "day": None, "role": meta["role"]}
    release_index = {d: {"lineage": candidate["pins"]["s4_input_manifest"]["sha256"],
                         "available_from": calendar[min(i + 1, len(calendar) - 1)]} for i, d in enumerate(calendar)}
    manifest = {
        "schema": MANIFEST_SCHEMA, "tier": "HISTORICAL", "scope": "STRUCTURAL_INSPECTION_NON_VALUE_ARTIFACTS_ONLY",
        "calendar": calendar, "calendar_sha256": candidate["calendar_sha256"],
        "roots": {"forecast": "inputs/IR010-001", "support": "inputs/IR009-S01-001/run", "geometry": "runs/PKC-C-S2-001",
                  "control": "inputs", "guard": "inputs/IR010-001"},
        "registered_lineage": candidate["pins"]["s4_input_manifest"]["sha256"], "release_index": release_index,
        "pins": candidate["pins"], "inventory": inventory,
        "lineage_expect": {d: {"value": candidate["artifacts"]["value"][d]["identity"],
                               "support": candidate["artifacts"]["support"][d]["identity"],
                               "forecast": candidate["artifacts"]["forecast"][d]["identity"]} for d in calendar},
        "value_metadata": {"policy": "SEALED_INVENTORY_IDENTITY_AND_SIZE_ONLY_NOT_OPENED_NOT_HASHED",
                           "files": {day: e["files"] for day, e in candidate["artifacts"]["value"].items()}},
        "geometry_inventory": {"status": geometry["status"], "canonical_sha256": sha256(canonical(geometry)).hexdigest(),
                               "inherited_identities": geometry["inherited_identities"]},
        "value_contract": declarations.get("value_contract"),
        "value_contract_status": declarations.get("value_contract_status"),
        "exact_quantile_capability": declarations["exact_quantile_capability"],
        "exact_quantile_capability_evidence": declarations["exact_quantile_capability_evidence"],
        "denied": ["values", "evaluation_other_than_registered_d02", "delay5", "ledger_open_decide_release_content_other_than_control"]}
    manifest["manifest_sha256"] = manifest_identity(manifest)
    return manifest


# ----------------------------------------------------------------------------------------------- inspection
def _key(row: Mapping[str, Any]) -> tuple:
    return (row["day"], row["minute"], row["side"], row["model"], row["pool"], row["profile"], row["limit"])


def inspect_structure(broker: Broker) -> dict[str, Any]:
    fields = broker.capability("fields")
    structural = broker.capability("structural")
    cal = broker._calendar
    findings: list[str] = []
    cov: dict[str, Any] = {"dates": len(cal), "calendar_first": cal[0], "calendar_last": cal[-1]}
    fc_rows = fc_dup = 0
    per_day_clocks: dict[str, set] = {}
    minutes_forecast, minutes_support, minutes_geometry = set(), set(), set()
    models, pools, profiles, limits, sides = Counter(), Counter(), Counter(), Counter(), Counter()
    reasons, states, ready_keys, ready_types, cells = Counter(), Counter(), Counter(), Counter(), defaultdict(Counter)
    selected_shapes: Counter = Counter()
    forecast_keys, support_digest, geometry_keys = set(), {}, {}
    join = Counter()
    ready_consistency = Counter()
    reason_unmapped = Counter()
    horizons: Counter = Counter()
    contracts, support_schema, geom_state = Counter(), Counter(), Counter()
    spot_fmt, isd_fmt = Counter(), Counter()
    minute_types = Counter()
    per_key_counts: Counter = Counter()
    rows_per_day = Counter()
    for day in cal:
        support = fields.read_projected("support", day)
        for r in support:
            minute_types[type(r["minute"]).__name__] += 1
            key = (r["day"], r["minute"])
            if r["day"] != day or key in support_digest:
                findings.append(f"support {day}: wrong day or duplicate clock {r['minute']}")
            support_digest[key] = r
            minutes_support.add(r["minute"])
            ready_keys[tuple(r["ready_keys"] or ())] += 1
            ready_types[tuple(r["ready_types"] or ())] += 1
            contracts[r["contract"]] += 1
            support_schema[r["schema"]] += 1
        rows_per_day[("support", len(support))] += 1
        geometry = fields.read_projected("geometry", day)
        for g in geometry:
            k = (g["day"], g["minute"], g["side"])
            if g["day"] != day or k in geometry_keys:
                findings.append(f"geometry {day}: wrong day or duplicate key {k}")
            geometry_keys[k] = g
            minutes_geometry.add(g["minute"])
            geom_state[(g["state"], g["reason"])] += 1
            spot_fmt[g["spot_format"]] += 1
            isd_fmt[g["ISD_format"]] += 1
        rows_per_day[("geometry", len(geometry))] += 1
        forecast = fields.read_projected("forecast", day)
        rows_per_day[("forecast", len(forecast))] += 1
        for r in forecast:
            fc_rows += 1
            k = _key(r)
            per_key_counts[k] += 1
            minutes_forecast.add(r["minute"])
            models[r["model"]] += 1
            pools[r["pool"]] += 1
            profiles[r["profile"]] += 1
            limits[r["limit"]] += 1
            sides[r["side"]] += 1
            states[(r["state"], r["reason"])] += 1
            selected_shapes[json.dumps(r["selected_shape"]["element_types"], sort_keys=True) if r["selected_shape"]["length"] else "empty"] += 1
            sup = support_digest.get((r["day"], r["minute"]))
            if sup is None:
                join["forecast_without_support"] += 1
            else:
                join["forecast_input_digest_equals_support" if r["inputDigest"] == sup["inputDigest"] else "forecast_input_digest_differs"] += 1
            if (r["day"], r["minute"], r["side"]) not in geometry_keys:
                join["forecast_without_geometry"] += 1
            else:
                join["forecast_with_geometry"] += 1
            in_registered = (r["pool"], r["profile"], r["limit"]) == (REGISTERED["pool"], REGISTERED["profile"], REGISTERED["limit"]) \
                and r["model"] in REGISTERED["models"]
            if in_registered:
                forecast_keys.add(k)
                n_selected = r["selected_shape"]["length"] or 0
                if r["state"] == "SUPPORTED":
                    expects_inputs = True
                    reason_ok = r["reason"] is None and n_selected > 0
                else:
                    mapped = REASON_MAP.get((r["state"], r["reason"]))
                    expects_inputs = mapped[1] if mapped else None
                    reason_ok = mapped is not None and n_selected == 0
                    if mapped is None:
                        reason_unmapped[f"{r['state']}/{r['reason']}"] += 1
                ready_consistency["reason_and_selection_consistent" if reason_ok else "reason_or_selection_inconsistent"] += 1
                if sup is not None and expects_inputs is not None:
                    ready_map = sup["ready"] or {}
                    inputs_available = bool(sup["eligible"] and sup["source_present"] and sup["anchor_present"]
                                            and ready_map.get(r["model"]) is True)
                    ready_consistency["producer_reason_agrees_with_support_record" if inputs_available == expects_inputs
                                      else "producer_reason_disagrees_with_support_record"] += 1
                for hz, hz_cells in r["quantile_cells"].items():
                    h = hz.split("/")[0]
                    horizons[h] += 1
                    c = cells[r["model"]]
                    c["cells"] += 1
                    c[f"cell_state={hz_cells['state']}"] += 1
                    if all(hz_cells["witness_present"].values()):
                        c["all_witness_fields_present"] += 1
                    if tuple(sorted(hz_cells["keys"])) != tuple(sorted(WITNESS)):
                        c["unexpected_cell_keys"] += 1
    # key uniqueness, clocks, cross-kind clock identity
    duplicates = sum(1 for n in per_key_counts.values() if n != 1)
    registered_expected = len(cal) * EXPECTED_CLOCKS * len(EXPECTED_SIDES) * len(REGISTERED["models"])
    registered_present = len(forecast_keys)
    cov.update({
        "forecast_rows": fc_rows, "forecast_duplicate_keys": duplicates,
        "registered_binding": {"pool": REGISTERED["pool"], "profile": REGISTERED["profile"], "limit_text": REGISTERED["limit"],
                               "models": list(REGISTERED["models"]), "expected_keys": registered_expected,
                               "present_keys": registered_present, "missing_keys": registered_expected - registered_present},
        "clocks": {"forecast": len(minutes_forecast), "support": len(minutes_support), "geometry": len(minutes_geometry),
                   "identical_across_kinds": minutes_forecast == minutes_support == minutes_geometry,
                   "expected": EXPECTED_CLOCKS, "minute_python_types": dict(minute_types)},
        "sides": dict(sides), "models": dict(models), "pools": dict(pools), "profiles": dict(profiles), "limits": dict(limits),
        "rows_per_day": {f"{k[0]}={k[1]}": v for k, v in sorted(rows_per_day.items())},
        "support_rows": len(support_digest), "support_ready_key_sets": {",".join(k): v for k, v in ready_keys.items()},
        "support_ready_value_types": {",".join(k): v for k, v in ready_types.items()},
        "support_contracts": dict(contracts), "support_schemas": dict(support_schema),
        "geometry_rows": len(geometry_keys), "geometry_state_reason": {f"{k[0]}/{k[1]}": v for k, v in geom_state.items()},
        "geometry_spot_format": dict(spot_fmt), "geometry_isd_format": dict(isd_fmt),
        "forecast_state_reason": {f"{k[0]}/{k[1]}": v for k, v in states.items()},
        "selected_element_types": dict(selected_shapes),
        "joins": dict(join), "reason_code_compatibility": dict(ready_consistency),
        "reason_pairs_unmapped": dict(reason_unmapped),
        "quantile_horizons_in_registered_binding": dict(horizons),
        "quantile_cells_by_model": {m: dict(sorted(v.items())) for m, v in sorted(cells.items())},
    })
    if duplicates:
        findings.append(f"{duplicates} forecast keys are not unique")
    if registered_present != registered_expected:
        findings.append(f"registered binding keys: {registered_expected - registered_present} missing")
    if not cov["clocks"]["identical_across_kinds"] or len(minutes_forecast) != EXPECTED_CLOCKS:
        findings.append("clock sets differ across kinds or are not 24")
    if join["forecast_input_digest_differs"] or join["forecast_without_support"] or join["forecast_without_geometry"]:
        findings.append("forecast to support or geometry joins are incomplete")
    if reason_unmapped or ready_consistency["reason_or_selection_inconsistent"] or ready_consistency["producer_reason_disagrees_with_support_record"]:
        findings.append("producer reasons are not fully compatible with the S3 reason map or the support record")
    lineage = inspect_lineage(broker, fields)
    findings.extend(lineage["findings"])
    return {"coverage": cov, "lineage": lineage, "findings": findings, "inventory_counts": structural.inventory_counts()}


def inspect_lineage(broker: Broker, fields) -> dict[str, Any]:
    """Release lineage from the ledger control records: parent links and the identities they name."""
    expect = broker._manifest["lineage_expect"]
    findings, checks = [], Counter()
    by_day: dict[str, dict[str, dict]] = defaultdict(dict)
    for rel, meta in broker._inventory["control"].items():
        parts = rel.split("/")
        origin = "IR010" if rel.startswith("IR010-001/") else "IR009"
        by_day[meta["day"]][f"{origin}/{parts[-3]}"] = {"id": parts[-2], "rel": rel}
    for day in broker._calendar:
        nodes = by_day.get(day, {})
        rows = {}
        for name, node in nodes.items():
            data = fields.read_control(node["rel"])
            if len(data) != 1 or data[0]["day"] != day or data[0]["phase"] != name.split("/")[1]:
                findings.append(f"lineage {day}: {name} is not one record for the date and phase")
                continue
            rows[name] = data[0]
        need = ("IR010/OPEN", "IR010/DECIDE", "IR010/RELEASE", "IR009/OPEN", "IR009/DECIDE", "IR009/RELEASE", "IR009/SEAL")
        missing = [n for n in need if n not in rows]
        if missing:
            findings.append(f"lineage {day}: control records missing {missing}")
            continue
        exp = expect[day]
        tests = {
            "IR010 OPEN parent is DECIDE": rows["IR010/OPEN"]["parent"] == nodes["IR010/DECIDE"]["id"],
            "IR010 RELEASE parent is OPEN": rows["IR010/RELEASE"]["parent"] == nodes["IR010/OPEN"]["id"],
            "IR010 OPEN values identity": (rows["IR010/OPEN"]["payload"] or {}).get("values") == exp["value"],
            "IR010 RELEASE values identity": (rows["IR010/RELEASE"]["payload"] or {}).get("values") == exp["value"],
            "IR010 OPEN names IR009 OPEN": (rows["IR010/OPEN"]["payload"] or {}).get("support_open") == nodes["IR009/OPEN"]["id"],
            "IR010 RELEASE names IR009 RELEASE": (rows["IR010/RELEASE"]["payload"] or {}).get("support_release") == nodes["IR009/RELEASE"]["id"],
            "IR009 OPEN parent is DECIDE": rows["IR009/OPEN"]["parent"] == nodes["IR009/DECIDE"]["id"],
            "IR009 RELEASE parent is OPEN": rows["IR009/RELEASE"]["parent"] == nodes["IR009/OPEN"]["id"],
            "IR009 RELEASE features identity": (rows["IR009/RELEASE"]["payload"] or {}).get("features") == exp["support"],
        }
        for name, ok in tests.items():
            checks[f"{name}: {'PASS' if ok else 'FAIL'}"] += 1
            if not ok:
                findings.append(f"lineage {day}: {name} FAILED")
    return {"dates_checked": len(broker._calendar), "checks": dict(sorted(checks.items())), "findings": findings}
