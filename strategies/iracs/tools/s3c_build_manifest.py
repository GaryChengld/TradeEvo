"""IR011-S3-C: build the census artifact manifest from the accepted S3-B2 final manifest.

The structural manifest is never modified. The census manifest keeps only what the dedicated census path may read:
forecast, support and geometry RECORDS files, and the sealed value RECORDS files of every date (identity and size come from
the sealed IR010 inventory; no value file is opened or hashed here). Control, guard, D02, evaluation and DELAY5 entries are
dropped; the guard status comes from the owner-accepted sealed projection, never from the raw D02 source.

Usage: python s3c_build_manifest.py STRUCTURAL_MANIFEST OUT_MANIFEST
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "strategies/iracs/src/python")]
from iracs.s3_adapters import REAL_REPRESENTATION  # noqa: E402
from iracs.s3_broker import manifest_identity  # noqa: E402

VALUE_CONTRACT = "IRACS-DATA-0.2"
BINDING = {"pool": "SHARED", "profile": "B", "limit": "1.0"}


def build(structural: dict) -> dict:
    inv = {}
    for kind in ("forecast", "support", "geometry"):
        inv[kind] = {rel: dict(e) for rel, e in structural["inventory"][kind].items() if e["role"] == "records"}
        days = sorted(e["day"] for e in inv[kind].values())
        if days != sorted(structural["calendar"]):
            raise SystemExit(f"STOP: {kind} records do not cover the registered calendar exactly once")
    values = {}
    for day, files in structural["value_metadata"]["files"].items():
        rec = files["records"]
        values[rec["path"]] = {"bytes": rec["bytes"], "day": day, "role": "records", "sha256": rec["sha256"]}
    if sorted(e["day"] for e in values.values()) != sorted(structural["calendar"]):
        raise SystemExit("STOP: sealed value inventory does not cover the registered calendar exactly once")
    inv["values"] = values
    roots = {k: structural["roots"][k] for k in ("forecast", "support", "geometry")}
    roots["values"] = roots["forecast"]  # value ledgers live under the IR010 ledger root (relative paths include ledgers/...)
    keep = ("calendar", "calendar_sha256", "tier", "registered_lineage", "release_index", "lineage_expect", "pins",
            "exact_quantile_capability", "exact_quantile_capability_evidence", "geometry_inventory")
    m = {k: structural[k] for k in keep if k in structural}
    m.update({"schema": "IRACS-IR011-S3-ARTIFACT-MANIFEST-0.4", "scope": "OUTCOME_FREE_HISTORICAL_CENSUS",
              "representation": REAL_REPRESENTATION, "registered_binding": BINDING, "value_contract": VALUE_CONTRACT,
              "value_contract_status": ("REGISTERED_BY_THE_PRODUCER_RULE (value row contract equals the support contract IRACS-DATA-0.2); "
                                        "first authorized value read verifies it and the run STOPS on any difference"),
              "roots": roots, "inventory": inv, "parent_structural_manifest_sha256": structural["manifest_sha256"],
              "denied": ["evaluation", "delay5", "d02_raw_source", "control_ledgers", "current_or_later_date_values"],
              "guard_source": "SEALED_D02_PROJECTION_ACCEPTED_BY_OWNER (R0 8/8 ADEQUATE, REF 8/8 ADEQUATE, REF-ALL NOT_RECORDED)"})
    m["manifest_sha256"] = manifest_identity(m)
    return m


def main(structural_path: str, out_path: str) -> None:
    structural = json.loads(Path(structural_path).read_bytes())
    m = build(structural)
    Path(out_path).write_bytes(json.dumps(m, sort_keys=True, indent=1).encode() + b"\n")
    print(json.dumps({"manifest_sha256": m["manifest_sha256"], "files": {k: len(v) for k, v in m["inventory"].items()},
                      "value_bytes": sum(e["bytes"] for e in m["inventory"]["values"].values())}))


if __name__ == "__main__":
    main(*sys.argv[1:3])
