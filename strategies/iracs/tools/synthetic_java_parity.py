"""Compare independent Java 17 and Python support decisions on synthetic fixtures."""
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import struct
from tempfile import TemporaryDirectory

from iracs.data import clock, DELAY, PRIMARY, input_digest, validate
from iracs.calendar import Session
from iracs.features import GROUPS, build as features
from iracs.matching import Candidate, matching
from iracs.support import build, project, read_validity
from test_foundation import DAY, history, complete_prefix, synthetic_rows

ROOT = Path(__file__).resolve().parents[3]
JAVA = ROOT / "tradeevo-app/src/test/java/com/tradeevo/strategies/iracs/SupportParity.java"
NAMES = tuple(name for group in GROUPS for name in group)
lines, expected = [], []


def encode(row, support=True):
    values = ["" if row.representation.get(name) is None else repr(row.representation[name]) for name in NAMES]
    return ",".join([row.day, str(row.minute), row.digest, str(int(row.eligible)), str(int(row.source_present)),
                     str(int(row.anchor is not None)), str(int(support)), *values])


def compare(now, model, pool, profile, limit, dates, rows):
    result = matching(now, rows, model, pool, profile, limit, released_dates=dates)
    lines.extend([f"MATCH {model} {pool} {profile} {limit} {len(rows)}", encode(now)])
    lines.extend(encode(r.features, r.primary_complete) for r in rows)
    selected = ",".join(f"{r['day']}:{r['minute']}:{r['inputDigest']}" for r in result["selected"])
    expected.append("|".join([result["state"], result["reason"] or "", str(result["feature_dates"]),
                              str(result["supported_dates"]), str(result["comparable_dates"]), selected]))


f, dates, rows = history()
alternative = Candidate(replace(rows[-1].features, minute=600), True)
for model in ("REF", "REF-ALL", "R0", "R1", "R2"):
    for pool in ("SHARED", "OWN"):
        for profile in ("A", "B", "C"):
            for limit in (0.75, 1.0, 1.25):
                compare(f, model, pool, profile, limit, dates, [alternative, *reversed(rows)])
sparse = [replace(r, features=replace(r.features, representation={**r.features.representation, "B2": None})) for r in rows]
compare(f, "R0", "SHARED", "B", 1.0, dates, sparse)
compare(f, "R0", "OWN", "B", 1.0, dates, sparse)
for changed in (replace(f, anchor=None), replace(f, eligible=False), replace(f, source_present=False),
                replace(f, representation={**f.representation, "B2": None}),
                replace(f, representation={**f.representation, "VIXLevel": 22})):
    compare(changed, "R2", "OWN", "B", 1.0, dates, rows)
compare(f, "REF", "OWN", "A", 1.0, dates, [Candidate(f, True), *rows])
boundary = [replace(r, features=replace(r.features, representation={**r.features.representation,
                         "VIXLevel": float(20 + 2 * (i % 2))})) for i, r in enumerate(rows)]
for limit in (0.75, 1.0, 1.25):
    compare(replace(f, representation={**f.representation, "VIXLevel": 24.0}),
            "R0", "OWN", "A", limit, dates, boundary)
widths = [(float(w) / 1001.0) * 10000 for w in (9, 10, 11)]
f_edge, days_edge, rows_edge = history(60)
def edge(row, width):
    return replace(row, representation={**row.representation, "Range15m": width, "Range30m": width})
edge_set = [replace(row, features=edge(row.features, widths[int(i >= 30)])) for i, row in enumerate(rows_edge)]
compare(edge(f_edge, widths[2]), "R0", "OWN", "B", 1.0, days_edge, edge_set)
matching_count = len(expected)
for missing in ((), (610,), tuple(range(605, 945, 5))):
    validity = read_validity(project(complete_prefix(skip=missing)), (DAY,))
    for minute in (600, 610, 715):
        lines += [f"SUPPORT {minute} {validity.session.close}",
                  ",".join(str(m) for m, state in validity.slots.items() if state == "AVAILABLE")]
        row = build(validity, minute)
        expected.append(",".join(f"{h['valid']}:{h['state']}" for h in row["horizons"].values()))
