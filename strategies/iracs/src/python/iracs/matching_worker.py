"""Confined matching entry point. The input is authenticated before parsing."""
import json
from pathlib import Path
import sys

from .artifacts import canonical, sha, strict_json
from .census_contract import AVAILABILITY, digest, validate_config, validate_features
from .matching import Candidate, MatchingHistory
from .release import validate_support
from .sandbox import restrict
from .worker import denial_probes


def run(input_path, output, expected_sha, probes=()):
    source, output = Path(input_path), Path(output)
    restrict([source], output)
    payload = source.read_bytes()
    if sha(payload) != expected_sha:
        raise ValueError("matching envelope hash mismatch")
    value = strict_json(payload)
    if (set(value) != {"schema", "day", "calendar", "lineage", "configuration", "seal", "features",
                       "current", "released"} or value["schema"] != "IRACS-MATCH-INPUT-0.1"):
        raise ValueError("wrong matching envelope shape")
    config = validate_config(value["configuration"])
    lineage = value["lineage"]
    day, calendar = value["day"], value["calendar"]
    if (calendar != lineage["calendar"] or day not in calendar
            or sha(canonical(config)) != lineage["configuration"]
            or config["representation"] != lineage["representation"]):
        raise ValueError("matching configuration or calendar mismatch")
    contract = lineage["contract"]
    digest(value["seal"])
    digest(value["features"])
    current = validate_features(value["current"], day, contract)
    released_dates = calendar[:calendar.index(day)]
    if [entry["day"] for entry in value["released"]] != released_dates:
        raise ValueError("unexpected released session set")
    history = []
    for entry in value["released"]:
        if set(entry) != {"day", "release", "features", "support", "l1", "l2"}:
            raise ValueError("invalid released entry shape")
        for field in ("release", "features", "support"):
            digest(entry[field])
        l1 = validate_features(entry["l1"], entry["day"], contract)
        validate_support(entry["l2"], entry["day"], contract)
        for f, support in zip(l1, entry["l2"]):
            if (f.anchor is not None) != support["anchor_valid"]:
                raise ValueError("feature and support anchor validity disagree")
            history.append(Candidate(f, support["joint_primary"]))
    del value, payload
    prepared = MatchingHistory(history, released_dates, day, contract)
    settings = [(p, float(limit)) for p in sorted(config["profiles"]) for limit in config["limits"]]
    with (output / "availability.jsonl").open("xb") as stream:
        for f in current:
            answers = [answer for pool in config["pools"] for model in config["models"]
                       for answer in prepared.evaluate(f, model, pool, settings, compact=True)]
            stream.write(canonical({"schema": AVAILABILITY, "day": day, "minute": f.minute,
                                    "inputDigest": f.digest, "opening_complete": f.opening_complete,
                                    "availability": answers}))
    print(json.dumps(denial_probes(probes), separators=(",", ":")))


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:])
