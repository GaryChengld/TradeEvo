"""Future IR009-S01 entry point. Historical execution requires a separately approved receipt."""
import argparse
import os
from pathlib import Path
import re
import stat
from tempfile import mkdtemp

from iracs.aggregate import Census
from iracs.artifacts import canonical, publish, sha, strict_json
from iracs.calendar import CLOCKS, Session, authorized_calendar, validate_source_identity
from iracs.census_contract import AVAILABILITY, digest, validate_config
from iracs.data import extract_raw, validate
from iracs.features import build
from iracs.pipeline import decide_session
from iracs.provision import run_support
from iracs.release import Journal
from iracs.runtime import preflight
from iracs.support import VERSION, project
from iracs.storage_recovery import RUN_ID, authorize_resume, open_existing_support, private_directory

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / "research/IR008-A-support-foundation/readiness-scope.md"
PINNED_MANIFEST = "6491eb354e241985b325a95670c94a7c597dd47ace8b393f2c72d521bb668a6a"


def canonical_bytes(path):
    return path.read_bytes().replace(b"\r\n", b"\n")


def authorize(args):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,63}", args.run_id):
        raise ValueError("invalid run identity")
    if args.config.resolve() != ROOT / "config/ir009-s01-support.json":
        raise PermissionError("expected the registered IR009-S01 configuration")
    approval_path = args.authorization.resolve()
    if (not args.authorization.is_absolute() or approval_path != args.authorization
            or approval_path.is_relative_to("/mnt") or approval_path.name != "ir009-s01-authorization.json"):
        raise PermissionError("authorization must be explicitly provisioned in Linux storage")
    config_bytes = canonical_bytes(args.config)
    config = strict_json(config_bytes)
    if (set(config) != {"schema", "calendar", "source_manifest", "source_manifest_sha256", "role_workspace_linux",
                        "source_root", "artifact_root", "observation_contract", "effective"}
            or config["schema"] != "IRACS-IR009-S01-RUN-0.1"
            or config["calendar"] != "authorized-calendar.json"
            or config["source_manifest"] != "ir009-s01-source-manifest.json"
            or config["observation_contract"] != "IRACS-DATA-0.2"):
        raise ValueError("unexpected IR009-S01 contract")
    validate_config(config["effective"])
    spec_sha = sha(canonical_bytes(SCOPE))
    receipt_bytes = canonical_bytes(args.authorization)
    if sha(receipt_bytes) != digest(args.authorization_sha256):
        raise PermissionError("authorization receipt pin mismatch")
    receipt = strict_json(receipt_bytes)
    scope = {"schema": "IRACS-OWNER-EXECUTION-AUTHORIZATION-0.1", "status": "OWNER_AUTHORIZED",
             "task": "IR009-S01", "run_id": args.run_id, "configuration_sha256": sha(config_bytes),
             "specification_sha256": spec_sha, "source_manifest_sha256": config["source_manifest_sha256"],
             "source_root": config["source_root"], "artifact_root": config["artifact_root"],
             "role_workspace_linux": config["role_workspace_linux"]}
    if receipt != scope:
        raise PermissionError("receipt does not authorize this exact historical run")
    source = canonical_bytes(args.config.parent / config["source_manifest"])
    if sha(source) != digest(config["source_manifest_sha256"]):
        raise ValueError("historical source manifest hash mismatch")
    manifest = strict_json(source)
    dates = authorized_calendar(args.config.parent / config["calendar"])
    entries = manifest["sessions"]
    if (manifest["schema"] != "IRACS-SOURCE-MANIFEST-0.1" or manifest["metadata_sha256"] != PINNED_MANIFEST
            or manifest["status"] != "METADATA_VERIFIED_EXECUTION_NOT_AUTHORIZED"
            or [row["date"] for row in entries] != list(dates)):
        raise ValueError("metadata does not authenticate the exact calendar")
    for item in entries:
        if (set(item) != {"date", "filename", "sha256", "open_et", "close_minute"}
                or item["filename"] != item["date"] + ".json" or item["open_et"] != "09:30"):
            raise ValueError("unexpected historical source filename or schedule")
        digest(item["sha256"])
        Session(item["date"], item["close_minute"])
    return config, dates, entries, scope


def checked_directory(configured, mode, linux=False):
    path = Path(configured)
    if (not path.is_absolute() or path.resolve(strict=True) != path or not path.is_dir()
            or not os.access(path, mode | os.X_OK)
            or (linux and (path.is_relative_to("/mnt") or path == Path("/")))):
        raise PermissionError("runtime directory not authorized or unavailable")
    return path


