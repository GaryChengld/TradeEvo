"""Uses only invented observations, public calendar metadata and temporary decoys."""
from dataclasses import replace
from datetime import date, timedelta
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from iracs.access import read_support_projection
from iracs.artifacts import canonical, publish, read_verified, sha, strict_json
from iracs.calendar import CLOCKS, Session, authorized_calendar, clock_text, exchange_time, validate_source_identity
from iracs.data import DELAY, PRIMARY, extract_raw, input_digest, validate
from iracs.features import build
from iracs.matching import Candidate, matching
from iracs.pipeline import decide_session
from iracs.release import Journal
from iracs.provision import run_support
from iracs.support import VERSION, build as support, project, read_validity

ROOT = Path(__file__).resolve().parents[2]
DAY = "2000-01-03"
NEXT = "2000-01-04"
CONFIG = "a" * 64


def synthetic_rows(skip=()):
    bars, vix = [], []
    for m in range(570, 960, 5):
        x = 1000 + (m - 570) // 5
        if m + 5 not in skip:
            bars.append(dict(time=clock_text(m), o=x, h=x + 3, l=x - 1, c=x + 1))
        vix.append(dict(time=clock_text(m), vix=20))
    return bars, vix


def complete_prefix(day=DAY, at=960, skip=(), version=PRIMARY):
    return validate(Session(day), at, *synthetic_rows(skip), version)


def availability(day=DAY):
    return [build(complete_prefix(day, m)) for m in CLOCKS]


def supported_rows(day=DAY, skip=()):
    obj = project(complete_prefix(day, skip=skip))
    return [support(read_validity(obj, (day,)), m) for m in CLOCKS]


def history(size=80):
    f = build(complete_prefix(at=605))
    days = tuple((date(1999, 1, 1) + timedelta(days=n)).isoformat() for n in range(size))
    return f, days, [Candidate(replace(f, day=day), True) for day in days]


