"""Verify independently generated MR027 Stage A outputs and frozen gate decision."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = Path("C:/Workspaces/sharedData/ODTE-SPX/market-research") / HERE.name / "runs"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def audit(root, receipt, config):
    run = root / receipt["run_id"]
    manifest_path = run / "manifest.json"
    assert digest(manifest_path) == receipt["manifest_sha256"]
    manifest = json.loads(manifest_path.read_bytes())
    assert manifest["outputs_sha256"] == receipt["outputs_sha256"]
    assert manifest["stage"] == "support" and manifest["status"] == "completed"
    assert manifest["run_id"] == receipt["run_id"]
    assert len(set(manifest["dates"])) == config["calendar_slots"]
    assert not manifest["reconstruction_performed"] and not manifest["pricer_called"]
    for name, expected in manifest["outputs_sha256"].items():
        assert digest(run / name) == expected
    summary = json.loads((run / "capability-summary.json").read_bytes())
    groups, complete, identities = Counter(), Counter(), set()
    with gzip.open(run / "capability-ledger.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            assert row["day"] in manifest["dates"]
            assert row["id"] not in identities and row["geometry"]["position_id"] == row["id"]
            identities.add(row["id"])
            assert 36000 <= row["entry"] < 43200
            assert row["geometry"]["width"] == 10
            clocks = set(row["raw_clocks"])
            intervals = set(row["raw_interval_clocks"])
            required = set(range(row["entry"] + 300, row["deadline"], 300))
            full = row["entry"] in clocks and row["deadline"] in clocks and required <= clocks & intervals
            assert row["complete"] == full == (row["status"] == "A")
            assert set(row["missing_intermediate"]) == required - clocks
            assert set(row["missing_interval"]) == (required & clocks) - intervals
            label = [row["side"] + "_all"]
            if row["original"] == {"baseline": "deadline_liquidation", "conservative": "stop_loss"}:
                label.append(row["side"] + "_deadline_to_stop")
            groups.update(label)
            if full:
                complete.update(label)
    assert len(identities) == sum(config["expected_positions"].values())
    assert groups == Counter({side + "_all": n for side, n in config["expected_positions"].items()} |
                             {side + "_deadline_to_stop": n for side, n in config["expected_deadline_stop"].items()})
    for name, gate in summary["gates"].items():
        assert gate["total"] == groups[name] and gate["complete"] == complete[name]
        assert gate["pass"] == (config["gate_denominator"] * complete[name] >=
                                config["gate_numerator"] * groups[name])
    decision = "GO" if all(g["pass"] for g in summary["gates"].values()) else "STOP"
    assert summary["decision"] == manifest["decision"] == decision
    return manifest


if __name__ == "__main__":
    external = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_ROOT
    freeze = json.loads((HERE / "support-freeze.json").read_bytes())
    config = json.loads((HERE / "configuration.json").read_bytes())
    primary = audit(external, freeze["primary"], config)
    replica = audit(external, freeze["reproduction"], config)
    assert primary["run_id"] != replica["run_id"]
    for key in ("prereg", "decision", "dates", "code", "sources", "outputs_sha256"):
        assert primary[key] == replica[key]
    print(primary["decision"], 5195, "identities and two output hashes reproduced")
