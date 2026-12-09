"""Support role entry point. Entrypoint and probes use synthetic data only."""
import json
from pathlib import Path
import socket
import subprocess
import sys

from .artifacts import canonical, sha, strict_json
from .calendar import CLOCKS
from .sandbox import restrict
from .support import build, read_validity


def run(input_path, output, day, expected_digest, probes=()):
    input_path, output = Path(input_path), Path(output)
    restrict([input_path], output)
    data = input_path.read_bytes()
    if sha(data) != expected_digest:
        raise ValueError("unexpected role input hash")
    validity = read_validity(strict_json(data), (day,))
    with (output / "support.jsonl").open("xb") as stream:
        for minute in CLOCKS:
            stream.write(canonical(build(validity, minute)))
    print(json.dumps(denial_probes(probes), separators=(",", ":")))


def denial_probes(probes):
    evidence = []
    for path in probes:
        try:
            Path(path).read_bytes()
        except PermissionError:
            evidence.append([Path(path).name, "DENIED"])
        else:
            raise RuntimeError("unexpected read capability")
    if probes:
        try:
            subprocess.run(["/bin/cat", probes[0]], close_fds=True, check=True, capture_output=True)
        except PermissionError:
            evidence.append(["subprocess", "DENIED"])
        else:
            raise RuntimeError("unexpected child execution capability")
        try:
            socket.socket()
        except PermissionError:
            evidence.append(["socket", "DENIED"])
        else:
            raise RuntimeError("unexpected socket capability")
    return evidence


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:])
