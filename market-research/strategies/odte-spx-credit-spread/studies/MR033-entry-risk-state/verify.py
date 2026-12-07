"""Independently reconcile MR033 commitments, admissions, capture and economics."""
from collections import Counter, defaultdict
import json
from math import fsum, isclose
from pathlib import Path
import platform
import sys

platform.machine = lambda: "AMD64"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "opportunities"))
from dual_location_admission import position_key
from entry_risk_source import frozen
from practical_source import rows
from run_mr013_market import artifact


def check(flag, why):
    if not flag:
        raise ValueError(why)


def run():
    root, m, rev = frozen()
    out, om, _ = frozen("evaluation", "analysis-receipt.json")
    dates = m["dates"]
    check(len(dates) == 148 and dates == om["dates"], "calendar differs")
    check((om["admission_commit"], om["admission_outputs"]) == (rev, m["outputs_sha256"]), "evaluation lineage differs")
    schedules = {(r["day"], r["book"]): r for r in rows(root, m, "admission-ledger.jsonl.gz")}
    tape = defaultdict(list)
    for r in rows(root, m, "decisions.jsonl.gz"):
        tape[r["day"]].append(r)
    check(sum(map(len, tape.values())) == 7104 and len(schedules) == 444, "schedule differs")
    for day in dates:
        eligible = [r for r in tape[day] if r["original_eligible"]]
        initial = min(eligible, key=lambda r: r["entry"], default=None)
        candidates = [r for r in eligible if r["side"] == initial["side"] and
                      r["buffer_ratio"] is not None and r["buffer_ratio"] >= 1] if initial else []
        actual = min(candidates, key=lambda r: r["entry"], default=None)
        key = lambda r: (r["entry"], r["side"], r["position_id"]) if r else None
        check(key(initial) == position_key(schedules[day, "D01"]), "independent disabled-veto parity differs")
        check(key(actual) == position_key(schedules[day, "D02"]), "independent exact D02 choice differs")
    mk = json.loads(artifact(out, om, "market.json"))
    hits = Counter()
    for row in rows(out, om, "market-ledger.jsonl.gz"):
        key = (row["entry"], row["side"], row["id"]) if row["id"] else None
        check(key == position_key(schedules[row["day"], row["book"]]), "evaluation position identity differs")
        hits[row["book"]] += row["capture"] == 1
    check(all(n == mk["books"][k]["supported_slr"] for k, n in hits.items()), "SLR accounting differs")
    diag = json.loads(artifact(out, om, "warning-diagnosis.json"))
    check(diag["net_capture_difference"] == hits["D02"] - hits["D01"], "deferral reconciliation differs")
    money = json.loads(artifact(out, om, "economics.json"))
    pairs = defaultdict(list)
    for r in rows(out, om, "economic-paired-days.jsonl.gz"):
        pairs[r["reference"], r["scenario"]].append(r)
    for (ref, scenario), g in pairs.items():
        delta = money["books"]["D02"][scenario]["known_net"] - money["books"][ref][scenario]["known_net"]
        check(len(g) == 148 and isclose(fsum(r["known_component"] for r in g), delta, abs_tol=1e-8),
              "paired economic verification differs")
    check({n for n in om["outputs_sha256"] if n.startswith("atlas/")} ==
          {"atlas/index.html"} | {f"atlas/{d}.html" for d in dates}, "atlas paths differ")
    print("MR033 verified causal-only freeze, direction and cap, exact admissions, capture, economics and 148 atlas pages.")


if __name__ == "__main__":
    run()
