#!/usr/bin/env python3
"""Compare two TradeEvo backtest run files and fail on any unexpected difference.

Usage: python scripts/compare-diagnostic-runs.py BASELINE.json CANDIDATE.json
Exit code: 0 = PASS, 1 = unexpected difference, 2 = usage or IO error.

Every path in the baseline must exist in the candidate with the same value and
the same Python type (so 1 and 1.0 differ). Candidate-only paths and value
changes are accepted only when they match the explicit allowlists below.
details.trace is aligned by (date, time); every other list is compared by index.
"""
import json
import sys

FACT_NAMES = [
    "vixChange15mPct", "vixChange30mPct", "addChange15m", "addChange30mStrict",
    "spxChange30mPts", "spxChange30mEm", "trendEfficiency30m", "realizedVol30m",
    "realizedVsImplied30m", "openingRangeHigh", "openingRangeLow",
    "openingRangePts", "openingRangeEm",
]
TRADE_FIELDS = [
    "entryEmPts", "horizonExpectedBars", "horizonObservedBars", "horizonComplete",
    "horizonBreached", "horizonMinDistancePts", "horizonMinDistanceEm",
    "horizonMaePts", "horizonMaeEm", "horizonMfePts", "horizonMfeEm",
    "distanceAt30mEm", "distanceAt60mEm", "distanceAt120mEm", "nearShortBarCount",
    "closeDistancePts", "closeDistanceEm", "closeOtm", "entryFacts",
]

# Allowlists are tuples of path elements; ANY stands for one list index or trace key.
# Matching on tuples (not joined strings) means a dict key containing "." cannot
# impersonate a longer path.
ANY = object()
NEW_PATHS = (
    {("details", "trace", ANY, "facts", n) for n in FACT_NAMES}
    | {("details", "trades", ANY, n) for n in TRADE_FIELDS}
    | {("details", "factCoverage"), ("manifest", "assumptions", "pricingHash")}
)
# Allowed value changes (the path must exist on both sides).
METADATA_CHANGES = {
    ("runId",), ("startedAt",), ("finishedAt",), ("strategy", "version"),
    ("manifest", "strategyHash"), ("manifest", "engineCommit"),
}
DECISION_FIELDS = ("decision", "reason", "callScore", "putScore", "side")
MAX_EXAMPLES = 50


class Report:
    def __init__(self):
        self.expected_new = []        # display paths
        self.expected_metadata = []
        self.unexpected = []          # (kind, category, display path, detail)
        self.checks = {}              # precondition name -> bool
        self.ids = ("?", "?")
        self.passed = False
        self.lines = []

    def count(self, category):
        return sum(1 for _, c, _, _ in self.unexpected if c == category)


def pattern_of(path):
    """Path elements: str = dict key, int = list index, tuple = trace key."""
    return tuple(p if isinstance(p, str) else ANY for p in path)


def display_of(path):
    out = ""
    for p in path:
        if isinstance(p, int):
            out += f"[{p}]"
        elif isinstance(p, tuple):
            out += f"[{p[0]} {p[1]}]"
        else:
            out += ("." if out else "") + p
    return out


def category_of(pattern):
    if pattern[:3] == ("details", "trace", ANY) and len(pattern) > 3:
        field = pattern[3]
        if field in DECISION_FIELDS:
            return "decision"
        if field == "facts":
            return "fact"
        if field == "ruleResults":
            return "rule"
    elif pattern[:2] == ("details", "trades"):
        return "trade"
    elif pattern[:1] == ("metrics",):
        return "metric"
    return "unexpected"


def trace_index(trace, side, report):
    index = {}
    for i, step in enumerate(trace):
        key = (step.get("date"), step.get("time"))
        if key in index:
            report.unexpected.append(("duplicate trace key", "unexpected",
                                      f"details.trace[{key[0]} {key[1]}] ({side})", f"index {i}"))
        else:
            index[key] = step
    return index


