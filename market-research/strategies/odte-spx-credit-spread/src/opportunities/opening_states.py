"""Observable MR014 state histories and separately joined forward paths."""

from collections import Counter

from feature_analysis.features import bp, features_at, region as range_values
from opening_range import distances, outcome, region
from opening_range_stats import distribution
from pattern_discovery.market import entry_features
from phase1.data import BAR, clock
from underlying_risk.market import END, HORIZON_KEYS, START

FOCUS = ("inside", "U", "L")
AGE_BINS = ("initial", "5–10m", "15–25m", "30m+", "unknown")
PARTIAL_MARKS = tuple(range(clock("09:40"), START + BAR, BAR))


def partial_range(grid):
    missing = [t for t in PARTIAL_MARKS if not grid.get(t, {}).get("candle")]
    if missing:
        return None, missing
    observed = [grid[t] for t in PARTIAL_MARKS]
    opening = range_values(observed)
    return opening | {"midpoint": (opening["high"] + opening["low"]) / 2,
                      "available_at": max(row["at"] for row in observed)}, missing


def age_bin(steps):
    return ("unknown" if steps is None else "initial" if steps == 0 else "5–10m" if steps <= 2 else
            "15–25m" if steps <= 5 else "30m+")


def boundary(state):
    return {"U": "high", "L": "low"}[state]


def outward_distance(spot, opening, state):
    sign = 1 if state == "U" else -1
    return sign * bp(spot, opening[boundary(state)])


