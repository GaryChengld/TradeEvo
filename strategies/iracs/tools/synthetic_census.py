"""Run the full fixed support matrix on invented sessions under WSL2."""
import argparse
from datetime import date, timedelta
from pathlib import Path
import resource
import time

from iracs.aggregate import Census
from iracs.artifacts import canonical, sha
from iracs.calendar import CLOCKS, Session, clock_text
from iracs.census_contract import configuration
from iracs.data import PRIMARY, validate
from iracs.features import build
from iracs.pipeline import decide_session
from iracs.provision import run_support
from iracs.release import Journal
from iracs.runtime import preflight
from iracs.support import VERSION, project

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / "research/IR008-A-support-foundation/readiness-scope.md"


def observations(index):
    bars, vix = [], []
    for minute in range(570, 960, 5):
        if minute == 570 and index % 11 == 0 or minute == 740 and index % 13 == 0:
            continue
        slot = (minute - 570) // 5
        if index in (100, 101):
            spot = 2000 + slot * 10
            width = 25
        else:
            spot = 1000 + slot + (slot + index % 3) % 4
            width = 2 + (slot + index % 3) % 3
        bars.append({"time": clock_text(minute), "o": spot, "h": spot + width + 1,
                     "l": spot - width, "c": spot + 1})
    for minute in range(570, 960, 5):
        if index % 17 and minute == 660 and index % 7 == 0:
            continue
        vix.append({"time": clock_text(minute), "vix": 87 if index in (100, 101) else 20 + index % 2})
    return bars, vix


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory on Linux synthetic scratch storage")
    args = parser.parse_args()
    runtime = preflight()
    root = args.output.resolve()
    root.mkdir(mode=0o700)
    dates = tuple((date(2000, 1, 3) + timedelta(days=i)).isoformat() for i in range(103))
    journal = Journal(root / "published", dates, configuration(), PRIMARY,
                      sha(SCOPE.read_bytes().replace(b"\r\n", b"\n")))
    census = Census(dates)
    witnesses = {"different_model_neighbors": False, "zero_scale_supported": False, "outside_range": False,
                 "exact_threshold_selected": False, "different_same_day_realized_support": False}
    chain = []
    started = time.monotonic()
    for index, day in enumerate(dates):
        rows, vix = observations(index)
        session = Session(day)
        current = [build(validate(session, m, rows, vix)) for m in CLOCKS]
        receipt, artifact = decide_session(journal, day, current, root / "roles")
        if index in (0, 102):
            # An interruption after DECIDE leaves an OPEN-less, reusable receipt.
            journal = Journal(root / "published", dates, configuration(), PRIMARY,
                              sha(SCOPE.read_bytes().replace(b"\r\n", b"\n")))
            assert decide_session(journal, day, current, root / "roles") == (receipt, artifact)
        source = root / "projection"
        source.mkdir(exist_ok=True)
        name = day + ".json"
        projected = canonical(project(validate(session, session.close, rows, vix)))
        (source / name).write_bytes(projected)
        read = lambda: run_support(source, name, dates, {name: sha(projected)}, day, root / "roles")[1]
        journal.open_support(day, read)
        chain.append(journal.release(day))
        availability = journal._artifact(day, "availability", artifact, "IRACS-AVAILABILITY-MARK-0.2")
        opened = journal._receipt(day, "OPEN")[1]["payload"]["support"]
        support = journal._artifact(day, "support", opened, VERSION)
        census.add(day, availability, support)
        for mark, realized in zip(availability, support):
            decisions = mark["availability"]
            supported = [d for d in decisions if d["state"] == "SUPPORTED"]
            witnesses["zero_scale_supported"] |= any(
                any(value["scale"] in ("0.0", "0") for value in d["scales"].values()) for d in supported)
            witnesses["outside_range"] |= any(
                any(value["outside"] for value in d["scales"].values()) for d in decisions)
            witnesses["exact_threshold_selected"] |= any(
                any(r[4] is not None and float(r[4]) == float(d["limit"]) for r in d["selected"]) for d in supported)
            witnesses["different_same_day_realized_support"] |= bool(supported and not realized["joint_primary"])
            b = {d["model"]: [r[:2] for r in d["selected"]] for d in supported
                 if d["pool"] == "SHARED" and d["profile"] == "B" and d["limit"] == "1.0"
                 and d["model"] in ("REF", "R0", "R1", "R2")}
            witnesses["different_model_neighbors"] |= len(b) > 1 and any(v != b.get("REF", v) for v in b.values())
        if index % 10 == 9:
            print(f"{index + 1} sessions committed", flush=True)
    report = census.report()
    overall = [c for c in report["cells"] if c["unit"] == "MODEL" and c["period"] == c["opening"] == "ALL"]
    assert len(overall) == 90
    assert {c["name"] for c in overall if c["matching_supported_clocks"]} == set(configuration()["models"])
    assert {c["profile"] for c in overall if c["matching_supported_clocks"]} == set(configuration()["profiles"])
    assert any(c["reason_counts"].get("UNKNOWN:INSUFFICIENT_COMPARABLE_DATES") for c in overall)
    assert witnesses["different_model_neighbors"] and witnesses["different_same_day_realized_support"]
    output = canonical({**report, "release_tip": chain[-1], "witnesses": witnesses})
    (root / "summary.json").write_bytes(output)
    result = {"summary_sha256": sha(output), "tip": chain[-1], "witnesses": witnesses,
              "scheduled": report["scheduled_clocks"], "runtime": runtime,
              "seconds": round(time.monotonic() - started, 2), "peak_self_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "peak_child_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
              "published_bytes": sum(p.stat().st_size for p in (root / "published").rglob("*") if p.is_file()),
              "workspace_bytes": sum(p.stat().st_size for p in root.rglob("*") if p.is_file())}
    import json
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
