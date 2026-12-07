"""Independent artifact verification for both committed MR028 stages."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

STUDY = Path(__file__).resolve().parent
DEFAULT = Path("C:/Workspaces/sharedData/ODTE-SPX/market-research") / STUDY.name / "runs"
HORIZONS = {"15": 5, "30": 10, "60": 15, "120": 20}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def rows(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f]


def validate(root, rec, stage):
    path = root / rec["run_id"]
    assert digest(path / "manifest.json") == rec["manifest_sha256"]
    m = json.loads((path / "manifest.json").read_bytes())
    assert rec["stage"] == m["stage"] == stage
    assert rec["outputs_sha256"] == m["outputs_sha256"]
    assert m["status"] == "completed" and len(m["dates"]) == len(set(m["dates"])) == 148
    for filename, expected in m["outputs_sha256"].items():
        assert digest(path / filename) == expected, filename
    return path, m


def stage_pair(root, filename, stage):
    receipt = json.loads((STUDY / filename).read_bytes())
    a, am = validate(root, receipt, stage)
    b, bm = validate(root, receipt["reproduction"], stage)
    assert a != b
    for key in ("dates", "code", "registration", "outputs_sha256"):
        assert am[key] == bm[key]
    return a, am


def market_gate(root):
    path, manifest = stage_pair(root, "market-freeze.json", "market")
    assert manifest["option_outcomes_accessed"] is False
    causal = rows(path / "causal.jsonl.gz")
    risk = rows(path / "future-risk.jsonl.gz")
    decisions = {(r["day"], r["entry"]) for r in causal}
    assert len(causal) == len(decisions) == 3552
    assert Counter(d for d, _ in decisions) == {d: 24 for d in manifest["dates"]}
    assert len({r["day"] for r in causal if r["opening"]}) == 71
    keys = {(r["day"], r["entry"], r["side"]) for r in risk}
    assert len(risk) == len(keys) == 7104
    assert keys == {(d, t, side) for d, t in decisions for side in ("PUT", "CALL")}
    assert all(36000 <= t < 43200 for _, t in decisions)
    assert all(not {"paths", "label", "pricing", "pnl"} & r.keys() for r in causal)
    for r in risk:
        p = r["paths"]
        available = {h: p[h]["adverse"] for h in HORIZONS if p[h]}
        complete = len(available) == 4
        values = list(available.values())
        assert values == sorted(values) and all(v >= 0 for v in values)
        expected = False if any(v > HORIZONS[h] for h, v in available.items()) else True if complete else None
        assert expected is r["label"]["slr"] and complete is r["label"]["complete"]
        if complete and available["15"] <= 5:
            assert r["label"]["delayed"] is not expected
        assert all(step[0] > r["entry"] for q in p.values() if q for step in q["steps"])
    primary = json.loads((path / "primary.json").read_bytes())
    assert set(primary) == {f"C{i:02}" for i in range(1, 7)}
    assert all(len(r["gates"]) == 9 and 0 <= r["E01"]["holm_p"] <= 1 for r in primary.values())
    for r in rows(path / "slr-windows.jsonl.gz"):
        assert r["end"] - r["start"] == (r["marks"] - 1) * 300
        assert r["stable"] == (r["marks"] >= 3)
    return path, manifest, keys


def main(root):
    market, manifest, keys = market_gate(root)
    print(len(manifest["outputs_sha256"]), "matching market-only hashes")
    if not (STUDY / "analysis-receipt.json").exists():
        return
    path, archive = stage_pair(root, "analysis-receipt.json", "correspondence")
    assert archive["market_hashes"] == manifest["outputs_sha256"]
    selected = rows(path / "pcv2-links.jsonl.gz")
    assert len(selected) == len({r["id"] for r in selected}) == 5195
    assert Counter(r["side"] for r in selected) == {"PUT": 2827, "CALL": 2368}
    assert all(r["position"]["position_id"] == r["id"] and (r["day"], r["entry"], r["side"]) in keys for r in selected)
    assert all(p["scenario"] == key and p["candidate_id"] == r["id"] + "/" + key
               for r in selected for key, p in r["pricing"].items())
    assert {x for x in archive["outputs_sha256"] if x.startswith("atlas/")} == (
        {"atlas/index.html"} | {f"atlas/{d}.html" for d in manifest["dates"]})
    print(len(archive["outputs_sha256"]), "matching correspondence and atlas hashes")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT)
