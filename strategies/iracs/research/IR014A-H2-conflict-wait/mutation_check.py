"""Mutation check for the H2 study: each mutation of src/python/iracs/conflict_wait.py or tools/ir014a_h2_conflict_wait.py must make
at least one test in tests/test_ir014a_h2_conflict_wait.py fail. Works on a temporary copy; the real files are never modified."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]            # strategies/iracs
MUT = "src/python/iracs/conflict_wait.py"
RUN = "tools/ir014a_h2_conflict_wait.py"
MUTATIONS = [
    ("conflict needs only one admissible side", MUT, "if set(sides) == set(SIDES) and all(sides.values()):", "if any(sides.values()):"),
    ("unsupported dates are selected", MUT, 'if not record["supported"]:\n        return None\n    by_clock', 'by_clock'),
    ("entry-after-conflict check removed", MUT, 'if record["action"] == "ENTER" and R.minute_of(record["clock"]) <= R.minute_of(clock):', 'if False:'),
    ("conflict-wait consistency check removed", MUT, 'if record["conflict_waits"] < 1:', 'if False:'),
    ("direction effect not halved", MUT, "direction = net(r[\"C1\"]) - net(same), (net(same) - net(other)) / 2" if False else "(net(same) - net(other)) / 2", "(net(same) - net(other))"),
    ("missed opportunity sign flipped", MUT, 'parts["missed"] += -m', 'parts["missed"] += m'),
    ("timing measured against the other side", MUT, "timing, direction = net(r[\"C1\"]) - net(same)", "timing, direction = net(r[\"C1\"]) - net(other)"),
    ("paired low bound pairs adverse with adverse", MUT, "low = [a.net_low - b.net_high for a, b in zip(a_results, b_results)]", "low = [a.net_low - b.net_low for a, b in zip(a_results, b_results)]"),
    ("hindsight best is the worse side", MUT, "best = [max(net(r[\"I_PCS\"]), net(r[\"I_CCS\"])) for r in rows]", "best = [min(net(r[\"I_PCS\"]), net(r[\"I_CCS\"])) for r in rows]"),
    ("hindsight loses its non-executable label", MUT, '"NON_EXECUTABLE_HINDSIGHT_DIAGNOSTIC": True', '"NON_EXECUTABLE_HINDSIGHT_DIAGNOSTIC": False'),
    ("sign test one-sided", MUT, "2 * sum(math.comb(n, i)", "sum(math.comb(n, i)"),
    ("unresolved trades counted as resolved", MUT, 'return r.status in ("RESOLVED", "NO_TRADE")', 'return True'),
    ("bounds over all dates use the wrong arm bound", MUT, '(o["results"]["I_PCS"].net_high + o["results"]["I_CCS"].net_high) / 2 for o in obs]', '(o["results"]["I_PCS"].net_low + o["results"]["I_CCS"].net_low) / 2 for o in obs]'),
    ("unique clocks counted per policy", MUT, "seen.setdefault((o[\"day\"], o[\"clock\"]), o)", "seen.setdefault((o[\"policy\"], o[\"day\"], o[\"clock\"]), o)"),
    ("C1 no longer compared with RUN-001", RUN, "if control[\"mismatches\"]:", "if False:"),
    ("pricer check not required", RUN, "reprice = R.require_clean_reprice(R.entry_reprice_check(entries, geometry, market, price))", "reprice = R.entry_reprice_check(entries, geometry, market, price)"),
    ("RUN-001 artifact hashes not checked", RUN, 'raise SystemExit(f"RUN-001 artifact {name} differs from its manifest hash")', "pass"),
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
            text = target.read_text(encoding="utf-8")
            if text.count(old) != 1:
                print(f"MUTATION NOT APPLICABLE ({text.count(old)} matches): {label}")
                return 2
            target.write_text(text.replace(old, new), encoding="utf-8")
            (root / "tests" / "__init__.py").write_text("")
            result = subprocess.run([sys.executable, "-m", "unittest", "-b", "tests.test_ir014a_h2_conflict_wait"], cwd=root, capture_output=True, text=True)
            killed += result.returncode != 0
            print(f"{'KILLED' if result.returncode else 'SURVIVED':9} {label}")
    print(f"{killed} of {len(MUTATIONS)} mutations killed")
    return 0 if killed == len(MUTATIONS) else 1


if __name__ == "__main__":
    sys.exit(main())
