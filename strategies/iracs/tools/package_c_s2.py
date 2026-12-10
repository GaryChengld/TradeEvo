"""Owner-gated, outcome-free Package C geometry census. Template mode is metadata-only."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from iracs.artifacts import canonical, publish, sha, strict_json
from iracs.calendar import CLOCKS, Session, authorized_calendar
from iracs.data import DELAY, PRIMARY, extract_raw, validate
from iracs.package_c import GEOMETRY_FIELDS
from iracs.package_c_census import (CONTRACTS, INPUT, INPUT_FIELDS, SIDES, publish_summary,
                                    compare_contracts, receipt, summarize_geometry,
                                    inventory_record, validate_geometry_rows, validate_projection)
from iracs.runtime import preflight
from iracs.storage_recovery import inventory, native_storage, private_directory, _private_receipt
from ir009_s01 import authenticated_payload, canonical_bytes, checked_directory

ROOT = Path(__file__).resolve().parents[3]
IRACS = ROOT / "strategies/iracs"
CONFIG_PATH = IRACS / "config/package-c-s2.json"
CALENDAR_PATH = IRACS / "config/authorized-calendar.json"
MANIFEST_PATH = IRACS / "config/ir009-s01-source-manifest.json"
PRICING_PATH = ROOT / "config/pricing-models.json"
SPEC_PATH = IRACS / "research/PKC-package-c-research-design/specification.md"
AMENDMENT_1_PATH = IRACS / "research/PKC-package-c-research-design/amendment-001.md"
AMENDMENT_PATH = IRACS / "research/PKC-package-c-research-design/amendment-002.md"
GEOMETRY_DESIGN_PATH = IRACS / "research/PKC-package-c-research-design/geometry-and-pricing-design.md"
VALIDATION_DESIGN_PATH = IRACS / "research/PKC-package-c-research-design/validation-design.md"
RUN_ID = "PKC-C-S2-001"
ACTIVE_ROOT = Path("/home/gary/iracs-data")


def checkout():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()
    branch = git("symbolic-ref", "--short", "HEAD")
    if branch != "strategy/iracs" or git("status", "--porcelain"):
        raise PermissionError("C-S2 requires a clean strategy/iracs checkout")
    return git("rev-parse", "HEAD")


def effective_config():
    config_bytes = canonical_bytes(CONFIG_PATH)
    config = strict_json(config_bytes)
    if set(config) != {"schema", "run_id", "dates", "clocks_per_date", "sides", "contracts",
                       "observation_contracts", "calendar_sha256", "source_manifest_sha256",
                       "pricing_config_sha256", "research_spec_sha256", "amendment_001_sha256",
                       "amendment_002_sha256", "geometry_design_sha256", "validation_design_sha256",
                       "root_pom_sha256", "app_pom_sha256", "java_major", "worker_isolation",
                       "source_root", "artifact_root", "geometry_schema",
                       "output_schema", "summary", "prohibited_inputs", "status"}:
        raise ValueError("unexpected C-S2 configuration schema")
    if config["run_id"] != RUN_ID or config["dates"] != 148 or config["clocks_per_date"] != len(CLOCKS):
        raise ValueError("C-S2 population identity differs")
    if config["worker_isolation"] != "BWRAP_UNSHARE_NET_PID_EXACT_INPUTS_OUTPUT_ONLY":
        raise ValueError("C-S2 worker isolation contract differs")
    if sha(canonical_bytes(CALENDAR_PATH)) != config["calendar_sha256"].lower():
        raise ValueError("calendar artifact hash mismatch")
    if sha(canonical_bytes(MANIFEST_PATH)) != config["source_manifest_sha256"]:
        raise ValueError("source manifest hash mismatch")
    _pinned_pricing_bytes(config)
    for path, field in ((SPEC_PATH, "research_spec_sha256"), (AMENDMENT_1_PATH, "amendment_001_sha256"),
                        (AMENDMENT_PATH, "amendment_002_sha256"), (GEOMETRY_DESIGN_PATH, "geometry_design_sha256"),
                        (VALIDATION_DESIGN_PATH, "validation_design_sha256"),
                        (ROOT / "pom.xml", "root_pom_sha256"), (ROOT / "tradeevo-app/pom.xml", "app_pom_sha256")):
        if sha(canonical_bytes(path)) != config[field].lower():
            raise ValueError(f"pinned C-S2 design/build identity mismatch: {path.name}")
    if config["source_root"] != "/mnt/c/Workspaces/sharedData/ODTE-SPX/rawdata" or \
            config["artifact_root"] != ACTIVE_ROOT.as_posix():
        raise ValueError("C-S2 roots differ from approved roots")
    return config


def _pinned_pricing_bytes(config):
    raw = PRICING_PATH.read_bytes()
    # The accepted IR003 identity is the committed LF byte sequence. Permit platform
    # checkout CRLF only as transport normalization, never as a content change.
    pinned = raw.replace(b"\r\n", b"\n")
    if b"\r" in pinned or sha(pinned) != config["pricing_config_sha256"].lower():
        raise ValueError("pricing configuration does not match accepted IR003 byte identity")
    return pinned


def _side_geometry_record(row, result, contract, config_id, pricer_id):
    return {"schema": "IRACS-CANDIDATE-GEOMETRY-0.1", "day": row["day"], "minute": row["minute"],
            "side": row["side"], "sessionEligibility": result["sessionEligibility"],
            "state": result["state"], "reason": result["reason"], "spot": row["spot"],
            "shortStrike": result["shortStrike"], "longStrike": result["longStrike"],
            "shortPremium": result["shortPremium"], "longPremium": result["longPremium"],
            "rawNetCredit": result["rawNetCredit"], "normalizedCredit": result["normalizedCredit"],
            "boundaryNormalization": result["boundaryNormalization"], "ISD": result["ISD"],
            "targetDeviation": result["targetDeviation"],
            "observationContract": contract, "pricingConfigIdentity": config_id,
            "pricerIdentity": pricer_id}


def _projection(date_rows, entry, contract_name, contract):
    rows = []
    session = Session(entry["date"], entry["close_minute"])
    bars, vix = date_rows
    for minute in CLOCKS:
        prefix = validate(session, minute, bars, vix, contract)
        bar = prefix.bars[minute]
        spot = str(bar.accepted[-1]) if bar.status == "AVAILABLE" else None
        vix_minute = minute - (5 if contract == DELAY else 0)
        vix_slot = prefix.vix.get(vix_minute)
        vix_value = str(vix_slot.accepted[0]) if vix_slot and vix_slot.status == "AVAILABLE" else None
        eligibility = "ELIGIBLE" if session.eligible else "INELIGIBLE_EARLY_CLOSE"
        for side in SIDES:
            row = {"schema": INPUT, "day": entry["date"], "minute": minute, "side": side,
                   "sessionEligibility": eligibility, "spot": spot, "vix": vix_value,
                   "observationContract": contract, "pricingConfigIdentity": "sha256:" + sha(PRICING_PATH.read_bytes())}
            if set(row) != INPUT_FIELDS:
                raise ValueError("geometry input contains an unapproved field")
            rows.append(row)
    return rows


def _java_classpath(work):
    mvnw = ROOT / "mvnw"
    if not mvnw.is_file():
        raise RuntimeError("repository Maven wrapper missing")
    cp_file = work / "java-classpath.txt"
    java = shutil.which("java")
    if not java:
        raise RuntimeError("Java runtime missing")
    version = subprocess.run([java, "-version"], text=True, capture_output=True, check=True)
    if 'version "25' not in (version.stderr + version.stdout):
        raise RuntimeError("C-S2 requires the reviewed Java 25 runtime")
    resolved_java = Path(java).resolve()
    if not resolved_java.is_relative_to(Path("/usr")) and not resolved_java.is_relative_to(Path("/lib")):
        raise RuntimeError("Java runtime must be inside the reviewed /usr or /lib runtime tree")
    subprocess.run([str(mvnw), "-q", "-pl", "tradeevo-app", "-am", "-DskipTests", "install"],
                   cwd=ROOT, check=True)
    subprocess.run([str(mvnw), "-q", "-pl", "tradeevo-app", "-DincludeScope=runtime",
                    "dependency:build-classpath", f"-Dmdep.outputFile={cp_file}"],
                   cwd=ROOT, check=True, env={**os.environ, "MAVEN_OPTS": "-Duser.language=en -Duser.country=US"})
    entries = [ROOT / "tradeevo-app/target/classes"] + [Path(x) for x in cp_file.read_text().strip().split(os.pathsep)]
    if not entries[0].is_dir() or any(not p.exists() or not p.resolve().is_relative_to(ROOT / "tradeevo-app")
                                      and not p.resolve().is_relative_to(Path.home() / ".m2/repository")
                                      for p in entries[1:]):
        raise PermissionError("Java classpath is outside the reviewed app build and Maven cache")
    entries = [p.resolve() for p in entries]
    if not entries[0].is_relative_to((ROOT / "tradeevo-app").resolve()):
        raise PermissionError("application classes are outside the reviewed application tree")
    return os.pathsep.join(str(p) for p in entries), entries


def _java_geometry(input_path, output_path, classpath, runtime_paths, config, pricer_id, *,
                   cli_input_argument="/opt/iracs/input.jsonl"):
    bwrap = shutil.which("bwrap")
    java = shutil.which("java")
    if not bwrap or not java:
        raise RuntimeError("C-S2 requires bwrap isolation and Java; no unrestricted fallback")
    # Stage only approved inputs and map exact code/dependencies into a private namespace.
    staged_input = input_path.parent / "input" / input_path.name
    staged_config = input_path.parent / "input" / "pricing-models.json"
    staged_output_dir = output_path.parent / "java-output"
    staged_output_dir.mkdir(mode=0o700, exist_ok=True)
    staged_output = staged_output_dir / output_path.name
    staged_input.parent.mkdir(mode=0o700, exist_ok=True)
    shutil.copyfile(input_path, staged_input)
    staged_config.write_bytes(_pinned_pricing_bytes(config))
    sandbox_cp = ["/opt/iracs/classes"]
    binds = ["--ro-bind", "/usr", "/usr", "--ro-bind", "/lib", "/lib", "--ro-bind", "/etc", "/etc",
             "--ro-bind", "/bin", "/bin", "--dir", "/opt", "--dir", "/opt/iracs",
             "--dir", "/opt/iracs/lib", "--dir", "/opt/iracs/out",
             "--ro-bind", str(runtime_paths[0]), "/opt/iracs/classes",
             "--ro-bind", str(staged_input), "/opt/iracs/input.jsonl",
             "--ro-bind", str(staged_config), "/opt/iracs/pricing-models.json",
             "--bind", str(staged_output_dir), "/opt/iracs/out",
             "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
    for index, dependency in enumerate(runtime_paths[1:]):
        mount = f"/opt/iracs/lib/{index}.jar"
        binds += ["--ro-bind", str(dependency), mount]
        sandbox_cp.append(mount)
    sandbox_cp_text = ":".join(sandbox_cp)
    cmd = _bwrap_prefix(bwrap) + [*binds,
           "--chdir", "/opt/iracs/out", java, "-XX:-UsePerfData", "-cp", sandbox_cp_text,
           "com.tradeevo.strategies.iracs.PackageCGeometryCli", "/opt/iracs/pricing-models.json",
           config["pricing_config_sha256"].lower(), pricer_id, cli_input_argument,
           f"/opt/iracs/out/{output_path.name}"]
    subprocess.run(cmd, check=True, close_fds=True, env={"LANG": "C.UTF-8", "PATH": os.defpath})
    output_path.write_bytes(staged_output.read_bytes())


def _preflight_bwrap():
    bwrap, java = shutil.which("bwrap"), shutil.which("java")
    if not bwrap or not java:
        raise RuntimeError("C-S2 requires bwrap isolation and Java; no unrestricted fallback")
    probe = _bwrap_prefix(bwrap) + ["--ro-bind", "/usr", "/usr",
             "--ro-bind", "/lib", "/lib", "--ro-bind", "/etc", "/etc", "--ro-bind", "/bin", "/bin",
             "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--", "/usr/bin/true"]
    subprocess.run(probe, check=True, close_fds=True, env={"LANG": "C.UTF-8", "PATH": os.defpath})


def _bwrap_prefix(bwrap):
    return [bwrap, "--die-with-parent", "--new-session", "--unshare-net", "--unshare-pid"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--receipt-template", metavar="FULL_IMPLEMENTATION_COMMIT")
    mode.add_argument("--authorization-sha256")
    parser.add_argument("--authorization", type=Path, default=ACTIVE_ROOT / "authorization/PKC-C-S2-001.json")
    args = parser.parse_args()
    config = effective_config()
    if args.receipt_template:
        print(canonical(receipt(config, args.receipt_template, "OWNER_AUTHORIZATION_REQUIRED")).decode(), end="")
        return
    os.umask(0o077)
    commit = checkout()
    auth_dir = private_directory(ACTIVE_ROOT / "authorization")
    auth_path = args.authorization
    if not auth_path.is_absolute() or auth_path.resolve() != auth_path or not auth_path.is_relative_to(auth_dir):
        raise PermissionError("C-S2 owner receipt must be in the private native authorization directory")
    claim = _private_receipt(auth_path, auth_path, args.authorization_sha256)
    if claim != receipt(config, commit, "OWNER_AUTHORIZED"):
        raise PermissionError("receipt does not authorize this exact C-S2 execution")
    runtime = preflight()
    storage = native_storage(ACTIVE_ROOT)
    _preflight_bwrap()
    source = checked_directory(config["source_root"], os.R_OK)
    dates = authorized_calendar(CALENDAR_PATH)
    manifest_bytes = canonical_bytes(MANIFEST_PATH)
    manifest = strict_json(manifest_bytes)
    entries = manifest["sessions"]
    if (manifest.get("schema") != "IRACS-SOURCE-MANIFEST-0.1" or
            manifest.get("metadata_sha256") != "6491eb354e241985b325a95670c94a7c597dd47ace8b393f2c72d521bb668a6a" or
            manifest.get("status") != "METADATA_VERIFIED_EXECUTION_NOT_AUTHORIZED" or
            len(dates) != 148 or [x["date"] for x in entries] != list(dates)):
        raise ValueError("source manifest does not exactly cover the authorized calendar")
    for entry in entries:
        if (set(entry) != {"date", "filename", "sha256", "open_et", "close_minute"} or
                entry["filename"] != entry["date"] + ".json" or entry["open_et"] != "09:30"):
            raise ValueError("source manifest entry has an unexpected path or session schedule")
        Session(entry["date"], entry["close_minute"])
    run = private_directory(ACTIVE_ROOT / "runs" / RUN_ID, create=True)
    preflight_receipt = {"schema": "IRACS-PKC-C-S2-PREFLIGHT-0.1", "run_id": RUN_ID,
                         "implementation_commit": commit, "authorization_sha256": args.authorization_sha256,
                         "configuration_sha256": sha(canonical(config)), "calendar_sha256": config["calendar_sha256"].lower(),
                         "source_manifest_sha256": config["source_manifest_sha256"],
                         "pricing_config_sha256": config["pricing_config_sha256"].lower(),
                         "runtime": runtime, "storage": storage, "inputBoundary": "SPX_VIX_DECISION_TIME_ONLY"}
    publish(run / "preflight", [preflight_receipt], schema=preflight_receipt["schema"],
            key_fields=("run_id",), lineage={"commit": commit, "configuration": sha(canonical(config))})
    work_root = private_directory(ACTIVE_ROOT / "work", create=True)
    with tempfile.TemporaryDirectory(prefix="pkc-c-s2-", dir=work_root) as temp:
        work = Path(temp)
        classpath, runtime_paths = _java_classpath(work)
        bridge_sha = sha((IRACS / "src/python/iracs/package_c.py").read_bytes() +
                         (ROOT / "tradeevo-app/src/main/java/com/tradeevo/strategies/iracs/PackageCGeometryBridge.java").read_bytes() +
                         (ROOT / "tradeevo-app/src/main/java/com/tradeevo/strategies/iracs/PackageCGeometryCli.java").read_bytes())
        config_id, pricer_id = "sha256:" + config["pricing_config_sha256"].lower(), "sha256:" + bridge_sha
        by_contract = {}
        source_fd = os.open(source, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            for contract_name in CONTRACTS:
                contract = PRIMARY if contract_name == "PRIMARY" else DELAY
                inputs = []
                vix_state_by_key = {}
                for entry in entries:
                    if entry["filename"] != entry["date"] + ".json":
                        raise ValueError("unexpected pinned source filename")
                    raw = authenticated_payload(source_fd, entry, dates)
                    audit = []
                    bars, vix = extract_raw(raw, source_audit=audit)
                    projected = _projection((bars, vix), entry, contract_name, contract)
                    inputs.extend(projected)
                    for item in projected:
                        vix_state_by_key[(item["day"], item["minute"], item["side"])] = (
                            "AVAILABLE" if item["vix"] is not None else "MISSING_OR_UNSUPPORTED")
                in_path, out_path = work / f"{contract_name}.input.jsonl", work / f"{contract_name}.geometry.jsonl"
                inputs = validate_projection(inputs, dates, contract=contract_name,
                                             pricing_config_identity=config_id)
                in_path.write_bytes(b"".join(canonical(row) for row in inputs))
                out_path.touch(mode=0o600)
                _java_geometry(in_path, out_path, classpath, runtime_paths, config, pricer_id)
                geometry_rows = [strict_json(line) for line in out_path.read_bytes().splitlines()]
                checked = validate_geometry_rows(geometry_rows, dates, contract=contract_name,
                                                 config_identity=config_id, pricer_identity=pricer_id)
                by_contract[contract_name] = checked
                lineage = {"run_id": RUN_ID, "implementation_commit": commit,
                           "configuration": sha(canonical(config)), "calendar": config["calendar_sha256"].lower(),
                           "source_manifest": config["source_manifest_sha256"], "contract": contract,
                           "pricer": pricer_id, "authorization": args.authorization_sha256}
                for day in dates:
                    day_rows = [row for row in checked if row["day"] == day]
                    if len(day_rows) != len(CLOCKS) * len(SIDES):
                        raise ValueError(f"incomplete geometry day {day}")
                    from iracs.package_c import publish_geometry
                    publish_geometry(run / "geometry" / contract_name / day, day_rows, lineage=lineage)
                summary = summarize_geometry(checked, run_id=RUN_ID, contract=contract_name,
                                             config_identity=config_id, pricer_identity=pricer_id,
                                             vix_state_by_key=vix_state_by_key)
                publish_summary(run / "summary" / contract_name, summary, lineage=lineage)
        finally:
            os.close(source_fd)
        comparison = compare_contracts(by_contract["PRIMARY"], by_contract["DELAY5"], run_id=RUN_ID)
        comparison_lineage = {"run_id": RUN_ID, "implementation_commit": commit,
                              "configuration": sha(canonical(config)), "primary": config["observation_contracts"]["PRIMARY"],
                              "delay5": config["observation_contracts"]["DELAY5"],
                              "authorization": args.authorization_sha256}
        from iracs.artifacts import publish
        publish(run / "comparison", [comparison], schema=comparison["schema"],
                key_fields=("run_id",), lineage=comparison_lineage)
    pre_inventory = inventory(run)
    inventory_identity = publish(run / "inventory", [inventory_record(RUN_ID, pre_inventory)],
                                  schema="IRACS-PKC-C-S2-INVENTORY-0.1", key_fields=("run_id",),
                                  lineage={"run_id": RUN_ID, "configuration": sha(canonical(config)),
                                           "implementation_commit": commit})
    published = inventory(run)
    seal = {"schema": "IRACS-PKC-C-S2-SEAL-0.1", "run_id": RUN_ID,
            "implementation_commit": commit, "configuration_sha256": sha(canonical(config)),
            "authorization_sha256": args.authorization_sha256,
            "source_manifest_sha256": config["source_manifest_sha256"],
            "inventory_sha256": sha(canonical(published)), "inventory_artifact_identity": inventory_identity,
            "directories": published["directories"], "files": published["files"],
            "file_count": len(published["files"]), "inventory_scope": "ALL_PUBLISHED_FILES_BEFORE_FINAL_SEAL",
            "contracts": list(CONTRACTS), "dates": len(dates), "clocks": len(dates) * len(CLOCKS),
            "geometry_rows": len(dates) * len(CLOCKS) * len(SIDES) * len(CONTRACTS),
            "outcomeAccess": "NONE"}
    publish(run / "seal", [seal], schema=seal["schema"], key_fields=("run_id",),
            lineage={"inventory": seal["inventory_sha256"], "configuration": seal["configuration_sha256"]})
    print(str(run), flush=True)


if __name__ == "__main__":
    main()
