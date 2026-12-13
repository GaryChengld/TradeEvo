"""Mutation check for the H5 screening: each mutation of src/python/iracs/excursion.py or tools/ir014a_h5_screening.py must make at least
one test in tests/test_ir014a_h5_screening.py fail. Works on a temporary copy; the real files are never modified."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]            # strategies/iracs
MUT = "src/python/iracs/excursion.py"
RUN = "tools/ir014a_h5_screening.py"
MUTATIONS = [
    ("stop tested at the less adverse extreme", MUT, "stop_possible = max(debits) >= stop_level - E.TOL", "stop_possible = min(debits) >= stop_level - E.TOL"),
    ("target tested at the less favourable extreme", MUT, "target_possible = min(debits) <= target_level + E.TOL", "target_possible = max(debits) <= target_level + E.TOL"),
    ("stop level exclusive", MUT, "stop_possible = max(debits) >= stop_level - E.TOL", "stop_possible = max(debits) > stop_level"),
    ("target level exclusive", MUT, "target_possible = min(debits) <= target_level + E.TOL", "target_possible = min(debits) < target_level"),
    ("exit bar counted as pre-exit", MUT, 'exit_bar = end if resolved and result.reason in ("STOP", "TARGET") else None', "exit_bar = None"),
    ("exit-bar opposite level reversed", MUT, 'exit_opposite = target_possible if result.reason == "STOP" else stop_possible', 'exit_opposite = stop_possible if result.reason == "STOP" else target_possible'),
    ("both-levels flag uses or", MUT, 'c["both_possible_bars"] += stop_possible and target_possible', 'c["both_possible_bars"] += stop_possible or target_possible'),
    ("unresolved trades not screened to the deadline", MUT, "end = result.trigger_minute if resolved else E.DEADLINE", "end = result.trigger_minute if resolved else entry.minute + E.GRID"),
    ("neighbouring VIX used for extremes", MUT, '"vix": str(bar.vix)}', '"vix": "16"}'),
    ("extremes priced past the deadline", MUT, "range(max(minute0 + E.GRID, R.FIRST_MARK), E.DEADLINE + 1, E.GRID)", "range(max(minute0 + E.GRID, R.FIRST_MARK), E.DELAYED_LAST + 1, E.GRID)"),
    ("high priced at the low", MUT, '(("H", bar.high), ("L", bar.low))', '(("H", bar.low), ("L", bar.low))'),
    ("levels from the raw credit instead of the scenario credit", MUT, "credit = result.credit\n    stop_level", "credit = entry.raw_credit\n    stop_level"),
    ("cutoff not enforced", MUT, "if day > R.LAST_ALLOWED_DATE:", "if False:"),
    ("exposed targets counted by the wrong level", MUT, "exposed_targets = [r for r in targets if r[\"stop_possible_bars\"]]", "exposed_targets = [r for r in targets if r[\"target_possible_bars\"]]"),
    ("gap exposure ignored", MUT, "gap_targets = [r for r in targets if r[\"gaps_before_exit\"] > 0]", "gap_targets = []"),
    ("rebuilt RUN-001 not compared", RUN, 'if control["mismatches"]:', "if False:"),
    ("trade set not compared", RUN, "if keys != set(run001):", "if False:"),
    ("pricer check not required", RUN, "reprice = R.require_clean_reprice(R.entry_reprice_check(entries, geometry, market, price))", "reprice = R.entry_reprice_check(entries, geometry, market, price)"),
    ("output directory may pre-exist", RUN, "out.mkdir(parents=True, exist_ok=False)", "out.mkdir(parents=True, exist_ok=True)"),
]


def main():
    killed = 0
    for label, rel, old, new in MUTATIONS:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "strategies" / "iracs"
            for src in ("src/python", "tools", "tests", "config"):
                if (BASE / src).is_dir():
                    shutil.copytree(BASE / src, root / src, ignore=shutil.ignore_patterns("__pycache__"))
            target = root / rel
            text = target.read_bytes().decode("utf-8").replace("\r\n", "\n")
            if text.count(old) != 1:
                print(f"MUTATION NOT APPLICABLE ({text.count(old)} matches): {label}")
                return 2
            target.write_bytes(text.replace(old, new).encode("utf-8"))
            (root / "tests" / "__init__.py").write_text("")
            result = subprocess.run([sys.executable, "-m", "unittest", "-b", "tests.test_ir014a_h5_screening"], cwd=root, capture_output=True, text=True)
            killed += result.returncode != 0
            print(f"{'KILLED' if result.returncode else 'SURVIVED':9} {label}")
    print(f"{killed} of {len(MUTATIONS)} mutations killed")
    return 0 if killed == len(MUTATIONS) else 1


if __name__ == "__main__":
    sys.exit(main())
