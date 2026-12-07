"""Read-only frozen-book correspondence and retrospective opportunity audit."""
from collections import Counter, defaultdict

from complementarity_causal import CLOCKS
from complementarity_source import parent
from displacement_source import keyed
from multi_horizon_matches import slr
from post_entry_books import MR021, MR024
from post_entry_lifecycle import SCENARIOS
from practical_source import rows

MR019 = "MR019-S01-unconstrained-target-credit"
MR030 = "MR030-sequential-opportunity-selection"


def attach_schedule(dates, selected, replay):
    result, lineage = [], {}
    for study in (MR021, MR024):
        root, fm, source = parent(study, "admission-freeze.json", dates)
        analysis, am, payoffs = parent(study, "analysis-receipt.json")
        if am.get("dates", dates) != dates or am["admission_hashes"] != fm["outputs_sha256"]:
            raise ValueError("original book lifecycle run is detached from its admission freeze")
        original = keyed(rows(analysis, am, "books.jsonl.gz"), ("book", "day", "scenario"))
        for s in rows(root, fm, "schedule.jsonl.gz"):
            position_id = (s["admission"] or {}).get("position_id")
            entry = (s["admission"] or {}).get("entry")
            p = selected[s["day"], entry, s["side"]] if position_id else None
            known = {}
            for k in SCENARIOS:
                a = original[s["book"], s["day"], k]
                if s["admission"] != a["admission"] or s["status"] != a["status"]:
                    raise ValueError("original frozen book changed")
                if p and (p["id"], p["position"], p["pricing"][k]) != (position_id, a["position"], a["outcome"]):
                    raise ValueError("original admission position or model outcome differs")
                known[k] = a["pnl"]
            result.append({**{k: s[k] for k in ("day", "side", "status", "role", "book")},
                           "source": study[:5], "entry": entry, "id": position_id, "pnl": known})
        lineage[study[:5]] = {"admission": source, "analysis": payoffs}
    root, fm, source = parent(MR030, "admission-freeze.json", dates)
    a, am, sha = parent(MR030, "analysis-receipt.json")
    if (am["dates"] != dates or am["evaluation_dates"] != dates[20:]
            or am["frozen_admission_hashes"] != fm["outputs_sha256"]):
        raise ValueError("MR030 analysis scope differs")
    econ = keyed([r for r in rows(a, am, "economic-admission-ledger.jsonl.gz") if r["book"] == "E03"],
                 ("day", "scenario"))
    if len(econ) != 128 * 2:
        raise ValueError("MR030 outcome calendar differs")
    for s in rows(root, fm, "admissions.jsonl.gz"):
        entry = (s["admission"] or {}).get("entry")
        identity = (s["admission"] or {}).get("position_id")
        known = {}
        if s["status"] != "warmup":
            for k in SCENARIOS:
                r = econ[s["day"], k]
                p = selected[s["day"], entry, "CALL"] if entry else None
                if (r["entry"], r["id"], r["position"], r["outcome"]) != (
                        entry, identity, p["position"] if p else None, p["pricing"][k] if p else None):
                    raise ValueError("MR030 frozen admission or outcome differs")
                known[k] = r["pnl"]
        result.append({**{k: s[k] for k in ("day", "side", "status", "role", "book")},
                       "source": "MR030", "entry": entry, "id": identity, "pnl": known})
    lineage["MR030"] = {"admission": source, "analysis": sha}

    by_book = keyed(replay, ("book", "day", "scenario"))
    for r in replay:
        if r["scenario"] != "baseline":
            continue
        s = by_book[r["book"], r["day"], "conservative"]
        identity, entry = r["position_id"], r["entry"]
        if (identity, entry, r["original_candidate_id"]) != (s["position_id"], s["entry"], s["original_candidate_id"]):
            raise ValueError("MR019-S01 cross-scenario replay identity differs")
        if identity:
            p = selected[r["day"], entry, "PUT"]
            if p["id"] != identity or p["pricing"] != {"baseline": r["frame"], "conservative": s["frame"]}:
                raise ValueError("replayed PCV2 outcome differs")
        status = "admitted" if identity else "known_no_admission" if entry is None else "original_position_infeasible"
        result.append({"day": r["day"], "side": "PUT", "status": status, "source": "MR019-S01",
                       "entry": entry, "id": identity, "role": "replay", "book": r["book"],
                       "original_candidate_id": r["original_candidate_id"], "replay_state": r["state"],
                       "pnl": {"baseline": r["daily_pnl"], "conservative": s["daily_pnl"]}})
    groups = defaultdict(list)
    for r in result:
        groups[r["source"], r["book"]].append(r["day"])
    if any(sorted(g) != dates for g in groups.values()):
        raise ValueError("original book schedule scope differs")
    return result, lineage


