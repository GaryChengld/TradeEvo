"""The 12 E023 candidate backtests with the frozen JAR. Engine console output goes to log files and is not echoed.

Refuses to start unless the pre-backtest gate and the recorded input-provenance decision exist and the tools are unchanged.
Usage: python -B run.py <E023 clean clone>
"""
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = Path("C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E023/phase3-backtest")
SHARED = "C:/Workspaces/sharedData/ODTE-SPX"
JAVA = "C:/Program Files/Java/jdk-25.0.4.1/bin/java.exe"
CELLS = ["a1.0-b1.0", "a0.6-b0.6", "a0.6-b1.0", "a1.0-b0.6"]
FIRST, LAST = "2026-04-06", "2026-11-24"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    clone = Path(sys.argv[1])
    gate = json.loads((HERE / "pre-backtest-gate.json").read_text(encoding="utf-8"))
    if not (HERE / "input-provenance-decision.md").is_file():
        sys.exit("STOP: no recorded decision on the input-provenance check")
    changed = [n for n, h in gate["frozenTools"].items() if sha(HERE / n) != h]
    jar = clone / "tradeevo-app/target/tradeevo.jar"
    if changed or sha(jar) != gate["jarSha256"]:
        sys.exit("STOP: frozen tool or JAR changed " + str(changed))
    OUT.mkdir(parents=True, exist_ok=False)
    index = {"format": "e023-run-index/1", "gateSha256": sha(HERE / "pre-backtest-gate.json"), "runs": {}}
    for version in ("v26", "v27", "v28"):
        for cell in CELLS:
            name = f"{version}-{cell}"
            config = clone / "strategies/odte-spx-credit-spread/experiments/E023" / f"{name}.json"
            if sha(config) != gate["candidateConfigs"][name + ".json"]:
                sys.exit("STOP: configuration " + name)
            target = OUT / name
            target.mkdir()
            cmd = [JAVA, "-jar", str(jar), "backtest", "--config", str(config), "--from", FIRST, "--to", LAST,
                   "--data-dir", SHARED, "--out", str(target)]
            started = time.perf_counter()
            p = subprocess.run(cmd, capture_output=True, cwd=clone)
            seconds = round(time.perf_counter() - started, 1)
            with open(OUT / f"{name}.log", "xb") as f:
                f.write((" ".join(cmd) + "\n").encode() + p.stdout + p.stderr)
            produced = list(target.glob("*.json"))
            if p.returncode != 0 or len(produced) != 1:
                sys.exit(f"STOP: run {name} exit {p.returncode}, see its log")
            index["runs"][f"{version}:{cell}"] = {"path": produced[0].as_posix(), "sha256": sha(produced[0]),
                                                  "configSha256": sha(config), "seconds": seconds,
                                                  "command": " ".join(cmd)}
            print(name, "exit 0", seconds, "s", flush=True)
    with open(OUT / "run-index.json", "xb") as f:
        f.write((json.dumps(index, indent=1) + "\n").encode("utf-8"))
    print("runs complete", len(index["runs"]))


if __name__ == "__main__":
    main()
