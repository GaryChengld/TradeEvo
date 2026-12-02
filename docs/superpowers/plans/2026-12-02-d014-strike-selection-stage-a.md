# D014 Strike Selection Stage A Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `scripts/d014-strike-selection.py` and its tests. With version 3's entries held fixed, the script:
- prices S (the version 3 strike) and W (the wall-conditioned one-step shift);
- prints an outcome-free binding preview;
- computes M for S, W and a mechanical null;
- applies the frozen development criteria and the gated reference check.

**Architecture:** One standalone script in the style of the D005 script. It loads `d010-realized-volatility.py`
(and through it D012) with importlib, and reuses:
- `_unit(date, period, slot, side, time, p1, p2, vix, short, spx, em_pts, candles)`: full horizon (the D015 window)
  plus `measures`;
- `load_candles` with the read guard, `_day_candles`, `period_of`, `parity_problems`;
- `d12.parity_problems` and `d12._check`.

The script adds a port of the engine's Black-Scholes spread pricer. That port exists today in the scratchpad
(`wall_binding.py`, parity 3e-12 on 19,878 candidates) and is rewritten here with tests.

Five tasks; Task 5 waits for the user's commit.

**Tech Stack:** Python 3.12 standard library (`unittest`, `random`, `statistics`, `math`).

**Spec:** `strategies/odte-spx-credit-spread/diagnostics/D014-strike-selection.md` (revision 1, stage A approved
2026-12-02). Binding sections: "Candidate rule W", "Stage A", "How it is computed".

## Global Constraints

- **Never commit** until the user asks (CLAUDE.md). Task 5 waits for the user's commit of Tasks 1–4.
- **Control run:** the v3 diagnostic baseline
  `C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261202-184054-98cce0f1.json`. Raw files are in
  `C:/Workspaces/sharedData/ODTE-SPX/rawdata`. No raw file after 2026-11-24 is read (`d010.LAST_DATA_DATE`).
- **CLI:** `python scripts/d014-strike-selection.py --control C.json --raw-dir DIR [--preview]`. Exit codes: 0 all
  checks pass; 1 a check failed (checks printed, no tables); 2 usage or IO error.
- **No outcomes before the official run.** Unit tests use synthetic fixtures only. Real-data runs during
  implementation use `--preview` only; it never computes a breach, distance, near-60, close or M.
