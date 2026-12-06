"""Authenticated MR018 input linkage and immutable external artifact writer."""

from collections import defaultdict
from datetime import datetime, timezone
from uuid import uuid4
import json

from chronological_payoff import archives
from chronological_source import BOOKS, SCENARIOS, SPREADS, entry_guard, market_features, market_outcomes, verify_manifest
from context_signals.source import market_inputs, profile
from displacement_source import keyed, parents
from morning.audit import SOURCE, SHARED_RESEARCH, opened_file
from morning.replay import at_clock
from pattern_discovery.sources import decode_gzip
from phase1.pricing import git
from phase1.reporting import write_json
from post_open.source import read_bytes
from run_morning import REPO
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import file_blob, fingerprints, git_blob

REF="c80f917c6a2f10524e4ddc6b2d02febd2fa0b1e7"
PREREG="fc0099a5c9757565e5ae7611c250dcce3d673d13"
STUDY="MR018-put-timing-payoff-diagnosis"
STRATEGY="market-research/strategies/odte-spx-credit-spread"
REL=STRATEGY+"/studies/"+STUDY
SPEC=REL+"/specification.md"
ROOT=SHARED_RESEARCH/STUDY/"runs"
MR017=STRATEGY+"/studies/MR017-put-displacement-chronological"
BRANCH="track-b/initialize-market-research"


def registered():
    if (git(REPO,"symbolic-ref","--short","HEAD")!=BRANCH or git(REPO,"merge-base",PREREG,"HEAD")!=PREREG):
        raise ValueError("expected the preregistered MR018 branch")
    blob=git_blob(PREREG,SPEC)
    if file_blob(SPEC)!=blob:
        raise ValueError("the MR018 specification differs from its preregistration")
    return digest(blob)


def rows(root,meta,name):
    return decode_gzip(artifact(root,meta,name))


def table(root,meta,name):
    return json.loads(artifact(root,meta,name))


def mark_path(row,quote):
    if any(row[k]!=quote[j] for k,j in (("date","date"),("entry_second","entry_second"),
                                       ("direction","side"),("spread_id","spread"),("width","width"))):
        raise ValueError("archived candidate tuple differs")
    if any(row.get(k)!=quote[j] for k,j in (("entry_spx","spot"),("short_strike","short"),("long_strike","long"))):
        return {"status":"unmatched_geometry_or_spot","marks":{}}
    values={at_clock(a):v for a,v,_ in row.get("path",[])}
    if not values:
        return {"status":"not_archived","marks":{}}
    if len(values)!=len(row["path"]) or sorted(values)!=list(values) or next(iter(values))!=quote["entry_second"]:
        raise ValueError("archived model path has an invalid entry clock")
    if next(iter(values.values()))!=row["model_entry_credit_points"]:
        raise ValueError("archived raw credit and path entry differ")
    return {"status":"exact","marks":values}


