"""M007: check of the frozen primary test (one-sided 5-day circular block bootstrap) at N = 250 (read-only).

Spec: strategies/odte-spx-credit-spread/research/M007-block-bootstrap-check.md (revision 2).

Stages (each runs only when the previous one passes):
  1-3. M006 stages: inputs and seal, four-cell reconciliation and library, historical scoring;
  4. self-checks: the test implementation, the frozen stream, the Scenario II mechanics (section 6);
  5. the grid (official run only; the script and every local module it loads, enumerated from this entry, must be
     tracked by HEAD and unchanged).
No backtest is run, no raw candle data is read, and no date after 2026-11-24 is accepted.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy import stats


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m6 = _load("m006_power_mde", "m006-power-mde.py")

REPO = m6.REPO
N = 250
R = 4000
B = 20000
BLOCK = 5
NBLOCKS = 50
SEED = 20261203
STREAM_SHA = "1aa089637ba40321efd7baa8970dbe661b56bfaf36f0cac0f9e0d4c0aa3f068c"
LEVEL = 0.05
K_MAX = max(k for k in range(B + 1) if (k + 1) / (B + 1) <= LEVEL)
EFFECT_BAR = 8.0
DELTAS = (-3, 0, 3, 5, 8, 10, 12)
P_I = (0.10, 0.25, 0.50)
P_II = 0.25
RHOS = (0.0, 0.5, 0.8)
MECHS = m6.MECHS
FP_MAX = 240
POWER_MIN = 3120
CHUNK = 500


# ---------------------------------------------------------------- the frozen test (section 3)

def frozen_stream():
    return np.random.default_rng(SEED).integers(0, N, size=(B, NBLOCKS), dtype=np.int64)


def stream_sha(starts):
    return hashlib.sha256(np.ascontiguousarray(starts, dtype="<i8").tobytes(order="C")).hexdigest()


def count_matrix(starts):
    """W[b, j] = how many times start j is drawn in resample b."""
    W = np.zeros((starts.shape[0], N))
    np.add.at(W, (np.repeat(np.arange(starts.shape[0]), starts.shape[1]), starts.ravel()), 1.0)
    return W


def block_sums(e):
    """Circular 5-day block sums S_j = e_j + ... + e_{j+4} (indices mod N), per row."""
    return sum(np.roll(e, -i, axis=1) for i in range(BLOCK))


def exact_ints(row):
    """The float64 values of one path as exact integers on a common power-of-two scale."""
    ratios = [float(v).as_integer_ratio() for v in row]
    den = max(q for _, q in ratios)
    return [n * (den // q) for n, q in ratios]


def test_k(d, starts, W, chunk=CHUNK):
    """k = number of resamples whose de-meaned mean is >= the observed mean, evaluated exactly.

    Every resample covers exactly N day positions, so "resampled mean of e >= m" is the same as
    "resampled raw total T_b >= 2 * sum(d)" in exact arithmetic. The float matrix product decides the rows that are
    clearly above or below; rows within a generous rounding bound of the threshold are recomputed exactly with
    integers, so k does not depend on summation order or chunk size (user review, 2026-12-03).
    """
    d = np.asarray(d, float)
    out = np.empty(len(d), dtype=np.int64)
    for a in range(0, len(d), chunk):
        x = d[a:a + chunk]
        raw = block_sums(x)
        totals = raw @ W.T
        thr = 2.0 * x.sum(1)
        tol = 1e-8 * (1.0 + N * np.abs(x).max(1))
        for i in range(len(x)):
            # one float difference decides both sides, so above / below / near are exclusive and exhaustive
            # (user review 2: separate expressions let a row fall in neither branch)
            delta = totals[i] - thr[i]
            hi = delta > tol[i]
            lo = delta < -tol[i]
            near = np.flatnonzero(~(hi | lo))
            k = int(hi.sum())
            if len(near):
                ints = exact_ints(x[i])
                dsum = np.array([sum(ints[(j + t) % N] for t in range(BLOCK)) for j in range(N)], dtype=object)
                t_exact = dsum[starts[near]].sum(1)
                k += int(sum(1 for v in t_exact if v >= 2 * sum(ints)))
            out[a + i] = k
    return out


def test_k_loop(d, starts):
    """Literal section 3 for one path in exact rational arithmetic (independent reference)."""
    from fractions import Fraction
    vals = [Fraction(float(v)) for v in d]
    mean = sum(vals) / N
    e = [v - mean for v in vals]
    s = [sum(e[(j + i) % N] for i in range(BLOCK)) for j in range(N)]
    k = 0
    for row in starts:
        if sum(s[j] for j in row) / N >= mean:
            k += 1
    return k


def p_value(k):
    return (k + 1) / (B + 1)


def passes(k):
    return np.asarray(k) <= K_MAX


# ---------------------------------------------------------------- Scenario II draws (section 4.2)

def markov_from_uniforms(u_draw, u_reuse, p, rho):
    """Draw flags (two-state Markov chain, first day Bernoulli(p)) and reuse flags, from given uniforms.

    Day 0 is drawn when u_draw < p; day t when u_draw < rho + (1 - rho) p after a drawn day, (1 - rho) p otherwise.
    At rho = 0 this is exactly the independent rule u_draw < p of Scenario I on the same uniforms.
    """
    reps, n = u_draw.shape
    drawn = np.zeros((reps, n), bool)
    drawn[:, 0] = u_draw[:, 0] < p
    for t in range(1, n):
        prob = np.where(drawn[:, t - 1], rho + (1 - rho) * p, (1 - rho) * p)
        drawn[:, t] = u_draw[:, t] < prob
    reuse = np.zeros((reps, n), bool)
    reuse[:, 1:] = drawn[:, 1:] & drawn[:, :-1] & (u_reuse[:, 1:] < rho)
    return drawn, reuse


def markov_flags(rng, reps, n, p, rho):
    return markov_from_uniforms(rng.random((reps, n)), rng.random((reps, n)), p, rho)


def forward_fill(drawn, reuse, fresh_pair, fresh_u):
    """Pair index and drop uniform per day: a reused day copies the previous day's pair and drop uniform."""
    pair = fresh_pair.copy()
    u = fresh_u.copy()
    for t in range(1, pair.shape[1]):
        r = reuse[:, t]
        pair[r, t] = pair[r, t - 1]
        u[r, t] = u[r, t - 1]
    return m6.Draws(drawn, pair, u)


