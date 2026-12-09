"""MR040 causal classification and matching. Accepts completed market inputs only."""

from collections import defaultdict
from dataclasses import dataclass

from call_location_confirmation import CLOCKS, DELAY, features_at
from feature_analysis.features import bp, completed
from formation_diagnosis.structure import tags_for
from opening_range import valid_candle
from opening_range_stats import comparison
from pattern_discovery.market import exact_candles
from phase1.data import BAR

FAMILIES = ("pullback", "failed_breakout", "stabilization", "trend_continuation")
SIDES = ("PUT", "CALL")


@dataclass(frozen=True, order=True)
class Mark:
    day: str
    at: int
    side: str


@dataclass(frozen=True)
class Tag:
    value: bool | None
    prior: int | None = None
    polarity: int | None = None
    event_at: int | None = None
    boundary: str | None = None
    age: int | None = None


@dataclass(frozen=True)
class Observation:
    mark: Mark
    nominal: int
    segment: int
    opening_complete: bool
    location: float | None
    range15: float | None
    range30: float | None
    tags: tuple
    failure_controls: tuple = ()

    def tag(self, family):
        return self.tags[FAMILIES.index(family)]

    @property
    def other(self):
        return all(tag.value is False for tag in self.tags)


@dataclass(frozen=True)
class Episode:
    family: str
    members: tuple
    left_censored: bool
    right_censored: bool


@dataclass(frozen=True)
class Pair:
    family: str
    exposed: Mark
    reference: Mark
    gaps: tuple
    clock_gap: int


def sign(number):
    return (number > 0) - (number < 0) if number is not None else None


def price_tags(grid, t, at):
    window = exact_candles(grid, range(t - 6 * BAR, t + BAR, BAR), at)
    if not window:
        return dict.fromkeys(FAMILIES, Tag(None))
    latest = bp(window[-1]["spx"], window[-2]["spx"])
    source = tags_for(grid, t, at, {"0": {"return_5m_bp": latest}, "5": None, "15": None}, {})
    names = {"pullback": "pullback", "stabilization": "extension_stabilizes",
             "trend_continuation": "pause_continuation"}
    return {name: Tag(source[key], sign(window[-3 if name == "trend_continuation" else -2]["spx"]
                                        - window[0]["spx"]), sign(latest), at)
            for name, key in names.items()}


def failure_tag(row, previous_close):
    """Project MR013 causal records through its original H02 comparison."""
    if row is None or not row["opening_complete"] or row["region"] is None:
        return Tag(None), ()
    states = {side: comparison(row, "H02", side) for side in ("U", "L")}
    controls = tuple((side, row["events"][side]["age"])
                     for side, state in states.items() if state is False)
    for side, state in states.items():
        if state is True:
            event = row["events"][side]
            close = row["market"]["spx"]
            return Tag(True, 1 if side == "U" else -1,
                       sign(close - previous_close) if previous_close is not None else None,
                       event["prior_episode_start"], side, event["age"]), controls
    # MR013 retains the prior episode's age even when its origin was not known.
    unknown_origin = any("prior_episode_start" in event and "approach_after_breakout" not in event
                         for event in row["events"].values())
    unsupported_return = row["region"] == "inside" and previous_close is None and row["nominal"] != CLOCKS[0]
    return Tag(None if unknown_origin or unsupported_return else False), controls


def classify_day(day, grid, opening_rows):
    """Use only the supplied session's morning OHLC and MR013 causal events."""
    morning = {t: row for t, row in grid.items() if t < CLOCKS[-1] + BAR}
    for t, row in morning.items():
        valid_candle(row, t)
        if row["at"] < t:
            raise ValueError("bar cannot be available before completion")
    opens = {}
    for row in opening_rows:
        t = row["nominal"]
        if row["day"] != day or t not in CLOCKS or row["entry"] != t + DELAY or t in opens:
            raise ValueError("MR013 causal identity differs")
        opens[t] = row
    result = []
    for t in CLOCKS:
        at = t + DELAY
        visible = {n: r for n, r in morning.items() if n <= t and r["at"] <= at}
        feature = features_at(day, t, visible)
        tags = price_tags(visible, t, at)
        prior = completed(visible, t, 2, at)
        opener = opens.get(t)
        if opener is not None and (opener["market"]["spx"] != feature["spot"]
                                   or opener["opening_complete"] != feature["opening_complete"]):
            raise ValueError("MR013 and causal SPX support disagree")
        tags["failed_breakout"], controls = failure_tag(opener, prior[0]["spx"] if prior else None)
        for side in SIDES:
            result.append(Observation(Mark(day, at, side), t, feature["segment"],
                                      feature["opening_complete"], feature["location"],
                                      feature["ranges"]["15"], feature["ranges"]["30"],
                                      tuple(tags[name] for name in FAMILIES), controls))
    return tuple(result)


def episodes(observations, family):
    groups = defaultdict(list)
    for row in observations:
        groups[row.mark.day, row.mark.side].append(row)
    output = []
    for group in groups.values():
        previous = None
        active = []
        left = False
        for row in sorted(group, key=lambda item: item.nominal):
            tag = row.tag(family)
            gap = previous is None or row.nominal - previous.nominal != BAR
            if active and (gap or tag.value is not True or tag.polarity != previous.tag(family).polarity):
                output.append(Episode(family, tuple(active), left, gap or tag.value is None))
                active = []
            if tag.value is True:
                if not active:
                    left = gap or previous.tag(family).value is None
                active.append(row.mark)
            previous = row
        if active:
            output.append(Episode(family, tuple(active), left, True))
    return tuple(sorted(output, key=lambda episode: episode.members[0]))


def matching(observations, family):
    groups = defaultdict(list)
    for row in observations:
        groups[row.mark.day, row.mark.side, row.segment].append(row)
    pairs = []
    for group in groups.values():
        references = [row for row in group if row.tag(family).value is False]
        for row in group:
            event = row.tag(family)
            if event.value is not True:
                continue
            compatible = []
            for ref in references:
                if family == "failed_breakout" and (event.boundary, event.age) not in ref.failure_controls:
                    continue
                a, b = (row.location, row.range15, row.range30), (ref.location, ref.range15, ref.range30)
                if None in a or None in b:
                    continue
                gaps = tuple(abs(x-y) for x, y in zip(a, b))
                scaled = tuple(x/y for x, y in zip(gaps, (0.10, 5, 5)))
                if max(scaled) <= 1:
                    gap = abs(row.mark.at - ref.mark.at)
                    compatible.append((sum(scaled), gap, ref.mark, gaps))
            if compatible:
                _, gap, reference, gaps = min(compatible)
                pairs.append(Pair(family, row.mark, reference, gaps, gap))
    return tuple(sorted(pairs, key=lambda pair: pair.exposed))


@dataclass(frozen=True)
class CausalLedger:
    observations: tuple
    episodes: tuple
    pairs: tuple


def prepare(observations):
    ordered = tuple(sorted(observations, key=lambda row: row.mark))
    if len({row.mark for row in ordered}) != len(ordered):
        raise ValueError("duplicate causal identity")
    for row in ordered:
        if (row.mark.side not in SIDES or row.nominal not in CLOCKS or row.mark.at != row.nominal + DELAY
                or len(row.tags) != len(FAMILIES)
                or any(tag.event_at is not None and tag.event_at > row.mark.at for tag in row.tags)):
            raise ValueError("invalid causal observation or future event clock")
    return CausalLedger(ordered, tuple(e for f in FAMILIES for e in episodes(ordered, f)),
                        tuple(p for f in FAMILIES for p in matching(ordered, f)))
