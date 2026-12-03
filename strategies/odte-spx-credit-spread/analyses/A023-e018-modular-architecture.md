# A023 — E018 modular entry architecture against v3 (M008)

The full tables are in [experiments/E018/result-f162822.md](../experiments/E018/result-f162822.md) and its `.json`.
They were produced by `scripts/m008-modular-architecture.py` in full mode and are unedited. The design is
[research/M008-strategy-architecture.md](../research/M008-strategy-architecture.md) (revision 1, approved). The plan is
[docs/superpowers/plans/2026-12-03-m008-e018-modular-architecture.md](../../../docs/superpowers/plans/2026-12-03-m008-e018-modular-architecture.md).
The outcome-free preview [experiments/E018/preview-ff10e43-worktree.md](../experiments/E018/preview-ff10e43-worktree.md)
was approved by the user before any run.

**Human decision: APPROVED — E018 REJECTED (NO-GO), v3 retained** (user, 2026-12-03).
- E018 does not enter forward validation.
- Option 1: no new entry-architecture candidates are developed on the opened 146 days.
- The modular classes stay as research infrastructure.
- E018's direction rule and its swap are closed on this data.
- M008 is closed.

**Revision 1 (2026-12-03), after the user's review.** Three corrections:
- A1 differs from A0 on four reference days, not one;
- the decomposition totals are summed from raw values before rounding;
- the diagnosis is limited to this comparison.

The results and the decision are unchanged.

## 1. Metadata

- Analysis ID: A023
- Strategy ID: `odte-spx-credit-spread`
- **Strategy versions:**
  - E018 = version 18, class `ModularOdteStrategy`, strategy hash `0ae401af60c4…` (A0, cell 1-1);
  - arms A1–A5 are diagnostics, not candidates;
  - baseline v3, strategy hash `2401322c41b2…`, equal to D015's.