def walk(base, cand, path, report):
    pattern = pattern_of(path)
    if type(base) is not type(cand):
        report.unexpected.append(("type change", category_of(pattern), display_of(path),
                                  f"{type(base).__name__} -> {type(cand).__name__}"))
    elif isinstance(base, dict):
        for k, v in base.items():
            if k in cand:
                walk(v, cand[k], path + (k,), report)
            else:
                report.unexpected.append(("missing field", category_of(pattern + (k,)),
                                          display_of(path + (k,)), "absent in candidate"))
        for k in cand:
            if k not in base:
                if pattern_of(path + (k,)) in NEW_PATHS:
                    report.expected_new.append(display_of(path + (k,)))
                else:
                    report.unexpected.append(("unexpected new field", "unexpected",
                                              display_of(path + (k,)), "not in allowlist"))
    elif isinstance(base, list):
        if pattern == ("details", "trace"):
            walk_trace(base, cand, path, report)
            return
        if len(base) != len(cand):
            report.unexpected.append(("length change", category_of(pattern), display_of(path),
                                      f"{len(base)} -> {len(cand)}"))
        for i in range(min(len(base), len(cand))):
            walk(base[i], cand[i], path + (i,), report)
    elif base != cand:
        if pattern in METADATA_CHANGES:
            report.expected_metadata.append(display_of(path))
        else:
            report.unexpected.append(("value change", category_of(pattern), display_of(path),
                                      f"{base!r} -> {cand!r}"))


def walk_trace(base, cand, path, report):
    b = trace_index(base, "baseline", report)
    c = trace_index(cand, "candidate", report)
    for key, step in b.items():
        if key in c:
            walk(step, c[key], path + (key,), report)
        else:
            report.unexpected.append(("missing trace step", "unexpected",
                                      display_of(path + (key,)), "absent in candidate"))
    for key in c:
        if key not in b:
            report.unexpected.append(("extra trace step", "unexpected",
                                      display_of(path + (key,)), "absent in baseline"))


MISSING = object()


def dig(d, keys):
    for k in keys:
        d = d.get(k, MISSING) if isinstance(d, dict) else MISSING
    return d


def same(baseline, candidate, *paths):
    """True only if every path is present and non-null in the baseline and equal in the candidate."""
    for keys in paths:
        b = dig(baseline, keys)
        if b is MISSING or b is None or b != dig(candidate, keys):
            return False
    return True


def compare(baseline, candidate):
    report = Report()
    if not isinstance(baseline, dict) or not isinstance(candidate, dict):
        raise TypeError("a run file must contain a JSON object")
    report.ids = (baseline.get("runId", "?"), candidate.get("runId", "?"))
    report.checks = {
        "Dataset Match": same(baseline, candidate, ("manifest", "dataHash"),
                              ("startDate",), ("endDate",)),
        "Pricing Configuration Match": same(baseline, candidate,
                                            ("manifest", "assumptions", "pricing")),
        "Trading Configuration Match": same(baseline, candidate, ("strategy", "settings")),
        # The candidate must come from a clean commit (spec section 8.1).
        "Candidate Clean Commit": dig(candidate, ("manifest", "engineDirty")) is False,
    }
    walk(baseline, candidate, (), report)
    report.passed = all(report.checks.values()) and not report.unexpected
    report.lines = build_lines(report)
    return report


def build_lines(r):
    def pf(ok):
        return "PASS" if ok else "FAIL"
    lines = [f"Baseline Run ID: {r.ids[0]}", f"Candidate Run ID: {r.ids[1]}"]
    lines += [f"{name}: {pf(ok)}" for name, ok in r.checks.items()]
    for label, cat in (("Decision Differences", "decision"), ("Trade Differences", "trade"),
                       ("Original Fact Differences", "fact"), ("Rule Result Differences", "rule"),
                       ("Original Metric Differences", "metric"),
                       ("Unexpected Field Differences", "unexpected")):
        lines.append(f"{label}: {r.count(cat)}")
    lines.append(f"Expected New Fields: {len(r.expected_new)}")
    lines.append(f"Expected Metadata Changes: {len(r.expected_metadata)}")
    lines.append(f"Regression Result: {pf(r.passed)}")
    for kind, _, path, detail in r.unexpected[:MAX_EXAMPLES]:
        lines.append(f"  {kind}: {path} ({detail})")
    if len(r.unexpected) > MAX_EXAMPLES:
        lines.append(f"  ... {len(r.unexpected) - MAX_EXAMPLES} more")
    return lines


def main(argv):
    if len(argv) != 3:
        print("usage: compare-diagnostic-runs.py BASELINE.json CANDIDATE.json", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as f:
            baseline = json.load(f)
        with open(argv[2], encoding="utf-8") as f:
            candidate = json.load(f)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    try:
        report = compare(baseline, candidate)
    except (AttributeError, TypeError, KeyError) as e:
        print(f"error: malformed run file ({e!r})", file=sys.stderr)
        return 2
    print("\n".join(report.lines))
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
