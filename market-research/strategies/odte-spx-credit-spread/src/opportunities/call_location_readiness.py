"""MR039 historical-only parity, exposure metadata and prospective design estimates."""
from collections import Counter
from datetime import datetime, timezone
import json
from uuid import uuid4

from call_location_confirmation import (CLOCKS, attach, causal_matches, date_support, describe,
                                        endpoint_estimates, exposure_status, features_at, fixed_paths, membership)
from call_location_power import plan
from context_signals.source import market_inputs
from location_admission import REPO, run_manifest
from morning.audit import SHARED_RESEARCH
from multi_horizon_source import MARKET_CODE, STUDY as MR028
from pattern_discovery.stats import BlockSummary
from phase1.data import clock
from phase1.pricing import git
from phase1.reporting import write_json
from post_entry_source import pinned
from practical_source import market_profile, rows
from risk_discovery_market import MARKET_CODE as MR020_CODE, STUDY as MR020
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import fingerprints, git_blob

BASE = "b5fb293f58f05dee11be5f0fe3dd79fa3a7ae210"
PREREG = "665588726888be752f12d078437d482a66060a6f"
CLOCK_CLARIFICATION = "a6a0a8a3d44467328c1c5c572b8fa58022f5900b"
TRACK_A = "1de04c3a77df2de0805e3343d015e70452f216f9"
REGISTRY_REV = "d7dec580399915af70f36dbe8376fccd6cffd381"
REGISTRY = "strategies/odte-spx-credit-spread/development/data-exposure-registry.md"
STUDY = "MR039-call-location-confirmation-readiness"
PREFIX = "market-research/strategies/odte-spx-credit-spread/studies/"
ROOT = SHARED_RESEARCH / STUDY / "runs"
SOURCE_REVISIONS = {MR020:"92eb916396836fad498484c12d62614fceeb8dad",
                    MR028:"2c75aead57ffe428f75e015e8aab3fa12e89b48f"}
SOURCES = {MR020:{"causal.jsonl.gz","risk.jsonl.gz"},
           MR028:{"causal.jsonl.gz","future-risk.jsonl.gz","matches.jsonl.gz","primary.json",
                  "source-reconciliation.json"}}
PARENTS = {
    MR020: "market-freeze.json",
    "MR021-session-location-chronological":"admission-freeze.json",
    MR028: "market-freeze.json",
    "MR029-call-location-slr-opportunity-formation":"confirmation-candidate.json",
    "MR030-sequential-opportunity-selection":"analysis-receipt.json",
    "MR031-market-condition-complementarity":"market-freeze.json",
    "MR032-dual-direction-location":"admission-freeze.json",
    "MR033-entry-risk-state":"analysis-receipt.json",
    "MR034-early-loss-control":"capability-freeze.json",
    "MR037-historical-valuation-archive":"stage-b-freeze.json",
    "MR038-profit-protection":"evaluation-receipt.json",
}
MR012 = "MR012-candidate-freeze-readiness"
CODE = ("call_location_confirmation.py","call_location_power.py","call_location_readiness.py")


def scope(dates):
    if (len(dates) != 148 or sorted(set(dates)) != dates or dates[0] != "2026-04-01"
            or dates[-1] != "2026-11-24"):
        raise ValueError("outside the 148 historically exposed dates")


def registered():
    if (git(REPO,"symbolic-ref","--short","HEAD") != "track-b/initialize-market-research"
            or git(REPO,"merge-base",CLOCK_CLARIFICATION,"HEAD") != CLOCK_CLARIFICATION):
        raise ValueError("MR039 preregistration is required")
    return digest(pinned(CLOCK_CLARIFICATION,PREFIX + STUDY + "/specification.md"))


def market_receipt(study, dates, parent_code):
    if study not in SOURCES:
        raise ValueError("no such permitted market study")
    relative = PREFIX+study+"/market-freeze.json"
    revision = SOURCE_REVISIONS[study]
    blob = pinned(BASE,relative)
    if pinned(revision,relative) != blob:
        raise ValueError("committed parent freeze was altered")
    rec = json.loads(blob)
    path_, manifest = run_manifest(SHARED_RESEARCH/study/"runs",rec,"market")
    if (manifest["dates"] != dates or manifest.get("option_outcomes_accessed",False)
            or (study == MR020 and not manifest.get("market_only"))
            or manifest.get("code") != {k:digest(git_blob(revision,k)) for k in fingerprints(parent_code)}):
        raise ValueError(f"source market lineage, scope or implementation differs: {study}")
    if rec.get("reproduction"):
        second, bm = run_manifest(SHARED_RESEARCH/study/"runs",rec["reproduction"],"market")
        if (path_ == second or bm["outputs_sha256"] != manifest["outputs_sha256"]
                or bm["dates"] != dates or bm["code"] != manifest["code"] or bm.get("option_outcomes_accessed",False)):
            raise ValueError("frozen market reproduction disagrees")
    return path_, manifest, rec["manifest_sha256"]


