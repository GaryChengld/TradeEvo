# A020 — E017 validation on the reference period

The full tables are in [experiments/E017/validation-reference-8703472.md](../experiments/E017/validation-reference-8703472.md),
produced by `scripts/e017-validation.py` in score mode and unedited. The design is
[research/M005-E017-validation.md](../research/M005-E017-validation.md) (approved for implementation after two
reviews).

## 1. Metadata

- Analysis ID: A020
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 3 (official baseline); candidate E017 / v17 (PENDING_VALIDATION after A019)
- **Runs:** 8 runs over 2026-04-01..2026-11-24 from a clean clone at commit `8703472`. Its engine, build
  configuration and trading configs are identical to the freeze commit `5413f53`, which the script checked with
  `git diff`.

  | Cell (entry, mark) | v3 | v17 |
  |---|---|---|
  | (1, 1), traced | `20261203-065711-97f6a2e8` | `20261203-065749-c0dc6cde` |
  | (0.6, 0.6) | `20261203-065726-1372778f` | `20261203-065759-ffd9c7a2` |
  | (0.6, 1.0) | `20261203-065734-db1eafa5` | `20261203-065807-625ab44a` |
  | (1.0, 0.6) | `20261203-065741-054d6b01` | `20261203-065815-7f59458a` |

- **Discarded first batch:** an earlier batch built in a git worktree (`20261203-065404` to `065508`) was marked
  "engine not clean". The git-commit-id plugin misreports the dirty state in a worktree. The preview refused those
  runs at stage 1, and they are kept unused.
- **Approved preview:** `e017-validation-preview.json`, SHA-256
  `6aaef7bb707589ae96c19ac4dce0a413f9af4c31a18693a0881de0c64eea46de` (user, 2026-12-03).
- **Reconciliation inputs:**
  - D015 `20261202-184054-98cce0f1`;
  - the 8 scored development runs from `5413f53` (A019).
- Research task: M005 (validation of E017)
- **Data:** development 2026-04-01..08-31, and reference 2026-09-01..11-24, opened for this validation by the user's
  decision on A019. The data after 2026-11-24 stays sealed; the script's guard refuses later dates.
- Scored once, exit code 0.
- Analysis Date: 2026-12-03
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A019

## 2. Executive Summary

**E017 is NOT VALIDATED on the reference period.** Of the eight criteria fixed before the run, only trade frequency
passed. The verdict comes from row 2 of the priority table: all 13 changed days are resolved, and 7 are worse
against 6 better. Row 3 also applies (criterion 1 fails with no unresolved trade).

**Reference, base cell (1, 1):**

| Metric | v3 | v17 |
|---|---|---|
| Net P&L | 761.32 | 477.00 (−284.32) |
| Profit factor | 2.100 | 1.443 |
| Win rate | 0.810 | 0.735 |
| Average win / \|average loss\| | 0.494 | 0.521 |
| Expectancy | 18.13 | 9.73 |
| Maximum drawdown | 199.13 | 211.46 |
| Trades (per trading day) | 42 (0.824) | 49 (0.961) |

- v17 is below v3 in 3 of the 4 pricing cells.
- Near-strike at 60 minutes: 4/49 against 3/42.

**Where the development gain came from.** Descriptively, the development gain sat almost entirely on v3 entries
moved earlier by more than 60 minutes, which were v3's late entries. The reference period has few such entries
(1 v3 entry at or after 12:00 among the changed days). There, the shorter shifts and the added trades lost. This
is consistent with the development improvement coming mainly from earlier entry timing, not from trend
continuation. It is a description, not a test.

**v3 stays the official baseline.**

## 3. Checks (24, all PASS)

The checks ran in this order:
1. **The approval:** the approved preview's SHA-256 and every input fingerprint were unchanged: D015, the 8 new runs,
   the 8 development runs and 146 candle files.
2. **Stages 1–4 regenerated and equal to the approved preview:**
   - the runs: complete; the span, data dates and closed/missing dates as D015; one clean commit; engine, build and
     configs frozen;
   - the development runs from `5413f53`;
   - one trade per date;
   - development reproduction, layer 1 (entry identities);
   - v3 aligned and in step parity with D015 on all 10,220 steps;
   - v17 aligned up to 15:45, with any later steps matching its own position;
   - the four momentum facts on every step of both traces;
   - the replay reproduces D015's 111 trades;
   - the momentum-group sums;
   - the development expectation.
3. **Stage 5, without P&L:**
   - entry identities over the span: v3 111 and v17 128 trades;
   - every cell equals its own (1, 1) run;
   - the v17 rule results agree with the facts.
4. **Reconciliations, which read P&L, after stage 5:**
   - development reproduction, layer 2: every run's development trades, P&L included, equal the scored development
     runs;
   - the control reproduces D015's trades with P&L over the span;
   - on 106 unchanged days, entry fill, exit time, exit reason and net P&L are equal in all four cells.

