"""Shared Package C evaluator and strict adapters for sealed artifact rows.

This module has no source, pricing, matching, or backtest code. Historical
execution is performed only by the separately gated C-S4 command.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal
from fractions import Fraction
import re

from .artifacts import canonical, read_verified, sha, strict_json
from .package_c import (
    DRAWS, GEOMETRY_FIELDS, GEOMETRY_SCHEMA, HORIZONS, LIMITS,
    auc_discrimination_status, auc_interval, brier, brier_bounds_by_date, date_auc,
    calibration_in_large, common_population, nslr_record,
    outcome_completeness, paired_two_side_brier,
    paired_two_side_relative_pinball, p90_coverage_by_cell, p90_guard,
    reconcile_populations, realized_event, reliability_table,
    sensitivity_status, support_disposition, success_rate_bounds,
)

IR010_PREDICTION_SEAL = "2a83704639c27fa2c564fccf634062028db587faef1ab0e0561525b35fcccf17"
IR010_INVENTORY_SHA256 = "71971ce39c92a4f8f8a5ef70cb3f8985e16d7ef3dcf8d86c24fbac3b9e2c7c8f"
IR010_D02_REPORT = "559d1fe18e1324f586b71607ac1f161729f9b8fe1ff72ce6dc29ead75b400b79"
CS2_SEAL = "131c1144a291db32d1c2b33915f39694c683d94fcd3cca52c74478ae2d7c2ab9"
BUNDLE_SCHEMA = "IRACS-PKC-C-S3-EVALUATION-INPUT-0.1"
RESULT_SCHEMA = "IRACS-PKC-C-S3-EVALUATION-RESULT-0.1"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SIDES = ("PCS", "CCS")
MODELS = ("R0", "REF", "REF-ALL")
PRODUCTION_CONDITIONS = {"PRIMARY", "DELAY5"}
IR010_VALUE_HORIZONS = (*HORIZONS, "UNTIL_1545")
VALUE_ROW_FIELDS = {"schema", "day", "minute", "side", "joint", "contract",
                    "source", "anchor", "anchor_status", "horizons"}
VALUE_CELL_FIELDS = {"state", "end", "missing", "expected", "valid", "observedMae",
                     "mae", "bp", "timeToMae"}
PREDICTION_ROW_FIELDS = {"schema", "day", "minute", "side", "inputDigest", "n", "selected",
                         "quantiles", "model", "pool", "profile", "limit", "state", "reason",
                         "comparable_dates"}


def _key(row):
    return (row["day"], row["minute"], row["side"])


def _validate_source_artifact(root, identity, schema, key_fields, *, lineage=None):
    manifest, rows = read_verified(root, identity, schema, key_fields=key_fields)
    if lineage is not None and manifest["lineage"] != lineage:
        raise ValueError("source artifact lineage differs from frozen identity")
    return manifest, rows


def authenticate_artifact_binding(entry, *, source_root, inventory, schema, key_fields):
    """Authenticate a content-addressed artifact against its own source inventory."""
    from pathlib import Path
    if type(entry) is not dict or set(entry) != {"root", "identity"} or not SHA256_RE.fullmatch(entry["identity"]):
        raise ValueError("malformed source artifact binding")
    source_root = Path(source_root).resolve(strict=True)
    artifact_root = Path(entry["root"]).resolve(strict=True)
    try:
        relative_root = artifact_root.relative_to(source_root).as_posix()
    except ValueError as exc:
        raise ValueError("artifact reference is outside its declared sealed source root") from exc
    manifest, rows = _validate_source_artifact(artifact_root, entry["identity"], schema, key_fields)
    for filename in ("manifest.json", "records.jsonl"):
        relative = f"{relative_root}/{entry['identity']}/{filename}"
        path = artifact_root / entry["identity"] / filename
        pinned = inventory.get("files", {}).get(relative)
        if type(pinned) is not dict or pinned.get("sha256") != sha(path.read_bytes()):
            raise ValueError("artifact file is absent from or differs from its own source inventory")
    return manifest, rows


def _project_ir010_value_rows(rows):
    """Validate the sealed five-horizon IR010 schema and project C-S3 horizons.

    UNTIL_1545 is retained verbatim under diagnosticHorizons. It is not an
    estimand horizon and is excluded from all Package C scoring paths.
    """
    projected = []
    for row in rows:
        if (type(row) is not dict or set(row) != VALUE_ROW_FIELDS or
                row.get("schema") != "IRACS-RISK-VALUES-0.1" or
                type(row.get("horizons")) is not dict or
                set(row.get("horizons", {})) != set(IR010_VALUE_HORIZONS)):
            raise ValueError("IR010 joint value row does not match its original five-horizon schema")
        for horizon in IR010_VALUE_HORIZONS:
            cell = row["horizons"][horizon]
            if type(cell) is not dict or set(cell) != VALUE_CELL_FIELDS:
                raise ValueError("IR010 value horizon cell schema mismatch")
        result = dict(row)
        result["horizons"] = {h: row["horizons"][h] for h in HORIZONS}
        result["diagnosticHorizons"] = {"UNTIL_1545": row["horizons"]["UNTIL_1545"]}
        projected.append(result)
    return projected


def _project_ir010_prediction_rows(rows):
    """Validate original forecast witnesses; retain UNTIL_1545 diagnostically."""
    projected = []
    for row in rows:
        if (type(row) is not dict or set(row) != PREDICTION_ROW_FIELDS or
                row.get("schema") != "IRACS-PREDICTION-0.1" or
                type(row.get("quantiles")) is not dict or
                set(row["quantiles"]) != set(IR010_VALUE_HORIZONS)):
            raise ValueError("IR010 forecast row does not match its original five-horizon schema")
        if any(type(levels) is not dict or set(levels) != {"50", "80", "90"}
               for levels in row["quantiles"].values()):
            raise ValueError("IR010 forecast quantile level schema mismatch")
        result = dict(row)
        result["quantiles"] = {h: row["quantiles"][h] for h in HORIZONS}
        result["diagnosticQuantiles"] = {"UNTIL_1545": row["quantiles"]["UNTIL_1545"]}
        projected.append(result)
    return projected


def _value_horizon_cell(path, horizon):
    if horizon == "UNTIL_1545":
        return path["diagnosticHorizons"][horizon]
    return path["horizons"][horizon]


def load_ir010_source_bundle(*, prediction_artifacts, value_artifacts,
                             support_artifacts, prediction_seal=IR010_PREDICTION_SEAL,
                             inventory_sha256=IR010_INVENTORY_SHA256,
                             source_run_root=None, inventory_path=None,
                             condition="PRIMARY", dates=None,
                             official_p90_calibration=None,
                             support_source_run_root=None, support_inventory_path=None,
                             support_inventory_sha256=None):
    """Adapt verified IR010 day artifacts into the evaluator's common row form.

    The caller supplies content-addressed prediction, value, and support
    artifacts selected from the sealed IR010 inventory. Every artifact is
    independently authenticated before its rows are joined. No D02 summary is
    treated as a substitute for selected path provenance.
    """
    if prediction_seal != IR010_PREDICTION_SEAL or inventory_sha256 != IR010_INVENTORY_SHA256:
        raise ValueError("IR010 seal or completion-inventory identity mismatch")
    if condition not in PRODUCTION_CONDITIONS:
        raise ValueError("unsupported frozen Package C condition")
    if not isinstance(dates, (list, tuple)) or not dates or list(dates) != sorted(set(dates)):
        raise ValueError("authorized IR010 calendar must be supplied in ascending unique order")
    if len(dates) != 148:
        raise ValueError("historical Package C calendar must contain 148 dates")
    if source_run_root is None or inventory_path is None:
        raise ValueError("sealed IR010 prediction seal and completion inventory paths are required")
    from pathlib import Path
    from .calendar import authorized_calendar
    repo_iracs = Path(__file__).resolve().parents[3]
    if tuple(dates) != tuple(authorized_calendar(repo_iracs / "config/authorized-calendar.json")):
        raise ValueError("IR010 adapter calendar differs from the frozen authorized calendar")
    source_run_root, inventory_path = Path(source_run_root).resolve(), Path(inventory_path).resolve()
    inventory_bytes = inventory_path.read_bytes()
    if sha(inventory_bytes) != inventory_sha256:
        raise ValueError("IR010 completion inventory content identity mismatch")
    inventory = strict_json(inventory_bytes)
    if type(inventory) is not dict or type(inventory.get("files")) is not dict:
        raise ValueError("IR010 completion inventory schema mismatch")
    if any(value is not None for value in
           (support_source_run_root, support_inventory_path, support_inventory_sha256)):
        if any(value is None for value in
               (support_source_run_root, support_inventory_path, support_inventory_sha256)):
            raise ValueError("separate source support requires its run root and inventory identity")
        support_source_run_root = Path(support_source_run_root).resolve(strict=True)
        support_inventory_path = Path(support_inventory_path).resolve(strict=True)
        support_inventory_bytes = support_inventory_path.read_bytes()
        if sha(support_inventory_bytes) != support_inventory_sha256:
            raise ValueError("original census completion-inventory identity mismatch")
        source_inventory = strict_json(support_inventory_bytes)
        if type(source_inventory) is not dict or type(source_inventory.get("files")) is not dict:
            raise ValueError("original census completion-inventory schema mismatch")
    else:
        support_source_run_root, source_inventory = source_run_root, inventory
    _seal_manifest, seal_rows = read_verified(
        source_run_root / "prediction-seal", prediction_seal,
        "IRACS-IR010-PREDICTION-SEAL-0.1", key_fields=("run_id",))
    if len(seal_rows) != 1:
        raise ValueError("expected one immutable IR010 prediction seal")
    seal = seal_rows[0]
    if (seal.get("run_id") != "IR010-001" or seal.get("dates") != 148 or
            seal.get("clocks") != 3552 or type(seal.get("tips")) is not dict):
        raise ValueError("IR010 prediction seal population or lineage mismatch")
    forecast_rows, value_rows, support_rows, bindings = [], [], [], {"forecast": {}, "value": {}, "support": {}}
    lineages = {}
    if any(set(group) != set(dates) for group in (prediction_artifacts, value_artifacts, support_artifacts)):
        raise ValueError("IR010 artifact sets do not cover the exact authorized calendar")
    for day in dates:
        for kind, artifact_map, schema, keys, target in (
                ("forecast", prediction_artifacts, "IRACS-PREDICTION-0.1",
                 ("day", "minute", "side", "model", "pool", "profile", "limit"), forecast_rows),
                ("value", value_artifacts, "IRACS-RISK-VALUES-0.1",
                 ("day", "minute", "side"), value_rows),
                ("support", support_artifacts, "IRACS-FEATURES-0.4",
                 ("day", "minute"), support_rows)):
            entry = artifact_map[day]
            if set(entry) != {"root", "identity"} or not SHA256_RE.fullmatch(entry["identity"]):
                raise ValueError(f"invalid {kind} artifact reference")
            artifact_root = Path(entry["root"]).resolve()
            artifact_inventory = source_inventory if kind == "support" else inventory
            artifact_source_root = support_source_run_root if kind == "support" else source_run_root
            manifest, rows = authenticate_artifact_binding(entry,
                source_root=artifact_source_root, inventory=artifact_inventory,
                schema=schema, key_fields=keys)
            if any(row.get("day") != day for row in rows):
                raise ValueError(f"{kind} artifact contains a cross-date row")
            bindings[kind][day] = entry["identity"]
            lineages.setdefault(kind, set()).add(sha(canonical(manifest["lineage"])))
            if kind == "support":
                support_lineage = manifest["lineage"]
            if kind == "forecast":
                forecast_lineage = manifest["lineage"]
            if kind == "value":
                value_lineage = manifest["lineage"]
            if kind == "forecast":
                rows = [row for row in rows if row.get("pool") == "SHARED" and
                        row.get("profile") == "B" and row.get("limit") == "1.0"]
                rows = _project_ir010_prediction_rows(rows)
            elif kind == "value":
                rows = _project_ir010_value_rows(rows)
            target.extend(rows)
        if (forecast_lineage != value_lineage or forecast_lineage.get("support") != support_lineage or
                forecast_lineage.get("valuation") != "IRACS-RISK-VALUES-0.1" or
                forecast_lineage.get("prediction") != "IRACS-PREDICTION-0.1" or
                support_lineage.get("contract") != ("IRACS-DATA-0.2" if condition == "PRIMARY"
                                                      else "IRACS-DATA-0.2-DELAY5") or
                support_lineage.get("calendar") != list(dates)):
            raise ValueError("IR010 support, value, or prediction artifact lineage mismatch")
    if any(len(identities) != 1 for identities in lineages.values()):
        raise ValueError("IR010 artifact lineage changed within the sealed date set")
    if official_p90_calibration is None:
        raise ValueError("sealed official IR010 P90 calibration is required")
    return {"schema": BUNDLE_SCHEMA, "runId": "IR010-001", "mode": "HISTORICAL",
            "condition": condition, "predictionSeal": prediction_seal,
            "predictionInventorySha256": inventory_sha256, "d02ReportIdentity": IR010_D02_REPORT,
            "cS2Seal": CS2_SEAL,
            "dates": list(dates), "artifactBindings": bindings,
            "forecastRows": forecast_rows, "valueRows": value_rows,
            "supportRows": support_rows,
            "officialP90Calibration": official_p90_calibration}


def load_ir010_official_p90(report_root, *, report_identity=IR010_D02_REPORT,
                            prediction_seal=IR010_PREDICTION_SEAL,
                            condition="PRIMARY_1.00"):
    """Read only the sealed IR010 P90 calibration dispositions for C-S3 guards."""
    if report_identity != IR010_D02_REPORT or prediction_seal != IR010_PREDICTION_SEAL:
        raise ValueError("IR010 report or prediction seal identity mismatch")
    _manifest, rows = read_verified(report_root, report_identity, "IRACS-IR010-REPORT-0.1",
                                   key_fields=("run_id",))
    if len(rows) != 1:
        raise ValueError("expected one sealed IR010 evaluation report")
    report = rows[0]
    if report.get("run_id") != "IR010-001" or report.get("seal") != prediction_seal:
        raise ValueError("IR010 evaluation report is not bound to the expected prediction seal")
    try:
        frozen = report["conditions"][condition]["comparisons"]["C1"][
            "six_clock"]["calibration"]["R0"]["90"]
    except (KeyError, TypeError) as exc:
        raise ValueError("sealed IR010 D02 report omits six_clock R0 P90 calibration") from exc
    expected_cells = {f"{side}_{horizon}" for side in SIDES for horizon in HORIZONS}
    if (type(frozen) is not dict or set(frozen) != {"aggregate", "cells"} or
            type(frozen["aggregate"]) is not dict or
            "status" not in frozen["aggregate"] or
            type(frozen["cells"]) is not dict or set(frozen["cells"]) != expected_cells):
        raise ValueError("sealed IR010 D02 six_clock P90 calibration schema mismatch")
    global_status = frozen["aggregate"]["status"]
    cells = frozen["cells"]
    result = {}
    for side in SIDES:
        side_cells = {h: cells[f"{side}_{h}"]["status"] for h in HORIZONS}
        statuses = list(side_cells.values())
        if "UNDERSTATED" in statuses:
            side_status = "UNDERSTATED"
        elif "INSUFFICIENT_SUPPORT" in statuses or "INCONCLUSIVE" in statuses:
            side_status = "INSUFFICIENT_SUPPORT"
        elif "SUSPECTED" in statuses:
            side_status = "SUSPECTED"
        elif "OVERSTATED" in statuses:
            side_status = "OVERSTATED"
        else:
            side_status = "ADEQUATE"
        result[side] = {"aggregate": side_status, "officialAggregate": global_status, **side_cells}
    return result


def load_cs2_geometry(root, *, seal_identity=CS2_SEAL, contract="PRIMARY"):
    """Authenticate the published C-S2 seal and return only validated geometry."""
    if seal_identity != CS2_SEAL or contract not in PRODUCTION_CONDITIONS:
        raise ValueError("C-S2 seal or geometry contract identity mismatch")
    # Reuse the existing independent read-only verifier and frozen C-S2 validator.
    import sys
    from pathlib import Path
    tools = Path(__file__).resolve().parents[3] / "tools"
    if str(tools) not in sys.path:
        sys.path.insert(0, str(tools))
    import package_c_s2_seal_windows as seal_verifier
    from .package_c_census import validate_geometry_rows
    from .calendar import authorized_calendar
    repo_iracs = Path(__file__).resolve().parents[3]
    config = strict_json((repo_iracs / "config/package-c-s2.json").read_bytes())
    dates = authorized_calendar(repo_iracs / "config/authorized-calendar.json")
    verified_seal = seal_verifier._verify_published_seal(
        Path(root), seal_identity, seal_verifier.FINALIZER_IMPLEMENTATION_COMMIT)
    if verified_seal.get("geometry_records") != 14208:
        raise ValueError("sealed C-S2 geometry population mismatch")
    rows, _pricer = seal_verifier._load_geometry(Path(root), dates, config)[contract]
    checked = validate_geometry_rows(rows, dates, contract=contract,
                                     config_identity="sha256:" + config["pricing_config_sha256"].lower(),
                                     pricer_identity=_pricer)
    return checked


def _validate_bundle(bundle, *, allow_synthetic=False):
    required = {"schema", "runId", "mode", "condition", "predictionSeal", "cS2Seal",
                "predictionInventorySha256", "d02ReportIdentity", "dates",
                "artifactBindings", "forecastRows", "valueRows", "supportRows",
                "officialP90Calibration"}
    if type(bundle) is not dict or set(bundle) != required or bundle["schema"] != BUNDLE_SCHEMA:
        raise ValueError("Package C input bundle schema mismatch")
    if bundle["mode"] == "SYNTHETIC":
        if not allow_synthetic:
            raise PermissionError("synthetic bundle cannot be used for historical execution")
        if (bundle["cS2Seal"] != CS2_SEAL or bundle["predictionSeal"] != IR010_PREDICTION_SEAL or
            bundle["predictionInventorySha256"] != IR010_INVENTORY_SHA256 or
            bundle["d02ReportIdentity"] != IR010_D02_REPORT):
            raise ValueError("synthetic bundle does not bind the frozen Package C artifact identities")
    elif (bundle["mode"] != "HISTORICAL" or bundle["runId"] != "IR010-001" or
          bundle["predictionSeal"] != IR010_PREDICTION_SEAL or
          bundle["cS2Seal"] != CS2_SEAL or
          bundle["predictionInventorySha256"] != IR010_INVENTORY_SHA256 or
          bundle["d02ReportIdentity"] != IR010_D02_REPORT or
          bundle["condition"] not in PRODUCTION_CONDITIONS or len(bundle["dates"]) != 148):
        raise ValueError("historical bundle does not match sealed IR010 identity")
    dates = bundle["dates"]
    if (type(dates) is not list or not dates or dates != sorted(set(dates)) or
            any(not isinstance(day, str) or len(day) != 10 for day in dates)):
        raise ValueError("bundle calendar is invalid")
    for day in dates:
        date.fromisoformat(day)
    if bundle["mode"] == "HISTORICAL":
        from pathlib import Path
        from .calendar import authorized_calendar
        frozen_dates = authorized_calendar(Path(__file__).resolve().parents[3] /
                                           "config/authorized-calendar.json")
        if tuple(dates) != tuple(frozen_dates):
            raise ValueError("historical bundle differs from the frozen authorized calendar")
    bindings = bundle["artifactBindings"]
    if type(bindings) is not dict or set(bindings) != {"forecast", "value", "support"}:
        raise ValueError("artifact binding fields mismatch")
    if bundle["mode"] == "HISTORICAL":
        for kind, by_date in bindings.items():
            if type(by_date) is not dict or set(by_date) != set(dates) or any(
                    not isinstance(identity, str) or not SHA256_RE.fullmatch(identity)
                    for identity in by_date.values()):
                raise ValueError(f"{kind} artifact identities do not reconcile to calendar")
    if type(bundle["officialP90Calibration"]) is not dict or set(bundle["officialP90Calibration"]) != set(SIDES):
        raise ValueError("official IR010 P90 status must be supplied independently per side")
    for side, cells in bundle["officialP90Calibration"].items():
        if type(cells) is not dict or set(cells) != set(HORIZONS) | {"aggregate", "officialAggregate"} or any(
                value not in ("ADEQUATE", "UNDERSTATED", "SUSPECTED", "OVERSTATED",
                              "INSUFFICIENT_SUPPORT", "INCONCLUSIVE")
                for key, value in cells.items() if key != "officialAggregate"):
            raise ValueError("invalid sealed IR010 P90 calibration status")
        if cells["officialAggregate"] not in ("ADEQUATE", "UNDERSTATED", "SUSPECTED",
                                                "OVERSTATED", "INSUFFICIENT_SUPPORT", "INCONCLUSIVE"):
            raise ValueError("invalid sealed global IR010 P90 calibration status")

    geometry = {}
    # Geometry rows are bound by a separate, verified C-S2 seal at the caller.
    historical_values = bundle["mode"] == "HISTORICAL"
    forecast = {}
    for row in bundle["forecastRows"]:
        if type(row) is not dict or row.get("day") not in dates or row.get("side") not in SIDES:
            raise ValueError("invalid forecast row identity")
        if type(row.get("minute")) is not int or row["minute"] not in range(600, 720, 5):
            raise ValueError("forecast minute is outside the scheduled clock grid")
        if row.get("schema") != "IRACS-PREDICTION-0.1":
            raise ValueError("forecast row schema differs from the sealed IR010 prediction schema")
        expected_forecast_fields = PREDICTION_ROW_FIELDS | ({"diagnosticQuantiles"}
                                                            if historical_values else set())
        diagnostics = row.get("diagnosticQuantiles", {})
        expected_diagnostic_quantiles = ({"UNTIL_1545": diagnostics.get("UNTIL_1545")}
                                         if type(diagnostics) is dict else None)
        if (set(row) != expected_forecast_fields or
                (historical_values and (type(diagnostics) is not dict or
                    set(diagnostics) != {"UNTIL_1545"} or
                    diagnostics != expected_diagnostic_quantiles or
                    type(diagnostics["UNTIL_1545"]) is not dict or
                    set(diagnostics["UNTIL_1545"]) != {"50", "80", "90"}))):
            raise ValueError("projected IR010 forecast schema mismatch")
        key = (row["model"], row["day"], row["minute"], row["side"])
        if key in forecast:
            raise ValueError("duplicate forecast row identity")
        if row.get("pool") != "SHARED" or row.get("profile") != "B" or row.get("limit") != "1.0":
            raise ValueError("forecast row is outside frozen B / 1.00 SHARED condition")
        if row.get("model") not in ("R0", "REF", "REF-ALL", "R1", "R2"):
            raise ValueError("unknown IR010 model")
        if type(row.get("selected")) is not list or type(row.get("quantiles")) is not dict:
            raise ValueError("forecast row omits selection or quantile witnesses")
        forecast_horizons = set(HORIZONS)
        if set(row["quantiles"]) != forecast_horizons or any(
                type(levels) is not dict or set(levels) != {"50", "80", "90"}
                for levels in row["quantiles"].values()):
            raise ValueError("IR010 forecast quantile horizon schema mismatch")
        forecast[key] = row
    if not forecast:
        raise ValueError("empty forecast input")
    expected_forecasts = {(model, day, minute, side)
                          for model in ("R0", "REF", "REF-ALL", "R1", "R2")
                          for day in dates for minute in range(600, 720, 5) for side in SIDES}
    if set(forecast) != expected_forecasts:
        raise ValueError("IR010 forecast grid does not reconcile to all frozen models and clocks")
    values = {}
    for row in bundle["valueRows"]:
        if type(row) is not dict or row.get("day") not in dates or row.get("side") not in SIDES:
            raise ValueError("invalid value path row identity")
        key = _key(row)
        expected_row_fields = VALUE_ROW_FIELDS | ({"diagnosticHorizons"} if historical_values else set())
        diagnostics = row.get("diagnosticHorizons", {})
        expected_diagnostics = ({"UNTIL_1545": diagnostics.get("UNTIL_1545")}
                                if type(diagnostics) is dict else None)
        if (key in values or set(row) != expected_row_fields or
                row.get("schema") != "IRACS-RISK-VALUES-0.1" or
                set(row.get("horizons", {})) != set(HORIZONS) or
                (historical_values and (type(row.get("diagnosticHorizons")) is not dict or
                    set(row["diagnosticHorizons"]) != {"UNTIL_1545"} or
                    row["diagnosticHorizons"] != expected_diagnostics)) or
                not SHA256_RE.fullmatch(row.get("joint", "")) or
                not SHA256_RE.fullmatch(row.get("source", ""))):
            raise ValueError("duplicate or malformed joint value path")
        previous_observed = Decimal(0)
        source_horizons = (*HORIZONS, "UNTIL_1545") if historical_values else HORIZONS
        for horizon in source_horizons:
            cell = (row["diagnosticHorizons"][horizon] if horizon == "UNTIL_1545"
                    else row["horizons"][horizon])
            if type(cell) is not dict or set(cell) != VALUE_CELL_FIELDS:
                raise ValueError("value horizon schema mismatch")
            if cell["state"] == "COMPLETE":
                if cell["mae"] is None or cell["observedMae"] != cell["mae"] or cell["bp"] is None:
                    raise ValueError("complete horizon is missing exact realized value")
            elif cell["mae"] is not None or cell["bp"] is not None:
                raise ValueError("partial outcome must not expose a complete-horizon label")
            if cell["observedMae"] is not None:
                observed = Decimal(cell["observedMae"])
                if not observed.is_finite() or observed < previous_observed:
                    raise ValueError("nonfinite or nonmonotone observed excursion")
                previous_observed = observed
        values[key] = row
    support = {}
    for row in bundle["supportRows"]:
        if type(row) is not dict or row.get("day") not in dates or type(row.get("minute")) is not int:
            raise ValueError("invalid support feature identity")
        key = (row["day"], row["minute"])
        if key in support or not SHA256_RE.fullmatch(row.get("inputDigest", "")):
            raise ValueError("duplicate or malformed support input identity")
        support[key] = row
    expected_grid = {(day, minute, side) for day in dates for minute in range(600, 720, 5) for side in SIDES}
    if set(values) != expected_grid:
        raise ValueError("value path grid does not match the exact scheduled population")
    for day, minute, _side in expected_grid:
        pcs, ccs = values[(day, minute, "PCS")], values[(day, minute, "CCS")]
        if pcs["joint"] != ccs["joint"] or pcs["anchor"] != ccs["anchor"]:
            raise ValueError("directional values do not share the exact joint path identity")
    if set(support) != {(day, minute) for day in dates for minute in range(600, 720, 5)}:
        raise ValueError("support feature grid does not match the exact scheduled population")
    # Matching selections and P50/P80/P90 witnesses must join to the exact
    # support input and ordered joint-value identity for each side.
    for (model, day, minute, side), row in forecast.items():
        if row["state"] != "SUPPORTED":
            if row["selected"]:
                raise ValueError("unsupported forecast carries selected paths")
            continue
        selected = row["selected"]
        if not selected or len(selected) != int(row["n"]) or len({tuple(x[:2]) for x in selected}) != len(selected):
            raise ValueError("selected path count or identities mismatch")
        identities = []
        for selection in selected:
            if (type(selection) is not list or len(selection) != 3 or selection[0] >= day or
            support.get((selection[0], selection[1]), {}).get("inputDigest") != selection[2]):
                raise ValueError("selected path does not match released causal support")
            path = values.get((selection[0], selection[1], side))
            if path is None:
                raise ValueError("selected path missing from sealed value ledger")
            identities.append(path["joint"])
        forecast_validation_horizons = (*HORIZONS, "UNTIL_1545") if historical_values else HORIZONS
        for horizon in forecast_validation_horizons:
            quantiles = (row["diagnosticQuantiles"] if horizon == "UNTIL_1545"
                         else row["quantiles"])
            if horizon not in quantiles:
                raise ValueError("missing quantile horizon")
            levels = quantiles[horizon]
            previous_bp = Decimal(-1)
            for level in ("50", "80", "90"):
                witness = levels.get(level)
                if witness is None:
                    raise ValueError("missing quantile witness")
                expected_rank = (int(level) * (len(selected) + 1) + 99) // 100
                if witness.get("rank") != expected_rank:
                    raise ValueError("quantile rank differs from the frozen ceil(p(n+1)) rule")
                if witness.get("state") == "SUPPORTED":
                    rank = witness.get("rank")
                    if type(rank) is not int or not 1 <= rank <= len(selected):
                        raise ValueError("quantile rank is outside its selected set")
                    ranked = sorted(enumerate(selected), key=lambda item: Decimal(
                        _value_horizon_cell(values[(item[1][0], item[1][1], side)], horizon)["bp"]))
                    selection = selected[ranked[rank-1][0]]
                    path = values[(selection[0], selection[1], side)]
                    path_horizon = _value_horizon_cell(path, horizon)
                    if witness.get("path") != selection or witness.get("joint") != path["joint"] or \
                            witness.get("mae") != path_horizon.get("mae") or \
                            witness.get("anchor") != path.get("anchor"):
                        raise ValueError("quantile witness differs from selected joint path")
                    bp = Decimal(witness["bp"])
                    if bp < previous_bp:
                        raise ValueError("quantiles are not monotone within horizon")
                    previous_bp = bp
    return forecast, values, support


def _jsonable(value):
    if isinstance(value, Fraction):
        return f"{value.numerator}/{value.denominator}"
    if isinstance(value, float):
        return format(value, ".17g")
    if isinstance(value, dict):
        return {str(key): _jsonable(child) for key, child in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(child) for child in value]
    return value


def _score_pinball(actual, estimate, level):
    probability = level / 100
    residual = float(actual) - float(estimate)
    return residual * (probability if residual >= 0 else probability - 1)


def _validate_anchor_consistency(labels, geometry):
    for key, path in labels.items():
        row = geometry[key]
        if row["state"] == "VALID" and (path.get("anchor") is None or row.get("spot") is None or
                Decimal(path["anchor"]) != Decimal(row["spot"])):
            raise ValueError("C-S2 geometry spot and joint value anchor differ")


def _discrimination_disposition(auc, *, event_ok, support_status):
    if not event_ok or support_status != "ASSESSABLE":
        return "INCONCLUSIVE"
    return auc_discrimination_status(auc.get("interval") if isinstance(auc, dict) else None)


def evaluate_package_c(bundles, geometry_by_condition, *, draws=DRAWS, allow_synthetic=False,
                       primary_only=False):
    """Run the frozen evaluator over both conditions or the amended PRIMARY scope."""
    expected_conditions = {"PRIMARY"} if primary_only else PRODUCTION_CONDITIONS
    if set(bundles) != expected_conditions or set(geometry_by_condition) != expected_conditions:
        raise ValueError("condition set does not match the explicitly selected frozen scope")
    if draws != DRAWS and not allow_synthetic:
        raise ValueError("historical evaluator requires the frozen 10,000 resamples")
    if not 1 <= draws <= DRAWS:
        raise ValueError("invalid bootstrap draw count")
    condition_data = {}
    for condition in sorted(expected_conditions, key=("PRIMARY", "DELAY5").index):
        bundle = bundles[condition]
        if bundle["condition"] != condition:
            raise ValueError("IR010 input condition does not match geometry condition")
        forecasts, labels, support = _validate_bundle(bundle, allow_synthetic=allow_synthetic)
        geometry = {}
        for row in geometry_by_condition[condition]:
            if set(row) != GEOMETRY_FIELDS or row.get("schema") != GEOMETRY_SCHEMA:
                raise ValueError("C-S2 geometry schema mismatch")
            key = _key(row)
            if key in geometry:
                raise ValueError("duplicate candidate geometry key")
            geometry[key] = row
        expected = {(day, minute, side) for day in bundle["dates"]
                    for minute in range(600, 720, 5) for side in SIDES}
        if set(geometry) != expected:
            raise ValueError("C-S2 geometry grid does not match IR010 calendar")
        _validate_anchor_consistency(labels, geometry)
        condition_data[condition] = (bundle, forecasts, labels, support, geometry)
    result_by_condition = {}
    for condition, (bundle, forecasts, labels, support, geometry) in condition_data.items():
        dates = bundle["dates"]
        scheduled = sorted(geometry)
        model_forecasts = {(model, *key): forecasts[(model, *key)]
                           for model, day, minute, side in forecasts
                           for key in ((day, minute, side),)}
        # Reconcile each side and each frozen R0/reference comparison.
        comparisons = {}
        for pc, reference in (("PC1", "REF"), ("PC2", "REF-ALL")):
            side_results, side_series, g5_series = {}, {}, {}
            g4_keys_by_side = {}
            points_by_side = {}
            p90_by_side = {}
            for side in SIDES:
                populations = reconcile_populations(
                    scheduled, geometry, model_forecasts, labels, side=side,
                    models=("R0", "REF", "REF-ALL"), comparison=("R0", reference))
                common = list(populations["G4"]["keys"])
                g4_keys_by_side[side] = common
                g5 = list(populations["G5"]["keys"])
                adr_pairs = _adr_pairs(common, model_forecasts, labels, geometry, "R0", reference)
                side_series[side] = adr_pairs
                g5_series[side] = _adr_pairs(g5, model_forecasts, labels, geometry, "R0", reference)
                points_by_side[side] = _points_estimate(common, model_forecasts, labels, "R0", reference)
                p90c = p90_coverage_by_cell(common, model_forecasts, labels, model="R0")
                p90r = p90_coverage_by_cell(common, model_forecasts, labels, model=reference)
                official_p90 = bundle["officialP90Calibration"][side]["aggregate"]
                p90_by_side[side] = p90_guard(
                    official_p90,
                    (p90c["aggregate"] or {}).get("inclusive"),
                    (p90r["aggregate"] or {}).get("inclusive"))
                side_results[side] = {"populations": {name: {"count": p["count"], "dates": p["dates"]}
                                                           for name, p in populations.items()},
                                      "availability": {"G0": populations["G0"]["count"],
                                                       "G1": populations["G1"]["count"],
                                                       "G2": populations["G2"]["count"],
                                                       "G3": populations["G3"]["count"]},
                                      "official_ir010_p90_status": official_p90,
                                      "p90_side_horizon_cells": p90c["cells"],
                                      "p90_challenger": p90c, "p90_reference": p90r,
                                      "p90_guard": p90_by_side[side],
                                      "points_unit_estimate": points_by_side[side]}
            any_clock_series = {}
            for side in SIDES:
                any_clock_keys = common_population(geometry, model_forecasts, labels,
                    side=side, models=("R0", reference), complete=True, min_clocks=1)
                any_clock_series[side] = _adr_pairs(any_clock_keys, model_forecasts, labels,
                                                     geometry, "R0", reference)
            any_clock = (paired_two_side_relative_pinball(any_clock_series,
                identity=f"PKC|{condition}|{pc}|ALL_DATES_ANY_CLOCK|ADR|5", block=5, draws=draws)
                if all(any_clock_series[side] for side in SIDES) else
                {"status": "INCONCLUSIVE", "reason": "INSUFFICIENT_SUPPORT", "estimate": None,
                 "interval": None})
            primary = paired_two_side_relative_pinball(
                side_series, identity=f"PKC|{condition}|{pc}|COMBINED|ADR|P80-P90|5", block=5, draws=draws)
            all_model = paired_two_side_relative_pinball(
                g5_series, identity=f"PKC|{condition}|{pc}|G5|ADR|P80-P90|5", block=5, draws=draws)
            # Prespecified block-10 sensitivity retains cross-side date pairing.
            block10 = paired_two_side_relative_pinball(
                side_series, identity=f"PKC|{condition}|{pc}|COMBINED|ADR|P80-P90|10", block=10, draws=draws)
            support_by_side = {side: support_disposition(
                g4_keys_by_side[side]) for side in SIDES}
            july_series, october_series = _period_series(side_series)
            july = paired_two_side_relative_pinball(july_series,
                identity=f"PKC|{condition}|{pc}|JUL-SEP|ADR|5", block=5, draws=draws) \
                if all(july_series[side] for side in SIDES) else None
            october = paired_two_side_relative_pinball(october_series,
                identity=f"PKC|{condition}|{pc}|OCT-NOV|ADR|5", block=5, draws=draws) \
                if all(october_series[side] for side in SIDES) else None
            combined_support = _combined_support(support_by_side)
            points_estimate = (points_by_side["PCS"] + points_by_side["CCS"]) / 2 \
                if all(points_by_side[s] is not None for s in SIDES) else None
            guards = [p90_by_side[side]["status"] for side in SIDES]
            guard_status = ("INCONCLUSIVE" if "INCONCLUSIVE" in guards else
                            "BLOCK" if "BLOCK" in guards else "WARNING" if "WARNING" in guards else "PASS")
            verdict, reasons = _verdict(combined_support, primary, july, october,
                                        all_model, block10, points_estimate, guard_status)
            variants = {
                "block10": sensitivity_status(primary.get("estimate"), block10.get("estimate"),
                                                block10.get("status") == "ASSESSABLE"),
                "all_dates_any_clock": sensitivity_status(primary.get("estimate"),
                    any_clock.get("estimate"), any_clock.get("status") == "ASSESSABLE"),
                "G5": sensitivity_status(primary.get("estimate"), all_model.get("estimate"),
                                          all_model.get("status") == "ASSESSABLE"),
            }
            comparisons[pc] = {"reference": reference, "estimate": primary,
                               "block10_sensitivity": block10, "all_model_G5": all_model,
                               "all_dates_any_clock": any_clock,
                               "july_sep": july, "oct_nov": october,
                               "points_unit_estimate": points_estimate,
                               "support": combined_support, "side_results": side_results,
                               "prespecified_sensitivity": variants,
                               "verdict": verdict, "reasons": reasons}

        # NSLR probabilities and full selected-path provenance are model-specific.
        probability, provenance, event_by_key = _nslr_all(
            dates, forecasts, labels, support, geometry, bundle["artifactBindings"])
        comparisons.update(_evaluate_brier_calibration(
            condition, dates, scheduled, geometry, model_forecasts, labels,
            probability, provenance, event_by_key, draws, bundle["artifactBindings"], support))
        result_by_condition[condition] = comparisons
    # DELAY5 is the single registered configuration sensitivity.
    sensitivities = {}
    if primary_only:
        sensitivities = {pc: {"status": "NOT_ASSESSABLE",
                              "reason": "MISSING_ORIGINAL_SEALED_CENSUS_DEPENDENCY"}
                         for pc in ("PC1", "PC2", "PC3", "PC4")}
    else:
        for pc in ("PC1", "PC2", "PC3", "PC4"):
            primary = _point(result_by_condition["PRIMARY"][pc].get("estimate"))
            delay = _point(result_by_condition["DELAY5"][pc].get("estimate"))
            support = result_by_condition["DELAY5"][pc].get("support", {}).get("status") == "ASSESSABLE"
            sensitivities[pc] = sensitivity_status(primary, delay, support)
    result = {"schema": RESULT_SCHEMA, "runId": "PKC-C-S3-001",
              "predictionSeal": IR010_PREDICTION_SEAL, "cS2Seal": CS2_SEAL,
              "conditions": result_by_condition, "delay5Sensitivity": sensitivities,
              "frozen": {"draws": draws, "blockPrimary": 5, "blockSensitivity": 10,
                         "pcFamilyLower": "1/80", "pcFamilyUpper": "79/80"}}
    if primary_only:
        result["configurationRobustness"] = "NOT_ASSESSABLE"
        result["deferredConditions"] = {"DELAY5": {"status": "NOT_ASSESSABLE",
            "reason": "MISSING_ORIGINAL_SEALED_CENSUS_DEPENDENCY"}}
    return _jsonable(result)


def _point(estimand):
    if not isinstance(estimand, dict):
        return None
    value = estimand.get("estimate")
    return Fraction(str(value)) if value is not None else None


def _adr_pairs(keys, forecasts, labels, geometry, challenger, reference):
    # Returns date -> 8 equal-clock cell loss pairs in fixed horizon/P80/P90 order.
    grouped = defaultdict(lambda: [[] for _ in range(8)])
    for key in keys:
        path = labels[key]
        isd = Decimal(geometry[key]["ISD"])
        spot = Decimal(path["anchor"])
        for hi, horizon in enumerate(HORIZONS):
            observed = Decimal(path["horizons"][horizon]["mae"]) / isd
            for pi, level in enumerate((80, 90)):
                pair = []
                for model in (challenger, reference):
                    quantile = forecasts[(model, *key)]["quantiles"][horizon][str(level)]
                    estimate = Decimal(quantile["bp"]) * spot / Decimal(10000) / isd
                    pair.append(_score_pinball(observed, estimate, level))
                grouped[key[0]][hi * 2 + pi].append(tuple(pair))
    return {day: [(sum(row[0] for row in cell) / len(cell),
                   sum(row[1] for row in cell) / len(cell)) for cell in cells]
            for day, cells in grouped.items()}


def _points_estimate(keys, forecasts, labels, challenger, reference):
    if not keys:
        return None
    per_date = defaultdict(lambda: defaultdict(lambda: [[] for _ in range(8)]))
    for key in keys:
        path = labels[key]
        spot = Decimal(path["anchor"])
        side_cells = per_date[key[2]][key[0]]
        for hi, horizon in enumerate(HORIZONS):
            actual = Decimal(path["horizons"][horizon]["mae"])
            for pi, level in enumerate((80, 90)):
                idx = hi * 2 + pi
                pair = []
                for model in (challenger, reference):
                    q = Decimal(forecasts[(model, *key)]["quantiles"][horizon][str(level)]["bp"])
                    pair.append(_score_pinball(actual, q * spot / Decimal(10000), level))
                side_cells[idx].append(tuple(pair))
    side_estimates = []
    for side in SIDES:
        by_date = per_date.get(side)
        if not by_date:
            continue
        cell_estimates = []
        for cell in range(8):
            date_rows = [date_cells[cell] for date_cells in by_date.values() if date_cells[cell]]
            if not date_rows:
                return None
            challenger_loss = sum(sum(pair[0] for pair in rows) / len(rows) for rows in date_rows)
            reference_loss = sum(sum(pair[1] for pair in rows) / len(rows) for rows in date_rows)
            if reference_loss == 0:
                return None
            cell_estimates.append((reference_loss - challenger_loss) / reference_loss)
        side_estimates.append(sum(cell_estimates) / 8)
    return sum(side_estimates) / len(side_estimates) if side_estimates else None


def _period_series(side_series):
    grouped = {"JUL_SEP": {side: {} for side in SIDES}, "OCT_NOV": {side: {} for side in SIDES}}
    for side, records in side_series.items():
        for day, rows in records.items():
            month = int(day[5:7])
            period = "JUL_SEP" if 7 <= month <= 9 else "OCT_NOV" if 10 <= month <= 11 else None
            if period:
                grouped[period][side][day] = rows
    return grouped["JUL_SEP"], grouped["OCT_NOV"]


def _combined_support(by_side):
    reasons = []
    for side, support in by_side.items():
        if support["status"] != "ASSESSABLE":
            reasons.extend(f"{side}:{reason}" for reason in support["reasons"])
    return {"status": "INCONCLUSIVE" if reasons else "ASSESSABLE", "reasons": reasons,
            "sideSupport": by_side}


def _verdict(support, primary, july, october, all_model, block10, points, guard_status):
    if support["status"] != "ASSESSABLE":
        return "INCONCLUSIVE", tuple(support["reasons"])
    if primary.get("estimate") is None or primary.get("interval") is None:
        return "INCONCLUSIVE", (primary.get("reason") or "UNAVAILABLE_INFERENCE",)
    lower, upper = primary["interval"]
    if upper < 0:
        return "FAIL", ("HARM",)
    if guard_status == "INCONCLUSIVE":
        return "INCONCLUSIVE", ("P90_GUARD_SUPPORT",)
    interval10 = block10.get("interval") if isinstance(block10, dict) else None
    lower10 = interval10[0] if isinstance(interval10, (list, tuple)) and len(interval10) == 2 else None
    p_july = july.get("estimate") if july else None
    p_oct = october.get("estimate") if october else None
    p_all = all_model.get("estimate")
    if (lower > 0 and primary["estimate"] >= Fraction(2, 100) and
        all(x is not None and x > 0 for x in (p_july, p_oct, p_all, lower10, points)) and
        guard_status != "BLOCK"):
        return "PASS", ()
    if upper < Fraction(2, 100):
        return "FAIL", ("NO_PRACTICAL_BENEFIT",)
    return "INCONCLUSIVE", ("GUARD_OR_PRECISION",)


def _nslr_all(dates, forecasts, labels, support, geometry, bindings):
    probabilities, provenance, event_by_key = {}, {}, {}
    # Prediction selections identify all chosen joint paths by exact source
    # input digest; side-specific value rows supply authenticated joint IDs.
    for key, observed in labels.items():
        event_by_key[key] = realized_event(observed, geometry[key]["ISD"]) \
            if geometry[key]["state"] == "VALID" else None
    for (model, day, minute, side), forecast in forecasts.items():
        key = (day, minute, side)
        if model not in MODELS:
            continue
        if forecast["state"] != "SUPPORTED":
            continue
        selected_paths = []
        selected_ids = []
        selected_support_ids, selected_value_ids = [], []
        for selection in forecast["selected"]:
            path = labels[(selection[0], selection[1], side)]
            if any(path["horizons"][h]["state"] != "COMPLETE" or
                   path["horizons"][h]["mae"] is None for h in HORIZONS):
                raise ValueError("selected historical joint path is not outcome-complete")
            selected_paths.append({"pathIdentity": path["joint"], "anchor": path["anchor"],
                                   "horizons": path["horizons"]})
            selected_ids.append(path["joint"])
            selected_support_ids.append(bindings["support"][selection[0]])
            selected_value_ids.append(bindings["value"][selection[0]])
        distance = geometry[key]["ISD"]
        if distance is None or geometry[key]["state"] != "VALID":
            continue
        record = nslr_record(selected_paths, labels[key]["anchor"], distance,
                             vector_version="IRACS-RLV-0.1",
                             support_identity={"candidate": bindings["support"][day],
                                               "orderedSelected": selected_support_ids},
                             value_identity={"candidate": bindings["value"][day],
                                             "orderedSelected": selected_value_ids},
                             expected_path_identities=selected_ids)
        probabilities[(model, *key)] = record["probability"]
        provenance[(model, *key)] = record
    return probabilities, provenance, event_by_key


def _evaluate_brier_calibration(condition, dates, scheduled, geometry, forecasts, labels,
                                probability, provenance, event_by_key, draws, bindings, support_rows):
    output = {}
    for pc, reference in (("PC3", "REF"), ("PC4", "REF-ALL")):
        side_date_pairs, g5_date_pairs = {}, {}
        side_results, side_event_support = {}, {}
        for side in SIDES:
            populations = reconcile_populations(
                scheduled, geometry, forecasts, labels, side=side,
                models=("R0", "REF", "REF-ALL"), comparison=("R0", reference))
            complete_keys = list(populations["G4"]["keys"])
            all_model_keys = list(populations["G5"]["keys"])
            side_date_pairs[side] = _brier_date_pairs(
                complete_keys, side, geometry, probability, event_by_key, "R0", reference)
            g5_date_pairs[side] = _brier_date_pairs(
                all_model_keys, side, geometry, probability, event_by_key, "R0", reference)
            any_clock_keys = common_population(geometry, forecasts, labels, side=side,
                models=("R0", reference), complete=True, min_clocks=1)
            any_clock_pairs = _brier_date_pairs(
                any_clock_keys, side, geometry, probability, event_by_key, "R0", reference)
            side_results.setdefault("any_clock_date_pairs", {})[side] = any_clock_pairs
            events = defaultdict(list)
            for key in complete_keys:
                events[key[0]].append(event_by_key[key])
            false_dates = sum(any(value is False for value in values) for values in events.values())
            true_dates = sum(any(value is True for value in values) for values in events.values())
            support = support_disposition(complete_keys, events=events, event_floor=15)
            if false_dates < 15 or true_dates < 15:
                support["status"] = "INCONCLUSIVE"
                if "INSUFFICIENT_EVENTS" not in support["reasons"]:
                    support["reasons"].append("INSUFFICIENT_EVENTS")
            side_event_support[side] = {"falseEventDates": false_dates,
                                        "trueEventDates": true_dates,
                                        "status": support["status"], "reasons": support["reasons"]}
            side_results[side] = {"G4Dates": populations["G4"]["dates"],
                                  "G5Dates": populations["G5"]["dates"],
                                  "eventSupport": side_event_support[side]}
        primary = paired_two_side_brier(side_date_pairs,
            identity=f"PKC|{condition}|{pc}|COMBINED|NSLR|5", block=5, draws=draws)
        block10 = paired_two_side_brier(side_date_pairs,
            identity=f"PKC|{condition}|{pc}|COMBINED|NSLR|10", block=10, draws=draws)
        all_model = paired_two_side_brier(g5_date_pairs,
            identity=f"PKC|{condition}|{pc}|G5|NSLR|5", block=5, draws=draws)
        any_clock = paired_two_side_brier(side_results["any_clock_date_pairs"],
            identity=f"PKC|{condition}|{pc}|ALL_DATES_ANY_CLOCK|NSLR|5", block=5, draws=draws)
        july_pairs, october_pairs = _period_series_brier(side_date_pairs)
        july = (paired_two_side_brier(july_pairs,
            identity=f"PKC|{condition}|{pc}|JUL-SEP|NSLR|5", block=5, draws=draws)
            if all(july_pairs[side] for side in SIDES) else None)
        october = (paired_two_side_brier(october_pairs,
            identity=f"PKC|{condition}|{pc}|OCT-NOV|NSLR|5", block=5, draws=draws)
            if all(october_pairs[side] for side in SIDES) else None)
        support_status = "ASSESSABLE" if all(x["status"] == "ASSESSABLE" for x in side_event_support.values()) else "INCONCLUSIVE"
        output[pc] = {"reference": reference, "estimate": primary,
                      "block10_sensitivity": block10, "all_model_G5": all_model,
                      "all_dates_any_clock": any_clock, "july_sep": july, "oct_nov": october,
                      "support": {"status": support_status, "sideSupport": side_event_support},
                      "side_results": side_results,
                      "prespecified_sensitivity": {
                          "block10": sensitivity_status(primary.get("estimate"), block10.get("estimate"),
                                                          block10.get("status") == "ASSESSABLE"),
                          "all_dates_any_clock": sensitivity_status(primary.get("estimate"),
                              any_clock.get("estimate"), any_clock.get("status") == "ASSESSABLE"),
                          "G5": sensitivity_status(primary.get("estimate"), all_model.get("estimate"),
                                                    all_model.get("status") == "ASSESSABLE")},
                      "verdict": _brier_verdict(primary, block10, all_model, july, october,
                                                side_event_support)}

    diagnostics = {side: {} for side in SIDES}
    for side in SIDES:
        auc_points = {}
        for model in MODELS:
            candidate_keys = [key for key in scheduled if key[2] == side and geometry[key]["state"] == "VALID"
                              and key in labels and (model, *key) in probability]
            complete_probabilities, complete_events = defaultdict(list), defaultdict(list)
            auc_rows = defaultdict(list)
            reliability_records = []
            all_probabilities, all_events = defaultdict(list), defaultdict(list)
            for key in candidate_keys:
                day = key[0]
                p = probability[(model, *key)]
                event = event_by_key[key]
                all_probabilities[day].append(p)
                all_events[day].append(event)
                reliability_records.append((day, p, event))
                complete = all(labels[key]["horizons"][h]["state"] == "COMPLETE" for h in HORIZONS)
                if complete:
                    complete_probabilities[day].append(p)
                    complete_events[day].append(event)
                    auc_rows[day].append((Fraction(p["numerator"], p["denominator"]), event))
            event_dates = {
                "false": sum(any(event is False for event in events) for events in complete_events.values()),
                "true": sum(any(event is True for event in events) for events in complete_events.values()),
            }
            event_ok = event_dates["false"] >= 15 and event_dates["true"] >= 15
            floor = support_disposition(candidate_keys, events=complete_events, event_floor=15)
            calibration = calibration_in_large(
                complete_probabilities, complete_events,
                identity=f"PKC|{condition}|CALIBRATION|{side}|{model}|5", block=5, draws=draws)
            auc = auc_interval(auc_rows, identity=f"PKC|{condition}|AUC|{side}|{model}|5",
                               block=5, draws=draws)
            if not event_ok:
                calibration["status"] = "INCONCLUSIVE"
                calibration["reason"] = "INSUFFICIENT_EVENTS"
                auc["status"] = "INCONCLUSIVE"
                auc["reason"] = "INSUFFICIENT_EVENTS"
            elif floor["status"] != "ASSESSABLE":
                calibration["status"] = "INCONCLUSIVE"
                calibration["reason"] = "INSUFFICIENT_DATE_SUPPORT"
                auc["status"] = "INCONCLUSIVE"
                auc["reason"] = "INSUFFICIENT_DATE_SUPPORT"
            auc_points[model] = {day: date_auc(rows) for day, rows in auc_rows.items()}
            partial_bounds = {"success": success_rate_bounds(all_events),
                              "brier": brier_bounds_by_date(all_probabilities, all_events)}
            completeness_counts = defaultdict(int)
            strata = _stratify(candidate_keys, side, model, geometry, probability, event_by_key, support_rows)
            diagnostics[side][model] = {
                "eventDates": event_dates,
                "outcomeCompleteness": dict(completeness_counts),
                "calibrationInLarge": calibration,
                "reliability": reliability_table(reliability_records),
                "auc": auc,
                "aucUnestimableDates": sorted(day for day, value in auc_points[model].items() if value is None),
                "discrimination": _discrimination_disposition(
                    auc, event_ok=event_ok, support_status=floor["status"]),
                "partialOutcomeBounds": partial_bounds,
                "stratification": strata,
                "nslrProvenance": _compact_provenance(
                    candidate_keys, model, provenance, bindings),
            }
            for key in candidate_keys:
                info = outcome_completeness(labels[key], geometry[key]["ISD"])
                completeness_counts[info["classification"]] += 1
            diagnostics[side][model]["outcomeCompleteness"] = dict(completeness_counts)
        diagnostics[side]["pairedAucDifferences"] = {
            reference: _auc_difference(auc_points["R0"], auc_points[reference])
            for reference in ("REF", "REF-ALL")}
    output["calibration_discrimination"] = diagnostics
    return output


def _compact_provenance(keys, model, provenance, bindings):
    """Keep exact selected-path lineage with shared identity dictionaries."""
    path_ids, support_ids, value_ids = [], [], []
    path_index, support_index, value_index = {}, {}, {}

    def intern(table, index, identity):
        token = canonical(identity).decode("utf-8")
        if token not in index:
            index[token] = len(table)
            table.append(identity)
        return index[token]

    records = {}
    for key in keys:
        record = provenance[(model, *key)]
        records[key[0] + "/" + str(key[1])] = {
            "J": record["J"], "n": record["n"],
            "probability": record["probability"],
            "marginalPassingCounts": record["marginalPassingCounts"],
            "vectorVersion": record["vectorVersion"],
            "orderedPathIdentityRefs": [intern(path_ids, path_index, item)
                                         for item in record["orderedPathIdentities"]],
            "supportArtifactIdentityRefs": {
                "candidate": intern(support_ids, support_index,
                                    record["supportArtifactIdentity"]["candidate"]),
                "orderedSelected": [intern(support_ids, support_index, item)
                                    for item in record["supportArtifactIdentity"]["orderedSelected"]]},
            "valueArtifactIdentityRefs": {
                "candidate": intern(value_ids, value_index,
                                    record["valueArtifactIdentity"]["candidate"]),
                "orderedSelected": [intern(value_ids, value_index, item)
                                    for item in record["valueArtifactIdentity"]["orderedSelected"]]},
        }
    return {"schema": "IRACS-PKC-C-S3-NSLR-PROVENANCE-INDEX-0.1",
            "pathIdentityTable": path_ids,
            "supportArtifactIdentityTable": support_ids,
            "valueArtifactIdentityTable": value_ids,
            "records": records}


def _auc_difference(challenger, reference):
    common = sorted(set(challenger) & set(reference))
    differences = [challenger[day] - reference[day] for day in common
                   if challenger[day] is not None and reference[day] is not None]
    return {"estimate": sum(differences, Fraction(0)) / len(differences) if differences else None,
            "dates": len(differences),
            "unestimableDates": [day for day in common if challenger[day] is None or reference[day] is None]}


def _stratify(keys, side, model, geometry, probabilities, events, support_rows):
    valid_isd = sorted(Decimal(row["ISD"]) for key, row in geometry.items()
                       if key[2] == side and row["state"] == "VALID")
    if not valid_isd:
        return {}
    cut1, cut2 = valid_isd[len(valid_isd) // 3], valid_isd[(2 * len(valid_isd)) // 3]
    groups = defaultdict(list)
    for key in keys:
        if key[2] != side or key not in events:
            continue
        day, minute, _ = key
        month = int(day[5:7])
        period = "APR_JUN" if month <= 6 else "JUL_SEP" if month <= 9 else "OCT_NOV"
        feature = support_rows[(day, minute)]
        cohort = "OPEN_COMPLETE" if feature.get("opening_complete") else "OPEN_INCOMPLETE"
        cohort += "/HISTORY_COMPLETE" if feature.get("history_complete") else "/HISTORY_INCOMPLETE"
        isd = Decimal(geometry[key]["ISD"])
        tercile = "ISD_LOW" if isd <= cut1 else "ISD_MID" if isd <= cut2 else "ISD_HIGH"
        probability = probabilities[(model, *key)]
        p = Fraction(probability["numerator"], probability["denominator"])
        event = events[key]
        strata = ("clock:" + str(minute), "month:" + f"{month:02d}", "period:" + period,
                  "opening_history:" + cohort, "isd_tercile:" + tercile)
        for stratum in strata:
            groups[stratum].append((p, event))
    result = {}
    for name, rows in sorted(groups.items()):
        known = [event for _prob, event in rows if event is not None]
        result[name] = {"count": len(rows), "complete": len(known),
                        "true": sum(event is True for event in known),
                        "false": sum(event is False for event in known),
                        "unknown": len(rows) - len(known),
                        "meanNSLR": sum((p for p, _ in rows), Fraction(0)) / len(rows),
                        "observedPassRate": (Fraction(sum(event is True for event in known), len(known))
                                             if known else None)}
    return result


def _brier_date_pairs(keys, side, geometry, probability, events, challenger, reference):
    by_date = defaultdict(list)
    for key in keys:
        if key[2] != side or events.get(key) is None:
            continue
        values = []
        for model in (challenger, reference):
            p = probability.get((model, *key))
            if p is None:
                raise ValueError("NSLR probability missing from reconciled outcome population")
            score = brier(p, events[key])
            if score is None:
                raise ValueError("complete event did not yield Brier score")
            values.append(score)
        by_date[key[0]].append(tuple(values))
    return {day: (sum((row[0] for row in rows), Fraction(0)) / len(rows),
                  sum((row[1] for row in rows), Fraction(0)) / len(rows))
            for day, rows in by_date.items()}


def _brier_verdict(primary, block10, all_model, july, october, side_support):
    if any(row["status"] != "ASSESSABLE" for row in side_support.values()):
        return "INCONCLUSIVE"
    if primary.get("estimate") is None or primary.get("interval") is None:
        return "INCONCLUSIVE"
    lower, upper = primary["interval"]
    if upper < 0:
        return "FAIL (HARM)"
    lower10 = (block10.get("interval") or (None, None))[0]
    all_estimate = all_model.get("estimate")
    july_estimate = july.get("estimate") if july else None
    october_estimate = october.get("estimate") if october else None
    if (lower is not None and lower > 0 and primary["estimate"] >= Fraction(2, 100)
            and lower10 is not None and lower10 > 0 and all_estimate is not None and all_estimate > 0
            and july_estimate is not None and july_estimate > 0
            and october_estimate is not None and october_estimate > 0):
        return "PASS"
    if upper < Fraction(2, 100):
        return "FAIL (NO PRACTICAL BENEFIT)"
    return "INCONCLUSIVE"


def _period_series_brier(side_series):
    grouped = {"JUL_SEP": {side: {} for side in SIDES},
               "OCT_NOV": {side: {} for side in SIDES}}
    for side, rows in side_series.items():
        for day, values in rows.items():
            month = int(day[5:7])
            period = "JUL_SEP" if 7 <= month <= 9 else "OCT_NOV" if 10 <= month <= 11 else None
            if period:
                grouped[period][side][day] = values
    return grouped["JUL_SEP"], grouped["OCT_NOV"]
