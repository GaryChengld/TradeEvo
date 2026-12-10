"""Owner-gated C-S2 runner for native Windows Standard Research Mode.

This mode validates projections and artifact integrity but does not provide
OS-enforced filesystem isolation. Use only after owner authorization.
"""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

from iracs.artifacts import canonical, sha, strict_json
from iracs.calendar import CLOCKS, Session, authorized_calendar, validate_source_identity
from iracs.data import DELAY, PRIMARY, extract_raw
from iracs.package_c import GEOMETRY_SCHEMA
from iracs.package_c_census import (CONTRACTS, INPUT, INPUT_FIELDS, SIDES, compare_contracts,
                                    inventory_record,
                                    summarize_geometry, validate_geometry_rows, validate_projection)
from iracs.windows_runtime import (assert_no_reparse_components,
                                   ntfs_preflight, ntfs_publication_inventory,
                                   publish_geometry_ntfs, publish_ntfs)
from package_c_s2 import (AMENDMENT_1_PATH, AMENDMENT_PATH, CALENDAR_PATH, GEOMETRY_DESIGN_PATH,
                          MANIFEST_PATH, PRICING_PATH, ROOT, SPEC_PATH, VALIDATION_DESIGN_PATH,
                          _projection as _linux_projection, _pinned_pricing_bytes, effective_config)
from ir009_s01 import PINNED_MANIFEST, canonical_bytes

IRACS = ROOT / "strategies/iracs"
RUNTIME_PATH = IRACS / "config/package-c-s2-windows-runtime.json"
RUN_ID = "PKC-C-S2-001"
GEOMETRY_CLASS = "com.tradeevo.strategies.iracs.PackageCGeometryCli"
OUTPUT_SCHEMA = "IRACS-CANDIDATE-GEOMETRY-0.1"
RUNTIME_SCHEMA = "IRACS-PKC-C-S2-WINDOWS-RUNTIME-0.1"
RECEIPT_SCHEMA = "IRACS-OWNER-PKC-C-S2-WINDOWS-EXECUTION-0.1"
STANDARD_MODE = "STANDARD_RESEARCH_MODE_NO_OS_ENFORCED_FILESYSTEM_ISOLATION"
RECOVERY_RECEIPT_SCHEMA = "IRACS-OWNER-PKC-C-S2-WINDOWS-RECOVERY-AUTHORIZATION-0.1"
ACTIVE_ROOT = Path(r"C:\Workspaces\sharedData\IRACS")
SOURCE_ROOT = Path(r"C:\Workspaces\sharedData\ODTE-SPX\rawdata")


def runtime_manifest(config):
    row = strict_json(canonical_bytes(RUNTIME_PATH))
    expected = {"schema", "run_id", "scientific_configuration_sha256", "source_manifest_sha256",
                "source_root", "artifact_root", "authorization_root", "execution_mode",
                "isolation_assurance", "owner_mode_acceptance", "python", "java_major",
                "maven_wrapper", "observation_contracts", "status"}
    if set(row) != expected or row["schema"] != RUNTIME_SCHEMA or row["run_id"] != RUN_ID:
        raise ValueError("unexpected native Windows runtime manifest")
    if row["scientific_configuration_sha256"] != sha(canonical(config)):
        raise ValueError("Windows runtime manifest does not bind the frozen scientific configuration")
    if row["source_manifest_sha256"] != config["source_manifest_sha256"]:
        raise ValueError("Windows runtime manifest source identity mismatch")
    if (row["source_root"] != str(SOURCE_ROOT) or row["artifact_root"] != str(ACTIVE_ROOT)
            or row["authorization_root"] != str(ACTIVE_ROOT / "authorization")):
        raise ValueError("Windows runtime paths differ from the owner-selected roots")
    if (row["execution_mode"] != "STANDARD_RESEARCH_MODE"
            or row["isolation_assurance"] != "NO_OS_ENFORCED_FILESYSTEM_ISOLATION"
            or row["owner_mode_acceptance"] != "ACCEPTED_IN_OWNER_INSTRUCTION"
            or row["python"] != "3.12" or row["java_major"] != 25
            or row["maven_wrapper"] != "mvnw.cmd"
            or row["observation_contracts"] != config["observation_contracts"]
            or row["status"] != "RUNTIME_ADAPTATION_AUTHORIZED_HISTORICAL_EXECUTION_NOT_AUTHORIZED"):
        raise ValueError("Windows Standard Research Mode contract mismatch")
    return row