## 4. Results by period (base cell unless stated)

### 4.1 The three periods

| Period | Arm | Trades (/day) | Net P&L | Profit factor | Win rate | Avg win / \|avg loss\| | Expectancy | Max drawdown |
|---|---|---|---|---|---|---|---|---|
| Development (95 days) | v3 | 69 (0.726) | −475.14 | 0.793 | 0.623 | 0.479 | −6.89 | 1058.46 |
| | v17 | 79 (0.832) | −159.68 | 0.931 | 0.646 | 0.511 | −2.02 | 540.07 |
| **Reference (51 days)** | **v3** | **42 (0.824)** | **761.32** | **2.100** | **0.810** | **0.494** | **18.13** | **199.13** |
| | **v17** | **49 (0.961)** | **477.00** | **1.443** | **0.735** | **0.521** | **9.73** | **211.46** |
| Combined (146 days) | v3 | 111 (0.760) | 286.18 | 1.096 | 0.694 | 0.484 | 2.58 | 1058.46 |
| | v17 | 128 (0.877) | 317.31 | 1.093 | 0.680 | 0.515 | 2.48 | 540.07 |

- **Development reproduces A019 exactly.**
- **Combined is descriptive.** It includes the development period that selected the rule. There v17 is +31.13 in
  net P&L, with a lower profit factor and expectancy.

**Net P&L by pricing cell (v3 / v17):**

| Cell (entry, mark) | Development | Reference | Combined |
|---|---|---|---|
| (1, 1) | −475.14 / −159.68 | **761.32 / 477.00** | 286.18 / 317.31 |
| (0.6, 0.6) | −600.12 / −355.16 | **162.99 / −40.14** | −437.13 / −395.30 |
| (0.6, 1.0) | −2785.36 / −2614.89 | **−826.50 / −1213.44** | −3611.86 / −3828.33 |
| (1.0, 0.6) | 820.46 / 1556.12 | **1381.38 / 1463.96** | 2201.83 / 3020.08 |

### 4.2 Reference: decomposition (base cell)

| Class | Days | Removal (v3's originals) | Addition (v17's entries) | Sum |
|---|---|---|---|---|
| earlier, same side | 3 | +34.11 | −161.67 | −127.56 |
| earlier, other side | 3 | −124.79 | +18.12 | −106.67 |
| added | 7 | 0 | −50.09 | −50.09 |
| **Total** | **13** | **−90.68** | **−193.64** | **−284.32** |

- **Removal hurts in the reference.** v3's 6 original entries on the changed days were net +90.68, so removing them
  costs 90.68, unlike in development (+442.47).
- **The replacement entries do not make up for it.**
- **The added trades** are 7: 4 take-profits and 3 stops, −50.09 in total.
- **The other cells:** the total difference is negative in (0.6, 0.6) at −203.13 and in (0.6, 1.0) at −386.94. It is
  positive only in (1.0, 0.6), at +82.58, where the added trades contribute +155.23.

**The changed days (base cell, v17 − v3):**

| Date | Class | Difference |
|---|---|---|
| 09-10 | earlier, same side | +3.91 |
| 09-28 | earlier, same side | −14.91 |
| 11-24 | earlier, same side | −116.56 |
| 10-01 | earlier, side switch | +16.67 |
| 10-27 | earlier, side switch | −109.66 |
| 11-23 | earlier, side switch | −13.68 |
| 09-14 | added | −81.23 |
| 09-18 | added | +50.71 |
| 09-30 | added | +43.22 |
| 10-02 | added | −57.31 |
| 10-30 | added | −83.33 |
| 11-04 | added | +36.19 |
| 11-09 | added | +41.66 |

### 4.3 Reference criteria (fixed before the run)

| # | Criterion | Result |
|---|---|---|
| 1 | Net P&L, base cell | no (477.00 vs 761.32) |
| 2 | Not below v3 in at least 3 of 4 cells | no (1 of 4) |
| 3 | Profit factor | no (1.443 vs 2.100) |
| 4 | Maximum drawdown | no (211.46 vs 199.13) |
| 5 | Expectancy | no (9.73 vs 18.13) |
| 6 | Trades within 80–120 % of v3's 42 | yes (49) |
| 7 | Changed days better than worse | no (6 better, 7 worse) |
| 8 | Near-strike at 60 min not higher | no (4/49 vs 3/42) |

**Minimums:** 42 v3 trades (at least 20 needed) and 13 changed days (at least 5). **Verdict: NOT VALIDATED.**

## 5. Timing or continuation? (descriptive only; base cell; v17 − v3)

**By entry-time shift (P&L difference):**