- **Runs:** 28, each made exactly once over 2026-04-01..11-24 from the clean commit `f162822`. That is 7 labels (v3,
  A0–A5) × 4 pricing cells (1-1, 0.6-0.6, 0.6-1.0, 1.0-0.6). The run files and their checks are listed in the result
  JSON (`inputs`). The CLI logs were not read.
  - Every run: exit code 0, `engineCommit` `f162822`, `engineDirty` false, `dataHash` `cd4d8831…` (D015's),
    `pricingHash` `c702a020…fed8` (D015's).
  - **The pricingHash was checked against D015 from manifest metadata before any P&L was read,** as the user asked.
    `config/pricing-models.json` is identical at D015's commit `1335c26` and at `f162822`.
- Parent / Baseline: D015 run `20261202-184054-98cce0f1` (v3 diagnostic baseline, commit `1335c26`).
- Experiment ID: E018. Research task: M008.
- Dataset: `rawdata`, 2026-04-01..11-24 (opened data, exploration only). The data after 2026-11-24 stays sealed. The
  stage 1 seal check found no later date in any input.
- **Engine version / commit:** 0.1.0-SNAPSHOT, `f162822`, built from a full clone: `./mvnw verify`, 440 tests, 0
  failures.
- **Approval binding:**
  - the preview JSON SHA-256 `f7738c280698604e9bbe1836efd8e37c20f32c7f2602e525463f32acceb6e092`, approved by the user;
  - `--check-commit` PASS from the clean clone before any run.
  - The clone's `core.autocrlf` rewrites the checked-out preview to CRLF, which has a different SHA-256. So the check
    and the scoring were given the committed blob (`git show f162822:<preview>`), which is the approved bytes. A first
    attempt with the CRLF checkout failed closed before any run.
- **Result SHA-256:** `.md` `b629ac7a…864b`, `.json` `63876ee3…218a`.
- Analysis Date: 2026-12-03
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A022

## 2. Executive Summary

1. **All checks passed, so the numbers below are what the approved code produced on the approved inputs.** These
   were stages 1–5:
   - binding: the preview, the runs, the fingerprints and the scoring working tree;
   - v3 parity with D015 on all 10,220 steps;
   - module parity with Python on all six traces;
   - entry identities equal to the preview in all 28 runs;
   - v3 trades equal to D015's, and unchanged days equal to v3 in every cell.
2. **E018 is worse than v3 in both periods.** These are base-cell means of d = E018 − v3 per valid day:

   | Period | Valid days | Mean d | E018 net | v3 net | Verdict (A020 rules) |
   |---|---|---|---|---|---|
   | development | 95 | −2.67 | −729.00 | −475.14 | FAIL |
   | reference | 51 | −12.19 | 139.38 | 761.32 | FAIL |
   | combined | 146 | −6.00 | −589.62 | 286.18 | **FAIL** (binding) |

   **Go / no-go for forward validation: NO-GO.** Of the four conditions, only 4 (checks passed) holds. Condition 1
   (mean d > 0 in both periods) fails, so does 2 (combined PASS), and so does 3: E018's own changed-day net is
   −654.66.
3. **The loss comes from both new entries and replacements.** Each value is E018 − v3 in the base cell, combined:
   - added days (v3 no trade): 24 days, −347.67;
   - replacement days: 65 days, −567.40;
   - removed days: 2 days, +39.26.

   The total is −875.80. E018's own net on changed days is a separate number, −654.66.
4. **The direction module decides almost everything, and in this comparison neither direction rule is supported.**
   - A0, the move-away direction, loses to v3 in both periods.
   - A3 swaps the direction: it sells the side the market is moving toward. Against v3, A3's sign flips between
     periods: +7.91 per day in development, −18.62 in the reference. This result is not enough to support adopting
     that rule.
   - A2 (v3's VWAP side) is worse than A0 in both periods.
   - The difference between A0 and A3 has a standard deviation of about 99 per day.
5. **State, risk and timing barely act at the frozen thresholds.** The preview showed they change 4, 2 and 1 days.
   - **A1, no state rule:** identical to A0 in development. In the reference it changes the entry on four days: three
     earlier entries and one added trade. The total difference over those days is +43.10 over A0.
   - **A4, no risk rules:** −236.42 against A0 in development (2 days), identical in the reference.
   - **A5, entry window to 15:00:** one extra trade, −89.65.

   These are single-day observations and support no conclusion about the modules.
6. **E018's entries are earlier and riskier, and every criterion except trade frequency fails.**
   - E018 enters at the first eligible step, almost always 10:00.
   - Its near-strike rate at 60 minutes is 28/133 (21 %), against v3's 16/111 (14 %), so C8 fails.
   - C6 passes at 133/111 = 119.8 %.
   - Seven of the eight criteria fail in the combined period.
7. **Recommendation, approved by the user:** do not adopt E018 and do not take it to forward validation. v3 stays
   the official version. The user chose option 1 from Section 11.

## 3. Data Quality & Reliability

- **Days:** 148 days with data; 146 valid. 2 days are data errors (out-of-order candles, 04-01 and 04-02, as in every
  earlier run). Of the valid days, 95 are development (04-01..08-31) and 51 reference (09-01..11-24).
- **Unresolved trades:** 0 in every run and cell.
- **Module fact coverage at 10:00:** 142/146 valid days (97.3 %). The 4 missing days have an invalid emDay; on them
  E018 does not trade at 10:00.
- **0.6 pricing cells:** every 0.6-cell run finished. The user checked before the runs that every preview entry keeps
  a positive credit after the multiplier (lowest about 0.2481 points).
- **Reliability:**
  - Data reliability: HIGH. The same files and hashes as D015, and every candle file was rechecked at scoring.
  - Pricing reliability: MEDIUM. Prices are model estimates, not fills; the four cells bracket them.
  - Statistical confidence: LOW for any small effect (A021). Here the sign is negative in both periods and in 3 of 4
    combined cells, so the rejection does not rest on a fine margin.

## 4. Performance Analysis (combined, base cell 1-1)

| Metric | E018 (A0) | v3 | Change |
|---|---|---|---|
| Valid days | 146 | 146 | 0 |
| Trades | 133 | 111 | +22 (119.8 %) |
| Win rate | 0.632 | 0.694 | −0.062 |
| Net P&L | −589.62 | 286.18 | −875.80 |
| Expectancy | −4.43 | 2.58 | −7.01 |
| Profit factor | 0.859 | 1.096 | −0.237 |
| Max drawdown | 1173.96 | 1058.46 | +115.50 |
| Max losing streak | 6 | 4 | +2 |
| Near-strike at 60 min | 28/133 | 16/111 | worse |
| Unresolved trades | 0 | 0 | 0 |

**CALL vs PUT:**
- E018 calls: 58 trades, −394.58 (v3: 49 trades, 69.98).
- E018 puts: 75 trades, −195.04 (v3: 62 trades, 216.20).

**Pricing cells (combined net, E018 vs v3):**

| Cell | E018 | v3 |
|---|---|---|
| 1-1 | −589.62 | 286.18 |
| 0.6-0.6 | −1014.39 | −437.13 |
| 0.6-1.0 | −4565.49 | −3611.86 |
| 1.0-0.6 | 2468.77 | 2201.83 |

E018 is ahead only in 1.0-0.6, the most favourable price scenario, and only in development (1332.15 vs 820.46). In the
reference it is behind in that cell too (1136.62 vs 1381.38).

**Time of entry:**
- E018: 133 entries in hour 10, net −589.62.
- v3: 97 entries in hour 10, net +612.82; its 14 later entries net −326.65.

These two hour-10 groups differ in days, sides and minutes at once. The comparison cannot isolate the effect of
entering early.

## 5. Entry Quality

**Identity against v3 (preview, combined):**
- same entry: 57;
- same side, earlier: 23;
- same side, later: 1;
- other side: 41;
- added: 24;
- removed: 2.

**Decomposition of d (arm − v3), base cell:**

| Period | Removed (days / sum) | Added (days / sum) | Replacement (days / sum) | Total |
|---|---|---|---|---|
| development | 1 / +90.59 | 15 / −279.15 | 44 / −65.30 | −253.86 |
| reference | 1 / −51.33 | 9 / −68.52 | 21 / −502.10 | −621.94 |
| combined | 2 / +39.26 | 24 / −347.67 | 65 / −567.40 | −875.80 |

- **How to read the table:**
  - Every column is a P&L difference against v3 (E018 − v3) on those days, including the replacement column.
  - The totals are summed from the raw values in the result JSON, then rounded.
  - E018's own net on changed days is a separate quantity: −321.16 in development, −333.49 in the reference, −654.66
    combined.

- **Added trades lost in both periods.** As with E017 (A020), this says the days E018 picked were poor entries. It
  does not show that v3's no-trade days have predictive value in general.
- **Replacements lost mostly in the reference:** 21 days, −502.10.

**Changed days:** 91 combined; 43 better and 48 worse (C7 fails). Development: 29 better, 31 worse. Reference: 14
better, 17 worse.

## 6. Rule (module) Effectiveness — ablations, base cell

Mean of A0 − arm per valid day. A positive value means the module helped A0.

| Module removed or changed | Development | Reference | Combined | Days that differ (preview) |
|---|---|---|---|---|
| A1: no market state | 0.00 | −0.85 | −0.30 | 4 |
| A2: VWAP side direction | +0.28 | +8.88 | +3.29 | 30 |
| A3: direction swapped | −10.58 | +6.42 | −4.64 | 133 |
| A4: no risk rules | +2.49 | 0.00 | +1.62 | 2 |
| A5: entry window to 15:00 | +0.94 | 0.00 | +0.61 | 1 |

- **Market state (`rangeEm` ≥ 2.5):** it differs from A1 on four reference days (11-04, 11-05, 11-09, 11-23).
  Without the state rule, A1 enters earlier on three of them and trades on the fourth, where A0 has no trade. Over
  the four days the state rule cost 43.10 in total.
  - v3's view: 2 v3 trades fall on steps E018 would call STRESSED. They netted −98.94.
  - The threshold sits so high that the module almost never acts. Its hypothesis was not tested.
- **Direction (move-away by `move30Em`):**
  - **Against VWAP side:** better than A2 in both periods (+0.28, +8.88).
  - **Against the opposite side:** worse than A3 in development (−10.58), better in the reference (+6.42).
  - **The sign flips between periods in this comparison.** The result does not support adopting either rule.
  - v3's view: on the 23 v3 trades where E018's direction module disagreed with v3's side, v3 netted −165.56. On the
    88 where it agreed, v3 netted +451.73. This is descriptive, with small counts and no test.
- **Risk (impulse toward the short strike ≥ 1.0 EM10):**
  - It helped on 2 development days (+236.42 total).
  - v3's view: v3's 2 trades on steps E018 rates HIGH netted +100.86.
  - Too few cases for a reading.
- **Entry timing (10:00–12:00):** with the window to 15:00 the only difference is one trade, at 12:xx, −89.65.
  Because E018 enters at the first eligible step, the window end matters only on days when 10:00–12:00 never
  qualifies.

## 9. Diagnosis

1. **This comparison does not support the move-away hypothesis (H2).**
   - Selling the side the market moves away from, at the first eligible step, loses to v3 in both periods.
   - The opposite rule (A3) is ahead of v3 in development and behind in the reference.
   - So neither direction rule, as built here on the 30-minute move from the first bar, is supported for adoption.
     This says nothing about direction facts or rules not tested here.
2. **The modular structure itself was not the problem, but the modules did not carry its load.**
   - Separating state, direction, risk and timing worked as engineered: all parity checks passed and v3 was
     reproduced exactly.
   - With the frozen thresholds, though, state and risk acted on 6 days in total.
   - So E018 is in effect "direction at 10:00", and that is what was tested.
3. **The effect of entering early cannot be isolated here.**
   - v3's hour-10 entries made +612.82 on 97 trades; E018's lost −589.62 on 133, with a higher near-strike rate.
   - The two groups differ in days, sides and minutes at the same time, so the comparison does not separate the
     clock from the choice of day and side.
4. **The period effect stays large.**
   - v3 goes from −475.14 (development) to +761.32 (reference).
   - E018's per-day deficit is larger in the reference (−12.19 vs −2.67). This is recorded as an exploratory result
     in the same direction as development.
   - Both periods are opened data, so neither one is an independent validation.
5. **Dependence (descriptive, A022):** lag-1 r1 of d −0.040, VR5 0.828, 146 days. There is no sign of the persistence
   that would make the daily scheme optimistic.

## 10. Known limits

- **One look at the opened data, 146 days.** A021 shows small effects are not detectable at this length. Here the
  observed effect is negative in both periods, and that is enough for NO-GO under the pre-set conditions.
- **The frozen thresholds made A1, A4 and A5 near no-ops.** The ablations say nothing about state or risk modules
  with other thresholds.
- **Prices are model estimates.** The four cells disagree in level but agree in sign in 3 of 4 combined cells.
- **Deferred minors from the implementation review (M1–M5)** did not affect this run:
  - M1: the pricingHash was checked against D015 for all 28 runs;
  - M2: the candle files were rechecked at stage 1;
  - M3: there are no fractional-second labels;
  - M4: does not affect the decision path;
  - M5: every 0.6 run finished.

## 11. Next Experiment (options, the user decides)

- **Recommended: reject E018.** Record it NOT ADOPTED, keep v3 official, and do not retest move-away or its swap on
  2026-04-01..11-24 without new evidence.
- **Options for the next step:**
  1. **Pause entry-architecture candidates on the opened data.** Collect forward data for v3 under the A021/A022
     protocol. 146 days have now been used by four candidates (E015–E018).
  2. **Keep the modular class as infrastructure.** `EntryPolicy` and `ModularOdteStrategy` cost nothing for v3: v3
     parity passed on all 10,220 steps. Future modules then need new, pre-registered hypotheses, not threshold
     searches on this data.
  3. **If a direction module is revisited, design it outcome-free.** It needs a fact that is stable between the two
     periods in a P&L-free diagnostic (for example, the sign of later underlying movement relative to the proposed
     side) before any candidate is built.

Recommendation for the human decision: **REJECTED (NO-GO)**, with option 1.

**Decision: APPROVED — E018 REJECTED (NO-GO), v3 retained** (user, 2026-12-03).
- Option 1 chosen: no new entry-architecture candidates on the opened 146 days.
- The modular classes stay as research infrastructure.
- E018's direction rule and its swap are closed on this data.
- M008 is closed.

**Forward data.** The 250 valid paired days of A021/A022 count from the first open after a future candidate is
frozen. No candidate is approved for validation now, so v3-only collection does not count toward that window. The
existing seal arrangement continues.
