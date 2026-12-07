"""Manual mutations of the E023 coverage harness: each must make the synthetic tests fail. Works on copies only.

Usage: python -B mutate.py <clone> <new work directory> <create-only result json>
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASH = "C:/Development/Git/usr/bin/bash.exe"
MUTATIONS = [
    ("H01", "steps.add(new Step(d, !entered, !entered && open, chosen));", "steps.add(new Step(d, true, !entered && open, chosen));",
     "every step reported reachable"),
    ("H02", "steps.add(new Step(d, !entered, !entered && open, chosen));", "steps.add(new Step(d, !entered, open, chosen));",
     "daily cap dropped"),
    ("H03", "t = t.plusMinutes(s.stepMinutes())", "t = t.plusMinutes(2L * s.stepMinutes())", "steps skipped"),
    ("H04", "return scenario == null ? modelPrice - s.slippage()", "return scenario == null ? modelPrice",
     "slippage dropped from the base fill"),
    ("H05", "return fill > 0;", "return fill >= -1;", "non-positive fill accepted"),
    ("H06", "return vix < 15 ? \"LOW\"", "return vix <= 15 ? \"LOW\"", "VIX group boundary"),
    ("H07", "|LongDelta)\");", ")\");", "market facts keep a candidate-dependent key"),
    ("H08", "if (!REASONS.get(status).contains(reason)) {", "if (false) {", "reason/status check removed"),
    ("H09", "if (feasible != f.containsKey(side + \"LongDelta\")) {", "if (false) {", "long delta check removed"),
    ("H10", "if (s.maxEntriesPerDay() != 1 || s.entryConfirmationSteps() > 1) {", "if (false) {", "guard removed"),
]


def main():
    clone, work, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    work.mkdir()
    source = (HERE / "E023Coverage.java").read_text(encoding="utf-8")
    results = []
    for mid, old, new, desc in MUTATIONS:
        if source.count(old) != 1:
            sys.exit(f"{mid} not applicable ({source.count(old)})")
        copy = work / mid
        copy.mkdir()
        shutil.copy(HERE / "E023CoverageTest.java", copy)
        shutil.copy(HERE / "build.sh", copy)
        (copy / "E023Coverage.java").write_bytes(source.replace(old, new).encode("utf-8"))
        p = subprocess.run([BASH, (copy / "build.sh").as_posix(), clone, (copy / "w").as_posix()], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        text = p.stdout + p.stderr
        outcome = "INVALID" if "error:" in text else ("KILLED" if p.returncode != 0 and "checks " in text or "Exception" in text
                                                       else "SURVIVED")
        results.append({"id": mid, "description": desc, "outcome": outcome})
        print(mid, outcome, desc, flush=True)
    doc = {"harnessSha256": hashlib.sha256((HERE / "E023Coverage.java").read_bytes()).hexdigest(), "mutations": results}
    with open(out, "xb") as f:
        f.write((json.dumps(doc, indent=1) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