class Raw:
    """The underlying random inputs of one batch, shared by both scenarios (base path, uniforms, fresh pairs)."""

    def __init__(self, idx, u_draw, u_reuse, fresh_pair, fresh_u):
        self.idx, self.u_draw, self.u_reuse, self.fresh_pair, self.fresh_u = idx, u_draw, u_reuse, fresh_pair, fresh_u


def make_raw(rng, pool, n, reps, scheme, probs):
    idx = m6.base_index(rng, pool, n, reps, scheme)
    pr = np.asarray(probs, float)
    return Raw(idx, rng.random((reps, n)), rng.random((reps, n)),
               rng.choice(len(pr), size=(reps, n), p=pr / pr.sum()), rng.random((reps, n)))


def draws_from_raw(raw, p, scenario, rho):
    """Scenario I: independent draws u_draw < p. Scenario II: the Markov chain with reuse (section 4.2)."""
    if scenario == "I":
        drawn = raw.u_draw < p
        reuse = np.zeros_like(drawn)
    else:
        drawn, reuse = markov_from_uniforms(raw.u_draw, raw.u_reuse, p, rho)
    return forward_fill(drawn, reuse, raw.fresh_pair, raw.fresh_u), reuse


def scenario_ii(rng, reps, n, p, rho, probs):
    drawn, reuse = markov_flags(rng, reps, n, p, rho)
    pr = np.asarray(probs, float)
    fresh_pair = rng.choice(len(pr), size=(reps, n), p=pr / pr.sum())
    fresh_u = rng.random((reps, n))
    return forward_fill(drawn, reuse, fresh_pair, fresh_u), reuse


def reuse_check(drawn, reuse, rho, z=4.0):
    """Conditional reuse rate on days drawn after a drawn day, checked with path residuals."""
    both = np.zeros_like(drawn)
    both[:, 1:] = drawn[:, 1:] & drawn[:, :-1]
    Y = (reuse & both).sum(1).astype(float)
    M = both.sum(1).astype(float)
    U = Y - rho * M
    lim = z * U.std(ddof=1) / math.sqrt(len(U)) if len(U) > 1 else 0.0
    pooled = Y.sum() / M.sum() if M.sum() else float("nan")
    bad = bool((reuse & ~both).any())
    return ("P(reuse | drawn after drawn)", (abs(U.mean()) <= lim) and not bad and (rho == 0 or Y.sum() > 0),
            f"pooled {pooled:.4f} (target {rho}); mean residual {U.mean():.4f}, limit {lim:.4f}"
            + ("; reuse outside drawn-after-drawn days" if bad else ""))


