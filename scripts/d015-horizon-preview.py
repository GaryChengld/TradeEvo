"""D015 outcome-free preview of the corrected horizon window (read only).

Compares the official run (baseline) with the run made by the corrected engine (candidate) on counts only: trades
whose first bar after entry (the label at the first 5-minute grid point at or after entry) is present and valid,
trades with a complete horizon before and after, trades whose expected bars rose by 1, and changes of completeness.
From each trade it reads only date, entryTime, side, horizonExpectedBars, horizonObservedBars and horizonComplete;
never a breach, distance, MAE/MFE, near-strike count, exit or P&L.

--parity runs the D010 port's parity checks on the candidate and prints only each problem's trade or row key and
field name, never the values. No raw file after d10.LAST_DATA_DATE is read.
"""

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


d10 = _load("d010_realized_volatility", "d010-realized-volatility.py")
d12 = d10.d12

KEY_FIELDS = ("date", "entryTime", "side")
_PARITY = re.compile(r"^(.*?: \S+) run ")


def _key(t):
    return tuple(t[k] for k in KEY_FIELDS)


def first_bar_valid(candles, entry_time):
    """True when the bar labelled at the first grid point at or after entry exists and is a valid bar."""
    first = d10.first_label(entry_time)
    return any(d10._minute(c[0]) == first and d10.valid_bar(c) for c in candles)


def preview(baseline, candidate, raw_dir):
    """Counts only. ValueError when the two runs do not hold the same trades in the same order."""
    base, cand = baseline["details"]["trades"], candidate["details"]["trades"]
    if [_key(t) for t in base] != [_key(t) for t in cand]:
        raise ValueError("the runs do not hold the same trades (date, entryTime, side) in the same order")
    counts = {"trades": len(base), "firstBarValid": 0, "firstBarUnreadable": 0, "completeBaseline": 0,
              "completeCandidate": 0, "expectedPlusOne": 0, "becameComplete": 0, "becameIncomplete": 0}
    cache = {}
    for b, c in zip(base, cand):
        candles = d10._day_candles(cache, raw_dir, b["date"])
        if isinstance(candles, Exception):
            counts["firstBarUnreadable"] += 1
        elif first_bar_valid(candles, b["entryTime"]):
            counts["firstBarValid"] += 1
        before, after = b["horizonComplete"] is True, c["horizonComplete"] is True
        counts["completeBaseline"] += before
        counts["completeCandidate"] += after
        counts["becameComplete"] += after and not before
        counts["becameIncomplete"] += before and not after
        counts["expectedPlusOne"] += c["horizonExpectedBars"] == b["horizonExpectedBars"] + 1
    return counts


def render_preview(c):
    return "\n".join([
        "# D015 horizon preview (counts only)", "",
        f"Trades: {c['trades']}",
        f"First bar after entry present and valid: {c['firstBarValid']} (raw candles unreadable: "
        f"{c['firstBarUnreadable']})",
        f"Complete horizon: baseline {c['completeBaseline']}, candidate {c['completeCandidate']}",
        f"Expected bars rose by 1: {c['expectedPlusOne']}",
        f"Became complete: {c['becameComplete']}; became incomplete: {c['becameIncomplete']}",
    ])


def redact(problem):
    """A parity message without its values: the trade or row key and the field name only."""
    match = _PARITY.match(problem)
    return match.group(1) if match else problem


def parity(candidate, raw_dir):
    return [redact(p) for p in d10.parity_problems(candidate, raw_dir) + d10.rv_parity_problems(candidate, raw_dir)]


def main(argv):
    parser = argparse.ArgumentParser(prog="d015-horizon-preview.py", description=__doc__.split("\n")[0])
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--raw-dir", required=True)
    parser.add_argument("--parity", action="store_true",
                        help="run the D010 port's parity checks on the candidate (keys and fields only)")
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 2
    try:
        if not Path(args.raw_dir).is_dir():
            raise ValueError(f"--raw-dir is not a directory: {args.raw_dir}")
        with open(args.baseline, encoding="utf-8") as f:
            baseline = json.load(f)
        with open(args.candidate, encoding="utf-8") as f:
            candidate = json.load(f)
        lines = [render_preview(preview(baseline, candidate, args.raw_dir))]
        problems = parity(candidate, args.raw_dir) if args.parity else []
        if args.parity:
            lines += ["", f"Parity problems: {len(problems)}"] + [f"- {p}" for p in problems]
    except (OSError, ValueError, KeyError, TypeError, d10.ReadGuardError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print("\n".join(lines))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
