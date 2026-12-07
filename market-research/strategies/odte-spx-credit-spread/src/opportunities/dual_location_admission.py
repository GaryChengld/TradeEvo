"""Freeze chronology on the original MR021 causal feature and construction tapes."""
from collections import Counter, defaultdict

from complementarity_causal import CLOCKS, IDENTITY
from displacement_source import keyed
from dual_location_source import ADMISSION_CODE, registration, save
from location_admission import CANDIDATE, causal_support, frozen as original_freeze, signal, sources, validate_census
from practical_source import rows
from risk_discovery_market import SIDES

ORIGINAL = {"A": CANDIDATE["PUT"], "B": CANDIDATE["CALL"]}
REFERENCES = ("A", "B", "C")
BOOKS = (*REFERENCES, "D01")


def position_key(row):
    admission = row["admission"]
    return (admission["entry"], row["side"], admission["position_id"]) if admission else None


def choices(day, calendar_number, marks):
    selected = {"C": None, "D01": None}
    causal = []
    first = "PUT" if calendar_number % 2 else "CALL"
    for put, call in marks:
        if put["entry"] != call["entry"] or put["location"] != call["location"]:
            raise ValueError("directions are not on one shared causal Location mark")
        if put["qualifies"] is True and call["qualifies"] is True:
            raise ValueError("Location conditions overlap")
        ordered = sorted((put, call), key=lambda r: r["side"] != first)
        actions = {}
        for book in ("C", "D01"):
            pre = selected[book] is not None
            eligible = [r for r in ordered if r["eligible"] and (book == "C" or r["qualifies"] is True)]
            winner = eligible[0] if not pre and eligible else None
            if winner:
                selected[book] = winner
            for r in (put, call):
                if pre:
                    reason = "CAP_CONSUMED"
                elif r not in eligible:
                    reason = "INELIGIBLE"
                elif r is winner:
                    reason = "ADMITTED"
                else:
                    reason = "CLOCK_TIE_PRIORITY"
                actions[r["side"], book] = {"reason": reason, "cap_before": pre, "cap_after": selected[book] is not None}
        for r in (put, call):
            causal.append(r | {"calendar_index": calendar_number, "time_priority": first,
                               "C": actions[r["side"], "C"], "D01": actions[r["side"], "D01"]})
    schedule = [{"day": day, "book": k, "role": k, "admission": v,
                 "side": v["side"] if v else None, "status": "admitted" if v else "known_no_admission"}
                for k, v in selected.items()]
    return causal, schedule


def parity(schedule):
    rows_by_book = {r["book"]: r for r in schedule}
    original = [position_key(rows_by_book[k]) for k in ("A", "B") if rows_by_book[k]["admission"]]
    if len(original) == 2 and original[0][0] == original[1][0]:
        raise ValueError("same-clock frozen Location admissions are impossible")
    expected = min(original, default=None)
    observed = position_key(rows_by_book["D01"])
    if expected != observed:
        raise ValueError("D01 differs from earlier exact frozen A/B position")
    return {"day": rows_by_book["D01"]["day"], "A": position_key(rows_by_book["A"]), "B": position_key(rows_by_book["B"]),
            "expected": expected, "observed": observed, "parity": True}


def causal_sources():
    root, archive, original_commit = original_freeze()
    market, mm, select, sm, selection_commit = sources()
    features = rows(market, mm, "causal.jsonl.gz")
    cells = keyed(rows(select, sm, "construction.jsonl.gz"), IDENTITY)
    dates = mm["dates"]
    _, census = validate_census(dates, features, cells)
    if dates != archive["dates"] or archive["inputs"] != {
            "causal.jsonl.gz": mm["outputs_sha256"]["causal.jsonl.gz"],
            "construction.jsonl.gz": sm["outputs_sha256"]["construction.jsonl.gz"]}:
        raise ValueError("MR021 run/source identity differs")
    original = [x for x in rows(root, archive, "decisions.jsonl.gz") if x["book"] in ORIGINAL.values()]
    audited = keyed(original, IDENTITY)
    schedules = keyed([x for x in rows(root, archive, "schedule.jsonl.gz") if x["book"] in ORIGINAL.values()], ("day", "book"))
    by_day = defaultdict(list)
    for f in sorted(features, key=lambda r: (r["day"], r["entry"])):
        d, t = f["day"], f["entry"]
        pair = []
        for side in SIDES:
            r = audited[d, t, side]
            p = cells[d, t, side]["position"]
            identity = p["position_id"] if p else None
            supported = causal_support(f)
            if (r["support"], r["eligible"], r["position_id"], r["qualifies"]) != (
                    supported, supported and bool(p), identity, signal(f["location"], side)):
                raise ValueError("original side-level eligibility differs")
            pair.append({k: r[k] for k in ("day", "entry", "nominal", "location", "segment", "side",
                                         "support", "eligible", "position_id", "qualifies", "pricing_status")}
                        | {"original_location_action": r["decision"], "opening_complete": bool(f["opening"]),
                           "ranges": f["ranges"], "vix_level": f["vix_level"]})
        by_day[d].append(pair)
    if sorted(by_day) != dates or any([p[0]["entry"] for p in by_day[d]] != list(CLOCKS) for d in dates):
        raise ValueError("unexpected supported schedule key")
    return dates, by_day, schedules, census, {
        "MR021_admission_commit": original_commit, "MR021_admission_hashes": archive["outputs_sha256"],
        "selection_commit": selection_commit, "inputs": archive["inputs"]}


def run():
    registration()
    dates, by_day, original, census, source = causal_sources()
    schedules, ledgers, checks = [], [], []
    for index, day in enumerate(dates, 1):
        decisions, new = choices(day, index, by_day[day])
        combined = [original[day, v] | {"book": k, "original_book": v} for k, v in ORIGINAL.items()] + new
        check = parity(combined)
        for r in new:
            n = sum(x[r["book"]]["reason"] == "ADMITTED" for x in decisions)
            if n != int(bool(r["admission"])):
                raise ValueError("shared cap violation")
        ledgers.extend(decisions)
        schedules.extend(combined)
        checks.append(check)
    save("admission", dates, ADMISSION_CODE, {"outcome_access": False, "source": source},
         {"source-reconciliation.json": {"dates": len(dates), "clocks": len(ledgers) // 2,
                                         "side_clocks": len(ledgers), "selected": census, **source},
          "integrity.json": {"dates": len(checks), "parity_mismatches": 0, "same_clock_location_collisions": 0,
                             "cap_violations": 0, "future_labels_opened": False,
                             "admissions": dict(Counter(r["book"] for r in schedules if r["admission"])),
                             "time_only_side_ties_before_cap": sum(r["C"]["reason"] == "CLOCK_TIE_PRIORITY" for r in ledgers)}},
         {"decision-ledger.jsonl.gz": ledgers, "admission-ledger.jsonl.gz": schedules, "parity.jsonl.gz": checks})


if __name__ == "__main__":
    run()
