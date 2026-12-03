import contextlib
import importlib.util
import io
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

SCRIPTS = Path(__file__).parent


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m = _load("m007_block_bootstrap_check", "m007-block-bootstrap-check.py")
t6 = _load("test_m006_power_mde_helpers", "test_m006_power_mde.py")
m6 = m.m6


def small_lib():
    """Pairs: an added losing trade (-50), an added winner (+40), a later entry (+10), an earlier loser (-30)."""
    codes = m6.Codes()
    v = t6.days_from([("2026-05-01", None, 0, None), ("2026-05-04", None, 0, None),
                      ("2026-05-05", 5.0, 0, "11:00:00"), ("2026-05-06", 20.0, 0, "11:00:00")], codes)
    c = t6.days_from([("2026-05-01", -50.0, 0, "10:00:00"), ("2026-05-04", 40.0, 0, "10:00:00"),
                      ("2026-05-05", 15.0, 0, "12:00:00"), ("2026-05-06", -10.0, 0, "10:00:00")], codes)
    return m6.build_library({("E017", "v3"): v, ("E017", "cand"): c})


class StreamTest(unittest.TestCase):

    def test_stream_hash_and_shape(self):
        s = m.frozen_stream()
        self.assertEqual((s.dtype, s.shape, int(s.min()), int(s.max())), (np.dtype(np.int64), (20000, 50), 0, 249))
        self.assertEqual(m.stream_sha(s), m.STREAM_SHA)

    def test_k_boundary(self):
        self.assertEqual(m.K_MAX, 999)
        self.assertTrue(m.passes(np.array([999]))[0])
        self.assertFalse(m.passes(np.array([1000]))[0])
        self.assertLessEqual((999 + 1) / 20001, 0.05)
        self.assertGreater((1000 + 1) / 20001, 0.05)


class TestImplementationTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.starts = m.frozen_stream()
        cls.W = m.count_matrix(cls.starts)

    def test_vectorized_equals_loop(self):
        rng = np.random.default_rng(5)
        ints = rng.integers(-60, 60, size=(3, 250)).astype(float)
        ints[:, -1] -= ints.sum(1)          # integer mean 0: exact arithmetic
        floats = rng.normal(2.0, 50.0, size=(3, 250))
        for d in (ints, floats):
            k = m.test_k(d, self.starts, self.W)
            self.assertEqual(list(k), [m.test_k_loop(row, self.starts) for row in d])

    def test_all_zero_gives_k_max(self):
        k = m.test_k(np.zeros((2, 250)), self.starts, self.W)
        self.assertEqual(list(k), [20000, 20000])
        self.assertEqual(m.p_value(k[0]), 1.0)

    def test_circular_block_sums(self):
        e = np.zeros((1, 250))
        e[0, 248] = 1.0
        self.assertEqual(sorted(np.flatnonzero(m.block_sums(e)[0])), [244, 245, 246, 247, 248])
        e = np.zeros((1, 250))
        e[0, 1] = 1.0
        self.assertEqual(sorted(np.flatnonzero(m.block_sums(e)[0])), [0, 1, 247, 248, 249])

    def test_shift_leaves_resampled_distribution(self):
        d = np.random.default_rng(1).normal(0, 30, size=(1, 250))
        s1 = m.block_sums(d - d.mean(1, keepdims=True))
        s2 = m.block_sums((d + 7.0) - (d + 7.0).mean(1, keepdims=True))
        self.assertTrue(np.allclose(s1, s2, atol=1e-9))

    def test_chunk_invariance(self):
        d = np.random.default_rng(2).normal(3.0, 40.0, size=(9, 250))
        ks = [m.test_k(d, self.starts, self.W, chunk=c) for c in (1, 7, 500)]
        self.assertTrue(all(np.array_equal(ks[0], k) for k in ks[1:]))


class MarkovTest(unittest.TestCase):

    def test_transition_check_passes_for_correct_chain(self):
        drawn, reuse = m.markov_flags(np.random.default_rng(3), 4000, 250, 0.25, 0.8)
        checks = m.transition_checks(drawn, 0.25, 0.8)
        self.assertTrue(all(ok for _, ok, _ in checks), checks)

    def test_transition_check_catches_wrong_rho(self):
        drawn, _ = m.markov_flags(np.random.default_rng(3), 4000, 250, 0.25, 0.7)
        checks = m.transition_checks(drawn, 0.25, 0.8)
        self.assertFalse(all(ok for _, ok, _ in checks))

    def test_per_path_average_would_be_biased(self):
        drawn, _ = m.markov_flags(np.random.default_rng(4), 4000, 250, 0.25, 0.8)
        prev, nxt = drawn[:, :-1], drawn[:, 1:]
        mi = prev.sum(1)
        ratio = np.where(mi > 0, (prev & nxt).sum(1) / np.maximum(mi, 1), np.nan)
        self.assertLess(np.nanmean(ratio), 0.845)            # the biased estimator, about 0.838
        pooled = (prev & nxt).sum() / prev.sum()
        self.assertAlmostEqual(pooled, 0.85, delta=0.005)

    def test_reuse_only_after_drawn_day(self):
        drawn, reuse = m.markov_flags(np.random.default_rng(6), 200, 250, 0.25, 0.8)
        self.assertFalse(reuse[:, 0].any())
        self.assertTrue(np.all(~reuse[:, 1:] | (drawn[:, 1:] & drawn[:, :-1])))

    def test_fresh_chi_square(self):
        probs = np.array([0.5, 0.3, 0.2, 0.0, 0.0001])
        rng = np.random.default_rng(7)
        pair = rng.choice(5, size=(100, 250), p=probs / probs.sum())
        fresh = np.ones((100, 250), bool)
        name, ok, detail = m.fresh_pair_check(pair, fresh, probs)
        self.assertTrue(ok, detail)
        pair[0, 0] = 3                                       # a zero-probability pair drawn
        self.assertFalse(m.fresh_pair_check(pair, fresh, probs)[1])


