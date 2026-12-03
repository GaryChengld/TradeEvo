# M005 / E017 Trend Continuation Replacement Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:**
- Add the engine fact `spxMom20mEm`.
- Build E017 (version 17): v3 with its two exhaustion rules replaced by persistent-momentum continuation rules, with
  the same sides and 2 points.
- Build the script that checks the 8 development runs and scores E017 against v3. Before any P&L is read, it checks
  v3's step parity, all four momentum facts and the entry identity.

**Architecture:**
- **Engine:** one fact in `DiagnosticFacts.momentum`, with the same three exact labels from T.
- **Config:** `experiments/E017/`.
- **Script:** `scripts/e017-trend-continuation.py`, which reuses the E016 script's loader, alignment, parity,
  identity, reconciliation, decomposition and verdict helpers. It changes only:
  - the facts (four);
  - the rule;
  - the state groups;
  - the expectation;
  - the earlier same-side / other-side description.
- **Execution:** inline (B), then one independent whole-change review. Task 5 waits for the user's commit.

**Tech Stack:** Java 25, Maven Wrapper, JUnit 5 / AssertJ; Python 3.12 standard library.

**Spec:** `strategies/odte-spx-credit-spread/research/M005-trend-continuation.md` (approved for an implementation
plan 2026-12-03, with its "First review" changes).

## Global Constraints

- **Never commit** until the user asks. Build with `JAVA_HOME` = `C:\Program Files\Java\jdk-25.0.4.1`, `./mvnw`.
- **Development only.**
  - The D015 baseline (full period) is used only through its records dated 2026-04-01..08-31.
  - Candles are read through the exact-label loader and its guard.
  - The 8 new runs cover exactly 2026-04-01..08-31, in `dataDates`, trades and trace as well.
  - The reference and validation periods stay sealed.
- **`spxMom20mEm`** = (close of the bar labelled T − 5 − close of the bar labelled T − 25) / emDay, computed directly
  from the two outer endpoints in Java and in Python.
  - It is present only when all three exact labels (T − 5, T − 15, T − 25) are valid and emDay is finite and > 0.
  - Otherwise none of the four momentum fields is present.
  - There is no fallback.
- **E017 config:**
  - v3 with `call-up-exhaustion` and `put-down-exhaustion` replaced in place;
  - `put-up-continuation` = `All`(`spxMomPrev10mEm` > 0, `spxMom10mEm` > 0, `spxMom20mEm` ≥ 0.23), SCORE_PUT, 2 points;
  - `call-down-continuation` = `All`(`spxMomPrev10mEm` < 0, `spxMom10mEm` < 0, `spxMom20mEm` ≤ −0.23), SCORE_CALL, 2 points;
  - `version` 17;
  - the cells (0.6, 0.6), (0.6, 1.0) and (1.0, 0.6), with `trace` false.
- **The same threshold expression on both sides.** Python compares the decimal of the fact with `Decimal("0.23")`,
  using strict inequalities for the windows and inclusive ones for the 20-minute move.
- **v3 step parity against D015, which predates E016.**
  - The allowed fact-field differences are exactly `spxMom10mEm`, `spxMomPrev10mEm`, `spxMomChange10mEm` and
    `spxMom20mEm`.
  - The decision, reason, side, candidate, candidates, scores and every rule result must be equal.
  - Every other fact must be equal as well (this is stricter than E016, which did not compare facts).
- **Fact parity:** in both (1, 1) traces, at every development step, each of the four fields equals the candle
  preview, in presence and in value (tolerance 1e-9).
- **State groups, over the window steps where P20 scores**, with d being the trend direction:
  - E016's four states (d·r0 ≥ 0.16): not decelerating, deceleration, stall, reversal;
  - **plus "previous window with the trend but below 0.16"** (0 < d·r0 < 0.16).
  - The scoring counts of the groups must sum to P20's total activations; this is checked separately from
    the activation counts above, to catch a group that misses activations.