def windows_receipt(config, runtime, commit, status):
    if len(commit) != 40 or any(ch not in "0123456789abcdef" for ch in commit):
        raise ValueError("receipt requires a full lowercase implementation commit")
    return {"schema": RECEIPT_SCHEMA, "status": status, "task": "PKC-C-S2",
            "run_id": RUN_ID, "implementation_commit": commit,
            "scientific_configuration_sha256": sha(canonical(config)),
            "runtime_manifest_sha256": sha(canonical(runtime)),
            "research_spec_sha256": config["research_spec_sha256"].lower(),
            "amendment_001_sha256": config["amendment_001_sha256"].lower(),
            "amendment_002_sha256": config["amendment_002_sha256"].lower(),
            "geometry_design_sha256": config["geometry_design_sha256"].lower(),
            "validation_design_sha256": config["validation_design_sha256"].lower(),
            "calendar_sha256": config["calendar_sha256"].lower(),
            "source_manifest_sha256": config["source_manifest_sha256"],
            "pricing_config_sha256": config["pricing_config_sha256"],
            "source_root": runtime["source_root"], "artifact_root": runtime["artifact_root"],
            "contracts": list(CONTRACTS), "dates": config["dates"],
            "mode": "STANDARD_RESEARCH_MODE",
            "isolation_assurance": "NO_OS_ENFORCED_FILESYSTEM_ISOLATION",
            "owner_mode_acceptance": "ACCEPTED_IN_OWNER_INSTRUCTION"}


def windows_recovery_receipt_template(config, runtime, commit):
    """Return a non-authorizing, bounded recovery receipt template only."""
    if len(commit) != 40 or any(ch not in "0123456789abcdef" for ch in commit):
        raise ValueError("recovery receipt requires a full lowercase implementation commit")
    return {"schema": RECOVERY_RECEIPT_SCHEMA, "status": "OWNER_AUTHORIZATION_REQUIRED",
            "task": "PKC-C-S2-RECOVERY", "run_id": RUN_ID,
            "recovery_implementation_commit": commit,
            "original_execution_commit": "0ad2ced5e0db099e2ff44574145f7f05b91fb1c2",
            "original_owner_authorization_sha256": "2e491d6b8d338cadb32417fc142f645f854e36f4361e08a4ef05e383949ebcc0",
            "scientific_configuration_sha256": sha(canonical(config)),
            "runtime_manifest_sha256": sha(canonical(runtime)),
            "source_manifest_sha256": config["source_manifest_sha256"],
            "original_partial_inventory_sha256": "210d3a645bb577c863ea4c73c882c400087aa7c2511ce0f3936a4dba241c423a",
            "original_published_primary_dates": 35,
            "original_published_primary_rows": 1680,
            "failed_may_29_artifact_identity": "55136660b27f25bdc8f65b143b426845fc04336f25845439742e795f22420a1c",
            "failed_may_29_rows_sha256": "89196494948f664762ff8bb6b901fc1056f863252288b10df12ed638e3a035ae",
            "primary_java_output_sha256": "d5109f7103361599ccda2dd1fc5ab0112f2bf97633931a3761eaab2ac5a51222",
            "primary_java_input_sha256": "729fa37376eee5c2259763e65a9f30c2be0fe87da17c944a56ebfb226e5619b9",
            "original_run_root": str(ACTIVE_ROOT / "runs" / RUN_ID),
            "active_storage_root": str(ACTIVE_ROOT),
            "scope": "REUSE_VERIFIED_PRIMARY_OUTPUT_WITHOUT_REPRICING; RESUME_DELAY5_ONLY",
            "outcome_access": "NONE"}


