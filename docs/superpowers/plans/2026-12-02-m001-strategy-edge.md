# M001 Strategy Edge Validation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `scripts/m001-strategy-edge.py` and its tests. On development dates only, the script compares v3
with simple benchmarks at direction (A), timing (B) and no-trade (C), plus a descriptive table (D), all on
price-path outcomes. Version 3 and the pricing model are not changed.

**Architecture:** One standalone script in the style of the D005/D014 scripts. It loads `d010-realized-volatility.py`
(and through it D012) with importlib and reuses:
- `_unit` (full horizon with the D015 window, plus D012 `measures`);
- `entry_em`, `period_of`, `valid_bar`, `_candle_time` and `_check`;
- `load_candles` and `_day_candles`.

New in the script:
- the development guard on both candle loaders;
- data-eligibility and side-tradability;
- the VWAP rule;
- the exact 60-minute observation;
- the nulls and the analyses.

Five tasks; Task 5 waits for the user's commit.

**Tech Stack:** Python 3.12 standard library (`unittest`, `random`, `fractions`, `statistics`).

**Spec:** `strategies/odte-spx-credit-spread/research/M001-strategy-edge-validation.md` (revision 2, approved for an
implementation plan 2026-12-02).

## Global Constraints

- **Never commit** until the user asks (CLAUDE.md). Task 5 waits for the user's commit of Tasks 1–4.
- **Run:** `C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261202-184054-98cce0f1.json`. Raw candles from
  `C:/Workspaces/sharedData/ODTE-SPX/rawdata`.
- **Development only.**
  - `dev_run(run)` returns a copy holding only trades and trace rows dated 2026-04-01..08-31. No outcome function
    ever receives the full run.
  - `DEV_LAST = "2026-08-31"`. For the whole `analyse` call, both `d10.load_candles` and `d10.d12.load_candles` are
    wrapped. A date after `DEV_LAST` raises `d10.ReadGuardError`, and every read is recorded.
- **CLI:** `python scripts/m001-strategy-edge.py --control C.json --raw-dir DIR [--preview]`. Exit codes: 0 all
  checks pass; 1 a check failed (checks printed, no tables); 2 usage or IO error.
- **Definitions** (from the spec):
  - **Data-eligible step:** a step from 10:00 to 15:00 whose `quality.{spx,vix,add,walls}.status` are all VALID and
    whose `candidates.call` and `candidates.put` both exist.
  - **Side tradable:** the side's candidate `price − slippage > 0`, with `strategy.settings.slippage`.
  - **VWAP side:** `facts.spxVsVwapPct` above 0 gives PUT, below 0 gives CALL. A value of 0 or a missing value gives
    no side, and the observation is excluded.
  - **Hypothetical unit at (row, side):** `d10._unit(date, "dev", time[:5], side, time, None, None, vix, short, spx,
    d12.entry_em(spx, vix, time), candles)`, with the row's `facts.spx` and `facts.vix`.
  - **M components:**
    - breach: `complete` is true and `breached` is true or false;
    - near-60: `near60` (D012) is not None.

    Their observable sets are checked to be the same for every rule compared at that step.
  - **Exact 60-minute observation:** the candle labelled T + 55 (minutes) must exist and pass `valid_bar`; there is
    no fall-back.
    - EM60 = spx × vix / 100 × √(60 / (252 × 390)).
    - d60 = (short − close for a call, close − short for a put) / EM60.
    - near = d60 ≤ 1.0.
  - **Nulls:** 2,000 draws, `random.Random(20261202)`. Tail share p = (1 + #{draws at least as good for the
    benchmark}) / 2001, as a `Fraction`.
  - **Results:** EDGE (p ≤ 0.10), NO EDGE (p > 0.5, printed as "this sample shows no edge"), INCONCLUSIVE, or
    INSUFFICIENT. The minimums:
    - A at least 30 entries;
    - B at least 30 days;
    - C at least 30 traded and 8 skipped days.
- **Expected values (checks):**
  - 84 data-eligible days and 5,092 data-eligible steps;
  - 69 v3 development entries, reproduced from OPEN rows;
  - 62 entries on the VWAP side and 7 against it, before exclusions.

**Acceptance details added at approval** (user, 2026-12-02):
1. **Per-entry reconciliation.** Each of the 69 development OPEN trace rows is matched one to one with a
   development trade on date, entry time, side, short strike and long strike. Counts and sides alone could hide a
   mismatched entry.
2. **A's classification tests use synthetic samples with known results.** Fixed events and a fixed draw set give an
   expected p. The tests cover ties and the 0.10 and 0.5 boundaries. A test with "v3 random" is not used, since one
   such sample is not guaranteed to be NO EDGE.
3. **D labels each row's actual sample.**
   - For example, random direction on A's sample with both sides tradable shows the count after that filter.
   - M per trade is computed only on trades where both components are observable.
   - The breach rate, the near-60 rate and the ITM-at-close rate each show their own denominator.

**Rulings during implementation:**
- **Report keys.** The preview counts are stored as `previewCounts`, separate from the `preview` mode flag. They
  shared one key, and removing the counts after a failed check also removed the flag.