class CalendarAndData(unittest.TestCase):
    def test_authorized_calendar(self):
        days = authorized_calendar(ROOT / "config/authorized-calendar.json")
        self.assertEqual((len(days), len(CLOCKS), len(days) * len(CLOCKS)), (148, 24, 3552))
        self.assertNotIn("2026-07-17", days)
        self.assertEqual((CLOCKS[0], CLOCKS[-1]), (600, 715))

    def test_timezone_and_early_close(self):
        try:
            ZoneInfo("America/New_York")
        except ZoneInfoNotFoundError:
            self.skipTest("IANA tzdata unavailable in this Python; run in WSL")
        self.assertEqual(exchange_time(DAY, 600).utcoffset(), timedelta(hours=-5))
        self.assertEqual(exchange_time("2000-07-03", 600).utcoffset(), timedelta(hours=-4))
        rows = list(Session(DAY, 780).scheduled())
        self.assertEqual(len(rows), 24)
        self.assertEqual(rows[0][3], "INELIGIBLE_EARLY_CLOSE")

    def test_source_identity_and_decoder(self):
        raw = b'{"timestamp":"2000-01-03T16:00:00-05:00","market_data":{"spx":{"candles_5m":[{"t":"09:30","o":1000.1}]},"other_indexes_history":[]},"positions":[1]}'
        self.assertEqual(validate_source_identity(DAY, [DAY], DAY + ".json", sha(raw), raw)[0], "AVAILABLE")
        self.assertEqual(str(extract_raw(raw)[0][0]["o"]), "1000.1")
        self.assertEqual(validate_source_identity(DAY, [DAY], DAY + ".json", sha(raw), None),
                         ("SOURCE_FILE_MISSING", None))
        for args in [([], DAY + ".json", sha(raw)), ([DAY], NEXT + ".json", sha(raw)),
                     ([DAY], DAY + ".json", CONFIG)]:
            with self.assertRaises(ValueError):
                validate_source_identity(DAY, *args, raw)
        self.assertFalse(build(validate(Session(DAY, source_status="SOURCE_FILE_MISSING"), 600)).ready("REF"))

    def test_candle_availability_invalid_and_duplicates(self):
        bars, vix = synthetic_rows()
        base = validate(Session(DAY), 600, bars, vix)
        self.assertNotIn(605, base.bars)
        duplicates = validate(Session(DAY), 600, [*bars, bars[0]], vix)
        self.assertEqual(input_digest(base), input_digest(duplicates))
        self.assertIn("BAR:IDENTICAL_DUPLICATE:09:35", duplicates.audit)
        disorder = validate(Session(DAY), 600, list(reversed(bars)), vix)
        self.assertEqual(input_digest(base), input_digest(disorder))
        self.assertTrue(any("OUT_OF_ORDER" in item for item in disorder.audit))
        conflict = validate(Session(DAY), 600, [*bars, {**bars[0], "c": 1002}], vix)
        self.assertEqual(conflict.bars[575].status, "DUPLICATE_CONFLICT")
        invalid = validate(Session(DAY), 600, [{**bars[0], "h": "NaN"}, *bars[1:]], vix)
        self.assertEqual(invalid.bars[575].status, "BAR_INVALID")

    def test_digest_reference_fixture(self):
        f = json.loads((Path(__file__).parent / "observations.json").read_bytes())
        prefix = validate(Session(f["day"]), 580, f["bars"], f["vix"])
        expected = ("IRACS-INPUT-DIGEST-1\nCONTRACT|IRACS-DATA-0.2\nDATE|2000-01-03\nT|09:40\n"
                    "ELIGIBILITY|ELIGIBLE\nSOURCE|PRESENT\nBAR|09:35|AVAILABLE|1000|1002|999.5|1001\n"
                    "BAR|09:40|BAR_MISSING||||\nVIX|09:30|AVAILABLE|20.1\nVIX|09:35|ROW_MISSING|\n"
                    "VIX|09:40|AVAILABLE|20.3\n")
        self.assertEqual(input_digest(prefix), hashlib.sha256(expected.encode()).hexdigest())

    def test_vix_exact_reset_and_delay(self):
        bars, _ = synthetic_rows()
        vix = [dict(time=label, vix=v) for label, v in
               [("09:25", 70), ("09:30", 20), ("09:40", 65), ("09:45", 66), ("09:55", 67), ("10:00", 68)]]
        primary = validate(Session(DAY), 600, bars, vix)
        delayed = validate(Session(DAY), 600, bars, vix, DELAY)
        self.assertEqual(primary.vix[570].status, "AVAILABLE")
        self.assertEqual(primary.vix[575].status, "ROW_MISSING")
        self.assertEqual(primary.vix[580].status, "STEP_REJECTED")
        self.assertEqual(primary.vix[585].reason, "NEW_LEVEL")
        self.assertEqual(build(delayed).raw["VIXLevel"], 67)
        self.assertNotIn(600, delayed.vix)
        self.assertEqual(primary.bars, delayed.bars)
        self.assertNotEqual(input_digest(primary), input_digest(delayed))

    def test_prefix_invariance(self):
        bars, vix = synthetic_rows()
        earlier = validate(Session(DAY), 605, bars[:7], vix[:8])
        later = validate(Session(DAY), 605, [dict(time="11:30", o="NaN"), *bars],
                         [dict(time="11:30", vix=80), *vix])
        self.assertEqual(build(earlier), build(later))
        self.assertEqual(earlier.audit, later.audit)

    def test_features_and_intermediate_gaps(self):
        f = build(complete_prefix(at=605, skip=(580,)))
        self.assertTrue(f.opening_complete)
        self.assertFalse(f.history_complete)
        self.assertEqual(f.raw["Displacement30m"], 6)
        self.assertEqual(f.intermediate_missing["Displacement30m"], 1)
        self.assertIsNone(f.raw["Range30m"])
        self.assertEqual(f.raw["Segment1"], 2)
        self.assertEqual(f.raw["B1"], 0)
        self.assertEqual(f.raw["MinutesSinceHigh"], 0)
        self.assertEqual(f.raw["HighExtension15m"], 3)
        self.assertIsNone(build(complete_prefix(at=600)).raw["Displacement30m"])
        f = build(complete_prefix(at=605, skip=(575,)))
        self.assertFalse(f.opening_complete)
        self.assertIsNone(f.raw["Segment2"])
        self.assertIsNone(f.raw["Segment3"])
        self.assertIsNotNone(f.raw["SessionLocationObserved"])


