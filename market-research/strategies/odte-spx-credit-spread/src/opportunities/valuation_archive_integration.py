"""Registered synthetic archive and inherited-calculator verification workloads."""
from argparse import ArgumentParser
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import tracemalloc

from phase1.data import BAR, clock
from phase1.pricing import Calculator
from phase1.scan import Mark
from practical_selection import choose, grid_audit, position, pricing_settings
from practical_source import REPO, calculator_identity, committed_seed
from practical_valuation import raw_outcome
from run_mr013_market import digest
from unconstrained_selection import otm_grid
from unconstrained_source import registration
from valuation_archive_prototype import encode, schedule
from valuation_archive_reader import ask, open_channels, replay
from valuation_archive_schema import STUDY, VERSION, validate
from valuation_archive_source import SCOPE, build, key, number
from valuation_archive_writer import publish, read_partition, validate_bundle

NORMAL = clock("16:00")
EARLY = clock("13:00")
OPENED = clock("09:30")
START = clock("10:00")
STRESS = ("absent_spx", "invalid_spx", "absent_vix", "non_numeric_vix", "rejected_vix",
          "late_vix", "unknown_vix", "no_interval", "misaligned", "missing")
SYNTHETIC = {"scope": SCOPE, "model": "synthetic-deterministic-requests-v1"}
MODES = ("complete", "incomplete", "ambiguity", "boundary", "deadline", "wide_gap",
         "partial", "request_failure", "response_failure")


def source(day_mode, phase, close):
    delay = phase["indicator_capture_delay_seconds"]
    rows = {}
    for at in schedule(START + delay, close, delay):
        stamp = at - delay
        n = (stamp - START) // BAR
        spot = 6000.
        vix = 18.
        if day_mode.startswith("java-"):
            spot += min(n, 12) * .85
        row = {"at": at, "candle": {"spx": spot, "high": spot + 1, "low": spot - 1},
               "vix": vix, "vix_stamp": stamp, "vix_at": at, "vix_status": "available"}
        if day_mode == "incomplete" and 1 <= n <= len(STRESS):
            mode = STRESS[n - 1]
            if mode == "missing":
                continue
            if mode == "absent_spx":
                row.update(candle=None, spx_status="absent")
            if mode == "invalid_spx":
                row["candle"]["spx"] = 0
            if mode == "no_interval":
                row["candle"]["high"] = None
            if mode in ("absent_vix", "non_numeric_vix", "rejected_vix", "unknown_vix"):
                statuses = {"absent_vix": "absent", "non_numeric_vix": "non_numeric",
                            "rejected_vix": "rejected", "unknown_vix": "missing_or_nonnumeric"}
                row.update(vix=None, vix_status=statuses[mode])
            if mode == "late_vix":
                row["vix_at"] += 1
            if mode == "misaligned":
                row["at"] += 1
        if day_mode == "wide_gap" and 1 <= n <= 5 or day_mode == "partial" and n > 12:
            continue
        rows[stamp] = row
    return rows


class DeterministicCalculator:
    """Prices synthetic requests only. Boundary fixtures do not model option prices."""
    def __init__(self, mode):
        self.mode = mode

    def price(self, requests, opened, close):
        if self.mode == "request_failure":
            raise OSError("synthetic transport failure")
        if self.mode == "response_failure":
            return {}
        return {r: self.price_one(r, close) for r in requests}

    def price_one(self, request, close):
        at, spot, _, strike, _, _ = request
        if strike != 6030:
            return 0.
        n = (at - START) // BAR
        if n == 0:
            return 1.125
        if self.mode == "boundary":
            return {1: 2.1750000000000003, 2: .305}.get(n, 0.)
        if self.mode == "ambiguity" and n == 1:
            return 3.0 if spot > 6000 else .2 if spot < 6000 else 1.
        if self.mode == "deadline":
            return 12. if close - BAR <= at else 1.1
        if self.mode == "wide_gap":
            return .25 if n == 6 else 1.125
        if self.mode in ("incomplete", "partial"):
            return 1.125
        return 1.6 if n == 1 else .25 if n == 2 else 0.


def sources():
    _, phase, parent = committed_seed()
    config, pcv2 = registration()
    return phase, config, key(parent | pcv2)