class DropReuseTest(unittest.TestCase):
    """Second-review case: a reused pair inherits C's drop decision; a fresh draw uses its own uniform."""

    def run_case(self, reuse_day2):
        lib = small_lib()
        pool = m6.Pool(t6.pool_days(10))
        cal = m6.Calib("C", "C", np.array([1.0, 0.0, 0.0, 0.0]), 0.0, 0.5, 0.0)
        drawn = np.array([[True, True]])
        reuse = np.array([[False, reuse_day2]])
        fresh_pair = np.array([[0, 0]])
        fresh_u = np.array([[0.1, 0.9]])          # day 1 drops (0.1 < q); day 2's own uniform would keep the trade
        draws = m.forward_fill(drawn, reuse, fresh_pair, fresh_u)
        idx = np.array([[0, 1]])
        v, c = m6._assemble(pool, idx, lib, cal, draws)
        return v, c

    def test_reuse_inherits_drop(self):
        v, c = self.run_case(True)
        self.assertFalse(c.trade[0, 1])
        self.assertEqual(int(c.ident[0, 1]), int(c.ident[0, 0]))
        self.assertEqual(c.pnl[0, 1, 0] - v.pnl[0, 1, 0], c.pnl[0, 0, 0] - v.pnl[0, 0, 0])

    def test_fresh_uses_own_uniform(self):
        v, c = self.run_case(False)
        self.assertFalse(c.trade[0, 0])
        self.assertTrue(c.trade[0, 1])
        self.assertEqual(c.pnl[0, 1, 0], -50.0)


class PointTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.W = m.Frozen()
        cls.pool = m6.Pool(t6.pool_days(60))
        cls.lib = t6.GridTest().lib3()

    def test_rho0_equals_scenario_i_path_by_path(self):
        out = m.rho0_equivalence(self.pool, self.lib, "B", 0.5, 0.25, 40, self.W)
        self.assertTrue(out[1], out[2])

    def test_unreachable_point_kept(self):
        pt = m.point(self.pool, self.lib, "B", 50.0, 0.25, "I", "daily", 0.0, 20, self.W, {})
        self.assertFalse(pt["reachable"])
        self.assertIsNone(pt["test"])
        self.assertIsNone(pt["bound"])

    def test_c_negative_uses_b(self):
        b = m.point(self.pool, self.lib, "B", -0.2, 0.25, "I", "daily", 0.0, 20, self.W, {})
        c = m.point(self.pool, self.lib, "C", -0.2, 0.25, "I", "daily", 0.0, 20, self.W, {})
        self.assertEqual((c["mech"], c["label"]), ("C", "B"))
        self.assertTrue(b["reachable"])
        self.assertEqual(c["test"], b["test"])

    def test_point_fields(self):
        pt = m.point(self.pool, self.lib, "B", 0.5, 0.25, "II", "weekly", 0.5, 20, self.W, {})
        for k in ("test", "bar", "eight", "all", "testBar", "testEight", "barEight", "drawRate", "changedRate",
                  "injected", "injectedSe", "sdMean", "lag1"):
            self.assertIn(k, pt)
        self.assertEqual(pt["test"]["of"], 20)
        self.assertTrue(0 <= pt["test"]["count"] <= 20)

    def test_bounds_on_counts(self):
        self.assertTrue(m.fp_meets(240))
        self.assertFalse(m.fp_meets(241))
        self.assertTrue(m.power_meets(3120))
        self.assertFalse(m.power_meets(3119))