def market_read(study, source, name, stream=False):
    """Reject new roots and trade artifacts before the inherited verified read."""
    if name not in SOURCES.get(study,()):
        raise ValueError("only explicitly authorized market artifacts may be opened")
    root, manifest, _ = source
    if root.parent != SHARED_RESEARCH/study/"runs" or root.name != manifest["run_id"] or root.resolve() != root:
        raise ValueError("source must be the authenticated market-only run root")
    scope(manifest["dates"])
    return rows(root,manifest,name) if stream else json.loads(artifact(root,manifest,name))


def opened_profile(day, dates, audit):
    scope(dates)
    if day not in dates or day not in audit:
        raise ValueError("unopened session content is outside MR039")
    return market_profile(day,audit)


def metadata(dates):
    scope(dates)
    parents = {}
    for study, receipt in PARENTS.items():
        parents[study[:5]] = {name:digest(pinned(BASE,PREFIX+study+"/"+name)) for name in (receipt,"report.md")}
    parents["MR012"] = {name:digest(pinned(BASE,PREFIX+MR012+"/"+name)) for name in
                       ("observation-protocol.md","candidate-registry.json")}
    registry = git_blob(REGISTRY_REV,REGISTRY)
    if (git_blob(TRACK_A,REGISTRY) != registry or git(REPO,"merge-base",REGISTRY_REV,TRACK_A) != REGISTRY_REV):
        raise ValueError("Track A read-only pin disagrees")
    text = registry.decode("utf-8")
    sealed = ["2026-11-25","2026-11-27","2026-11-30","2026-12-01","2026-12-02","2026-12-03","2026-12-04"]
    if not all(s in text for s in sealed) or "**7 files**" not in text or "**146**" not in text:
        raise ValueError("Track A registry inventory text differs")
    audit = [{"day":d,"status":exposure_status(exposed=True,sealed=False,future=False,verified_nonexposure=False),
              "eligible":False,"evidence":"MR028 opened + Track A research" if d not in ("2026-04-01","2026-04-02")
              else "MR028 opened; Track A engine excluded this date"} for d in dates]
    audit += [{"day":d,"status":exposure_status(exposed=False,sealed=True,future=False,verified_nonexposure=False),
               "eligible":False,"evidence":"Track A sealed inventory; metadata only"} for d in sealed]
    return {"parents_at_track_b_base":parents,"track_a_ref":TRACK_A,"registry_revision":REGISTRY_REV,
            "registry_sha256":digest(registry),"verified_untouched_candidates":0,
            "counts":dict(Counter(r["status"] for r in audit)),
            "PROSPECTIVE_NOT_ENROLLED":{"enrolled":0,"dates_assigned":0},
            "EXPOSURE_UNKNOWN":{"count":None,"eligible":False,"note":"Unquantified records beyond the verified inventory and any undocumented external review."},
            "date_inventory":audit}


def compare_features(actual, original):
    direct = ("day","entry","nominal","spot","session_high","session_low","location","segment","core")
    return (all(actual[k] == original[k] for k in direct) and
            actual["opening_complete"] == bool(original["opening"]) and
            all(v == original["ranges"][h] for h,v in actual["ranges"].items()))


