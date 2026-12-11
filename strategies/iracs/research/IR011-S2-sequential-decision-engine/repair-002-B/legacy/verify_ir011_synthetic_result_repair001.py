"""Independent, read-only verifier for S2 synthetic result bytes and statistics."""

from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))

from iracs.seqdecision_config import load_engine_config  # noqa: E402
from iracs.seqdecision_protocol import canonical_json_bytes, load_and_validate_registration  # noqa: E402


def frac_text(value):
    if value is None:
        return None
    value = Fraction(value)
    return f"{value.numerator}/{value.denominator}"


def independent_estimand(rows):
    n = len(rows)
    if not n:
        return None
    total_e = total_s = total_u = total_k = 0
    for row in rows:
        action = row["decision"][0]
        outcome = row["outcome"]
        e = int(action == "ENTER")
        s = int(e and outcome == "SAFE")
        u = int(e and outcome == "UNSAFE")
        k = int(e and outcome == "UNKNOWN")
        total_e += e
        total_s += s
        total_u += u
        total_k += k
    cov, sey, uey, unk = (Fraction(v, n) for v in (total_e, total_s, total_u, total_k))
    conditional = Fraction(total_u, total_e) if total_e else None
    return {
        "coverage": frac_text(cov), "sey": frac_text(sey), "uey": frac_text(uey),
        "unknown_yield": frac_text(unk), "conditional_breach": frac_text(conditional),
        "sey_bounds": [frac_text(Fraction(total_s,n)), frac_text(Fraction(total_s+total_k,n))],
        "uey_bounds": [frac_text(Fraction(total_u,n)), frac_text(Fraction(total_u+total_k,n))],
        "conditional_bounds": ([frac_text(Fraction(total_u,total_e)),
                                frac_text(Fraction(total_u+total_k,total_e))]
                               if total_e else None),
    }


def indicator(row, metric, treatment, role):
    action, _clock, _side = row["decision"]
    if action != "ENTER":
        return 0
    outcome = row["outcome"]
    if outcome == "SAFE":
        return int(metric == "sey")
    if outcome == "UNSAFE":
        return int(metric == "uey")
    if outcome != "UNKNOWN":
        raise ValueError(f"entered row has invalid outcome class: {outcome}")
    allocated_safe = ((treatment == "ADVERSE" and role == "B") or
                      (treatment == "FAVOURABLE" and role == "A"))
    return int((metric == "sey") == allocated_safe)


def point_values(a_rows, b_rows, mask):
    selected = [i for i, keep in enumerate(mask) if keep]
    if not selected:
        return {"dSEY_adverse": None, "dUEY_adverse": None,
                "dSEY_favourable": None, "dUEY_favourable": None}
    values = {}
    for treatment in ("ADVERSE", "FAVOURABLE"):
        for metric in ("sey", "uey"):
            a = sum(indicator(a_rows[i], metric, treatment, "A") for i in selected)
            b = sum(indicator(b_rows[i], metric, treatment, "B") for i in selected)
            values[f"d{metric.upper()}_{treatment.lower()}"] = frac_text(Fraction(a-b,len(selected)))
    return values


def _mask_for(result, comparison_id, population_id, dates):
    if population_id in {"FULL", "FULL_BLOCK10_SENSITIVITY"}:
        return tuple(True for _ in dates)
    if population_id.startswith("MONTH_"):
        month = population_id.split("_",1)[1]
        return tuple(day[5:7] == month for day in dates)
    if population_id.startswith("SIDE_"):
        return tuple(True for _ in dates)
    flags = result["support_population_flags"][comparison_id]
    field = {"SUPPORTED_A":"supported_A", "SUPPORTED_B":"supported_B",
             "COMMON_SUPPORT":"common_support"}.get(population_id)
    if field is None or flags["dates"] != list(dates):
        raise ValueError("unsupported population identity or dates mismatch")
    return tuple(flags[field])


def _rows_for(result, variant_id, population_id, comparison_id):
    if population_id.startswith("SIDE_"):
        side = population_id.split("_",1)[1]
        for key, rows_by_variant in result["side_restricted_date_results"].items():
            if key.endswith(f":{side}") and variant_id in rows_by_variant:
                return rows_by_variant[variant_id]
        raise ValueError(f"side-restricted records missing for {variant_id}/{side}")
    return result["date_results"][variant_id]


