"""MR033 retrospective warning quality and signed timing diagnosis."""
from collections import Counter, defaultdict
from math import isclose

from displacement_market import dist
from entry_risk_admission import CLEAR, UNKNOWN, WARNING
from location_admission import diagnostic_episodes
from location_metrics import diff, share
from multi_horizon_matches import adverse, slr
from multi_horizon_paths import PRIMARY


def warning_quality(population, blocks):
    out = {}
    for state in (WARNING, CLEAR, UNKNOWN):
        selected = [(f, r) for f, r in population if f["risk_state"] == state]
        supported = [(f, r) for f, r in selected if r["label"]["complete"]]
        grouped = defaultdict(list)
        for f, r in supported:
            grouped[f["day"]].append(int(slr(r)))
        out[state] = {"frequency": share(len(selected), len(population)), "marks": len(selected),
                      "dates": len({f["day"] for f, _ in selected}), "assessed": len(supported),
                      "slr": share(sum(slr(r) for _, r in supported), len(supported)),
                      "slr_date": blocks.evaluate(grouped),
                      "delayed": share(sum(r["label"]["delayed_unconditional"] for _, r in supported), len(supported)),
                      "adverse": {h: dist([adverse(r, h) for _, r in supported]) for h in PRIMARY},
                      "over30_120": share(sum(adverse(r, "120") > 30 for _, r in supported), len(supported)),
                      "buffer": dist([f["initial_buffer"] for f, _ in selected]),
                      "range30": dist([f["range30"] for f, _ in selected]),
                      "ratio": dist([f["buffer_ratio"] for f, _ in selected])}
    return out


def deferral(candidate, original):
    if not original["id"]:
        if candidate["id"]:
            raise ValueError("unregistered D02-only date")
        return "neither"
    if candidate["id"] == original["id"]:
        return "F"
    x, y = candidate["capture"], original["capture"]
    if y is None or (candidate["id"] and x is None):
        return "G"
    if not candidate["id"]:
        return "E"
    return {(1, 0): "A", (1, 1): "B", (0, 1): "C", (0, 0): "D"}[x, y]


def diagnose(active, decisions, causal, risk, blocks):
    dd, risk_results, marks = defaultdict(list), [], []
    for r in decisions:
        dd[r["day"], r["side"]].append(r)
    episode = {}
    for (day, side), group in dd.items():
        _, E = diagnostic_episodes(day, side, group)
        episode.update({(day, clock, side): e["episode"] for clock, e in E.items()})
    day_rows = []
    original_marks = set()
    for x, y in zip(active["D02"], active["D01"], strict=True):
        day = x["day"]
        k0, k1 = (day, y["entry"], y["side"]), (day, x["entry"], x["side"])
        if y["id"]:
            original_marks.add(k0)
        if x["id"] and x["side"] != y["side"]:
            raise ValueError("direction lock broken")
        f0, f1 = causal.get(k0), causal.get(k1)
        later = {"cap_same": [], "cap_opposite": [], "locked_out_opposite": []}
        for side in ("PUT", "CALL"):
            for r in dd[day, side]:
                if not r["original_eligible"]:
                    continue
                key = (day, r["entry"], side)
                outcome = risk[key]
                known = slr(outcome)
                marks.append({"day": day, "entry": r["entry"], "side": side, "id": r["position_id"],
                              "slr": known, "complete": outcome["label"]["complete"], "state": r["risk_state"],
                              "action": r["reason"], "at_original": key == k0})
                risk_results.append((r, outcome))
                if known is True and r["reason"] == "DAILY_CAP_CONSUMED":
                    later["cap_same" if side == x["side"] else "cap_opposite"].append(r["entry"])
                if known is True and r["reason"] == "DIRECTION_LOCKED":
                    later["locked_out_opposite"].append(r["entry"])
        category = deferral(x, y)
        delay = (k1[1]-k0[1])/60 if f0 and f1 else None
        day_rows.append({"day": day, "d01_entry": y["entry"], "d02_entry": x["entry"], "locked_side": x["locked_side"],
                         "d01_id": y["id"], "d02_id": x["id"], "original": y["capture"], "candidate": x["capture"],
                         "category": category, "known_capture_difference": int(x["capture"] == 1)-int(y["capture"] == 1),
                         "minutes": delay, "episode": ("same" if episode[k0] == episode[k1] else "later") if f0 and f1 else None,
                         "changes": {k: diff(f1[k], f0[k]) for k in ("initial_buffer", "range30", "buffer_ratio")}
                                    if f0 and f1 else None,
                         "later_slr": {k: sorted(v) for k, v in later.items()},
                         "first_later_slr": {k: min(v, default=None) for k, v in later.items()}})
    grouped = {k: {"dates": len(g), "known_capture_difference": sum(r["known_capture_difference"] for r in g)}
               for k in ("A", "B", "C", "D", "E", "F", "G", "neither")
               for g in [[r for r in day_rows if r["category"] == k]]}
    net = sum(r["known_capture_difference"] for r in day_rows)
    gained, lost = grouped["A"]["dates"], grouped["C"]["dates"]
    missed = sum(r["original"] == 1 and not r["d02_id"] for r in day_rows)
    if not isclose(net, gained-lost-missed+grouped["G"]["known_capture_difference"], abs_tol=0):
        raise ValueError("timing and omission contributions do not reconcile")
    original = [(f, r) for f, r in risk_results if (f["day"], f["entry"], f["side"]) in original_marks]
    moved = [r for r in day_rows if r["minutes"] and r["minutes"] > 0]
    analysis = {"mark_quality": {k: warning_quality(g, blocks) for k, g in
                (("all", risk_results), ("PUT", [(f,r) for f,r in risk_results if f["side"] == "PUT"]),
                 ("CALL", [(f,r) for f,r in risk_results if f["side"] == "CALL"]))},
                "original_admission_quality": {k: warning_quality(g, blocks) for k, g in
                (("all", original), ("PUT", [(f,r) for f,r in original if f["side"] == "PUT"]),
                 ("CALL", [(f,r) for f,r in original if f["side"] == "CALL"]))},
                "categories": grouped, "slr_timing_gained": gained, "slr_timing_lost": lost,
                "slr_omitted": missed, "net_capture_difference": net,
                "moved_entry_minutes": dist([r["minutes"] for r in moved]),
                "moved_entry_episodes": dict(Counter(r["episode"] for r in moved)),
                "moved_entry_changes": {k: dist([r["changes"][k] for r in moved])
                                        for k in ("initial_buffer", "range30", "buffer_ratio")},
                "later_slr_dates": {k: sum(bool(r["later_slr"][k]) for r in day_rows)
                                    for k in ("cap_same", "cap_opposite", "locked_out_opposite")}}
    return analysis, day_rows, marks
