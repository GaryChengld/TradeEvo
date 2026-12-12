"""IR011-S4 Stage B structural preflight over the REAL sealed artifacts, up to the registered pre-scoring boundary.

Outcome-free. It reuses sealed RUN-006 (never reruns the census) and opens NO value-ledger file. The only outcome-side evidence it consumes is the
whitelisted G1 RUN-002 structural report. It verifies, on the real artifacts:
  1. identities: RUN-006 inventory hashes, decision seal, normalized-record chain, census receipt, manifest, calendar, protocol and registration;
  2. sealed-decision reuse: day inputs rebuilt from the 148 sealed worker files reproduce every sealed decision (3,848 records);
  3. populations: supported-date counts and pairwise populations recomputed from the rebuilt inputs equal the sealed census result;
  4. stream registry: the production registry (EXPLORATORY tier) equals the registered 83-stream registry and its independent recomputation;
  5. joins: entered keys derived from the sealed decisions equal the registered G1 list and every one has a value-ledger row (G1 RUN-002), and the G1
     manifest is exactly the sealed value inventory;
  6. receipt rejection: every receipt that exists is refused by the production launcher's receipt gate (s4_launcher, Repair 001), and no
     value file is read;
  7. guard handling: REF-ALL NOT_RECORDED, so PCMP1 (B = V11, REF-ALL) cannot pass: GUARD is always among its failed checks. Its first reason
     follows the registered failure order, so an earlier floor or unknown-share failure precedes GUARD (Audit 001 A08 wording correction).

Repair 001: run 002 uses the launcher for step 6 and the corrected step 7 wording. Run 001 (pre-repair) is retained unchanged as evidence.
The launcher derives its trusted expectations from a clean implementation tree, so this tool runs after the implementation commit.

Usage: python s4_stage_b_preflight.py RUN006_DIR G1_RESULT OUT_JSON [RUN_LABEL] [EXTRA_RECEIPT_JSON ...]
"""
from __future__ import annotations

import json
import sys
from hashlib import sha256
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "strategies/iracs/src/python"), str(REPO / "strategies/iracs/tools")]

from iracs import s4_launcher, s4_runner  # noqa: E402
from iracs.s3_broker import canonical  # noqa: E402
from iracs.s3_receipts import ReceiptError  # noqa: E402
from iracs.s3_runner import calendar_hash, pairwise_populations  # noqa: E402
from iracs.seqdecision_engine import build_stream_registry  # noqa: E402
from iracs.seqdecision_policy import VARIANTS  # noqa: E402
from types import SimpleNamespace  # noqa: E402

IRACS = REPO / "strategies/iracs"
S3 = IRACS / "research/IR011-S3-historical-support-census"
S4 = IRACS / "research/IR011-S4-readiness"
G1R2 = S4 / "g1-outcome-structural/r2"
EXPECT = {"decision_seal": "da0df322c4c259c5da568eeba74325fefd5a8e5e75869497061b95d8530c5154",
          "census_receipt": "6591709bf0177e5ff66b151badddd5bba1e64c90b5e4d61a0af228e9668cb724",
          "registry_hash": "31aab49cef24522fc9896dc7840b031596cc09e8886097c2db6f111fc8b4e150",
          "calendar_hash": "c9663ba89908304fee6288cc2c06011cbfe41a529431667e3677b5cd6c2dda3f"}


def sha(path) -> str:
    return sha256(Path(path).read_bytes()).hexdigest()


