"""One separately authorized, value-free DELAY5 support census."""
import argparse
import os
from pathlib import Path
from tempfile import mkdtemp

from iracs.artifacts import canonical, publish, sha, strict_json
from iracs.calendar import CLOCKS, Session, authorized_calendar
from iracs.census_contract import AVAILABILITY, delay_configuration, digest
from iracs.data import DELAY, extract_raw, validate
from iracs.features import build
from iracs.pipeline import decide_session
from iracs.provision import run_support
from iracs.release import Journal
from iracs.runtime import preflight
from iracs.storage_recovery import native_storage, private_directory, _private_receipt
from iracs.support import project
from ir009_s01 import authenticated_payload, checked_directory, canonical_bytes
from support_review import ACTIVE, ROOT, read_population

RUN = "IR009-S02-001"
MANIFEST = "519b556a5a65d2d13bbbb901865d4a84902c479cd9e4e6355d65efb234535fe8"
SPECIFICATION = ROOT / "research/IR009-risk-prediction-validation-protocol/delay5-scope.md"
SOURCE = Path("/mnt/c/Workspaces/sharedData/ODTE-SPX/rawdata")


def authorization():
    return {"schema": "IRACS-OWNER-SUPPORT-EXECUTION-0.1", "task": "IR009-S02", "run_id": RUN,
            "contract": DELAY, "source_manifest": MANIFEST, "source_root": str(SOURCE),
            "artifact_root": str(ACTIVE), "configuration": sha(canonical(delay_configuration())),
            "specification": sha(canonical_bytes(SPECIFICATION)), "status": "OWNER_AUTHORIZED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorization-sha256", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    runtime = preflight()
    storage = native_storage(ACTIVE)
    path = private_directory(ACTIVE / "authorization") / (RUN + ".json")
    claim = _private_receipt(path, path, args.authorization_sha256)
    if claim != authorization():
        raise PermissionError("unexpected DELAY5 authorization")
    source = checked_directory(str(SOURCE), os.R_OK)
    manifest = canonical_bytes(ROOT / "config/ir009-s01-source-manifest.json")
    dates = authorized_calendar(ROOT / "config/authorized-calendar.json")
    entries = strict_json(manifest)["sessions"]
    if sha(manifest) != MANIFEST or [row["date"] for row in entries] != list(dates) or len(dates) != 148:
        raise ValueError("unexpected DELAY5 source population")
    run = private_directory(ACTIVE / "runs" / RUN, create=True)
    work = Path(mkdtemp(prefix=RUN + "-", dir=private_directory(ACTIVE / "work")))
    journal = Journal(run / "journal", dates, delay_configuration(), DELAY, claim["specification"],
                      source_manifest=MANIFEST)
    receipt = {"schema": "IRACS-DELAY5-PREFLIGHT-0.1", "run_id": RUN, "runtime": runtime, "storage": storage,
               "authorization": digest(args.authorization_sha256)}
    publish(run / "preflight", [receipt], schema=receipt["schema"], key_fields=("run_id",), lineage=journal.lineage)
    fd = os.open(source, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for row in entries:
            day = row["date"]
            if row["filename"] != day + ".json" or row["open_et"] != "09:30":
                raise ValueError("unexpected source schedule")
            session = Session(day, row["close_minute"])
            decide = journal.committed_decide(day)
            if journal._receipt(day, "RELEASE"):
                if not decide:
                    raise ValueError("released session lacks DECIDE")
                continue
            audit = []
            bars, vix = extract_raw(authenticated_payload(fd, row, dates), source_audit=audit)
            if audit:
                item = {"schema": "IRACS-SOURCE-CHANNEL-AUDIT-0.1", "date": day, "findings": audit,
                        "source_sha256": row["sha256"], "source_status": "AVAILABLE"}
                publish(run / "source-channel-audit", [item], schema=item["schema"], key_fields=("date",),
                        lineage=journal.lineage)
            if not decide:
                decide = decide_session(journal, day, [build(validate(session, t, bars, vix, DELAY)) for t in CLOCKS],
                                        work)
            availability = journal._artifact(day, "availability", decide[1], AVAILABILITY)
            if any(d["state"] == "ERROR" for mark in availability for d in mark["availability"]):
                raise ValueError(f"operational ERROR at {day}")

            def open_role():
                payload = canonical(project(validate(session, session.close, bars, vix, DELAY)))
                role_input = work / row["filename"]
                with role_input.open("xb") as stream:
                    stream.write(payload)
                return run_support(work, role_input.name, dates, {role_input.name: sha(payload)}, day, work)[1]

            journal.open_support(day, open_role)
            journal.release(day)
    finally:
        os.close(fd)
    tip, cells = read_population(journal, [("B", "1.00")])
    report = {"schema": "IRACS-DELAY5-SUPPORT-REVIEW-0.1", "run_id": RUN, "tip": tip, "cells": cells,
              "dates": len(dates), "clocks": len(dates) * len(CLOCKS), "decisions": len(dates) * len(CLOCKS) * 10}
    print(publish(run / "summary", [report], schema=report["schema"], key_fields=("run_id",), lineage=journal.lineage),
          flush=True)


if __name__ == "__main__":
    main()
