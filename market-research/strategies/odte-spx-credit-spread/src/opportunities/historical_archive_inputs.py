"""Authenticate the inherited historical archive scope. No valuation generator is called."""
from collections import Counter
from datetime import date
import json

from archive_readiness_source import MR027, MR032, MR034, parent, verify_receipt
from context_signals.source import market_inputs
from dual_location_admission import position_key
from early_loss_source import parent as stage_parent
from morning.audit import SHARED_RESEARCH
from location_admission import PC_REL, REPO, run_manifest
from phase1.pricing import git
from post_entry_source import pinned
from practical_source import rows
from pricing_sensitivity_source import REL as MR026, archive25, frozen
from pricing_sensitivity_support import phase_parameters
from run_mr013_market import artifact, digest
from unconstrained_source import prior_payoff, verified
from valuation_reconstruction_audit import raw_source

BASE = "dc422ac8a2349ed2628a68a881f07fd3c41df8e1"
PREREG = "9030b03f90418ad1bd8be877b5ae10ae86913254"
REL = PC_REL.rsplit("/", 1)[0] + "/MR037-historical-valuation-archive"
STUDY = REL.rsplit("/", 1)[1]
ROOT = SHARED_RESEARCH / STUDY / "runs"
PHYSICAL = {"MR019": "model-valuation-paths.jsonl.gz", "MR019-S01": "new-valuation-paths.jsonl.gz"}
PILOT_INPUTS = REL + "/source-freeze.json"


def calendar(manifest):
    dates = manifest["dates"]
    if len(dates) != 148 or dates != sorted(set(dates)) or dates[0] != "2026-04-01" or dates[-1] != "2026-11-24":
        raise ValueError("authorized historical calendar differs")
    return dates


def source_bundle():
    if git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research":
        raise ValueError("use the authorized Track B branch")
    if git(REPO, "merge-base", PREREG, "HEAD") != PREREG:
        raise ValueError("commit the transformation contract before reading input sources")
    old, om, _ = prior_payoff()
    new, nm = verified(json.loads(pinned(BASE, PC_REL + "/revaluation-receipt.json")), "revaluation")
    cap, cm = parent(MR027, "support-freeze.json")
    admission, am = parent(MR032, "admission-freeze.json")
    checkpoint, cpm = parent(MR034, "capability-freeze.json")
    missing, mm, _ = verify_receipt("historical", "historical-capability-freeze.json")
    dates = calendar(am)
    auth_dates, allowed = market_inputs()
    phase, settings, phase_hash = phase_parameters()
    support, sm, _ = frozen()
    if any(calendar(m) != dates for m in (om, nm, cm, cpm, mm, sm)) or auth_dates != dates:
        raise ValueError("authorized parent schedule mismatch")
    replay_receipt = json.loads(pinned(BASE, REL.rsplit("/", 1)[0] +
                                      "/MR036-valuation-archive-writer/verification-receipt.json"))
    if (len(replay_receipt["gates"]) != 10
            or not all(v.startswith("PASS") for v in replay_receipt["gates"].values())):
        raise ValueError("unverified archive writer")
    inputs = {"MR019": (old, om), "MR019-S01": (new, nm), "MR027": (cap, cm), "MR032": (admission, am),
              "MR034": (checkpoint, cpm), "MR035": (missing, mm), "MR026": (support, sm)}
    hashes = {key: {"manifest": digest((path / "manifest.json").read_bytes()), "run": path.name,
                    "outputs": {n: sha for n,sha in m["outputs_sha256"].items() if not n.startswith("atlas/")}}
              for key,(path,m) in inputs.items()}
    hashes["phase"] = phase_hash
    hashes["MR036"] = replay_receipt["deterministicHashes"]
    return dates, allowed, inputs, phase, settings, hashes


def outcome_sources(dates):
    """Retrospective reference loader, called only after replay finishes."""
    _, market, life, lm = archive25()
    evaluation, em = stage_parent(MR032, "analysis-receipt.json", "evaluation")
    if dates != calendar(lm) or dates != calendar(market) or dates != calendar(em):
        raise ValueError("historical outcome calendar differs")
    return (life, lm), (evaluation, em)


