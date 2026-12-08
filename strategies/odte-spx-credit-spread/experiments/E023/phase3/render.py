"""Presentation only (written after scoring): print score-result.json as Markdown tables. Computes no new gate.

Usage: python -B render.py <create-only tables.md>
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CELLS = ["a1.0-b1.0", "a0.6-b0.6", "a0.6-b1.0", "a1.0-b0.6"]
PERIODS = ["combined", "development", "reference"]
ARMS = {"O": "v3", "A": "v25", "B": "v26", "C": "v27", "D": "v28"}


def fmt(v, d=2):
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:.{d}f}"
    return str(v)


def table(out, head, rows):
    out.append("| " + " | ".join(head) + " |")
    out.append("|" + "---|" * len(head))
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    out.append("")


def main():
    s = json.loads((HERE / "score-result.json").read_text(encoding="utf-8"))
    m = s["metrics"]
    out = ["# E023 — score tables (generated from score-result.json)", ""]
    cols = [("trades", "trades", 0), ("avgEntryCredit", "credit", 3), ("netTotal", "net", 0), ("netPerValidDay", "net/day", 2),
            ("expectancy", "exp/trade", 2), ("winRate", "win", 3), ("avgWin", "avg win", 2), ("avgLoss", "avg loss", 2),
            ("profitFactor", "PF", 2), ("maxDrawdown", "max DD", 0), ("stops", "stops", 0), ("stopRate", "stop rate", 3),
            ("rapid5", "r5", 0), ("rapid10", "r10", 0), ("overshootTotal", "overshoot", 0), ("overshootPerStop", "ovs/stop", 1),
            ("lossToCredit", "loss/C", 2), ("overshootToCredit", "ovs/C", 2), ("worstLoss", "worst", 0),
            ("worst10Loss", "worst10", 0), ("netAfterTwoDollarsPerTrade", "net-$2", 0), ("unresolved", "unres", 0)]
    for cell in CELLS:
        for period in PERIODS:
            out.append(f"## Metrics {cell} {period}")
            out.append("")
            table(out, ["metric"] + [ARMS[a] for a in ARMS],
                  [[label] + [fmt(m[f"{a}:{cell}:{period}"].get(k), d) for a in ARMS] for k, label, d in cols])
    out.append("## Stop decomposition, base combined")
    out.append("")
    for a in ARMS:
        out.append(f"- {ARMS[a]}: {json.dumps(m[f'{a}:a1.0-b1.0:combined']['stopDecomposition'])}; "
                   f"exits {json.dumps(m[f'{a}:a1.0-b1.0:combined']['exits'])}")
    out.append("")
    for name, c in s["comparisons"].items():
        out += [f"## {name} ({c['role']})", ""]
        for key, value in c.items():
            if key != "role":
                out.append(f"- **{key}**: `{json.dumps(value)}`")
        out.append("")
    for key in ("reselection", "afternoonDaysRemovedByC", "exitPolicyTransitionsCtoD", "riskGeometry", "byVix", "bySide"):
        out += [f"## {key}", "", "```json", json.dumps(s[key], indent=1), "```", ""]
    with open(sys.argv[1], "xb") as f:
        f.write(("\n".join(out)).encode("utf-8"))
    print("lines", len(out))


if __name__ == "__main__":
    main()
