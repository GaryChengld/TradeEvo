"""Authenticated, stage-separated sources and artifact receipts for MR017."""

from datetime import datetime, timezone
from gzip import decompress
from uuid import uuid4
import json
import re

from displacement_source import DICT, FEATURE_RECEIPT, MARKET_FINDINGS, MARKET_RECEIPT, frozen as mr016_frozen, parents
from morning.audit import SHARED_RESEARCH, opened_file
from phase1.pricing import git
from phase1.reporting import write_json
from post_open.source import RUN_ID, read_bytes
from realistic_exit.source import OUTPUT as POLICY_ROOT
from run_morning import REPO
from run_mr009 import MANIFEST_HASHES, POLICY_RUN
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import file_blob, git_blob

REFERENCE = "ed1e44f4fd87ae2e1a134d989400d97d1d72baa3"
PREREG = "66906fa4112b925568aa314ae92f759b52276d2a"
STUDY = "MR017-put-displacement-chronological"
REL = "market-research/strategies/odte-spx-credit-spread/studies/" + STUDY
SPEC = REL + "/specification.md"
ENTRY_FILE = REL + "/admission-freeze.json"
OUT = SHARED_RESEARCH / STUDY / "runs"
BRANCH = "track-b/initialize-market-research"
SCENARIOS = ("baseline", "conservative")
SPREADS = ("d10w10", "d10w5", "d20w10")
POLICY = "credit70-stop100-deadline1500"
SIDES = ("PUT", "CALL")
BOOKS = ("A", "B", "E01")
DECODER = json.JSONDecoder()
TOKENS = re.compile(r'"(?:[^"\\]|\\.)*"|[{}\[\]]', re.S)
VALUE = re.compile(r'[^,}\]\s]+')


def preregistered():
    if (git(REPO,"symbolic-ref","--short","HEAD")!=BRANCH or
            git(REPO,"merge-base",PREREG,"HEAD")!=PREREG):
        raise ValueError("MR017 requires its registered branch")
    blob=git_blob(PREREG,SPEC)
    if blob!=file_blob(SPEC):
        raise ValueError("MR017 preregistration differs")
    return digest(blob)


def result_run(stage, meta, tables, streams, render=None):
    code=preregistered()
    name=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10]
    root=OUT/name
    if root.resolve()!=root:
        raise ValueError("unexpected MR017 output location")
    root.mkdir(parents=True,exist_ok=False)
    print(f"{stage} run {name}",flush=True)
    manifest=dict(meta,stage=stage,run_id=name,spec_sha256=code,preregistration=PREREG,
                  software_revision=git(REPO,"rev-parse","HEAD"),status="started")
    try:
        for path,value in tables.items():
            write_json(root/path,value)
        for path,rows in streams.items():
            tape(root/path,rows)
        charts=render(root) if render else []
        manifest.update(status="completed",outputs_sha256={
            p:digest(read_bytes(root/p)) for p in (*tables,*streams,*charts)})
    except BaseException as error:
        manifest.update(status="failed",error=str(error))
        raise
    finally:
        write_json(root/"manifest.json",manifest)
    return root


def verify_manifest(receipt, stage):
    if receipt["stage"]!=stage or not RUN_ID.fullmatch(receipt["run_id"]):
        raise ValueError("unexpected MR017 receipt")
    root=OUT/receipt["run_id"]
    raw=read_bytes(root/"manifest.json")
    manifest=json.loads(raw)
    if (digest(raw)!=receipt["manifest_sha256"] or manifest["stage"]!=stage or manifest["run_id"]!=root.name
            or manifest["status"]!="completed" or manifest["spec_sha256"]!=preregistered()
            or manifest["outputs_sha256"]!=receipt["outputs_sha256"]):
        raise ValueError("MR017 manifest differs")
    for name in manifest["outputs_sha256"]:
        artifact(root,manifest,name)
    return root,manifest


def entry_guard():
    commit=git(REPO,"log","-1","--format=%H","--",ENTRY_FILE)
    if not commit or git(REPO,"merge-base",PREREG,commit)!=PREREG:
        raise ValueError("commit the MR017 entry freeze before opening archived outcomes")
    blob=git_blob(commit,ENTRY_FILE)
    if blob!=file_blob(ENTRY_FILE):
        raise ValueError("working receipt differs from committed entry artifact")
    source,manifest=verify_manifest(json.loads(blob),"causal_admissions")
    if manifest["admission_outcome_fields_loaded"] or manifest["preregistration"]!=PREREG:
        raise ValueError("entry stage provenance differs")
    for path,expected in manifest["source_sha256"].items():
        if digest(file_blob(path))!=expected or digest(git_blob(commit,path))!=expected:
            raise ValueError(f"entry code differs from frozen source: {path}")
    return source,manifest,commit


