"""Exact archival membership and descriptive MR042 recognition accounting."""

from collections import Counter, defaultdict

from pattern_priority_archive import POPULATIONS
from pattern_priority_causal import Mark
from pattern_priority_report import BAND, count_windows
from phase1.data import BAR


def episode_status(members, left, right, labels, population):
    values = [labels[m][population] for m in members]
    if True in values:
        return "true"
    return "unknown" if left or right or None in values else "false"


def recognition(causal, archive, bounds):
    """Bounds carry inherited flags where available. Never shift or rebuild identities."""
    schedule = {r.mark: r for r in causal.schedule}
    episodes = {m: e for e in causal.episodes for m in e.members}
    anchors = {a.mark for a in causal.anchors}
    runs = {m: run for run in causal.runs for m in run.members}
    windows = sorted((w for w in archive.opportunities if w.members[0].side == "CALL"),
                     key=lambda w: (w.population, w.members[0]))
    if len({(w.population, w.identity) for w in windows}) != len(windows):
        raise ValueError("duplicate historical opportunity identity")
    members = Counter((w.population, m) for w in windows for m in w.members)
    expected = {(p, m) for m in schedule for p in POPULATIONS if archive.labels[m][p] is True}
    if members != Counter(expected):
        raise ValueError("exact opportunity membership differs")
    day_episodes = defaultdict(list)
    for episode in causal.episodes:
        day_episodes[episode.members[0].day].append(episode)
    opportunities, onset_links, proximity = [], [], []
    for w in windows:
        if tuple(sorted(set(w.members))) != w.members:
            raise ValueError("nonchronological opportunity members")
        first, last = w.members[0], w.members[-1]
        if any((m.day, m.side) != (first.day, first.side) for m in w.members):
            raise ValueError("opportunity crosses distinct session or direction")
        identity = (w.population, w.identity)
        left, right = bounds[identity]
        covered = tuple(m for m in w.members if m in episodes)
        missing = tuple(m for m in w.members if schedule[m].stabilized is None)
        initial = covered[0] if covered else None
        known_clock = None
        relation = "unknown" if missing or left else "no_overlap"
        if initial:
            run = runs[initial]
            start = run.members[0]
            if not run.left_censored:
                known_clock = start
            if left or run.left_censored:
                relation = "unknown"
            elif start.at < first.at:
                relation = "before" if initial == first else "recognized_before_first_overlap_later"
            elif start == first:
                relation = "at"
            else:
                relation = "during"
        row = {"window": w, "covered": covered, "unknown": missing, "onset": first in covered,
               "first_overlap": initial, "timing": relation,
               "left_censored": left, "right_censored": right, "recognition": known_clock,
               "recognition_to_start_seconds": known_clock.at-first.at if known_clock else None,
               "first_overlap_seconds": initial.at-first.at if initial else None,
               "remaining_members": sum(m.at >= initial.at for m in w.members) if initial else None,
               "run_origin": runs[initial].members[0] if initial else None,
               "run_left_censored": runs[initial].left_censored if initial else None,
               "episode_origin": episodes[initial].members[0] if initial else None,
               "episode_left_censored": episodes[initial].left_censored if initial else None,
               "episode_right_censored": episodes[initial].right_censored if initial else None}
        opportunities.append(row)

        # One exact link per anchored MR041 run and window. Earliest overlap wins.
        linked = set()
        for m in covered:
            run = runs[m]
            onset = run.members[0]
            if onset not in anchors or onset in linked:
                continue
            linked.add(onset)
            actual = onset == m
            relation = ("anchor_overlap_unknown_start" if left else
                        "coincident_onset" if onset == first else "already_open") if actual else "later_same_run"
            onset_links.append({"anchor": onset, "window": w, "relation": relation, "overlap": m,
                                "onset_member": actual, "seconds_after_anchor": m.at-onset.at,
                                "run_origin": onset, "onset_mr040_origin": episodes[onset].members[0],
                                "overlap_mr040_origin": episodes[m].members[0],
                                "polarity_transition_before_overlap": any(
                                    t.previous in run.members and t.current.at <= m.at
                                    for t in causal.transitions),
                                "overlap_polarity_changed": schedule[onset].polarity != schedule[m].polarity,
                                "remaining_members": sum(mark.at >= m.at for mark in w.members)})

        # Same-day proximity carries no exact opportunity credit.
        for ep in day_episodes[first.day]:
            clock = ep.members[0]
            if ep.left_censored or any(m in w.members for m in ep.members):
                continue
            before = not left and first.at-BAND <= clock.at < first.at
            after = not right and last.at < clock.at <= last.at+BAND
            if before or after:
                proximity.append({"window": w, "recognition": clock, "timing": "before" if before else "after",
                                  "recognition_to_start_seconds": clock.at-first.at,
                                  "seconds_after_expiration": clock.at-last.at if after else None, "coverage_credit": 0})
    summaries = {}
    for p in POPULATIONS:
        rows = [r for r in opportunities if r["window"].population == p]
        fresh_rows = []
        for r in rows:
            eligible = tuple(m for m in r["covered"] if m in anchors)
            first = r["window"].members[0]
            fresh_rows.append(r | {"covered": eligible, "onset": first in eligible})
        episode_rows = [{"origin": e.members[0], "members": e.members,
                         "state": episode_status(e.members, e.left_censored, e.right_censored,
                                                 archive.labels, p)} for e in causal.episodes]
        run_rows = [{"origin": run.members[0], "members": run.members, "fresh": not run.left_censored,
                     "state": episode_status(run.members, run.left_censored, run.end_reason != "observed_false",
                                             archive.labels, p)} for run in causal.runs]
        all_true = count_windows(rows)
        fresh = count_windows(fresh_rows)
        del fresh["recognition"]  # Full-episode timing is not fresh-anchor membership timing.
        summaries[p] = {"all_true": all_true, "fresh_anchor": fresh,
                        "episodes": episode_rows, "uninterrupted_runs": run_rows,
                        "episode_counts": dict(Counter(r["state"] for r in episode_rows)),
                        "run_counts": dict(Counter(r["state"] for r in run_rows)),
                        "onset_relations": dict(Counter(r["relation"] for r in onset_links
                                                       if r["window"].population == p))}
    linked = {(r["anchor"], r["window"].population) for r in onset_links}
    for p in POPULATIONS:
        unresolved = []
        for a in sorted(anchors):
            if (a, p) in linked:
                continue
            run = runs[a]
            state = episode_status(run.members, run.left_censored, run.end_reason != "observed_false",
                                   archive.labels, p)
            unresolved.append({"anchor": a, "population": p,
                               "relation": "unknown" if state == "unknown" else "no_overlap"})
        summaries[p]["anchors_without_exact_overlap"] = unresolved
    return {"windows": opportunities, "onset_links": onset_links, "proximity_only": proximity,
            "coverage": summaries}


def opportunity_bounds(archive, original_slr):
    """Read market censoring flags and retain unidentifiable economic boundaries."""
    by_identity = {(r["day"], r["side"], r["start"], r["end"]): r for r in original_slr}
    if len(by_identity) != len(original_slr):
        raise ValueError("duplicate original SLR window identity")
    result = {}
    for w in archive.opportunities:
        first, last = w.members[0], w.members[-1]
        if first.side != "CALL":
            continue
        if w.population in ("slr", "stable_slr"):
            row = by_identity[w.identity]
            left, right = row["left_censored"], row["right_censored"]
        else:
            left, right = (archive.labels.get(Mark(m.day, m.at+step, m.side), {}).get(w.population) is not False
                           for m, step in ((first, -BAR), (last, BAR)))
        result[w.population, w.identity] = (left, right)
    return result
