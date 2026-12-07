"""Single-scenario causal IPC and the unchanged Policy D evaluator adapter."""
from contextlib import contextmanager
import json
from multiprocessing import get_context
from multiprocessing.connection import wait
from pathlib import Path


def send(connection, data):
    connection.send_bytes(json.dumps(data, allow_nan=False, separators=(",", ":")).encode())


def receive(connection):
    return json.loads(connection.recv_bytes(maxlength=2**20))


def broker(path, position, scenario, clock_channel, consumer_channel, storage=None):
    # Spawned broker owns the read capability. Consumer commands are decoded as JSON, never pickle.
    from valuation_archive_writer import read_partition
    path = Path(path)
    storage = {} if storage is None else storage
    if storage.get("path") != path:
        marker = read_partition(path)
        entries = json.loads((path / "positions.json").read_bytes())
        manifests = json.loads((path / "completeness.json").read_bytes())
        from collections import defaultdict
        positions = defaultdict(list)
        with (path / "slots.jsonl").open("rb") as file:
            for line in file:
                row = json.loads(line)
                positions[row["positionId"]].append(row)
        storage.update(path=path, marker=marker, entries=entries, manifests=manifests, positions=positions)
    marker, entries, manifests = (storage[k] for k in ("marker", "entries", "manifests"))
    p = next(row for row in entries if row["positionId"] == position)
    entry = next(row for row in p["entryScenarioRecords"] if row["scenarioId"] == scenario)
    definition = {"entry": entry, "start": p["entryAvailableAt"], "width": float(p["spreadWidth"]),
                  "quantity": p["quantity"], "multiplier": p["contractMultiplier"]}
    grid = iter(next(m["expectedObservationSchedule"] for m in manifests
                     if m["positionId"] == position and m["scenarioId"] == scenario))
    expected, authorized = next(grid, None), None
    channels = (clock_channel, consumer_channel)
    send(clock_channel, {"ready": True, "sessionClose": marker["sessionClose"]})
    rows = iter(storage["positions"][position])
    while True:
        for channel in wait(channels):
            try:
                cmd = receive(channel)
            except (EOFError, OSError):
                return
            except (ValueError, UnicodeError):
                send(channel, {"error": "INVALID_MESSAGE"})
                continue
            if cmd == ["reset"] and channel is clock_channel:
                send(channel, {"reset": True})
                return
            if cmd == ["close"]:
                send(channel, {"closed": True})
                return
            if channel is clock_channel:
                valid = (isinstance(cmd, list) and len(cmd) == 2 and cmd[0] == "release"
                         and type(cmd[1]) is int and authorized is None and cmd[1] == expected)
                if valid:
                    authorized = expected
                send(channel, {"released": authorized} if valid else {"error": "INVALID_CLOCK_ADVANCE"})
            elif cmd == ["entry"]:
                send(channel, definition)
            elif cmd != ["next"]:
                send(channel, {"error": "UNSUPPORTED_CONSUMER_COMMAND"})
            elif expected is None:
                send(channel, {"status": "END"})
            elif authorized != expected:
                send(channel, {"error": "CLOCK_NOT_RELEASED"})
            else:
                row = next(rows)
                if row["availableAt"] != authorized:
                    raise ValueError("partition observation order differs")
                current = next(v for v in row["scenarioValuations"] if v["scenarioId"] == scenario)
                interval = row["intervalValuationSupport"]
                bounds = next((v for v in interval["scenarioBounds"] if v["scenarioId"] == scenario), None)
                if marker["schemaVersion"] == "1.2.0":
                    bounds = next((v for v in interval["legacyScenarioBounds"] if v["scenarioId"] == scenario), None)
                send(channel, {"status": "OBSERVATION" if current["valuationSupportStatus"] == "SUPPORTED" else "GAP",
                               "availableAt": authorized, "observationTime": row["observationTime"],
                               "debit": current["adjustedLiquidationDebit"],
                               "intervalStatus": interval["status"], "bounds": bounds,
                               "missingReasonCodes": row["missingReasonCodes"]})
                expected, authorized = next(grid, None), None

