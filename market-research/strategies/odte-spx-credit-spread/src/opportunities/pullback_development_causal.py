"""MR043 completed-bar Pullback lifecycle. No market or outcome files are opened."""

from collections import Counter
from dataclasses import asdict, dataclass
from hashlib import sha256

from opening_range import valid_candle
from pattern_priority_archive import unique
from pattern_priority_causal import CLOCKS, DELAY, Mark, episodes, price_tags
from pattern_priority_report import canonical_bytes
from phase1.data import BAR, clock

SPEC_SHA256 = "86681c050a2c83105323e43caedcc917c23a8b82768bf8e54a399027abf358a0"
MR040_FREEZE_SHA256 = "49ae8bb27279814b0f33c5d6c8ffb4ee98c612a8fb9ce57ec06d868d5542c312"
MIN_MARKS, MIN_DATES = 30, 20
NOON = clock("12:00")
REPRESENTATIVE_RULE = "minimum (setup available-at, stable original episode identity) per confirmation mark"


@dataclass(frozen=True)
class Event:
    state: str
    clock: int
    nominal: int | None = None
    available_at: int | None = None
    close: float | None = None
    reason: str | None = None


@dataclass(frozen=True)
class Setup:
    episode: object
    polarity: int
    origin_type: str
    rejection_level: float | None
    invalidation_level: float | None
    events: tuple
    level_clocks: tuple = ()

    @property
    def origin(self):
        return self.episode.members[0]

    @property
    def terminal(self):
        return self.events[-1]

    @property
    def confirmation(self):
        if self.terminal.state == "confirmed":
            return Mark(self.origin.day, self.terminal.clock, self.origin.side)

    @property
    def identity(self):
        return self.episode.family, self.origin


@dataclass(frozen=True)
class Causal:
    dates: tuple
    setups: tuple
    representatives: tuple
    supported_marks: tuple
    tag_counts: tuple
    confirmation_inventory: tuple

    def freeze(self):
        payload = {"specification_sha256": SPEC_SHA256, "representative_rule": REPRESENTATIVE_RULE,
                   "causal": asdict(self)}
        return sha256(canonical_bytes(payload)).hexdigest()


def visible_bar(grid, t, decision):
    row = grid.get(t)
    if row is None:
        return None, "slot_absent"
    at = row.get("at")
    if type(at) is not int or at < t:
        return None, "invalid_availability"
    if at > decision:
        return None, "not_available"
    if not row.get("candle"):
        return None, "missing_candle"
    try:
        valid_candle(row, t)
    except (KeyError, TypeError, ValueError):
        return None, "invalid_candle"
    return row, None


def follow(episode, tag, previous_tag, grid, cutoff):
    origin = episode.members[0]
    t = origin.at-DELAY
    if (tag.value is not True or tag.prior not in (-1, 1)
            or tag.polarity != -tag.prior or tag.event_at != origin.at):
        raise ValueError("frozen Pullback tag identity differs")
    if episode.left_censored:
        return Setup(episode, tag.prior, "left_censored", None, None,
                     (Event("censored", origin.at, t, reason="left_censored_origin"),))
    kind = "polarity_split" if previous_tag.value is True else "known_origin"
    if origin.at >= cutoff:
        raise ValueError("frozen setup lies outside the eligible session")
    prefix = {}
    for nominal in range(t-6*BAR, t+BAR, BAR):
        row, reason = visible_bar(grid, nominal, origin.at)
        if row is None:
            return Setup(episode, tag.prior, kind, None, None, (Event(
                "censored", origin.at, nominal, reason="setup_history_"+reason),))
        # The inherited tag computes multiple fields. Supply no VWAP input.
        prefix[nominal] = row | {"candle": row["candle"] | {"vwap": None}}
    current = prefix[t]
    if current["at"] != origin.at:
        return Setup(episode, tag.prior, kind, None, None, (Event(
            "censored", origin.at, t, current["at"], reason="setup_availability_mismatch"),))
    if price_tags(prefix, t, origin.at)["pullback"] != tag:
        raise ValueError("supported SPX input disagrees with frozen MR040 Pullback tag")
    bar = current["candle"]
    rejection = bar["low" if tag.prior < 0 else "high"]
    invalidation = prefix[t-6*BAR]["candle"]["spx"]
    levels = (t, current["at"], t-6*BAR, prefix[t-6*BAR]["at"])
    sign = tag.prior
    trace = [Event("setup", origin.at, t, current["at"], bar["spx"])]
    if sign*(bar["spx"]-invalidation) <= 0:
        trace.append(Event("invalidated", origin.at, t, current["at"], bar["spx"], "full_retracement"))
    else:
        for nominal in range(t+BAR, cutoff-DELAY, BAR):
            decision = nominal+DELAY
            row, reason = visible_bar(grid, nominal, decision)
            if row is None:
                trace.append(Event("censored", decision, nominal, reason=reason))
                break
            close = row["candle"]["spx"]
            if sign*(close-invalidation) <= 0:
                state, reason = "invalidated", "full_retracement"
            elif sign*(close-rejection) > 0:
                state, reason = "confirmed", None
            else:
                state = "developing"
            trace.append(Event(state, decision, nominal, row["at"], close, reason))
            if state != "developing":
                break
        else:
            trace.append(Event("expired", cutoff, reason="observation_boundary"))
    return Setup(episode, tag.prior, kind, rejection, invalidation, tuple(trace), levels)


