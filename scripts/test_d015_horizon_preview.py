import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parent


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m = _load("d015_horizon_preview", "d015-horizon-preview.py")
d10 = m.d10

OUTCOME_KEYS = {"horizonBreached", "horizonMinDistancePts", "horizonMinDistanceEm", "horizonMaePts", "horizonMaeEm",
                "horizonMfePts", "horizonMfeEm", "nearShortBarCount", "pnl", "exitTime", "exitReason",
                "distanceAt30mEm", "distanceAt60mEm", "distanceAt120mEm", "closeDistancePts", "closeOtm"}


class Guarded(dict):
    """A trade whose outcome fields raise on access."""

    def __getitem__(self, key):
        if key in OUTCOME_KEYS:
            raise AssertionError(f"outcome field read: {key}")
        return super().__getitem__(key)

    def get(self, key, default=None):
        if key in OUTCOME_KEYS:
            raise AssertionError(f"outcome field read: {key}")
        return super().get(key, default)


def label(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


def raw_file(directory, day, skip=()):
    bars = [{"t": label(x), "o": 6000, "h": 6001, "l": 5999, "c": 6000, "vwap": 6000}
            for x in range(570, 956, 5) if label(x) not in skip]
    Path(directory, f"{day}.json").write_text(json.dumps({"market_data": {"spx": {"candles_5m": bars}}}),
                                              encoding="utf-8")


def trade(day, time, expected, observed, complete, guarded=False):
    t = {"date": day, "entryTime": time, "side": "CALL", "horizonExpectedBars": expected,
         "horizonObservedBars": observed, "horizonComplete": complete, "horizonBreached": False, "pnl": 1.0}
    return Guarded(t) if guarded else t


def runs(guarded=False):
    base = {"runId": "base", "details": {"trades": [
        trade("2026-08-04", "10:00:00", 68, 68, True, guarded),
        trade("2026-08-05", "10:00:00", 68, 68, True, guarded)]}}
    cand = {"runId": "cand", "details": {"trades": [
        trade("2026-08-04", "10:00:00", 69, 69, True, guarded),
        trade("2026-08-05", "10:00:00", 69, 68, False, guarded)]}}
    return base, cand


class PreviewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        raw_file(self.tmp.name, "2026-08-04")
        raw_file(self.tmp.name, "2026-08-05", skip=("10:00",))

    def test_counts_on_fixture(self):
        base, cand = runs()
        c = m.preview(base, cand, self.tmp.name)
        self.assertEqual(c["trades"], 2)
        self.assertEqual(c["firstBarValid"], 1)
        self.assertEqual(c["completeBaseline"], 2)
        self.assertEqual(c["completeCandidate"], 1)
        self.assertEqual(c["expectedPlusOne"], 2)
        self.assertEqual(c["becameIncomplete"], 1)
        self.assertEqual(c["becameComplete"], 0)

    def test_reads_no_outcome_field(self):
        base, cand = runs(guarded=True)
        c = m.preview(base, cand, self.tmp.name)
        self.assertEqual(c["trades"], 2)
        text = m.render_preview(c)
        for word in ("breach", "pnl", "distance", "MAE"):
            self.assertNotIn(word, text)

    def test_mismatched_trades_raise(self):
        base, cand = runs()
        cand["details"]["trades"][1]["entryTime"] = "10:05:00"
        with self.assertRaises(ValueError):
            m.preview(base, cand, self.tmp.name)

    def test_redact_keeps_key_and_field(self):
        self.assertEqual(m.redact("run-x 2026-08-04 10:00:00 CALL: horizonBreached run True vs port False"),
                         "run-x 2026-08-04 10:00:00 CALL: horizonBreached")
        self.assertEqual(m.redact("run-x: exitBy is 15:40, the port assumes 15:45"),
                         "run-x: exitBy is 15:40, the port assumes 15:45")

    def test_parity_prints_no_values(self):
        message = "run-x 2026-08-04 10:00:00 CALL: horizonMaePts run 12.345 vs port 6.789"
        for name, fn in (("parity_problems", lambda run, raw: [message]), ("rv_parity_problems", lambda run, raw: [])):
            original = getattr(d10, name)
            setattr(d10, name, fn)
            self.addCleanup(setattr, d10, name, original)
        base, cand = runs()
        with tempfile.TemporaryDirectory() as d:
            for name, run in (("b.json", base), ("c.json", cand)):
                Path(d, name).write_text(json.dumps(run), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = m.main(["--baseline", str(Path(d, "b.json")), "--candidate", str(Path(d, "c.json")),
                               "--raw-dir", self.tmp.name, "--parity"])
        text = out.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("Parity problems: 1", text)
        self.assertIn("2026-08-04 10:00:00 CALL: horizonMaePts", text)
        self.assertNotIn("12.345", text)
        self.assertNotIn("6.789", text)

    def test_cli_counts_and_usage(self):
        base, cand = runs()
        with tempfile.TemporaryDirectory() as d:
            for name, run in (("b.json", base), ("c.json", cand)):
                Path(d, name).write_text(json.dumps(run), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = m.main(["--baseline", str(Path(d, "b.json")), "--candidate", str(Path(d, "c.json")),
                               "--raw-dir", self.tmp.name])
                self.assertEqual(m.main(["--baseline", "x"]), 2)
                self.assertEqual(m.main(["--help"]), 0)
                self.assertEqual(m.main(["--baseline", str(Path(d, "none.json")), "--candidate",
                                         str(Path(d, "c.json")), "--raw-dir", self.tmp.name]), 2)
        self.assertEqual(code, 0)
        self.assertIn("Trades: 2", out.getvalue())


if __name__ == "__main__":
    unittest.main()
