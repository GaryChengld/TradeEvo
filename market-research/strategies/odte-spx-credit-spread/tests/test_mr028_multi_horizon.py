import unittest
from unittest.mock import patch

from multi_horizon_matches import estimates, selection
from multi_horizon_paths import PRIMARY, describe, recurrence, shared, windows
from pattern_discovery.stats import BlockSummary
from risk_discovery_market import path

DAY = "2026-04-01"


def fixture(adverse, terminal=0, steps=()):
    return {h: {"adverse": a, "terminal": terminal, "steps": steps,
                "first": {str(t): 36000 + int(h)*60 if a > t else None for t in (5, 10, 15, 20)}}
            if a is not None else None for h, a in zip(PRIMARY, adverse, strict=True)}


class MarketRiskTests(unittest.TestCase):
    def test_boundary_and_complement(self):
        low = describe(fixture((5, 10, 15, 20)))
        self.assertTrue(low["slr"])
        self.assertFalse(low["delayed"])
        self.assertEqual(low["category"], "P1")
        late = describe(fixture((5, 10.01, 15, 20)))
        self.assertFalse(late["slr"])
        self.assertTrue(late["delayed"])
        self.assertEqual(late["failure_horizon"], "30")
        self.assertAlmostEqual(late["incremental_peaks"]["15_30"], 5.01)
        self.assertEqual(late["category"], "P2")

    def test_partial_known_failure_and_sequence(self):
        self.assertIs(describe(fixture((6, None, None, None)))["slr"], False)
        self.assertIsNone(describe(fixture((5, None, None, None)))["slr"])
        with self.assertRaises(ValueError):
            describe(fixture((6, 5, None, None)))

    def test_recurrence_and_precedence(self):
        self.assertFalse(recurrence([(1, 11, 4)]))
        self.assertFalse(recurrence([(1, 11, 7), (2, 12, 7)]))
        steps = [(1, 11, 4), (2, 12, 7)]
        self.assertTrue(recurrence(steps))
        self.assertEqual(describe(fixture((11, 12, 16, 20), 2, steps))["category"], "P3")
        self.assertEqual(describe(fixture((11, 12, 16, 20), 2))["category"], "P4")
        self.assertEqual(describe(fixture((11, 12, 16, 20), 11))["category"], "P5")

    def test_native_path_anchor_and_missing(self):
        grid = {t: {"at": t+10, "candle": {"spx": c, "high": h, "low": lo}} for t, c, h, lo in
                [(36000, 7000, 7100, 6900), (36300, 7001, 7003, 6999), (36600, 7004, 7005, 6998)]}
        self.assertEqual(path(grid, 36010, 36610, 7000, "PUT")["adverse"], 2)
        self.assertEqual(path(grid, 36010, 36610, 7000, "CALL")["adverse"], 5)
        del grid[36300]
        self.assertIsNone(path(grid, 36010, 36610, 7000, "CALL"))

    def test_windows_interrupt_at_unsupported_even_when_false_is_known(self):
        def row(t, flag, complete=True):
            return {"day": DAY, "entry": t, "side": "PUT", "label": {"slr": flag, "complete": complete}}
        ws = list(windows([row(36010, True), row(36310, True), row(36610, False, False),
                           row(36910, True), row(37210, True), row(37510, True)]))
        self.assertEqual([w["marks"] for w in ws], [2, 3])
        self.assertTrue(ws[0]["right_censored"])
        self.assertTrue(ws[1]["left_censored"])
        self.assertEqual(ws[1]["duration"], 10)
        self.assertTrue(ws[1]["stable"])

    def test_shared_requires_exact_side_clock(self):
        tracks = fixture((5, 10, 15, 20))
        p = {"day": DAY, "entry": 36010, "side": "PUT", "paths": tracks, "label": describe(tracks)}
        c = p | {"side": "CALL", "label": describe(fixture((5, 10, 15, None)))}
        self.assertEqual(list(shared([p, c]))[0]["category"], "unsupported")
        with self.assertRaises(KeyError):
            list(shared([p, c | {"entry": 36310}]))

    def test_inherited_consolidation_matching(self):
        def feature(t, b, e02, short, long, sign):
            return {"day": DAY, "entry": t, "segment": 36000, "ret15": sign,
                    "ranges": {"15": short, "30": long},
                    "signals": {"B": b, "E02": e02, "E04": b and e02}}
        a, b, c = [feature(*v) for v in [(36010, True, True, 4, 10, -1),
                                       (36310, False, False, 15, 15, -1),
                                       (36610, True, False, 8, 15, -1)]]
        self.assertEqual(selection([a, b, c], "C05")[2][0]["reference"], 36310)
        self.assertEqual(selection([a, b, c], "C06")[2][0]["reference"], 36610)
        b["ret15"] = 1
        self.assertEqual(selection([a, b, c], "C05")[2], [])

    def test_holm_keeps_six_empty_contrasts(self):
        results, _ = estimates([], {}, BlockSummary([DAY]))
        self.assertEqual(len(results), 6)
        self.assertTrue(all(r["E01"]["holm_p"] == 1 and not r["passes"] for r in results.values()))

    def test_correspondence_stops_before_archive_access_without_freeze(self):
        from multi_horizon_correspondence import run
        with patch("multi_horizon_correspondence.freeze", side_effect=ValueError), patch(
                "multi_horizon_correspondence.sources") as archive:
            with self.assertRaises(ValueError):
                run()
            archive.assert_not_called()

    def test_later_anchor_differs_from_incremental_peak(self):
        from multi_horizon_market import reanchor
        grid = {t: {"at": t+10, "candle": {"spx": c, "high": c+1, "low": c-1}} for t, c in
                [(36000, 7000), (36300, 6990), (36600, 6995)]}
        paths = {"15": path(grid, 36010, 36310, 7000, "CALL"),
                 "30": path(grid, 36010, 36610, 7000, "CALL"),
                 "60": None, "120": None}
        result = reanchor(paths, grid, "CALL", describe(paths))
        self.assertEqual(result["incremental_peaks"]["15_30"], 0)
        self.assertEqual(result["later_anchor"]["15_30"], 6)
