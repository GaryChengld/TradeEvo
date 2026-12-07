"""Independently check committed MR034 causal capability and atlas artifacts."""
from collections import Counter
import json
from pathlib import Path
import platform
import sys

platform.machine = lambda: "AMD64"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "opportunities"))

from displacement_source import keyed
from early_loss_source import freeze
from practical_source import rows
from run_mr013_market import artifact


def check(condition, why):
    if not condition:
        raise ValueError(why)


def run():
    a, m, rev = freeze("capability")
    b, bm, _ = freeze("publication", "publication-receipt.json")
    dates = m["dates"]
    check(len(dates) == 148 and dates == bm["dates"], "schedule scope changed")
    check((bm["capability_commit"], bm["capability_outputs"]) == (rev, m["outputs_sha256"]),
          "publication lineage differs")
    check(m["prefix_only"] and not m["comparative_economics_accessed"], "staging guard differs")
    entries = rows(a, m, "entry-identity.jsonl.gz")
    check([r["day"] for r in entries] == dates, "D01 schedule differs")
    check(Counter(r["identity"][1] for r in entries if r["identity"]) == {"PUT": 59, "CALL": 84},
          "D01 side census differs")
    entry = {r["day"]: r["identity"] for r in entries}
    support = rows(a, m, "checkpoint-support.jsonl.gz")
    obs = keyed(rows(a, m, "causal-lifecycle-observations.jsonl.gz"), ("id", "scenario"))
    q = json.loads(artifact(a, m, "capability.json"))
    check(len(support) == len(obs) == 286, "scenario census differs")
    for r in support:
        check(entry[r["day"]] == [r["entry"], r["side"], r["id"]], "scenario identity differs")
        t = r["entry"] + 1800
        check(t == r["checkpoint"], "checkpoint clock differs")
        available = obs[r["id"], r["scenario"]]["observations"]
        check(all(x["at"] <= t for x in available), "later valuation entered the decision tape")
        check([x["at"] for x in available] == list(range(r["entry"] + 300, available[-1]["at"] + 1, 300)),
              "available-at grid differs")
        qualified = available[-1]["at"] == t and all(x["debit"] is not None for x in available)
        check(r["supported"] == (qualified and available[-1]["warning"] is not None),
              "usable checkpoint classification differs")
    for k, expected in (("baseline", (118, 95, 6)), ("conservative", (71, 56, 12))):
        g = [r for r in support if r["scenario"] == k]
        observed = (sum(r["applicability"] == "KNOWN_OPEN" for r in g), sum(r["supported"] for r in g),
                    sum(r["supported_warning"] is True for r in g))
        check(observed == expected, "independent support counts differ")
        check(not q["scenarios"][k]["valuation_gate"], "unsupported gate advanced")
    check(q["status"] == "FAIL", "Stage A stop changed")
    check({n for n in bm["outputs_sha256"] if n.startswith("atlas/")} ==
          {"atlas/index.html"} | {f"atlas/{d}.html" for d in dates}, "atlas scope differs")
    print("MR034 verified D01 identities, six-bar checkpoint coverage, the Stage A stop, and 148 reproduced atlas pages.")


if __name__ == "__main__":
    run()
