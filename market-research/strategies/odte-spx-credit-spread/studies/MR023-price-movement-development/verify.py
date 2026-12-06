"""Verify MR023 artifact bytes and frozen identity censuses without writing files."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys


DEFAULT = Path("C:/Workspaces/sharedData/ODTE-SPX/market-research/MR023-price-movement-development/runs")
HERE = Path(__file__).resolve().parent


def check(ok, description):
    if not ok:
        raise ValueError(description)


def digest(path):
    with path.open("rb") as stream:
        return sha256(stream.read()).hexdigest()


def recs(folder, name):
    with gzip.open(folder/(name+".jsonl.gz"), "rt", encoding="utf-8") as stream:
        return [json.loads(x) for x in stream]


def admit_id(row):
    return row["day"], row["side"], row["entry"]


def verify_one(base, entry):
    folder = base/entry["run_id"]
    manifest = folder/"manifest.json"
    check(digest(manifest) == entry["manifest_sha256"], "manifest hash differs")
    meta = json.loads(manifest.read_bytes())
    check(meta["status"] == "completed" and meta["stage"] == entry["stage"] and meta["run_id"] == folder.name,
          "manifest identity differs")
    outputs = entry["outputs_sha256"]
    check(meta["outputs_sha256"] == outputs, "output identities differ")
    observed = {x.relative_to(folder).as_posix() for x in folder.rglob("*") if x.is_file()}
    check(observed == (set(outputs) | {"manifest.json"}), "unexpected or missing output")
    for path, expected in outputs.items():
        check(digest(folder/path) == expected, f"artifact hash differs for {path}")
    return folder, meta


def verify(base):
    stages = {}
    for stage, name in (("market", "market-freeze.json"), ("complete", "analysis-receipt.json")):
        receipt = json.loads((HERE/name).read_bytes())
        repeat = receipt["reproduction"]
        check(receipt["stage"] == repeat["stage"] == stage, "receipt stage differs")
        check(receipt["run_id"] != repeat["run_id"], "independent run expected")
        check(receipt["outputs_sha256"] == repeat["outputs_sha256"], "reproducibility failed")
        stages[stage] = verify_one(base, receipt)
        verify_one(base, repeat)
    a, market = stages["market"]
    b, complete = stages["complete"]
    dates = market["dates"]
    check(len(dates) == 148 and dates == sorted(set(dates)) and dates == complete["dates"], "calendar differs")
    check(not market["option_outcomes_accessed"] and complete["market_hashes"] == market["outputs_sha256"],
          "Stage B must bind Stage A and Stage A must be market-only")
    features, risks = (recs(a, n) for n in ("movement-features", "risk"))
    a_ids, r_ids = ({admit_id(x) for x in r} for r in (features, risks))
    check(len(features) == len(risks) == len(a_ids) == len(r_ids) == 7104 and a_ids == r_ids, "causal and risk census differs")
    check(Counter(x["side"] for x in features if x["inside"]) == Counter(PUT=818, CALL=1318), "quarter mark scope differs")
    selected = recs(b, "pcv2-correspondence")
    counts = Counter(x["side"] for x in selected if x["lifecycle"])
    check(counts == Counter(PUT=2827, CALL=2368) and len(selected) == 7104 and
          {admit_id(x) for x in selected} == a_ids, "PCV2 scope differs")
    admitted = recs(b, "mr021-admissions")
    frozen = recs(a, "mr021-admissions")
    check(len(admitted) == len(frozen) == 196 and {admit_id(x) for x in admitted} == {admit_id(x) for x in frozen},
          "MR021 admission scope differs")
    later = recs(b, "later-opportunities")
    check(len({admit_id(x) for x in later}) == len(later) == 60 and
          Counter(x["side"] for x in later) == Counter(PUT=28, CALL=32), "MR021 later scope differs")
    favorable = recs(b, "favorable-members")
    counts = Counter(s for s, _ in {(x["side"], x["opportunity"]["window_id"]) for x in favorable})
    check(counts == Counter(PUT=433, CALL=515), "favorable window scope differs")
    index = (b/"atlas/index.html").read_text(encoding="utf-8")
    check(all(f'href="{d}.html"' in index for d in dates), "atlas link missing")
    check(len(market["outputs_sha256"]) == 10 and len(complete["outputs_sha256"]) == 159, "artifact inventory differs")
    print("MR023 verified: 2 × 10 market artifacts, 2 × 159 complete artifacts, 148 dates, 196 admissions, 60 later identities, 948 windows")


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT)
