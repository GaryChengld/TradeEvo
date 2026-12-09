"""MR040 authorized attribution of archived outcomes to the accepted causal freeze."""

from collections import Counter
from datetime import datetime, timezone
import json
from uuid import uuid4

from call_location_readiness import market_receipt
from context_signals.source import market_inputs
from location_admission import run_manifest
from morning.audit import SHARED_RESEARCH
from multi_horizon_source import MARKET_CODE, STUDY as MR028
from pattern_discovery.sources import decode_gzip
from pattern_priority_archive import POPULATIONS, SCENARIOS, archive, reconcile_frozen_population
from pattern_priority_causal import CLOCKS, DELAY, FAMILIES, SIDES, CausalLedger, Episode, Mark, Observation, Pair, Tag
from pattern_priority_historical import BASE, PREFIX, REPO, ROOT, SPEC_HASH, STUDY, freeze_inputs
from pattern_priority_report import canonical_bytes, evaluate
from run_mr013_market import digest, tape
from underlying_risk.source import file_blob, git_blob

RUNS = ("20261208T055910Z-3b2f702358", "20261208T055933Z-4a99471d3f")
PCV2 = "MR019-S01-unconstrained-target-credit"
FREEZE = REPO / PREFIX / "studies" / STUDY / "causal-freeze.json"
CAUSAL_FILES = {"causal-patterns.jsonl.gz", "structural-episodes.jsonl.gz", "causal-matches.jsonl.gz",
                "causal-summary.json", "source-reconciliation.json", "unmatched-reasons.jsonl.gz"}
ARCHIVES = {
    "selection": ("construction.jsonl.gz",),
    "revaluation": ("opportunity-cells.jsonl.gz", "positions.jsonl.gz", "opportunity-windows.jsonl.gz",
                    "robust-zones.jsonl.gz"),
    "market": ("future-risk.jsonl.gz", "slr-windows.jsonl.gz"),
}


def verify_file(root, name, sha):
    path = root / name
    if path.resolve() != path or path.parent != root or not sha:
        raise ValueError("unexpected artifact path or fingerprint")
    raw = path.read_bytes()
    if digest(raw) != sha:
        raise ValueError(f"archived fingerprint differs for {name}")
    return raw


