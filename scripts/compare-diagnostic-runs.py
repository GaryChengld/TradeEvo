#!/usr/bin/env python3
"""Compare two TradeEvo backtest run files and fail on any unexpected difference.

Usage: python scripts/compare-diagnostic-runs.py BASELINE.json CANDIDATE.json [--mode default|d015]
--mode d015 (D015 horizon correction): only the per-trade horizon fields and the factCoverage horizon summaries may
change, each run's summaries must match its own trades, and allowed changes are reported as counts only.
--mode real-trades: details.realTrades must be removed, ruleStats must equal the counts from the candidate's
trace, its UNKNOWN warnings must be regenerated from them, and every other warning and field is unchanged.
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

# D015 mode (--mode d015): the corrected horizon window may change these per-trade fields and the factCoverage
# horizon summaries, and nothing else. The fixed-horizon distances and the close fields are not in the list.
MODES = ("default", "d015", "real-trades")
# real-trades mode: the backtest no longer compares real trades. details.realTrades must be gone, ruleStats must equal
# the counts recomputed from the candidate's own trace (the 20 real-trade evaluations disappear), the UNKNOWN warnings
# must be the ones generated from those counts, and every other warning and field is unchanged.
RT_SKIPPED_TOP = ("ruleStats", "warnings")
RESULT_KEYS = {"TRUE": "matched", "FALSE": "notMatched", "UNKNOWN": "unknown"}
D015_TRADE_FIELDS = (
    "horizonExpectedBars", "horizonObservedBars", "horizonComplete", "horizonBreached",
    "horizonMinDistancePts", "horizonMinDistanceEm", "horizonMaePts", "horizonMaeEm",
    "horizonMfePts", "horizonMfeEm", "nearShortBarCount",
)
# Fields that may go between null and a value (a first bar observed where none was, or a breach no longer provable),
# with the type the non-null side must have: bool for horizonBreached, a number (not bool) for the others.
D015_NULLABLE = {("details", "trades", ANY, f): ("bool" if f == "horizonBreached" else "number")
                 for f in D015_TRADE_FIELDS
                 if f not in ("horizonExpectedBars", "horizonObservedBars", "horizonComplete")}
D015_BAR_COUNTS = ("horizonExpectedBars", "horizonObservedBars")
D015_VALUE_PATHS = (
    {("details", "trades", ANY, f) for f in D015_TRADE_FIELDS}
    | {("details", "factCoverage", "trades", "horizonComplete")}
    | {("details", "factCoverage", "trades", "horizonBreached", k) for k in ("true", "false", "unknown")}
)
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
        self.mode = "default"
        self.allowed = {}             # D015 mode: allowed change label -> count (no values kept)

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


def _typed(value, kind):
    if kind == "bool":
        return isinstance(value, bool)
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def allow_d015(report, pattern):
    """Count an allowed D015 change under its field label, without its value."""
    label = pattern[-1] if pattern[:2] == ("details", "trades") else ".".join(p for p in pattern if p is not ANY)
    report.allowed[label] = report.allowed.get(label, 0) + 1


def walk(base, cand, path, report):
    pattern = pattern_of(path)
    d015 = report.mode == "d015"
    if (d015 and type(base) is not type(cand) and pattern in D015_NULLABLE and (base is None or cand is None)
            and _typed(cand if base is None else base, D015_NULLABLE[pattern])):
        allow_d015(report, pattern)
    elif type(base) is not type(cand):
        report.unexpected.append(("type change", category_of(pattern), display_of(path),
                                  f"{type(base).__name__} -> {type(cand).__name__}"))
    elif isinstance(base, dict):
        for k, v in base.items():
            if report.mode == "real-trades" and path == () and k in RT_SKIPPED_TOP:
                continue  # checked by the real-trades checks
            if report.mode == "real-trades" and path == ("details",) and k == "realTrades":
                continue  # required to be absent in the candidate (checked separately)
            if k in cand:
                walk(v, cand[k], path + (k,), report)
            else:
                report.unexpected.append(("missing field", category_of(pattern + (k,)),
                                          display_of(path + (k,)), "absent in candidate"))
        for k in cand:
            if k not in base:
                if not d015 and pattern_of(path + (k,)) in NEW_PATHS:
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
        if d015 and pattern in D015_VALUE_PATHS:
            allow_d015(report, pattern)
        elif pattern in METADATA_CHANGES:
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


def horizon_summary_consistent(run):
    """D015: the run's factCoverage horizon summaries equal the counts recomputed from its own trades."""
    trades = dig(run, ("details", "trades"))
    summary = dig(run, ("details", "factCoverage", "trades"))
    if not isinstance(trades, list) or not isinstance(summary, dict):
        return False
    breached = [t.get("horizonBreached") if isinstance(t, dict) else MISSING for t in trades]
    expected = {"horizonComplete": sum(isinstance(t, dict) and t.get("horizonComplete") is True for t in trades),
                "horizonBreached": {"true": sum(b is True for b in breached), "false": sum(b is False for b in breached),
                                    "unknown": sum(b is None for b in breached)}}
    return (summary.get("horizonComplete") == expected["horizonComplete"]
            and summary.get("horizonBreached") == expected["horizonBreached"])


