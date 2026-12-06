"""E008 reach decision record, written before any economic result is read. Usage: python -B e008_reach.py OUT_JSON"""
import json
import sys
from datetime import datetime, timezone

rec = {
    "format": "e008-reach-decision/1",
    "decision": "REACH ADEQUATE",
    "insufficientReach": False,
    "decidedBy": "user, E008 Phase 2 Coverage / Parity Review approval, 2026-12-06",
    "recordedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "recordedBefore": "any Phase 3 economic result",
    "facts": {"decisionBindingTrades": "57/111", "pivotalSteps": 3948, "pivotalDays": "116/146",
              "reachableIdentities": 2045, "frozenSeedSelectedIdentities": 846,
              "uniqueSequencesC": "1000/1000", "uniqueSequencesD": "1000/1000", "seedsIdenticalToV3": 0,
              "armDFrequencyMatchedSeeds": "688/1000"},
    "meaning": "the randomized experiment has an adequate range of real decision changes",
    "notMeaning": ["statistical power is adequate", "1000 seeds are 1000 independent market samples",
                   "the experiment has forward-validation power"],
    "rule": "not changed after economic results are read",
    "processDeviation": "ACCEPTED PROCESS DEVIATION (Phase 2): one pinned run file (c748fa3a) was parsed for its "
                        "strategy keys before the provenance check; its SHA-256 was verified afterwards",
}
with open(sys.argv[1], "x", encoding="utf-8", newline="\n") as f:
    f.write(json.dumps(rec, indent=2) + "\n")
print(json.dumps({"reach": rec["decision"]}))