def window_reason(row, position, entry, condition):
    if row[condition] is None or not row["history_support"]:
        return "causal_support_failure"
    if row[condition] is False:
        return "condition_coverage_failure"
    if not position:
        return "construction_failure"
    if entry is not None and row["entry"] > entry:
        return "earlier_cap_consumption"
    return "admission_selection_failure"


def diagnose(schedules, market, selected):
    ledger, summary = [], defaultdict(Counter)
    for r in schedules:
        d, s, t = r["day"], r["side"], r["entry"]
        opposite = "CALL" if s == "PUT" else "PUT"
        condition = "L" if r["source"] in ("MR021", "MR030") and r["role"] == "E" else (
            "D" if (r["source"] == "MR024" and r["role"] == "E") or r["source"] == "MR019-S01" else "U")
        category = {"L": ("D_ONLY",), "D": ("L_ONLY",), "U": ("L_ONLY", "D_ONLY")}[condition]
        admitted = market[d, t, s] if r["id"] else None
        later = {k: [] for k in ("market", "feasible", "common", "opposite_market", "opposite_common")}
        flags, misses = Counter(), []
        applicable = r["status"] in ("admitted", "known_no_admission", "original_position_infeasible")
        for side in (s, opposite):
            for at in CLOCKS:
                obs = market[d, at, side]
                if slr(obs) is not True or (side == s and admitted and at == t):
                    continue
                p = selected.get((d, at, side))
                comparison = condition if side == s else "U"
                reason = window_reason(obs, p, t if admitted else None, comparison) if applicable else "unsupported_book_day"
                misses.append({"side": side, "entry": at, "category": obs["category"], "reason": reason,
                               "condition": obs[comparison], "history": obs["history_support"],
                               "pcv2": p["id"] if p else None, "after_admission": at > t if admitted else None})
                if side == s:
                    flags[reason] += 1
                if admitted and at <= t or not applicable:
                    continue
                if side == s and obs["category"] in category:
                    later["market"].append(at)
                    if p:
                        later["feasible"].append(at)
                        if obs["history_support"]:
                            later["common"].append(at)
                elif side == opposite and obs["U"] is True:
                    later["opposite_market"].append(at)
                    if p and obs["history_support"]:
                        later["opposite_common"].append(at)
        row = r | {"condition_for_audit": condition, "admitted_category": admitted["category"] if admitted else None,
                   "admitted_slr": slr(admitted) if admitted else None,
                   "admitted_other_condition": (admitted["D"] if condition == "L" else admitted["L"] if condition == "D"
                                                else admitted["I"]) if admitted else None,
                   "future_or_no_entry": later, "misses": misses, "same_side_reasons": dict(flags)}
        ledger.append(row)
        counts = summary[r["source"] + "/" + r["book"]]
        counts["scheduled"] += 1
        counts["applicable"] += applicable
        counts["admitted"] += admitted is not None
        counts["slr_admitted"] += row["admitted_slr"] is True
        counts["other_condition_at_admission"] += row["admitted_other_condition"] is True
        counts["nonSLR_later_common_complement"] += row["admitted_slr"] is False and bool(later["common"])
        counts["no_entry_common_complement"] += admitted is None and bool(later["common"])
        counts["nonSLR_later_opposite_common"] += row["admitted_slr"] is False and bool(later["opposite_common"])
        counts["no_entry_opposite_common"] += admitted is None and bool(later["opposite_common"])
        counts.update(flags)
    return ledger, {k: dict(v) for k, v in sorted(summary.items())}
