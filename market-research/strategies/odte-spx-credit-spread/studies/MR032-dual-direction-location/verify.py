"""Verify both MR032 reproductions and independently reconcile the signed book ledgers."""
from collections import Counter, defaultdict
import json
from math import fsum, isclose
from pathlib import Path
import platform
import sys

platform.machine = lambda: "AMD64"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "opportunities"))

from dual_location_source import frozen
from practical_source import rows
from run_mr013_market import artifact


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def run():
    a, am, revision = frozen()
    e, em, _ = frozen("evaluation", "analysis-receipt.json")
    dates = am["dates"]
    check(dates == em["dates"] and len(dates) == 148, "calendar differs")
    check(em["admission_commit"] == revision and em["frozen_hashes"] == am["outputs_sha256"],
          "evaluation is unlinked to admissions")
    schedule = {(r["book"], r["day"]): r for r in rows(a, am, "admission-ledger.jsonl.gz")}
    check(len(schedule) == 592, "book-day keys differ")
    obs = defaultdict(list)
    for r in rows(a, am, "decision-ledger.jsonl.gz"):
        obs[r["day"]].append(r)
    check(sum(map(len, obs.values())) == 7104, "side-clocks differ")
    def key(r):
        return r["entry"], r["side"], r["position_id"]

    def entry(r):
        return (r["admission"]["entry"], r["side"], r["admission"]["position_id"]) if r["admission"] else None

    for i, day in enumerate(dates, 1):
        p = "PUT" if i % 2 else "CALL"
        eligible = [r for r in obs[day] if r["eligible"]]
        control = sorted(eligible, key=lambda r: (r["entry"], r["side"] != p))
        location = sorted((r for r in eligible if r["qualifies"] is True), key=lambda r: r["entry"])
        for book, candidates in (("C", control), ("D01", location)):
            check(entry(schedule[book, day]) == (key(candidates[0]) if candidates else None),
                  "chronological eligibility check failed")
        anchored = [entry(schedule[b, day]) for b in ("A", "B") if schedule[b, day]["admission"]]
        check(entry(schedule["D01", day]) == min(anchored, default=None), "frozen A/B parity differs")

    risk = json.loads(artifact(e, em, "market.json"))
    actual = Counter()
    for r in rows(e, em, "market-ledger.jsonl.gz"):
        original = entry(schedule[r["book"], r["day"]])
        check(original == ((r["entry"], r["side"], r["id"]) if r["id"] else None), "market identity changed")
        actual[r["book"]] += int(r["capture"] == 1)
    check(all(risk["books"][b]["supported_slr"] == actual[b] for b in actual), "SLR totals differ")
    days = rows(e, em, "opportunity-days.jsonl.gz")
    check(len(days) == 148 and sum(r["opportunity_date"] for r in days) == 127, "eligible date catalog changed")
    econ = json.loads(artifact(e, em, "economics.json"))
    paired = defaultdict(list)
    for r in rows(e, em, "economic-paired-days.jsonl.gz"):
        paired[r["reference"], r["scenario"]].append(r)
    for (ref, scenario), g in paired.items():
        expected = econ["books"]["D01"][scenario]["known_net"] - econ["books"][ref][scenario]["known_net"]
        check(len(g) == 148 and isclose(fsum(r["known_component"] for r in g), expected, abs_tol=1e-8),
              "signed economic ledger does not reconcile")
    check(set(k for k in em["outputs_sha256"] if k.startswith("atlas/")) ==
          {"atlas/index.html"} | {f"atlas/{d}.html" for d in dates}, "atlas scope differs")
    print("MR032 reproduced both stages, shared caps, original Location parity, archive joins and 148 atlas pages.")


if __name__ == "__main__":
    run()
