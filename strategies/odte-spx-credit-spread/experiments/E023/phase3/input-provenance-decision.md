# E023 — PRE-OUTCOME HUMAN ADJUDICATION

Recorded 2026-12-07, before any candidate backtest. Source: the user's message answering
[pre-backtest-hold.md](pre-backtest-hold.md) ("D1 选 a，D2 同意，继续").

Confirmed at the time of recording: none of the 12 candidate backtests has run (no `phase3-backtest` directory); no candidate
economic result exists or has been read; the scoring tools are frozen in [pre-backtest-gate.json](pre-backtest-gate.json)
(2026-12-07 15:44:50 -0500) and unchanged; 33 tests pass; 16/16 mutations killed. No evaluation threshold is changed.

## D1 — Input integrity: **PASS — APPROVED COMPOSITE VERIFICATION**

- The current content of the 146 valid raw files was verified.
- The two EXCLUDED files (2026-04-01, 2026-04-02) use their archived hashes.
- The composed result equals the frozen overall hash `90076494…efdbb2`.
- **The current content of the two excluded files was not re-verified.** Reading them is not authorized.
- This decision is not a general waiver of integrity checks.

## D2 — PCV2 historical reproduction: **PASS — AUTHORIZED SUBSET**

- 146 of 148 sessions, 7,008 decisions, zero differences. It satisfies G1 for the E023 research scope.
- It must not be described as a full 148-day reproduction.
- Level 2 and Level 3 results are accepted. Q9 stays **UNVERIFIED**. The finding that pricing at the 5-minute label instead
  of +10 s changes 37 to 43 selections is retained. **No cross-Track full parity is claimed.**

## Phase 1 attribution correction (accepted) — POST-HOC EXPLORATORY ANALYSIS

The 43 changed days, at v25's entry time and side:

| Description | Days |
|---|---|
| No feasible spread only | 8 |
| No feasible spread and Gamma Wall score lost | 16 |
| Gamma Wall score lost only | 19 |

The original "24 / 19" report is kept unchanged. These are overlapping descriptive reasons, not independent causal
attributions.

## Boundaries

No change to the frozen design, code, configurations or scoring; no parameter search; no EXCLUDED or sealed data; no Track B
change; no baseline adoption; no final closing commit; no push. v3 = OFFICIAL BASELINE; v25 = DEVELOPMENT BASELINE —
UNVALIDATED. v26 is the only primary candidate; v27 and v28 are secondary. **BACKUP NOT AVAILABLE.**