def load_scope(scope, dates, inputs):
    schedule = [r for r in rows(*inputs["MR032"], "admission-ledger.jsonl.gz") if r["book"] == "D01"]
    if [r["day"] for r in schedule] != dates:
        raise ValueError("pilot schedule differs")
    admissions = {r["day"]: position_key(r) for r in schedule}
    d01 = {a[2] for a in admissions.values() if a}
    if Counter(a[1] for a in admissions.values() if a) != {"PUT": 59, "CALL": 84} or len(d01) != 143:
        raise ValueError("pilot population differs")
    cap = {r["id"]: r for r in rows(*inputs["MR027"], "capability-ledger.jsonl.gz")
           if scope == "B" or r["id"] in d01}
    construction = {r["position"]["position_id"]:r for r in rows(*inputs["MR019-S01"], "positions.jsonl.gz")
                    if r["position"]["position_id"] in cap}
    if construction.keys() != cap.keys() or any(cap[i]["geometry"] != r["position"] for i,r in construction.items()):
        raise ValueError("frozen PCV2 geometry differs")
    if any(cap[a[2]]["day"] != d or (cap[a[2]]["entry"],cap[a[2]]["side"]) != a[:2]
           for d,a in admissions.items() if a):
        raise ValueError("frozen D01 identity differs")
    if any(v["day"] not in dates for v in cap.values()) or (
            scope == "B" and Counter(v["side"] for v in cap.values()) != {"PUT":2827,"CALL":2368}):
        raise ValueError("unexpected PCV2 population")
    pilot = {r["id"] for r in rows(*inputs["MR034"], "checkpoint-support.jsonl.gz")}
    if pilot != d01:
        raise ValueError("MR034 retained cohort differs")
    reused = {r["value_source_position"] for r in construction.values() if r["value_source_position"]}
    geometry = {r["position"]["position_id"]:r for r in rows(*inputs["MR019"], "revalued-positions.jsonl.gz")
                if r["position"]["position_id"] in reused}
    previous = {(r["position_id"],):r for r in rows(*inputs["MR019"], PHYSICAL["MR019"])
                if r["position_id"] in reused}
    fresh = {(r["position_id"],):r for r in rows(*inputs["MR019-S01"], PHYSICAL["MR019-S01"])
             if r["position_id"] in cap}
    paths = {}
    for i,r in construction.items():
        study, parent_id, raw = raw_source(r, previous, fresh, geometry)
        caps = cap[i]
        if (study, parent_id) != (caps["source"], caps["source_id"]) or (
                [v[0] for v in raw] != caps["raw_clocks"]
                or [v[0] for v in raw if v[3] is not None] != caps["raw_interval_clocks"]):
            raise ValueError("exact raw-path identity or support differs")
        paths[i] = study, parent_id, raw
    return admissions, cap, paths


def committed_source_freeze(hashes):
    revision = git(REPO, "log", "-1", "--format=%H", "--", PILOT_INPUTS)
    if not revision or json.loads(pinned(revision, PILOT_INPUTS)) != hashes:
        raise ValueError("commit an exact source freeze before transforming")


def stage_a_gate():
    """Check the committed PASS receipt before full-scope orbit or output creation."""
    file = REL + "/stage-a-freeze.json"
    rev = git(REPO, "log", "-1", "--format=%H", "--", file)
    if not rev or git(REPO, "merge-base", PREREG, rev) != PREREG:
        raise ValueError("Stage B requires a committed independent Stage A PASS")
    receipt = json.loads(pinned(rev, file))
    expected = {f"G{i:02d}" for i in range(1,9)}
    if (set(receipt["gates"]) != expected or set(receipt["gates"].values()) != {"PASS"}
            or receipt["decision"] != "PASS" or not receipt["test_suite_passed"]):
        raise ValueError("Stage B blocked by the Stage A parity gate")
    roots = []
    for key in ("primary", "reproduction"):
        path, m = run_manifest(ROOT, receipt[key], "pilot")
        if m["deterministic_gates"] != {k:"PASS" for k in expected - {"G08"}}:
            raise ValueError("Stage A manifest does not permit progression")
        for name in m["outputs_sha256"]:
            artifact(path,m,name)
        roots.append((path,m))
    if roots[0][0] == roots[1][0] or roots[0][1]["outputs_sha256"] != roots[1][1]["outputs_sha256"]:
        raise ValueError("Stage A proof does not reproduce")
    return roots[0][0]