def _git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def _checkout():
    if _git("symbolic-ref", "--short", "HEAD") != "strategy/iracs" or _git("status", "--porcelain"):
        raise PermissionError("C-S2 requires a clean strategy/iracs checkout")
    return _git("rev-parse", "HEAD")


def _manifest(config, runtime):
    if not Path(__file__).resolve().is_relative_to(ROOT.resolve()):
        raise PermissionError("runner is outside the approved repository")
    if sha(canonical_bytes(CALENDAR_PATH)) != config["calendar_sha256"].lower():
        raise ValueError("authorized calendar identity mismatch")
    if sha(canonical_bytes(MANIFEST_PATH)) != config["source_manifest_sha256"].lower():
        raise ValueError("source manifest identity mismatch")
    manifest = strict_json(canonical_bytes(MANIFEST_PATH))
    dates = authorized_calendar(CALENDAR_PATH)
    entries = manifest["sessions"]
    if (manifest.get("schema") != "IRACS-SOURCE-MANIFEST-0.1"
            or manifest.get("metadata_sha256") != PINNED_MANIFEST
            or manifest.get("status") != "METADATA_VERIFIED_EXECUTION_NOT_AUTHORIZED"
            or manifest.get("recorded_source_root") != "C:/Workspaces/sharedData/ODTE-SPX/rawdata"
            or len(dates) != 148 or [item["date"] for item in entries] != list(dates)):
        raise ValueError("source manifest does not match the exact authorized calendar")
    for item in entries:
        if (set(item) != {"date", "filename", "sha256", "open_et", "close_minute"}
                or item["filename"] != item["date"] + ".json" or item["open_et"] != "09:30"):
            raise ValueError("unexpected source path or session metadata")
        if len(item["sha256"]) != 64 or any(ch not in "0123456789abcdef" for ch in item["sha256"].lower()):
            raise ValueError("source manifest contains an invalid expected SHA-256")
        Session(item["date"], item["close_minute"])
    if len(entries) != config["dates"] or runtime["source_manifest_sha256"] != config["source_manifest_sha256"]:
        raise ValueError("source population does not match frozen configuration")
    return dates, entries


def _source_bytes(root, item, dates):
    path = root / item["filename"]
    assert_no_reparse_components(path)
    if path.resolve(strict=True).parent != root.resolve(strict=True) or not path.is_file():
        raise PermissionError("source path is not an authorized regular date file")
    with open(path, "rb") as stream:
        if not stream.seekable():
            raise OSError("source stream must be seekable for identity verification")
        data = stream.read()
    validate_source_identity(item["date"], dates, item["filename"], item["sha256"], data)
    return data


def _windows_projection(date_rows, entry, contract_name, contract, pricing_config_sha256):
    """Build the shared T-only projection with the committed pricer identity."""
    rows = _linux_projection(date_rows, entry, contract_name, contract)
    expected_identity = "sha256:" + pricing_config_sha256.lower()
    for row in rows:
        if set(row) != INPUT_FIELDS:
            raise ValueError("geometry input contains an unapproved field")
        row["pricingConfigIdentity"] = expected_identity
    return rows


def _maven(command_args, *, cwd, env):
    wrapper = ROOT / "mvnw.cmd"
    if not wrapper.is_file():
        raise RuntimeError("reviewed Maven wrapper is missing")
    command = subprocess.list2cmdline([str(wrapper), *map(str, command_args)])
    subprocess.run(command, cwd=cwd, env=env, shell=True, check=True)


