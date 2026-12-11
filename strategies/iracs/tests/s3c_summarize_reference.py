"""IR011-S3-C outcome-free census summary (reports A to E) from the persisted census outputs. No outcome is read.

Usage: python s3c_summarize.py CENSUS_OUT_DIR SUMMARY_JSON
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "strategies/iracs/src/python")]
from iracs.seqdecision_evaluation import PRIMARY_COMPARISONS  # noqa: E402

PRED = ("R0", "REF", "RALL")
GATES = ("AD1", "AD2", "NS1", "NS2")
LEVEL = {15: 90, 30: 80, 60: 90, 120: 90}


def req(level, n):
    return (level * (n + 1) + 99) // 100


def admissible(r, gate):
    if not (r["sessionValid"] and r["geometryAvailable"] and r["validEstimateAvailable"]) or r["n"] is None or r["J"] is None:
        return False
    for h in (15, 30, 60, 120):
        p = 90 if gate == "AD2" and h == 30 else LEVEL[h]
        if r["marginalPassingCounts"][str(h)] < req(p, r["n"]):
            return False
    if gate == "NS1" and r["J"] < (4 * r["n"] + 4) // 5:
        return False
    if gate == "NS2" and r["J"] < (9 * r["n"] + 9) // 10:
        return False
    return True


def main(out_dir, summary_path):
    out = Path(out_dir)
    records = [json.loads(x) for x in (out / "normalized-records.jsonl").read_text(encoding="utf-8").splitlines() if x]
    seal = json.loads((out / "decision-seal.json").read_bytes())
    result = json.loads((out / "census-result.json").read_bytes())
    calendar = seal["calendar"]
    A = {}  # predictor availability
    for p in PRED:
        rs = [r for r in records if r["predictor"] == p]
        month = defaultdict(Counter)
        for r in rs:
            m = r["day"][:7]
            month[m]["records"] += 1
            month[m]["valid_estimate"] += r["validEstimateAvailable"]
            month[m]["supported_flag"] += r["causalAvailable"]
            month[m]["geometry_available"] += r["geometryAvailable"]
        dates_supported = {d: any(r["causalAvailable"] and r["geometryAvailable"] for r in rs if r["day"] == d) for d in calendar}
        A[p] = {"records": len(rs), "current_inputs_available": sum(r["currentInputsAvailable"] for r in rs),
                "valid_estimate": sum(r["validEstimateAvailable"] for r in rs), "geometry_available": sum(r["geometryAvailable"] for r in rs),
                "registered_supported_flag": sum(r["causalAvailable"] for r in rs),
                "taxonomy_by_status": dict(Counter(r["normalizedEstimateStatus"] for r in rs)),
                "reasons": dict(Counter(str(r["reasonCode"]) for r in rs)),
                "source_state_reason": dict(Counter(f"{r['sourceState']}/{r['sourceReason']}" for r in rs)),
                "geometry_state": dict(Counter(r["geometryState"] for r in rs)),
                "dates_with_any_supported_clock": sum(dates_supported.values()), "full_calendar_dates": len(calendar),
                "monthly": {m: dict(c) for m, c in sorted(month.items())},
                "monthly_dates_supported": {m: sum(v for d, v in dates_supported.items() if d[:7] == m) for m in sorted({d[:7] for d in calendar})}}
    B = {}
    for p in PRED:
        for side in ("PCS", "CCS"):
            rs = [r for r in records if r["predictor"] == p and r["side"] == side]
            estimated = [r for r in rs if r["validEstimateAvailable"] and r["geometryAvailable"] and r["sessionValid"] and r["n"] is not None and r["J"] is not None]
            cell = {"full_clock_denominator": len(rs), "supported_clock_denominator": len(estimated)}
            for g in GATES:
                n_adm = sum(admissible(r, g) for r in estimated)
                cell[g] = {"admissible": n_adm, "share_of_full": n_adm / len(rs), "share_of_supported": (n_adm / len(estimated)) if estimated else None}
            # incremental NSLR filtering: AD1 -> AD1 and AD2 -> AD2 and NS1 -> AD2 and NS2 ...
            ad1 = [r for r in estimated if admissible(r, "AD1")]
            cell["incremental"] = {"AD1": len(ad1), "AD1_and_AD2": sum(admissible(r, "AD2") for r in ad1),
                                   "AD1_and_NS1": sum(admissible(r, "NS1") for r in ad1), "AD1_and_NS2": sum(admissible(r, "NS2") for r in ad1),
                                   "NS1_not_NS2_impossible_check": sum(admissible(r, "NS2") and not admissible(r, "NS1") for r in estimated)}
            B[f"{p}|{side}"] = cell
    by_variant = defaultdict(list)
    for d in seal["records"]:
        by_variant[d["variant_id"]].append(d)
    C = {}
    for vid, ds in sorted(by_variant.items()):
        ent = [d for d in ds if d["action"] == "ENTER"]
        trace = [t for d in ds for t in d["trace"]]
        evo = [e for d in ds for e in d["evolution"]]
        c = {"dates": len(ds), "supported_dates": sum(d["supported"] for d in ds), "actions": dict(Counter(d["action"] for d in ds)),
             "entry_count": len(ent), "coverage_full_calendar": len(ent) / len(ds),
             "coverage_of_supported_dates": (len(ent) / sum(d["supported"] for d in ds)) if sum(d["supported"] for d in ds) else None,
             "no_trade_reasons": dict(Counter(d["reason"] for d in ds if d["action"] == "NO_TRADE")),
             "not_evaluable_dates": sum(d["action"] == "NOT_EVALUABLE" for d in ds),
             "entry_clock": dict(sorted(Counter(d["clock"] for d in ent).items())), "entry_side": dict(Counter(d["side"] for d in ent)),
             "conflict_waits": sum(d["conflict_waits"] for d in ds), "dates_with_conflict_wait": sum(d["conflict_waits"] > 0 for d in ds),
             "persistence_not_met_clock_sides": sum(1 for t in trace if t["base_admissible"] and t["reason"] == "PERSISTENCE_NOT_MET"),
             "evolution_status": dict(Counter(f"{e['diagnostic_kind']}:{e['status']}" for e in evo)) if evo else {},
             "evolution_attribution": dict(Counter(f"{e['diagnostic_kind']}:{h.get('attribution')}" for e in evo if e["diagnostic_kind"] in "UA"
                                                   for h in (e.get("horizons") or {}).values())) if evo else {}}
        if vid in ("V15", "V16"):
            both = 0
            for d in ent:
                at_clock = [t for t in d["trace"] if t["clock"] == d["clock"]]
                both += all(t["admissible"] for t in at_clock) and len(at_clock) == 2
            c["c2_tiebreaks_applied"] = both
        C[vid] = c
    D = {}
    for comp in PRIMARY_COMPARISONS:
        da = {d["day"]: d for d in by_variant[comp.a]}
        db = {d["day"]: d for d in by_variant[comp.b]}
        sa = {k for k, d in da.items() if d["supported"]}
        sb = {k for k, d in db.items() if d["supported"]}
        common = sorted(sa & sb)
        disc = [k for k in common if (da[k]["action"], da[k]["clock"], da[k]["side"]) != (db[k]["action"], db[k]["clock"], db[k]["side"])]
        disc_full = [k for k in calendar if (da[k]["action"], da[k]["clock"], da[k]["side"]) != (db[k]["action"], db[k]["clock"], db[k]["side"])]
        cov_a = sum(da[k]["action"] == "ENTER" for k in common) / len(common) if common else None
        cov_b = sum(db[k]["action"] == "ENTER" for k in common) / len(common) if common else None
        D[comp.id] = {"a": comp.a, "b": comp.b, "calendar": len(calendar), "supported_a": len(sa), "supported_b": len(sb), "common_support": len(common),
                      "unsupported_either": len(calendar) - len(common), "decision_discordant_dates_common_support": len(disc),
                      "decision_discordant_dates_full_calendar": len(disc_full), "entries_a_common": sum(da[k]["action"] == "ENTER" for k in common),
                      "entries_b_common": sum(db[k]["action"] == "ENTER" for k in common),
                      "observable_coverage_floor_0.15": {"a": cov_a, "a_status": None if cov_a is None else ("MET" if cov_a >= 0.15 else "NOT_MET"),
                                                          "b": cov_b, "b_status": None if cov_b is None else ("MET" if cov_b >= 0.15 else "NOT_MET")},
                      "observable_decision_discordance_floor_15": "MET" if len(disc) >= 15 else "NOT_MET",
                      "not_reported": "outcome-discordance floor, SAFE entries, UNKNOWN outcome share and any verdict (outcome-dependent; unauthorized)"}
    E = {}
    for p in PRED:
        rs = [r for r in records if r["predictor"] == p]
        wit = Counter()
        for r in rs:
            for w in r["quantileWitness"].values():
                wit[w["status"]] += 1
        E[p] = {"capability": result["exact_quantile_capability"][p], "quantile_availability": dict(Counter(r["quantileAvailability"] for r in rs)),
                "witness_status": dict(wit), "valid_witnesses": wit.get("CONSISTENT", 0), "permitted_local_absence": sum(v for k, v in wit.items() if k in ("CONSISTENT_UNSUPPORTED", "ORDER_MISMATCH")),
                "exact_order_mismatch": wit.get("ORDER_MISMATCH", 0), "unsupported_rank": wit.get("CONSISTENT_UNSUPPORTED", 0),
                "structural_absence": sum(r["quantileAvailability"] == "STRUCTURAL_ABSENCE" for r in rs),
                "integrity_failures_in_a_completed_run": 0,  # an integrity violation stops the run, so a completed run has none by construction; the access audit is verified separately
                 "tied_exact_values": sum(1 for r in rs for w in r["quantileWitness"].values() if w.get("tie_width", 1) > 1)}
    summary = {"schema": "IRACS-IR011-S3-C-CENSUS-SUMMARY-0.1", "dates": len(calendar), "normalized_records": len(records), "decision_records": len(seal["records"]),
               "decision_seal_sha256": result["decision_seal_sha256"], "A_predictor_availability": A, "B_risk_admission": B, "C_sequential_policies": C,
               "D_primary_comparisons": D, "E_exact_q_diagnostics": E, "outcome_fields_used": False}
    Path(summary_path).write_bytes(json.dumps(summary, sort_keys=True, indent=1, default=str).encode() + b"\n")
    return {"records": len(records), "decisions": len(seal["records"])}


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:3])))
