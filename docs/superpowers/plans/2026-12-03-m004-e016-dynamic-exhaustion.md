# M004 / E016 Dynamic Exhaustion Replacement Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add three momentum facts to the engine, build E016 (version 16: v3 with its two exhaustion rules replaced
by momentum-exhaustion rules, same sides, 2 points, fixed 0.16), and build the script that checks the 8 development
runs and scores E016 against v3. The script checks v3 step parity, the three facts, and entry identity before it
reads any P&L.

**Architecture:**
- **Engine:** `DiagnosticFacts` gains `spxMom10mEm`, `spxMomPrev10mEm` and `spxMomChange10mEm`, looked up from T
  with exact labels. No decision logic changes.
- **Config:** `experiments/E016/`.
- **Script:** `scripts/e016-dynamic-exhaustion.py`, which reuses the E015 script's helpers. It has a preview mode
  and a full mode, with stages gated as in E015.
- **Execution:** inline (B), then one independent whole-change review. Task 5 waits for the user's commit.

**Tech Stack:** Java 25 and the Maven Wrapper, with JUnit 5 / AssertJ; Python 3.12 standard library.

**Spec:** `strategies/odte-spx-credit-spread/research/M004-dynamic-exhaustion.md` (revision 1, approved for an
implementation plan 2026-12-03, with the three points below).

## Global Constraints

- **Never commit** until the user asks. Build with `JAVA_HOME` set to `C:\Program Files\Java\jdk-25.0.4.1` and
  `./mvnw`.
- **Development dates only.**
  - The D015 baseline `20261202-184054-98cce0f1` (full period) is used only through its records dated
    2026-04-01..2026-08-31.
  - Candles are read through the M001 guard.
  - The 8 new runs must cover exactly 2026-04-01..2026-08-31 (`dataDates`, trades and trace too).
  - The reference period and the data after 2026-11-24 stay sealed.
- **Facts at T:**
  - b5, b15 and b25 are the bars labelled exactly T − 5, T − 15 and T − 25, each valid.
  - r1 = (b5.close − b15.close) / emDay, r0 = (b15.close − b25.close) / emDay, change = r1 − r0.
  - emDay must be finite and > 0.
  - **If any of these conditions fails, none of the three facts is present.** There is no fallback, even when the
    engine still marks an older SPX price as VALID.
- **E016 config:**
  - v3 with `call-up-exhaustion` and `put-down-exhaustion` removed (rules and points);
  - added `call-up-momentum-exhaustion`: `All`(`spxMomPrev10mEm` ≥ 0.16, `spxMomChange10mEm` ≤ −0.16), SCORE_CALL,
    2 points;
  - added `put-down-momentum-exhaustion`: `All`(`spxMomPrev10mEm` ≤ −0.16, `spxMomChange10mEm` ≥ 0.16), SCORE_PUT,
    2 points;
  - `version` 16;
  - the cells (0.6, 0.6), (0.6, 1.0) and (1.0, 0.6) have `trace` false.