class TraceTest(unittest.TestCase):

    def test_trace_from_m007_entry(self):
        names = {p.name for p in m.local_modules_m007()}
        self.assertTrue({"m007-block-bootstrap-check.py", "m006-power-mde.py", "e015-cross-divergence.py"} <= names)

    def test_official_refuses_untracked(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(m, "trace_problems", return_value=["x not tracked"]), \
                contextlib.redirect_stdout(io.StringIO()):
            code = m.main(["--results-dir", d, "--out-md", str(Path(d, "o.md")), "--out-json", str(Path(d, "o.json"))])
        self.assertEqual(code, 2)


class UserReviewTest(unittest.TestCase):
    """User review of 2026-12-03: exact ties, the formal Scenario entry at rho 0, reuse rate, no overwriting."""

    @classmethod
    def setUpClass(cls):
        cls.starts = m.frozen_stream()
        cls.W = m.count_matrix(cls.starts)

    def tie_path(self):
        d = np.zeros(250)
        d[[0, 40, 80]] = 7.0
        return d

    def test_tie_path_exact_count_any_chunk(self):
        d = np.tile(self.tie_path(), (7, 1))
        for chunk in (1, 7, 500):
            self.assertEqual(list(m.test_k(d, self.starts, self.W, chunk=chunk)), [1531] * 7)

    def test_near_threshold_rows_not_dropped(self):
        # user review 2: hi and near used different float expressions, so a row could fall in neither
        d = np.zeros(250)
        d[0] = 8.0
        d[40] = 0.00002000999999952
        tp = np.tile(d, (7, 1))
        for chunk in (1, 7, 500):
            self.assertEqual(list(m.test_k(tp, self.starts, self.W, chunk=chunk)), [2456] * 7)

    def test_tie_path_integer_reference(self):
        # resampled raw total >= 42, i.e. the three +7 days drawn at least six times in total
        pos = np.array([0, 40, 80])
        hits = np.zeros(len(self.starts), dtype=np.int64)
        for i in range(5):
            hits += np.isin((self.starts + i) % 250, pos).sum(1)
        self.assertEqual(int((hits >= 6).sum()), 1531)
        self.assertEqual(m.test_k_loop(self.tie_path(), self.starts), 1531)

    def test_exact_on_fractional_ties(self):
        rng = np.random.default_rng(9)
        vals = rng.choice([0.0, 0.1, 0.2, -0.3, 1 / 3], size=(3, 250))
        k = m.test_k(vals, self.starts, self.W, chunk=2)
        self.assertEqual(list(k), [m.test_k_loop(row, self.starts) for row in vals])

    def test_rho0_through_formal_entry(self):
        pool = m6.Pool(t6.pool_days(60))
        lib = t6.GridTest().lib3()
        cal = m6.calibrate(lib, "B", 0.5 / 0.25)
        raw = m.make_raw(np.random.default_rng(1), pool, 250, 30, "weekly", cal.probs)
        a = m.simulate_point(pool, lib, cal, 250, 0.25, 30, "I", "weekly", 0.0, None, raw=raw)
        b = m.simulate_point(pool, lib, cal, 250, 0.25, 30, "II", "weekly", 0.0, None, raw=raw)
        self.assertTrue(np.array_equal(a[0].pnl, b[0].pnl) and np.array_equal(a[1].pnl, b[1].pnl)
                        and np.array_equal(a[2], b[2]))
        c = m.simulate_point(pool, lib, cal, 250, 0.25, 30, "II", "weekly", 0.8, None, raw=raw)
        self.assertFalse(np.array_equal(a[2], c[2]))          # rho is actually used by the formal entry

    def test_reuse_rate_check(self):
        drawn, reuse = m.markov_flags(np.random.default_rng(3), 4000, 250, 0.25, 0.8)
        self.assertTrue(m.reuse_check(drawn, reuse, 0.8)[1])
        self.assertFalse(m.reuse_check(drawn, np.zeros_like(reuse), 0.8)[1])

    def test_self_test_refuses_existing_output(self):
        with tempfile.TemporaryDirectory() as d:
            md = Path(d, "o.md")
            md.write_text("keep", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                code = m.main(["--results-dir", d, "--out-md", str(md), "--out-json", str(Path(d, "o.json")),
                               "--self-test-only"])
            self.assertEqual(code, 2)
            self.assertEqual(md.read_text(encoding="utf-8"), "keep")

    def test_official_name_must_contain_commit(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(m, "trace_problems", return_value=[]), \
                mock.patch.object(m.m6, "head_commit", return_value="abc1234"), \
                contextlib.redirect_stdout(io.StringIO()):
            code = m.main(["--results-dir", d, "--out-md", str(Path(d, "r.md")), "--out-json", str(Path(d, "r.json"))])
        self.assertEqual(code, 2)

    def test_same_md_and_json_refused(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            code = m.main(["--results-dir", d, "--out-md", str(Path(d, "o.x")), "--out-json", str(Path(d, "o.x")),
                           "--self-test-only"])
        self.assertEqual(code, 2)


class AnchorTest(unittest.TestCase):

    def test_autocorrelation_and_variance_ratio(self):
        d = np.tile([1.0, 1.0, 1.0, 1.0, 1.0, -1.0, -1.0, -1.0, -1.0, -1.0], 30)
        out = m.dependence_anchor(d)
        self.assertGreater(out["acf"][0], 0.5)
        self.assertGreater(out["varianceRatio5"], 1.5)


if __name__ == "__main__":
    unittest.main()
