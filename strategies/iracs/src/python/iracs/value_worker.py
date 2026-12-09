"""Confined Package B quantile worker. No raw or current/future value paths."""
import json
from pathlib import Path
import sys

from .artifacts import canonical, sha, strict_json
from .census_contract import validate_availability, validate_config
from .risk_values import SIDES, predict
from .sandbox import restrict
from .worker import denial_probes


def run(source, output, expected, probes=()):
    source, output = Path(source), Path(output)
    restrict([source], output)
    data = source.read_bytes()
    if sha(data) != expected:
        raise ValueError("value envelope digest mismatch")
    record = strict_json(data)
    if set(record) != {"schema", "day", "config", "availability", "selected"} or record["schema"] != "IRACS-ESTIMATE-INPUT-0.1":
        raise ValueError("unexpected estimator envelope fields")
    day = record["day"]
    availability = record["availability"]
    validate_availability(availability, day, validate_config(record["config"]))
    expected_keys = {(selected[0],selected[1],side)
                     for row in availability for decision in row["availability"]
                     for selected in decision["selected"] for side in SIDES}
    values = {}
    for row in record["selected"]:
        key = row["day"],row["minute"],row["side"]
        if row["day"] >= day or key in values or key not in expected_keys:
            raise ValueError("unreleased, duplicate or unselected risk path")
        values[key] = row
    if set(values) != expected_keys:
        raise ValueError("selected risk path missing")
    with (output / "predictions.jsonl").open("xb") as stream:
        for row in predict(availability, values):
            stream.write(canonical(row))
    print(json.dumps(denial_probes(probes), separators=(",",":")))


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:])
