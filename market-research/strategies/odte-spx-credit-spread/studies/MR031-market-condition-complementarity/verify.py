"""Independently reconcile committed MR031 receipts, exact clocks and counts."""
from collections import Counter
import json
from pathlib import Path
import platform
import sys

platform.machine = lambda: "AMD64"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "opportunities"))

from complementarity_causal import CLOCKS
from complementarity_source import BASE, PREFIX, REL, ROOT, REPO
from displacement_source import keyed
from location_admission import run_manifest
from phase1.pricing import git
from post_entry_source import pinned
from practical_source import rows
from run_mr013_market import artifact
from underlying_risk.source import git_blob


def check(condition, message):
    if not condition:
        raise ValueError(message)


def receipt(name, stage):
    path = REL + "/" + name
    rev = git(REPO, "log", "-1", "--format=%H", "--", path)
    check(bool(rev), f"missing committed receipt for {stage}")
    expected = json.loads(pinned(rev, path))
    primary, pm = run_manifest(ROOT, expected, stage)
    secondary, sm = run_manifest(ROOT, expected["reproduction"], stage)
    check(primary != secondary and pm["outputs_sha256"] == sm["outputs_sha256"], f"{stage} did not reproduce")
    for root, manifest in ((primary, pm), (secondary, sm)):
        for artifact_name in manifest["outputs_sha256"]:
            artifact(root, manifest, artifact_name)
    return primary, pm


def run():
    causal, cm = receipt("causal-freeze.json", "causal")
    market, mm = receipt("market-freeze.json", "market")
    completed, bm = receipt("analysis-receipt.json", "correspondence")
    dates = cm["dates"]
    check(len(dates) == 148 and dates == mm["dates"] == bm["dates"], "calendar differs")
    check(not cm["future_risk_accessed"] and not cm["option_outcomes_accessed"]
          and mm["future_risk_accessed"] and not mm["option_outcomes_accessed"], "stage isolation differs")
    member = keyed(rows(causal, cm, "membership.jsonl.gz"), ("day", "entry", "side"))
    scored = keyed(rows(market, mm, "side-coverage.jsonl.gz"), ("day", "entry", "side"))
    check(set(member) == set(scored) == {(d, t, s) for d in dates for t in CLOCKS for s in ("PUT", "CALL")},
          "clock or side keys differ")
    for k, r in member.items():
        z, x = r["location"], r["displacement_bp"]
        l = None if z is None else z <= .25 if k[2] == "PUT" else z >= .75
        d = None if x is None else x >= 10
        expected_u = True if l is True or d is True else False if l is False and d is False else None
        expected_i = False if l is False or d is False else True if l is True and d is True else None
        check((r["L"], r["D"], r["U"], r["I"]) == (l, d, expected_u, expected_i), f"membership differs {k}")
    report = json.loads(artifact(market, mm, "market-results.json"))
    positions = keyed(rows(completed, bm, "economic-links.jsonl.gz"), ("day", "entry", "side"))
    check(Counter(k[2] for k in positions) == {"PUT": 2827, "CALL": 2368}, "PCV2 tally differs")
    check(len({r["id"] for r in positions.values()}) == 5195, "duplicate archived identity")
    gate = json.loads(artifact(completed, bm, "gates.json"))
    for side in ("PUT", "CALL"):
        base, union, common_base, common_union = set(), set(), set(), set()
        for k, r in scored.items():
            if k[2] != side or not r["slr_complete"] or not r["slr"] or r["category"] == "UNKNOWN":
                continue
            for condition, dates_hit, dates_eligible in (("L", base, common_base), ("U", union, common_union)):
                if r[condition]:
                    dates_hit.add(k[0])
                    if k in positions and member[k]["history_support"]:
                        dates_eligible.add(k[0])
        result = report["sides"][side]["primary"]
        check((len(base), len(union)) == (result["L_dates"], result["U_dates"]), "coverage does not reconcile")
        check(base <= union and common_base <= common_union, "nested coverage does not reconcile")
        check(len(common_union - common_base) == gate[side]["G07"]["incremental_dates"], "construction gate differs")
    books = rows(completed, bm, "frozen-book-diagnosis.jsonl.gz")
    check(Counter((r["source"], r["book"], r["day"]) for r in books).most_common(1)[0][1] == 1, "book-day duplicated")
    for r in books:
        if r["id"]:
            p = positions[r["day"], r["entry"], r["side"]]
            check(r["id"] == p["id"], "book identity differs")
            for scenario, pnl in r["pnl"].items():
                check(pnl == p["pricing"][scenario]["pnl"], "book economics differ")
    check(set(n for n in bm["outputs_sha256"] if n.startswith("atlas/")) ==
          {f"atlas/{d}.html" for d in dates} | {"atlas/index.html"}, "atlas dates differ")
    for path in ("MR028-multi-horizon-market-risk/report.md", "MR029-call-location-slr-opportunity-formation/report.md",
                 "MR030-sequential-opportunity-selection/report.md"):
        check(git_blob(BASE, PREFIX + path) == git_blob("HEAD", PREFIX + path), "historical verdict/report changed")
    print("MR031 reproduced artifacts, market identities, paired coverage, PCV2, books and 148 atlas pages verified.")


if __name__ == "__main__":
    run()