- **Expectation, from the design counts:**
  - activations: CALL / PUT window steps 133 / 130; at the 10:00 step 5 / 9; agreeing with the VWAP side 239
    of 263;
  - 69 v3 and 79 E017 trades;
  - 27 changed days: 16 earlier (9 same side, 7 other side), 10 added, 1 later on the other side (05-18), 0
    removed. Corrected 2026-12-03: the original design count put all 8 side-switch days under "earlier, other side", including 05-18, which is later (+115 minutes) on the other side; corrected with the user's approval, 2026-12-03;
  - removal-only: 4 changed days (3 removed, 1 later on the same side);
  - 27 days differ from the removal-only replay;
  - 0 tie breaks;
  - 91 of 95 days with the facts at the 10:00 step;
  - entry time shifts −245, −200, −185, −155, −125, −40, −35, −30, −25, −15, −15, −15, −5, −5, −5, −5 and +115.

  The preview recomputes these counts. If the preview differs from the design counts, the work stops and is
  reported before anything is run.
- **Reporting:**
  - earlier entries are described as **earlier, same side** and **earlier, other side**;
  - side switches are marked in the daily detail;
  - the classes and criteria for the verdict are unchanged (E016's 8 criteria, band 56–82, priority table).

## Review Focus

- `spxMom20mEm` is computed from the outer endpoints, not as r0 + r1. Fact parity must hold for it on its own.
- A missing middle endpoint (T − 15) removes all four fields, even though `spxMom20mEm` would not need it.
- **v3 step parity now also compares facts:** every fact other than the four momentum fields must be equal.
- The state groups cover every P20 activation, and the sum check holds.
- No P&L is read before the identity checks pass.

---

### Task 1: Engine fact

- [ ] **Tests** (extend `MomentumFactsTest`):
  - `spxMom20mEm` equals (close 09:55 − close 09:35) / emDay at 10:00;
  - it is absent together with the other three facts when 09:45 is missing, even though the outer endpoints exist;
  - an invalid endpoint or an invalid emDay removes all four.
- [ ] RED; implement in `DiagnosticFacts.momentum` and add the name to `NAMES`; GREEN; run the full Maven build.

### Task 2: E017 configs and config test

- [ ] **Configs:** `experiments/E017/odte-spx-credit-spread-v17.json` and three cells, plus a README.
- [ ] **`E017ConfigTest`:**
  - E017 is v3 with exactly the two rules replaced (same sides, 2 points);
  - `spxMom20mEm` ±0.23 scores;
  - ±0.229 does not;
  - a zero window (r0 = 0 or r1 = 0) does not;
  - missing facts give UNKNOWN;
  - the cells differ from the base only in `trace` and `priceScenario`.
- [ ] RED; add the configs; GREEN.

### Task 3: Preview

**Interfaces:**
- `momentum4(index, t, em)`, which returns (r1, r0, change, m20) or None;
- `continuation(side, facts)`;
- `state_group(facts, d)`;
- the replays v3 / remove / e017, reusing E016's `replay_day` structure with the new rule.

- [ ] **Tests:**
  - m20 is computed from the outer endpoints;
  - a missing middle endpoint gives None;
  - the rule boundaries (strict windows, inclusive 0.23);
  - the state groups, including 0.08 + 0.16;
  - the sum check;
  - the classes, with earlier split by side;
  - the replay in v3 mode reproduces the trades.
- [ ] RED; implement; GREEN.
- [ ] **Real data:** `--preview`. It prints counts only, which are checked against the expectation above.

### Task 4: Full mode

- [ ] **Stages, each only if the previous one passed:**
  1. runs;
  2. trace alignment and v3 step parity (with all facts compared except the four momentum fields);
  3. four-field fact parity for both (1, 1) traces;
  4. the preview against the identities file and the expectation, plus the state-group sum check;
  5. entry identities and the E017 rule results against the facts;
  6. the two P&L reconciliations;
  7. scoring (E016's decomposition, added trades, criteria and verdict table), with the earlier same-side /
     other-side split in the description.
- [ ] **Tests:**
  - a step-parity failure on a non-momentum fact;
  - a fact-parity failure on `spxMom20mEm` alone;
  - a state-group sum mismatch;
  - no P&L read before the identity checks pass;
  - the verdict rows;
  - the exit codes.
- [ ] RED; implement; GREEN; run the full Python suite.
- [ ] Independent review of Tasks 1–4, then report the preview counts to the user.

### Task 5 (after the user's commit): runs, result and analysis

- [ ] **Runs:** build from the clean commit, then make the 8 development runs. The CLI output goes to log files.
- [ ] **Score once:** run the script once and save the unedited output as `experiments/E017/result-<commit>.md`.
- [ ] **Write-up:** write A019, the lessons and the index entries. The human decision stays PENDING.