def authenticated_payload(source_fd, item, dates):
    fd = os.open(item["filename"], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=source_fd)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise PermissionError("historical input must be a regular file")
        data = stream.read()
    validate_source_identity(item["date"], dates, item["filename"], item["sha256"], data)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--authorization", required=True, type=Path)
    parser.add_argument("--authorization-sha256", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--storage-resume", type=Path, help="separate owner authorization for native storage")
    parser.add_argument("--storage-resume-sha256")
    parser.add_argument("--decoder-resume", type=Path, help="new owner authority for the corrected decoder")
    parser.add_argument("--decoder-resume-sha256")
    args = parser.parse_args()
    if bool(args.storage_resume) != bool(args.storage_resume_sha256):
        parser.error("storage resume requires a supplemental receipt and its trusted SHA-256")
    if (bool(args.decoder_resume) != bool(args.decoder_resume_sha256)
            or (args.decoder_resume and not args.storage_resume) or (args.run_id == RUN_ID and not args.decoder_resume)):
        parser.error("IR009-S01-001 requires both the pinned decoder and original storage receipts")
    config, dates, entries, approval = authorize(args)
    runtime = preflight()

    def journal_for(run):
        return Journal(run / "journal", dates, config["effective"], config["observation_contract"],
                       approval["specification_sha256"], source_manifest=config["source_manifest_sha256"])

    checkpoint = None
    if args.storage_resume:
        os.umask(0o077)
        artifacts, journal, checkpoint = authorize_resume(args, approval, journal_for, ROOT.parents[1])
        linux = private_directory(artifacts / "work", create=True)
    else:
        artifacts = checked_directory(config["artifact_root"], os.W_OK)
        linux = checked_directory(config["role_workspace_linux"], os.W_OK, linux=True)
    source = checked_directory(config["source_root"], os.R_OK)
    if artifacts == source or artifacts.is_relative_to(source) or source.is_relative_to(artifacts):
        raise PermissionError("source and artifacts must have separate roots")
    workspace = Path(mkdtemp(prefix="iracs-ir009-s01-", dir=linux))
    run = artifacts / "runs" / args.run_id
    if run.resolve() != run:
        raise PermissionError("redirected artifact path")
    if checkpoint:
        receipt = {"schema": "IRACS-STORAGE-RESUME-PREFLIGHT-0.1", "run_id": args.run_id, "runtime": runtime,
                   "supplemental_authorization_sha256": args.storage_resume_sha256, "checkpoint": checkpoint}
        if args.decoder_resume:
            receipt["decoder_authorization_sha256"] = args.decoder_resume_sha256
        preflight_directory = run / "storage-resume-preflight"
    else:
        run.mkdir(parents=True, exist_ok=True)
        journal = journal_for(run)
        receipt = {"schema": "IRACS-RUN-PREFLIGHT-0.1", "run_id": args.run_id, "approval": approval, "runtime": runtime}
        preflight_directory = run / "preflight"
    publish(preflight_directory, [receipt], schema=receipt["schema"], key_fields=("run_id",), lineage=journal.lineage)
    census = Census(dates)
    source_fd = os.open(source, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for item in entries:
            day = item["date"]
            committed = journal.committed_decide(day) if checkpoint else None
            opened = journal._receipt(day, "OPEN") if committed else None
            if checkpoint and day == checkpoint["decide_date"]:
                _, avail = committed
                open_existing_support(journal, day, checkpoint["support"])
            elif opened:
                _, avail = committed
                open_existing_support(journal, day, opened[1]["payload"]["support"])
            else:
                source_audit = []
                bars, vix = extract_raw(authenticated_payload(source_fd, item, dates), source_audit=source_audit)
                if source_audit:
                    source_receipt = {"schema": "IRACS-SOURCE-CHANNEL-AUDIT-0.1", "date": day,
                                      "source_sha256": item["sha256"], "source_status": "AVAILABLE",
                                      "findings": source_audit}
                    publish(run / "source-channel-audit" / day, [source_receipt], schema=source_receipt["schema"],
                            key_fields=("date",), lineage=journal.lineage)
                session = Session(day, item["close_minute"])
                version = config["observation_contract"]
                # Build L1 snapshots first. Future validity is only projected in OPEN.
                if committed:
                    _, avail = committed
                else:
                    current = [build(validate(session, minute, bars, vix, version)) for minute in CLOCKS]
                    _, avail = decide_session(journal, day, current, workspace)

                def open_role():
                    payload = canonical(project(validate(session, session.close, bars, vix, version)))
                    role_input = workspace / item["filename"]
                    with role_input.open("xb") as stream:
                        stream.write(payload)
                    return run_support(workspace, role_input.name, dates, {role_input.name: sha(payload)}, day, workspace)[1]

                journal.open_support(day, open_role)
            tip = journal.release(day)
            support = journal._receipt(day, "OPEN")[1]["payload"]["support"]
            census.add(day, journal._artifact(day, "availability", avail, AVAILABILITY),
                       journal._artifact(day, "support", support, VERSION))
    finally:
        os.close(source_fd)
    report = {**census.report(), "run_id": args.run_id, "release_tip": tip}
    identity = publish(run / "summary", [report], schema=report["schema"], key_fields=("run_id",), lineage=journal.lineage)
    print(identity)


if __name__ == "__main__":
    main()