| Shift | Development | Reference | Combined |
|---|---|---|---|
| earlier by more than 60 min | 5 days, +376.94 | 2 days, +2.99 | 7 days, +379.93 |
| earlier by up to 60 min | 11 days, +20.33 | 4 days, −237.22 | 15 days, −216.89 |
| later | 1 day, +117.57 | — | 1 day, +117.57 |
| added | 10 days, −199.38 | 7 days, −50.09 | 17 days, −249.47 |

**By v3's own entry time:**

| v3 entry | Development | Reference | Combined |
|---|---|---|---|
| at or after 12:00 | 7 days, +586.97 | 1 day, +16.67 | 8 days, +603.64 |
| before 12:00 | 10 days, −72.14 | 5 days, −250.90 | 15 days, −323.03 |
| no v3 entry (added) | 10 days, −199.38 | 7 days, −50.09 | 17 days, −249.47 |

- **The gain sits in late entries moved earlier.** In both periods it is concentrated where v3 entered late and v17
  entered more than an hour earlier. Elsewhere the differences are negative over the combined span: shifts of up to
  60 minutes and the added trades.
- **The reference has few such late entries,** which is where the development gain came from.
- **Starting distance** (signed by side, over each trade's `entryEmPts`; v17 − v3):
  - median difference +0.079 EM for shifts over 60 minutes, and about 0 for shorter shifts (combined);
  - Spearman between the distance difference and the P&L difference: −0.176 (n 17) in development, +0.257 (n 6) in
    the reference, −0.161 (n 23) combined.

  No consistent relation. The distance also depends on side and strike, so it is not attributed to timing alone.
- **The continuation score at the entry step** was TRUE on all 13 reference changed days (and on all 27 development
  ones). This only says the entered side had the rule's 2 points. It cannot separate days by mechanism, and it says
  nothing about whether the points caused the entry.
- **Reading.** The pattern is consistent with the development improvement coming mainly from earlier entry timing
  on days where v3 entered late, rather than from continuation itself. The statistics do not separate the two, and
  no causal claim is made.

## 6. Data Quality & Reliability

- **Data and reproducibility: HIGH.**
  - All 24 checks passed, the identity checks before any P&L was read.
  - The approval was bound to every input by SHA-256.
  - Development reproduced trade by trade with P&L.
- **Statistical confidence: LOW.** The reference has 51 trading days, 42 v3 trades and 13 changed days. The result
  holds only for this period and the simulated pricing.
- **The reference period was seen before.** It was reported for earlier experiments (A005–A008), but not used to
  design or tune E017.
- **The periods differ.** v3 itself made money in the reference (+761.32 base) and lost in development (−475.14).
  Neither the rule nor its parameters were changed between periods.
- **Simulated P&L,** with no option-quote API. The four cells give very different levels, as before.

## 9. Diagnosis

- **What was tested and failed:** E017 passed its development criteria (A019), but it does not hold on the
  reference. P&L, profit factor, expectancy, drawdown, the changed days and the near-strike guard are all worse
  than v3.
- **What the descriptive split suggests:** the development gain came mainly from moving late v3 entries into the
  morning. In the reference those entries are few, and the remaining effect of the rule (short shifts and added
  trades) is negative.

**Hypothesis not supported:**
- "Replacing v3's static exhaustion rules with the P20 persistent-momentum continuation rule improves v3 out of
  sample."
- Result: NOT VALIDATED on the reference period under the criteria fixed before the run.
- Do not retest it, or a threshold, window, point or state variant of it, on the development or reference data
  without new evidence.

## 11. Recommended Next Step

1. **v3 stays the official baseline.** E017 is not adopted, and its status moves from PENDING_VALIDATION to NOT
   VALIDATED.
2. **The data after 2026-11-24 stays sealed.** It is not used for E017.
3. **No optimization of v17 and no v18 at this stage,** as the user asked.
4. **Timing.** If timing is studied further, it needs its own design with a timing-neutral comparison, chosen
   before any data. It would not be a rescue of E017.
5. **Records:** the validation output, the approved preview file and the 8 run files are kept unedited.

## 13. Final Recommendation

**KEEP_CURRENT.** E017 is NOT VALIDATED on the reference period, and v3 stays the official baseline.

### Human Decision

**APPROVED** (user, 2026-12-03):
1. **A020 is approved: KEEP_CURRENT.** E017 (v17) is NOT VALIDATED, and v3 stays the official baseline.
2. **Lessons are recorded with their limits.** The negative P&L of E017's added trades does not show that v3's
   no-trade days in general have predictive value.
3. **Incremental entry-rule experiments are paused.** The next task is M006, a read-only analysis of statistical
   power, the minimum detectable effect and the joint pass probability of the eight criteria. It runs no new
   backtest and changes no strategy, and its design is reviewed before implementation.
4. **Data:**
   - the data after 2026-11-24 stays sealed;
   - data already opened (2026-04-01..11-24) may be used for exploratory research, but not as independent
     validation.
5. **Strategy architecture** (separating direction selection, risk assessment and entry timing) is reconsidered
   after M006, not before.