def state_history(rows, opening, *, partial=False):
    """Emit one causal record per input slot and keep completed episodes in a separate tape."""
    previous = None
    last_observed = None
    current = None
    count, segment_count = 0, 0
    finished_duration = None
    seen = Counter()
    features, episodes = [], []
    for row in rows:
        at, t = row["entry"], row["nominal"]
        spot = row["market"]["spx"]
        visible = opening if opening is not None and opening["available_at"] <= at else None
        state = region(spot, visible) if visible and spot is not None else None
        if previous and t - previous["nominal"] != BAR:
            if current:
                current.update(end_at=at, termination="missing")
            previous = current = None
            finished_duration, segment_count = None, 0
        prior_state = previous["state"] if previous else None
        change = prior_state is not None and state is not None and state != prior_state
        gap_jump = (previous is None and last_observed is not None and state is not None
                    and state != last_observed) or False
        old_age = None
        if state is None:
            if current:
                current.update(end_at=at, termination="missing")
            previous = current = None
            finished_duration, segment_count = None, 0
        elif current is None or change:
            if change:
                count += 1
                segment_count += 1
                if current["known_origin"]:
                    finished_duration = at - current["start"]
                    old_age = age_bin((t - current["nominal"]) // BAR - 1)
                else:
                    finished_duration = None
                current.update(end_at=at, termination=state, completed_age_seconds=finished_duration)
            known = bool(change or (t == START and state == "inside" and visible["available_at"] == at))
            seen[state] += 1
            current = {"day": row["day"], "state": state, "start": at, "nominal": t, "known_origin": known,
                       "episode": seen[state], "end_at": END, "termination": "noon", "completed_age_seconds": None}
            episodes.append(current)
        step = (t - current["nominal"]) // BAR if current else None
        known_age = step if current and current["known_origin"] else None
        same_outside = state in ("U", "L") and state == prior_state
        move = (outward_distance(spot, visible, state) - outward_distance(previous["spot"], visible, state)
                if same_outside else None)
        retests = {s: row["events"].get(s, {}) for s in ("U", "L")} if row["opening_complete"] and not partial else {}
        features.append({"day": row["day"], "entry": at, "nominal": t, "spot": spot, "opening": visible,
                         "state": state, "previous_state": prior_state, "last_known_before_gap": last_observed if gap_jump else None,
                         "gap_jump": gap_jump, "transition": f"{prior_state}_to_{state}" if change else None,
                         "entry_at": current["start"] if current else None,
                         "observed_age_seconds": at - current["start"] if current else None,
                         "age_seconds": at - current["start"] if known_age is not None else None,
                         "consecutive": step + 1 if step is not None else 0, "age_bin": age_bin(known_age),
                         "prior_age_bin": old_age, "prior_finished_duration": finished_duration,
                         "known_transitions": count, "transitions_since_gap": segment_count,
                         "episode": current["episode"] if current else None,
                         "known_origin": bool(current and current["known_origin"]),
                         "distances": distances(spot, visible) if state else None,
                         "outward_change_bp": move,
                         "movement": None if move is None else "farther" if move > 1 else "toward" if move < -1 else "stable",
                         "segment": row["segment"], "core": row["core"], "market": row["market"],
                         "indicators": row["indicators"], "gamma": row["gamma"], "events": retests})
        if state:
            previous = {"state": state, "spot": spot, "nominal": t}
            last_observed = state
    return features, episodes


def pattern_states(grid, rows):
    return {r["entry"]: entry_features(grid, t, features_at(grid, t, r["entry"]))["pattern"]
            for r in rows for t in [r["nominal"]]}


def forward_record(row, paths, grid, *, partial=False):
    t, current = row["nominal"], row["state"]
    if not current:
        return {}
    terminal_nominals = {bar["at"]: nominal for nominal, bar in grid.items()}
    forward = {}
    for horizon in HORIZON_KEYS:
        if horizon not in paths:
            continue
        path = paths[horizon]
        terminal = terminal_nominals[path["end_at"]]
        future = [grid.get(k, {}).get("candle") for k in range(t + BAR, terminal + BAR, BAR)]
        if not future or any(c is None for c in future):
            raise ValueError("frozen MR013 path contains an intervening gap")
        if partial:
            market = outcome(path, grid, t, horizon, row["opening"])
        else:
            market = path
        zones = [region(r["spx"], row["opening"]) for r in future]
        chain = [current, *zones]
        moves = [f"{a}_to_{b}" for a, b in zip(chain, chain[1:]) if a != b]
        forward[horizon] = market | {"end_state": zones[-1], "persists": not moves, "changed_final": zones[-1] != current,
                                     "first_change": moves[0] if moves else None, "transition_count": len(moves)}
    return forward


def measures(path, side):
    put = side == "PUT"
    adverse, favorable = ("down", "up") if put else ("up", "down")
    edge = path["by_side"]["L" if put else "U"]
    return {"adverse_bp": path[f"{adverse}_bp"], "favorable_bp": path[f"{favorable}_bp"],
            "signed_return_bp": path["close_return_bp"] * (1 if put else -1),
            "adverse_points": path[f"{adverse}_points"], "favorable_points": path[f"{favorable}_points"],
            "range_bp": path["range_bp"], "range_points": path["range_points"], "duration": path["duration"],
            "penetration_points": edge["penetration_points"], "boundary_penetration": edge["penetration_points"] > 0,
            "inside_close": path["inside_close"], "opposite_close": edge["opposite_close"],
            "or_high_penetration": path["by_side"]["U"]["penetration_points"] > 0,
            "or_low_penetration": path["by_side"]["L"]["penetration_points"] > 0,
            "state_changed_final": path["changed_final"], "same_state_all_marks": path["persists"],
            **{f"adverse_gt_{k}": path[f"{adverse}_points"] > k for k in (5, 10, 15, 20, 30)}}


def market_distribution(rows, lookup, horizons=HORIZON_KEYS):
    for h in horizons:
        assessed = [r for r in rows if h in lookup[r["day"], r["entry"]]]
        for side in ("CALL", "PUT"):
            values = [measures(lookup[r["day"], r["entry"]][h], side) for r in assessed]
            yield {"horizon": h, "side": side, "slots": len(rows), "assessed": len(values),
                   "dates": len({r["day"] for r in assessed}), "distribution": distribution(values),
                   "end_states": dict(Counter(lookup[r["day"], r["entry"]][h]["end_state"] for r in assessed)),
                   "first_changes": dict(Counter(lookup[r["day"], r["entry"]][h]["first_change"] or "none"
                                                for r in assessed))}
