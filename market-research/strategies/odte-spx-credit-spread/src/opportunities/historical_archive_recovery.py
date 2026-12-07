"""Independent distinct-clock coverage rollup for a committed MR037 archive."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from uuid import uuid4

from historical_archive_inputs import REL, REPO, ROOT, run_manifest
from historical_archive_legacy import SCENARIOS
from historical_archive_run import PublishedArchive, hashed_rows, write
from phase1.pricing import git
from post_entry_source import pinned
from run_mr013_market import digest


def count_archive(root, manifest):
    original = defaultdict(set)
    for r in hashed_rows(root,manifest,"adjusted-parity.jsonl.gz"):
        original[r["id"],r["scenario"]].add(r["at"])
    book = {x[2] for x in json.loads((root/"D01-calendar.json").read_bytes()).values() if x}
    details = defaultdict(Counter)
    archive = PublishedArchive(root)
    for identity in archive:
        d, records, _ = archive[identity]
        cohorts = ["PCV2", "PCV2/" + d["side"]]
        if identity in book:
            cohorts += ["D01", "D01/" + d["side"]]
        for row in records:
            t = row["availableAt"]
            close = row["rawSpreadDebit"] is not None
            interval = row["intervalValuationSupport"]
            if close:
                recovered = [s for s in SCENARIOS if t not in original[identity,s]]
            else:
                recovered = []
            for cohort in cohorts:
                c = details[cohort]
                c["expected"] += 1
                c["raw_close"] += close
                c["interval"] += interval["status"] == "SUPPORTED"
                c["recovered_distinct_clocks"] += bool(recovered)
                c["recovered_scenario_values"] += len(recovered)
                for scenario in recovered:
                    c["recovered/" + scenario] += 1
                if not close:
                    c["missing_close/" + row["primaryMissingReason"]] += 1
                elif interval["status"] == "MISSING":
                    c["supported_close_missing_required_interval/" + row["primaryMissingReason"]] += 1
    return {k:dict(v) for k,v in sorted(details.items())}


def run(stage):
    file = REL + "/stage-" + ("a" if stage == "pilot" else "b") + "-freeze.json"
    version = git(REPO,"log","-1","--format=%H","--",file)
    if not version:
        raise ValueError("recovery audit requires a committed transformation receipt")
    receipt = json.loads(pinned(version,file))
    if stage == "full" and receipt["decision"] != "PASS":
        raise ValueError("full-scope recovery rollup requires the registered parity pass")
    path, manifest = run_manifest(ROOT,receipt["primary"],stage)
    other, other_m = run_manifest(ROOT,receipt["reproduction"],stage)
    result = count_archive(path,manifest)
    if other == path or result != count_archive(other,other_m):
        raise ValueError("pilot or full distinct-clock recovery audit did not reproduce")
    out = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10])
    out.mkdir(exist_ok=False)
    write(out/"distinct-clock-recovery.json",result)
    write(out/"manifest.json",{"stage":stage,"receipt":version,"primary":path.name,"replica":other.name,
                              "outputs_sha256":{"distinct-clock-recovery.json":
                                                digest((out/"distinct-clock-recovery.json").read_bytes())}})
    print(out, json.dumps(result),flush=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("pilot","full"))
    run(parser.parse_args().stage)