def transition_checks(drawn, p, rho, z=4.0):
    """Section 6.4: first-day rate, and pooled transitions checked with path residuals U_i = Y_i - q M_i."""
    reps = len(drawn)
    out = []
    first = drawn[:, 0].astype(float)
    se = math.sqrt(p * (1 - p) / reps)
    out.append(("first-day draw rate", abs(first.mean() - p) <= z * se,
                f"{first.mean():.4f} (target {p}, 4 SE {z * se:.4f})"))
    prev, nxt = drawn[:, :-1], drawn[:, 1:]
    for name, state, q in (("P(drawn | drawn)", True, rho + (1 - rho) * p),
                           ("P(drawn | not drawn)", False, (1 - rho) * p)):
        src = prev if state else ~prev
        Y = (src & nxt).sum(1).astype(float)
        M = src.sum(1).astype(float)
        U = Y - q * M
        lim = z * U.std(ddof=1) / math.sqrt(reps) if reps > 1 else 0.0
        pooled = Y.sum() / M.sum() if M.sum() else float("nan")
        out.append((name, abs(U.mean()) <= lim,
                    f"pooled {pooled:.4f} (target {q:.4f}); mean residual {U.mean():.4f}, limit {lim:.4f}"))
    return out


def fresh_pair_check(pair, fresh, probs):
    """Chi-square on fresh draws only; zero-probability pairs must never be drawn; expected < 5 pooled."""
    probs = np.asarray(probs, float)
    probs = probs / probs.sum()
    drawn_pairs = pair[fresh]
    counts = np.bincount(drawn_pairs, minlength=len(probs)).astype(float)
    zero = probs == 0
    if counts[zero].sum() > 0:
        return ("fresh pair draws", False, f"{int(counts[zero].sum())} draws of zero-probability pairs")
    total = counts.sum()
    exp = probs * total
    keep = ~zero & (exp >= 5)
    pool = ~zero & ~keep
    obs = list(counts[keep])
    ex = list(exp[keep])
    if pool.any():
        obs.append(counts[pool].sum())
        ex.append(exp[pool].sum())
    if len(obs) < 2:
        return ("fresh pair draws", True, f"{int(total)} fresh draws; one category, nothing to test")
    chi = float(sum((o - e) ** 2 / e for o, e in zip(obs, ex)))
    pv = float(stats.chi2.sf(chi, len(obs) - 1))
    return ("fresh pair draws", pv > 0.001,
            f"{int(total)} fresh draws, {len(obs)} categories ({int(pool.sum())} pooled), chi2 {chi:.1f}, p {pv:.4f}")


# ---------------------------------------------------------------- one grid point (section 5)

def _rate(mask):
    x = float(np.mean(mask)) if len(mask) else None
    return {"rate": x, "count": int(np.sum(mask)), "of": int(len(mask)),
            "se": math.sqrt(x * (1 - x) / len(mask)) if len(mask) else None}


def simulate_point(pool, lib, calib, n, p, reps, scenario, scheme, rho, rng, raw=None):
    """One batch of paths (the formal entry of both scenarios): v3 and candidate batches plus the draw flags."""
    if raw is None:
        raw = make_raw(rng, pool, n, reps, scheme, calib.probs)
    draws, _ = draws_from_raw(raw, p, scenario, rho)
    v, c = m6._assemble(pool, raw.idx, lib, calib, draws)
    return v, c, draws.drawn


class Frozen:
    """The frozen block-start matrix and its count matrix."""

    def __init__(self, starts=None):
        self.starts = frozen_stream() if starts is None else starts
        self.W = count_matrix(self.starts)


def evaluate(v, c, F):
    d = c.pnl[:, :, 0] - v.pnl[:, :, 0]
    s = m6.score_batch(v, c, "reference")
    k = test_k(d, F.starts, F.W)
    return d, s, k


