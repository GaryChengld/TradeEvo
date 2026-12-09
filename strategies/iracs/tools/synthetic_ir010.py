"""Build invented census artifacts, then exercise the exact IR010 replay."""
import argparse
from datetime import date, timedelta
import os
from pathlib import Path

from iracs.artifacts import canonical, publish, read_verified, sha
from iracs.calendar import CLOCKS, Session, clock_text
from iracs.census_contract import AVAILABILITY, delay_configuration, forecast_configuration, validation_configuration
from iracs.data import DELAY, PRIMARY, validate
from iracs.features import build
from iracs.matching import PROFILES
from iracs.pipeline import decide_session
from iracs.release import Journal
from iracs.storage_recovery import inventory, native_storage
from iracs.support import build as build_support, project, read_validity
from iracs.validation_run import CensusReplay, REPORT, evaluate_run, walk

SCOPE = sha(b"IR010 invented stationary morning contract")
ROOT = Path("/home/gary/iracs-data")


def sessions():
    calendar = [(4,63),(7,34),(10,31)]
    return tuple(Session((date(2001,month,1)+timedelta(days=i)).isoformat())
                 for month,count in calendar for i in range(count))


def observations(index):
    bars,vix = [],[]
    for m in range(570,960,5):
        step = (m-720)//5+1 if m>=720 else 0
        up = 1+step*(1+index%7)
        down = 2+step*(1+index%4)
        bars.append({"time":clock_text(m),"o":1000,"c":1000,"h":1000+up,"l":1000-down})
        vix.append({"time":clock_text(m),"vix":20})
    return bars,vix


def stationary_availability(day, previous, features, configuration, history):
    """Exact expected selections for identical per-clock features and complete support."""
    result = []
    for mark in features:
        rows = []
        for pool in configuration["pools"]:
            for model in configuration["models"]:
                for profile in configuration["profiles"]:
                    threshold,k,_ = PROFILES[profile]
                    ready = mark.ready(model)
                    supported = ready and len(previous)>=threshold
                    chosen_minute = 605 if pool=="SHARED" and mark.minute==600 else mark.minute
                    distance = (abs(chosen_minute-mark.minute)/15)/(1 if model.startswith("REF") else 3)
                    selection = previous if model=="REF-ALL" else previous[-k:]
                    for limit in configuration["limits"]:
                        selected = [[earlier,chosen_minute,history[earlier,chosen_minute],repr(distance),
                                     None if model.startswith("REF") else "0.0",True,True]
                                    for earlier in reversed(selection)] if supported else []
                        rows.append({"pool":pool,"model":model,"profile":profile,"limit":str(float(limit)),
                                     "state":"SUPPORTED" if supported else "UNKNOWN",
                                     "reason":None if supported else "INSUFFICIENT_SUPPORTED_DATES" if ready else "FEATURE_UNAVAILABLE",
                                     "released_dates":len(previous),"feature_dates":len(previous),
                                     "supported_dates":len(previous),"comparable_dates":len(previous) if supported else 0,
                                     "selected":selected,"scales":{}})
        result.append({"schema":AVAILABILITY,"day":day,"minute":mark.minute,"inputDigest":mark.digest,
                       "opening_complete":mark.opening_complete,"availability":rows})
    return result


def fixture(root, dates, config, contract):
    frozen = root/"journal"
    journal = Journal(frozen, dates, config, contract, SCOPE)
    history = {}
    for i,session in enumerate(sessions()):
        day = session.day
        bars,vix = observations(i)
        features = [build(validate(session,m,bars,vix,contract)) for m in CLOCKS]
        marks = stationary_availability(day,dates[:i],features,config,history)
        if i in (59,63):
            _, aid = decide_session(journal,day,features,root/"fixture-check")
            normal = journal._artifact(day,"availability",aid,AVAILABILITY)
            def identities(rows):
                return [[(d["state"],d["reason"],[s[:3] for s in d["selected"]]) for d in m["availability"]]
                        for m in rows]
            if identities(normal)!=identities(marks):
                raise AssertionError("stationary synthetic selections differ from the confined matcher")
        else:
            journal.stage_features(day,features_as_records(features))
            aid = publish(journal.root/day/"availability",marks,schema=AVAILABILITY,
                          key_fields=("day","minute"),lineage=journal.lineage)
            journal.decide(day,aid)
        end = validate(session,session.close,bars,vix,contract)
        validity = read_validity(project(end),(day,))
        journal.open_support(day,lambda:[build_support(validity,m) for m in CLOCKS])
        tip = journal.release(day)
        history.update({(day,m.minute):m.digest for m in features})
    sealed = inventory(root)
    return {"sealed_run":root,"inventory":sealed,"seal":sha(canonical(sealed)),"tip":tip}