- **Runs:** 8 in total (v3 and E016, each in 4 cells; the v3 cells are E004's configs), from one clean commit, each
  exactly once. The CLI output goes to log files and is not read.

### Point 1 (user, 2026-12-03): the mechanism comparison is about entry identity only

- **What the counts show:** 17 of E016's 18 changed days have a final entry identity different from the
  removal-only replay's. None of the 6 earlier or 6 added entries appears in the removal-only replay.
- **What may be said:** on those days, adding back the dynamic rules' points changed the decision.
- **What may not be said:** nothing about why, or about the outcomes, is inferred from this.
- **The formal report** keeps the comparison day by day: for each changed day, the v3, removal-only and E016 entry
  identities.

### Point 2 (user, 2026-12-03): all three facts are checked before any P&L

- **The candle preview computes r1, r0 and r1 − r0 at every development trace step** (window 10:00–15:00), with the
  same rule as the engine.
- **Before any P&L is read**, the script compares them with the Java trace of the E016 (1, 1) run, and of the v3
  (1, 1) run, which carries the facts too:
  - **presence must match exactly:** all three present, or all three absent;
  - **values** must match within 1e-9.

  The check reports the steps compared, the steps with the facts present, and every mismatch.
- **Java tests** verify that all three facts are absent when any exact endpoint is missing or invalid, or when emDay
  is invalid.

### Point 3 (user, 2026-12-03): the verdict table in priority order

The first matching row decides. Criterion n is written C*n*.

| Order | Condition | Verdict |
|---|---|---|
| 1 | Fewer than 5 changed days | INSUFFICIENT |
| 2 | Every changed day is resolved in both runs **and** C7 has more worse days than better | REJECTED |
| 3 | The base cell has no unresolved trade in either run **and** C1 fails | REJECTED |
| 4 | C1–C8 all pass | PENDING_VALIDATION |
| 5 | Otherwise | INCONCLUSIVE |

- **The base cell has an unresolved trade (either run):**
  - C1, C3, C4 and C5 are recorded as **not evaluable**: they neither pass nor fail;
  - C1 therefore cannot trigger REJECTED.
- **C2:** a cell where either run has an unresolved trade does not count towards the 3 cells needed.
- **C7:**
  - the changed days are defined by entry identity, and a day without a trade has P&L 0;
  - it passes only if every changed day is resolved and the better days outnumber the worse;
  - it can trigger REJECTED only through row 2.
- **C8:** both denominators must be positive, and a missing observation on a changed-day trade blocks it.
- **Expectancy** = net P&L of the resolved trades / their number.
- **Trade band:** 56–82 trades.
- **Added trades' share:** the added trades' contribution / the total difference E016 − v3. When the total difference
  is 0, it is shown as "not applicable".

## Review Focus

- **No fallback** when the exact T − 5 bar is missing but the engine's SPX is still VALID from an older bar.
- **v3 step parity** covers every development step's decision, reason, side, candidate, scores and existing rule
  results, not only the trades. The only allowed difference is the new fact fields.
- **No P&L before the identity checks.** The fact parity, step parity, preview and identity checks all pass before
  the two P&L reconciliations.
- **Unresolved trades.** In the base cell they make C1 not evaluable and never trigger REJECTED through C1.
- **Decomposition per class.** An added day has removal contribution 0, and a removed day has addition
  contribution 0.

---

### Task 1: Engine facts

**Files:** `tradeevo-app/.../odtespx/DiagnosticFacts.java`; tests in `DiagnosticFactsTest.java`.

- [ ] Write the tests first:
  - a day without a 09:30 bar but with 09:35, 09:45 and 09:55: at 10:00, the facts are present with exact values;
  - 09:45 missing: all three are absent;
  - 09:55 missing while the engine's `spx` is VALID from 09:50: all three are absent, with no fallback;
  - an invalid endpoint bar: all three are absent;
  - emDay ≤ 0 or NaN: all three are absent;
  - the threshold equalities: r0 = 0.16 and r1 − r0 = −0.16 make the E016 call rule TRUE, and 0.159 or −0.159 do
    not (this one is in the Task 2 config test).
- [ ] RED; implement; GREEN; the full Maven build passes.

### Task 2: E016 configs and the config test

- [ ] **Configs:** `experiments/E016/odte-spx-credit-spread-v16.json` and three cells, plus a README with the run
  order.
- [ ] **Test (`E016ConfigTest`):**
  - E016 is v3 with exactly the two rules replaced (same sides, 2 points, 0.16);
  - the threshold equalities;
  - missing facts give no match;
  - each cell differs from the base only in `trace` and `priceScenario`.
- [ ] RED; add the configs; GREEN.

### Task 3: Preview (candles and the D015 trace; entry identities only)

**Interfaces:**
- `momentum(index, t, em) -> (r1, r0, change) | None`;
- `adjusted_scores(row, facts, mode)`, where mode is `v3`, `remove` or `e016`;
- `replay_day(rows, mode)`;
- `preview(baseline, raw_dir) -> counts, identities (v3, remove, e016), step facts`.

- [ ] Tests:
  - the replay in v3 mode reproduces the trades;
  - removal-only and E016 scoring on synthetic steps;
  - classes and tie breaks;
  - the step facts are all present or all absent;
  - the guard refuses a candle read after 2026-08-31.
- [ ] RED; implement; GREEN.
- [ ] **Real data:** `--preview`. It prints counts only:
  - the state table (total and scoring steps);
  - the classes for both replays;
  - the per-day mechanism table;
  - 10:00 availability.

  Expected: 69 / 74 trades; 18 changed days (6 earlier, 6 added, 4 later on the same side, 1 later on the other
  side, 1 removed); removal-only 4 changed days; 0 tie breaks; 91 of 95 days available at 10:00.

### Task 4: Full mode

- [ ] **Stages:**
  1. Run checks: period, dates, commit, hashes, configs, one trade per date.
  2. v3 step parity against the D015 trace.
  3. Fact parity: the Java facts against the candle preview, for v3 (1, 1) and E016 (1, 1).
  4. The preview is regenerated and checked against the identities file and the expectation.
  5. Entry identities: the (1, 1) runs against the preview, each cell against its base, and the traced E016 rule
     results against the facts.
  6. The P&L reconciliations: the control trades against the baseline, and the unchanged days in every cell.
  7. Scoring: per-class decomposition in every cell; the added-trades table; C1–C8 with the unresolved rules; the
     verdict table in priority order.
- [ ] **Tests:**
  - each stage's failure stops before P&L (P&L keys that raise in stages 1–5);
  - step-parity and fact-parity mismatches, including a missing-versus-present difference;
  - each verdict row: INSUFFICIENT; REJECTED through C7 when all changed days are resolved; no REJECTED through C1
    when the base cell has an unresolved trade; PENDING_VALIDATION; INCONCLUSIVE;
  - C2 not counting a cell with an unresolved trade;
  - the added share shown as "not applicable" when the total difference is 0;
  - the exit codes.
- [ ] RED; implement; GREEN; the full Python suite passes.
- [ ] Independent review of Tasks 1–4, then report the preview counts to the user.

### Task 5 (after the user's commit): runs, result and analysis

- [ ] Build from the clean commit and make the 8 runs, with the CLI output going to log files.
- [ ] Run the script once and save the unedited output as `experiments/E016/result-<commit>.md`.
- [ ] Write the analysis (A018), the lessons and the index. The human decision stays PENDING.
