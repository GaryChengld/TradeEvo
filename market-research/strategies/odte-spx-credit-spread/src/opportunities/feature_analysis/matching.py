"""Fixed-metadata matching with one use of each directional timestamp."""

from collections import Counter, defaultdict
from math import isfinite

ROBUST = {"stable_robust", "isolated_robust"}
ORDER = ("stable_robust", "isolated_robust", "baseline_only", "unfavorable", "unassessable")
DISTANCE_FIELDS = ("close_minus_vwap_bp", "return_5m_bp", "range_15m_bp")
TOLERANCE_SECONDS = 10 * 60


def timestamp_key(row):
    return row["feature_id"], row["side"]


def dedup(candidates):
    slots = defaultdict(list)
    for row in candidates:
        slots[timestamp_key(row)].append(row)
    return [
        {"feature_id": feature_id, "side": side, "date": rows[0]["date"], "segment": rows[0]["segment"],
         "entry_second": rows[0]["entry_second"], "scope": rows[0]["scope"],
         "population": next(p for p in ORDER if any(r["population"] == p for r in rows)),
         "cell_counts": dict(Counter(r["population"] for r in rows))}
        for (feature_id, side), rows in sorted(slots.items())
    ]


def complete_number(value):
    return value is not None and isfinite(value)


def context_distance(a, b):
    pairs = [(a[key], b[key]) for key in DISTANCE_FIELDS if complete_number(a[key]) and complete_number(b[key])]
    # All distances share bp units. Missing fields remain missing, with no implied zero.
    return (len(DISTANCE_FIELDS) - len(pairs), sum(abs(x - y) for x, y in pairs) / len(pairs) if pairs else 0)


def match_paths(candidates, snapshot_by_id, slots, *, strict_negative=False):
    slot_classes = {timestamp_key(row): row["population"] for row in slots}
    blocks = defaultdict(list)
    for row in candidates:
        blocks[row["date"], row["side"], row["segment"]].append(row)
    pairs = []
    coverage = Counter()
    for _, block in sorted(blocks.items()):
        positives = defaultdict(list)
        negatives = defaultdict(list)
        for row in block:
            if row["population"] in ROBUST:
                positives[row["entry_second"]].append(row)
            elif row["population"] == "unfavorable" and (
                not strict_negative or slot_classes[timestamp_key(row)] == "unfavorable"
            ):
                negatives[row["spread"], row["policy"]].append(row)

        used = set()
        for entry, rows in sorted(positives.items()):
            coverage["positive_directional_slots"] += 1
            options = []
            for pos in rows:
                pf = snapshot_by_id[pos["feature_id"]]["snapshots"]["0"]
                for neg in negatives[pos["spread"], pos["policy"]]:
                    nt = neg["entry_second"]
                    time_gap = abs(entry - nt)
                    if nt in used or nt == entry or time_gap > TOLERANCE_SECONDS:
                        continue
                    nf = snapshot_by_id[neg["feature_id"]]["snapshots"]["0"]
                    options.append(((time_gap, *context_distance(pf, nf), nt,
                                     pos["candidate_id"], neg["candidate_id"]), pos, neg))
            if options:
                score, pos, neg = min(options, key=lambda item: item[0])
                used.add(neg["entry_second"])
                coverage["pairs"] += 1
                pairs.append({
                    "date": pos["date"], "side": pos["side"], "segment": pos["segment"], "scope": pos["scope"],
                    "positive_id": pos["candidate_id"], "negative_id": neg["candidate_id"],
                    "positive_feature_id": pos["feature_id"], "negative_feature_id": neg["feature_id"],
                    "positive_population": pos["population"], "negative_slot_population": slot_classes[timestamp_key(neg)],
                    "seconds_gap": score[0], "missing_market_distance_components": score[1],
                    "market_distance_bp": score[2], "spread": pos["spread"], "policy": pos["policy"],
                    "strict_negative": strict_negative,
                })
            else:
                coverage["unmatched_directional_slots"] += 1
    return pairs, dict(coverage)
