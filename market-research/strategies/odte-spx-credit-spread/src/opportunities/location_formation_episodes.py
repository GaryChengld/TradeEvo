"""Exact MR021 Call episodes, causal descriptors, and fixed origin pairs."""
from collections import Counter, defaultdict
from itertools import groupby

from location_admission import causal_support, diagnostic_episodes, location, signal
from phase1.data import BAR

SIDE = "CALL"
ANCHOR = 900
NOON = 43200


def causal_day(day, marks):
    rows = []
    for f in sorted(marks, key=lambda r: r["entry"]):
        if location(f["spot"], f["session_low"], f["session_high"]) != f["location"]:
            raise ValueError("inherited location formula differs")
        rows.append(f | {"qualifies": signal(f["location"], SIDE), "support": causal_support(f),
                         "position_id": None, "eligible": False})
    if len(rows) != 24 or any(b["entry"] - a["entry"] != BAR for a, b in zip(rows, rows[1:])):
        raise ValueError("scheduled exact morning clock differs")
    episodes, members = diagnostic_episodes(day, SIDE, rows)
    by_start = {r["entry"]: r for r in rows}
    result = []
    consecutive, number, last_exit = 0, 0, None
    prior = None
    for r in rows:
        t = r["entry"]
        ep = members.get(t)
        if ep and ep["start"] == t:
            number += 1
        if r["qualifies"] is False and prior is True:
            last_exit = t
        prior = r["qualifies"]
        consecutive = consecutive + 1 if ep else 0
        fresh = ep is not None and ep["origin"] == "fresh"
        original = by_start[ep["start"]] if ep else None
        age = (t-ep["start"])/60 if ep else None
        state = ("left_censored" if not fresh else "fresh_origin" if age == 0 else "established") if ep else None
        result.append({k: r[k] for k in ("day", "entry", "spot", "location", "session_low", "session_high",
                                         "qualifies", "support", "segment", "ranges", "core", "opening",
                                         "vix_level", "or_state", "vwap_distance", "signals")} |
                      {"episode": ep["episode"] if ep else None, "origin": ep["origin"] if ep else None,
                       "observed_start": ep["start"] if ep else None, "latest_qualifying": t if ep else None,
                       "observable_age": age if fresh else None, "observed_elapsed": age,
                       "consecutive": consecutive if ep else None, "state": state,
                       "location_change": r["location"]-original["location"] if fresh else None,
                       "prior_episodes": number-1 if ep else number, "last_supported_exit": last_exit,
                       "since_exit_min": (t-last_exit)/60 if last_exit is not None else None})
    return result, episode_catalog(episodes, by_start)


def episode_catalog(episodes, clocks):
    result = []
    for i, ep in enumerate(episodes):
        t = ep["end"] + BAR
        result.append({n: ep[n] for n in ("episode", "day", "origin", "left_censored",
                                          "start", "end", "true_marks", "termination",
                                          "duration_minutes")} |
                      {"first_supported_exit": t if ep["termination"] == "known_false" else None,
                       "unknown_interruption": t if ep["termination"] == "unknown" else None,
                       "next_reentry": episodes[i+1]["start"] if i+1<len(episodes) else None,
                       "left_clock_boundary": ep["start"] == min(clocks),
                       "right_clock_boundary": ep["termination"] == "window_end"})
    return result


def origin_pair(origin, by_clock):
    t = origin["entry"]
    target = t + ANCHOR
    record = {"day": origin["day"], "episode": origin["episode"], "origin": t, "later": target}
    if target >= NOON:
        return record | {"status": "past_morning"}
    for step in range(t+BAR, target+1, BAR):
        mark = by_clock.get(step)
        if mark is None:
            return record | {"status": "missing_exact_identity"}
        if mark["qualifies"] is None:
            return record | {"status": "location_unknown", "interruption_at": step}
        if mark["qualifies"] is False or mark["episode"] != origin["episode"]:
            return record | {"status": "episode_ended", "interruption_at": step}
    if not origin["support"] or not mark["support"]:
        return record | {"status": "history_or_range_missing"}
    gaps = {h: mark["ranges"][h] - origin["ranges"][h] for h in ("15", "30")}
    return record | {"status": "range_incompatible" if any(abs(v) > 5 for v in gaps.values()) else "paired",
                     "range_gaps": gaps, "same_segment": origin["segment"] == mark["segment"]}


def prepare(features, dates):
    groups = defaultdict(list)
    for f in features:
        groups[f["day"]].append(f)
    if sorted(groups) != dates or len(features) != 3552 or len({r["day"] for r in features if r["opening"]}) != 71:
        raise ValueError("authorized Call decision population differs")
    causal, episodes, pairs = [], [], []
    for day in dates:
        group, cat = causal_day(day, groups[day])
        causal.extend(group)
        episodes.extend(cat)
        index = {r["entry"]: r for r in group}
        pairs.extend(origin_pair(r, index) for r in group if r["state"] == "fresh_origin")
    if (sum(r["qualifies"] is True for r in causal), len(episodes), len(pairs)) != (1318, 249, 188):
        raise ValueError("MR021 Call Location cohort differs")
    return causal, episodes, pairs


def window_members(w, index):
    return [index[w["day"], t] for t in range(w["start"], w["end"]+BAR, BAR)]


def window_relation(w, index):
    marks = window_members(w, index)
    states = [r["qualifies"] for r in marks]
    ids = sorted({r["episode"] for r in marks if r["episode"]})
    run = [flag for flag, _ in groupby(states)]
    status = "E"
    if None not in states and len(ids) <= 1:
        status = {(True,): "A", (True, False): "B", (False, True): "C",
                  (False,): "D"}.get(tuple(run), "E")
    return w | {"relation": status, "episodes": ids, "qualifying_marks": sum(v is True for v in states)}


def episode_formation(episodes, causal, outcomes):
    groups = defaultdict(list)
    for row in causal:
        if row["episode"]:
            groups[row["episode"]].append(row)
    result, transitions = [], Counter()
    for ep in episodes:
        marks = groups[ep["episode"]]
        labels = [outcomes[r["day"], r["entry"]]["label"] for r in marks]
        seq = [x["slr"] if x["complete"] else None for x in labels]
        runs = [len(list(rs)) for slr, rs in groupby(seq) if slr is True]
        positive = [r["entry"] for r, label in zip(marks, seq, strict=True) if label is True]
        for a,b in zip(seq, seq[1:]):
            transitions[f"{a}->{b}"] += 1
        start = ep["start"]
        if seq[0] is True:
            state = "origin_slr" if not ep["left_censored"] else "censored_start_slr"
        elif positive:
            state = "later_after_known_non_slr_origin" if seq[0] is False and not ep["left_censored"] else "later_uncertain_origin"
        else:
            state = "never_observed_slr" if None not in seq else "insufficient_future_support"
        result.append(ep | {"risk_support": sum(x is not None for x in seq), "slr_marks": len(positive),
                            "first_slr": positive[0] if positive else None, "last_slr": positive[-1] if positive else None,
                            "first_slr_minutes_from_observed_start": (positive[0]-start)/60 if positive else None,
                            "first_slr_true_age": (positive[0]-start)/60 if positive and not ep["left_censored"] else None,
                            "slr_runs": len(runs), "longest_slr_run": max(runs, default=0),
                            "intermittent": len(runs) > 1, "formation": state,
                            "early_safe": sum(x["delayed"] is not None for x in labels),
                            "delayed": sum(x["delayed"] is True for x in labels)})
    return result, dict(transitions)
