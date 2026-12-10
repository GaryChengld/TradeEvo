"""Run the real C-S2 Java CLI with invented data on native Windows.

This probe demonstrates schema enforcement and existing-pricer invocation only.
Standard Research Mode has no OS-enforced filesystem isolation.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from iracs.artifacts import canonical, strict_json
from iracs.windows_runtime import ntfs_preflight
import package_c_s2_windows as windows


def main():
    if os.name != "nt" or (os.sys.version_info.major, os.sys.version_info.minor) != (3, 12):
        raise RuntimeError("probe requires the native Windows Python 3.12 venv")
    java_home = os.environ.get("JAVA_HOME")
    if not java_home or not (Path(java_home) / "bin/java.exe").is_file():
        raise RuntimeError("set JAVA_HOME to the approved Windows JDK 25 installation")
    os.environ["PATH"] = str(Path(java_home) / "bin") + os.pathsep + os.environ["PATH"]
    config = windows.effective_config()
    runtime = windows.runtime_manifest(config)
    artifact_root = Path(runtime["artifact_root"])
    ntfs_preflight(artifact_root)

    with tempfile.TemporaryDirectory(prefix="iracs-c-s2-cli-synthetic-", dir=artifact_root) as temp:
        work = Path(temp)
        java, classpath = windows._java_classpath(work)
        pricing = work / "pricing-models.json"
        pricing.write_bytes(windows._pinned_pricing_bytes(config))
        pricing_hash = config["pricing_config_sha256"].lower()
        row = {"schema": "IRACS-PKC-GEOMETRY-INPUT-0.1", "day": "2030-01-02",
               "minute": 600, "side": "PCS", "sessionEligibility": "ELIGIBLE",
               "spot": "5000", "vix": "15", "observationContract": "IRACS-DATA-0.2",
               "pricingConfigIdentity": "sha256:" + pricing_hash}
        input_path, output_path = work / "valid.jsonl", work / "valid-output.jsonl"
        input_path.write_bytes(canonical(row))
        subprocess.run([java, "-XX:-UsePerfData", "-cp", classpath,
                        windows.GEOMETRY_CLASS, str(pricing), pricing_hash,
                        "sha256:synthetic-pricer", str(input_path), str(output_path)],
                       check=True, close_fds=True)
        result = strict_json(output_path.read_bytes())
        if result.get("day") != row["day"] or result.get("side") != row["side"] or \
                result.get("schema") != "IRACS-CANDIDATE-GEOMETRY-0.1":
            raise AssertionError("real Java CLI returned an unexpected synthetic geometry record")
        if any("MAE" in key or "NSLR" in key or "P_AND_L" in key for key in result):
            raise AssertionError("Java CLI returned a prohibited outcome field")

        bad = dict(row, future_mae="prohibited synthetic decoy")
        bad_input, bad_output = work / "bad.jsonl", work / "bad-output.jsonl"
        bad_input.write_bytes(canonical(bad))
        rejected = subprocess.run([java, "-XX:-UsePerfData", "-cp", classpath,
                                   windows.GEOMETRY_CLASS, str(pricing), pricing_hash,
                                   "sha256:synthetic-pricer", str(bad_input), str(bad_output)],
                                  capture_output=True, text=True, close_fds=True)
        if rejected.returncode == 0:
            raise AssertionError("Java CLI accepted a prohibited projection field")
        print("PASS: real Java 25 CLI priced one invented decision-time row")
        print("PASS: strict schema rejected an injected future_mae field")
        print("LIMITATION: subprocess filesystem access is unrestricted in Standard Research Mode")


if __name__ == "__main__":
    main()
