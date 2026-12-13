"""Write the publishable aggregate copy of an external diagnosis.json.

Removes every list that names an individual date or trade (``top_dates``, ``largest_winners``, ``largest_losers``). Everything else in
diagnosis.json is a count, sum, rate or distribution and is kept unchanged. Per-date and per-trade profit and loss stay in external storage.
Usage: make_diagnosis_aggregate.py <external diagnosis dir> <output dir (must not exist)>
"""
import hashlib
import json
import sys
from pathlib import Path

DROPPED = ("top_dates", "largest_winners", "largest_losers")


def strip(node):
    if isinstance(node, dict):
        return {k: strip(v) for k, v in node.items() if k not in DROPPED}
    return node


def main(source, target):
    source, target = Path(source), Path(target)
    raw = (source / "diagnosis.json").read_bytes()
    manifest = json.loads((source / "manifest.json").read_text())
    if hashlib.sha256(raw).hexdigest() != manifest["outputs"]["diagnosis.json"]:
        raise SystemExit("diagnosis.json differs from its manifest")
    target.mkdir(parents=True, exist_ok=False)
    data = json.dumps(strip(json.loads(raw)), indent=1, sort_keys=True).encode()
    with open(target / "diagnosis-aggregate.json", "xb") as f:
        f.write(data)
    out = {"label": manifest["label"], "source_diagnosis_json_sha256": manifest["outputs"]["diagnosis.json"],
           "source_pair_dates_json_sha256_external_only": manifest["outputs"]["pair-dates.json"],
           "diagnosis_script_sha256": manifest["script_sha256"], "inputs": manifest["inputs"],
           "dropped_keys": list(DROPPED), "diagnosis_aggregate_json_sha256": hashlib.sha256(data).hexdigest(),
           "aggregator_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    with open(target / "diagnosis-manifest.json", "xb") as f:
        f.write(json.dumps(out, indent=1, sort_keys=True).encode())
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