def frozen_causal(dates):
    implementation = freeze_inputs()
    raw = FREEZE.read_bytes()
    receipt = json.loads(raw)
    if (receipt["status"], receipt["stage"], receipt["base"], receipt["specification_sha256"],
        receipt["external_root"], tuple(r["run_id"] for r in receipt["runs"])) != (
            "verified", "historical_causal_freeze", BASE, SPEC_HASH, str(ROOT), RUNS):
        raise ValueError("MR040 accepted causal freeze differs")
    if set(receipt["outputs_sha256"]) != CAUSAL_FILES:
        raise ValueError("causal artifact inventory differs")
    for run in receipt["runs"]:
        root = ROOT / run["run_id"]
        manifest = json.loads(verify_file(root, "manifest.json", run["manifest_sha256"]))
        if (manifest["run_id"], manifest["stage"], manifest["status"], manifest["dates"],
            manifest["specification_sha256"], manifest["outputs_sha256"]) != (
                root.name, "historical_causal_only", "completed", dates, SPEC_HASH, receipt["outputs_sha256"]):
            raise ValueError("causal manifest differs")
        for field in ("opportunity_files_opened", "economic_files_opened", "future_risk_files_opened"):
            if manifest[field] or receipt[field]:
                raise ValueError("causal freeze accessed outcomes")
        files = {name:verify_file(root,name,sha) for name,sha in receipt["outputs_sha256"].items()}
        if json.loads(files["source-reconciliation.json"])["implementation_sha256"] != implementation:
            raise ValueError("causal implementation differs from frozen verification")

    def observation(row):
        r = row["observation"]
        return Observation(Mark(**r["mark"]), r["nominal"], r["segment"], r["opening_complete"], r["location"],
                           r["range15"], r["range30"], tuple(Tag(**tag) for tag in r["tags"]),
                           tuple(tuple(x) for x in r["failure_controls"]))

    observations = tuple(map(observation, decode_gzip(files["causal-patterns.jsonl.gz"])))
    episodes = tuple(Episode(r["family"], tuple(Mark(**m) for m in r["members"]),
                             r["left_censored"], r["right_censored"])
                     for r in decode_gzip(files["structural-episodes.jsonl.gz"]))
    pairs = tuple(Pair(r["family"], Mark(**r["exposed"]), Mark(**r["reference"]), tuple(r["gaps"]), r["clock_gap"])
                  for r in decode_gzip(files["causal-matches.jsonl.gz"]))
    ledger = CausalLedger(observations, episodes, pairs)
    index = {r.mark:r for r in observations}
    expected = {Mark(d,t+DELAY,s) for d in dates for t in CLOCKS for s in SIDES}
    if len(observations) != len(expected) or index.keys() != expected or len(episodes) != 2630 or len(pairs) != 1214:
        raise ValueError("frozen causal census differs")
    members = Counter((e.family,m) for e in episodes for m in e.members)
    if set(members) != {(f,r.mark) for r in observations for f in FAMILIES if r.tag(f).value is True} or any(
            n != 1 for n in members.values()):
        raise ValueError("frozen episode membership differs")
    used = {(p.family,p.exposed) for p in pairs}
    if len(used) != len(pairs) or any(
        p.exposed.day != p.reference.day or p.exposed.side != p.reference.side
        or index[p.exposed].segment != index[p.reference].segment
        or index[p.exposed].tag(p.family).value is not True or index[p.reference].tag(p.family).value is not False
        for p in pairs):
        raise ValueError("frozen pair identities differ")
    return ledger, {"freeze_sha256":digest(raw), "receipt":receipt, "implementation":implementation}


def pcv2_source(name, stage, dates):
    path = PREFIX + "studies/" + PCV2 + "/" + name
    raw = git_blob(BASE,path)
    if file_blob(path) != raw:
        raise ValueError("PCV2 receipt differs from approved base")
    receipt = json.loads(raw)
    root, manifest = run_manifest(SHARED_RESEARCH/PCV2/"runs",receipt,stage)
    if manifest["dates"] != dates:
        raise ValueError("PCV2 archive calendar differs")
    return root, manifest, receipt["manifest_sha256"]


def admitted_archive(dates):
    sources = {
        "selection":pcv2_source("selection-freeze.json","selection",dates),
        "revaluation":pcv2_source("revaluation-receipt.json","revaluation",dates),
        "market":market_receipt(MR028,dates,MARKET_CODE),
    }
    files, receipts = {}, {}
    for stage, (root, manifest, sha) in sources.items():
        receipts[stage] = {"run_id":root.name,"manifest_sha256":sha,"files":{}}
        for name in ARCHIVES[stage]:
            expected = manifest["outputs_sha256"][name]
            files[name] = decode_gzip(verify_file(root,name,expected))
            receipts[stage]["files"][name] = expected
    args = [files[name] for name in ("construction.jsonl.gz","opportunity-cells.jsonl.gz","positions.jsonl.gz",
                                   "opportunity-windows.jsonl.gz","robust-zones.jsonl.gz","future-risk.jsonl.gz",
                                   "slr-windows.jsonl.gz")]
    sources_hash = digest(canonical_bytes(args))
    result = archive(*args)
    reconcile_frozen_population(result,dates)
    if digest(canonical_bytes(args)) != sources_hash:
        raise ValueError("attribution altered original archive records")
    return result, receipts