def selected(day, grid, calculator, phase, cfg, cfg_hash, close, model, side="CALL"):
    params = pricing_settings(phase)
    row = grid[START]
    mark = Mark(row["at"], row["candle"]["spx"], row["vix"], START)
    strikes, _ = otm_grid(mark.spot, side, cfg)
    requests = {mark.request(k, side, 1.) for s in strikes for k in (s, s + (10 if side == "CALL" else -10))}
    prices = calculator.price(sorted(requests), OPENED, close)
    quotes = grid_audit(prices, mark, side, cfg["width"], strikes, params)
    pick, _, _ = choose(quotes, mark.spot, side, cfg)
    if pick is None:
        raise ValueError("fixture lacked an original in-band PCV2 quote")
    p = position(day, mark, pick, cfg, params, cfg_hash, model, "PCV2")
    p.update(schema="PCV2/1", target_credit=cfg["target_credit"], credit_band=cfg["credit_band"],
             credit_deviation=abs(p["baseline_credit"] - cfg["target_credit"]))
    p["position_id"] = "MR019-S01/PCV2/" + key({k: v for k, v in p.items() if k != "position_id"})
    return p


def material(mode, calculator=None, lineage=None, close=EARLY, side="CALL"):
    phase, cfg, cfg_hash = sources()
    lineage = lineage or SYNTHETIC
    grid = source(mode, phase, close)
    calculator = calculator or DeterministicCalculator(mode)
    entry_calculator = DeterministicCalculator("complete") if mode.endswith("_failure") else calculator
    days = (*MODES, "java-normal", "java-early")
    day = "2000-01-" + str(days.index(mode) + 3).zfill(2)
    p = selected(day, grid, entry_calculator, phase, cfg, cfg_hash, close, lineage["model"], side)
    return build(p, grid, calculator, phase, OPENED, close, lineage), phase


def lifecycle(path, definition, scenario, raw, phase, close):
    clocks = schedule(definition["entryAvailableAt"], close, phase["indicator_capture_delay_seconds"])
    actual = replay(path, definition, scenario, clocks, phase, close)
    expected = raw_outcome(raw, float(definition["spreadWidth"]), pricing_settings(phase)[scenario], phase, close)
    if not raw:
        # A failed path batch contains no supported valuation; immutable entry accounting survives.
        expected = raw_outcome([(clocks[0], definition["entryObservationTime"],
                                 float(definition["rawEntryCredit"]), None, None)],
                               float(definition["spreadWidth"]), pricing_settings(phase)[scenario], phase, close)
    if actual != expected:
        raise ValueError(f"Policy D parity differs for {definition['positionId']}/{scenario}: {actual} / {expected}")
    event = actual["event"]
    result = {"schemaVersion": VERSION, "archiveIdentity": definition["archiveIdentity"],
              "positionId": definition["positionId"], "scenarioId": scenario, "consumerId": "policy-d",
              "exitAvailableAt": event["exit_second"] if event else None,
              "reason": event["reason"] if event else "unresolved",
              "adjustedExitDebit": number(event["debit_points"]) if event else None,
              "grossPayoff": number(event["gross_pnl_dollars"]) if event else None,
              "netPayoff": number(event["net_pnl_dollars"]) if event else None,
              "holdMinutes": number(event["hold_minutes"]) if event else None,
              "status": "RESOLVED" if event and event["assessable"] and not event["ambiguous"] else "UNRESOLVED",
              "legacyStatus": actual["status"],
              "archiveSha256": read_partition(path)["artifactHashes"]["slots.jsonl"]}
    validate("LifecycleResult", result)
    return result