def _java_classpath(work):
    java = shutil.which("java")
    if not java:
        raise RuntimeError("Java 25 is unavailable")
    version = subprocess.run([java, "-version"], text=True, capture_output=True, check=True)
    if 'version "25' not in (version.stdout + version.stderr):
        raise RuntimeError("C-S2 requires the reviewed Windows Java 25 runtime")
    env = dict(os.environ)
    env["MAVEN_OPTS"] = "-Duser.language=en -Duser.country=US"
    # The focused existing CLI bridge test compiles the app and records the
    # exact Surefire classpath, avoiding an extra Maven plugin/dependency.
    _maven(["-q", "-o", "-pl", "tradeevo-app", "-am", "-Dtest=PackageCGeometryBridgeTest",
            "-Dsurefire.failIfNoSpecifiedTests=false", "test"], cwd=ROOT, env=env)
    report = ROOT / "tradeevo-app/target/surefire-reports/TEST-com.tradeevo.pricing.PackageCGeometryBridgeTest.xml"
    if not report.is_file():
        raise RuntimeError("focused Java geometry test did not produce its classpath receipt")
    suite = ET.parse(report).getroot()
    properties = suite.find("properties")
    path_property = None if properties is None else next(
        (item for item in properties.findall("property") if item.get("name") == "java.class.path"), None)
    if path_property is None or not path_property.get("value"):
        raise RuntimeError("focused Java test report lacks an exact runtime classpath")
    classpath_entries = [value for value in path_property.get("value").split(os.pathsep) if value]
    if not classpath_entries:
        raise RuntimeError("focused Java test emitted an empty runtime classpath")
    dependencies = [Path(value) for value in classpath_entries]
    app_classes = ROOT / "tradeevo-app/target/classes"
    app_test_classes = ROOT / "tradeevo-app/target/test-classes"
    core_classes = ROOT / "tradeevo-core/target/classes"
    m2 = Path.home() / ".m2/repository"
    if not app_classes.is_dir() or any(not item.exists() or
            not (item.resolve().is_relative_to(app_classes.resolve())
                 or item.resolve().is_relative_to(app_test_classes.resolve())
                 or item.resolve().is_relative_to(core_classes.resolve())
                 or item.resolve().is_relative_to(m2.resolve()))
            for item in dependencies):
        raise PermissionError("Java test classpath contains an unapproved dependency path")
    return java, os.pathsep.join(str(item.resolve()) for item in dependencies)


def _java_worker(java, classpath, input_path, output_path, config, pricer_id):
    staged_pricer = input_path.parent / "pricing-models.json"
    staged_pricer.write_bytes(_pinned_pricing_bytes(config))
    command = [java, "-XX:-UsePerfData", "-cp", classpath, GEOMETRY_CLASS,
               str(staged_pricer), config["pricing_config_sha256"].lower(), pricer_id,
               str(input_path), str(output_path)]
    # Standard Research Mode: no AppContainer, Job Object, or OS filesystem sandbox.
    subprocess.run(command, check=True, close_fds=True)