def audit(ledger, attached, result):
    """Independently reconcile the occurrence and window numerators against frozen keys."""
    rows = {r.mark:r for r in ledger.observations}
    summary = {}
    for row in result["decisions"]:
        f, side = row["family"], row["side"]
        exposed = {m for m,r in rows.items() if m.side == side and r.tag(f).value is True}
        matches = [p for p in ledger.pairs if p.family==f and p.exposed.side==side]
        for population in POPULATIONS:
            covered = [w for w in attached.opportunities if w.population==population
                       and w.members[0].side==side and exposed.intersection(w.members)]
            c = row["coverage"][population]
            value = attached.labels
            o = row["occurrences"][population]
            support = [(p.exposed,p.reference) for p in matches if all(value[k][population] is not None
                       for k in (p.exposed,p.reference))]
            estimate = row["diagnostics"]["opportunity"][population]
            if (c["marks"],c["windows"],c["dates"],c["onset_windows"]) != (
                    sum(len(exposed.intersection(w.members)) for w in covered), len(covered),
                    len({w.members[0].day for w in covered}), sum(w.members[0] in exposed for w in covered)):
                raise ValueError("coverage reconciliation differs")
            counts = Counter(value[m][population] for m in exposed)
            if (o["true"],o["false"],o["unknown"],estimate["pairs"],estimate["sessions"]) != (
                    counts[True],counts[False],counts[None],len(support),len({a.day for a,_ in support})):
                raise ValueError("occurrence or matched support differs")
        summary[f+"/"+side] = {"exposed_marks":len(exposed),"frozen_pairs":len(matches),"populations_reconciled":4}
    for side in SIDES:
        marks = [m for m in rows if m.side==side]
        summary[side] = {"scheduled":len(marks), "constructed":sum(m in attached.prices for m in marks),
                         "scenario_resolved":{s:sum(attached.prices[m][s]["resolved"]
                                                   for m in marks if m in attached.prices) for s in SCENARIOS},
                         "populations":{p:{"marks":sum(attached.labels[m][p] is True for m in marks),
                                           "windows":sum(w.population==p and w.members[0].side==side
                                                         for w in attached.opportunities)}
                                        for p in POPULATIONS}}
    if len(result["decisions"]) != 8 or len(summary) != 10:
        raise ValueError("final pattern-direction family incomplete")
    return summary


def run():
    dates, _ = market_inputs()
    ledger, freeze = frozen_causal(dates)
    frozen_encoding = canonical_bytes(ledger)
    attached, sources = admitted_archive(dates)
    result = evaluate(ledger,attached,dates)
    checked = audit(ledger,attached,result)
    if canonical_bytes(ledger) != frozen_encoding or freeze_inputs() != freeze["implementation"]:
        raise ValueError("attribution altered accepted causal ledger or implementation")
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10]
    root = ROOT/run_id
    if root.resolve() != root:
        raise ValueError("unexpected attribution output path")
    root.mkdir(parents=True,exist_ok=False)
    outputs = {
        "decision-table.json":{"decisions":result["decisions"],"recommendation":result["recommendation"]},
        "overlap.json":{"mark_overlap":result["mark_overlap"],"window_overlap":result["window_overlap"]},
        "source-and-denominator-audit.json":{"freeze":freeze,"sources":sources,"population":checked},
    }
    for name, payload in outputs.items():
        (root/name).write_bytes(canonical_bytes(payload))
    tape(root/"recognition-timing.jsonl.gz",(asdict_item(r) for r in result["recognition"]))
    manifest = {"stage":"archived_opportunity_attribution","status":"completed","run_id":run_id,
                "specification_sha256":SPEC_HASH, "dates":dates,
                "runner_sha256":digest((REPO/PREFIX/"src/opportunities/pattern_priority_attribution.py").read_bytes()),
                "outputs_sha256":{name:digest((root/name).read_bytes())
                                  for name in sorted((*outputs,"recognition-timing.jsonl.gz"))}}
    (root/"manifest.json").write_bytes(canonical_bytes(manifest))
    return root


def asdict_item(row):
    return json.loads(canonical_bytes(row))


if __name__ == "__main__":
    print(run())
