"""E023 frozen entry-identity parity and exit / cost verification of the 12 candidate runs. Prints no economic aggregate.

Usage: python -B parity.py <run-index.json> <create-only parity-result.json>
"""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
PHASE1 = HERE.parent / "phase1"
RESULTS = Path("C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E023")
IMPL = "4255d8bb6f699188714311dca1c232cd66f3cf54"
CELLS = ["a1.0-b1.0", "a0.6-b0.6", "a0.6-b1.0", "a1.0-b0.6"]
COUNTS = {"v26": 94, "v27": 80, "v28": 80}
EXITS = {"v26": ("MARK", 0.25), "v27": ("MARK", 0.25), "v28": ("ADJUSTED_DEBIT", 0.30)}
SLIPPAGE, STOP_MULTIPLE, TOL, EXIT_BY, CLOSE = 0.05, 2.0, 1e-12, "15:45:00", "16:00:00"


def triggered(mark, credit, basis, tp):
    """The frozen trigger at one mark: STOP_LOSS, TAKE_PROFIT or None (stop has priority)."""
    if basis == "MARK":
        if mark >= credit * STOP_MULTIPLE:
            return "STOP_LOSS"
        return "TAKE_PROFIT" if mark <= credit * tp else None
    debit = mark + SLIPPAGE
    if debit - credit * STOP_MULTIPLE >= -TOL:
        return "STOP_LOSS"
    return "TAKE_PROFIT" if debit - credit * tp <= TOL else None