def point(pool, lib, mech, delta, p, scenario, scheme, rho, reps, F, calibs):
    if mech == "C" and delta < 0:
        out = dict(point(pool, lib, "B", delta, p, scenario, scheme, rho, reps, F, calibs))
        out.update(mech="C", label="B")
        return out
    cal = m6._calib(lib, mech, delta / p, "S-all", calibs)
    pt = {"scenario": scenario, "scheme": scheme, "rho": rho, "mech": mech, "label": mech, "p": p, "delta": delta,
          "reachable": cal is not None, "reps": reps}
    kind = bound_kind(scenario, delta, p, mech, rho)
    keys = ("test", "bar", "eight", "all", "testBar", "testEight", "barEight", "drawRate", "changedRate", "injected",
            "injectedSe", "sdMean", "lag1", "bound")
    for k_ in keys:
        pt[k_] = None
    pt["boundKind"] = kind
    if cal is None:
        return pt
    rng = m6._rng(m6._key("M007", scenario, scheme, rho, mech, p, delta))
    parts = []
    done = 0
    chunk = max(1, min(reps, CHUNK))
    while done < reps:
        r = min(chunk, reps - done)
        v, c, drawn = simulate_point(pool, lib, cal, N, p, r, scenario, scheme, rho, rng)
        d, s, k = evaluate(v, c, F)
        dm = d - d.mean(1, keepdims=True)
        denom = (dm ** 2).sum(1)
        lag1 = np.where(denom > 0, (dm[:, 1:] * dm[:, :-1]).sum(1) / np.where(denom > 0, denom, 1), np.nan)
        parts.append({"test": passes(k), "bar": d.mean(1) >= EFFECT_BAR, "eight": s["verdict"] == m6.PASS,
                      "mean": d.mean(1), "drawn": drawn.mean(1), "changed": s["changed"] / N, "lag1": lag1,
                      "k": k})
        done += r
    a = {k_: np.concatenate([x[k_] for x in parts]) for k_ in parts[0]}
    t, b, e = a["test"], a["bar"], a["eight"]
    pt.update(test=_rate(t), bar=_rate(b), eight=_rate(e), all=_rate(t & b & e), testBar=_rate(t & b),
              testEight=_rate(t & e), barEight=_rate(b & e),
              drawRate=float(a["drawn"].mean()), changedRate=float(a["changed"].mean()),
              injected=float(a["mean"].mean()), injectedSe=float(a["mean"].std(ddof=1) / math.sqrt(reps)),
              sdMean=float(a["mean"].std(ddof=1)), lag1=float(np.nanmean(a["lag1"])),
              normalBar=float(stats.norm.cdf((delta - EFFECT_BAR) / a["mean"].std(ddof=1)))
              if a["mean"].std(ddof=1) > 0 else None)
    if pt["boundKind"]:
        meets = power_meets if pt["boundKind"] == "power at +8" else fp_meets
        pt["bound"] = {"kind": pt["boundKind"], "meets": meets(pt["test"]["count"])}
    return pt


def bound_kind(scenario, delta, p, mech, rho):
    """Which preset bound (section 7) a point is judged on, if any."""
    if scenario == "I" and delta == 0:
        return "false positive"
    if scenario == "II" and delta == 0 and rho > 0:
        return "false positive (runs)"
    if scenario == "I" and delta == 8 and p == 0.25 and mech in ("A", "B", "C"):
        return "power at +8"
    return None


def fp_meets(count):
    return count <= FP_MAX


def power_meets(count):
    return count >= POWER_MIN


# ---------------------------------------------------------------- self-checks (section 6)

def rho0_equivalence(pool, lib, mech, delta, p, reps, F):
    """Scenario II at rho = 0 and Scenario I through the formal entry on the same raw inputs: every path identical."""
    cal = m6.calibrate(lib, mech, delta / p)
    if cal is None:
        return (f"rho 0 equals Scenario I ({mech})", False, f"{mech} at {delta} unreachable")
    raw = make_raw(m6._rng(m6._key("M007", "self", "rho0", mech)), pool, N, reps, "weekly", cal.probs)
    v1, c1, dr1 = simulate_point(pool, lib, cal, N, p, reps, "I", "weekly", 0.0, None, raw=raw)
    v2, c2, dr2 = simulate_point(pool, lib, cal, N, p, reps, "II", "weekly", 0.0, None, raw=raw)
    d1, s1, k1 = evaluate(v1, c1, F)
    d2, s2, k2 = evaluate(v2, c2, F)
    same = (np.array_equal(dr1, dr2) and np.array_equal(d1, d2) and np.array_equal(k1, k2)
            and np.array_equal(s1["verdict"], s2["verdict"])
            and np.array_equal(d1.mean(1) >= EFFECT_BAR, d2.mean(1) >= EFFECT_BAR))
    v3_, c3, dr3 = simulate_point(pool, lib, cal, N, p, reps, "II", "weekly", 0.8, None, raw=raw)
    uses_rho = not np.array_equal(dr1, dr3)
    return (f"rho 0 equals Scenario I ({mech})", bool(same and uses_rho),
            f"{reps} paths through simulate_point: draws, d, k, verdict and effect bar identical; rho 0.8 on the "
            f"same inputs differs: {uses_rho}")

