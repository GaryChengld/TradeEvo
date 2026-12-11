"""Synthetic stress harness for the streaming census stages (invented data only; run as separate processes to isolate peak RSS).

  python s3c_stress.py gen DIR N PAD_KB     build N invented daily result files (cycled from the synthetic fixture, padded)
  python s3c_stress.py agg DIR              stream-aggregate them and print the aggregator peak RSS
  python s3c_stress.py sum DIR              stream-summarize the aggregated outputs and print the summary peak RSS
"""
from __future__ import annotations

import datetime
import importlib.util
import json
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "src/python")]

CORE, REG = "a" * 64, "b" * 64


def gen(base: Path, n: int, pad_kb: int) -> None:
    import s3b1_fixtures as fx
    from s3c_real_fixture import RealFixture
    from iracs import s3_census
    from iracs.s3_broker import Broker, canonical
    from iracs.s3_runner import clock_state, exact_quantile_capability
    from iracs.seqdecision_policy import DayInput
    with tempfile.TemporaryDirectory() as tmp:
        fix = RealFixture(Path(tmp) / "real")
        manifest = fix.manifest
        cal = tuple(manifest["calendar"])
        capability = exact_quantile_capability(manifest)
        grants = frozenset({"FORECAST_SUPPORT", "GEOMETRY", "RELEASED_HISTORICAL_PATH_VALUES"})
        bodies = [s3_census.process_day(Broker(fix.root, manifest, grants), d, cal, fx.SETTING, capability) for d in cal]
    start = datetime.date(2030, 1, 1)
    days = []
    d = start
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d.isoformat())
        d += datetime.timedelta(days=1)
    manifest = dict(manifest, calendar=days)
    (base / "files").mkdir(parents=True)
    (base / "manifest.json").write_bytes(canonical(manifest))
    meta = []
    pad = "x" * 1024
    for i, day in enumerate(days):
        src = bodies[i % len(bodies)]
        text = json.dumps({k: v for k, v in src.items() if k != "day_sha256"}).replace(f'"{src["day"]}"', f'"{day}"')
        body = json.loads(text)
        geometry = {(g["minute"], g["side"]): g for g in body["geometry"]}
        states = {(r["clock"], r["side"], r["predictor"]): clock_state(r, geometry[(r["clock"], r["side"])], capability[r["predictor"]])
                  for r in body["records"]}
        body["decisions"] = s3_census.decision_rows(DayInput(day, tuple(days), states, dict(capability)))[2]  # as a worker would for this calendar
        body["access_log"] = list(body["access_log"]) + [{"kind": "forecast", "file": f"pad-{j}-{pad}"} for j in range(pad_kb)]
        body["day_sha256"] = sha256(canonical(body)).hexdigest()
        data = canonical(body)
        path = base / "files" / f"day-{day}.json"
        path.write_bytes(data)
        meta.append({"day": day, "path": str(path), "file_sha256": sha256(data).hexdigest(), "bytes": len(data)})
        del body, text, data
    (base / "meta.json").write_text(json.dumps(meta))


def agg(base: Path) -> dict:
    from iracs.s3_stream import aggregate_stream
    manifest = json.loads((base / "manifest.json").read_bytes())
    meta = json.loads((base / "meta.json").read_text())
    out = base / "out"
    out.mkdir()
    res = aggregate_stream(meta, tuple(manifest["calendar"]), manifest, CORE, REG, {}, {"artifact_tier": "SYNTHETIC"}, out)
    return {"peak_rss_mb": res["peak_rss_mb"], "records": res["result"]["normalized_record_count"], "decisions": res["result"]["decision_record_count"],
            "bytes": sum(res["sizes"].values()), "input_bytes": sum(m["bytes"] for m in meta)}


def summarize(base: Path) -> dict:
    spec = importlib.util.spec_from_file_location("s3c_sum_stress", HERE.parent / "tools" / "s3c_summarize.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.main(str(base / "out"), str(base / "summary.json"))


if __name__ == "__main__":
    mode, base = sys.argv[1], Path(sys.argv[2])
    if mode == "gen":
        gen(base, int(sys.argv[3]), int(sys.argv[4]))
        print(json.dumps({"generated": int(sys.argv[3])}))
    elif mode == "agg":
        print(json.dumps(agg(base)))
    elif mode == "sum":
        print(json.dumps(summarize(base)))