def load():
    registered()
    er,em,entry_commit=entry_guard()
    pay_receipt=dict(json.loads(git_blob(REF,MR017+"/payoff-receipt.json")))
    pr,pm=verify_manifest(pay_receipt,"archived_payoffs")
    if pm["entry_freeze"]!=entry_commit or pm["entry_run"]!=er.name:
        raise ValueError("MR017 entry/outcome lineage differs")
    fr,fm,fcommit=market_features()
    mr,mm,mcommit=market_outcomes()
    mp,mpm,mr015_commit,parent_rows=parents()
    dates=em["dates"]
    if dates!=pm["dates"] or dates!=fm["dates"] or dates!=mm["dates"] or len(dates)!=148:
        raise ValueError("frozen schedules differ")
    features=keyed(rows(fr,fm,"causal-features.jsonl.gz"))
    forward=keyed(rows(mr,mm,"market-risk.jsonl.gz"),("day","entry","side"))
    quotes=keyed(rows(er,em,"entry-quotes.jsonl.gz"),("date","entry_second","side","spread"))
    signals=keyed(rows(er,em,"market-signals.jsonl.gz"))
    entry=keyed(rows(er,em,"book-admissions.jsonl.gz"),("day","book","spread","pricing"))
    books=keyed(rows(pr,pm,"daily-books.jsonl.gz"),("day","book","spread","pricing"))
    if (len(features),len(forward),len(quotes),len(entry),len(books))!=(3552,7104,21312,2664,2664):
        raise ValueError("unexpected MR018 universe")
    if signals.keys()!=features.keys() or books.keys()!=entry.keys():
        raise ValueError("frozen decision or book-day key mismatch")
    system={}
    for key,r in books.items():
        if any(r[k]!=v for k,v in entry[key].items()):
            raise ValueError("original admission record changed")
        a=r["admission"]
        if a:
            ident=(r["day"],a["entry"],"PUT",r["spread"])
            system[ident]=quotes[ident]
            if a["candidate_id"]!=quotes[ident]["candidate_id"]:
                raise ValueError("selected quote ID changed")
    reference_times={(r["day"],r["admission"]["entry"],r["admission"]["spot"])
                     for r in books.values() if r["book"]=="E01" and r["spread"]=="d10w10"
                     and r["pricing"]=="baseline" and r["admission"]}
    if len(reference_times)!=124:
        raise ValueError("MR017 E01 admission count differs")
    for spread in SPREADS:
        for pricing in SCENARIOS:
            keys={(r["day"],r["admission"]["entry"],r["admission"]["spot"]) for r in books.values()
                  if (r["book"],r["spread"],r["pricing"])==("E01",spread,pricing) and r["admission"]}
            if keys!=reference_times:
                raise ValueError("E01 exact timestamp/spot parity differs")
    events,labels,windows,zones,profiles,closes,lineage=archives(features,quotes,dates,em)
    paired=rows(pr,pm,"paired-days.jsonl.gz")
    missed=rows(pr,pm,"missed-windows.jsonl.gz")
    frozen_verdict=table(pr,pm,"verdict.json")
    if frozen_verdict["verdict"]!="Not Practically Supported":
        raise ValueError("MR017 verdict drift")
    accepted,attestation=market_inputs()
    if dates!=accepted:
        raise ValueError("MR001 generated archive schedule differs")
    spx={}
    paths={}
    original={}
    by_date=defaultdict(dict)
    for (day,entry_time,side,spread),q in system.items():
        by_date[day][entry_time,side,spread]=q
    for day in dates:
        grid,inventory=profile(day,attestation[day])
        spx[day]=grid
        original[day]=inventory["session_close_et"]
        blob=read_bytes(opened_file(SOURCE,"candidates",day,".jsonl.gz"))
        if digest(blob)!=attestation[day]["candidates_sha256"]:
            raise ValueError(f"archived MR001 candidate path changed {day}")
        store={}
        for row in decode_gzip(blob):
            ident=(row["entry_second"],row["direction"],row["spread_id"])
            if ident in by_date[day]:
                if ident in store:
                    raise ValueError("duplicate archived path")
                store[ident]=mark_path(row,by_date[day][ident])
        for ident in by_date[day]:
            paths[day,*ident]=store.get(ident,{"status":"not_archived","marks":{}})
    evidence={"dates":dates,"mr017_entry":er.name,"mr017_entries_sha256":em["outputs_sha256"],
              "mr017_payoff":pr.name,"mr017_payoff_sha256":pay_receipt["manifest_sha256"],
              "mr017_payoff_outputs_sha256":pm["outputs_sha256"],
              "mr016_feature_freeze":fcommit,"mr016_features_sha256":fm["outputs_sha256"],
              "mr016_market_freeze":mcommit,"mr016_risk_sha256":mm["outputs_sha256"],
              "mr015_feature_freeze":mr015_commit,"mr015_atlas_observations_sha256":mpm["outputs_sha256"]["atlas-observations.jsonl.gz"],
              "mr001_candidates_sha256":{d:attestation[d]["candidates_sha256"] for d in dates},
              "prior_archive":lineage,"prior_verdict":frozen_verdict["verdict"]}
    return {"dates":dates,"features":features,"forward":forward,"quotes":quotes,"signals":signals,
            "entry":entry,"books":books,"events":events,"labels":labels,"windows":windows,"zones":zones,
            "profiles":profiles,"closes":closes,"paired":paired,"missed":missed,"spx":spx,"raw_paths":paths,
            "prior_books":table(pr,pm,"books.json"),"evidence":evidence}


def write_run(meta,tables,tapes,render):
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10]
    root=ROOT/stamp
    if root.resolve()!=root:
        raise ValueError("MR018 output path differs")
    root.mkdir(parents=True,exist_ok=False)
    print(f"diagnosis run {stamp}",flush=True)
    manifest=dict(meta,stage="diagnosis",run_id=stamp,status="started",preregistration=PREREG,
                  specification_sha256=registered(),source_revision=git(REPO,"rev-parse","HEAD"))
    try:
        for n,data in tables.items():
            write_json(root/n,data)
        for n,data in tapes.items():
            tape(root/n,data)
        atlas=render(root)
        manifest.update(status="completed",outputs_sha256={name:digest(read_bytes(root/name)) for name in (*tables,*tapes,*atlas)})
    except BaseException as error:
        manifest.update(status="failed",error=str(error))
        raise
    finally:
        write_json(root/"manifest.json",manifest)
    return root
