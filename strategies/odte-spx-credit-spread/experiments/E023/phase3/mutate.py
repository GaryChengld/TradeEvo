"""Manual mutations of score.py and parity.py, each applied to a scratch copy; every one must fail the tests.

Usage: python -B mutate.py <new scratch directory> <create-only json>
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MUTATIONS = [
    ("score", "unresolved counted as zero", 'None if t["netPnl"] is None or out[t["date"]] is None else', '0.0 if t["netPnl"] is None else'),
    ("score", "drawdown peak not from zero", "total = peak = worst = 0.0", "total = peak = worst = 0.0\n    peak = values[0]"),
    ("score", "mark overshoot keeps slippage", "(fill - SLIPPAGE) - STOP_MULTIPLE * c", "fill - STOP_MULTIPLE * c"),
    ("score", "risk limit 20 percent", "b <= 1.10 * a + USD_TOL", "b <= 1.20 * a + USD_TOL"),
    ("score", "stop-rate limit strict", "diff <= Fraction(points, 100)", "diff < Fraction(points, 100)"),
    ("score", "rapid excludes the boundary", '"rapid5": sum(t["holdMinutes"] <= 5 for t in stops), "rapid10"', '"rapid5": sum(t["holdMinutes"] < 5 for t in stops), "rapid10"'),
    ("score", "material threshold dropped", "combined >= 2 * len(days) - USD_TOL", "combined > 0"),
    ("score", "robustness without base", "BASE in positive and len(positive) >= 3", "len(positive) >= 3"),
    ("score", "concentration not removed", "trimmed = combined - max(0.0, base[best])", "trimmed = combined"),
    ("score", "frequency floor/ceil swapped", "math.ceil(Fraction(4, 5) * n_a), math.floor(", "math.floor(Fraction(4, 5) * n_a), math.floor("),
    ("score", "reach ignored", 'elif not out["E6"]["met"]:', "elif False:"),
    ("parity", "stop trigger not inclusive", "if mark >= credit * STOP_MULTIPLE:", "if mark > credit * STOP_MULTIPLE:"),
    ("parity", "debit basis ignores slippage", "debit = mark + SLIPPAGE", "debit = mark"),
    ("parity", "cost identity not checked", 'bad.append("P&L identity")', "pass"),
    ("parity", "held steps not checked", 'bad.append("held through a trigger at " + s["time"])', "pass"),
    ("parity", "closing mark not checked", 'bad.append("fill is not the closing step\'s mark")', "pass"),
]


def main():
    scratch, out = Path(sys.argv[1]), Path(sys.argv[2])
    scratch.mkdir(parents=True, exist_ok=False)
    results = []
    for number, (module, name, old, new) in enumerate(MUTATIONS, 1):
        work = scratch / f"m{number:02d}"
        work.mkdir()
        for f in ("score.py", "parity.py", "test_score.py", "test_parity.py"):
            shutil.copy(HERE / f, work / f)
        source = (work / f"{module}.py").read_text(encoding="utf-8")
        if source.count(old) != 1:
            sys.exit("STOP: mutation does not apply once: " + name)
        (work / f"{module}.py").write_text(source.replace(old, new), encoding="utf-8")
        p = subprocess.run([sys.executable, "-B", "-m", "unittest", "test_" + module], cwd=work, capture_output=True)
        results.append({"id": f"M{number:02d}", "module": module, "mutation": name,
                        "outcome": "KILLED" if p.returncode else "SURVIVED"})
    with open(out, "xb") as f:
        f.write((json.dumps(results, indent=1) + "\n").encode("utf-8"))
    print(sum(r["outcome"] == "KILLED" for r in results), "of", len(results), "killed;",
          [r["mutation"] for r in results if r["outcome"] != "KILLED"])


if __name__ == "__main__":
    main()
