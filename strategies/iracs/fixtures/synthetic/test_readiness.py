"""Synthetic phase interruption, matching confinement and readiness regressions."""
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import argparse
import runpy
import os
import unittest

from iracs.aggregate import Census
from iracs.artifacts import canonical, publish, sha
from iracs.calendar import CLOCKS
from iracs.census_contract import AVAILABILITY, configuration
from iracs.data import DELAY, PRIMARY
from iracs.features import VERSION, record
from iracs.matching import Candidate, matching
from iracs.pipeline import decide_session
from iracs.release import Journal
from iracs.support import VERSION as SUPPORT
from test_foundation import CONFIG, DAY, NEXT, availability, history, supported_rows

ISOLATION = os.environ.get("IRACS_ISOLATION_TEST") == "1"


def journal(root):
    return Journal(root, [DAY, NEXT], configuration(), PRIMARY, CONFIG)


class Boundary(unittest.TestCase):
    def test_basis_point_gate_changes_operational_support(self):
        # Consecutive invented widths over a fixed spot expose operation order.
        # The historical pool is split between the low and middle width.
        widths = (9, 10, 11)
        legacy = [float(Fraction(width * 10000, 1001)) for width in widths]
        ordered = [(float(width) / float(1001)) * 10000 for width in widths]
        f, dates, rows = history(60)
        states = []
        for low, middle, current in (legacy, ordered):
            def spread(row, value):
                return replace(row, representation={**row.representation, "Range15m": value, "Range30m": value})
            pool = [Candidate(spread(r.features, low if i < 30 else middle), True)
                    for i, r in enumerate(rows)]
            result = matching(spread(f, current), pool, "R0", "OWN", "B", 1.0, released_dates=dates)
            states.append(result["state"])
        self.assertEqual(states, ["SUPPORTED", "UNKNOWN"])

    def test_effective_configuration_and_mixed_contract(self):
        with TemporaryDirectory() as tmp:
            cfg = configuration()
            cfg["families"]["R1_R0"] = ["R1", "REF"]
            with self.assertRaisesRegex(ValueError, "configuration"):
                Journal(tmp, [DAY, NEXT], cfg, PRIMARY, CONFIG)
            j = journal(tmp)
            rows = [record(f) for f in availability()]
            rows[0]["contract"] = DELAY
            with self.assertRaisesRegex(ValueError, "L1 identity"):
                j.stage_features(DAY, rows)
            rows[0]["contract"] = PRIMARY
            rows[0]["schema"] = "wrong"
            with self.assertRaisesRegex(ValueError, "L1 fields"):
                j.stage_features(DAY, rows)
            with self.assertRaisesRegex(ValueError, "exact clock grid"):
                j.stage_features(DAY, rows[1:])

    def test_historical_entry_requires_pinned_owner_receipt(self):
        root = Path(__file__).resolve().parents[2]
        scope = runpy.run_path(str(root / "tools/ir009_s01.py"))
        config_path = root / "config/ir009-s01-support.json"
        cfg = json.loads(config_path.read_bytes())
        manifest_path = config_path.parent / cfg["source_manifest"]
        self.assertEqual(sha(manifest_path.read_bytes().replace(b"\r\n", b"\n")), cfg["source_manifest_sha256"])
        self.assertEqual(len(json.loads(manifest_path.read_bytes())["sessions"]), 148)
        with TemporaryDirectory() as temporary:
            receipt = (Path(temporary) / "ir009-s01-authorization.json").resolve()
            receipt.write_bytes(canonical({"status": "NOT_AUTHORIZED"}))
            args = argparse.Namespace(config=config_path, run_id="synthetic-negative-test", authorization=receipt,
                                      authorization_sha256=CONFIG)
            with self.assertRaises(PermissionError):
                scope["authorize"](args)
            args.authorization_sha256 = sha(receipt.read_bytes())
            with self.assertRaises(PermissionError):
                scope["authorize"](args)


