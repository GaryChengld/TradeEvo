"""Trusted census coordinator. Matching is always delegated to its confined role."""
from .artifacts import publish
from .census_contract import AVAILABILITY, validate_availability
from .features import record
from .provision import run_matching


def decide_session(journal, day, current, workspace, *, probes=()):
    seal, features = journal.stage_features(day, [record(f) for f in current])
    committed = journal.committed_decide(day)
    if committed:
        return committed
    envelope = {"schema": "IRACS-MATCH-INPUT-0.1", "day": day,
                "calendar": list(journal.dates), "lineage": journal.lineage,
                "configuration": journal.configuration, "seal": seal, "features": features,
                "current": journal.features(day, features), "released": journal.history(day)}
    rows = run_matching(envelope, workspace, probes=probes)
    validate_availability(rows, day, journal.configuration)
    artifact = publish(journal.root / day / "availability", rows, schema=AVAILABILITY,
                       key_fields=("day", "minute"), lineage=journal.lineage)
    return journal.decide(day, artifact), artifact