fixture = json.loads((ROOT / "strategies/iracs/fixtures/synthetic/observations.json").read_bytes())
prefix = validate(Session(DAY), 580, fixture["bars"], fixture["vix"])
digest = ["IRACS-INPUT-DIGEST-1", "CONTRACT|IRACS-DATA-0.2", "DATE|2000-01-03", "T|09:40",
          "ELIGIBILITY|ELIGIBLE", "SOURCE|PRESENT", "BAR|09:35|AVAILABLE|1000|1002|999.5|1001",
          "BAR|09:40|BAR_MISSING||||", "VIX|09:30|AVAILABLE|20.1", "VIX|09:35|ROW_MISSING|", "VIX|09:40|AVAILABLE|20.3"]
lines += [f"HASH {len(digest)}", *digest]
expected.append(input_digest(prefix))

feature_names = ("TimeOfDay", "VIXLevel", "Range15m", "Range30m", "SessionLocationObserved", "Displacement15m",
                 "Displacement30m", "Segment1", "Segment2", "Segment3", "B1", "B2", "RangeEvolution",
                 "MinutesSinceHigh", "MinutesSinceLow", "HighExtension15m", "LowExtension15m")


def compare_prefix(minute, delayed, bars, vix):
    lines.append(f"PREFIX {DAY} {minute} {int(delayed)} {len(bars)} {len(vix)}")
    for rows, fields in ((bars, ("o", "h", "l", "c")), (vix, ("vix",))):
        lines.extend(",".join([str(clock(row["time"])), *(str(row.get(field, "")) for field in fields)]) for row in rows)
    prefix = validate(Session(DAY), minute, bars, vix, DELAY if delayed else PRIMARY)
    f = features(prefix)
    present = "".join(str(int(f.raw[name] is not None)) for name in feature_names)
    status = "".join(str(int(value)) for value in
                     (f.opening_complete, f.history_complete, f.anchor is not None,
                      f.ready("R0"), f.ready("R1"), f.ready("R2")))
    values = ",".join("" if f.representation[name] is None else struct.pack(">d", f.representation[name]).hex()
                      for name in feature_names)
    expected.append(f"{f.digest}|{present}|{status}|{values}")


before_prefixes = len(expected)
for gaps in ((), (575,), (580,), (600,)):
    bars, vix = synthetic_rows(gaps)
    for minute in (600, 605, 630):
        for delay in (False, True):
            compare_prefix(minute, delay, bars, vix)
bars, vix = synthetic_rows()
compare_prefix(605, False, bars, [])
compare_prefix(605, True, bars, [])
compare_prefix(605, False, [*reversed(bars), bars[0]], vix)
compare_prefix(605, True, [*bars, {**bars[0], "c": 1002}], [*vix, {"time": "09:25", "vix": 80}])
compare_prefix(605, False, [{**bars[0], "h": "NaN"}, *bars[1:]], vix)
compare_prefix(605, True, bars, [{"time": label, "vix": value} for label, value in
                               (("09:30", 20), ("09:40", 65), ("09:45", 66), ("10:00", 67))])

with TemporaryDirectory(prefix="iracs-synthetic-java-") as output:
    subprocess.run(["javac", "-d", output, str(JAVA), str(JAVA.with_name("CausalParity.java"))], check=True)
    result = subprocess.run(["java", "-cp", output, "com.tradeevo.strategies.iracs.SupportParity"],
                            input="\n".join(lines) + "\n", capture_output=True, text=True, check=True)
    actual = result.stdout.splitlines()
    if len(actual) != len(expected):
        raise AssertionError((len(actual), len(expected), result.stderr))
    for i, (got, want) in enumerate(zip(actual, expected)):
        if got != want:
            raise AssertionError(f"parity mismatch at case {i + 1}: {got!r} != {want!r}")
print(f"Parity passed: {matching_count} matching, {before_prefixes - matching_count - 1} support, 1 digest-byte fixture, "
      f"{len(expected) - before_prefixes} raw prefix/feature-availability fixtures")
