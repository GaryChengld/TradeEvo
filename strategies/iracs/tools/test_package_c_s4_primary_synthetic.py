"""Invented-only PRIMARY scope evaluator, publication, seal and verifier test."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from iracs.artifacts import canonical, sha, strict_json
from iracs.package_c import DRAWS
from iracs.package_c_evaluator import evaluate_package_c
from iracs.windows_runtime import ntfs_inventory, ntfs_preflight
from package_c_s4_windows import _publish_and_seal, verify_published_seal
from package_c_s4_primary_windows import (PRIMARY_CENSUS_SEAL, PRIMARY_LINEAGE,
    PRIMARY_TIP, AMENDMENT_SHA256, verify_config, verify_primary_seal)
from package_c_s3_inputs import synthetic_bundles


def run(output):
    repo = Path(__file__).resolve().parents[1]
    config_path = repo / "config/package-c-s4-primary.json"
    config = strict_json(config_path.read_bytes())
    config["run_id"] = "PKC-C-S4-PRIMARY-SYNTHETIC"
    config["output_root"] = str(Path(output).resolve())
    verify_config(config, config_path)
    root = Path(config["output_root"])
    preflight = ntfs_preflight(root, create=True)
    if ntfs_inventory(root) != {"directories": [], "files": {}}:
        raise FileExistsError(f"synthetic publication root is not empty: {root}")
    bundles, geometry = synthetic_bundles()
    result = evaluate_package_c({"PRIMARY": bundles["PRIMARY"]},
        {"PRIMARY": geometry["PRIMARY"]}, draws=DRAWS, allow_synthetic=True,
        primary_only=True)
    assert result["configurationRobustness"] == "NOT_ASSESSABLE"
    assert set(result["conditions"]) == {"PRIMARY"}
    assert all(v["status"] == "NOT_ASSESSABLE" for v in result["delay5Sensitivity"].values())
    assert result["deferredConditions"]["DELAY5"]["status"] == "NOT_ASSESSABLE"
    result["syntheticFixture"] = "PRODUCTION_FORMAT_INVENTED_ONLY_PRIMARY_SCOPE"
    result.update({"amendmentSha256": AMENDMENT_SHA256,
        "configurationSha256": sha(config_path.read_bytes()),
        "inputManifestSha256": config["input_manifest_sha256"],
        "primaryCensusSeal": PRIMARY_CENSUS_SEAL,
        "primaryCensusInventorySha256": PRIMARY_CENSUS_SEAL,
        "primaryCensusTip": PRIMARY_TIP,
        "primaryCensusLineage": PRIMARY_LINEAGE,
        "ir010InventorySha256": config["ir010_inventory_sha256"],
        "ir010D02Report": config["ir010_d02_report"]})
    auth_sha = sha(canonical({"syntheticOnly": True, "scope": "PRIMARY_ONLY_C4_PUBLICATION_TEST"}))
    publication = _publish_and_seal(root, result, config, auth_sha, "0" * 40,
                                    preflight, synthetic=True)
    direct = verify_primary_seal(config, publication["seal"])
    with tempfile.TemporaryDirectory(prefix="iracs-primary-verify-") as temp:
        config_copy = Path(temp) / "config.json"
        config_copy.write_bytes(canonical(config))
        script = repo / "tools/package_c_s4_primary_windows.py"
        completed = subprocess.run([sys.executable, str(script), "--config", str(config_copy),
            "--verify-only", "--seal-identity", publication["seal"]], check=True,
            capture_output=True, text=True,
            env={**os.environ, "PYTHONPATH": str(repo / "src/python") + ";" + str(repo / "tools")})
        separate = json.loads(completed.stdout.strip())
    return {**publication, "draws": DRAWS, "syntheticOnly": True,
            "directVerification": direct, "separateProcessVerification": separate}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12) or sys.prefix == sys.base_prefix:
        raise RuntimeError("PRIMARY synthetic C-S4 test requires approved Windows Python 3.12 venv")
    print(json.dumps(run(args.output), sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
