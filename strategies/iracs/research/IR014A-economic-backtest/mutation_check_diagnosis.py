"""Mutation check for tools/ir014a_diagnosis.py: each mutation must make at least one test in tests/test_ir014a_diagnosis.py fail.

Works on a temporary copy of the tool and the tests; the real files are never modified.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve()
BASE = HERE.parents[2]
MUTATIONS = [
    ("bucket edge 13/48 moved to the lower bucket", 'inside = (lo <= c <= hi) if hi == D("0.375")', 'inside = (lo < c <= hi) if hi == D("0.375")'),
    ("bucket edge 0.375 moved to the upper bucket", 'inside = (lo <= c <= hi) if hi == D("0.375") else (lo < c < hi) if lo == D("0.375")', 'inside = (lo <= c < hi) if hi == D("0.375") else (lo <= c < hi) if lo == D("0.375")'),
    ("out-of-range credit silently dropped", 'raise SystemExit(f"raw credit {c} falls in no bucket")', 'pass'),
    ("without-top-k uses the wrong sign", 'conc[f"total_without_top{k}_positive_dates"] = money(total - sum(pos[:k], D(0)))', 'conc[f"total_without_top{k}_positive_dates"] = money(total + sum(pos[:k], D(0)))'),
    ("drawdown equality does not move the peak", "if cum >= peak:", "if cum > peak:"),
    ("hidden-stop replacement ignores the fee", "(-D(100) * D(r[\"credit\"]) - D(r[\"fee\"]))", "(-D(100) * D(r[\"credit\"]))"),
    ("gap rate counts observed marks as scheduled", "marks - gaps)", "marks)"),
    ("category: same clock different side called same trade", 'if a["entry"] == b["entry"] and a["side"] == b["side"]:', 'if a["entry"] == b["entry"]:'),
    ("unresolved days no longer refused", 'raise SystemExit(f"unresolved trade on {day}: this diagnosis needs fully resolved pairs")', 'pass'),
    ("artifact hash check removed", 'raise SystemExit(f"RUN-001 artifact {name} differs from its manifest hash")', 'pass'),
    ("output directory may pre-exist", "out.mkdir(parents=True, exist_ok=False)", "out.mkdir(parents=True, exist_ok=True)"),
    ("fee sign flipped in the pair parts", "return D(trade[\"market\"]), D(trade[\"adjustment\"]), -D(trade[\"fee\"])", "return D(trade[\"market\"]), D(trade[\"adjustment\"]), D(trade[\"fee\"])"),
    ("sign test one-sided", "2 * sum(comb(n, i)", "sum(comb(n, i)"),
    ("clock-not-reached label lost", '"clock not reached" if not items', '"no side" if not items'),
    ("holding stratum edge moved", "(0, 30, \"<= 30 min\"), (31, 60,", "(0, 31, \"<= 30 min\"), (32, 60,"),
]


def main():
    killed = 0
    for label, old, new in MUTATIONS:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "strategies" / "iracs"
            (root / "tools").mkdir(parents=True)
            (root / "tests").mkdir()
            tool = (BASE / "tools" / "ir014a_diagnosis.py").read_text(encoding="utf-8")
            if tool.count(old) != 1:
                print(f"MUTATION NOT APPLICABLE ({tool.count(old)} matches): {label}")
                return 2
            (root / "tools" / "ir014a_diagnosis.py").write_text(tool.replace(old, new), encoding="utf-8")
            shutil.copy(BASE / "tests" / "test_ir014a_diagnosis.py", root / "tests")
            (root / "tests" / "__init__.py").write_text("")
            result = subprocess.run([sys.executable, "-m", "unittest", "-b", "tests.test_ir014a_diagnosis"], cwd=root, capture_output=True, text=True)
            status = "KILLED" if result.returncode != 0 else "SURVIVED"
            killed += result.returncode != 0
            print(f"{status:9} {label}")
    print(f"{killed} of {len(MUTATIONS)} mutations killed")
    return 0 if killed == len(MUTATIONS) else 1


if __name__ == "__main__":
    sys.exit(main())