def verify_object(result):
    registration = load_and_validate_registration(ROOT)
    config = load_engine_config(ROOT)
    if result.get("schema") != "IRACS-SEQDECISION-0.1-SYNTHETIC-RESULT-1":
        raise ValueError("wrong result schema")
    if result.get("data_tier") != "SYNTHETIC":
        raise PermissionError("result tier is not synthetic")
    if result.get("protocol_core_hash") != registration["protocol_core_hash"] or \
            result.get("protocol_core_hash") != config["protocol_core_hash"]:
        raise ValueError("protocol identity mismatch")
    if result.get("registration_hash") != config["registration_hash"]:
        raise ValueError("registration identity mismatch")
    if result.get("historical_access") is not False or result.get("historical_scoring") is not False:
        raise PermissionError("result claims historical access or scoring")
    if result.get("delay5") != "NOT_ASSESSABLE" or \
            result.get("configuration_robustness") != "NOT_ASSESSABLE":
        raise ValueError("registered scope limitations were not preserved")
    dates = result.get("calendar")
    if not isinstance(dates, list) or dates != sorted(set(dates)) or \
            result.get("decision_record_count") != 26 * len(dates):
        raise ValueError("synthetic decision calendar/count mismatch")
    records = result.get("decision_records", [])
    if len(records) != result["decision_record_count"]:
        raise ValueError("sealed decision records are incomplete")
    decision_body = {
        "schema": "IRACS-SEQDECISION-0.1-DECISION-SEAL-1",
        "phase": "DECISIONS_ONLY", "calendar": dates,
        "protocol_core_hash": result["protocol_core_hash"],
        "registration_hash": result["registration_hash"],
        "records": records,
    }
    seal_hash = hashlib.sha256(canonical_json_bytes(decision_body)).hexdigest()
    if seal_hash != result.get("decision_seal_sha256"):
        raise ValueError("decision seal recomputation mismatch")
    if result.get("preflight", {}).get("scoring_started") is not False or \
            result.get("preflight", {}).get("outcome_fields_opened") is not False:
        raise ValueError("preflight role boundary mismatch")
    if result.get("preflight", {}).get("result_artifacts_created") is not False:
        raise ValueError("preflight publication boundary mismatch")
    primary = result.get("primary_comparisons", {})
    block10 = result.get("primary_block10_sensitivity", {})
    secondary = result.get("secondary_comparisons", {})
    if set(primary) != {f"PCMP{i}" for i in range(1, 6)} or set(block10) != set(primary):
        raise ValueError("primary comparison inventory mismatch")
    if len(secondary) != 38:
        raise ValueError("synthetic secondary comparison inventory mismatch")
    all_comparisons = [*primary.values(), *block10.values(), *secondary.values()]
    for comparison in all_comparisons:
        expected = 0 if comparison.get("status") == "NOT_EVALUABLE" else 10_000
        if comparison.get("draw_count") != expected:
            raise ValueError("registered comparison draw count mismatch")
        if expected:
            for interval in comparison.get("intervals", {}).values():
                if interval.get("draw_count") != 10_000:
                    raise ValueError("comparison interval omitted registered draws")

    # Recompute each variant's date-level estimands without production helpers.
    estimates = result.get("date_level_estimands", {})
    for variant, rows in result["date_results"].items():
        expected = independent_estimand(rows)
        if expected is None:
            raise ValueError("empty date-level estimand")
        for treatment in ("adverse", "favourable"):
            actual = estimates[variant][treatment]
            for key, value in expected.items():
                if actual.get(key) != value:
                    raise ValueError(f"date-level estimand mismatch: {variant}/{treatment}/{key}")

    # Recompute paired point estimands by role, including secondary populations.
    tables = ((primary, "FULL"), (block10, "FULL_BLOCK10_SENSITIVITY"), (secondary, None))
    for table, fixed_population in tables:
        for comparison_id, comparison in table.items():
            if comparison.get("status") == "NOT_EVALUABLE":
                continue
            population = fixed_population or comparison["population_id"]
            a_rows = _rows_for(result, comparison["A"], population, comparison_id)
            b_rows = _rows_for(result, comparison["B"], population, comparison_id)
            if population in {"SUPPORTED_A", "SUPPORTED_B", "COMMON_SUPPORT"}:
                support_comparison_id = (comparison_id.split("-")[1]
                                         if comparison_id.startswith("SCMP13-")
                                         else comparison.get("source_comparison_id", ""))
                mask = _mask_for(result, support_comparison_id, population, dates)
            else:
                mask = tuple(True for _ in dates)
            expected = point_values(a_rows, b_rows, mask)
            if comparison.get("point_estimates") != expected:
                raise ValueError(f"paired point estimate mismatch: {comparison_id}")

    hindsight = result.get("non_executable_hindsight_diagnostic", {})
    if hindsight.get("label") != "NON-EXECUTABLE" or hindsight.get("used_for_policy_or_verdict") is not False:
        raise ValueError("hindsight diagnostic boundary mismatch")
    return {
        "status": "PASS", "decision_seal_sha256": seal_hash,
        "protocol_core_hash": registration["protocol_core_hash"],
        "calendar_dates": len(dates), "decision_records": len(records),
        "primary_comparisons": len(primary), "block10_comparisons": len(block10),
        "secondary_comparisons": len(secondary),
        "estimands_independently_recomputed": len(estimates),
        "paired_point_estimates_independently_recomputed": len(all_comparisons),
        "delay5": result["delay5"],
        "configuration_robustness": result["configuration_robustness"],
    }


def verify(path: Path) -> dict:
    raw = path.read_bytes()
    result = json.loads(raw.decode("utf-8"))
    if raw != canonical_json_bytes(result):
        raise ValueError("result is not canonical JSON")
    summary = verify_object(result)
    summary["result_sha256"] = hashlib.sha256(raw).hexdigest()
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.result), sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
