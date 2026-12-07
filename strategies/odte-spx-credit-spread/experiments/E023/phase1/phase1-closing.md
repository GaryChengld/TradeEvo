# E023 Phase 1 — Acceptance and closing verification

Date 2026-12-07. Phase 1 Review **accepted by the user**. [phase1-review.md](phase1-review.md) is unchanged; this record adds
to it. Machine record: [closing-verification.json](closing-verification.json).

## 1. Accepted

Historical regression 8/8 PASS — APPROVED NON-SEMANTIC EXCEPTION (`daysWithDataErrors` only; the original 8/8 FAIL record is
kept). Legacy entry parity v3 111/111, v25 105/105. 36 Java checks, 8 analysis tests (both rerun at closing: pass), 10
mutations killed. Coverage entries v26 94, v27 80, v28 80. Preliminary G2 PASS. E6 105 / 63 / 42, REACH ADEQUATE.
Four-scenario entry identity is **by construction**, not verified by independent historical replays (the formal backtest
checks it).

## 2. Registered findings

- Credit-first selection makes the credit of entered trades clearly closer to the practical target.
- In every reported matched sample the short leg has |delta| > 0.10.
- The short strike is nearer in all three VIX groups; the delta rise is not a low-VIX effect only.
- None of this shows an economic advantage, lower risk, real fill feasibility, or the safety of |delta| > 0.10.
- **LOW EVENT COUNT:** high VIX has 1 admitted entry, low VIX 8.
- No delta ceiling, minimum distance or credit-band change is added.

## 3. Reach description

Contract-only changes 62; entry time changes 27; direction changes 5; removed 11. Days with a timing, direction or admission
change: 43. The formal E6 definition and result are unchanged.

### POST-HOC EXPLORATORY ANALYSIS: the 24 / 19 split (not pre-registered, not causal attribution)

The split is complete (43 = 24 + 19, none unexplained) and reproducible from the frozen step facts. It is exclusive only
**by a priority rule** (no contract is named first). **The causes overlap:**

| At v25's entry time, v25's side | Days |
|---|---|
| No feasible spread (NF1) only; side score unchanged; decision `INVALID_PRICE` | 8 |
| No feasible spread **and** wall points lost; decision `BELOW_THRESHOLD` | 16 |
| Feasible spread, wall points lost only; decision `BELOW_THRESHOLD` | 19 |

So the wall points are lost on 35 of the 43 days and no contract exists on 24. With no contract there is no wall fact, so on
the 16 joint days either effect alone would have prevented that entry; they cannot be separated further. The review's wording
"wall points lost 19; NF1 24" must be read with this table. The split describes only v25's entry time, not what happened
later in the day.

## 4. Order, commands and timing

- The trace-switch correction of the freeze check (`run.py`, `coverage-definitions.md`) was written before the freeze
  (12:10:44); all candidate outputs were written after it (12:11:05 and later).
- The exact command lines are the first line of each `.log` beside the outputs.
- **Timing unit:** the 2–4 s of `CREDIT` evaluation is the total for **one version over all scheduled steps of all 146 days**
  (v26 8,906 steps 4.3 s; v27 3,650 steps 2.2 s; v28 1.8 s), not per step, side or day. Another session used the machine;
  these are not performance benchmarks.

## 5. Identities

Complete SHA-256 values: [storage-manifest.json](storage-manifest.json) (all outputs and records; re-verified unchanged at
closing), [harness-freeze.json](harness-freeze.json) (harness, tests, classes, configurations, JAR),
[output-manifest.json](output-manifest.json) (regression outputs), and the new
[entry-identity-manifest.json](entry-identity-manifest.json): the frozen per-trade entry identity, decision hash and four-cell
entry valuation of v26–v28 that the formal backtest must match.

## 6. Future question registered

M025 (BACKLOG): Gamma Wall Weight and Strike-dependent Eligibility under Credit-first Selection. No design, no weight change,
no round-100 alternative test.

Large outputs stay in `sharedData`. **BACKUP NOT AVAILABLE.** Not pushed.
