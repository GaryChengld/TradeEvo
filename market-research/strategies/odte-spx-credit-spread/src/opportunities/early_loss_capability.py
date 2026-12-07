"""Project authenticated adjusted original-policy records to a sealed 30-minute prefix."""
from collections import Counter

from displacement_source import keyed
from dual_location_admission import position_key
from early_loss_checkpoint import DELAY, STEP, adjusted_mark
from early_loss_source import BASE, MR032, PARENTS, PREFIX, parent, registration, save
from location_metrics import validate_lifecycle
from post_entry_lifecycle import SCENARIOS
from post_entry_source import pinned
from pricing_sensitivity_source import archive25
from practical_source import rows
from run_mr013_market import digest

CODE = ("early_loss_source.py", "early_loss_capability.py", "early_loss_checkpoint.py")


def project(lifecycle, position):
    entry = position["entry"]
    check = entry + DELAY
    f = lifecycle["outcome"]
    end = lifecycle["end"]
    if (end is not None) != bool(f["resolved"]):
        raise ValueError("archive resolution status differs")
    credit = f["credit"]
    headroom = {}
    for at, value in lifecycle["headroom"]:
        if at > check:
            break
        if at in headroom or (end is not None and at > end):
            raise ValueError("headroom archive is duplicated or exceeds original lifecycle")
        headroom[at] = value
    if end is None:
        state = "UNKNOWN_LIFECYCLE"
    elif end < check:
        state = "RESOLVED_BEFORE"
    elif end == check:
        state = "RESOLVED_AT"
    else:
        state = "KNOWN_OPEN"
    limit = min(check, end) if end is not None else check
    available = {}
    observations = []
    for at in range(entry + STEP, limit + 1, STEP):
        event = at == end
        debit, warns = None, None
        if not event and at in headroom and f["resolved"]:
            debit, warns = adjusted_mark(credit, headroom[at], position["width"])
            available[at] = debit
        observations.append({"at": at, "policy_exit": event, "debit": debit, "warning": warns})
    if end is not None and end <= check and (not observations or not observations[-1]["policy_exit"]):
        raise ValueError("original exit does not land at a scheduled available-at clock")
    prefix_count = (check-entry)//STEP
    checkpoint_mark = available.get(check)
    complete = (state == "KNOWN_OPEN" and len(available) == prefix_count
                and observations[-1]["warning"] is not None)
    key = {"day": position["day"], "id": position["position_id"], "entry": entry, "side": position["side"],
           "scenario": lifecycle["scenario"], "checkpoint": check}
    audit = key | {"applicability": state, "checkpoint_valuation_present": checkpoint_mark is not None,
                   "supported": complete, "prefix_marks": len(available),
                   "supported_warning": observations[-1]["warning"] if complete else None}
    return audit, key | {"credit": credit, "fee": f["explicit_fee"], "observations": observations}


def capability(audit):
    groups = {}
    for s in SCENARIOS:
        rs = [r for r in audit if r["scenario"] == s]
        states = Counter(r["applicability"] for r in rs)
        n = len(rs)
        active = states["KNOWN_OPEN"]
        known = n-states["UNKNOWN_LIFECYCLE"]
        supported = sum(r["supported"] for r in rs)
        possible = sum(r["supported_warning"] is True for r in rs)
        supported_rate = supported/active if active else None
        groups[s] = {"admissions": n, "states": dict(states), "identified": known, "known_open": active,
                     "present_open_checkpoint": sum(r["checkpoint_valuation_present"] for r in rs if r["applicability"] == "KNOWN_OPEN"),
                     "supported_checkpoint": supported, "unsupported_open_checkpoint": active-supported,
                     "applicability_rate": known/n, "valuation_support_rate": supported_rate,
                     "applicability_gate": known/n >= .90,
                     "valuation_gate": supported_rate is not None and supported_rate >= .90,
                     "supported_warning_triggers": possible,
                     "distinct_intervention_support_dates": len({r["day"] for r in rs if r["supported_warning"] is True})}
    return {"status": "PASS" if all(g["applicability_gate"] and g["valuation_gate"] for g in groups.values()) else "FAIL",
            "scenarios": groups}


def run():
    registration()
    root, am = parent(MR032, "admission-freeze.json", "admission")
    original, om = parent(MR032, "analysis-receipt.json", "evaluation")
    if am["outcome_access"] or om["frozen_hashes"] != am["outputs_sha256"] or om["dates"] != am["dates"]:
        raise ValueError("frozen D01 lineage differs")
    dates = am["dates"]
    schedule = [r for r in rows(root, am, "admission-ledger.jsonl.gz") if r["book"] == "D01"]
    if len(dates) != 148 or [r["day"] for r in schedule] != dates:
        raise ValueError("original D01 calendar differs")
    lookup = {r["day"]: position_key(r) for r in schedule}
    if Counter(k[1] for k in lookup.values() if k) != {"PUT":59, "CALL":84}:
        raise ValueError("original D01 population differs")
    _, old_m, life, lm = archive25()
    if lm["dates"] != dates:
        raise ValueError("MR025 authorized dates differ")
    identity = {k[2] for k in lookup.values() if k}
    archived = keyed([r for r in rows(life, lm, "lifecycles.jsonl.gz") if r["id"] in identity], ("id", "scenario"))
    exact = keyed([r for r in rows(original, om, "economic-ledger.jsonl.gz")
                   if r["book"] == "D01"], ("day", "scenario"))
    audit, data = [], []
    for day, k in lookup.items():
        for scenario in SCENARIOS:
            original = exact[day, scenario]
            if not k:
                if original["id"] or original["pnl"] != 0:
                    raise ValueError("nontrading date differs")
                continue
            if k != (original["entry"], original["side"], original["id"]):
                raise ValueError("exact frozen scenario identity differs")
            record = archived[k[2], scenario]
            position = original["position"]
            if record["outcome"] != original["outcome"]:
                raise ValueError("original archived lifecycle differs")
            validate_lifecycle(position, record["outcome"], scenario)
            a, b = project(record, position)
            audit.append(a)
            data.append(b)
    summary = capability(audit)
    source = {"D01_admission_hashes": am["outputs_sha256"], "MR032_evaluation": om["outputs_sha256"],
              "MR025_lifecycle": lm["outputs_sha256"]["lifecycles.jsonl.gz"],
              "MR025_market": old_m["outputs_sha256"], "sessions": len(dates), "admissions": len(identity),
              "parents": {p: digest(pinned(BASE, PREFIX + p + "/report.md")) for p in PARENTS}}
    save("capability", dates, CODE, {"comparative_economics_accessed": False, "prefix_only": True},
         {"capability.json": summary, "source-reconciliation.json": source},
         {"checkpoint-support.jsonl.gz": audit, "causal-lifecycle-observations.jsonl.gz": data,
          "entry-identity.jsonl.gz": ({"day": d, "identity": k} for d, k in lookup.items())})


if __name__ == "__main__":
    run()