def market_features():
    return mr016_frozen(FEATURE_RECEIPT,"features",(DICT,))


def market_outcomes():
    return mr016_frozen(MARKET_RECEIPT,"market_only",(MARKET_FINDINGS,))


def policy_archive(dates):
    root=POLICY_ROOT/"runs"/POLICY_RUN
    raw=read_bytes(root/"replay-manifest.json")
    manifest=json.loads(raw)
    if (digest(raw)!=MANIFEST_HASHES["mr006_s01"] or manifest["run_id"]!=POLICY_RUN
            or manifest["study"]!="MR006-S01" or manifest["status"]!="completed"
            or manifest["opened_dates"]!=dates or sorted(manifest["dates"])!=dates):
        raise ValueError("MR006-S01 opened archive differs")
    return root,manifest,digest(raw)


def replay_day(root,manifest,day):
    if day not in manifest["opened_dates"]:
        raise ValueError("unopened replay date")
    blob=read_bytes(opened_file(root,"replay-days",day,".jsonl.gz"))
    if digest(blob)!=manifest["dates"][day]["sha256"]:
        raise ValueError("MR006-S01 replay day differs")
    return blob


def space(txt,pos):
    while txt[pos].isspace():
        pos+=1
    return pos


def end_value(txt,pos):
    """Find the structural end of a JSON value without decoding the value."""
    start=txt[pos]
    if start in "[{":
        depth=0
        for token in TOKENS.finditer(txt,pos):
            symbol=token[0]
            if symbol in ("[","{"):
                depth+=1
            elif symbol in ("]","}"):
                depth-=1
                if depth==0:
                    return token.end()
        raise ValueError("unterminated archive container")
    if start=='"':
        return TOKENS.match(txt,pos).end()
    token=VALUE.match(txt,pos)
    if not token:
        raise ValueError("invalid archive scalar")
    return token.end()


def properties(txt,pos,allowed):
    if txt[pos]!="{":
        raise ValueError("expected an archive object")
    pos=space(txt,pos+1)
    while txt[pos]!="}":
        name,stop=DECODER.raw_decode(txt,pos)
        colon=space(txt,stop)
        if txt[colon]!=":":
            raise ValueError("archive property has no delimiter")
        origin=space(txt,colon+1)
        end=end_value(txt,origin)
        if name in allowed:
            yield name,origin
        pos=space(txt,end)
        if txt[pos]=="}":
            break
        if txt[pos]!=",":
            raise ValueError("invalid archive object delimiter")
        pos=space(txt,pos+1)


def array_items(txt,pos):
    if txt[pos]!="[":
        raise ValueError("expected an archive array")
    pos=space(txt,pos+1)
    while txt[pos]!="]":
        yield pos
        pos=space(txt,end_value(txt,pos))
        if txt[pos]=="]":
            break
        if txt[pos]!=",":
            raise ValueError("invalid archive array delimiter")
        pos=space(txt,pos+1)


def scalar_members(txt, members):
    result={}
    for name,pos in members:
        if name in result or txt[pos] in "[{":
            raise ValueError("entry quote projection can only decode unique scalar fields")
        result[name]=DECODER.raw_decode(txt,pos)[0]
    return result


def quote_projection(blob):
    """Read only selected entry scalars from mixed replay containers."""
    txt=decompress(blob).decode("utf-8")
    origin,= (pos for _,pos in properties(txt,space(txt,0),{"candidates"}))
    fields={"date","entry_second","side","spread","width","spot","short","long","policy","policy_key","candidate_id"}
    for pos in array_items(txt,origin):
        fields_={name:start for name,start in properties(txt,pos,fields|{"clocks"})}
        values=scalar_members(txt,((name,start) for name,start in fields_.items() if name in fields))
        if values["policy_key"]!="D":
            continue
        clock0,=(p for _,p in properties(txt,fields_["clocks"],{"0"}))
        entry={}
        for k,start in properties(txt,clock0,{"vix",*SCENARIOS}):
            if k=="vix":
                entry[k]=scalar_members(txt,[(k,start)])[k]
            else:
                entry[k]=scalar_members(txt,properties(txt,start,{"credit_points"}))
        if set(values)!=fields or set(entry)!={"vix",*SCENARIOS} or any(set(entry[k])!={"credit_points"} for k in SCENARIOS):
            raise ValueError("archive is missing a required entry scalar")
        yield values|{"clocks":{"0":entry}}