def exit_violations(t, basis, tp, steps=None):
    """Problems of one trade record. steps: the day's trace after entry (base cells only), or None."""
    bad = []
    reason, credit, fill, at = t["exitReason"], t["entryFill"], t["exitFill"], t["exitTime"]
    if reason == "UNRESOLVED":
        if fill is not None or t["netPnl"] is not None:
            bad.append("unresolved position with a payoff")
        return bad
    if fill is None or t["netPnl"] is None:
        return ["resolved exit without a fill"]
    if abs((credit - fill) * 100 - t["netPnl"]) > 1e-9:  # commission 0
        bad.append("P&L identity")
    if reason == "SETTLED_AT_CLOSE":
        if at != CLOSE:
            bad.append("settlement time")
    else:
        mark = fill - SLIPPAGE
        # a fill of mark + slippage loses at most a rounding unit; recompute the trigger with that allowance
        hit = {triggered(mark + e, credit, basis, tp) for e in (-TOL, 0.0, TOL)}
        if reason in ("STOP_LOSS", "TAKE_PROFIT"):
            if reason not in hit or at > EXIT_BY:
                bad.append("exit without its trigger")
        elif reason == "TIME":
            if at != EXIT_BY or hit - {None} == hit:
                bad.append("TIME exit that is not 15:45 or was a trigger")
        elif reason == "TIME_LATE":
            if not at > EXIT_BY:
                bad.append("late exit not late")
        else:
            bad.append("unexpected exit reason " + reason)
    for s in steps or []:
        if s["time"] < at:
            if s["decision"] != "HOLD":
                bad.append("closed before the recorded exit")
            elif s["markPrice"] is not None and (triggered(s["markPrice"], credit, basis, tp) or s["time"] >= EXIT_BY):
                bad.append("held through a trigger at " + s["time"])
        elif s["time"] == at and reason != "SETTLED_AT_CLOSE":
            if s["decision"] != "CLOSE" or abs(max(0.0, s["markPrice"] + SLIPPAGE) - fill) > TOL:
                bad.append("fill is not the closing step's mark")
    return bad


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def canonical(v):
    return hashlib.sha256(json.dumps(v, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def main():
    index = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    manifest = json.loads((PHASE1 / "entry-identity-manifest.json").read_text(encoding="utf-8"))
    expected = json.loads((RESULTS / "phase1-coverage" / "expected-input.json").read_text(encoding="utf-8"))
    report = {"format": "e023-entry-parity/1", "entryManifestSha256": sha(PHASE1 / "entry-identity-manifest.json"),
              "runIndexSha256": sha(sys.argv[1]), "runs": {}}
    failures = []
    for version, count in COUNTS.items():
        frozen = manifest["versions"][version]["entries"]
        basis, tp = EXITS[version]
        for cell in CELLS:
            key = f"{version}:{cell}"
            entry = index["runs"][key]
            if sha(entry["path"]) != entry["sha256"]:
                failures.append(key + ": output identity")
                continue
            run = json.loads(Path(entry["path"]).read_text(encoding="utf-8"))
            m, details = run["manifest"], run["details"]
            bad = []
            if run["status"] != "COMPLETED" or m["engineCommit"][:7] != IMPL[:7]:
                bad.append("status or engine commit")
            if {f["date"]: f["sha256"] for f in m["dataFiles"]} != expected:
                bad.append("input manifest")
            if [d["date"] for d in details["days"]] != sorted(expected):
                bad.append("day list")
            trades = details["trades"]
            if len(trades) != count or len(frozen) != count:
                bad.append(f"trade count {len(trades)}")
            for t, f in zip(trades, frozen):
                same = ((t["date"], t["entryTime"][:5], t["side"], t["shortStrike"], t["longStrike"]) ==
                        (f["date"], f["time"][:5], f["side"], f["shortStrike"], f["longStrike"]))
                decision = canonical({"callScore": t["callScore"], "putScore": t["putScore"],
                                      "ruleResults": t["ruleResults"], "quality": t["entryQuality"],
                                      "facts": t["entryFacts"], "belowMinCredit": t["belowMinCredit"]})
                if not same:
                    bad.append(t["date"] + " identity")
                if t["entryPrice"] != f["modelPrice"] or t["entryFill"] != f["cells"][cell]["entryFill"]:
                    bad.append(t["date"] + " entry credit")
                if decision != f["decisionSha256"]:
                    bad.append(t["date"] + " decision identity")
                if cell == CELLS[0] and t["entryFill"] != f["baseEntryCredit"]:
                    bad.append(t["date"] + " base credit")
            trace = details.get("trace") or []
            if (cell == CELLS[0]) != bool(trace):
                bad.append("trace presence")
            by_day = {}
            for s in trace:
                by_day.setdefault(s["date"], []).append(s)
            held_without_mark = 0
            for t in trades:
                steps = [s for s in by_day.get(t["date"], []) if s["time"] > t["entryTime"]] if trace else None
                held_without_mark += sum(s["decision"] == "HOLD" and s["markPrice"] is None and s["time"] <= t["exitTime"]
                                         for s in steps or [])
                bad += [t["date"] + " " + p for p in exit_violations(t, basis, tp, steps)]
            report["runs"][key] = {
                "path": entry["path"], "sha256": entry["sha256"], "trades": len(trades), "violations": bad[:40],
                "violationCount": len(bad), "exitTraceChecked": bool(trace),
                "exitReasons": dict(sorted(Counter(t["exitReason"] for t in trades).items())),
                "lateExits": sum(t["exitReason"] == "TIME_LATE" for t in trades),
                "unresolved": sum(t["exitReason"] == "UNRESOLVED" for t in trades),
                "heldStepsWithoutMark": held_without_mark if trace else None}
            failures += [key] if bad else []
            print(key, "trades", len(trades), "violations", len(bad), bad[:3])
    for cell in CELLS:
        pair = [[(t["date"], t["entryTime"], t["side"], t["shortStrike"], t["longStrike"], t["entryFill"]) for t in
                 json.loads(Path(index["runs"][f"{v}:{cell}"]["path"]).read_text(encoding="utf-8"))["details"]["trades"]]
                for v in ("v27", "v28")]
        if pair[0] != pair[1]:
            failures.append("v27 / v28 entry identity differs in " + cell)
    report["v27v28EntryIdentical"] = not any(f.startswith("v27 / v28") for f in failures)
    report["failures"] = failures
    report["verdict"] = "PASS" if not failures else "STOP"
    with open(sys.argv[2], "xb") as f:
        f.write((json.dumps(report, indent=1) + "\n").encode("utf-8"))
    print("VERDICT", report["verdict"], failures)


if __name__ == "__main__":
    main()