def bar_counts_step(baseline, candidate):
    """D015: on each trade (paired by position) the expected and observed bar counts stay the same or rise by 1,
    the most one added bar (the first bar after entry) can change them."""
    base, cand = dig(baseline, ("details", "trades")), dig(candidate, ("details", "trades"))
    if not isinstance(base, list) or not isinstance(cand, list) or len(base) != len(cand):
        return False
    for b, c in zip(base, cand):
        for f in D015_BAR_COUNTS:
            x, y = (b.get(f) if isinstance(b, dict) else None), (c.get(f) if isinstance(c, dict) else None)
            if not (_typed(x, "number") and _typed(y, "number") and y - x in (0, 1)):
                return False
    return True


def trace_rule_counts(run):
    """Per-rule counts from the run's own trace ruleResults, in first-seen order; None if a result is not
    TRUE/FALSE/UNKNOWN."""
    out = {}
    trace = dig(run, ("details", "trace"))
    if not isinstance(trace, list):
        return None
    for step in trace:
        if not isinstance(step, dict) or not isinstance(step.get("ruleResults", {}), dict):
            return None
        for name, result in (step.get("ruleResults") or {}).items():
            key = RESULT_KEYS.get(result)
            if key is None:
                return None
            c = out.setdefault(name, {"matched": 0, "notMatched": 0, "unknown": 0})
            c[key] += 1
    return out


def generated_unknown_warnings(stats):
    """StrategyEngine.unknownWarnings, in ruleStats order."""
    return [f"rule '{name}' was UNKNOWN for {c['unknown']} of {c['matched'] + c['notMatched'] + c['unknown']} "
            "evaluations (missing or incompatible facts)" for name, c in stats.items() if c.get("unknown", 0) > 0]


def _is_unknown_warning(w):
    return isinstance(w, str) and w.startswith("rule '") and " was UNKNOWN for " in w


REMOVED_WARNING_SUFFIX = " (real trades not compared)"  # the backtest's old positions warning, removed on purpose


def _other_warnings(warnings, drop_removed):
    return [w for w in warnings if not _is_unknown_warning(w)
            and not (drop_removed and isinstance(w, str) and w.endswith(REMOVED_WARNING_SUFFIX))]


def real_trades_checks(baseline, candidate):
    stats = candidate.get("ruleStats")
    recomputed = trace_rule_counts(candidate)
    warnings_c = candidate.get("warnings") or []
    warnings_b = baseline.get("warnings") or []
    stats_ok = isinstance(stats, dict) and recomputed is not None and stats == recomputed
    return {
        "realTrades Removed": dig(baseline, ("details", "realTrades")) is not MISSING
        and dig(candidate, ("details", "realTrades")) is MISSING,
        "RuleStats Recomputed From Trace": stats_ok,
        "Unknown Warnings Regenerated": isinstance(stats, dict)
        and [w for w in warnings_c if _is_unknown_warning(w)] == generated_unknown_warnings(stats),
        "Other Warnings Unchanged": _other_warnings(warnings_b, True) == _other_warnings(warnings_c, False),
    }


