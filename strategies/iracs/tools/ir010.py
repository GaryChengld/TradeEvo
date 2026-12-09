"""Owner-gated IR010 historical runner. Template mode has no data access."""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys

from iracs.artifacts import canonical, publish, read_verified, sha, strict_json
from iracs.calendar import CLOCKS, Session, authorized_calendar
from iracs.census_contract import configuration, delay_configuration, forecast_configuration, validation_configuration
from iracs.data import PRIMARY, extract_raw, validate
from iracs.runtime import preflight
from iracs.storage_recovery import native_storage, private_directory, _private_receipt
from iracs.validation_run import CensusReplay, CONDITIONS, evaluate_run, walk
from ir009_s01 import authenticated_payload, canonical_bytes, checked_directory
from support_review import ROOT

FROZEN = "50310301ff3f57de6e7840e4f9de0aeed423b39b28fc42e58802a732844440d8"
RUN = "IR010-001"
TASK = "IR010"
SCHEMA = "IRACS-OWNER-IR010-EXECUTION-0.1"
AUTH_STATUS = "OWNER_AUTHORIZED"
REFERENCE = {"C1":"R0_REF","C2":"R1_R0","C3":"R2_R1","C4":"REF_REFALL","ALL":"ALL"}
REVIEW_DIR = ROOT/"research/IR009-risk-prediction-validation-protocol"


def pinned(path, expected):
    payload = canonical_bytes(path)
    if sha(payload)!=expected:
        raise ValueError(f"pinned input differs: {path.name}")
    return payload


def config():
    frozen = strict_json(pinned(ROOT/"config/ir010-execution.json",FROZEN))
    paths = {"protocol_sha256":"validation-protocol.md","criteria_sha256":"statistical-acceptance-criteria.md",
             "amendment_sha256":"amendment-001.md"}
    for name,path in paths.items():
        pinned(REVIEW_DIR/path,frozen[name])
    if frozen["run_id"]!=RUN or tuple(frozen["conditions"])!=CONDITIONS or len(CLOCKS)!=frozen["clocks_per_date"]:
        raise ValueError("registered execution shape differs")
    return frozen


def sha_commit(value):
    if len(value)!=40 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("expected an exact implementation commit")
    return value


def receipt(frozen, commit, status):
    return {"schema":SCHEMA,"status":status,"task":TASK,"run_id":RUN,"implementation_commit":sha_commit(commit),
            "scope":"IR010-PINNED-UNDERLYING-RISK-ONLY-0.1","configuration_sha256":FROZEN,
            "protocol_sha256":frozen["protocol_sha256"],"criteria_sha256":frozen["criteria_sha256"],
            "amendment_sha256":frozen["amendment_sha256"],"source_manifest_sha256":frozen["source_manifest_sha256"],
            "source_root":frozen["source_root"],"artifact_root":frozen["artifact_root"],
            "census_seals":{tag:c["seal"] for tag,c in frozen["censuses"].items()}}


def checkout():
    def git(*args):
        command = ["git","--no-optional-locks","-c","core.autocrlf=true","-C",str(ROOT.parents[1]),*args]
        return subprocess.check_output(command,text=True).strip()
    if git("symbolic-ref","--short","HEAD")!="strategy/iracs" or git("status","--porcelain"):
        raise PermissionError("IR010 requires a clean strategy/iracs checkout")
    return git("rev-parse","HEAD")


def authorize(frozen, commit, root, expected):
    authorization = private_directory(root/"authorization")
    path = authorization/(RUN+".json")
    supplied = _private_receipt(path,path,expected)
    if supplied!=receipt(frozen,commit,AUTH_STATUS) or path.read_bytes()!=canonical(supplied):
        raise PermissionError("owner receipt does not authorize this exact frozen IR010 checkout")
    return supplied


