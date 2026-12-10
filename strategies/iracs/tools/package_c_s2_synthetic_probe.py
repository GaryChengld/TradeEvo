"""Run the real C-S2 Java CLI inside bwrap with invented input and a denied path probe."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "strategies/iracs/tools"))
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))

from iracs.artifacts import canonical
from package_c_s2 import (_bwrap_prefix, _java_classpath, _java_geometry, _preflight_bwrap,
                          effective_config)


def main():
    if sys.platform != "linux" or os.geteuid() == 0:
        raise RuntimeError("synthetic isolation probe requires non-root Linux")
    bwrap = shutil.which("bwrap")
    if not bwrap:
        raise RuntimeError("bubblewrap is unavailable")
    _preflight_bwrap()
    # Verify that the process sees an isolated PID namespace; NSpid's innermost ID is 1.
    pid_probe = _bwrap_prefix(bwrap) + ["--ro-bind", "/usr", "/usr", "--ro-bind", "/lib", "/lib",
                "--ro-bind", "/etc", "/etc", "--ro-bind", "/bin", "/bin", "--proc", "/proc",
                "--dev", "/dev", "--", "/bin/sh", "-c",
                "awk '/^NSpid:/{print $NF}' /proc/self/status"]
    pid = subprocess.run(pid_probe, check=True, text=True, capture_output=True).stdout.strip()
    if pid != "1":
        raise AssertionError(f"worker did not enter a fresh PID namespace (inner PID={pid!r})")

    config = effective_config()
    pricing_identity = "sha256:" + config["pricing_config_sha256"].lower()
    pricer_identity = "sha256:" + "0" * 64  # Synthetic run lineage only.
    row = {"schema": "IRACS-PKC-GEOMETRY-INPUT-0.1", "day": "2026-04-01", "minute": 600,
           "side": "PCS", "sessionEligibility": "ELIGIBLE", "spot": "5000", "vix": "15",
           "observationContract": "IRACS-DATA-0.2", "pricingConfigIdentity": pricing_identity}
    with tempfile.TemporaryDirectory(prefix="iracs-cs2-synthetic-") as temp:
        work = Path(temp)
        classpath, runtime_paths = _java_classpath(work)
        input_path = work / "synthetic-input.jsonl"
        input_path.write_bytes(canonical(row))
        expected_output = work / "synthetic-output.jsonl"
        _java_geometry(input_path, expected_output, classpath, runtime_paths, config, pricer_identity)
        lines = expected_output.read_text(encoding="utf-8").splitlines()
        if len(lines) != 1:
            raise AssertionError("sandboxed Java CLI did not produce one synthetic geometry row")
        result = json.loads(lines[0])
        if result.get("schema") != "IRACS-CANDIDATE-GEOMETRY-0.1" or result.get("day") != row["day"]:
            raise AssertionError("sandboxed Java CLI returned an unexpected geometry record")
        if {"MAE", "ADR", "NSLR", "P&L", "futureHigh"} & result.keys():
            raise AssertionError("sandboxed Java CLI emitted a prohibited outcome field")

        # This file exists on the host but /tmp is a fresh tmpfs in the namespace.
        # Pointing the actual CLI at it must fail instead of reading the host decoy.
        decoy = work / "host-only-decoy.jsonl"
        decoy.write_bytes(canonical(row))
        denied_output = work / "denied-probe-output.jsonl"
        try:
            _java_geometry(input_path, denied_output, classpath, runtime_paths, config, pricer_identity,
                           cli_input_argument=str(decoy))
        except Exception:
            pass
        else:
            raise AssertionError("sandboxed Java CLI unexpectedly read a host-only decoy path")
        if denied_output.exists() and denied_output.stat().st_size:
            raise AssertionError("denied path probe unexpectedly published Java output")
    print("C-S2 synthetic sandbox probe PASS: Java CLI, PID namespace, host-decoy denial")


if __name__ == "__main__":
    main()
