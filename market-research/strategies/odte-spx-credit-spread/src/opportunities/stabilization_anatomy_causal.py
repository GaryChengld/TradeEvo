"""MR042 causal preparation. This module has no retrospective archive reader."""

from collections import Counter
from dataclasses import asdict, dataclass
from hashlib import sha256

from opening_range import valid_candle
from pattern_discovery.stats import PERIODS
from pattern_priority_archive import unique
from pattern_priority_causal import CLOCKS, DELAY, Mark
from pattern_priority_report import canonical_bytes
from phase1.data import BAR
from stabilization_development_causal import onset_history

SPEC_SHA256 = "71e4617fdeed25201a9eb11d2f2f4f1b671900292f59bf4701a3b88dbb206c51"
EXPECTED = (148, 3552, 914, 534, 145, 304, 230, 38, 342, 1)
VIEWS = ("30", "60", "session")
POLARITIES = (-1, 1)
GROUPS = ("A", "B", "C", "D")
MISSING_CASES = ("no_position", "pcv2_unknown", "slr_unknown", "partial_primary")
COUNTEREXAMPLES = ("sequence_unfavorable", "sequence_non_slr", "absent_favorable", "absent_slr")
CASE_RULES = {
    "digest": "SHA-256 ASCII MR042-R0|YYYY-MM-DD|HH:MM:SS|CALL then ascending identity",
    "periods": PERIODS, "polarities": POLARITIES, "joint_groups": GROUPS,
    "additional_cells": MISSING_CASES, "counterexample_cells": COUNTEREXAMPLES,
    "per_cell": 1, "empty_cells": "retain", "display_deduplication": "exact anchor",
}


@dataclass(frozen=True)
class Slot:
    elapsed: int
    observation_time: int
    available_at: int | None
    ohlc: tuple | None
    status: str


@dataclass(frozen=True)
class View:
    name: str
    slots: tuple
    observed: int
    first_available: int | None
    missing: tuple

    @property
    def complete(self):
        return bool(self.slots) and not self.missing


@dataclass(frozen=True)
class Anchor:
    onset: object
    views: tuple
    anchor_close: float | None
    leg_clocks: tuple

    @property
    def mark(self):
        return self.onset.mark


@dataclass(frozen=True)
class Causal:
    dates: tuple
    schedule: tuple
    anchors: tuple
    runs: tuple
    episodes: tuple
    transitions: tuple
    reconciliation: tuple

    def freeze(self):
        payload = {"causal": asdict(self), "specification_sha256": SPEC_SHA256, "case_rules": CASE_RULES}
        return sha256(canonical_bytes(payload)).hexdigest()


def price_views(onset, grid):
    """Use the original nominal clock grid while filtering on exact availability."""
    nominal, at = onset.nominal, onset.mark.at
    visible = {}
    for t, row in grid.items():
        if t > nominal:
            continue
        available = row["at"]
        if available is None or available > at:
            continue
        if type(available) is not int or available < t or (nominal-t) % BAR:
            raise ValueError("invalid observation or availability clock")
        valid_candle(row, t)
        if row["candle"]:
            b = row["candle"]
            visible[t] = Slot(t-nominal, t, available, tuple(b[k] for k in ("open", "high", "low", "spx")), "observed")
        else:
            visible[t] = Slot(t-nominal, t, available, None, "unavailable")

    def view(name, start):
        slots = tuple(visible.get(t, Slot(t-nominal, t, None, None, "unavailable"))
                      for t in range(start, nominal+1, BAR))
        observed = [s for s in slots if s.ohlc is not None]
        return View(name, slots, len(observed), observed[0].available_at if observed else None,
                    tuple(s.observation_time for s in slots if s.ohlc is None))

    first = min((t for t, s in visible.items() if s.ohlc is not None), default=nominal+BAR)
    views = (view("30", nominal-6*BAR), view("60", nominal-12*BAR), view("session", first))
    bar = visible.get(nominal)
    return Anchor(onset, views, bar.ohlc[-1] if bar and bar.ohlc else None,
                  (at-6*BAR, at-BAR, at))


def prepare(dates, mr040, mr041, onsets, runs, transitions, grids, *, require_historical_census=True):
    """Reconcile caller-authenticated frozen inputs; do not run matching or classification."""
    dates = tuple(dates)
    if dates != tuple(sorted(set(dates))) or set(grids) != set(dates):
        raise ValueError("causal calendar or grid identities differ")
    schedule = tuple(sorted(mr041, key=lambda r: r.mark))
    index = unique(schedule, lambda r: r.mark)
    expected = {Mark(d, t+DELAY, "CALL") for d in dates for t in CLOCKS}
    parent = unique((r for r in mr040.observations if r.mark.side == "CALL"), lambda r: r.mark)
    if index.keys() != expected or parent.keys() != expected:
        raise ValueError("frozen Call schedule differs")
    for r in schedule:
        p = parent[r.mark]
        tag = p.tag("stabilization")
        if (r.nominal, r.stabilized, r.polarity, r.opening_complete, r.location, r.range15, r.range30) != (
                r.mark.at-DELAY, tag.value, tag.prior, p.opening_complete, p.location, p.range15, p.range30
        ) or p.nominal != r.nominal:
            raise ValueError("MR040 and MR041 Stabilization parity differs")

    onsets = tuple(sorted(onsets, key=lambda r: r.mark))
    runs = tuple(sorted(runs, key=lambda r: r.members[0]))
    transitions = tuple(sorted(transitions, key=lambda r: r.current))
    if onset_history(schedule) != (onsets, transitions, runs):
        raise ValueError("frozen MR041 onset, run or transition differs")
    episodes = tuple(sorted((e for e in mr040.episodes if e.family == "stabilization"
                             and e.members[0].side == "CALL"), key=lambda e: e.members[0]))
    marks = Counter(m for e in episodes for m in e.members)
    true = {r.mark for r in schedule if r.stabilized is True}
    if marks != Counter(true):
        raise ValueError("frozen MR040 episode membership differs")
    polarity = Counter(r.polarity for r in onsets)
    censored = sum(r.left_censored for r in runs)
    counts = (len(dates), len(schedule), len(true), len(onsets), len({r.mark.day for r in onsets}),
              polarity[1], polarity[-1], censored, len(true)-len(onsets)-censored, len(transitions))
    if require_historical_census and counts != EXPECTED:
        raise ValueError(f"unexpected MR042 causal census: {counts}")
    if any(r.polarity not in POLARITIES for r in onsets):
        raise ValueError("unsupported fresh-onset polarity")
    anchors = tuple(price_views(r, grids[r.mark.day]) for r in onsets)
    return Causal(dates, schedule, anchors, runs, episodes, transitions, counts)