class SupportAndMatching(unittest.TestCase):
    def test_horizons_and_projection(self):
        rows = supported_rows(skip=(610,))
        first = rows[0]
        self.assertEqual(first["horizons"]["H15"], {"expected": 3, "valid": 2, "missing": [610], "state": "PARTIAL"})
        self.assertFalse(first["joint_primary"])
        self.assertEqual(rows[2]["horizons"]["H15"]["state"], "UNKNOWN")
        self.assertTrue(rows[3]["joint_primary"])
        prefix = validate(Session(DAY, 780), 780, *synthetic_rows())
        early = support(read_validity(project(prefix), (DAY,)), 715)
        self.assertEqual(early["horizons"]["H120"]["state"], "NOT_APPLICABLE")

    def test_typed_projection_rejects_field_version_and_date(self):
        obj = project(complete_prefix())
        for altered in ({**obj, "mae": 1}, {**obj, "schema": "IRACS-VALUES"},
                        {**obj, "day": NEXT}, {**obj, "slots": [[575, {"price": 1}]]}):
            with self.assertRaises(ValueError):
                read_validity(altered, (DAY,))

    def test_support_and_ties(self):
        f, days, records = history()
        other = Candidate(replace(records[0].features, minute=610), True)
        for model in ("REF", "REF-ALL", "R0", "R1", "R2"):
            result = matching(f, reversed([*records, other]), model, "SHARED", "C", released_dates=days)
            self.assertEqual(result["comparable_dates"], 80)
            self.assertEqual(len(result["selected"]), 80 if model == "REF-ALL" else 40)
            self.assertEqual(result["selected"][0]["day"], days[-1])
            self.assertEqual(result["selected"][0]["minute"], 605)
        result = matching(f, records[:39], "R0", "OWN", "A", released_dates=days)
        self.assertEqual(result["reason"], "INSUFFICIENT_SUPPORTED_DATES")
        wrong = matching(f, [*records, Candidate(f, True)], "REF", "OWN", released_dates=days)
        self.assertEqual((wrong["state"], wrong["reason"]), ("ERROR", "INTEGRITY"))

    def test_own_shared_and_zero_scale(self):
        f, days, records = history()
        sparse = [replace(r, features=replace(r.features, representation={**r.features.representation, "B2": None}))
                  for r in records]
        self.assertEqual(matching(f, sparse, "R0", "OWN", released_dates=days)["state"], "SUPPORTED")
        self.assertEqual(matching(f, sparse, "R0", "SHARED", released_dates=days)["feature_dates"], 0)
        displaced = replace(f, representation={**f.representation, "VIXLevel": 22})
        self.assertEqual(matching(displaced, records, "R0", "OWN", released_dates=days)["reason"],
                         "OUTSIDE_CONSTANT_SUPPORT")

    def test_exact_distance_boundary_and_label_free_scales(self):
        f, days, records = history()
        rows = [replace(r, features=replace(r.features, representation={**r.features.representation,
                                                                        "VIXLevel": float(20 + 2 * (i % 2))}))
                for i, r in enumerate(records)]
        now = replace(f, representation={**f.representation, "VIXLevel": 24.0})
        result = matching(now, rows, "R0", "OWN", "A", 1.0, released_dates=days)
        self.assertEqual((result["state"], result["comparable_dates"]), ("SUPPORTED", 40))
        self.assertTrue(all(r["market"] == "1.0" for r in result["selected"]))
        self.assertEqual(matching(now, rows, "R0", "OWN", "A", 0.75, released_dates=days)["reason"],
                         "INSUFFICIENT_COMPARABLE_DATES")
        masked = [replace(r, primary_complete=i < 40) for i, r in enumerate(rows)]
        result2 = matching(now, masked, "R0", "OWN", "A", 1.0, released_dates=days)
        self.assertEqual(result2["scales"], result["scales"])


