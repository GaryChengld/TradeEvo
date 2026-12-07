"""MR033 decision-known ratio, shared cap, and first-eligible direction lock."""
from collections import Counter, defaultdict
from itertools import groupby
from math import isfinite

from complementarity_causal import CLOCKS, IDENTITY
from context_signals.source import market_inputs
from displacement_source import keyed
from dual_location_admission import position_key
from entry_risk_source import ADMISSION_CODE, BASE, MR032, PARENTS, PREFIX, parent, registration, save
from location_admission import sources
from post_entry_source import pinned
from practical_selection import distance
from practical_source import rows
from run_mr013_market import digest

WARNING = "RISK_WARNING"
CLEAR = "NO_WARNING"
UNKNOWN = "UNKNOWN"


def initial_buffer(spot, short, side):
    if spot is None or short is None or not all(isfinite(v) for v in (spot, short)):
        return None
    if side not in ("PUT", "CALL"):
        raise ValueError("unknown constructed side")
    return float(distance(spot, short, side))


def risk_state(buffer, span):
    if buffer is None or span is None or not (isfinite(buffer) and isfinite(span) and buffer > 0 and span > 0):
        return None, UNKNOWN
    value = buffer / span
    if not isfinite(value):
        return None, UNKNOWN
    return value, WARNING if value < 1. else CLEAR


def features(mark, position, span):
    if span != mark["ranges"]["30"]:
        raise ValueError("MR020 available-at trailing 30-minute range differs")
    buffer = None
    if position:
        if (position["position_id"], position["day"], position["entry"], position["side"]) != (
                mark["position_id"], mark["day"], mark["entry"], mark["side"]):
            raise ValueError("exact PCV2 entry construction differs")
        buffer = initial_buffer(position["spot"], position["short"], mark["side"])
        if buffer != position["distance"] or buffer is None or not buffer > 0:
            raise ValueError("invalid inherited short-strike distance")
    elif mark["position_id"] is not None:
        raise ValueError("missing archived selection")
    value, state = risk_state(buffer, span) if mark["eligible"] else (None, UNKNOWN)
    return mark | {"initial_buffer": buffer, "range30": span, "buffer_ratio": value, "risk_state": state,
                   "original_eligible": mark["eligible"] and mark["qualifies"] is True,
                   "entry_spot": position["spot"] if position else None,
                   "short_strike": position["short"] if position else None}


def select(day, marks, veto=True):
    lock, first, winner = None, None, None
    ledger = []
    for clock, group in groupby(marks, key=lambda r: r["entry"]):
        same = list(group)
        options = [r for r in same if r["original_eligible"]]
        if len(options) > 1:
            raise ValueError("original Location predicates overlap")
        before = lock
        if lock is None and options:
            lock = options[0]["side"]
            first = clock
        cap = winner is not None
        actions = []
        for r in same:
            if cap:
                why = "DAILY_CAP_CONSUMED"
            elif lock is not None and r["side"] != lock:
                why = "DIRECTION_LOCKED"
            elif not r["original_eligible"]:
                why = "ORIGINAL_ELIGIBILITY_FAILURE"
            elif veto and r["risk_state"] == UNKNOWN:
                why = "UNSUPPORTED_RISK_STATE"
            elif veto and r["risk_state"] == WARNING:
                why = "ENTRY_RISK_WARNING"
            else:
                if winner is not None or r["side"] != lock:
                    raise ValueError("shared cap or direction lock violated")
                winner = r
                why = "ADMITTED"
            actions.append((r, why))
        ledger.extend(r | {"lock_before": before, "lock_after": lock, "first_locked_clock": first,
                           "cap_before": cap, "cap_after": winner is not None, "reason": why}
                      for r, why in actions)
    return {"day": day, "book": "D02", "side": winner["side"] if winner else None,
            "role": "D02", "status": "admitted" if winner else "known_no_admission",
            "locked_side": lock, "first_locked_clock": first, "admission": winner}, ledger


def verify_day(reference, enabled, disabled):
    expected, got = position_key(reference), position_key(disabled)
    actual = position_key(enabled)
    if expected != got:
        raise ValueError("disabled-veto schedule differs from frozen D01")
    if actual and (not expected or actual[1] != expected[1] or actual[0] < expected[0]):
        raise ValueError("D02 direction, chronology or coverage contract violated")
    return {"day": reference["day"], "expected": expected, "disabled_veto": got, "enabled_veto": actual}