def drop_reuse_check(pool, lib):
    """Section 6.4: a reused added losing pair inherits day 1's drop decision; a fresh draw uses its own uniform."""
    cand = np.flatnonzero(lib.added & lib.cand.trade & (lib.cand.pnl[:, 0] < 0))
    if not len(cand):
        return ("C drop reuse", False, "no added losing pair")
    j = int(cand[0])
    probs = np.zeros(len(lib.diff))
    probs[j] = 1.0
    cal = m6.Calib("C", "C", probs, 0.0, 0.5, 0.0)
    idx = np.array([[0, 1]])
    res = {}
    for reuse_day2 in (True, False):
        draws = forward_fill(np.array([[True, True]]), np.array([[False, reuse_day2]]), np.array([[j, j]]),
                             np.array([[0.1, 0.9]]))
        v, c = m6._assemble(pool, idx, lib, cal, draws)
        res[reuse_day2] = (bool(c.trade[0, 0]), bool(c.trade[0, 1]), int(c.ident[0, 1]),
                           float(c.pnl[0, 1, 0] - v.pnl[0, 1, 0]), float(c.pnl[0, 0, 0] - v.pnl[0, 0, 0]),
                           int(c.ident[0, 0]))
    r, f = res[True], res[False]
    ok = (not r[0] and not r[1] and r[3] == r[4] and r[2] == r[5]) and (not f[0] and f[1] and f[2] != f[5])
    return ("C drop reuse", ok, f"reuse: day 2 trade {r[1]} (day 1 {r[0]}), identity {r[2]} vs day 1 {r[5]}, "
                                f"diff {r[3]} vs day 1 {r[4]}; fresh: day 2 trade {f[1]}, identity {f[2]}")


def tie_path():
    """User review counterexample: +7 on days 1, 41 and 81, 0 elsewhere; exact k = 1531 (raw total >= 42)."""
    d = np.zeros(N)
    d[[0, 40, 80]] = 7.0
    return d


def self_checks(pool, lib, F, reps=R):
    out = []
    starts = F.starts
    # 6.2 test implementation
    rng = np.random.default_rng(11)
    ints = rng.integers(-60, 60, size=(3, N)).astype(float)
    ints[:, -1] -= ints.sum(1)
    floats = rng.normal(2.0, 50.0, size=(3, N))
    ties = np.vstack([tie_path(), np.random.default_rng(13).choice([0.0, 0.1, 0.2, -0.3, 1 / 3], size=(2, N))])
    ok = all(list(test_k(d, starts, F.W)) == [test_k_loop(row, starts) for row in d] for d in (ints, floats, ties))
    out.append(("k equals the exact rational loop", ok, "3 integer, 3 float and 3 tie-rich series"))
    tp = np.tile(tie_path(), (7, 1))
    ks = {c: list(test_k(tp, starts, F.W, chunk=c)) for c in (1, 7, 500)}
    out.append(("tie path, any chunk", all(v == [1531] * 7 for v in ks.values()),
                f"k per chunk size: {sorted({x for v in ks.values() for x in v})} (exact 1531)"))
    d2 = np.zeros(N)
    d2[0], d2[40] = 8.0, 0.00002000999999952
    tp2 = np.tile(d2, (7, 1))
    ks2 = {c: list(test_k(tp2, starts, F.W, chunk=c)) for c in (1, 7, 500)}
    ref2 = test_k_loop(d2, starts)
    out.append(("near-threshold path, any chunk", ref2 == 2456 and all(v == [2456] * 7 for v in ks2.values()),
                f"k per chunk size: {sorted({x for v in ks2.values() for x in v})}; exact loop {ref2} (expected 2456)"))
    k0 = test_k(np.zeros((1, N)), starts, F.W)
    out.append(("all-zero d", int(k0[0]) == B and p_value(k0[0]) == 1.0, f"k {int(k0[0])}, p {p_value(k0[0])}"))
    e = np.zeros((1, N))
    e[0, 1] = 1.0
    out.append(("circular indexing", sorted(np.flatnonzero(block_sums(e)[0])) == [0, 1, 247, 248, 249],
                "a unit at index 1 enters blocks 247, 248, 249, 0, 1"))
    x = np.random.default_rng(14).normal(0, 30, size=(1, N))
    out.append(("constant shift", bool(np.allclose(block_sums(x - x.mean(1, keepdims=True)),
                                                   block_sums((x + 7.0) - (x + 7.0).mean(1, keepdims=True)),
                                                   atol=1e-9)), "d + 7 gives the same de-meaned block sums"))
    out.append(("boundary", bool(passes(np.array([999]))[0]) and not bool(passes(np.array([1000]))[0])
                and K_MAX == 999, "k 999 passes, k 1000 fails"))
    d = np.random.default_rng(12).normal(3, 40, size=(9, N))
    kc = [test_k(d, starts, F.W, chunk=c) for c in (1, 7, 500)]
    out.append(("chunk invariance", all(np.array_equal(kc[0], k) for k in kc[1:]), "chunk 1, 7 and 500"))
    # 6.3 stream
    out.append(("frozen stream", starts.dtype == np.int64 and starts.shape == (B, NBLOCKS) and int(starts.min()) == 0
                and int(starts.max()) == N - 1 and stream_sha(starts) == STREAM_SHA,
                f"numpy {np.__version__}, sha256 {stream_sha(starts)}"))
    # 6.4 Scenario II mechanics, through the formal draw construction
    for mech in MECHS:
        cal = m6.calibrate(lib, mech, 8.0 / P_II)
        if cal is None:
            out.append((f"{mech}: calibration at +8", False, "unreachable"))
            continue
        for rho in RHOS:
            raw = make_raw(m6._rng(m6._key("M007", "self", "mech", mech, rho)), pool, N, reps, "weekly", cal.probs)
            draws, reuse = draws_from_raw(raw, P_II, "II", rho)
            if mech == "A":
                for name, ok_, det in transition_checks(draws.drawn, P_II, rho):
                    out.append((f"rho {rho}: {name}", ok_, det))
                name, ok_, det = reuse_check(draws.drawn, reuse, rho)
                out.append((f"rho {rho}: {name}", ok_, det))
            name, ok_, det = fresh_pair_check(draws.pair, draws.drawn & ~reuse, cal.probs)
            out.append((f"{mech} rho {rho}: {name}", ok_, det))
            v, c, _ = simulate_point(pool, lib, cal, N, P_II, reps, "II", "weekly", rho, None, raw=raw)
            dmean = (c.pnl[:, :, 0] - v.pnl[:, :, 0]).mean(1)
            se = dmean.std(ddof=1) / math.sqrt(reps)
            out.append((f"{mech} rho {rho}: injected effect", abs(dmean.mean() - 8.0) <= 4 * se,
                        f"{dmean.mean():.3f} per day (target 8, 4 SE {4 * se:.3f})"))
    out.append(drop_reuse_check(pool, lib))
    for mech in MECHS:
        out.append(rho0_equivalence(pool, lib, mech, 8.0, P_II, reps, F))
    return out


