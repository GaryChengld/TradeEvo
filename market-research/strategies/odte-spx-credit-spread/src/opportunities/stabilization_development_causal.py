"""MR041 outcome-blind Call Stabilization onset and comparison preparation."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from math import isfinite

from call_location_confirmation import CLOCKS, DELAY, features_at
from feature_analysis.features import bp
from opening_range import valid_candle
from pattern_discovery.market import exact_candles
from pattern_priority_causal import Mark, price_tags, sign
from phase1.data import BAR
from practical_selection import label_segment

CALIPERS = (.10, 5., 5., 5.)
MIN_PAIRS = 50
MIN_DATES = 30


@dataclass(frozen=True)
class Observation:
    mark: Mark
    nominal: int
    stabilized: bool | None
    prior_bp: float | None
    opening_complete: bool
    location: float | None
    range15: float | None
    range30: float | None

    @property
    def polarity(self):
        return sign(self.prior_bp)

    @property
    def controls(self):
        return (self.location, self.range15, self.range30,
                abs(self.prior_bp) if self.prior_bp is not None else None)


@dataclass(frozen=True)
class Transition:
    previous: Mark
    current: Mark
    from_polarity: int
    to_polarity: int


@dataclass(frozen=True)
class Episode:
    members: tuple
    left_censored: bool
    end_reason: str
    invalidation: Mark | None


@dataclass(frozen=True)
class Pair:
    upward: Mark
    downward: Mark
    signed_gaps: tuple
    clock_gap: int
    compatible_references: int


@dataclass(frozen=True)
class MatchAudit:
    onset: Mark
    compatible_references: int
    unmatched_reason: str | None


@dataclass(frozen=True)
class CausalStudy:
    observations: tuple
    onsets: tuple
    transitions: tuple
    episodes: tuple
    pairs: tuple
    match_audit: tuple


def project_mark(day, nominal, grid):
    """Classify at the inherited available-at clock using visible completed bars."""
    if nominal not in CLOCKS:
        raise ValueError("outside the scheduled morning")
    at = nominal + DELAY
    visible = {t:row for t,row in grid.items() if t <= nominal and row["at"] <= at}
    for t,row in visible.items():
        valid_candle(row,t)
        if not isinstance(row["at"],int) or row["at"] < t:
            raise ValueError("invalid completed observation availability")
    feature = features_at(day,nominal,visible)
    tag = price_tags(visible,nominal,at)["stabilization"]
    history = exact_candles(visible,range(nominal-6*BAR,nominal+BAR,BAR),at)
    prior = bp(history[-2]["spx"],history[0]["spx"]) if history else None
    if tag.prior != sign(prior):
        raise ValueError("inherited prior polarity disagrees")
    return Observation(Mark(day,at,"CALL"),nominal,tag.value,prior,feature["opening_complete"],
                       feature["location"],feature["ranges"]["15"],feature["ranges"]["30"])


def project_day(day, grid):
    return tuple(project_mark(day,t,grid) for t in CLOCKS)


def onset_history(observations):
    """Emit fresh onsets at discovery and keep retrospective run summaries separate."""
    onsets, transitions, episodes = [], [], []
    previous = None
    active = []
    censored = True
    for current in observations:
        adjacent = (previous is not None and previous.mark.day == current.mark.day
                    and current.nominal - previous.nominal == BAR)
        value = current.stabilized
        if active and (not adjacent or value is not True):
            reason = ("session_boundary" if previous.mark.day != current.mark.day else
                      "missing_observation" if not adjacent else
                      "unknown_observation" if value is None else "observed_false")
            episodes.append(Episode(tuple(active),censored,reason,current.mark if reason=="observed_false" else None))
            active = []
        if value is True:
            if not active:
                censored = not (adjacent and previous.stabilized is False)
                if not censored:
                    onsets.append(current)
            elif previous.polarity != current.polarity:
                transitions.append(Transition(previous.mark,current.mark,previous.polarity,current.polarity))
            active.append(current.mark)
        previous = current
    if active:
        episodes.append(Episode(tuple(active),censored,"session_boundary",None))
    return tuple(onsets), tuple(transitions), tuple(episodes)


def matching(onsets):
    """Match only on the fixed, outcome-independent onset observations."""
    references = defaultdict(list)
    for row in onsets:
        if row.polarity == -1:
            references[row.mark.day,label_segment(row.nominal)].append(row)
    pairs, audit = [], []
    for onset in sorted(onsets,key=lambda row:row.mark):
        if onset.polarity != 1:
            continue
        pool = references[onset.mark.day,label_segment(onset.nominal)]
        supported = [r for r in pool if None not in r.controls]
        compatible = []
        reason = None
        if None in onset.controls:
            reason = "upward_controls_missing"
        elif not pool:
            reason = "no_downward_onset_in_date_segment"
        elif not supported:
            reason = "downward_controls_missing"
        else:
            for ref in supported:
                gaps = tuple(a-b for a,b in zip(onset.controls,ref.controls,strict=True))
                scaled = tuple(abs(g)/c for g,c in zip(gaps,CALIPERS,strict=True))
                if max(scaled) <= 1:
                    clock_gap = abs(onset.mark.at-ref.mark.at)
                    compatible.append((sum(scaled),clock_gap,ref.mark.at,ref.mark,gaps))
            if compatible:
                _, gap, _, reference, gaps = min(compatible)
                pairs.append(Pair(onset.mark,reference,gaps,gap,len(compatible)))
            else:
                reason = "outside_frozen_calipers"
        audit.append(MatchAudit(onset.mark,len(compatible),reason))
    return tuple(pairs),tuple(audit)


def prepare(observations):
    order = tuple(sorted(observations,key=lambda row:row.mark))
    if len({r.mark for r in order}) != len(order):
        raise ValueError("duplicate causal decision identity")
    for r in order:
        if (r.mark.side != "CALL" or r.nominal not in CLOCKS or r.mark.at != r.nominal + DELAY
                or (r.stabilized is True and r.polarity not in (-1,1))
                or any(x is not None and not isfinite(x) for x in r.controls)):
            raise ValueError("invalid MR041 causal observation")
    onsets, transitions, episodes = onset_history(order)
    pairs,audit = matching(onsets)
    return CausalStudy(order,onsets,transitions,episodes,pairs,audit)


def support(pairs):
    pairs = tuple(pairs)
    dates = len({p.upward.day for p in pairs})
    references = Counter(p.downward for p in pairs)
    return {"pairs":len(pairs),"dates":dates,"sufficient":len(pairs)>=MIN_PAIRS and dates>=MIN_DATES,
            "unique_references":len(references),"reference_reuse":len(pairs)-len(references),
            "maximum_reference_use":max(references.values(),default=0)}


def causal_summary(study):
    status = Counter(r.stabilized for r in study.observations)
    return {"schedule":{"true":status[True],"false":status[False],"unknown":status[None]},
            "onsets":{"upward":sum(r.polarity==1 for r in study.onsets),
                      "downward":sum(r.polarity==-1 for r in study.onsets)},
            "censored_origins":sum(e.left_censored for e in study.episodes),
            "polarity_transitions":len(study.transitions),
            "unmatched":dict(sorted(Counter(r.unmatched_reason for r in study.match_audit if r.unmatched_reason).items())),
            "support":support(study.pairs)}