def run():
    registration()
    root, mr, original_commit = parent(MR032, "admission-freeze.json", "admission")
    if mr["outcome_access"]:
        raise ValueError("parent admissions are not causal-only")
    dates, _ = market_inputs()
    mkt, mm, pc, pm, select_commit = sources()
    if dates != mr["dates"] or dates != mm["dates"] or dates != pm["dates"]:
        raise ValueError("calendar differs from authorized MR032")
    m28, mm28, _ = parent("MR028-multi-horizon-market-risk", "market-freeze.json", "market")
    if mm28["dates"] != dates:
        raise ValueError("MR028 causal feature calendar differs")
    raw20 = keyed(rows(mkt, mm, "causal.jsonl.gz"))
    raw28 = keyed(rows(m28, mm28, "causal.jsonl.gz"))
    if raw20.keys() != raw28.keys():
        raise ValueError("MR020 and MR028 original side-clock support differs")
    construction = keyed(rows(pc, pm, "construction.jsonl.gz"), IDENTITY)
    census = Counter(k[2] for k, r in construction.items() if r["position"])
    if len(construction) != 7104 or census != {"PUT": 2827, "CALL": 2368}:
        raise ValueError("exact PCV2 census differs")
    archived = keyed(rows(root, mr, "decision-ledger.jsonl.gz"), IDENTITY)
    frozen = keyed(rows(root, mr, "admission-ledger.jsonl.gz"), ("day", "book"))
    causal, decisions, schedules, parity = [], [], [], []
    for day in dates:
        daily = []
        for at in CLOCKS:
            anchor = archived[day, at, "PUT"]["nominal"]
            a, b = raw20[day, at], raw28[day, at]
            if a["nominal"] != anchor or b["nominal"] != anchor or a["ranges"] != b["ranges"]:
                raise ValueError("authenticated causal range materializations differ")
            span = a["ranges"]["30"]
            for side in ("PUT", "CALL"):
                key = (day, at, side)
                mark = archived[key]
                if mark["nominal"] != anchor:
                    raise ValueError("shared nominal clock differs")
                daily.append(features(mark, construction[key]["position"], span))
        chosen, log = select(day, daily)
        disabled, _ = select(day, daily, veto=False)
        d01 = frozen[day, "D01"]
        parity.append(verify_day(d01, chosen, disabled))
        if sum(r["reason"] == "ADMITTED" for r in log) != int(bool(chosen["admission"])):
            raise ValueError("multiple admissions")
        causal.extend(daily)
        decisions.extend(log)
        schedules.extend((d01, frozen[day, "C"], chosen))
    source = {"sessions": len(dates), "clocks": len(causal)//2, "side_clocks": len(causal), "selected": dict(census),
              "MR032_admission_commit": original_commit, "MR032_admission_outputs": mr["outputs_sha256"],
              "MR020_causal": mm["outputs_sha256"]["causal.jsonl.gz"],
              "MR028_causal": mm28["outputs_sha256"]["causal.jsonl.gz"], "selection_commit": select_commit, "opening_complete": len({r["day"] for r in causal if r["opening_complete"]}),
              "parent_reports": {p: digest(pinned(BASE, PREFIX + p + "/report.md")) for p in PARENTS}}
    integrity = {"dates": len(parity), "disabled_veto_mismatches": 0, "direction_lock_violations": 0,
                 "cap_violations": 0, "position_identity_violations": 0, "future_information_accessed": False,
                 "admissions": dict(Counter(r["book"] for r in schedules if r["admission"])),
                 "eligible_warning_states": dict(Counter(r["risk_state"] for r in causal if r["original_eligible"]))}
    save("admission", dates, ADMISSION_CODE, {"source": source, "future_risk_accessed": False,
                                              "option_outcomes_accessed": False},
         {"source-reconciliation.json": source, "integrity.json": integrity},
         {"causal-entry-risk.jsonl.gz": causal, "decisions.jsonl.gz": decisions,
          "admission-ledger.jsonl.gz": schedules, "disabled-veto-parity.jsonl.gz": parity})


if __name__ == "__main__":
    run()