# ---------------------------------------------------------------- dependence anchor (section 4.3)

def dependence_anchor(d):
    d = np.asarray(d, float)
    x = d - d.mean()
    var = (x ** 2).sum()
    acf = [float((x[h:] * x[:-h]).sum() / var) if var > 0 else None for h in range(1, 6)]
    nb = len(d) // BLOCK
    sums = d[:nb * BLOCK].reshape(nb, BLOCK).sum(1)
    vr = float(sums.var(ddof=1) / (BLOCK * d.var(ddof=1))) if d.var(ddof=1) > 0 else None
    return {"days": len(d), "acf": acf, "varianceRatio5": vr}


# ---------------------------------------------------------------- grid, traceability, render, CLI

def run_grid(pool, lib, F, reps=R, progress=None):
    calibs, pts = {}, []
    for mech in MECHS:
        for p in P_I:
            for scheme in m6.SCHEMES:
                for delta in DELTAS:
                    pts.append(point(pool, lib, mech, float(delta), p, "I", scheme, 0.0, reps, F, calibs))
            if progress:
                progress(f"I {mech} p={p}")
        for rho in RHOS:
            for delta in DELTAS:
                pts.append(point(pool, lib, mech, float(delta), P_II, "II", "weekly", rho, reps, F, calibs))
            if progress:
                progress(f"II {mech} rho={rho}")
    return pts


def local_modules_m007():
    return m6.local_modules(start=Path(__file__).resolve(), seen=[])


def trace_problems():
    out = []
    files = [str(p.relative_to(REPO)).replace("\\", "/") for p in local_modules_m007()]
    for f in files:
        if subprocess.run(["git", "ls-files", "--error-unmatch", f], cwd=REPO, capture_output=True).returncode:
            out.append(f"{f} is not tracked by git")
    if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", *files], cwd=REPO, capture_output=True).returncode:
        out.append("the script or a local module it loads differs from HEAD")
    return out


def _cell(x, kind="rate"):
    if x is None:
        return "UNREACHABLE"
    return f"{x['rate']:.3f} ({x['count']})"