def representatives(setups):
    selected = {}
    for setup in sorted(setups, key=lambda s: (s.origin, s.identity)):
        if setup.polarity == -1 and setup.confirmation is not None:
            selected.setdefault(setup.confirmation, setup.identity)
    return tuple(sorted(selected.items()))


def support(marks):
    marks = set(marks)
    n, dates = len(marks), len({m.day for m in marks})
    return {"confirmation_marks": n, "dates": dates, "passes": n >= MIN_MARKS and dates >= MIN_DATES}


def summarize(causal):
    by_polarity = {}
    for p in (-1, 1):
        setups = [s for s in causal.setups if s.polarity == p]
        known = [s for s in setups if not s.episode.left_censored]
        confirmed = [s for s in known if s.confirmation is not None]
        marks = {s.confirmation for s in confirmed}
        by_polarity[str(p)] = {
            "episode_count": len(setups), "eligible_setups": len(known),
            "left_censored_origins": len(setups)-len(known),
            "terminal_states": dict(Counter(s.terminal.state for s in known)),
            "censor_or_invalidation_reasons": dict(Counter(s.terminal.reason for s in setups if s.terminal.reason)),
            "confirmed_setups": len(confirmed), "confirmation_marks": len(marks),
            "confirmation_dates": len({m.day for m in marks}),
            "shared_confirmation_marks": sum(n > 1 for n in Counter(s.confirmation for s in confirmed).values()),
        }
    return {"dates": len(causal.dates), "tag_counts": causal.tag_counts, "by_polarity": by_polarity,
            "primary_support": support(m for m,_ in causal.representatives)}


def prepare(dates, ledger, grids, cutoffs=None):
    """Consume already authenticated MR040 observations, exact episodes and date-local bars."""
    dates = tuple(dates)
    if not dates or dates != tuple(sorted(set(dates))) or set(grids) != set(dates):
        raise ValueError("authorized causal calendar differs")
    cutoffs = dict.fromkeys(dates, NOON) if cutoffs is None else cutoffs
    if set(cutoffs) != set(dates) or any(type(c) is not int or c > NOON for c in cutoffs.values()):
        raise ValueError("invalid scheduled morning boundaries")
    schedule = sorted((r for r in ledger.observations if r.mark.side == "CALL"), key=lambda r: r.mark)
    index = unique(schedule, lambda r: r.mark)
    expected = {Mark(d, t+DELAY, "CALL") for d in dates for t in CLOCKS if t+DELAY < cutoffs[d]}
    if set(index) != expected or any(r.nominal+DELAY != r.mark.at for r in schedule):
        raise ValueError("frozen Call morning clock inventory differs")
    parent_episodes = tuple(sorted((e for e in ledger.episodes if e.family == "pullback"
                                    and e.members[0].side == "CALL"), key=lambda e: e.members[0]))
    if tuple(episodes(schedule, "pullback")) != parent_episodes:
        raise ValueError("inherited Pullback episode identities differ")
    setups = []
    for ep in parent_episodes:
        mark = ep.members[0]
        previous = index.get(Mark(mark.day, mark.at-BAR, mark.side))
        setups.append(follow(ep, index[mark].tag("pullback"),
                             previous.tag("pullback") if previous else None,
                             grids[mark.day], cutoffs[mark.day]))
    # This separately stored support grid is for later-only opportunity accounting.
    # It never changes a setup's terminal state or representative.
    available = tuple(r.mark for r in schedule if visible_bar(grids[r.mark.day], r.nominal, r.mark.at)[0])
    counts = Counter(r.tag("pullback").value for r in schedule)
    confirmations = Counter(s.confirmation for s in setups if s.confirmation is not None)
    return Causal(dates, tuple(setups), representatives(setups), available,
                  (len(schedule), counts[True], counts[False], counts[None]),
                  tuple(sorted(confirmations.items())))


def project_frozen(specification, receipt_sha256, dates, ledger, grids, cutoffs=None):
    """Strict historical input contract for a later, separately authorized caller."""
    if sha256(specification).hexdigest() != SPEC_SHA256 or receipt_sha256 != MR040_FREEZE_SHA256:
        raise ValueError("approved MR043 specification or MR040 causal receipt differs")
    causal = prepare(dates, ledger, grids, cutoffs)
    if (len(causal.dates), causal.tag_counts, len(causal.setups), len({s.origin.day for s in causal.setups})) != (
            148, (3552, 370, 2957, 225), 329, 121):
        raise ValueError("MR040 Pullback population differs")
    return causal