def _runtime_preflight(config, runtime, *, create_root=False):
    if os.name != "nt" or sys.platform != "win32":
        raise RuntimeError("native Windows Standard Research Mode requires Windows")
    if (sys.version_info.major, sys.version_info.minor) != (3, 12) or sys.prefix == sys.base_prefix:
        raise RuntimeError("run from a native Python 3.12 virtual environment")
    java = shutil.which("java")
    if not java:
        raise RuntimeError("Windows Java 25 runtime is unavailable")
    version = subprocess.run([java, "-version"], text=True, capture_output=True, check=True)
    if 'version "25' not in (version.stdout + version.stderr):
        raise RuntimeError("Windows Java runtime must be major version 25")
    root_info = ntfs_preflight(Path(runtime["artifact_root"]), create=create_root)
    source_root = Path(runtime["source_root"])
    if source_root.exists():
        assert_no_reparse_components(source_root)
    return {"python": sys.version.split()[0], "venv": str(sys.prefix), "java": java,
            "java_version": version.stderr.strip() or version.stdout.strip(), "storage": root_info,
            "mode": "STANDARD_RESEARCH_MODE",
            "isolation_assurance": "NO_OS_ENFORCED_FILESYSTEM_ISOLATION"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--receipt-template", metavar="FULL_IMPLEMENTATION_COMMIT")
    choice.add_argument("--recovery-receipt-template", metavar="FULL_IMPLEMENTATION_COMMIT")
    choice.add_argument("--authorization-sha256")
    parser.add_argument("--authorization", type=Path,
                        default=ACTIVE_ROOT / "authorization/PKC-C-S2-001-windows.json")
    args = parser.parse_args()
    config = effective_config()
    runtime = runtime_manifest(config)
    if args.receipt_template:
        print(canonical(windows_receipt(config, runtime, args.receipt_template,
                                        "OWNER_AUTHORIZATION_REQUIRED")).decode(), end="")
        return
    if args.recovery_receipt_template:
        print(canonical(windows_recovery_receipt_template(
            config, runtime, args.recovery_receipt_template)).decode(), end="")
        return

    commit = _checkout()
    expected_auth = windows_receipt(config, runtime, commit, "OWNER_AUTHORIZED")
    assert_no_reparse_components(args.authorization)
    auth_path = args.authorization.resolve(strict=True)
    auth_root = Path(runtime["authorization_root"]).resolve(strict=False)
    if auth_path.parent != auth_root or not auth_path.is_file():
        raise PermissionError("Windows owner receipt must reside in the exact configured authorization directory")
    auth_bytes = auth_path.read_bytes()
    if sha(auth_bytes) != args.authorization_sha256.lower() or strict_json(auth_bytes) != expected_auth:
        raise PermissionError("owner receipt does not authorize this exact C-S2 Standard Mode run")

    # All authorization and environment checks precede source authentication.
    run_root = Path(runtime["artifact_root"]) / "runs" / RUN_ID
    run_root.mkdir(parents=True, exist_ok=True)
    assert_no_reparse_components(run_root)
    preflight = _runtime_preflight(config, runtime)
    dates, entries = _manifest(config, runtime)
    source_root = Path(runtime["source_root"])
    if not source_root.is_dir():
        raise FileNotFoundError("approved C-S2 source root is unavailable")
    assert_no_reparse_components(source_root)

    lineage = {"run_id": RUN_ID, "commit": commit, "scientific_configuration": sha(canonical(config)),
               "runtime_manifest": sha(canonical(runtime)), "owner_authorization": args.authorization_sha256,
               "mode": "STANDARD_RESEARCH_MODE_NO_OS_ENFORCED_FILESYSTEM_ISOLATION"}
    publish_ntfs(run_root / "preflight", [{"schema": "IRACS-PKC-C-S2-PREFLIGHT-0.1", **lineage,
                    "runtime": preflight}], schema="IRACS-PKC-C-S2-PREFLIGHT-0.1",
                 key_fields=("run_id",), lineage=lineage)

    stage_root = run_root / "quarantine"
    stage_root.mkdir(exist_ok=True)
    # Each attempt gets a fresh staging directory. Older partial attempts are
    # retained as evidence; they are never overwritten or treated as output.
    work_root = Path(tempfile.mkdtemp(prefix="pkc-c-s2-windows-", dir=stage_root))
    try:
        java, classpath = _java_classpath(work_root)
        code = (IRACS / "src/python/iracs/package_c.py").read_bytes() + \
               (ROOT / "tradeevo-app/src/main/java/com/tradeevo/strategies/iracs/PackageCGeometryBridge.java").read_bytes() + \
               (ROOT / "tradeevo-app/src/main/java/com/tradeevo/strategies/iracs/PackageCGeometryCli.java").read_bytes()
        pricer_id = "sha256:" + hashlib.sha256(code).hexdigest()
        config_id = "sha256:" + config["pricing_config_sha256"].lower()
        by_contract = {}
        for contract_name in CONTRACTS:
            contract = PRIMARY if contract_name == "PRIMARY" else DELAY
            inputs = []
            vix_state = {}
            for item in entries:
                bars, vix = extract_raw(_source_bytes(source_root, item, dates))
                inputs.extend(_windows_projection((bars, vix), item, contract_name, contract,
                                                  config["pricing_config_sha256"]))
                for row in inputs[-len(CLOCKS) * len(SIDES):]:
                    vix_state[(row["day"], row["minute"], row["side"])] = (
                        "AVAILABLE" if row["vix"] is not None else "MISSING_OR_UNSUPPORTED")
            inputs = validate_projection(inputs, dates, contract=contract_name,
                                          pricing_config_identity=config_id)
            input_path = work_root / f"{contract_name}.input.jsonl"
            output_path = work_root / f"{contract_name}.geometry.jsonl"
            input_path.write_bytes(b"".join(canonical(row) for row in inputs))
            _java_worker(java, classpath, input_path, output_path, config, pricer_id)
            geometry = [strict_json(line) for line in output_path.read_bytes().splitlines()]
            checked = validate_geometry_rows(geometry, dates, contract=contract_name,
                                             config_identity=config_id, pricer_identity=pricer_id)
            by_contract[contract_name] = checked
            contract_lineage = {**lineage, "contract": contract, "pricer": pricer_id}
            for day in dates:
                day_rows = [row for row in checked if row["day"] == day]
                if len(day_rows) != len(CLOCKS) * len(SIDES):
                    raise ValueError(f"incomplete synthetic/historical geometry population for {day}")
                publish_geometry_ntfs(run_root / "geometry" / contract_name / day, day_rows,
                                      lineage=contract_lineage)
            summary = summarize_geometry(checked, run_id=RUN_ID, contract=contract_name,
                                         config_identity=config_id, pricer_identity=pricer_id,
                                         vix_state_by_key=vix_state)
            publish_ntfs(run_root / "summary" / contract_name, [summary], schema=summary["schema"],
                         key_fields=("run_id", "contract"), lineage=contract_lineage)
        comparison = compare_contracts(by_contract["PRIMARY"], by_contract["DELAY5"], run_id=RUN_ID)
        publish_ntfs(run_root / "comparison", [comparison], schema=comparison["schema"],
                     key_fields=("run_id",), lineage={**lineage, "comparison": "PRIMARY_VS_DELAY5"})
    except BaseException:
        # Preserve synthetic/historical staged evidence for explicit recovery review.
        raise
    else:
        shutil.rmtree(work_root)

    before_inventory = ntfs_publication_inventory(run_root)
    inventory_row = inventory_record(RUN_ID, before_inventory["filesystem"])
    inventory_row.update({"publicationProtocol": before_inventory["protocol"],
                          "committedArtifacts": before_inventory["committedArtifacts"],
                          "uncommittedAttempts": before_inventory["uncommittedAttempts"],
                          "publicationStateSha256": sha(canonical(before_inventory))})
    inventory_id = publish_ntfs(run_root / "inventory", [inventory_row],
                                schema=inventory_row["schema"], key_fields=("run_id",), lineage=lineage)
    full_inventory = ntfs_publication_inventory(run_root)
    seal = {"schema": "IRACS-PKC-C-S2-SEAL-0.1", "run_id": RUN_ID, "implementation_commit": commit,
            "configuration_sha256": sha(canonical(config)), "runtime_manifest_sha256": sha(canonical(runtime)),
            "authorization_sha256": args.authorization_sha256, "source_manifest_sha256": config["source_manifest_sha256"],
            "inventory_sha256": sha(canonical(full_inventory["filesystem"])), "inventory_artifact_identity": inventory_id,
            "directories": full_inventory["filesystem"]["directories"], "files": full_inventory["filesystem"]["files"],
            "file_count": len(full_inventory["filesystem"]["files"]),
            "publicationProtocol": full_inventory["protocol"],
            "committedArtifacts": full_inventory["committedArtifacts"],
            "uncommittedAttempts": full_inventory["uncommittedAttempts"],
            "publicationStateSha256": sha(canonical(full_inventory)),
            "inventory_scope": "ALL_FILES_AND_COMMITTED_UNCOMMITTED_PUBLICATION_STATE_BEFORE_FINAL_SEAL",
            "contracts": list(CONTRACTS), "dates": len(dates), "clocks": len(dates) * len(CLOCKS),
            "geometry_rows": len(dates) * len(CLOCKS) * len(SIDES) * len(CONTRACTS),
            "outcomeAccess": "NONE", "executionMode": "STANDARD_RESEARCH_MODE",
            "isolationAssurance": "NO_OS_ENFORCED_FILESYSTEM_ISOLATION"}
    publish_ntfs(run_root / "seal", [seal], schema=seal["schema"], key_fields=("run_id",),
                 lineage={"inventory": seal["inventory_sha256"], "configuration": seal["configuration_sha256"]})
    print(str(run_root), flush=True)


if __name__ == "__main__":
    main()