def exercise_reader(path, definition, clocks):
    start = perf_counter()
    with open_channels(path, definition["positionId"], "baseline") as (clock_channel, reader):
        assert ask(reader, ["next"]) == {"error": "CLOCK_NOT_RELEASED"}
        assert ask(reader, ["release", clocks[0]]) == {"error": "UNSUPPORTED_CONSUMER_COMMAND"}
        assert ask(reader, ["next", clocks[1]]) == {"error": "UNSUPPORTED_CONSUMER_COMMAND"}
        assert ask(clock_channel, ["release", clocks[1]]) == {"error": "INVALID_CLOCK_ADVANCE"}
        assert ask(clock_channel, ["release", clocks[0]]) == {"released": clocks[0]}
        assert ask(clock_channel, ["release", clocks[1]]) == {"error": "INVALID_CLOCK_ADVANCE"}
        assert ask(reader, ["entry"])["entry"]["scenarioId"] == "baseline"
        begin = perf_counter()
        for t in clocks:
            if t != clocks[0]:
                assert ask(clock_channel, ["release", t]) == {"released": t}
            row = ask(reader, ["next"])
            assert row["availableAt"] == t and (not row["bounds"] or row["bounds"]["scenarioId"] == "baseline")
        elapsed = perf_counter() - begin
        assert ask(reader, ["next"]) == {"status": "END"}
    return elapsed, perf_counter() - start


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as scratch:
        calc = Calculator(REPO, Path(scratch) / "calculator")
        lineage = {"scope": SCOPE, "model": "phase1/PricingBridge.java", "calculator": calculator_identity(calc),
                   "calculatorParameters": calc.parameters, "calculatorTime": calc.time}
        all_results, hashes, measurements = {}, {}, []
        for mode in (*MODES, "java-normal", "java-early"):
            close = NORMAL if mode == "java-normal" else EARLY
            (p, records, provenance, raw, calc_time), phase = material(
                mode, calc if mode.startswith("java-") else None, lineage if mode.startswith("java-") else None,
                close, "PUT" if mode == "java-early" else "CALL")
            tracemalloc.start()
            before = perf_counter()
            path = publish(root, [(p, records, provenance)], close=close, capture_delay=10)
            writer_seconds = perf_counter() - before
            _, memory = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            begin = perf_counter()
            validate_bundle(p, records, provenance, close, 10)
            validation_seconds = perf_counter() - begin
            begin = perf_counter()
            encode(p), encode(provenance), [encode(r) for r in records]
            serialization_seconds = perf_counter() - begin
            marker = read_partition(path)
            first = lifecycle(path, p, "conservative", raw, phase, close)
            second = lifecycle(path, p, "baseline", raw, phase, close)
            if mode == "complete":
                assert first["exitAvailableAt"] < second["exitAvailableAt"]
            if read_partition(path) != marker:
                raise ValueError("consumer changed the immutable partition")
            slot_bytes = (path / "slots.jsonl").read_bytes()
            manifests = json.loads((path / "completeness.json").read_bytes())
            stripped = [r | {"scenarioValuations": r["scenarioValuations"][:1],
                             "intervalValuationSupport": r["intervalValuationSupport"] |
                             {"scenarioBounds": r["intervalValuationSupport"]["scenarioBounds"][:1]}} for r in records]
            scenario_bytes = len(slot_bytes) - sum(len(encode(r)) + 1 for r in stripped)
            reader_seconds, total_reader = exercise_reader(path, p, [r["availableAt"] for r in records])
            all_results[mode] = {"lifecycleResults": [first, second], "manifests": manifests,
                                 "recordedSlots": len(records), "originalSupportedCloses": len(raw),
                                 "originalSupportedIntervals": sum(x[3] is not None for x in raw),
                                 "originalParity": True}
            hashes[mode] = {"partition": path.relative_to(root).as_posix()} | marker["artifactHashes"]
            measurements.append({"fixture": mode, "slots": len(records), "writerSecondsWithTracing": writer_seconds,
                                 "writerPythonPeakBytes": memory, "calculatorBatchSeconds": calc_time,
                                 "standaloneValidationSeconds": validation_seconds,
                                 "standaloneSerializationSeconds": serialization_seconds,
                                 "readerSeconds": reader_seconds, "readerSecondsIncludingStartup": total_reader,
                                 "serializedSlotBytes": len(slot_bytes), "additionalScenarioBytes": scenario_bytes,
                                 "manifestBytes": (path / "completeness.json").stat().st_size,
                                 "totalArchiveBytes": sum(f.stat().st_size for f in path.iterdir()),
                                 "gzipSlotBytes": len(gzip.compress(slot_bytes, mtime=0))})
        artifacts = {"verification.json": all_results, "partition-hashes.json": hashes}
        for name, content in artifacts.items():
            (root / name).write_bytes(encode(content))
        (root / "deterministic-hashes.json").write_bytes(encode({name: digest(encode(data))
                                                                 for name, data in artifacts.items()}))
        (root / "benchmark.json").write_bytes(encode(measurements))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path)
    run(parser.parse_args().run)


if __name__ == "__main__":
    main()
