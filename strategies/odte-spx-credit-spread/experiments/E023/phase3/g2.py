"""Formal G2 on the Base trades of the candidate runs, plus configuration-file identities. Written after scoring; the
conditions are revision 2 section 4 and final design Q22 (no trade = NOT ASSESSED).

Usage: python -B g2.py <create-only g2-result.json>
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPERIMENTS = HERE.parents[1]
RUNS = Path("C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E023/phase3-backtest/run-index.json")
WINDOW = {"v26": ("10:00:00", "15:00:00"), "v27": ("10:00:00", "12:00:00"), "v28": ("10:00:00", "12:00:00")}


def main():
    index = json.loads(RUNS.read_text(encoding="utf-8"))
    out = {"format": "e023-g2/1", "arms": {}}
    for version, (start, end) in WINDOW.items():
        run = index["runs"][version + ":a1.0-b1.0"]
        assert hashlib.sha256(Path(run["path"]).read_bytes()).hexdigest() == run["sha256"]
        trades = json.loads(Path(run["path"]).read_text(encoding="utf-8"))["details"]["trades"]
        otm = lambda t: t["shortStrike"] > t["spxAtEntry"] if t["side"] == "CALL" else t["shortStrike"] < t["spxAtEntry"]
        credits = sorted(t["entryFill"] for t in trades)
        checks = {
            "creditInBand": sum(1.00 <= t["entryFill"] <= 1.20 for t in trades),
            "width10": sum(abs(t["longStrike"] - t["shortStrike"]) == 10 for t in trades),
            "grid5": sum(t["shortStrike"] % 5 == 0 and t["longStrike"] % 5 == 0 for t in trades),
            "strictlyOtm": sum(bool(otm(t)) for t in trades),
            "insideWindow": sum(start <= t["entryTime"] <= end for t in trades),
        }
        one_a_day = len({t["date"] for t in trades}) == len(trades)
        passed = bool(trades) and one_a_day and all(v == len(trades) for v in checks.values())
        out["arms"][version] = {
            "entries": len(trades), **checks, "atMostOneADay": one_a_day,
            "deltaAbove010": sum(abs(t["shortDelta"]) > 0.10 for t in trades),
            "creditMin": credits[0], "creditMax": credits[-1],
            "verdict": "PASS" if passed else ("NOT ASSESSED" if not trades else "FAIL")}
    out["baselineConfigFiles"] = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(EXPERIMENTS.rglob("*.json")) if p.name.startswith(("v3-a", "v25-a", "v3.json", "v25.json"))}
    with open(sys.argv[1], "xb") as f:
        f.write((json.dumps(out, indent=1) + "\n").encode("utf-8"))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