def render(rep):
    T = m6._table
    out = [f"# M007 — check of the frozen block-bootstrap test ({rep['mode']})", "",
           "Produced by `scripts/m007-block-bootstrap-check.py`; unedited. Spec: "
           "`strategies/odte-spx-credit-spread/research/M007-block-bootstrap-check.md` (revision 2).", "",
           f"- Commit `{rep['commit']}`; {rep['reps']} paths per point; N = {N}; python {rep['python']}, "
           f"numpy {rep['numpy']}; frozen stream sha256 `{STREAM_SHA}`.",
           f"- Test: one-sided, k <= {K_MAX} of {B} (p = (k+1)/{B + 1} <= {LEVEL}). Bounds: false positives <= "
           f"{FP_MAX}/{R}; power at +8 (Scenario I, p 0.25, A-C) >= {POWER_MIN}/{R}.", ""]
    out.append(m6.render_stages(rep))
    if "anchor" in rep:
        out.append("## Dependence anchor (real paired series, descriptive; short series estimate dependence poorly)\n")
        out.append(T(["Series", "Days", "ACF lag 1-5", "Var(5-day sums) / (5 Var d)"],
                     [[k, v["days"], [None if a is None else round(a, 3) for a in v["acf"]], _p(v["varianceRatio5"])]
                      for k, v in rep["anchor"].items()]))
        out.append("")
    if "grid" not in rep:
        return "\n".join(out) + "\n"
    pts = rep["grid"]
    idx = {(q["scenario"], q["scheme"], q["rho"], q["mech"], q["p"], q["delta"]): q for q in pts}
    head = [f"Δ {d:+g}" for d in DELTAS]
    for item, title in (("test", "Test pass rate P(p <= 0.05) (false positives at Δ <= 0, power at Δ > 0)"),
                        ("bar", "Effect bar P(observed mean >= 8)"),
                        ("eight", "Eight criteria P(VALIDATED)"),
                        ("all", "All three on the same path")):
        out.append(f"## {title}\n")
        out.append("Each cell: rate (count of 4,000). UNREACHABLE: the mechanism cannot produce that Δ. Mechanism C "
                   "at Δ < 0 shows B.\n")
        rows = []
        for mech in MECHS:
            for p in P_I:
                for scheme in m6.SCHEMES:
                    rows.append([f"I {scheme}", mech, p, "—"] + [_cell(idx[("I", scheme, 0.0, mech, p, float(d))][item])
                                                                for d in DELTAS])
            for rho in RHOS:
                rows.append(["II weekly", mech, P_II, rho] + [_cell(idx[("II", "weekly", rho, mech, P_II, float(d))][item])
                                                              for d in DELTAS])
        out.append(T(["Scenario", "Mech", "p", "ρ"] + head, rows))
        out.append("")
    out.append("## Bounds (integer counts; \"meets / does not meet the M007 preset bound\")\n")
    rows = []
    for q in pts:
        if not q.get("boundKind"):
            continue
        b = q.get("bound")
        rows.append([q["scenario"], q["scheme"], q["rho"], q["mech"], q["label"], q["p"], q["delta"], q["boundKind"],
                     f"{q['test']['count']}/{q['test']['of']} ({q['test']['rate']:.4f} ± {q['test']['se']:.4f})"
                     if q["test"] else "—",
                     ("meets" if b["meets"] else "DOES NOT MEET") if b else "not evaluable (UNREACHABLE)"])
    out.append(T(["Scenario", "Scheme", "ρ", "Mech", "Label", "p", "Δ", "Bound", "Rejections", "Result"], rows))
    out.append("")
    out.append("## Pairwise joint rates at Δ = +8\n")
    rows = []
    for q in pts:
        if q["delta"] == 8.0 and q["reachable"]:
            rows.append([q["scenario"], q["scheme"], q["rho"], q["mech"], q["p"], _cell(q["testBar"]),
                         _cell(q["testEight"]), _cell(q["barEight"]), _cell(q["all"])])
    out.append(T(["Scenario", "Scheme", "ρ", "Mech", "p", "test ∧ bar", "test ∧ eight", "bar ∧ eight", "all three"],
                 rows))
    out.append("")
    out.append("## Effect bar against the normal approximation; SD of the 250-day mean\n")
    out.append("Normal fit: Φ((Δ − 8)/SD) with the simulated SD of that point. The A021 reference SD of about 2.6–2.7 "
               "applies to Scenario I only.\n")
    rows = []
    for q in pts:
        if q["reachable"]:
            rows.append([q["scenario"], q["scheme"], q["rho"], q["mech"], q["label"], q["p"], q["delta"],
                         _p(q["bar"]["rate"]), _p(q.get("normalBar")), _p(q["sdMean"], 2),
                         "2.6–2.7" if q["scenario"] == "I" else "n/a (runs)"])
    out.append(T(["Scenario", "Scheme", "ρ", "Mech", "Label", "p", "Δ", "P(mean >= 8)", "Φ((Δ−8)/SD)", "SD of mean",
                  "A021 reference SD"], rows))
    out.append("")
    out.append("## Draw rate, changed rate, injected effect, lag-1 correlation of d\n")
    rows = []
    for q in pts:
        if q["reachable"]:
            rows.append([q["scenario"], q["scheme"], q["rho"], q["mech"], q["p"], q["delta"], _p(q["drawRate"]),
                         _p(q["changedRate"]), f"{q['injected']:.3f} ± {q['injectedSe']:.3f}", _p(q["lag1"])])
    out.append(T(["Scenario", "Scheme", "ρ", "Mech", "p", "Δ", "Draw rate", "Changed rate", "Injected (± SE)",
                  "Lag-1 corr of d"], rows))
    return "\n".join(out) + "\n"


