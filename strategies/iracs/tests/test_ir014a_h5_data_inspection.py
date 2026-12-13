"""H5 data-inspection tests: one synthetic day file with hand-counted gaps. No real data is read."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "strategies/iracs/tools"))
import ir014a_h5_data_inspection as H  # noqa: E402


def clock(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def day_file(missing_bar=(), missing_vix=(), extra_vix=()):
    candles = []
    for m in range(575, 951, 5):                       # the candle labelled t covers t to t + 5; mark m uses the candle labelled m - 5
        if m in missing_bar:
            continue
        label = clock(m - 5)
        candles.append({"t": label, "o": 7500, "h": 7500, "l": 7500, "c": 7500} if m == 575 else {"t": label, "o": 7500, "h": 7503, "l": 7499, "c": 7502})
    vix = [{"time": clock(m), "vix": 16} for m in range(570, 956, 5) if m not in missing_vix]
    vix += [{"time": clock(m), "vix": 16} for m in extra_vix]
    return json.dumps({"market_data": {"spx": {"candles_5m": candles}, "other_indexes_history": vix}}).encode()


class Inspection(unittest.TestCase):
    def test_counts_by_cause_and_candle_shape_hand_checked(self):
        # 76 marks from 09:35 to 15:50. Bar missing at 10:00 (600) and 10:20 (620); VIX missing at 10:10 (610) and 10:20 (620).
        # usable = 76 - 3 = 73; bar only unusable 1 (600); vix only unusable 1 (610); both unusable 1 (620).
        d = H.inspect_day(day_file(missing_bar=(600, 620), missing_vix=(610, 620)), "2026-07-14")
        c = d["cause"]
        self.assertEqual((c["USABLE"], c["BAR_UNUSABLE_ONLY"], c["VIX_UNUSABLE_ONLY"], c["BOTH_UNUSABLE"]), (73, 1, 1, 1))
        self.assertEqual((c["bar_status:BAR_MISSING"], c["vix_status:ROW_MISSING"]), (2, 2))
        # 74 candles in the window; the first has zero range, the other 73 have a high above and a low below open and close.
        self.assertEqual((d["bars_high_above_open_close"], d["bars_low_below_open_close"], d["bars_zero_range"]), (73, 73, 1))
        self.assertEqual(sorted(set(d["ranges"])), [0, 4])

    def test_off_grid_vix_rows_are_counted_and_not_used_as_marks(self):
        d = H.inspect_day(day_file(extra_vix=(601, 602)), "2026-07-14")
        self.assertEqual(d["vix_rows_off_grid"], 2)
        self.assertEqual(d["cause"]["USABLE"], 76)

    def test_unusual_vix_labels_are_counted_and_do_not_stop_the_inspection(self):
        # a full-width colon, an unpadded hour and an empty label are counted as malformed; an unpadded label that parses is counted on its own
        payload = json.loads(day_file())
        payload["market_data"]["other_indexes_history"] += [{"time": "10\uff1a07", "vix": 16}, {"time": "9:10", "vix": 16}, {"time": "", "vix": 16}, {"time": None, "vix": 16}]
        d = H.inspect_day(json.dumps(payload).encode(), "2026-07-14")
        self.assertEqual((d["vix_labels_malformed"], d["vix_labels_unpadded"], d["cause"]["USABLE"]), (3, 1, 76))

    def test_a_day_without_a_vix_channel_is_counted_and_all_its_marks_are_unusable(self):
        payload = json.loads(day_file())
        del payload["market_data"]["other_indexes_history"]
        d = H.inspect_day(json.dumps(payload).encode(), "2026-07-14")
        self.assertEqual((d["vix_channel_absent"], d["cause"]["USABLE"], d["cause"]["VIX_UNUSABLE_ONLY"]), (1, 0, 76))

    def test_summary_adds_up_and_reports_shares(self):
        per = {"2026-07-14": H.inspect_day(day_file(missing_bar=(600,)), "2026-07-14"), "2026-07-15": H.inspect_day(day_file(), "2026-07-15")}
        s = H.summarize(per)
        self.assertEqual((s["dates"], s["marks_total"], s["marks_usable_bar_and_vix"], s["marks_unusable"]), (2, 152, 151, 1))
        self.assertEqual((s["unusable_by_cause"]["BAR_UNUSABLE_ONLY"], s["dates_with_any_unusable_mark"], s["unusable_share_pct"]), (1, 1, 0.66))
        self.assertEqual((s["vix_labels_malformed"], s["dates_without_vix_channel"]), (0, 0))

    def test_main_writes_once_refuses_a_changed_calendar_and_late_dates(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            raw = tmp / "raw"
            raw.mkdir()
            for d in ("2026-07-14", "2026-07-15"):
                (raw / f"{d}.json").write_bytes(day_file())
            cal = tmp / "cal.json"
            cal.write_text(json.dumps({"dates": ["2026-07-14", "2026-07-15"]}))
            digest = hashlib.sha256(cal.read_bytes()).hexdigest()
            H.main(["--raw-dir", str(raw), "--authorized-calendar", str(cal), "--expected-calendar-sha256", digest, "--output-dir", str(tmp / "out")])
            result = json.loads((tmp / "out/inspection.json").read_text())
            self.assertEqual(result["summary"]["marks_usable_bar_and_vix"], 152)
            self.assertEqual(result["label"], "EXPLORATORY - NOT CONFIRMED, MODEL-PRICED")
            manifest = json.loads((tmp / "out/manifest.json").read_text())
            self.assertEqual(hashlib.sha256((tmp / "out/inspection.json").read_bytes()).hexdigest(), manifest["outputs"]["inspection.json"])
            with self.assertRaises(FileExistsError):
                H.main(["--raw-dir", str(raw), "--authorized-calendar", str(cal), "--expected-calendar-sha256", digest, "--output-dir", str(tmp / "out")])
            with self.assertRaises(SystemExit):
                H.main(["--raw-dir", str(raw), "--authorized-calendar", str(cal), "--expected-calendar-sha256", "0" * 64, "--output-dir", str(tmp / "o2")])
            late = tmp / "late.json"
            late.write_text(json.dumps({"dates": ["2026-11-25"]}))
            with self.assertRaises(SystemExit):
                H.main(["--raw-dir", str(raw), "--authorized-calendar", str(late), "--expected-calendar-sha256",
                        hashlib.sha256(late.read_bytes()).hexdigest(), "--output-dir", str(tmp / "o3")])
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