def features_as_records(features):
    from iracs.features import record
    return [record(value) for value in features]


def main(root, resume_run=False, fixture_root=None):
    native_storage(ROOT)
    if root.parent!=ROOT/"work" or not root.name.startswith("ir010-synthetic-"):
        raise ValueError("synthetic run requires an independent private ext4 directory")
    if fixture_root is not None and (fixture_root.parent!=ROOT/"work" or
            not fixture_root.name.startswith("ir010-synthetic-") or not (fixture_root/"verification.json").is_file()):
        raise ValueError("can only reuse a verified synthetic fixture root")
    os.umask(0o077)
    if not resume_run:
        root.mkdir(mode=0o700)
    decoys = tuple(root/name for name in ("raw-decoy","future-value-decoy"))
    if not resume_run:
        for decoy in decoys:
            decoy.write_text("invented")
    calendar = sessions()
    dates = tuple(s.day for s in calendar)
    configs = {"PRIMARY":validation_configuration(),"DELAY5":delay_configuration()}
    prediction_configs = {tag:forecast_configuration(cfg) for tag,cfg in configs.items()}
    contracts = {"PRIMARY":PRIMARY,"DELAY5":DELAY}
    generated = {}
    for tag in configs:
        archived = (fixture_root or root)/("sealed-"+tag)
        if not resume_run and fixture_root is None:
            generated[tag] = fixture(archived,dates,configs[tag],contracts[tag])
        else:
            sealed = inventory(archived)
            (tip,) = [p.parent.name for p in archived.glob(f"journal/*/{dates[-1]}/RELEASE/[0-9a-f]*/manifest.json")]
            generated[tag] = {"sealed_run":archived,"inventory":sealed,"seal":sha(canonical(sealed)),"tip":tip}
    def replay():
        return {tag:CensusReplay(generated[tag]["sealed_run"]/"journal",dates,configs[tag],contracts[tag],
                                 SCOPE,**generated[tag]) for tag in configs}
    read = []
    def source(session):
        if not read:
            raise InterruptedError("injected after both prediction DECIDE seals")
    if not resume_run:
        try:
            walk(root,replay(),prediction_configs,calendar,source,probes=decoys)
        except InterruptedError:
            print("Verified interruption before the first value OPEN",flush=True)
        else:
            raise AssertionError("expected interrupted value OPEN")
    def resume(session):
        read.append(session.day)
        bars,vix = observations(dates.index(session.day))
        return validate(session,session.close,bars,vix),sha(canonical(bars))
    ledgers,seal,identity = walk(root,replay(),prediction_configs,calendar,resume,probes=decoys)
    if not resume_run:
        assert read==list(dates)
    assert len(read)==len(set(read)) and seal["clocks"]==3072 and seal["forecast_rows"]==122880
    print("Value ledgers sealed",identity,flush=True)
    report = evaluate_run(root,ledgers,identity,seal,probes=decoys)
    _,rows = read_verified(root/"evaluation",report,REPORT,key_fields=("run_id",))
    for condition in rows[0]["conditions"].values():
        assert condition["all"]["six_clock"]["floor_met"]
        assert all(c["six_clock"]["bootstrap"] for c in condition["comparisons"].values())
    (root/"verification.json").write_bytes(canonical({"seal":identity,"report":report,**seal}))
    print(report,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--resume",action="store_true")
    parser.add_argument("--fixture-root",type=Path)
    args = parser.parse_args()
    main(args.root,args.resume,args.fixture_root)