- **Groups (version 3's wall comparison, as `Evaluator`):** call `beyond` = S ≥ callWall, put `beyond` = S ≤ putWall
  (a tie is beyond); otherwise `inside`. The wall is `entryFacts.callWall` or `entryFacts.putWall`; a missing wall
  means no group and S is kept (not expected on this sample: a check).
  - Far side of spot: call wall < `spxAtEntry`, put wall > `spxAtEntry`. It is counted, not a group.
- **W:** inside → 5 points farther from spot (call S + 5, put S − 5); beyond → 5 points closer (call S − 5, put
  S + 5). The long leg is always the short ± 10.
- **Pricer port.** The port follows the engine's `ZeroDteOptionPricer`, `ZeroDteTime`, `BlackScholes` and
  `BlackScholesSpreadPricer` exactly. Every constant comes from the run's `manifest.assumptions.pricing`: `time`
  (`open`, `expiration`, `tradingDaysPerYear`, `sessionMinutes`) and `params` (`ivMultiplier`, `vixRef`,
  `multiplierMin`, `multiplierMax`, `timeSlope`, `putSkew`, `callSkew`, `skew`, `rate`, `dividend`). Nothing is
  hard-coded.
  - minutesLeft = (expiration − max(t, open)) in minutes, seconds as fractions, and 0 at or after expiration.
  - years = minutesLeft / (tradingDaysPerYear × sessionMinutes).
  - σ = VIX/100 × m × pct × tt × zs, where:
    - m = ivMultiplier when vixRef = 0, else clip(ivMultiplier × VIX / vixRef, multiplierMin, multiplierMax);
    - pct = 1 + skew × |K/S − 1| × 100;
    - tt = 1 + timeSlope × minutesLeft / sessionMinutes;
    - zs = 1 when years ≤ 0; otherwise, with z = ln(K/S) / (VIX/100 × √years), zs = 1 − putSkew × z for z < 0,
      else 1 + callSkew × z.
  - **Price** (`BlackScholes.price`):
    - forward spot F = S·e^(−q·years) and discounted strike D = K·e^(−r·years);
    - lower bound = intrinsic(F, D); upper bound = F for a call, D for a put;
    - years ≤ 0 → intrinsic; σ = 0 → the lower bound;
    - otherwise d1 = (ln(S/K) + (r − q + σ²/2)·years) / (σ√years), d2 = d1 − σ√years;
    - call = F·N(d1) − D·N(d2), put = D·N(−d2) − F·N(−d1);
    - the result is clamped to [lower bound, upper bound].
  - **Delta** = e^(−q·years) × N(d1) for a call and e^(−q·years) × (N(d1) − 1) for a put. At years ≤ 0 or σ = 0 it
    is the step of the forward intrinsic value, as in `BlackScholes.delta`; that line is read before porting.
  - **Spread** = short − long, clamped to [0, |long − short|].
  - **Synthetic test with non-default values** (the current baseline masks these terms): rate 0.05, dividend
    0.02, vixRef 0, skew 0.1, callSkew 0.1, sessionMinutes 300, tradingDaysPerYear 250, open 09:00, expiration
    15:00. The expected values come from an independent hand computation in the test (math only, not the port).
- **M:** breaches over the breach set (trades with `complete` true under S) + near-60 events over the near-60 set
  (trades with a `near60` value under S). Both sets are strike-independent; a check verifies this by comparing the
  sets of S, W and both shifts. A trade can contribute 2.
- **Null:** within each (period, side), the multiset of +5/−5 labels is shuffled over the trades. 2,000 draws use
  `random.Random(20261202)`, in a fixed order: periods dev then ref, sides CALL then PUT, trades in run order.
  - **Tail share:** p = (1 + #{draws with M_null ≤ M(W)}) / 2001.
  - The null credit totals (median, 10th and 90th percentiles) are entry-only and appear in the preview.
- **Criteria** (development; the first matching row decides). Step 1 is INSUFFICIENT when a combined group has fewer
  than 12 trades or M(S) < 10. Step 2 is NOT SUPPORTED when p > 0.5. Step 3 is SUPPORTED when B1–B4 all hold:
  - B1: p ≤ 0.10;
  - B2: M(W) ≤ M(S), and W's total credit ≥ 0.95 × S's;
  - B3: M(W) ≤ M(S) for CALL and for PUT;
  - B4: W's ITM-at-close count ≤ S's.

  Otherwise (step 4) INCONCLUSIVE.
- **Reference gate:** development SUPPORTED **and** both combined reference groups ≥ 6. Only then are any reference
  outcomes computed: S's reference parity, M, the null and p. Otherwise the reference section prints "not run" and
  the reason.
  - The check: M_ref(W) ≤ M_ref(S) and p_ref ≤ 0.5 gives PASS; anything else is FAIL.
  - The outcome is "ADVANCE W to the E014 design" only on PASS, else "NOTHING ADVANCES (…)".
- **Expected entry-time values** (a check fails if any differs; counts as dev CALL / dev PUT / ref CALL / ref PUT):
  - inside 14/19/6/1, beyond 20/16/9/26;
  - far side 5/4/5/10, ties 3/1/0/1;
  - 111 trades, 0 without a wall;
  - every W credit − slippage > 0;
  - credit ratio W/S per period and side 1.07 / 0.99 / 1.08 / 1.18 (rounded to 2 decimals);
  - wall crossings (W on the other side of the wall from S) dev 5, ref 1.
- **Parity checks:**
  - **Pricer and delta** on every trace candidate (≤ 1e-9).
  - **S per trade:** each of the 111 trades is matched to its entry step by date, entry time and side: the trace
    row at that date and time has decision OPEN and `candidate.direction` on that side. Exactly one row must match.
    Then:
    - the trade's `shortStrike` and `longStrike` equal the candidate's;
    - the trade's `entryPrice` (before slippage) equals the candidate's `price` and the port's spread (≤ 1e-9);
    - `entryFill` = `entryPrice` − slippage;
    - `shortDelta` equals the candidate's and the port's (≤ 1e-9).

    Only these entry fields are read, with `spxAtEntry`, `vixAtEntry`, `entryFacts` and `entryEmPts`; no exit,
    P&L or outcome field.
  - **Horizon and measures of S** on a development-only copy of the run (`d005.development_run`). The reference copy
    is used only past the reference gate.

**Rulings during implementation:**
- **Side match.** The OPEN trace rows give the side in `row.side` (CALL or PUT); `candidate.direction` is
  BEAR_CALL or BULL_PUT. S parity therefore matches trades on (date, entry time, `row.side`). The first fixture
  assumed the direction field and passed; it was corrected to the real format, failed, and then the code was
  fixed.
- **After the final review** (no critical issues; all findings taken except where noted):
  - **Reference parity failure.** A failure of S's reference parity is now a failed check, not a research outcome:
    exit 1, the problems are listed, and no tables are printed.
  - **D012 loader.** `d12.load_candles` is wrapped with the read guard and `READ_DATES` for the whole of `analyse`.
  - **S parity additions.** S parity also checks `entryPrice` at the trade's `spxAtEntry`/`vixAtEntry`, the basis of
    `creditS`. A missing `facts.spx`/`vix` at the entry step is reported, not skipped.
  - **New tests.** The multiplier clip (VIX 14) and σ = 0 (ivMultiplier 0). Both passed on their first run, so they
    pin behaviour that was already correct.
  - **Labels.**
    - The trade count and the number of draws come from the data.
    - The threshold return is "development only".
    - The null credit table states that its percentiles are nearest-rank.
    - The unused `statistics` import is removed.
  - **Not changed:** fractions of a second in time texts are dropped (`d12._seconds`), as in D015. This is now
    documented; version 3 times are whole steps.
- **Before commit** (user review):
  - **Descriptives.** The report adds, for S and W, values that are not criteria:
    - initial distance (points, entry EM);
    - minimum distance on complete paths (points, EM);
    - short |delta|;
    - near-strike bars on complete paths;
    - the close's observable and excluded counts;
    - the trades and the breach and near-60 set sizes per side.
  - **Pricer parity count.** A row with candidates but no valid spx or vix is a failure, not a skip. The number of
    candidates actually checked is part of the expected values (19,878).

## Review Focus

- A trade whose 60-minute value exists under S but whose breach set differs under W: impossible by construction,
  and the check must catch it if the ports ever change.
- A W strike on the grid but beyond the spot (closer moves on a very near S): the pricer handles ITM. Count it in the
  preview as "W in the money at entry" (expected 0).
- The null for a (period, side) cell with all trades in one group: every draw equals W. It is reported, not an
  error.
- The reference gate not met: no reference outcome function is called (a test patches them to raise).
- Ties M_null = M(W) count in p (a test with a fixed small null).

---

### Task 1: Pricer port and parity

**Files:** create `scripts/d014-strike-selection.py` and `scripts/test_d014_strike_selection.py`.

**Interfaces:** produces:
- `pricing_of(run) -> (time, params)`, the two dicts from the manifest;
- `minutes_left(time, time_text) -> float`;
- `option(time, params, spx, k, vix, time_text, call) -> (price, delta)`;
- `spread(time, params, spx, vix, time_text, call, short, width) -> float`;
- `pricer_parity_problems(run) -> list[str]`;
- `s_parity_problems(run, time, params, slippage) -> list[str]`.

- [ ] Tests:
  - values at known points with the shipped parameters: one call and one put at 12:00, SPX 6000, VIX 20, from an
    independent hand computation in the test;
  - the non-default case from Global Constraints, which exercises rate, dividend, vixRef = 0, skew, callSkew,
    sessionMinutes, tradingDaysPerYear, open and expiration. It covers price and delta, including the delta
    factor e^(−q·years);
  - the put-skew branch, years ≤ 0 (intrinsic), and the spread clip to [0, width];
  - pricer parity: a synthetic trace row priced by the port gives 0 problems, and a perturbed price gives 1;
  - S parity: a matching trade gives 0 problems, and there is 1 problem for each of:
    - a wrong long strike;
    - a wrong entryPrice;
    - entryFill not equal to entryPrice − slippage;
    - two matching OPEN rows;
    - none.
- [ ] RED; implement; GREEN.

### Task 2: Groups, W and the binding preview

**Interfaces:** produces:
- `group(trade) -> "inside" | "beyond" | None`;
- `far_side(trade) -> bool`;
- `w_strike(trade) -> float`;
- `entry_rows(run, params) -> list[dict]` with the keys date, period, side, time, spx, vix, S, W, group, far,
  tie, creditS, creditW, deltaS, deltaW, crosses, tradable;
- `binding(rows, slippage) -> dict`;
- `null_assignments(rows, draws, seed) -> list[list[int]]` (+5 / −5 per row);
- `null_credit(rows, assignments, params) -> dict`.

- [ ] Tests:
  - group at equality (a tie is beyond, both sides);
  - far side;
  - W direction per group and side;
  - the binding counts on a fixture;
  - a null with a fixed seed is reproducible and keeps the per-cell counts of +5 and −5;
  - a cell with one group gives identical draws.
- [ ] RED; implement; GREEN.

### Task 3: Outcomes, M, the null, criteria and the reference gate

**Interfaces:** produces:
- `trade_units(rows, run, raw_dir, period) -> dict[(row index, shift), unit]`, for the shifts 0, +5 and −5, built
  with `d10._unit` (the horizon from `spxAtEntry` and `entryEmPts`, measures from `entryFacts.spx` and `.vix`, as
  `d005.v3_units`);
- `sets(units) -> (breach_set, near_set)`, with a check that they agree across the shifts;
- `m_value(units, choice, breach_set, near_set) -> int`;
- `p_share(m_w, null_ms) -> Fraction`;
- `classify(dev) -> (result, reason)`;
- `reference_check(ref) -> (result, reason)`.

- [ ] Tests:
  - a double count (a trade breached and near-60 gives 2);
  - a trade outside the breach set contributes 0 under every strike;
  - a set mismatch makes the check fail;
  - p with ties: null [20, 20, 21, 21, 21], M(W) = 20 gives 3/6;
  - every row of the criteria table (INSUFFICIENT, NOT SUPPORTED, SUPPORTED, INCONCLUSIVE), using injected units;
  - B3 failing on one side gives INCONCLUSIVE;
  - the reference gate, tested at the raw-candle read layer. In both closed branches, the D010 candle loader
    (`d10.load_candles`), the D012 candle loader (`d10.d12.load_candles`) and both parity functions
    (`d10.parity_problems`, `d10.d12.parity_problems`) are wrapped to record every date they are called with. The
    test asserts that no reference date (on or after 2026-09-01) appears and that no reference parity call happens:
    - `test_gate_closed_not_supported`: development not SUPPORTED;
    - `test_gate_closed_reference_group_of_five`: development SUPPORTED, but a combined reference group of 5
      trades → "not run: threshold";
    - `test_gate_open_runs_reference`: development SUPPORTED and the threshold met → reference dates are read,
      reference parity runs, and the result is PASS or FAIL by the rule.
- [ ] RED; implement; GREEN.

### Task 4: analyse, checks, render and the CLI

**Interfaces:** produces `analyse(run, raw_dir, path="", preview=False) -> dict`, `render(report) -> str` and
`main(argv) -> int`.

- [ ] Tests:
  - preview reads no outcome (`d10._unit`, `d10.measures`, `d10.full_horizon`, `d10.load_candles` and the parity
    functions are patched to raise) and prints the binding tables only;
  - a failed check hides the tables (exit 1);
  - the expected-value check fails on a fixture with other counts;
  - the read guard;
  - the CLI exit codes 0, 1 and 2, and `--help` gives 0;
  - the sections in order: Inputs, Checks, Binding preview, Development (S, W, null, criteria), Reference,
    Outcome.
- [ ] RED; implement; GREEN. Then `python -m unittest discover -s scripts -p "test_*.py"` → all OK.
- [ ] Real data, preview only:
  `python scripts/d014-strike-selection.py --control <baseline> --raw-dir <rawdata> --preview` → exit 0, every check
  PASS, and the binding values equal the design's. Any difference is investigated, not overridden.

### Task 5 (after the user's commit): official run

- [ ] Run the full script once on the baseline. Save the unedited output as
  `strategies/odte-spx-credit-spread/diagnostics/D014/result-<commit>.md`, with a short header.
- [ ] Write analysis A014 for the user's decision, and add the index rows. No criterion, cut or rule is changed
  after seeing the result.
