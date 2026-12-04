"""Describe signed-trend patterns and pricing-stratified contrasts on full support."""

import argparse
from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from statistics import mean
from uuid import uuid4

from feature_analysis.association import quantiles
from feature_analysis.inputs import segment
from phase1.reporting import write_json
from post_open.source import RUN_ID, read_json
from summarize_morning import csv_rows
from pattern_discovery.comparisons import key_controls, signed_bucket
from pattern_discovery.match_audit import price_context
from pattern_discovery.sources import clock_cells, clock_input, dataset
from pattern_discovery.stats import ANALYSIS_SCOPES, ROBUST, BlockSummary, clock_classes, counts, scope, share


def alignment(value, side):
    if value is None:
        return "missing"
    if value == 0:
        return "flat"
    return "trade_aligned" if ((value > 0) == (side == "PUT")) else "trade_opposed"


def signed_trend(rows, features, forward):
    results = []
    for target in ANALYSIS_SCOPES:
        included = [r for r in rows if scope(r, target)]
        classes = clock_classes(included, "0")
        support = defaultdict(list)
        for r in included:
            f = features[r["feature_id"]]
            key = r["side"], f["pattern"], alignment(f["prior_trend_25m_bp"], r["side"]), alignment(f["return_5m_bp"], r["side"])
            support[key].append(r)
        for (side, pattern, trend, latest), group in sorted(support.items()):
            ids = {r["feature_id"] for r in group}
            measure = counts(group, "0")
            for population in ("all", "stable_robust", "isolated_robust", "unfavorable"):
                keys = [fid for fid in ids if population == "all" or classes[fid, side] == population]
                for h in ("5", "10", "15", "30", "60"):
                    values = [forward[fid][h] for fid in keys if h in forward[fid]]
                    sign = 1 if side == "PUT" else -1
                    results.append({"scope": target, "side": side, "pattern": pattern, "prior_trend_alignment": trend,
                                    "latest_move_alignment": latest, "population": population, "horizon_minutes": h,
                                    "directional_times": len(keys), "daily_coverage": len({key.split("/")[0] for key in keys}),
                                    "observed_horizon": len(values),
                                    "trade_signed_spx_bp": quantiles([sign * v["change_bp"] for v in values]),
                                    "underlying_adverse_bp": quantiles([v[side.lower() + "_adverse_bp"] for v in values]),
                                    **measure})
    return results


def pricing_key(row, delay):
    v = price_context(row, delay)
    if any(v[name] is None for name in ("strike_rounding_excess", "credit_points", "expiry_minutes", "vix")):
        return None
    return (*key_controls(row), signed_bucket(v["strike_rounding_excess"], (2.5,)),
            signed_bucket(v["credit_points"], (.30, .60, 1.0)), int(v["expiry_minutes"] // 15), int(v["vix"] // 5))


def controlled(rows, features, forward, blocks):
    result = []
    for name in ANALYSIS_SCOPES:
        for side in ("PUT", "CALL"):
            subset = [r for r in rows if r["side"] == side and scope(r, name)]
            for delay in ("0", "15"):
                for method in ("time_configuration", "plus_pricing"):
                    groups = defaultdict(lambda: [[], []])
                    eligible = [0, 0]
                    for row in subset:
                        pop = row["clocks"][delay]["class"]
                        if pop not in ROBUST and pop != "unfavorable":
                            continue
                        index = 0 if pop in ROBUST else 1
                        fid = row["feature_id"]
                        f = features[fid]
                        before = f["return_5m_bp"]
                        if before is None:
                            continue
                        eligible[index] += 1
                        key = key_controls(row) if method == "time_configuration" else pricing_key(row, delay)
                        if key is None:
                            continue
                        end = forward[fid].get("30")
                        signed = end["change_bp"] * (1 if side == "PUT" else -1) if end else None
                        groups[key][index].append((before, signed))
                    differences = defaultdict(list)
                    fwd = defaultdict(list)
                    retained = [0, 0]
                    strata = 0
                    for key, (positive, negative) in groups.items():
                        if not positive or not negative:
                            continue
                        strata += 1
                        retained[0] += len(positive)
                        retained[1] += len(negative)
                        differences[key[0]].append(mean(a for a, _ in positive) - mean(b for b, _ in negative))
                        a_after = [v for _, v in positive if v is not None]
                        b_after = [v for _, v in negative if v is not None]
                        if a_after and b_after:
                            fwd[key[0]].append(mean(a_after) - mean(b_after))
                    result.append({"scope": name, "side": side, "delay": delay, "controls": method, "overlap_strata": strata,
                                   "positive_retained": retained[0], "negative_retained": retained[1],
                                   "positive_coverage": share(retained[0], eligible[0]),
                                   "negative_coverage": share(retained[1], eligible[1]),
                                   "five_minute_return_bp": blocks.evaluate(differences),
                                   "trade_signed_forward_30m_bp": blocks.evaluate(fwd)})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clock_run")
    parser.add_argument("pattern_analysis")
    args = parser.parse_args()
    root, source, _, clock_sha = clock_input(args.clock_run)
    if not RUN_ID.fullmatch(args.pattern_analysis):
        raise ValueError("expected a generated analysis ID")
    analysis = root / "pattern-analysis" / args.pattern_analysis
    parent = read_json(analysis / "manifest.json")
    if (parent["status"], parent["analysis_id"], parent["clock_sha256"]) != (
            "completed", args.pattern_analysis, clock_sha):
        raise ValueError("analysis manifest does not match the approved clock run")
    features, feature_sha = dataset(analysis / "entry-pattern-features.jsonl.gz")
    forward, forward_sha = dataset(analysis / "observed-spx-forward-paths.jsonl.gz")
    ctx = {r["feature_id"]: r for r in features}
    outcomes = {r["feature_id"]: r for r in forward}
    rows = list(clock_cells(root, source))
    for row in rows:
        row["segment"] = segment(row["entry_second"])
    if set(ctx) != set(outcomes) or set(ctx) != {r["feature_id"] for r in rows}:
        raise ValueError("entry or outcome coverage changed")
    ident = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    out = analysis / "control-analysis" / ident
    out.mkdir(parents=True)
    csv_rows(out, "trend-aligned-forward-paths.csv", signed_trend(rows, ctx, outcomes))
    csv_rows(out, "full-population-pricing-controls.csv", controlled(rows, ctx, outcomes, BlockSummary(source["days"])))
    this = Path(__file__).resolve()
    deps = [this, *sorted(this.with_name("pattern_discovery").glob("*.py"))]
    write_json(out / "manifest.json", {"status": "completed", "clock_id": args.clock_run, "clock_sha": clock_sha,
               "pattern_analysis": args.pattern_analysis, "control_analysis": ident, "features_sha256": feature_sha,
               "forward_sha256": forward_sha, "source_sha256": {p.name: sha256(
                   p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in deps}})
    print(f"MR004 controls {ident} {out}")


if __name__ == "__main__":
    main()