def historical():
    spec = registered()
    dates, audit = market_inputs()
    scope(dates)
    p20,p28 = (market_receipt(study,dates,code) for study,code in ((MR020,MR020_CODE),(MR028,MARKET_CODE)))
    one,two = (market_read(study,source,"causal.jsonl.gz",True) for study,source in ((MR020,p20),(MR028,p28)))
    calendar = [(d,t) for d in dates for t in CLOCKS]
    if any([(r["day"],r["nominal"]) for r in f] != calendar for f in (one,two)):
        raise ValueError("frozen mark identities differ")
    features, grids = [], {}
    for day in dates:
        grid, info = opened_profile(day,dates,audit)
        grids[day] = (grid,clock(info["session_close_et"]))
        features.extend(features_at(day,t,grid) for t in CLOCKS)
    for a,b,c in zip(features,one,two,strict=True):
        if not compare_features(a,b) or not compare_features(a,c):
            raise ValueError(f"original causal feature parity differs {a}: {b['opening']!r}")
    exposed,reference,pairs = causal_matches(features)
    pre_outcome_sha = digest(json.dumps(pairs,sort_keys=True,separators=(",",":")).encode())
    # No retrospective market tape is read until after the causal pairing is fixed.
    q20 = market_read(MR020,p20,"risk.jsonl.gz",True)
    q28 = market_read(MR028,p28,"future-risk.jsonl.gz",True)
    orig20 = {(r["day"],r["entry"]):r for r in q20 if r["side"]=="CALL"}
    orig28 = {(r["day"],r["entry"]):r for r in q28 if r["side"]=="CALL"}
    if len(orig20) != 3552 or orig20.keys() != orig28.keys():
        raise ValueError("frozen Call market path coverage differs")
    index, membership_rows = {}, []
    for feature in features:
        d,t = feature["day"],feature["entry"]
        old20,old28 = orig20[d,t],orig28[d,t]
        grid,close = grids[d]
        paths = fixed_paths(feature,grid,close)
        label = describe(paths)
        if (old20["paths"] != old28["paths"] or any(p != old20["paths"][h] for h,p in paths.items())
                or any(v != old28["label"][k] for k,v in label.items() if k != "later_anchor")):
            raise ValueError(f"frozen SPX horizon or SLR parity differs on {d}/{t}")
        index[d,t] = {"day":d,"entry":t,"label":label,"paths":paths}
        membership_rows.append(feature | {"membership":membership(feature,"C02")})
    links,unique,joined = attach(pairs,index)
    original_pairs = [r for r in market_read(MR028,p28,"matches.jsonl.gz",True) if r["condition"]=="C02"]
    if original_pairs != [{k:v for k,v in r.items() if k not in
                          ("slr_exposed","slr_reference","pair_delta")} for r in joined]:
        raise ValueError("matched identities, exact gaps or outcome support differ")
    estimates = endpoint_estimates(links,unique,BlockSummary(dates))
    old = market_read(MR028,p28,"primary.json")["C02"]
    for k,v in estimates.items():
        prior = old[k]
        if k == "E01":
            prior = {name:prior[name] for name in v}
        if v != prior:
            raise ValueError(f"exact C02 numeric parity differs for {k}")
    if (len(exposed),len(reference),len(pairs),estimates["E01"]["pairs"],estimates["E01"]["sessions"]) != (
            old["eligible_exposed"],old["eligible_reference"],old["matched"],237,81):
        raise ValueError("frozen C02 support census differs")
    daily = list(date_support(dates,features,index,joined))
    report = {"decision":"PASS","dates":len(dates),"causal_rows":len(features),"call_path_rows":len(index),
              "checked_primary_horizons_per_mark":4,"causal_pair_sha256_before_outcomes":pre_outcome_sha,
              "matched_before_support":len(pairs),"exposed_eligible":len(exposed),"reference_eligible":len(reference),
              "historical_holm_p":old["E01"]["holm_p"],"exact_statistics":estimates,
              "yield":{"forecast_population":"opened dates only", "known_location":sum(f["location"] is not None for f in features),
                       "feature_supported_marks":sum(r["causal_marks"] for r in daily),
                       "horizon_supported_marks":{h:sum(bool(r["paths"][h]) for r in index.values()) for h in ("15","30","60","120")},
                       "fully_supported_feature_and_outcome_marks":sum(r["complete_marks"] for r in daily),
                       "complete_opening_dates":sum(r["opening_complete"] for r in daily),
                       "quality_dates":sum(r["quality_date"] for r in daily),
                       "matched_before_support_dates":len({r["day"] for r in pairs})}}
    source = {"spec":spec,"MR020":p20[2],"MR028":p28[2],
              "source_reconciliation":market_read(MR028,p28,"source-reconciliation.json"),
              "historical_prices_only":True,"protected_reads":0,"economics_reads":0}
    return dates,daily,report,source,membership_rows,joined


def run():
    dates,daily,parity,source,members,pairs = historical()
    inventory = metadata(dates)
    power = plan(daily)
    root = ROOT/(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10])
    root.mkdir(parents=True,exist_ok=False)
    tables = {"parity.json":parity,"source-reconciliation.json":source,"exposure-inventory.json":inventory,
              "planning.json":power,"date-support.json":daily}
    for name,value in tables.items():
        write_json(root/name,value)
    tape(root/"causal-membership.jsonl.gz",members)
    tape(root/"matched-pairs.jsonl.gz",pairs)
    outputs = {n:digest((root/n).read_bytes()) for n in (*tables,"causal-membership.jsonl.gz","matched-pairs.jsonl.gz")}
    write_json(root/"manifest.json",{"status":"completed","stage":"readiness","dates":dates,"run_id":root.name,
                                   "code":fingerprints(CODE),"outputs_sha256":outputs})
    print(json.dumps({"stage":"readiness","run_id":root.name,
          "manifest_sha256":digest((root/"manifest.json").read_bytes()),"outputs_sha256":outputs}),flush=True)


if __name__ == "__main__":
    run()
