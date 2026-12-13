"""IR011-S4 S4-RUN-001: scrub the sealed result.json down to its registered AGGREGATE sections (no per-date rows, no decision records, no
per-date hindsight lists, no path identities). Reads the owner-released copy, never the protected run directory. Reads no value file.

    python3 -I -B make_aggregates.py RESULT_JSON OUT_JSON
"""
import hashlib
import json
import sys
from pathlib import Path

KEEP = ["schema", "run_id", "launch_mode", "data_tier", "tier_label", "primary_result_label", "protocol_core_hash", "registration_hash",
        "decision_seal_sha256", "scoring_receipt_identity_sha256", "decision_record_count", "sealed_decision_reuse", "historical_access",
        "historical_scoring", "preflight", "receipt_bindings", "guard_statuses", "guard_evidence", "primary_comparisons",
        "primary_block10_sensitivity", "secondary_comparisons", "date_level_estimands", "availability_decomposition", "support_population_counts",
        "taxonomy_state_counts", "taxonomy_reason_counts", "c1_conflict_wait_aggregates", "entry_clock_distribution", "until_1545_diagnostic",
        "structurally_not_evaluable", "structural_not_evaluable_reporting", "configuration_robustness", "delay5", "side_restricted_decision_seals"]
DERIVED_DROP = {"evolution_diagnostics": ("recovery_events", "nslr_continuity"),            # per-date and path-identity lists
                "non_executable_hindsight_diagnostic": ("by_variant",)}                      # per-date hindsight lists
OMITTED = ["calendar", "date_results", "decision_records", "side_restricted_date_results", "support_population_flags",
           "evolution_diagnostics.*.recovery_events", "evolution_diagnostics.*.by_kind.N.nslr_continuity", "non_executable_hindsight_diagnostic.by_variant"]
NEVER_RELEASED = {"end", "missing", "expected", "valid", "observedMae", "mae", "bp", "timeToMae"}   # field scope: never_released_or_used


def scan(obj, path="$"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in NEVER_RELEASED:
                raise SystemExit(f"STOP: never-released field {k!r} at {path}")
            scan(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            scan(v, f"{path}[{i}]")


def main(src: str, dst: str) -> None:
    raw = Path(src).read_bytes()
    res = json.loads(raw)
    out = {"_extract": {"source_result_json_sha256": hashlib.sha256(raw).hexdigest(), "source_bytes": len(raw),
                        "omitted_sections": OMITTED, "note": "aggregate sections copied unchanged; nothing recomputed"}}
    for k in KEEP:
        out[k] = res[k]
    for k, drop in DERIVED_DROP.items():
        sec = res[k]
        if k == "evolution_diagnostics":
            out[k] = {v: {kk: vv for kk, vv in d.items() if kk not in drop} for v, d in sec.items()}
            for d in out[k].values():
                d["by_kind"] = {kind: {kk: vv for kk, vv in body.items() if kk not in drop} for kind, body in d["by_kind"].items()}
        else:
            out[k] = {kk: vv for kk, vv in sec.items() if kk not in drop}
    scan(out)
    text = json.dumps(out, sort_keys=True, indent=1, ensure_ascii=False) + "\n"
    Path(dst).write_bytes(text.encode("utf-8"))
    print(f"wrote {dst}: {len(text)} bytes, sha256 {hashlib.sha256(text.encode()).hexdigest()}; sections kept {len(KEEP) + len(DERIVED_DROP)}; scan: no never-released field names")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
