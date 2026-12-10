"""Owner-gated PRIMARY-only Package C execution under Amendment 003."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO_IRACS = Path(__file__).resolve().parents[1]
REPO_ROOT = REPO_IRACS.parents[1]
sys.path.insert(0, str(REPO_IRACS / "src/python"))
sys.path.insert(0, str(REPO_IRACS / "tools"))

from iracs.artifacts import canonical, sha, strict_json
from iracs.calendar import authorized_calendar
from iracs.package_c_evaluator import (CS2_SEAL, IR010_D02_REPORT,
    IR010_INVENTORY_SHA256, IR010_PREDICTION_SEAL, RESULT_SCHEMA, evaluate_package_c,
    load_cs2_geometry, load_ir010_official_p90, load_ir010_source_bundle)
from iracs.windows_runtime import ntfs_inventory, ntfs_preflight, read_ntfs_verified
from package_c_s4_windows import _publish_and_seal, verify_published_seal
from package_c_primary_adapter import verify_primary_census

AUTH_SCHEMA = "IRACS-PKC-C-S4-PRIMARY-OWNER-AUTHORIZATION-0.1"
MANIFEST_SCHEMA = "IRACS-PKC-C-S4-PRIMARY-INPUT-MANIFEST-0.1"
AMENDMENT_SHA256 = "14530a2fb447552cffd9f9fb05d8e12e63e0f68b939e363e101631b1dc874918"
PRIMARY_CENSUS_SEAL = "97f87247b914bbfaabb77034ce369d896d4837a31be77199820c62e0455aed78"
PRIMARY_TIP = "e228210f4c87040250e88b53bda710a356df3786ed4431973c24ebb8d532ba96"
PRIMARY_LINEAGE = "4d80ae6234f93ce94dd342bf9893d34c3e03e4a0187e8c92b1a15929e93f1f28"


def _git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def verify_config(config, config_path):
    if (config.get("schema") != "IRACS-PKC-C-S4-PRIMARY-CONFIG-0.1" or
            config.get("status") != "FROZEN_PRIMARY_ONLY_CONFIGURATION_OWNER_AUTHORIZATION_REQUIRED" or
            config.get("scope") != "PRIMARY_ONLY_AMENDMENT_003" or
            config.get("conditions") != ["PRIMARY"] or
            config.get("deferred_conditions", {}).get("DELAY5", {}).get("status") != "NOT_ASSESSABLE" or
            config.get("amendment_sha256") != AMENDMENT_SHA256):
        raise ValueError("PRIMARY-only frozen scope or amendment binding mismatch")
    amendment_path = REPO_IRACS / "research/PKC-package-c-research-design/amendment-003-primary-only.md"
    if sha(amendment_path.read_bytes()) != AMENDMENT_SHA256:
        raise ValueError("registered PRIMARY-only amendment identity mismatch")
    expected_design = {
        "specification.md": "8045b0b5e24230270169ce138682e4b01158947de2a0cc639f601aedc0a90342",
        "amendment-001.md": "1b6e50e0abff6484780c5a78f1e246c79f6c34aef811c2637ebf87aefe2e06a2",
        "amendment-002.md": "a285773d29e3da06dabc8c778fab10b38dda3dfcfff2ce2ce1c42cfb1932be04",
        "validation-design.md": "b054affa09615cccf88bafd9f02f375fbb36adeff233afbb524b38da53e7a950",
        "geometry-and-pricing-design.md": "4dad8f4ea3916e903eb489d55badc97cfcc07db1319265c80f9ed090a738ff51"}
    if config.get("frozen_design_sha256") != expected_design:
        raise ValueError("original frozen Package C design identities changed")
    design_root = REPO_IRACS / "research/PKC-package-c-research-design"
    for name, identity in expected_design.items():
        if sha((design_root / name).read_bytes()) != identity:
            raise ValueError(f"original frozen design identity mismatch: {name}")
    if (config.get("primary_census_inventory_sha256") != PRIMARY_CENSUS_SEAL or
            config.get("primary_census_seal") != PRIMARY_CENSUS_SEAL or
            config.get("primary_census_tip") != PRIMARY_TIP or
            config.get("primary_census_lineage") != PRIMARY_LINEAGE or
            config.get("ir010_inventory_sha256") != IR010_INVENTORY_SHA256 or
            config.get("ir010_prediction_seal") != IR010_PREDICTION_SEAL or
            config.get("ir010_d02_report") != IR010_D02_REPORT or
            config.get("c_s2_seal") != CS2_SEAL):
        raise ValueError("PRIMARY, IR010, or C-S2 frozen artifact identity mismatch")
    if config.get("calendar_sha256") != sha((REPO_ROOT / config["calendar"]).read_bytes()):
        raise ValueError("authorized calendar identity mismatch")
    if config.get("c_s2_configuration_sha256") != sha((REPO_IRACS / "config/package-c-s2.json").read_bytes()):
        raise ValueError("C-S2 configuration identity mismatch")
    if Path(config["python"]).resolve() != Path(sys.executable).resolve():
        raise ValueError("configured approved Python interpreter differs")
    if config.get("pythonpath") != ["strategies/iracs/src/python", "strategies/iracs/tools"]:
        raise ValueError("Python module search path differs from frozen configuration")
    if config.get("input_manifest_sha256") == "" or len(config["input_manifest_sha256"]) != 64:
        raise ValueError("PRIMARY input manifest identity is not frozen")


def authorize(config_path, receipt_path, manifest_path, expected_sha):
    config_bytes = Path(config_path).read_bytes()
    receipt_bytes = Path(receipt_path).read_bytes()
    manifest_bytes = Path(manifest_path).read_bytes()
    if sha(receipt_bytes) != expected_sha:
        raise PermissionError("PRIMARY owner receipt SHA-256 mismatch")
    config, receipt, manifest = (strict_json(config_bytes), strict_json(receipt_bytes),
                                 strict_json(manifest_bytes))
    if Path(config_path).resolve() != (REPO_IRACS / "config/package-c-s4-primary.json").resolve():
        raise ValueError("execution must use the registered frozen PRIMARY configuration path")
    verify_config(config, config_path)
    if Path(manifest_path).resolve() != Path(config["input_manifest"]).resolve():
        raise ValueError("PRIMARY input manifest path differs from frozen configuration")
    if sha(manifest_bytes) != config["input_manifest_sha256"]:
        raise ValueError("PRIMARY input manifest bytes differ from frozen identity")
    if receipt.get("schema") != AUTH_SCHEMA or receipt.get("status") != "OWNER_AUTHORIZED" or receipt.get("authorized") is not True:
        raise PermissionError("PRIMARY owner receipt is not explicitly authorized")
    if (not receipt.get("owner_identity") or not receipt.get("authorized_at_utc") or
            receipt.get("authorized_branch") != "strategy/iracs" or
            receipt.get("implementation_commit") != _git("rev-parse", "HEAD") or
            _git("rev-parse", "--abbrev-ref", "HEAD") != "strategy/iracs" or
            _git("status", "--porcelain")):
        raise PermissionError("receipt owner, clean commit, branch, or time binding failed")
    bindings = {
        "scope": "PRIMARY_ONLY_AMENDMENT_003",
        "amendment_sha256": AMENDMENT_SHA256,
        "configuration_sha256": sha(config_bytes),
        "input_manifest_sha256": sha(manifest_bytes),
        "primary_census_archive_sha256": config["primary_census_archive_sha256"],
        "primary_census_inventory_sha256": PRIMARY_CENSUS_SEAL,
        "primary_census_seal": PRIMARY_CENSUS_SEAL,
        "primary_census_tip": PRIMARY_TIP,
        "primary_census_lineage": PRIMARY_LINEAGE,
        "ir010_prediction_seal": IR010_PREDICTION_SEAL,
        "ir010_inventory_sha256": IR010_INVENTORY_SHA256,
        "ir010_d02_report": IR010_D02_REPORT,
        "source_manifest_sha256": config["source_manifest_sha256"],
        "c_s2_seal": CS2_SEAL}
    if any(receipt.get(key) != value for key, value in bindings.items()):
        raise PermissionError("receipt does not bind the frozen PRIMARY scope and inputs")
    if (manifest.get("schema") != MANIFEST_SCHEMA or
            manifest.get("status") != "SEALED_COMPLETE_PRIMARY_ONLY" or
            manifest.get("scope") != config["scope"] or
            manifest.get("amendmentSha256") != AMENDMENT_SHA256 or
            set(manifest.get("conditions", {})) != {"PRIMARY"} or
            manifest.get("configurationRobustness") != "NOT_ASSESSABLE" or
            manifest.get("deferredConditions", {}).get("DELAY5", {}).get("status") != "NOT_ASSESSABLE"):
        raise ValueError("input manifest does not express the frozen PRIMARY-only disposition")
    primary_source = manifest["primaryCensus"]
    ir010_source = manifest["ir010"]
    if (primary_source.get("inventorySha256") != PRIMARY_CENSUS_SEAL or
            primary_source.get("seal") != PRIMARY_CENSUS_SEAL or
            primary_source.get("tip") != PRIMARY_TIP or
            primary_source.get("lineage") != PRIMARY_LINEAGE or
            primary_source.get("archiveSha256") != config["primary_census_archive_sha256"] or
            ir010_source.get("inventorySha256") != IR010_INVENTORY_SHA256 or
            ir010_source.get("predictionSeal") != IR010_PREDICTION_SEAL or
            ir010_source.get("reportIdentity") != IR010_D02_REPORT or
            manifest.get("cS2Seal") != CS2_SEAL or
            manifest.get("sourceManifestSha256") != config["source_manifest_sha256"]):
        raise ValueError("input manifest source census, IR010, C-S2, or source-manifest identities differ")
    if (Path(primary_source.get("runRoot", "")).resolve() != Path(config["primary_census_run_root"]).resolve() or
            Path(primary_source.get("inventoryPath", "")).resolve() != Path(config["primary_census_inventory"]).resolve() or
            Path(ir010_source.get("runRoot", "")).resolve() != Path(config["ir010_run_root"]).resolve() or
            Path(ir010_source.get("inventoryPath", "")).resolve() != Path(config["ir010_completion_inventory"]).resolve()):
        raise ValueError("manifest source roots differ from frozen configuration")
    dates = authorized_calendar(REPO_ROOT / config["calendar"])
    refs = manifest["conditions"]["PRIMARY"]
    if set(refs) != {"forecast", "value", "support"} or any(
            type(refs[kind]) is not dict or set(refs[kind]) != set(dates)
            for kind in ("forecast", "value", "support")):
        raise ValueError("PRIMARY artifact bindings do not cover the exact frozen calendar")
    return config, receipt, manifest


def run(config_path, receipt_path, manifest_path, expected_sha):
    config, receipt, manifest = authorize(config_path, receipt_path, manifest_path, expected_sha)
    if (sys.platform != "win32" or sys.version_info[:2] != (3, 12) or sys.prefix == sys.base_prefix):
        raise RuntimeError("PRIMARY C-S4 requires native Windows Python 3.12 in the approved venv")
    dates = load_primary_calendar(config)
    source_run = Path(manifest["primaryCensus"]["runRoot"]).resolve(strict=True)
    source_inventory = Path(manifest["primaryCensus"]["inventoryPath"]).resolve(strict=True)
    verify_primary_census(source_run, source_inventory,
        inventory_sha256=PRIMARY_CENSUS_SEAL,
        source_manifest_sha256=config["source_manifest_sha256"], dates=dates,
        ir010_run_root=Path(manifest["ir010"]["runRoot"]).resolve(strict=True))
    refs = manifest["conditions"]["PRIMARY"]
    p90 = load_ir010_official_p90(Path(manifest["ir010"]["runRoot"]) / "evaluation",
                                  condition="PRIMARY_1.00")
    bundle = load_ir010_source_bundle(
        prediction_artifacts=refs["forecast"], value_artifacts=refs["value"],
        support_artifacts=refs["support"], source_run_root=Path(manifest["ir010"]["runRoot"]),
        inventory_path=Path(manifest["ir010"]["inventoryPath"]),
        condition="PRIMARY", dates=dates, official_p90_calibration=p90,
        support_source_run_root=source_run, support_inventory_path=source_inventory,
        support_inventory_sha256=PRIMARY_CENSUS_SEAL)
    if bundle["artifactBindings"]["support"] != {
            day: entry["identity"] for day, entry in refs["support"].items()}:
        raise ValueError("PRIMARY source feature bindings differ from the input manifest")
    geometry = load_cs2_geometry(Path(config["c_s2_root"]), contract="PRIMARY")
    output = Path(config["output_root"])
    preflight = ntfs_preflight(output, create=True)
    if ntfs_inventory(output) != {"directories": [], "files": {}}:
        raise FileExistsError("PRIMARY C-S4 output root is not empty")
    result = evaluate_package_c({"PRIMARY": bundle}, {"PRIMARY": geometry},
                                draws=10_000, primary_only=True)
    result.update({"amendmentSha256": AMENDMENT_SHA256,
        "configurationSha256": sha(Path(config_path).read_bytes()),
        "inputManifestSha256": sha(Path(manifest_path).read_bytes()),
        "primaryCensusSeal": PRIMARY_CENSUS_SEAL,
        "primaryCensusInventorySha256": PRIMARY_CENSUS_SEAL,
        "primaryCensusTip": PRIMARY_TIP,
        "primaryCensusLineage": PRIMARY_LINEAGE,
        "ir010InventorySha256": IR010_INVENTORY_SHA256,
        "ir010D02Report": IR010_D02_REPORT})
    publication = _publish_and_seal(output, result, config, expected_sha,
        receipt["implementation_commit"], preflight, synthetic=False)
    verify_primary_seal(config, publication["seal"])
    return publication


def load_primary_calendar(config):
    """Resolve the configured repository-relative calendar at the production entry point."""
    return authorized_calendar(REPO_ROOT / config["calendar"])


def verify_primary_seal(config, seal_identity):
    base = verify_published_seal(config["output_root"], seal_identity, config)
    _manifest, records = read_ntfs_verified(Path(config["output_root"]) / "result",
        base["result"], RESULT_SCHEMA, key_fields=("runId",))
    if len(records) != 1:
        raise ValueError("PRIMARY result must contain exactly one record")
    result = records[0]
    expected = {"amendmentSha256": AMENDMENT_SHA256,
        "configurationSha256": sha(Path(REPO_IRACS / "config/package-c-s4-primary.json").read_bytes()),
        "inputManifestSha256": config["input_manifest_sha256"],
        "primaryCensusSeal": PRIMARY_CENSUS_SEAL,
        "primaryCensusInventorySha256": PRIMARY_CENSUS_SEAL,
        "primaryCensusTip": PRIMARY_TIP, "primaryCensusLineage": PRIMARY_LINEAGE,
        "ir010InventorySha256": IR010_INVENTORY_SHA256,
        "ir010D02Report": IR010_D02_REPORT}
    if any(result.get(key) != value for key, value in expected.items()):
        raise ValueError("PRIMARY result omits or changes frozen amendment/source identities")
    if (set(result.get("conditions", {})) != {"PRIMARY"} or
            result.get("configurationRobustness") != "NOT_ASSESSABLE" or
            result.get("deferredConditions", {}).get("DELAY5", {}).get("status") != "NOT_ASSESSABLE"):
        raise ValueError("PRIMARY result has an invalid deferred-condition disposition")
    return base


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--authorization")
    parser.add_argument("--input-manifest")
    parser.add_argument("--authorization-sha256")
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--seal-identity")
    args = parser.parse_args()
    if args.verify_only:
        if not args.seal_identity:
            parser.error("--verify-only requires --seal-identity")
        config = strict_json(Path(args.config).read_bytes())
        verify_config(config, args.config)
        if (sys.platform != "win32" or sys.version_info[:2] != (3, 12) or sys.prefix == sys.base_prefix):
            raise RuntimeError("PRIMARY seal verification requires native Windows Python 3.12 in the approved venv")
        print(json.dumps(verify_primary_seal(config, args.seal_identity),
                         sort_keys=True, separators=(",", ":")))
        return
    if not args.authorization or not args.input_manifest or not args.authorization_sha256:
        parser.error("execution requires an owner receipt, manifest, and receipt SHA-256")
    if args.seal_identity:
        parser.error("--seal-identity requires --verify-only")
    print(json.dumps(run(args.config, args.authorization, args.input_manifest,
                         args.authorization_sha256), sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
