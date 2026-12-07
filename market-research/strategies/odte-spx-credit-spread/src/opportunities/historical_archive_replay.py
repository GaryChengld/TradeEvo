"""Batch supervisor for the MR036 trusted clock and independent policy worker."""
from contextlib import contextmanager
from multiprocessing import get_context

from valuation_archive_reader import ask, broker, policy_worker_session, receive, send


def storage_worker(clock, consumer):
    send(clock, {"initialized": True})
    cache = {}
    while True:
        try:
            cmd = receive(clock)
        except EOFError:
            return
        if cmd == ["finish"]:
            send(clock, {"closed": True})
            return
        if len(cmd) != 4 or cmd[0] != "open":
            raise ValueError("trusted supervisor must open exactly one historical reader")
        broker(*cmd[1:], clock, consumer, cache)


def consumer_worker(reader, control, phase, observer_factory):
    send(control, {"initialized": True})
    while True:
        try:
            cmd = receive(control)
        except EOFError:
            return
        if cmd == ["finish"]:
            send(control, {"closed": True})
            return
        if len(cmd) != 2 or cmd[0] != "open":
            raise ValueError("historical policy expects one scenario session")
        send(control, {"ready": True})
        policy_worker_session(reader, control, phase, cmd[1],
                              observer_factory() if observer_factory else None)


@contextmanager
def services(phase, observer_factory=None):
    ctx = get_context("spawn")
    clock, archive_side = ctx.Pipe()
    reader, broker_side = ctx.Pipe()
    control, worker_side = ctx.Pipe()
    a = ctx.Process(target=storage_worker, args=(archive_side, broker_side))
    b = ctx.Process(target=consumer_worker, args=(reader, worker_side, phase, observer_factory))
    a.start()
    b.start()
    for link in (archive_side, broker_side, reader, worker_side):
        link.close()
    clean = False
    try:
        for channel in (clock, control):
            if not channel.poll(55) or receive(channel) != {"initialized": True}:
                raise RuntimeError("historical IPC process did not initialize")
        yield clock, control
        if ask(control, ["finish"]) != {"closed": True} or ask(clock, ["finish"]) != {"closed": True}:
            raise ValueError("historical reader did not close cleanly")
        clean = True
    finally:
        clock.close()
        control.close()
        for proc in (a,b):
            proc.join(3)
            if proc.is_alive():
                proc.terminate()
                proc.join()
        if clean and any(p.exitcode for p in (a,b)):
            raise RuntimeError("historical IPC replay process failed")


def run_one(path, ident, scenario, clocks, close, service, observations=None):
    clock, control = service
    if ask(clock, ["open", str(path), ident, scenario], timeout=45) != {"ready": True, "sessionClose": close}:
        raise ValueError("wrong authenticated session clock")
    if ask(control, ["open",close]) != {"ready": True}:
        raise ValueError("consumer did not start an isolated scenario session")
    for at in clocks:
        if ask(clock, ["release",at]) != {"released":at}:
            raise ValueError("invalid chronological clock")
        result = ask(control, ["step"], timeout=30)
        if observations is not None:
            observations.append(result.pop("observation"))
        if result["event"]:
            break
    if ask(clock, ["reset"]) != {"reset": True}:
        raise ValueError("reader did not clear the prior capability")
    return result