@unittest.skipUnless(ISOLATION, "requires reviewed WSL2 role runtime")
class ReleaseAndMatching(unittest.TestCase):
    def test_restart_at_each_phase_and_conflicts(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            j = journal(root)
            current = availability()
            inputs = [record(f) for f in current]
            seal, features = j.stage_features(DAY, inputs)
            j = journal(root)
            self.assertEqual(j.stage_features(DAY, inputs), (seal, features))
            changed = list(current)
            changed[0] = replace(changed[0], representation={**changed[0].representation, "VIXLevel": 99.0})
            with self.assertRaisesRegex(ValueError, "conflicting published SEAL"):
                decide_session(j, DAY, changed, root / "roles")
            self.assertTrue(any((j.root / DAY / "conflicts").iterdir()))

            # Simulate a publication interruption after computing matching, before DECIDE receipt.
            original = publish
            def interrupted(folder, rows, **kwargs):
                if Path(folder).name == "DECIDE":
                    raise OSError("injected interruption")
                return original(folder, rows, **kwargs)
            with patch("iracs.release.publish", side_effect=interrupted), self.assertRaises(OSError):
                decide_session(j, DAY, current, root / "roles")
            opened = []
            with self.assertRaises(ValueError):
                j.open_support(DAY, lambda: opened.append(DAY))
            self.assertFalse(opened)
            j = journal(root)
            result = decide_session(j, DAY, current, root / "roles")
            j = journal(root)
            with patch("iracs.pipeline.run_matching", side_effect=AssertionError("recomputed DECIDE")):
                self.assertEqual(decide_session(j, DAY, current, root / "roles"), result)
            opening = j.open_support(DAY, lambda: supported_rows())
            j = journal(root)
            self.assertEqual(j.open_support(DAY, lambda: self.fail("reopened committed support")), opening)
            with self.assertRaisesRegex(ValueError, "conflicting published OPEN"):
                j.open_support(DAY, lambda: self.fail("opened conflict"), expected_support=CONFIG)
            released = j.release(DAY)
            j = journal(root)
            self.assertEqual(j.release(DAY), released)
            with patch("iracs.pipeline.run_matching", side_effect=AssertionError("recomputed after OPEN")):
                self.assertEqual(decide_session(j, DAY, current, root / "roles"), result)

    def test_open_rejects_missing_or_corrupt_decide(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            j = journal(root)
            _, artifact = decide_session(j, DAY, availability(), root / "roles")
            data = j.root / DAY / "availability" / artifact / "records.jsonl"
            original = data.read_bytes()
            data.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "hash"):
                j.open_support(DAY, lambda: self.fail("outcomes opened after corruption"))
            data.unlink()
            with self.assertRaises(FileNotFoundError):
                j.open_support(DAY, lambda: self.fail("outcomes opened after omission"))
            data.write_bytes(original)
            j.open_support(DAY, lambda: supported_rows())

    def test_history_refuses_changed_l1_wrong_support_and_missing_rows(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            j = journal(root)
            decide_session(j, DAY, availability(), root / "roles")
            j.open_support(DAY, lambda: supported_rows())
            j.release(DAY)
            j.stage_features(NEXT, [record(f) for f in availability(NEXT)])
            released = j.history(NEXT)[0]
            for kind, identity in (("features", released["features"]), ("support", released["support"])):
                data = j.root / DAY / kind / identity / "records.jsonl"
                original = data.read_bytes()
                data.write_bytes(original.replace(b'"20.0"', b'"29.0"') if kind == "features" else b"wrong\n")
                with self.assertRaisesRegex(ValueError, "hash"):
                    j.history(NEXT)
                data.write_bytes(b"".join(original.splitlines(keepends=True)[1:]))
                with self.assertRaisesRegex(ValueError, "hash"):
                    j.history(NEXT)
                data.write_bytes(original)
            self.assertEqual(len(j.history(NEXT)), 1)

    def test_matching_role_denials_and_same_day_support_invariance(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            probes = []
            for name in ("raw.json", "today_future_support.json", "next_features.json", "mae.json",
                         "adr_nslr.json", "option.json", "pnl.json", "protected.json"):
                file = root / name
                file.write_bytes(b"invented decoy")
                probes.append(file)
            alias = root / "alias.json"
            alias.symlink_to(probes[-1])
            probes.append(alias)
            committed = []
            for index, skip in enumerate(((), (675,))):
                j = journal(root / str(index))
                receipt, artifact = decide_session(j, DAY, availability(), root / f"roles-{index}", probes=probes)
                (log,) = (root / f"roles-{index}").glob("*/worker.stdout")
                denials = json.loads(log.read_bytes())
                self.assertEqual(len(denials), 11)
                self.assertTrue(all(state == "DENIED" for _, state in denials))
                decisions = j._artifact(DAY, "availability", artifact, AVAILABILITY)
                self.assertEqual(len(decisions), len(CLOCKS))
                self.assertEqual(decisions[-1]["availability"][0]["reason"], "INSUFFICIENT_SUPPORTED_DATES")
                j.open_support(DAY, lambda: supported_rows(skip=skip))
                released = j.release(DAY)
                committed.append((receipt, artifact, released))
            self.assertEqual(committed[0][:2], committed[1][:2])
            self.assertNotEqual(committed[0][2], committed[1][2])

    def test_aggregation_retains_full_denominators(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            j = journal(root)
            c = Census([DAY])
            _, artifact = decide_session(j, DAY, availability(), root / "roles")
            rows = j._artifact(DAY, "availability", artifact, AVAILABILITY)
            c.add(DAY, rows, supported_rows(skip=(675,)))
            report = c.report()
            family = [x for x in report["cells"] if x["unit"] == "FAMILY" and x["period"] == x["opening"] == "ALL"]
            self.assertEqual((len(family), report["scheduled_clocks"]), (72, 24))
            self.assertTrue(all(x["scheduled_clocks"] == 24 and x["matching_supported_clocks"] == 0
                                for x in family))
            self.assertTrue(all(x["realized_joint_support"]["COMPLETE"] > 0 for x in family))


if __name__ == "__main__":
    unittest.main()
