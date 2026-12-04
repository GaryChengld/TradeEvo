import importlib.util
import re
import json
import os
import tempfile
import unittest
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "e021cc", Path(__file__).resolve().parent / "e021-coverage-check.py")
cc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cc)


def bar(t, o="100", h="101", l="99", c="100", vwap="100"):
    return {"t": t, "o": o, "h": h, "l": l, "c": c, "vwap": vwap}


NUM_RE = re.compile(r"-?\d+(\.\d+)?")


def raw(bars):
    """Serialise bars; numeric-looking string fields (not t) become JSON numbers."""
    parts = []
    for b in bars:
        items = []
        for k, v in b.items():
            if k != "t" and isinstance(v, str) and NUM_RE.fullmatch(v):
                items.append("%s: %s" % (json.dumps(k), v))
            else:
                items.append("%s: %s" % (json.dumps(k), json.dumps(v)))
        parts.append("{" + ", ".join(items) + "}")
    return '{"market_data": {"spx": {"candles_5m": [' + ", ".join(parts) + "]}}}"


FULL_T = ["09:30", "09:35", "09:40", "09:45", "09:50", "09:55"]


def full_bars(skip=()):
    return [bar(t) for t in FULL_T if t not in skip]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raw = os.path.join(self.tmp.name, "raw")
        os.mkdir(self.raw)
        self.n = 0

    def put(self, date, text):
        Path(self.raw, date + ".json").write_text(text, encoding="utf-8")

    def go(self, entries=(), excluded=()):
        ext = os.path.join(self.tmp.name, "ext%d.json" % self.n)
        out = os.path.join(self.tmp.name, "out%d.json" % self.n)
        self.n += 1
        Path(ext).write_text(json.dumps({
            "source": {}, "steps": [],
            "excludedDates": [{"date": d, "reason": "x"} for d in excluded],
            "entries": list(entries)}))
        cc.run(self.raw, ext, out)
        return json.loads(Path(out).read_text())

    def day(self, bars, date="2026-05-04"):
        self.put(date, raw(bars))
        return self.go()["days"][date]


def entry(side="CALL", spx="100", t="10:30:00", date="2026-05-04", pct=None):
    return {"date": date, "entryTime": t, "side": side, "spx": spx, "vwap": None,
            "spxVsVwapPct": pct, "emDay": None}


class DayTests(Base):
    def test_full(self):
        bars = full_bars()
        bars[2] = bar("09:40", h="105")
        bars[3] = bar("09:45", l="95", c="96")
        d = self.day(bars)
        self.assertEqual((d["status"], d["reason"], d["has0930"]), ("FULL", None, True))
        self.assertEqual((d["high"], d["low"]), ("105", "95"))

    def test_short(self):
        d = self.day(full_bars(skip=("09:30",)))
        self.assertEqual((d["status"], d["has0930"]), ("SHORT", False))
        self.assertEqual((d["high"], d["low"]), ("101", "99"))

    def test_0930_invalid_no_fallback(self):
        bars = full_bars()
        bars[0] = bar("09:30", h="98")  # h < l
        d = self.day(bars)
        self.assertEqual((d["status"], d["reason"]), ("UNKNOWN", "INVALID_BAR"))

    def test_invalid_variants(self):
        for mod in ({"o": None}, {"vwap": "x"}, {"c": "102"}, {"l": "0", "c": "0"}):
            bars = full_bars()
            b = bar("09:40")
            for k, v in mod.items():
                b[k] = v
            bars[2] = b
            self.assertEqual(self.day(bars)["reason"], "INVALID_BAR", mod)
        b = full_bars()
        del b[2]["vwap"]
        self.assertEqual(self.day(b)["reason"], "INVALID_BAR")

    def test_duplicate_label(self):
        bars = full_bars() + [bar("09:45")]
        self.assertEqual(self.day(bars)["reason"], "INVALID_BAR")

    def test_first_bar_0940(self):
        d = self.day([bar(t) for t in ("09:40", "09:45", "09:50", "09:55")])
        self.assertEqual((d["status"], d["reason"], d["has0930"]),
                         ("UNKNOWN", "NO_OPENING_BAR", False))

    def test_gap_0945(self):
        d = self.day(full_bars(skip=("09:45",)))
        self.assertEqual((d["status"], d["reason"]), ("UNKNOWN", "MISSING_BAR"))

    def test_first_failing_label_decides(self):
        bars = full_bars(skip=("09:35",))
        bars[3] = bar("09:50", h="98")
        self.assertEqual(self.day(bars)["reason"], "MISSING_BAR")

    def test_zero_width(self):
        d = self.day([bar(t, h="100", l="100", c="100") for t in FULL_T])
        self.assertEqual((d["status"], d["reason"], d["high"], d["low"]),
                         ("UNKNOWN", "ZERO_WIDTH", None, None))

    def test_1000_bar_ignored(self):
        bars = full_bars() + [bar("10:00", h="500")]
        d = self.day(bars)
        self.assertEqual(d["high"], "101")

    def test_pre_0930_ignored(self):
        bars = [bar("09:25", h="900", l="1", c="5")] + full_bars()
        d = self.day(bars)
        self.assertEqual((d["high"], d["low"]), ("101", "99"))

    def test_bad_t_ignored(self):
        bars = full_bars() + [bar("9:45"), bar(None), bar("09:45x"), {"o": "1"}]
        self.assertEqual(self.day(bars)["status"], "FULL")

    def test_exact_decimal(self):
        bars = [bar(t, o="100.1", h="100.3", l="100.1", c="100.2") for t in FULL_T]
        d = self.day(bars)
        self.assertEqual((d["high"], d["low"]), ("100.3", "100.1"))


