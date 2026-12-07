"""End-to-end smoke test of harness + analysis on 146 SYNTHETIC days (no historical data is opened).

The synthetic files carry the real date names so that the harness's fixed range applies. Their expected hashes come from
an engine run of v25 over the synthetic directory.

Usage: python -B smoke.py <clone> <work directory made by build.sh> <new smoke directory>
"""
import json
import subprocess
import sys
from datetime import time
from pathlib import Path

import run

DAY_VARIANTS = [(12.0, 6004.0, 6030), (20.0, 6004.0, 6050), (30.0, 6004.0, 6080), (20.0, 5996.0, 6100)]


def times(start, end):
    minute = start.hour * 60 + start.minute
    while minute <= end.hour * 60 + end.minute:
        yield f"{minute // 60:02d}:{minute % 60:02d}"
        minute += 5


def day(date, index):
    vix, vwap, wall = DAY_VARIANTS[index % len(DAY_VARIANTS)]
    candles = [{"t": t, "o": 6000, "h": 6000, "l": 6000, "c": 6000, "v": 1000, "vwap": vwap}
               for t in times(time(9, 35), time(16, 0))]
    points = [{"time": t, "vix": vix, "add": -900 if vwap > 6000 else 900} for t in times(time(9, 30), time(15, 55))]
    return {"timestamp": f"{date} 16:00 ET",
            "market_data": {"spx": {"candles_5m": candles}, "other_indexes_history": points},
            "market_summary": {"timestamp": f"{date}T08:00:00-04:00",
                               "gex_data": {"call_wall": wall, "put_wall": 12000 - wall, "gamma_regime": "positive"}},
            "positions": []}


def main():
    clone, work, root = Path(sys.argv[1]).as_posix(), Path(sys.argv[2]).as_posix(), Path(sys.argv[3])
    dates = sorted(run.provenance()["input"]["perFileCanonicalJsonSha256Expected"])
    raw = root / "data" / "rawdata"
    raw.mkdir(parents=True)
    for i, d in enumerate(dates):
        (raw / f"{d}.json").write_text(json.dumps(day(d, i)), encoding="utf-8")
    (root / "engine").mkdir()
    subprocess.run([run.JAVA, "-jar", f"{clone}/tradeevo-app/target/tradeevo.jar", "backtest", "--config",
                    run.config(clone, "v25", "a1.0-b1.0").as_posix(), "--from", dates[0], "--to", dates[-1], "--data-dir",
                    (root / "data").as_posix(), "--out", (root / "engine").as_posix()], cwd=clone, check=True,
                   capture_output=True)
    manifest = json.loads(next((root / "engine").glob("*.json")).read_text(encoding="utf-8"))["manifest"]
    run.SHARED = root / "data"
    run.OUT = root / "out"
    (run.OUT / "verify").mkdir(parents=True)
    (run.OUT / "candidates").mkdir()
    (run.OUT / "expected-input.json").write_text(json.dumps({f["date"]: f["sha256"] for f in manifest["dataFiles"]}),
                                                  encoding="utf-8")
    run.expected_file = lambda: run.OUT / "expected-input.json"
    run.harness(clone, work, "verify", "v25", None, run.OUT / "verify" / "v25.json")
    for version in run.CANDIDATES:
        run.harness(clone, work, "coverage", version, "v25", run.OUT / "candidates" / f"{version}.json")
    subprocess.run([sys.executable, "-B", str(run.HERE / "analyze.py"), str(run.OUT), str(root / "summary.json")], check=True)
    summary = json.loads((root / "summary.json").read_text(encoding="utf-8"))
    for version in run.CANDIDATES:
        v = summary["versions"][version]
        print(version, "entries", v["entries"], "G2", v["preliminaryG2"]["verdict"], "pairs", v["matchedConstruction"]["pairs"],
              v["construction"]["allScheduled"]["status"])
    print("v27v28", summary["v27v28"], "SMOKE OK")


if __name__ == "__main__":
    main()
