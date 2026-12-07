"""Run MR037 historical archive transformation and original Policy D parity only."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from collections.abc import Mapping
import gzip
from io import BytesIO
from datetime import datetime, timezone
import json
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from early_loss_capability import capability as checkpoint_census
from early_loss_checkpoint import DELAY, STEP, warning
from historical_archive_inputs import (BASE, PHYSICAL, PILOT_INPUTS, PREREG, ROOT, REPO, committed_source_freeze,
                                       load_scope, outcome_sources, source_bundle, stage_a_gate)
from historical_archive_legacy import CONTRACT, SCENARIOS, harvest_reasons, make_position, make_records
from historical_archive_parity import audit
from historical_archive_replay import run_one, services
from phase1.data import clock
from phase1.pricing import git
from post_entry_source import pinned
from practical_source import market_profile, rows
from run_mr013_market import artifact, digest, tape
from valuation_archive_prototype import encode, schedule
from valuation_archive_source import key
from valuation_archive_writer import publish, read_partition


def write(path, data):
    with path.open("xb") as f:
        f.write(encode(data) + b"\n")


class PublishedArchive(Mapping):
    """Keep one verified date partition in memory while exposing stable position lookup."""

    def __init__(self, root):
        self.locations = {}
        self.day = None
        self.current = {}
        index = json.loads((root / "archive-index.json").read_bytes())
        for day, parts in index.items():
            partition = root / parts["relativePath"]
            if read_partition(partition) != parts["index"]:
                raise ValueError("published partition differs from archive index")
            for definition in json.loads((partition / "positions.json").read_bytes()):
                ident = definition["positionId"]
                if ident in self.locations or definition["sessionDate"] != day:
                    raise ValueError("archive contains duplicate or misplaced position identity")
                self.locations[ident] = day, partition

    def __len__(self):
        return len(self.locations)

    def __iter__(self):
        return iter(self.locations)

    def __getitem__(self, ident):
        day, partition = self.locations[ident]
        if day != self.day:
            defs = json.loads((partition / "positions.json").read_bytes())
            proofs = json.loads((partition / "provenance.json").read_bytes())
            by_id = defaultdict(list)
            with (partition / "slots.jsonl").open("rb") as values:
                for line in values:
                    row = json.loads(line)
                    by_id[row["positionId"]].append(row)
            self.current = {r["positionId"]: (r, by_id[r["positionId"]], proofs[r["positionId"]]) for r in defs}
            self.day = day
        return self.current[ident]


def indexed_archive(root):
    return PublishedArchive(root)


def hashed_rows(root, manifest, name):
    with gzip.GzipFile(fileobj=BytesIO(artifact(root,manifest,name))) as stream:
        for line in stream:
            yield json.loads(line)


def verified_hashes(original, retrospective):
    combined = dict(original)
    for name,(path,m) in zip(("MR025","MR032_evaluation"),retrospective,strict=True):
        combined[name] = {"manifest":digest((path/"manifest.json").read_bytes()),"run":path.name,
                          "outputs":{n:v for n,v in m["outputs_sha256"].items() if not n.startswith("atlas/")}}
    return combined


def prior_raw_accounting(proofs, caps, clocks):
    for pid, (_, records, _) in proofs.items():
        source = caps[pid]
        if [r["availableAt"] for r in records] != list(clocks[pid]) or len(records) != source["expected_count"]:
            raise ValueError("stage output shifted or omitted an expected clock")
        if [r["availableAt"] for r in records if r["rawSpreadDebit"] is not None] != source["raw_clocks"]:
            raise ValueError("stage output lost original raw close support")
        if [r["availableAt"] for r in records if r["intervalValuationSupport"]["status"] == "SUPPORTED"] != (
                source["raw_interval_clocks"]):
            raise ValueError("stage output lost original interval support")


def transform(root, dates, allowed, phase, hashes, caps, paths, flags):
    day_ids = defaultdict(list)
    for ident,p in caps.items():
        day_ids[p["day"]].append(ident)
    source_hash = key({s:hashes[s]["outputs"][f] for s,f in PHYSICAL.items()})
    config_hash = key({"phase": hashes["phase"], "pricer": sorted({p["geometry"]["pricer_version"] for p in caps.values()})})
    index, clocks = {}, {}
    measure = Counter()
    started = perf_counter()
    for day in dates:
        if day not in day_ids:
            continue
        # The date was authenticated before this metadata-only read. No pricing calls.
        _, info = market_profile(day, allowed)
        close = clock(info["session_close_et"])
        delay = phase["indicator_capture_delay_seconds"]
        bundles = []
        transform_begin = perf_counter()
        for ident in sorted(day_ids[day]):
            record = caps[ident]
            original = record["geometry"]
            grid = schedule(original["entry"], close, delay)
            if grid[-1] != record["deadline"] or len(grid) != record["expected_count"]:
                raise ValueError("original scheduled cutoff differs")
            study, ref, raw = paths[ident]
            lineage = {"study":study,"recordId":ref,"rawArtifactSha256":hashes[study]["outputs"][PHYSICAL[study]]}
            proof = {"position":original,"phase":phase,"sourceVersion":source_hash,"configHash":config_hash,
                     "lineage":lineage,"flags":{str(t):v for t,v in flags.get(ident,{}).items()},
                     "rawPath":raw,"sessionClose":close}
            d = make_position(original,proof)
            records = list(make_records(d,proof,grid))
            bundles.append((d,records,proof))
            clocks[ident] = grid
        measure["transformationSeconds"] += perf_counter()-transform_begin
        publication_begin = perf_counter()
        folder = publish(root,bundles,close=close,capture_delay=delay,contract=CONTRACT,benchmark=measure)
        measure["writerSeconds"] += perf_counter()-publication_begin
        manifest = read_partition(folder)
        index[day] = {"relativePath":folder.relative_to(root).as_posix(),"index":manifest}
    measure["archivePhaseSeconds"] = perf_counter() - started
    write(root/"archive-index.json",index)
    return index, clocks, measure


def replay_archive(root,index,stored,clocks,phase):
    outputs = {}
    before = {d: info["index"] for d,info in index.items()}
    begin = perf_counter()
    with services(phase) as service:
        for ident in stored:
            d,_,_ = stored[ident]
            day = d["sessionDate"]
            info = index[day]
            path = root / info["relativePath"]
            for s in SCENARIOS:
                outputs[ident,s] = run_one(path,ident,s,clocks[ident],info["index"]["sessionClose"],service)
    elapsed = perf_counter() - begin
    for day, info in index.items():
        if read_partition(root / info["relativePath"]) != before[day]:
            raise ValueError("retrospective replay mutated published archive")
    return outputs,elapsed


def checkpoint_row(old, entry, clocked):
    t = old["checkpoint"]
    known = old["applicability"] == "KNOWN_OPEN"
    records = [clocked.get(k) for k in range(t-DELAY+STEP,t+1,STEP)]
    def debit(row):
        value = next((r["adjustedLiquidationDebit"] for r in row["scenarioValuations"]
                      if r["scenarioId"] == old["scenario"]),None) if row else None
        return float(value) if value is not None else None
    observations = [debit(r) for r in records]
    present = known and observations[-1] is not None
    complete = known and all(v is not None for v in observations)
    return old | {"checkpoint_valuation_present":present,"supported":complete,
                  "prefix_marks":sum(x is not None for x in observations) if known else old["prefix_marks"],
                  "supported_warning":warning(entry,observations[-1]) if complete else None,
                  "original_supported":old["supported"],"original_checkpoint_present":old["checkpoint_valuation_present"],
                  "new_source_clocks":[{"at":r["availableAt"],"references":r["sourceObservationReferences"]}
                                       for r in records if r and r["rawSpreadDebit"] is not None]
                                      if complete and not old["supported"] else [],
                  "required_interval_prefix":complete and all(r["intervalValuationSupport"]["status"] == "SUPPORTED"
                                                              for r in records)}


def checkpoint_accounting(stored, inputs):
    checks = []
    for row in rows(*inputs["MR034"], "checkpoint-support.jsonl.gz"):
        d,records,_ = stored[row["id"]]
        credit = next(float(s["adjustedEntryCredit"]) for s in d["entryScenarioRecords"]
                      if s["scenarioId"] == row["scenario"])
        checks.append(checkpoint_row(row,credit,{r["availableAt"]:r for r in records}))
    summary = checkpoint_census(checks)
    for r in summary["scenarios"].values():
        r["crossing_gate"] = r["distinct_intervention_support_dates"] >= 20
    summary["readiness"] = "READY" if all(r["applicability_gate"] and r["valuation_gate"] and r["crossing_gate"]
                                          for r in summary["scenarios"].values()) else "NOT READY"
    return summary, checks


def run(scope, run_id=None):
    pilot = stage_a_gate() if scope == "B" else None
    accepted = json.loads((REPO/PILOT_INPUTS).read_bytes())
    dates, allowed, inputs, phase, _, hashes = source_bundle()
    if not all(accepted[k] == v for k,v in hashes.items()):
        raise ValueError("historical raw inputs differ from committed hashes")
    if json.loads(pinned(git(REPO,"log","-1","--format=%H","--",PILOT_INPUTS), PILOT_INPUTS)) != accepted:
        raise ValueError("working historical input freeze differs")
    name = run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    import re
    if not re.fullmatch(r"\d{8}T\d{6}Z-[a-f0-9]{10}", name):
        raise ValueError("invalid unique run ID")
    root = ROOT / name
    if root.resolve() != root:
        raise ValueError("invalid output root")
    root.mkdir(parents=True,exist_ok=False)
    stage = "pilot" if scope == "A" else "full"
    head = git(REPO,"rev-parse","HEAD")
    print(root,flush=True)
    completed = {}
    try:
        start = perf_counter()
        admissions,caps,paths = load_scope(scope,dates,inputs)
        flags = harvest_reasons(hashed_rows(*inputs["MR035"],"missingness-ledger.jsonl.gz"),caps)
        index,clocks,measure = transform(root,dates,allowed,phase,hashes,caps,paths,flags)
        stored = indexed_archive(root)
        prior_raw_accounting(stored,caps,clocks)
        if pilot:
            pilot_rows = indexed_archive(pilot)
            if any(stored[i] != value for i,value in pilot_rows.items()):
                raise ValueError("pilot-to-full archival records or source lineage differ")
        del paths, flags
        replay,seconds = replay_archive(root,index,stored,clocks,phase)
        measure["sequentialReplaySeconds"] = seconds
        reference_start = perf_counter()
        retrospective = outcome_sources(dates)
        committed_source_freeze(verified_hashes(hashes,retrospective))
        market, life, summary = audit(caps,stored,replay,*retrospective,admissions)
        measure["retrospectiveVerificationSeconds"] = perf_counter() - reference_start
        summary |= {"calendar":dates,"scope":scope,"positions":len(caps),"slots":sum(len(v) for v in clocks.values()),
                    "rawCloses":sum(len(p["raw_clocks"]) for p in caps.values()),
                    "rawIntervals":sum(len(p["raw_interval_clocks"]) for p in caps.values()),
                    "partitions":len(index),"lineage":dict(Counter(p["source"] for p in caps.values()))}
        passes = {f"G{i:02d}":"PASS" for i in range(1,8)}
        if set(summary["markStatus"]) - {"EXACT","STORED_HEADROOM_EXACT"}:
            passes["G05"] = "FAIL"
        if summary["lifecycleDifferences"]:
            passes["G06"] = "FAIL"
        status = "PASS" if set(passes.values()) == {"PASS"} else "STOP"
        output = ["archive-index.json","source-reconciliation.json","adjusted-parity.jsonl.gz",
                  "lifecycle-parity.jsonl.gz","summary.json","D01-calendar.json"]
        write(root/"source-reconciliation.json",accepted)
        tape(root/"adjusted-parity.jsonl.gz",market)
        tape(root/"lifecycle-parity.jsonl.gz",life)
        write(root/"summary.json",summary)
        write(root/"D01-calendar.json",admissions)
        archive_bytes = sum(f.stat().st_size for p in index.values() for f in (root / p["relativePath"]).iterdir())
        measure |= {"positions":len(caps),"slots":summary["slots"],"archiveBytes":archive_bytes,
                    "bytesPerSlot":archive_bytes/summary["slots"],"totalSeconds":perf_counter()-start}
        import psutil
        mem = psutil.Process().memory_info()
        measure["peakMainProcessWorkingSetBytes"] = getattr(mem,"peak_wset",mem.rss)
        write(root/"benchmark.json",dict(measure))
        completed = {"status":"completed","decision":status,"deterministic_gates":passes,
                     "outputs_sha256":{n:digest((root/n).read_bytes()) for n in output}}
        print(name, status, json.dumps({"summary":summary | {"capability":None,"calendar":None},"gates":passes}),flush=True)
    except BaseException as error:
        completed = {"status":"failed","error":repr(error)}
        raise
    finally:
        write(root/"manifest.json",completed | {"stage":stage,"run_id":name,"prereg":PREREG,"code":head,
                                               "dates":dates,"calculator_invoked":False})


def reassess():
    from historical_archive_inputs import REL, run_manifest
    ca = REL + "/stage-b-freeze.json"
    commit = git(REPO,"log","-1","--format=%H","--",ca)
    if not commit:
        raise ValueError("checkpoint accounting requires committed full historical PASS")
    receipt = json.loads(pinned(commit,ca))
    if (receipt["decision"] != "PASS" or set(receipt["gates"]) != {f"G{i:02d}" for i in range(1,9)}
            or set(receipt["gates"].values()) != {"PASS"} or not receipt["test_suite_passed"]):
        raise ValueError("checkpoint accounting blocked by full historical parity")
    archive, m = run_manifest(ROOT,receipt["primary"],"full")
    replica, rm = run_manifest(ROOT,receipt["reproduction"],"full")
    if archive == replica or m["outputs_sha256"] != rm["outputs_sha256"]:
        raise ValueError("full archived parity failed independent reproduction")
    for root, manifest in ((archive,m),(replica,rm)):
        for n,h in manifest["outputs_sha256"].items():
            if digest((root/n).read_bytes()) != h:
                raise ValueError("full parity checksum mismatch")
    _,_,inputs,_,_,_ = source_bundle()
    read = indexed_archive(archive)
    summary, ledger = checkpoint_accounting(read,inputs)
    out = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10])
    out.mkdir(exist_ok=False)
    write(out/"checkpoint-capability.json",summary)
    tape(out/"checkpoint-support.jsonl.gz",ledger)
    write(out/"manifest.json",{"archive":archive.name,"archiveFreeze":commit,"status":"completed","d03_executed":False,
                              "outputs_sha256":{n:digest((out/n).read_bytes()) for n in
                                                ("checkpoint-capability.json","checkpoint-support.jsonl.gz")}})
    print(out, json.dumps(summary), flush=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("scope",choices=("A","B","checkpoint"))
    parser.add_argument("--run-id")
    args = parser.parse_args()
    reassess() if args.scope == "checkpoint" else run(args.scope,args.run_id)