def real_trades_counts(candidate):
    stats = candidate.get("ruleStats")
    recomputed = trace_rule_counts(candidate) or {}
    warnings = [w for w in candidate.get("warnings") or [] if _is_unknown_warning(w)]
    return {"rules": len(recomputed), "unknownWarnings": len(warnings) if isinstance(stats, dict) else 0}


def compare(baseline, candidate, mode="default"):
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}")
    report = Report()
    report.mode = mode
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
    if mode == "d015":
        report.checks["Baseline Horizon Summary Consistent"] = horizon_summary_consistent(baseline)
        report.checks["Candidate Horizon Summary Consistent"] = horizon_summary_consistent(candidate)
        report.checks["Bar Counts Change By 0 Or +1"] = bar_counts_step(baseline, candidate)
    if mode == "real-trades":
        report.checks.update(real_trades_checks(baseline, candidate))
        report.rtCounts = real_trades_counts(candidate)
    walk(baseline, candidate, (), report)
    report.passed = all(report.checks.values()) and not report.unexpected
    report.lines = build_lines(report)
    return report


def build_lines(r):
    def pf(ok):
        return "PASS" if ok else "FAIL"
    lines = [f"Baseline Run ID: {r.ids[0]}", f"Candidate Run ID: {r.ids[1]}"]
    if r.mode != "default":
        lines.append(f"Mode: {r.mode}")
    lines += [f"{name}: {pf(ok)}" for name, ok in r.checks.items()]
    for label, cat in (("Decision Differences", "decision"), ("Trade Differences", "trade"),
                       ("Original Fact Differences", "fact"), ("Rule Result Differences", "rule"),
                       ("Original Metric Differences", "metric"),
                       ("Unexpected Field Differences", "unexpected")):
        lines.append(f"{label}: {r.count(cat)}")
    lines.append(f"Expected New Fields: {len(r.expected_new)}")
    lines.append(f"Expected Metadata Changes: {len(r.expected_metadata)}")
    if r.mode == "d015":
        lines.append(f"D015 Allowed Horizon Changes (counts only): {sum(r.allowed.values())}")
        lines += [f"  {label}: {n}" for label, n in sorted(r.allowed.items())]
    if r.mode == "real-trades":
        lines.append(f"Rules recomputed from trace: {r.rtCounts['rules']}")
        lines.append(f"Unknown warnings regenerated: {r.rtCounts['unknownWarnings']}")
    lines.append(f"Regression Result: {pf(r.passed)}")
    for kind, _, path, detail in r.unexpected[:MAX_EXAMPLES]:
        lines.append(f"  {kind}: {path} ({detail})")
    if len(r.unexpected) > MAX_EXAMPLES:
        lines.append(f"  ... {len(r.unexpected) - MAX_EXAMPLES} more")
    return lines


def main(argv):
    args = list(argv[1:])
    mode = "default"
    if "--mode" in args:
        i = args.index("--mode")
        if i + 1 >= len(args):
            args = []
        else:
            mode = args[i + 1]
            del args[i:i + 2]
    if len(args) != 2 or mode not in MODES:
        print("usage: compare-diagnostic-runs.py BASELINE.json CANDIDATE.json [--mode default|d015|real-trades]",
              file=sys.stderr)
        return 2
    try:
        with open(args[0], encoding="utf-8") as f:
            baseline = json.load(f)
        with open(args[1], encoding="utf-8") as f:
            candidate = json.load(f)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    try:
        report = compare(baseline, candidate, mode)
    except (AttributeError, TypeError, KeyError) as e:
        print(f"error: malformed run file ({e!r})", file=sys.stderr)
        return 2
    print("\n".join(report.lines))
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