- **Final review** (no critical or important issues). All minors were taken except one test:
  - D statuses count "traded, breach missing" and "traded, near-60 missing";
  - the preview counts B steps excluded because v3's side is untradable;
  - C is classified with the actual traded count;
  - the reference-rows test now also watches `observation60`, `d10._unit` and both parity functions, all of which
    must receive development dates only.
  - **Not taken: a C test for "near-60 not observable".** That status is unreachable at 10:30 while the horizon check
    passes, because the 60-minute reference candle lies inside the horizon. It is kept as a guard and documented
    in the code.

## Review Focus

- A trace row of a reference date in the run must never reach `_unit` (development copy first).
- The preview may read candle labels through the guarded loaders, but no outcome calculation runs.
- B: a day whose v3 entry is not in its locked set, or whose set has only v3's step, is excluded. The same days are
  used in every draw.
- C: a VWAP tie at 10:30 excludes the day; it never takes v3's side.
- A step whose non-required side is untradable still counts for B or C.

---

### Task 1: Data layer and the preview counts

**Interfaces:**
- `dev_run(run) -> dict`;
- `guarded_loaders(last=DEV_LAST)`, a context manager over both loaders;
- `data_eligible(row) -> bool`;
- `tradable(candidate, slippage) -> bool`;
- `vwap_side(row) -> "CALL" | "PUT" | None`;
- `v3_entries(run) -> list[dict]`, one per OPEN row in the development copy, with date, time, side and row;
- `candle_ok(candles, label_minute) -> bool`, which checks label validity only;
- `locked_b_steps(dev, raw_dir, entries, slippage) -> dict[date, list[time]]`;
- `c_inclusion(dev, raw_dir, slippage) -> dict`, giving per date the inclusion status and reason. Observability
  comes from candle validity only: every horizon candle, and the 60-minute reference candle.

- [ ] Tests:
  - the reference-dated rows are dropped by `dev_run`;
  - both loaders raise after 2026-08-31 inside the context and are restored after;
  - data-eligibility and tradability per side (the other side untradable still counts for B and C);
  - the VWAP tie and missing cases;
  - a B day excluded when v3's step is not locked, or when it is the only step;
  - C exclusion reasons.
- [ ] RED; implement; GREEN.

### Task 2: Outcomes

**Interfaces:**
- `unit_at(row, side, candles) -> dict`, the M components and secondaries;
- `observation60(row, side, candles) -> dict | None`, giving d60 and near;
- `m_value(units, observable)`;
- `p_share(value_v3, null_values, better="lower")`.

- [ ] Tests:
  - the exact 60-minute observation: a missing T + 55 candle gives None, with no fall-back to T + 50;
  - the EM60 arithmetic;
  - d60 sign per side;
  - near at the 1.0 boundary;
  - M double counting;
  - an observable set mismatch is detected;
  - p with ties.
- [ ] RED; implement; GREEN.

### Task 3: Analyses A, B, C and D

**Interfaces:**
- `analysis_a(...)`, giving A1's p, M_v3, the random M distribution summary, A2's discordant better / equal /
  worse counts, and A3;
- `analysis_b(...)`, giving B1's p on the near count, and B2 on the earliest locked step;
- `analysis_c(...)`, giving the skipped-minus-traded mean M with its permutation p, and the descriptive C2;
- `analysis_d(...)`, giving per benchmark the day statuses, the trades, the observable denominators and the rates;
- `classify(p, n, minimum) -> str`.

- [ ] Tests on synthetic units:
  - A where v3 is always on the safe side gives EDGE, and where v3 is random gives NO EDGE;
  - B keeps the same days in every draw;
  - C with group sizes below the minimums gives INSUFFICIENT, and the permutation keeps the sizes;
  - D separates "not traded" from "outcome missing".
- [ ] RED; implement; GREEN.

### Task 4: analyse, checks, render and the CLI

**Interfaces:** `analyse(run, raw_dir, path="", preview=False) -> dict`, `render(report) -> str` and
`main(argv) -> int`.

- [ ] Tests:
  - the preview computes no outcome: `d10._unit`, `d10.full_horizon`, `d10.measures`, `d10.d12.measures` and
    `observation60` are patched to raise, and the loaders stay usable;
  - a failed check hides the tables;
  - the expected values;
  - the read guard;
  - the CLI exit codes 0, 1 and 2, and `--help` gives 0.
- [ ] RED; implement; GREEN; `python -m unittest discover -s scripts -p "test_*.py"` gives all OK.
- [ ] Real data, preview only, then review the counts (entry conditions and candle validity only):
  `python scripts/m001-strategy-edge.py --control <baseline> --raw-dir <rawdata> --preview`.

### Task 5 (after the user's commit): the official run

- [ ] Run once on the baseline. Save the unedited output as `strategies/odte-spx-credit-spread/research/M001/result-<commit>.md`
  with a header.
- [ ] Write the analysis: findings, evidence, limitations and rejected hypotheses. Add a lessons entry and the index
  rows. Reassess the priorities of M002 and M003. No threshold or rule is changed after the result.