def _p(x, digits=3):
    return "—" if x is None else (x if isinstance(x, str) else f"{x:.{digits}f}")


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results-dir", default=str(m6.RESULTS_DIR))
    ap.add_argument("--out-md", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--self-test-only", action="store_true")
    a = ap.parse_args(argv)
    official = not a.self_test_only
    if official:
        probs = trace_problems()
        if probs:
            print("refused: " + "; ".join(probs))
            return 2
    commit = m6.head_commit()
    if Path(a.out_md).resolve() == Path(a.out_json).resolve():
        print("refused: --out-md and --out-json are the same file")
        return 2
    bad = [f for f in (a.out_md, a.out_json) if Path(f).exists()]
    if bad:
        print("refused: output exists (results are never overwritten, also in self-test mode): " + ", ".join(bad))
        return 2
    if official:
        if not all(commit and commit in Path(f).name for f in (a.out_md, a.out_json)):
            print(f"refused: official output names must contain the commit {commit}")
            return 2
    rep = {"mode": "self-test" if a.self_test_only else "official run", "commit": commit, "reps": R,
           "python": sys.version.split()[0], "numpy": np.__version__, "stages": [], "inputs": {}}

    def stop(k):
        if official:
            print(m6.render_stages(rep))
            print(f"stopped at stage {k}; nothing written")
        else:
            _write(rep, a.out_md, a.out_json, True)
            print(f"stopped at stage {k}; see {a.out_md}")
        return 1

    try:
        runs, shas = m6.load_runs(Path(a.results_dir), m6.RUNS, m6.D015)
        rep["inputs"] = shas
        checks = [(f"seal {r['runId']}", False, p) for r in runs.values() for p in m6.seal_problems(r)]
        if not checks:
            checks = [("files", True, f"{len(runs)} runs loaded, all COMPLETED, SHA-256 recorded"),
                      ("seal", True, f"no date after {m6.SEAL} anywhere in any run")]
    except (ValueError, KeyError, OSError) as err:
        checks = [("inputs", False, str(err))]
    if not m6._stage(rep, 1, "inputs and seal (M006)", checks):
        return stop(1)
    checks = []
    unres = m6.unresolved_problems(runs)
    checks.append(("unresolved trades", not unres, "; ".join(unres) or "none in any run or cell"))
    days = lib = None
    if not unres:
        try:
            days, d015 = m6.all_days(runs)
            pr = m6.reconcile(days, d015)
            checks.append(("v3 equals D015", not pr, "; ".join(pr) or "identity and base-cell net P&L equal"))
            lib = m6.build_library(days)
            lp = m6.library_problems(lib)
            checks.append(("library", not lp, "; ".join(lp) or "7/18/27/13 pairs with the published sums"))
            checks.append(("day pool", len(days[("E017", "v3")].dates) == m6.USABLE_DAYS,
                           f"{len(days[('E017', 'v3')].dates)} traced days"))
        except (ValueError, KeyError, IndexError, TypeError) as err:
            checks.append(("records", False, f"{type(err).__name__}: {err}"))
    if not m6._stage(rep, 2, "reconciliation and library (M006)", checks):
        return stop(2)
    try:
        hist = m6.historical(days)
    except (ValueError, KeyError, IndexError, TypeError) as err:
        hist = [("historical scoring", False, f"{type(err).__name__}: {err}")]
    if not m6._stage(rep, 3, "historical scoring (M006)", hist):
        return stop(3)
    rep["anchor"] = {}
    for src in m6.SOURCES_EXP:
        v, c = days[(src, "v3")], days[(src, "cand")]
        rep["anchor"][src] = dependence_anchor(c.pnl[:, 0] - v.pnl[:, 0])
    F = Frozen()
    pool = m6.Pool(days[("E017", "v3")])
    if not m6._stage(rep, 4, "self-checks (section 6.2-6.4)", self_checks(pool, lib, F)):
        return stop(4)
    if a.self_test_only:
        _write(rep, a.out_md, a.out_json, True)
        print(f"self-checks passed; see {a.out_md}")
        return 0
    rep["grid"] = run_grid(pool, lib, F, R, progress=lambda s: print(s, flush=True))
    _write(rep, a.out_md, a.out_json, True)
    print(f"done; see {a.out_md}")
    return 0


def _write(rep, out_md, out_json, create_only):
    Path(out_md).parent.mkdir(parents=True, exist_ok=True)
    mode = "x" if create_only else "w"
    text, data = render(rep), json.dumps(rep, default=m6._json_default, indent=1)
    with open(out_md, mode, encoding="utf-8", newline="\n") as f:
        f.write(text)
    with open(out_json, mode, encoding="utf-8", newline="\n") as f:
        f.write(data)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