def ask(channel, command, *, timeout=10):
    send(channel, command)
    if not channel.poll(timeout):
        raise TimeoutError("archive IPC response timed out")
    return receive(channel)


@contextmanager
def open_channels(path, position, scenario):
    ctx = get_context("spawn")
    clock, clock_child = ctx.Pipe()
    reader, reader_child = ctx.Pipe()
    process = ctx.Process(target=broker, args=(str(path), position, scenario, clock_child, reader_child))
    process.start()
    clock_child.close()
    reader_child.close()
    try:
        if not clock.poll(15) or not receive(clock)["ready"]:
            raise RuntimeError("archive broker did not open")
        yield clock, reader
    finally:
        clock.close()
        reader.close()
        process.join(3)
        if process.is_alive():
            process.terminate()
            process.join()
        if process.exitcode:
            raise RuntimeError("archive broker failed")


def policy_worker_session(reader, control, phase, session_close, observer=None):
    """Isolated consumer process. The only valuation capability is the scenario reader."""
    from realistic_exit.policy import path_result
    from valuation_archive_prototype import D
    entry = ask(reader, ["entry"])
    if entry["quantity"] != 1 or entry["multiplier"] != phase["contract_multiplier"]:
        raise ValueError("unexpected Policy D quantity or multiplier")
    start, width, accounting = entry["start"], entry["width"], entry["entry"]
    credit = float(accounting["adjustedEntryCredit"])
    settings = {"round_trip_cost": float(accounting["transactionCostConfiguration"]["roundTripCost"])}
    result = {"credit_points": credit, "status": "unassessable", "event": None}
    marks, previous, gap = [], start, 0
    while receive(control) == ["step"]:
        row = ask(reader, ["next"])
        clock = row["availableAt"]
        if clock != start and row["status"] == "OBSERVATION":
            gap = max(gap, clock - previous)
            previous = clock
            bounds = row["bounds"]
            if bounds:
                keys = ("adjustedMinimum", "adjustedMaximum") if "adjustedMinimum" in bounds else (
                    "adjustedDebitAtHigh", "adjustedDebitAtLow")
                extrema = sorted(float(bounds[k]) for k in keys)
            else:
                extrema = None, None
            marks.append((clock, row["observationTime"], float(row["debit"]), *extrema,
                          gap, gap <= phase["quality"]["maximum_observation_gap_minutes"] * 60))
            result = path_result([(start,)], credit, marks, D, width, settings, phase, session_close)
        if observer is not None:
            observation = observer.observe(row, start, credit, result)
            if observation["action"] == "PROFIT_PROTECTION":
                result = path_result([(start,)], credit, marks, D, width, settings, phase, session_close,
                                     additional_exit=(clock, observation["action"]))
            send(control, result | {"observation": observation})
        else:
            send(control, result)
        if result["event"] or clock == D.proxy(session_close, phase["indicator_capture_delay_seconds"]):
            break



def policy_worker(reader, control, phase, session_close):
    try:
        policy_worker_session(reader, control, phase, session_close)
    finally:
        control.close()
        reader.close()


def replay(path, definition, scenario, clocks, phase, session_close):
    """Trusted supervisor releases exact schedule slots to a separate policy consumer."""
    ctx = get_context("spawn")
    with open_channels(path, definition["positionId"], scenario) as (clock, reader):
        supervisor, worker = ctx.Pipe()
        process = ctx.Process(target=policy_worker, args=(reader, worker, phase, session_close))
        process.start()
        worker.close()
        reader.close()
        try:
            for at in clocks:
                if ask(clock, ["release", at]) != {"released": at}:
                    raise ValueError("failed to release causal clock")
                result = ask(supervisor, ["step"])
                if result["event"]:
                    break
        finally:
            supervisor.close()
            process.join(3)
            if process.is_alive():
                process.terminate()
                process.join()
            if process.exitcode:
                raise RuntimeError("archive lifecycle consumer failed")
    return result
