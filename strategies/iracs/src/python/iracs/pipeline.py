"""Wire the causal feature and released support roles without opening outcomes."""
from .artifacts import canonical, publish, sha
from .calendar import CLOCKS
from .matching import Candidate, LIMITS, PROFILES, matching
from .features import MODELS

SCHEMA = "IRACS-AVAILABILITY-MARK-0.1"


def _by_clock(records, day, contract):
    rows = list(records)
    if (sorted(row.minute for row in rows) != list(CLOCKS)
            or any(row.day != day or row.version != contract for row in rows)):
        raise ValueError("feature identity or grid mismatch")
    return sorted(rows, key=lambda row: row.minute)


def decide_session(journal, day, current, earlier_features, *, profiles=tuple(PROFILES),
                   limits=LIMITS, pools=("SHARED", "OWN")):
    """Synthetic coordinator. Isolation must be enforced by the trusted launcher."""
    journal.seal(day)
    released = journal.history(day)
    if set(earlier_features) != set(released):
        raise ValueError("features do not match sealed prior-date inventory")
    history = []
    for date, support in released.items():
        features = _by_clock(earlier_features[date], date, journal.contract)
        for f, s in zip(features, support):
            if (f.anchor is not None) != s["anchor_valid"]:
                raise ValueError("feature and support anchor validity disagree")
            history.append(Candidate(f, s["joint_primary"]))
    records = []
    for f in _by_clock(current, day, journal.contract):
        decisions = [matching(f, history, model, pool, profile, limit, released_dates=tuple(released))
                     for pool in pools for profile in profiles for limit in limits for model in MODELS]
        records.append({"schema": SCHEMA, "day": day, "minute": f.minute,
                        "inputDigest": f.digest, "availability": decisions})
    artifact = publish(journal.root / day / "availability", records, schema=SCHEMA,
                       key_fields=("day", "minute"), lineage=journal.lineage)
    receipt = journal.decide(day, {row["minute"]: sha(canonical(row)) for row in records})
    return receipt, artifact