class PublicationAndAccess(unittest.TestCase):
    def test_canonical_and_atomic_publication(self):
        with TemporaryDirectory() as tmp:
            records = [{"schema": "S", "k": 2, "value": None}, {"schema": "S", "k": 1, "value": "1000.1"}]
            params = dict(schema="S", key_fields=("k",), lineage={"mode": "synthetic"})
            identity = publish(tmp, records, **params)
            self.assertEqual(identity, publish(tmp, records[::-1], **params))
            self.assertEqual(read_verified(tmp, identity, "S")[1], records[::-1])
            with self.assertRaises(ValueError):
                publish(tmp, records * 2, **params)
            with self.assertRaises(ValueError):
                strict_json(b'{"a":2,"a":1}')
            rows = Path(tmp) / identity / "records.jsonl"
            rows.write_bytes(b'{}\n')
            with self.assertRaises(ValueError):
                read_verified(tmp, identity, "S")
            with self.assertRaises(OSError):
                publish(tmp, records, **params)
            self.assertTrue(any(p.name.startswith(".quarantine-") for p in Path(tmp).iterdir()))

    def test_phase_order_restart_and_same_day_isolation(self):
        with TemporaryDirectory() as tmp:
            j = Journal(tmp, [DAY, NEXT], CONFIG, PRIMARY, CONFIG)
            opened = []
            with self.assertRaises(ValueError):
                j.open_support(DAY, lambda: opened.append(DAY))
            self.assertEqual(opened, [])
            with self.assertRaises(ValueError):
                j.seal(NEXT)
            receipt, artifact = decide_session(j, DAY, availability(), {}, profiles=("A",), limits=(1.0,))
            self.assertEqual(j.history(DAY), {})
            j.open_support(DAY, lambda: supported_rows())
            j.release(DAY)
            restarted = Journal(tmp, [DAY, NEXT], CONFIG, PRIMARY, CONFIG)
            self.assertEqual(decide_session(restarted, DAY, availability(), {}, profiles=("A",), limits=(1.0,)),
                             (receipt, artifact))
            with self.assertRaises(ValueError):
                restarted.open_support(DAY, lambda: supported_rows(skip=(650,)))
            restarted.seal(NEXT)
            self.assertEqual(set(restarted.history(NEXT)), {DAY})
            self.assertEqual(len(restarted.history(NEXT)[DAY]), 24)

    def test_projection_access_and_decoys(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            requested = DAY + ".json"
            payload = canonical(project(complete_prefix()))
            (root / requested).write_bytes(payload)
            allowed = {requested: sha(payload)}
            self.assertEqual(read_support_projection(root, requested, [DAY], allowed, open_session=DAY).session.day, DAY)
            for name, day, hashes in (("../raw.json", DAY, allowed), (NEXT + ".json", DAY, allowed),
                                      (requested, NEXT, allowed), (requested, DAY, {requested: CONFIG})):
                with self.assertRaises(PermissionError):
                    read_support_projection(root, name, [DAY], hashes, open_session=day)
            original = root / requested
            target = root / "protected-decoy.json"
            original.rename(target)
            try:
                original.symlink_to(target)
            except OSError:
                os.link(target, original)
            with self.assertRaises(PermissionError):
                read_support_projection(root, requested, [DAY], allowed, open_session=DAY)

    @unittest.skipUnless(sys.platform == "linux" and os.environ.get("IRACS_ISOLATION_TEST") == "1",
                         "run explicit Linux role isolation verification")
    def test_os_isolated_role(self):
        with TemporaryDirectory(prefix="iracs-synthetic-") as tmp:
            root = Path(tmp)
            projection = root / (DAY + ".json")
            payload = canonical(project(complete_prefix()))
            projection.write_bytes(payload)
            probes = []
            for name in ("raw.json", "future-risk.jsonl", "current-support.jsonl", "unauthorized.json", "protected.json"):
                p = root / name
                p.write_bytes(b"synthetic decoy")
                probes.append(p)
            alias = root / "alias.json"
            alias.symlink_to(probes[-1])
            workspace, rows = run_support(root, projection.name, (DAY,), {projection.name: sha(payload)},
                                          DAY, root / "quarantine", probes=[*probes, alias])
            self.assertEqual(len(json.loads((workspace / "worker.stdout").read_bytes())), 8)
            self.assertEqual(rows, supported_rows())
            self.assertTrue(not (workspace / "worker.stderr").read_bytes())



if __name__ == "__main__":
    unittest.main()
