import importlib.util
import os
import unittest

_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "m012-structure-check.py")
_spec = importlib.util.spec_from_file_location("m012_structure_check", _path)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
replay = mod.replay

STEPS = list(range(575, 950, 5))
BASE = 570  # bar index n has label 09:30 + 5n minutes


def label(n):
    m = BASE + 5 * n
    return "%02d:%02d" % (m // 60, m % 60)


def conf(n):
    """Step at which the swing on bar n is confirmed."""
    return BASE + 5 * n + 15


def vis(n):
    """Step at which bar n becomes visible."""
    return BASE + 5 * n + 5


def zig(values, first=2):
    """Bars (h, l, c) whose mid-price zig-zags linearly through pivots every 3 bars.

    Pivot k sits at bar index first + 3k; returns bars 0 .. last pivot + 2.
    """
    idx = [first + 3 * k for k in range(len(values))]
    pts = [(first - 3, values[1])] + list(zip(idx, values)) + [(idx[-1] + 3, values[-2])]
    bars = []
    for n in range(idx[-1] + 3):
        for (a, va), (b, vb) in zip(pts, pts[1:]):
            if a <= n <= b:
                mid = va + (vb - va) * (n - a) / (b - a)
                break
        bars.append((mid + 0.5, mid - 0.5, mid))
    return bars


def run(bars, extra=()):
    candles = [(label(n), *b) for n, b in enumerate(bars) if b is not None]
    candles += list(extra)
    return {r["step"]: r for r in replay(candles, STEPS)}


def events(res):
    return {t: r["events"] for t, r in res.items() if r["events"]}


UP_BASE = zig([110, 100, 112, 102])[:12]  # bars 0..11, UP confirmed at conf(11) = 640


def up_tail(rows):
    return UP_BASE + rows


class SwingTests(unittest.TestCase):
    def test_swing_usable_only_at_L_plus_15_and_first_of_type_unlabelled(self):
        res = run(zig([110, 100, 112, 102]))
        # H at bar 2 (conf 595), L bar 5 (610), H bar 8 (625): only 2 highs / 1 low -> FORMING
        for t in range(575, 640, 5):
            self.assertEqual(res[t]["internal"], "FORMING", t)
            self.assertEqual((res[t]["output"], res[t]["reason"]), ("UNKNOWN", "insufficient swings"))
        self.assertEqual(conf(11), 640)
        self.assertEqual(res[640]["internal"], "UP")
        self.assertEqual(res[640]["output"], "UP")
        self.assertIsNone(res[640]["reason"])
        self.assertEqual(res[640]["events"], ("FORMATION",))
        self.assertEqual(res[640]["parent"], "up")
        self.assertEqual(res[640]["age"], 0)
        self.assertEqual(events(res), {640: ("FORMATION",)})

    def test_tie_left_strict_right_not_strict(self):
        # bars 13 and 14 tie at 114.5; bar 12 is below. First of the tie (bar 13) is the swing.
        rows = [(114.0, 113.0, 113.5), (114.5, 113.1, 113.8), (114.5, 113.2, 113.8),
                (114.0, 113.3, 113.6), (113.9, 113.4, 113.6), (113.8, 113.5, 113.6)]
        res = run(up_tail(rows))
        self.assertEqual(events(res).get(conf(13)), ("CONTINUATION",))
        self.assertNotIn(conf(14), events(res))
        self.assertEqual(res[conf(13)]["age"], 1)

    def test_outside_bar_is_not_a_swing(self):
        rows = [(106, 105, 105.5), (110, 109, 109.5), (114.5, 90, 112), (114.0, 112, 113),
                (113.9, 112.5, 113), (113.8, 113, 113.4)]
        res = run(up_tail(rows))
        self.assertEqual(events(res), {640: ("FORMATION",)})
        self.assertEqual(res[conf(14)]["internal"], "UP")
        self.assertEqual(res[conf(14)]["age"], 0)

    def test_normal_high_is_new_and_continues_trend(self):
        rows = [(106, 105, 105.5), (110, 109, 109.5), (114.5, 113.5, 114), (114.0, 113.6, 113.8),
                (113.9, 113.7, 113.8), (113.8, 113.75, 113.8)]
        res = run(up_tail(rows))
        self.assertEqual(res[conf(14)]["events"], ("CONTINUATION",))
        self.assertEqual(res[conf(14)]["age"], 1)

    def test_invalid_bar_in_window_blocks_swing_but_keeps_structure(self):
        rows = [(106, 105, 105.5), (110, 109, 109.5), (114.5, 113.5, 114),
                (100, 120, 110),  # invalid: high < low
                (113.9, 113.7, 113.8), (113.8, 113.75, 113.8), (113.7, 113.7, 113.7)]
        res = run(up_tail(rows))
        # bar 15 invalid -> step vis(15) has no current bar
        r = res[vis(15)]
        self.assertEqual((r["output"], r["reason"]), ("UNKNOWN", "no current bar"))
        self.assertEqual(r["internal"], "UP")
        self.assertEqual(r["age"], 0)
        # swing at bar 14 is blocked (window includes bar 15), structure not reset
        self.assertEqual(res[conf(14)]["internal"], "UP")
        self.assertEqual(res[conf(14)]["events"], ())
        self.assertEqual(res[conf(14)]["age"], 0)

    def test_duplicate_label_uses_first_valid(self):
        rows = [(106, 105, 105.5), (110, 109, 109.5), (114.5, 113.5, 114), (114.0, 113.6, 113.8),
                (113.9, 113.7, 113.8), (113.8, 113.75, 113.8)]
        bars = up_tail(rows)
        # first duplicate of bar 14 invalid, second valid (the real one), third valid but ignored
        extra = [(label(14), 0, 0, 0), (label(14), 200, 1, 100)]
        cands = [(label(n), *b) for n, b in enumerate(bars) if n != 14]
        cands += [(label(14), 0.0, -1.0, 0.0), (label(14), *bars[14]), (label(14), 200, 1, 100)]
        res = {r["step"]: r for r in replay(cands, STEPS)}
        self.assertEqual(res[conf(14)]["events"], ("CONTINUATION",))


class BreakAndStateTests(unittest.TestCase):
    def test_break_checked_before_swing_confirmed_same_step(self):
        # UP (H110.5, L99.5, H112.5, L101.5). Bar 14 is a lower low (98.5) -> REPLACEMENT at
        # step 655; the confirming bar 16 closes at 101.0, below the old protecting low 101.5.
        rows = [(103.0, 102.5, 103.0), (103.5, 102.2, 103.0), (103.6, 98.5, 103.0),
                (104.0, 99.5, 102.5), (104.5, 99.0, 101.0), (104.5, 99.5, 102.0)]
        res = run(up_tail(rows))
        for t in range(640, 655, 5):
            self.assertEqual(res[t]["internal"], "UP", t)
        r = res[conf(14)]
        self.assertEqual(conf(14), 655)
        self.assertEqual(r["internal"], "BROKEN")
        self.assertEqual(r["breakDir"], "down")
        self.assertEqual(r["events"], ("BREAK",))
        self.assertEqual(r["parent"], "up")
        self.assertIsNone(r["age"])
        self.assertEqual(r["output"], "BROKEN")

    def test_replacement_keeps_state_and_labels_against_earlier_swing(self):
        # UP, then NEW high 111 (< 112.5): LH -> RANGE-COMPRESSION (WEAKENING), parent kept.
        # Then REPLACEMENT high 112: vs replaced 111 it would be HH (-> UP), but it is labelled
        # against 112.5 -> LH, so the state stays RANGE-COMPRESSION with no event.
        # Then an equal high (112) is DISCARDED (would be EQ -> RANGE-EQUAL otherwise).
        highs = {12: 106, 13: 108, 14: 111.0, 15: 110.5, 16: 110.7, 17: 110.8, 18: 110.9,
                 19: 112.0, 20: 111.5, 21: 111.5, 22: 111.3, 23: 111.4, 24: 112.0, 25: 111.8,
                 26: 111.7}
        rows = []
        for n in range(12, 27):
            lo = {12: 105, 13: 107}.get(n, 110 + 0.1 * (n - 14))
            rows.append((highs[n], lo, (highs[n] + lo) / 2))
        res = run(up_tail(rows))
        self.assertEqual(res[conf(14)]["internal"], "RANGE-COMPRESSION")
        self.assertEqual(res[conf(14)]["events"], ("WEAKENING",))
        self.assertEqual(res[conf(14)]["parent"], "up")
        self.assertIsNone(res[conf(14)]["age"])
        for n in (19, 24):
            r = res[conf(n)]
            self.assertEqual(r["internal"], "RANGE-COMPRESSION", n)
            self.assertEqual(r["events"], (), n)
        self.assertEqual(events(res), {640: ("FORMATION",), 655: ("WEAKENING",)})

    def test_new_vs_replacement_age_and_continuation(self):
        # NEW high 114.5 -> CONTINUATION (age 1); REPLACEMENT high 116.5 keeps UP, no event, age 1;
        # DISCARDED high 115.5 changes nothing.
        highs = {12: 106, 13: 110, 14: 114.5, 15: 114.0, 16: 114.2, 17: 114.4, 18: 114.6,
                 19: 116.5, 20: 115.0, 21: 115.0, 22: 114.8, 23: 115.0, 24: 115.5, 25: 115.0,
                 26: 114.9}
        rows = []
        for n in range(12, 27):
            lo = {12: 105, 13: 109}.get(n, 113.5 + 0.1 * (n - 14))
            rows.append((highs[n], lo, (highs[n] + lo) / 2))
        res = run(up_tail(rows))
        self.assertEqual(res[conf(14)]["events"], ("CONTINUATION",))
        self.assertEqual(res[conf(14)]["age"], 1)
        self.assertEqual(res[conf(19)]["events"], ())
        self.assertEqual(res[conf(19)]["internal"], "UP")
        self.assertEqual(res[conf(19)]["age"], 1)
        self.assertEqual(res[conf(24)]["events"], ())
        self.assertEqual(res[conf(24)]["age"], 1)
        self.assertEqual(events(res), {640: ("FORMATION",), 655: ("CONTINUATION",)})

    def test_up_break_resolve_to_range_compression_has_no_parent(self):
        res = run(zig([110, 100, 112, 102, 114, 98, 108, 100]))
        self.assertEqual(res[conf(14)]["events"], ("CONTINUATION",))
        r = res[vis(17)]
        self.assertEqual(vis(17), 660)
        self.assertEqual(r["internal"], "BROKEN")
        self.assertEqual(r["breakDir"], "down")
        self.assertEqual(r["events"], ("BREAK",))
        self.assertEqual(r["parent"], "up")
        # NEW low (bar 17, occurrence = break bar, not strictly after) and NEW high: still BROKEN
        for n in (17, 20):
            self.assertEqual(res[conf(n)]["internal"], "BROKEN", n)
            self.assertEqual(res[conf(n)]["events"], (), n)
            self.assertEqual(res[conf(n)]["breakDir"], "down")
        r = res[conf(23)]
        self.assertEqual(conf(23), 700)
        self.assertEqual(r["internal"], "RANGE-COMPRESSION")
        self.assertEqual(r["events"], ("RANGE ENTRY",))
        self.assertEqual(r["parent"], "none")
        self.assertIsNone(r["breakDir"])

    def test_missing_latest_bar_leaves_broken_intact(self):
        bars = zig([110, 100, 112, 102, 114, 98, 108, 100])
        bars[19] = None  # bar visible at 670
        res = run(bars)
        self.assertEqual(res[660]["internal"], "BROKEN")
        r = res[vis(19)]
        self.assertEqual(vis(19), 670)
        self.assertEqual((r["output"], r["reason"]), ("UNKNOWN", "no current bar"))
        self.assertEqual(r["internal"], "BROKEN")
        self.assertEqual(r["parent"], "up")
        self.assertEqual(r["breakDir"], "down")
        self.assertEqual(r["events"], ())
        r = res[vis(20)]
        self.assertEqual((r["output"], r["internal"], r["breakDir"]), ("BROKEN", "BROKEN", "down"))

    def test_down_trend_break_up_and_reversal(self):
        res = run(zig([100, 110, 98, 108, 96, 112, 102, 114]))
        self.assertEqual(res[conf(11)]["internal"], "DOWN")
        self.assertEqual(res[conf(11)]["events"], ("FORMATION",))
        self.assertEqual(res[conf(11)]["parent"], "down")
        self.assertEqual(res[conf(14)]["events"], ("CONTINUATION",))
        r = res[vis(17)]
        self.assertEqual(r["internal"], "BROKEN")
        self.assertEqual(r["breakDir"], "up")
        self.assertEqual(r["events"], ("BREAK",))
        self.assertEqual(res[conf(20)]["internal"], "BROKEN")
        r = res[conf(23)]
        self.assertEqual(r["internal"], "UP")
        self.assertEqual(r["events"], ("REVERSAL",))
        self.assertEqual(r["parent"], "up")
        self.assertEqual(r["age"], 0)
        self.assertIsNone(r["breakDir"])

    def test_up_never_becomes_down_in_one_step(self):
        for vals in ([110, 100, 112, 102, 114, 98, 108, 100],
                     [100, 110, 98, 108, 96, 112, 102, 114],
                     [110, 100, 112, 102, 108, 96, 104, 94, 100]):
            res = run(zig(vals))
            prev = None
            for t in STEPS:
                cur = res[t]["internal"]
                if prev is not None:
                    self.assertNotIn((prev, cur), (("UP", "DOWN"), ("DOWN", "UP")), (vals, t))
                prev = cur


class PreSessionAndFieldTests(unittest.TestCase):
    def test_pre_session_window_gives_not_yet_and_no_swing(self):
        # candles from 09:20 (bars at 560, 565) and a clear high at 09:30 (label 570)
        pre = [("09:20", 10, 9, 9.5), ("09:25", 10, 9, 9.5), ("09:30", 12, 9, 10),
               ("09:35", 10, 9, 9.5), ("09:40", 10, 9, 9.5)]
        res = {r["step"]: r for r in replay(pre, STEPS)}
        # bar 09:30 would be confirmed at 585, window 560..580 reaches before 09:30
        self.assertEqual(res[585]["swingCheck"], "NOT YET")
        self.assertIsNone(res[585]["swing"])
        for t in (575, 580, 585, 590):
            self.assertEqual(res[t]["swingCheck"] if res[t]["swingCheck"] != "NO BAR" else "NOT YET",
                             "NOT YET")
        # the first window fully inside the session is at 595: in-session missing bars are GAP
        self.assertEqual(res[595]["swingCheck"], "NO BAR")  # latest bar 590 missing
        full = run(zig([110, 100, 112, 102]))
        self.assertEqual(full[595]["swingCheck"], "SWING")
        self.assertEqual(full[595]["swing"], ("H", 110.5, 580, "NEW", None))
        self.assertEqual(full[600]["swingCheck"], "NONE")

    def test_gap_and_outside_categories(self):
        rows = [(106, 105, 105.5), (110, 109, 109.5), (114.5, 90, 112), (114.0, 112, 113),
                (113.9, 112.5, 113), (113.8, 113, 113.4)]
        self.assertEqual(run(up_tail(rows))[conf(14)]["swingCheck"], "OUTSIDE")
        bars = list(up_tail(rows))
        bars[13] = None
        self.assertEqual(run(bars)[conf(14)]["swingCheck"], "GAP")

    def test_state_entry_unchanged_by_missing_bar_step(self):
        bars = zig([110, 100, 112, 102, 114, 98, 108, 100])
        bars[19] = None
        res = run(bars)
        self.assertEqual(res[575]["stateEntry"], 575)
        self.assertEqual(res[640]["stateEntry"], 640)
        self.assertEqual(res[655]["stateEntry"], 640)  # CONTINUATION keeps the state
        self.assertEqual(res[660]["stateEntry"], 660)  # BROKEN entered
        self.assertEqual(res[665]["stateEntry"], 660)
        self.assertEqual(res[670]["swingCheck"], "NO BAR")
        self.assertEqual(res[670]["stateEntry"], 660)
        self.assertIsNone(res[670]["swing"])
        self.assertEqual(res[670]["changedFrom"], ())

    def test_last_break_kept_after_resolution_and_replaced_by_newer(self):
        res = run(zig([110, 100, 112, 102, 114, 98, 108, 100]))
        self.assertIsNone(res[655]["lastBreak"])
        self.assertEqual(res[660]["lastBreak"], (660, 655, "down"))
        self.assertEqual(res[660]["changedFrom"], ("UP",))
        self.assertEqual(res[700]["internal"], "RANGE-COMPRESSION")
        self.assertEqual(res[700]["changedFrom"], ("BROKEN",))
        self.assertEqual(res[700]["lastBreak"], (660, 655, "down"))
        self.assertEqual(res[700]["stateEntry"], 700)
        self.assertEqual(res[700]["swing"], ("L", 99.5, 685, "NEW", "HL"))
        self.assertEqual(res[700]["lastSwing"], ("L", 99.5, 685, "HL"))
        self.assertIsNone(res[700]["protecting"])
        # down-trend scenario: break up, resolution to UP, then protecting low is set
        d = run(zig([100, 110, 98, 108, 96, 112, 102, 114]))
        self.assertEqual(d[660]["lastBreak"], (660, 655, "up"))
        self.assertEqual(d[700]["changedFrom"], ("BROKEN",))
        self.assertEqual(d[700]["lastBreak"], (660, 655, "up"))
        self.assertEqual(d[700]["protecting"], 101.5)
        self.assertEqual(d[640]["protecting"], 108.5)

    def test_newer_break_replaces_last_break(self):
        # UP, break down, resolve to UP, break down again
        vals = [110, 100, 112, 102, 114, 98, 108, 100, 116, 104, 118, 90]
        res = run(zig(vals))
        breaks = sorted({r["lastBreak"] for r in res.values() if r["lastBreak"]})
        self.assertGreaterEqual(len(breaks), 2, breaks)
        self.assertEqual(breaks[0], (660, 655, "down"))
        last = [r["lastBreak"] for t, r in sorted(res.items()) if r["lastBreak"]][-1]
        self.assertNotEqual(last, breaks[0])

    def test_discarded_swing_fields(self):
        highs = {12: 106, 13: 108, 14: 111.0, 15: 110.5, 16: 110.7, 17: 110.8, 18: 110.9,
                 19: 112.0, 20: 111.5, 21: 111.5, 22: 111.3, 23: 111.4, 24: 112.0, 25: 111.8,
                 26: 111.7}
        rows = []
        for n in range(12, 27):
            lo = {12: 105, 13: 107}.get(n, 110 + 0.1 * (n - 14))
            rows.append((highs[n], lo, (highs[n] + lo) / 2))
        res = run(up_tail(rows))
        r = res[conf(24)]
        self.assertEqual(r["swing"], ("H", 112.0, BASE + 5 * 24, "DISCARDED", None))
        self.assertEqual(r["lastSwing"], ("H", 112.0, BASE + 5 * 19, "LH"))
        self.assertEqual(r["changedFrom"], ())


if __name__ == "__main__":
    unittest.main()