class EntryTests(Base):
    def setUp(self):
        super().setUp()
        bars = full_bars()
        bars[1] = bar("09:35", h="110", l="90", c="100")
        self.put("2026-05-04", raw(bars))  # high 110, low 90, mid 100

    def one(self, **kw):
        return self.go([entry(**kw)])["entries"][0]

    def test_positions(self):
        cases = {"111": "ABOVE", "110": "UPPER", "100.5": "UPPER", "100": "MID",
                 "99.9": "LOWER", "90": "LOWER", "89.9": "BELOW"}
        for spx, pos in cases.items():
            e = self.one(spx=spx)
            self.assertEqual((e["status"], e["position"]), ("FULL", pos), spx)

    def test_blocked(self):
        self.assertTrue(self.one(side="CALL", spx="101")["blocked"])
        self.assertFalse(self.one(side="CALL", spx="99")["blocked"])
        self.assertTrue(self.one(side="PUT", spx="99")["blocked"])
        self.assertFalse(self.one(side="PUT", spx="101")["blocked"])

    def test_mid_tie_not_blocked(self):
        for side in ("CALL", "PUT"):
            e = self.one(side=side, spx="100")
            self.assertEqual(e["position"], "MID")
            self.assertFalse(e["blocked"])

    def test_vwap_agree(self):
        self.assertIsNone(self.one(pct=None)["vwapAgree"])
        self.assertIsNone(self.one(pct="0")["vwapAgree"])
        self.assertIsNone(self.one(pct="0.0")["vwapAgree"])
        self.assertIs(self.one(side="CALL", pct="-0.1")["vwapAgree"], True)
        self.assertIs(self.one(side="CALL", pct="0.1")["vwapAgree"], False)
        self.assertIs(self.one(side="PUT", pct="0.1")["vwapAgree"], True)
        self.assertIs(self.one(side="PUT", pct="-0.1")["vwapAgree"], False)

    def test_vwap_agree_on_unknown_entries(self):
        e = self.one(t="09:45:00", pct="-1")
        self.assertEqual((e["status"], e["reason"], e["vwapAgree"]),
                         ("UNKNOWN", "NOT_YET", True))
        self.assertIsNone(e["position"])
        self.assertFalse(e["blocked"])

    def test_excluded(self):
        e = self.go([entry(t="09:00:00")], excluded=["2026-05-04"])["entries"][0]
        self.assertEqual((e["status"], e["reason"]), ("UNKNOWN", "EXCLUDED_DAY"))
        self.assertIn("2026-05-04", self.go(excluded=["2026-05-04"])["days"])

    def test_no_spx(self):
        e = self.one(spx=None)
        self.assertEqual((e["status"], e["reason"], e["blocked"]),
                         ("UNKNOWN", "NO_SPX", False))

    def test_unknown_day_reason_propagates(self):
        self.put("2026-05-05", raw(full_bars(skip=("09:45",))))
        e = self.go([entry(date="2026-05-05")])["entries"][0]
        self.assertEqual((e["status"], e["reason"]), ("UNKNOWN", "MISSING_BAR"))

    def test_boundary_1000_is_not_early(self):
        self.assertEqual(self.one(t="10:00:00")["status"], "FULL")
        self.assertEqual(self.one(t="09:59:59")["reason"], "NOT_YET")

    def test_order_preserved(self):
        r = self.go([entry(spx="120"), entry(spx="80"), entry(spx="100")])
        self.assertEqual([e["position"] for e in r["entries"]],
                         ["ABOVE", "BELOW", "MID"])


class FileTests(Base):
    def test_date_guard(self):
        self.put("2026-11-25", "NOT JSON AT ALL")
        self.put("2026-03-31", "NOT JSON")
        self.put("2026-11-24", raw(full_bars()))
        self.put("2026-04-01", raw(full_bars()))
        self.put("notes.json", "x")
        self.put("2026-13-01", "x")
        r = self.go()
        self.assertEqual(sorted(r["days"]), ["2026-04-01", "2026-11-24"])
        self.assertEqual(sorted(r["rawSha256"]), ["2026-04-01", "2026-11-24"])
        with self.assertRaises(ValueError):
            cc.read_raw_bytes(self.raw, "2026-11-25")

    def test_sha256(self):
        import hashlib
        text = raw(full_bars())
        self.put("2026-05-04", text)
        r = self.go()
        self.assertEqual(r["rawSha256"]["2026-05-04"],
                         hashlib.sha256(text.encode()).hexdigest())

    def test_refuse_overwrite(self):
        self.put("2026-05-04", raw(full_bars()))
        ext = os.path.join(self.tmp.name, "e.json")
        out = os.path.join(self.tmp.name, "o.json")
        Path(ext).write_text(json.dumps({"entries": [], "excludedDates": []}))
        Path(out).write_text("keep")
        rc = cc.main(["--raw-dir", self.raw, "--extracted", ext, "--out", out])
        self.assertNotEqual(rc, 0)
        self.assertEqual(Path(out).read_text(), "keep")
        os.remove(out)
        self.assertEqual(cc.main(["--raw-dir", self.raw, "--extracted", ext, "--out", out]), 0)
        self.assertEqual(cc.main(["--raw-dir", self.raw, "--extracted", ext, "--out", out]), 1)


if __name__ == "__main__":
    unittest.main()
