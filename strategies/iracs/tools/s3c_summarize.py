"""IR011-S3-C outcome-free census summary (reports A to E) from the persisted census outputs. No outcome is read.

Streaming: one record / one decision at a time; only compact counters are retained.

Usage: python s3c_summarize.py CENSUS_OUT_DIR SUMMARY_JSON
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "strategies/iracs/src/python"), str(Path(__file__).resolve().parent)]
from iracs.seqdecision_evaluation import PRIMARY_COMPARISONS  # noqa: E402
from iracs.s3_resources import peak_rss_mb  # noqa: E402  (operational only)
from s3c_streamutil import iter_jsonl, read_seal  # noqa: E402

PRED = ("R0", "REF", "RALL")
GATES = ("AD1", "AD2", "NS1", "NS2")
LEVEL = {15: 90, 30: 80, 60: 90, 120: 90}
PRM_COV = 0.15  # minimum full-calendar TradeCoverage
PRM_DISC = 15  # minimum decision-discordant dates
FIXED_CLOCK_VARIANTS = ("V00", "V01", "V02")  # P0 and P1 variants: exempt as the B side of the coverage floor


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


def comparison_report(compact, calendar):
    """Registered primary-comparison floors (full-calendar TradeCoverage and decision discordance) plus common-support diagnostics."""
    D = {}
    for comp in PRIMARY_COMPARISONS:
        da, db = compact[comp.a], compact[comp.b]
        sa = {k for k, t in da.items() if t[3]}
        sb = {k for k, t in db.items() if t[3]}
        common = sorted(sa & sb)
        disc = [k for k in common if da[k][:3] != db[k][:3]]
        disc_full = [k for k in calendar if da[k][:3] != db[k][:3]]
        n_cal = len(calendar)
        entries_a_full = sum(da[k][0] == "ENTER" for k in calendar)
        entries_b_full = sum(db[k][0] == "ENTER" for k in calendar)
        cov_a_full, cov_b_full = entries_a_full / n_cal, entries_b_full / n_cal  # PRM-COV: TradeCoverage = entry_count / full-calendar dates
        b_exempt = comp.b in FIXED_CLOCK_VARIANTS  # the floor applies to B unless B is P0 or P1
        cov_a = sum(da[k][0] == "ENTER" for k in common) / len(common) if common else None
        cov_b = sum(db[k][0] == "ENTER" for k in common) / len(common) if common else None
        status = lambda v: None if v is None else ("MET" if v >= PRM_COV else "NOT_MET")  # noqa: E731
        a_stat = status(cov_a_full)
        b_stat = "EXEMPT_P0_P1" if b_exempt else status(cov_b_full)
        D[comp.id] = {"a": comp.a, "b": comp.b, "calendar": n_cal, "supported_a": len(sa), "supported_b": len(sb), "common_support": len(common),
                      "unsupported_either": n_cal - len(common),
                      "registered_coverage_floor_0.15_full_calendar": {
                          "definition": "TradeCoverage = entry_count / full-calendar dates (PRM-COV)", "entries_a": entries_a_full, "a": cov_a_full,
                          "a_status": a_stat, "entries_b": entries_b_full, "b": cov_b_full,
                          "b_status": b_stat},
                      "common_support_coverage_diagnostic": {
                          "note": "entries / common-support dates; a diagnostic only, not the registered PRM-COV measure",
                          "entries_a_common": sum(da[k][0] == "ENTER" for k in common), "entries_b_common": sum(db[k][0] == "ENTER" for k in common),
                          "a": cov_a, "b": cov_b},
                      "decision_discordant_dates_full_calendar": len(disc_full),
                      "decision_discordant_dates_common_support": len(disc),
                      "registered_decision_discordance_floor_15_full_calendar": "MET" if len(disc_full) >= PRM_DISC else "NOT_MET",
                      "common_support_decision_discordance_diagnostic_floor_15": "MET" if len(disc) >= PRM_DISC else "NOT_MET",
                      "observable_floors_all_met_registered_basis": (a_stat == "MET" and b_stat in ("MET", "EXEMPT_P0_P1") and len(disc_full) >= PRM_DISC),
                      "not_reported": "outcome-discordance floor, SAFE entries, UNKNOWN outcome share and any verdict (outcome-dependent; unauthorized)"}
    return D


def main(out_dir, summary_path):
    out = Path(out_dir)
    result = json.loads((out / "census-result.json").read_bytes())
    header, seal_iter, _trailer = read_seal(out / "decision-seal.json")
    calendar = header["calendar"]
    months = sorted({d[:7] for d in calendar})
    # ---- one pass over the normalized records
    a = {p: {"records": 0, "cur": 0, "valid": 0, "geom": 0, "flag": 0, "status": Counter(), "reasons": Counter(), "state": Counter(),
             "geometry_state": Counter(), "month": defaultdict(Counter), "dates_supported": dict.fromkeys(calendar, False)} for p in PRED}
    b = {(p, s): {"full": 0, "est": 0, "adm": Counter(), "ad1": 0, "ad1_ad2": 0, "ad1_ns1": 0, "ad1_ns2": 0, "ns2_not_ns1": 0}
         for p in PRED for s in ("PCS", "CCS")}
    e = {p: {"qa": Counter(), "wit": Counter(), "structural": 0, "tied": 0} for p in PRED}
    n_records = 0
    for r in iter_jsonl(out / "normalized-records.jsonl"):
        n_records += 1
        p = r["predictor"]
        x = a[p]
        x["records"] += 1
        x["cur"] += r["currentInputsAvailable"]
        x["valid"] += r["validEstimateAvailable"]
        x["geom"] += r["geometryAvailable"]
        x["flag"] += r["causalAvailable"]
        x["status"][r["normalizedEstimateStatus"]] += 1
        x["reasons"][str(r["reasonCode"])] += 1
        x["state"][f"{r['sourceState']}/{r['sourceReason']}"] += 1
        x["geometry_state"][r["geometryState"]] += 1
        m = x["month"][r["day"][:7]]
        m["records"] += 1
        m["valid_estimate"] += r["validEstimateAvailable"]
        m["supported_flag"] += r["causalAvailable"]
        m["geometry_available"] += r["geometryAvailable"]
        if r["causalAvailable"] and r["geometryAvailable"]:
            x["dates_supported"][r["day"]] = True
        cell = b[(p, r["side"])]
        cell["full"] += 1
        if r["validEstimateAvailable"] and r["geometryAvailable"] and r["sessionValid"] and r["n"] is not None and r["J"] is not None:
            cell["est"] += 1
            adm = {g: admissible(r, g) for g in GATES}
            for g in GATES:
                cell["adm"][g] += adm[g]
            if adm["AD1"]:
                cell["ad1"] += 1
                cell["ad1_ad2"] += adm["AD2"]
                cell["ad1_ns1"] += adm["NS1"]
                cell["ad1_ns2"] += adm["NS2"]
            cell["ns2_not_ns1"] += adm["NS2"] and not adm["NS1"]
        y = e[p]
        y["qa"][r["quantileAvailability"]] += 1
        y["structural"] += r["quantileAvailability"] == "STRUCTURAL_ABSENCE"
        for w in r["quantileWitness"].values():
            y["wit"][w["status"]] += 1
            y["tied"] += w.get("tie_width", 1) > 1
    A = {}
    for p in PRED:
        x = a[p]
        A[p] = {"records": x["records"], "current_inputs_available": x["cur"], "valid_estimate": x["valid"], "geometry_available": x["geom"],
                "registered_supported_flag": x["flag"], "taxonomy_by_status": dict(x["status"]), "reasons": dict(x["reasons"]),
                "source_state_reason": dict(x["state"]), "geometry_state": dict(x["geometry_state"]),
                "dates_with_any_supported_clock": sum(x["dates_supported"].values()), "full_calendar_dates": len(calendar),
                "monthly": {mo: dict(c) for mo, c in sorted(x["month"].items())},
                "monthly_dates_supported": {mo: sum(v for d, v in x["dates_supported"].items() if d[:7] == mo) for mo in months}}
    B = {}
    for (p, side), c in b.items():
        cell = {"full_clock_denominator": c["full"], "supported_clock_denominator": c["est"]}
        for g in GATES:
            cell[g] = {"admissible": c["adm"][g], "share_of_full": c["adm"][g] / c["full"],
                       "share_of_supported": (c["adm"][g] / c["est"]) if c["est"] else None}
        cell["incremental"] = {"AD1": c["ad1"], "AD1_and_AD2": c["ad1_ad2"], "AD1_and_NS1": c["ad1_ns1"], "AD1_and_NS2": c["ad1_ns2"],
                               "NS1_not_NS2_impossible_check": c["ns2_not_ns1"]}
        B[f"{p}|{side}"] = cell
    # ---- one pass over the sealed decisions
    V = defaultdict(lambda: {"dates": 0, "supported": 0, "actions": Counter(), "entries": 0, "no_trade": Counter(), "not_eval": 0, "clock": Counter(),
                             "side": Counter(), "waits": 0, "wait_dates": 0, "pnm": 0, "evo_status": Counter(), "evo_attr": Counter(), "evo": False, "c2": 0})
    compact = defaultdict(dict)  # variant -> day -> (action, clock, side, supported)
    n_decisions = 0
    for d in seal_iter:
        n_decisions += 1
        v = V[d["variant_id"]]
        v["dates"] += 1
        v["supported"] += d["supported"]
        v["actions"][d["action"]] += 1
        if d["action"] == "ENTER":
            v["entries"] += 1
            v["clock"][d["clock"]] += 1
            v["side"][d["side"]] += 1
            if d["variant_id"] in ("V15", "V16"):
                at_clock = [t for t in d["trace"] if t["clock"] == d["clock"]]
                v["c2"] += all(t["admissible"] for t in at_clock) and len(at_clock) == 2
        if d["action"] == "NO_TRADE":
            v["no_trade"][d["reason"]] += 1
        v["not_eval"] += d["action"] == "NOT_EVALUABLE"
        v["waits"] += d["conflict_waits"]
        v["wait_dates"] += d["conflict_waits"] > 0
        v["pnm"] += sum(1 for t in d["trace"] if t["base_admissible"] and t["reason"] == "PERSISTENCE_NOT_MET")
        for ev in d["evolution"]:
            v["evo"] = True
            v["evo_status"][f"{ev['diagnostic_kind']}:{ev['status']}"] += 1
            if ev["diagnostic_kind"] in "UA":
                for h in (ev.get("horizons") or {}).values():
                    v["evo_attr"][f"{ev['diagnostic_kind']}:{h.get('attribution')}"] += 1
        compact[d["variant_id"]][d["day"]] = (d["action"], d["clock"], d["side"], d["supported"])
    C = {}
    for vid, v in sorted(V.items()):
        c = {"dates": v["dates"], "supported_dates": v["supported"], "actions": dict(v["actions"]), "entry_count": v["entries"],
             "coverage_full_calendar": v["entries"] / v["dates"], "coverage_of_supported_dates": (v["entries"] / v["supported"]) if v["supported"] else None,
             "no_trade_reasons": dict(v["no_trade"]), "not_evaluable_dates": v["not_eval"], "entry_clock": dict(sorted(v["clock"].items())),
             "entry_side": dict(v["side"]), "conflict_waits": v["waits"], "dates_with_conflict_wait": v["wait_dates"],
             "persistence_not_met_clock_sides": v["pnm"], "evolution_status": dict(v["evo_status"]) if v["evo"] else {},
             "evolution_attribution": dict(v["evo_attr"]) if v["evo"] else {}}
        if vid in ("V15", "V16"):
            c["c2_tiebreaks_applied"] = v["c2"]
        C[vid] = c
    D = comparison_report(compact, calendar)
    E = {}
    for p in PRED:
        y = e[p]
        wit = y["wit"]
        E[p] = {"capability": result["exact_quantile_capability"][p], "quantile_availability": dict(y["qa"]), "witness_status": dict(wit),
                "valid_witnesses": wit.get("CONSISTENT", 0),
                "permitted_local_absence": sum(v for k, v in wit.items() if k in ("CONSISTENT_UNSUPPORTED", "ORDER_MISMATCH")),
                "exact_order_mismatch": wit.get("ORDER_MISMATCH", 0), "unsupported_rank": wit.get("CONSISTENT_UNSUPPORTED", 0),
                "structural_absence": y["structural"],
                "integrity_failures_in_a_completed_run": 0,  # an integrity violation stops the run, so a completed run has none by construction; the access audit is verified separately
                "tied_exact_values": y["tied"]}
    summary = {"schema": "IRACS-IR011-S3-C-CENSUS-SUMMARY-0.2", "dates": len(calendar), "normalized_records": n_records, "decision_records": n_decisions,
               "decision_seal_sha256": result["decision_seal_sha256"], "A_predictor_availability": A, "B_risk_admission": B, "C_sequential_policies": C,
               "D_primary_comparisons": D, "E_exact_q_diagnostics": E, "outcome_fields_used": False}
    Path(summary_path).write_bytes(json.dumps(summary, sort_keys=True, indent=1, default=str).encode() + b"\n")
    return {"records": n_records, "decisions": n_decisions, "peak_rss_mb": peak_rss_mb()}


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:3])))