def preflight_inputs(root, frozen):
    calendar = authorized_calendar(ROOT/"config/authorized-calendar.json")
    manifest = strict_json(pinned(ROOT/"config/ir009-s01-source-manifest.json",frozen["source_manifest_sha256"]))
    entries = manifest["sessions"]
    if len(calendar)!=frozen["dates"] or [r["date"] for r in entries]!=list(calendar):
        raise ValueError("source calendar differs")
    if any(r["filename"]!=r["date"]+".json" or r["open_et"]!="09:30" for r in entries):
        raise ValueError("source identity or schedule differs")
    matching = {"PRIMARY":configuration(),"DELAY5":delay_configuration()}
    predictions = {"PRIMARY":forecast_configuration(validation_configuration()),
                   "DELAY5":forecast_configuration(delay_configuration())}
    journals = {}
    populations = {}
    for tag,definition in frozen["censuses"].items():
        if (sha(canonical(matching[tag]))!=definition["matching"]
                or sha(canonical(predictions[tag]))!=definition["predictions"]):
            raise ValueError("effective configuration changed")
        path = private_directory(root/"runs"/definition["run_id"])
        evidence = private_directory(root/"recovery"/definition["run_id"])
        seal = strict_json(pinned(evidence/"completion-inventory.json",definition["seal"]))
        journal = CensusReplay(path/"journal",calendar,matching[tag],definition["contract"],definition["scope"],
                               source_manifest=frozen["source_manifest_sha256"],sealed_run=path,
                               inventory=seal,seal=definition["seal"],tip=definition["tip"])
        journals[tag] = journal
        if tag=="PRIMARY":
            report = strict_json(pinned(evidence/"ir009-primary-support-review.json",definition["support_review"]))
        else:
            ready, rows = read_verified(path/"summary",definition["support_review"],"IRACS-DELAY5-SUPPORT-REVIEW-0.1",
                                        key_fields=("run_id",))
            if ready["lineage"]!=journal.lineage:
                raise ValueError("delay support lineage differs")
            (report,) = rows
        if report["tip"]!=definition["tip"]:
            raise ValueError("support review tip differs")
        populations[tag] = report["cells"]
    return entries,journals,predictions,populations


def verify_population(frozen, populations, condition, observed):
    tag,limit = condition.split("_")
    source = {c["family"]:c for c in populations[tag] if c["pool"]=="SHARED" and c["limit"]==limit}
    for family,name in REFERENCE.items():
        results = observed["all"] if family=="ALL" else observed["comparisons"][family]
        expected = source[name]
        for floor in ("six_clock","any_clock"):
            want = expected[floor]
            actual = results[floor]
            target = (want["dates"],want["clocks"],want["periods"]["JUL_SEP"]["dates"],want["periods"]["OCT_NOV"]["dates"])
            if tuple(actual[k] for k in ("dates","clocks","july_dates","october_dates"))!=target:
                raise ValueError(f"realized completeness differs from sealed support review: {condition}/{family}/{floor}")
        blocked = condition+"/"+family in frozen["unsupported"]
        actual = results["six_clock"]
        if (family=="ALL" and blocked==actual["floor_met"]) or (
                family!="ALL" and blocked!=(actual["reason"]=="INSUFFICIENT_SUPPORT")):
            raise ValueError("unexpected frozen support disposition")


@contextmanager
def run_lock(run):
    import fcntl
    path = run/".run.lock"
    with os.fdopen(os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600),"r+") as stream:
        fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--authorization-sha256")
    mode.add_argument("--receipt-template",metavar="IMPLEMENTATION_COMMIT")
    args = parser.parse_args()
    frozen = config()
    if args.receipt_template:
        sys.stdout.buffer.write(canonical(receipt(frozen,args.receipt_template,"OWNER_AUTHORIZATION_REQUIRED")))
        return
    os.umask(0o077)
    commit = checkout()
    root = Path(frozen["artifact_root"])
    # No census or source root is opened before this independent owner gate.
    authorize(frozen,commit,root,args.authorization_sha256)
    preflight()
    native_storage(root)
    entries,journals,predictions,populations = preflight_inputs(root,frozen)
    sessions = tuple(Session(row["date"],row["close_minute"]) for row in entries)
    by_day = {r["date"]:r for r in entries}
    run = private_directory(root/"runs"/RUN,create=True)
    source = checked_directory(frozen["source_root"],os.R_OK)
    with run_lock(run):
        audit = {"schema":"IRACS-IR010-PREFLIGHT-0.1","run_id":RUN,"authorization":args.authorization_sha256,
                 "execution":FROZEN,"commit":commit}
        publish(run/"preflight",[audit],schema=audit["schema"],key_fields=("run_id",),lineage={"commit":commit})
        descriptor = os.open(source,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            def approved_source(session):
                entry = by_day[session.day]
                payload = authenticated_payload(descriptor,entry,tuple(by_day))
                bars,vix = extract_raw(payload)
                return validate(session,session.close,bars,vix,PRIMARY),entry["sha256"]
            ledgers, summary, identity = walk(run,journals,predictions,sessions,approved_source)
        finally:
            os.close(descriptor)
        check = lambda condition,result: verify_population(frozen,populations,condition,result)
        print(evaluate_run(run,ledgers,identity,summary,check_population=check))


if __name__=="__main__":
    main()