def main(run_dir: str, g1_result_path: str, out_path: str, run_label: str = "STAGE-B-RUN-001", *extra_receipts: str) -> dict:
    run, checks = Path(run_dir), {}
    result = json.loads((run / "census-result.json").read_bytes())
    seal_bytes = (run / "decision-seal.json").read_bytes()
    seal = json.loads(seal_bytes)
    calendar = tuple(seal["calendar"])
    # 1 identities ------------------------------------------------------------------------------------------------------------------------
    listed = {}
    for line in (run / "inventory.sha256").read_text().splitlines():
        digest, name = line.split(" *./", 1)
        listed[name] = digest
    top = {n: d for n, d in listed.items() if "/" not in n}
    mismatched = [n for n, d in top.items() if sha(run / n) != d]
    checks["inventory_hashes_match_every_top_level_file"] = {"files": len(top), "mismatched": mismatched, "pass": not mismatched}
    checks["decision_seal_identity"] = {"expected": EXPECT["decision_seal"], "file": sha(run / "decision-seal.json"), "result": result["decision_seal_sha256"],
                                        "pass": sha(run / "decision-seal.json") == result["decision_seal_sha256"] == EXPECT["decision_seal"]}
    census_receipt = json.loads((S3 / "s3-c-historical-census/census-receipt.json").read_bytes())
    checks["census_receipt_identity"] = {"pass": result["census_receipt_identity_sha256"] == census_receipt["receipt_identity_sha256"] == EXPECT["census_receipt"]}
    checks["calendar_identity"] = {"calendar_hash": calendar_hash(calendar), "dates": len(calendar),
                                   "pass": calendar_hash(calendar) == EXPECT["calendar_hash"] and len(calendar) == 148 and result["dates"] == 148}
    # 2 sealed-decision reuse -------------------------------------------------------------------------------------------------------------
    capability = result["exact_quantile_capability"]
    bodies, record_chain, n_records = [], sha256(), 0
    for day in calendar:
        raw = (run / f"workers/worker-{day}/day-{day}.json").read_bytes()
        body = json.loads(raw)
        stored = body["day_sha256"]
        if sha256(canonical({k: v for k, v in body.items() if k != "day_sha256"})).hexdigest() != stored:
            raise SystemExit(f"STOP: worker body for {day} does not match its identity")
        for record in body["records"]:
            record_chain.update(record["record_sha256"].encode() + b"\n")
            n_records += 1
        bodies.append(body)
    checks["normalized_record_chain"] = {"records": n_records, "chain": record_chain.hexdigest(),
                                         "pass": record_chain.hexdigest() == result["normalized_record_chain_sha256"] and n_records == result["normalized_record_count"] == 21312}
    data = s4_runner.rebuild_day_inputs(bodies, calendar, capability)
    reuse = s4_runner.verify_sealed_reuse(data, seal_bytes, EXPECT["decision_seal"])
    checks["sealed_decision_reuse"] = {**reuse, "variants": len(VARIANTS), "pass": reuse["decisions_equal_sealed"] and reuse["records"] == 148 * 26 == 3848}
    # 3 populations -----------------------------------------------------------------------------------------------------------------------
    from iracs.s3_runner import _variant_supported
    flags = {(item.day, v.id): _variant_supported(v, item) for item in data for v in VARIANTS}
    supported = {vid: sum(f for (_d, v), f in flags.items() if v == vid) for vid in sorted({v for _d, v in flags})}
    pairs = pairwise_populations([SimpleNamespace(day=d) for d in calendar], flags)
    checks["populations_equal_the_sealed_census"] = {"supported_dates_by_variant": supported == result["supported_dates_by_variant"],
                                                    "pairwise_populations": pairs == result["pairwise_populations"],
                                                    "pass": supported == result["supported_dates_by_variant"] and pairs == result["pairwise_populations"]}
    # 4 stream registry -------------------------------------------------------------------------------------------------------------------
    config, registration, reg_hash = s4_runner.load_s4_context(REPO)
    core = registration["protocol_core_hash"]
    registry = build_stream_registry(core, calendar, s4_runner.STREAM_TIER)
    registered = json.loads((S4 / "stream-registry-exploratory-148.json").read_bytes())
    verification = json.loads((S4 / "stream-registry-verification.json").read_bytes())
    checks["stream_registry"] = {"streams": len(registry), "registered_streams": len(registered["streams"]),
                                 "equals_registered_registry": registry == registered["streams"], "independent_verification_passed": verification["all_checks_passed"],
                                 "registry_hash_matches_verification": verification["stream_registry_hash"] == EXPECT["registry_hash"],
                                 "registered_secondary_ids_without_a_stream": verification["registered_secondary_ids_without_a_stream"],
                                 "pass": registry == registered["streams"] and verification["all_checks_passed"] and verification["stream_registry_hash"] == EXPECT["registry_hash"]}
    # 5 joins -----------------------------------------------------------------------------------------------------------------------------
    entered = sorted({(r["day"], r["clock"], r["side"]) for r in seal["records"] if r["action"] == "ENTER"})
    g1_keys = json.loads((G1R2 / "g1-entered-keys.json").read_bytes())["keys"]
    g1 = json.loads(Path(g1_result_path).read_bytes())
    insp = g1["inspection"]
    g1_manifest = json.loads((G1R2 / "g1-outcome-manifest.json").read_bytes())
    census_manifest = json.loads((S3 / "s3-c-historical-census/census-manifest.json").read_bytes())
    sealed_values = {rel: e for rel, e in census_manifest["inventory"]["values"].items() if e["role"] == "records"}
    checks["joins"] = {"entered_keys_from_sealed_decisions": len(entered), "equals_registered_g1_list": [list(k) for k in entered] == g1_keys,
                       "g1_run_entered_keys_with_a_ledger_row": insp["entered_keys_with_a_ledger_row"], "g1_join_coverage_complete": insp["entered_key_join_coverage_complete"],
                       "g1_manifest_equals_the_sealed_value_inventory": g1_manifest["inventory"]["values"] == sealed_values,
                       "g1_findings": insp["findings"], "g1_receipt_binds_this_manifest": g1["manifest_sha256"] == g1_manifest["manifest_sha256"],
                       "pass": [list(k) for k in entered] == g1_keys and insp["entered_key_join_coverage_complete"] and insp["entered_keys_total"] == len(entered)
                       and g1_manifest["inventory"]["values"] == sealed_values and not insp["findings"] and not g1["forbidden_modules_loaded"]}
    # 6 receipt rejection -----------------------------------------------------------------------------------------------------------------
    candidates = {"draft_scoring_receipt_v4": S4 / "draft-scoring-receipt-v4-unauthorized.json",
                  "draft_scoring_receipt_v5": S4 / "final/draft-scoring-receipt-v5-unauthorized.json",
                  "g1_outcome_structural_receipt": G1R2 / "g1-structural-receipt.json",
                  "s3_b2_structural_receipt": S3 / "s3-b2-structural-inspection/structural-inspection-receipt.json",
                  "s3_c_census_receipt": S3 / "s3-c-historical-census/census-receipt.json"}
    for extra in extra_receipts:
        candidates[Path(extra).stem] = Path(extra)
    trusted = s4_launcher.derive_trusted("PRODUCTION", s4_launcher.Roots(run006=run, values=Path("."), runs=Path(".")), evidence="report", measure=False)
    reads, refused = s4_launcher.value_reads(), {}
    for name, path in candidates.items():
        try:
            s4_launcher.authenticate_receipt("PRODUCTION", json.loads(path.read_bytes()), trusted, "S4-RUN-001")
            refused[name] = "NOT_REFUSED"
        except ReceiptError as exc:
            refused[name] = "REFUSED: " + str(exc)[:110]
    calls = s4_launcher.value_reads() - reads
    checks["receipt_rejection"] = {"gate": "s4_launcher.authenticate_receipt (PRODUCTION)", "receipts": refused, "value_files_read": calls,
                                   "scoring_execution_enabled": s4_launcher.SCORING_EXECUTION_ENABLED,
                                   "pass": all(v.startswith("REFUSED") for v in refused.values()) and not calls and not s4_launcher.SCORING_EXECUTION_ENABLED}
    # 7 guard handling --------------------------------------------------------------------------------------------------------------------
    guards = result["guard_status_recorded"]
    checks["guard_handling"] = {"REF-ALL_all_cells_NOT_RECORDED": set(guards["REF-ALL"].values()) == {"NOT_RECORDED"},
                                "R0_and_REF_all_cells_ADEQUATE": set(guards["R0"].values()) == set(guards["REF"].values()) == {"ADEQUATE"},
                                "PCMP1_B_is_V11_which_uses_REF_ALL": [v.predictor for v in VARIANTS if v.id == "V11"] == ["RALL"],
                                "consequence": ("PCMP1 cannot pass: GUARD is always among its failed checks. Its first reason follows the registered "
                                                "failure order (coverage, decision-discordant, outcome-discordant, SAFE entries, unknown share, guard, "
                                                "undefined statistic, side floor), so an earlier failure precedes GUARD. Registered; not altered."),
                                "pass": set(guards["REF-ALL"].values()) == {"NOT_RECORDED"} and set(guards["R0"].values()) == set(guards["REF"].values()) == {"ADEQUATE"}}
    boundary = {"outcome_value_files_opened_by_this_preflight": 0, "outcome_values_computed": False, "safe_unsafe_classified": False, "bootstrap_run": False,
                "scoring_started": False, "census_rerun": False, "sealed_run_006_artifacts_modified": False}
    report = {"schema": "IRACS-IR011-S4-STAGE-B-PREFLIGHT-0.1", "run": run_label, "protocol_core_hash": core, "run_006_dir_name": run.name,
              "checks": checks, "boundary": boundary, "all_passed": all(c["pass"] for c in checks.values())}
    Path(out_path).write_bytes(json.dumps(report, sort_keys=True, indent=1).encode() + b"\n")
    return {"all_passed": report["all_passed"], "failed": [k for k, c in checks.items() if not c["pass"]]}


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:])))
