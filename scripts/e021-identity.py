"""M014 / E021 Phase 3 identity gate (outcome-free output): do the v21 runs block exactly the 24 trades of the approved
coverage count, and keep every other v3 trade unchanged?

python scripts/e021-identity.py --coverage COVERAGE.json --commit COMMIT \
    --run v3:1-1=RUN.json --run v21:1-1=RUN.json ... (four cells each: 1-1, 0.6-0.6, 0.6-1.0, 1.0-0.6) --out PREFIX

Checks (all must pass; the report says PASS or FAIL and names mismatches by date, never a P&L figure):
  C1 the coverage file is the approved one (SHA-256); every run COMPLETED, engineCommit = COMMIT, not dirty; v3 runs
     are strategy version 3, v21 runs version 21 with the guard class; all eight runs share dataHash, dataDates and
     the pricing hash (manifest assumptions.pricingHash).
  C2 per cell: no v21 trade on a date without a v3 trade (no replacement), at most one per date, every v21 trade
     equals v3's trade on that date field for field once the fields E021 adds are removed (entry, exit, strikes,
     fills, net P&L and every other field, so no side switch), its own-side guard rule is FALSE or UNKNOWN, and v21
     has exactly len(v3) - 24 trades (87 on the approved data).
  C3 per cell: the removed trades (v3 dates without a v21 trade), as (date, entry time, side), equal the coverage
     count's blocked entries exactly.
  C4 base cell 1-1 (trace on): for each blocked entry the trace step at v3's entry time is NO_TRADE with reason
     OR_MID_GUARD, its or1000Type equals the coverage type, its side's guard rule is TRUE; no OPEN follows that day;
     OR_MID_GUARD appears exactly on those 24 steps.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

COVERAGE_SHA = "3fca262bf4883a9164064262a820056712cdbf91d654a6d7ca2b6434b447340d"
CELLS = ("1-1", "0.6-0.6", "0.6-1.0", "1.0-0.6")
GUARD_CLASS = "com.tradeevo.strategies.odtespx.OpeningRangeGuardOdteStrategy"
CALL_RULE, PUT_RULE = "or-mid-block-call", "or-mid-block-put"
REASON = "OR_MID_GUARD"
# What E021 adds to v3's output: the opening-range facts and the two guard rule results (in entryFacts, ruleResults).
ADDED = ("or1000Type", "or1000Status", "or1000Reason", "or1000High", "or1000Low", "or1000Mid", "or1000Width",
         "spxVsOr1000Mid", "or1000Position", CALL_RULE, PUT_RULE)


def strip(value):
    """A copy without the keys E021 adds, at any depth."""
    if isinstance(value, dict):
        return {k: strip(v) for k, v in value.items() if k not in ADDED}
    if isinstance(value, list):
        return [strip(v) for v in value]
    return value


def load(path):
    data = Path(path).read_bytes()
    return json.loads(data.decode("utf-8")), hashlib.sha256(data).hexdigest()


def blocked_rows(coverage):
    return {(e["date"], e["entryTime"], e["side"]): e["status"] for e in coverage["entryRows"] if e["blocked"]}


def check(coverage, coverage_sha, runs, commit, expected_sha=COVERAGE_SHA):
    """runs: {(label, cell): run dict}. Returns (checks, problems)."""
    problems = {"C1": [], "C2": [], "C3": [], "C4": []}
    if coverage_sha != expected_sha:
        problems["C1"].append(f"coverage sha256 {coverage_sha} is not the approved {expected_sha}")
    need = {(l, c) for l in ("v3", "v21") for c in CELLS}
    if set(runs) != need:
        problems["C1"].append(f"runs given {sorted(runs)}; need {sorted(need)}")
        return problems
    first = runs[("v3", "1-1")]
    for (label, cell), r in sorted(runs.items()):
        m = r.get("manifest") or {}
        name = f"{label}:{cell}"
        if r.get("status") != "COMPLETED":
            problems["C1"].append(f"{name} status {r.get('status')}")
        if m.get("engineCommit") != commit or m.get("engineDirty") is not False:
            problems["C1"].append(f"{name} engineCommit {m.get('engineCommit')} dirty {m.get('engineDirty')}")
        version = (r.get("strategy") or {}).get("version")
        if version != (3 if label == "v3" else 21):
            problems["C1"].append(f"{name} strategy version {version}")
        if label == "v21" and m.get("strategyClass") != GUARD_CLASS:
            problems["C1"].append(f"{name} strategyClass {m.get('strategyClass')}")
        if m.get("dataHash") != first["manifest"].get("dataHash") or r.get("dataDates") != first.get("dataDates"):
            problems["C1"].append(f"{name} data differs from v3:1-1")
        pricing = (m.get("assumptions") or {}).get("pricingHash")
        if not pricing or pricing != (first["manifest"].get("assumptions") or {}).get("pricingHash"):
            problems["C1"].append(f"{name} pricingHash {pricing} differs from v3:1-1")
    expected = blocked_rows(coverage)
    for cell in CELLS:
        v3 = runs[("v3", cell)]["details"]["trades"]
        v21 = runs[("v21", cell)]["details"]["trades"]
        by3 = {}
        for t in v3:
            by3.setdefault(t["date"], []).append(t)
        seen = set()
        for t in v21:
            d = t["date"]
            if d in seen:
                problems["C2"].append(f"{cell} {d}: more than one v21 trade")
            seen.add(d)
            if d not in by3:
                problems["C2"].append(f"{cell} {d}: v21 trade on a day without a v3 trade (replacement)")
            elif strip(t) not in by3[d]:
                problems["C2"].append(f"{cell} {d}: retained trade differs from v3's")
            own = (t.get("ruleResults") or {}).get(CALL_RULE if t.get("side") == "CALL" else PUT_RULE)
            if own not in ("FALSE", "UNKNOWN"):
                problems["C2"].append(f"{cell} {d}: retained trade's own-side guard rule is {own}")
        if len(v21) != len(v3) - len(expected):
            problems["C2"].append(f"{cell}: {len(v21)} v21 trades, expected {len(v3)} - {len(expected)}")
        removed = {(t["date"], t["entryTime"], t["side"]) for t in v3 if t["date"] not in seen}
        if removed != set(expected):
            for k in sorted(set(expected) - removed):
                problems["C3"].append(f"{cell} {k}: expected blocked, not removed")
            for k in sorted(removed - set(expected)):
                problems["C3"].append(f"{cell} {k}: removed, not in the coverage count")
    trace = runs[("v21", "1-1")]["details"].get("trace") or []
    steps = {(s["date"], s["time"]): s for s in trace}
    guarded = {(s["date"], s["time"]) for s in trace if s.get("reason") == REASON}
    if guarded != {(d, tm) for d, tm, _ in expected}:
        problems["C4"].append(f"{REASON} steps {len(guarded)} differ from the 24 coverage entries: "
                              f"{sorted(guarded ^ {(d, tm) for d, tm, _ in expected})[:5]}")
    for (d, tm, side), typ in sorted(expected.items()):
        s = steps.get((d, tm))
        if s is None:
            problems["C4"].append(f"{d} {tm}: no trace step")
            continue
        facts, rr = s.get("facts") or {}, s.get("ruleResults") or {}
        if s.get("decision") != "NO_TRADE" or s.get("reason") != REASON:
            problems["C4"].append(f"{d} {tm}: decision {s.get('decision')} reason {s.get('reason')}")
        if facts.get("or1000Type") != typ:
            problems["C4"].append(f"{d} {tm}: or1000Type {facts.get('or1000Type')} vs coverage {typ}")
        if rr.get(CALL_RULE if side == "CALL" else PUT_RULE) != "TRUE":
            problems["C4"].append(f"{d} {tm}: {side} guard rule {rr.get(CALL_RULE if side == 'CALL' else PUT_RULE)}")
        if any(x["date"] == d and x["time"] > tm and x.get("decision") == "OPEN" for x in trace):
            problems["C4"].append(f"{d}: an OPEN after the guard")
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--coverage", required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--run", action="append", default=[], help="LABEL:CELL=RUN.json")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out_json, out_md = Path(a.out + ".json"), Path(a.out + ".md")
    if out_json.exists() or out_md.exists():
        sys.exit("outputs exist; nothing is overwritten")
    coverage, csha = load(a.coverage)
    runs, inputs = {}, {}
    for spec in a.run:
        key, path = spec.split("=", 1)
        label, cell = key.split(":", 1)
        runs[(label, cell)], inputs[key] = load(path)
    problems = check(coverage, csha, runs, a.commit)
    ok = not any(problems.values())
    rep = {"pass": ok, "checks": {k: ("PASS" if not v else "FAIL") for k, v in problems.items()},
           "problems": problems, "coverageSha256": csha, "commit": a.commit,
           "runs": {k: {"sha256": h, "runId": runs[tuple(k.split(":", 1))].get("runId")} for k, h in inputs.items()}}
    lines = ["# E021 identity gate", "", f"**{'PASS' if ok else 'FAIL — STOP before any P&L evaluation'}**", "",
             f"Commit `{a.commit}`; coverage sha256 `{csha}`.", ""]
    lines += [f"- {k}: {v}" for k, v in rep["checks"].items()] + [""]
    lines += [f"- run {k}: `{v['runId']}` sha256 `{v['sha256']}`" for k, v in rep["runs"].items()]
    for k, v in problems.items():
        lines += [f"- {k} problem: {p}" for p in v]
    out_json.write_bytes(json.dumps(rep, indent=1).encode("utf-8"))
    out_md.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
