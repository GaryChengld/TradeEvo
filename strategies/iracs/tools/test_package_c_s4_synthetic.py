"""Run the C-S4 publication and seal path on invented production-format inputs only."""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from iracs.artifacts import canonical, sha, strict_json
from iracs.package_c import DRAWS
from iracs.package_c_evaluator import evaluate_package_c
from iracs.windows_runtime import ntfs_inventory, ntfs_preflight
from package_c_s4_windows import _publish_and_seal
from package_c_s3_inputs import synthetic_bundles


def run(output):
    repo = Path(__file__).resolve().parents[1]
    config_path = repo / "config/package-c-s4.json"
    config = strict_json(config_path.read_bytes())
    config["run_id"] = "PKC-C-S4-SYNTHETIC-TEST"
    config["output_root"] = str(Path(output).resolve())
    root = Path(config["output_root"])
    if root.exists():
        seal_roots = list((root / "seal" / ".iracs-commits").glob("*") )
        identities = sorted(path.name for path in seal_roots if path.is_dir())
        if len(identities) != 1:
            raise FileExistsError(f"existing synthetic root lacks one unambiguous seal: {root}")
        publication = {"seal": identities[0], "result": None,
                       "verificationMode": "EXISTING_READ_ONLY_ONLY"}
    else:
        preflight = ntfs_preflight(root, create=True)
        if ntfs_inventory(root) != {"directories": [], "files": {}}:
            raise FileExistsError(f"synthetic output root is not empty: {root}")
        bundles, geometry = synthetic_bundles()
        result = evaluate_package_c(bundles, geometry, draws=DRAWS, allow_synthetic=True)
        result["syntheticFixture"] = "PRODUCTION_FORMAT_INVENTED_ONLY"
        authorization_sha = sha(canonical({"syntheticOnly": True, "scope": "C4_PUBLICATION_TEST"}))
        publication = _publish_and_seal(root, result, config, authorization_sha,
                                        "0" * 40, preflight, synthetic=True)
    with tempfile.TemporaryDirectory(prefix="iracs-c4-verify-") as temp:
        verification_config = Path(temp) / "verify-config.json"
        verification_config.write_bytes(canonical(config))
        script = repo / "tools/package_c_s4_windows.py"
        command = [sys.executable, str(script), "--config", str(verification_config),
                   "--verify-only", "--seal-identity", publication["seal"]]
        completed = subprocess.run(command, check=True, capture_output=True, text=True,
                                   env={**__import__("os").environ,
                                        "PYTHONPATH": str(repo / "src/python") + ";" + str(repo / "tools")})
        verification = json.loads(completed.stdout.strip())
    return {**publication, "separateProcessVerification": verification,
            "draws": DRAWS, "syntheticOnly": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12) or sys.prefix == sys.base_prefix:
        raise RuntimeError("synthetic C-S4 publication test requires the approved Windows Python 3.12 venv")
    print(json.dumps(run(args.output), sort_keys=True, separators=(",", ":")))

if __name__ == "__main__":
    main()
