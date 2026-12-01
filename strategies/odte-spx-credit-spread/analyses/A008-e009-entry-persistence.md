# A008 — E009: entry persistence (two consecutive eligible steps)

Price-path outcomes are primary; P&L figures are per one-lot spread on model prices and are secondary (D011). The
full tables are in [experiments/E009/result-3623d42.md](../experiments/E009/result-3623d42.md), produced by
`scripts/e009-entry-persistence.py` and unedited.

## 1. Metadata

- Analysis ID: A008
- Strategy ID: `odte-spx-credit-spread`
- Strategy Versions: candidates 5 (9a: `entryConfirmationSteps` 2, pre-window confirmation) and 6 (9b: steps 2,
  confirmation inside the window) against version 3 (official baseline)
- Run IDs: v3 `20261201-171032-f1672c39`, 9a `20261201-171044-0d40a6d8`, 9b `20261201-171056-15d55131`, plus
  nine pricing-cell runs `20261201-171108-bd3f0dbf` … `20261201-171245-8c8d5921` (list in the result file)
- Parent / Baseline Run ID: `20261201-032900-a25a579d` (version 3 official); the v3 run reproduces it exactly
  (compare script PASS)
- Experiment ID: E009
- Dataset: `rawdata`, hash `cd4d8831d7be…` (unchanged)
- Backtest Period: 2026-04-01 to 2026-11-24 (development 95 valid days, reference 51)
- Engine Version / Commit: 0.1.0-SNAPSHOT, `3623d42` for all twelve runs
- Working Tree Status: clean (`git status --porcelain` empty before and after the build; `engineDirty: false`)
- Pricing Model: black-scholes, `pricingHash` unchanged
- Analysis Date: 2026-12-01
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A007. Reviews: R001–R005, R008; the E009 design review (in the E009 spec)

## 2. Executive Summary

### Overall Assessment

**Both candidates are REJECTED** by the criteria fixed before the run. Requiring two consecutive eligible steps did
not make entries safer; in the development period they were threatened more:

| Development | version 3 | 9a | 9b |
|---|---|---|---|
| Trades | 69 | 68 | 68 |
| Near-strike at 60 minutes | 13/69 (18.8 %) | 18/68 (26.5 %) | 19/68 (27.9 %) |
| Matched trades, 60-minute better / worse / tie | — | 21 / 28 / 19 | 28 / 40 / 0 |
| Median paired 60-minute difference | — | 0.000 EM, 0.0 pt | −0.036 EM, −2.5 pt |
| In the money at the close | 5/69 | 5/68 | 4/68 |
| Median initial distance | 0.693 EM | 0.684 EM | 0.686 EM |

Criteria 1 and 2 are in the wrong direction for both candidates; 4 and 5 pass; criterion 3 fails for 9a (5/68 vs 5/69:
the same five in-the-money trades over one fewer trade) and passes for 9b; criterion 6 was not testable (1 removed trade).
The reference period does not contradict this: both downgrade conditions are met for both candidates (9a: 3/41 vs
3/42 near-strike, 14 worse vs 9 better pairs; 9b: 6/41 vs 3/42, 22 vs 19).

### What persistence actually did

- **It hardly filtered anything.** Only one development trade (and one reference trade) was removed. Version 3's
  signals almost always stayed eligible on the next step: 109 of 111 days still produced a trade.
- **It mainly delayed entries.** The median confirmation delay is 5 minutes for both. 9a kept 19 development
  entries at the same 10:00 time (the 09:55 step confirmed them), which is why 19 of its pairs are ties; 9b moved
  every 10:00 entry to 10:05 or later.
- **A short delay was enough to make entries worse**, as with the fixed 10:30 start in E005: 9b's pairs are worse
  at 30, 60 and 120 minutes (39, 40, 41 worse vs 29, 28, 25 better).
- **The removed trades are too few to judge** whether confirmation removes risky trades (criterion 6 needs 5).

So E009 did not test signal persistence as a filter in any meaningful way: on this data the signal is persistent
by nature, and the experiment reduced to a 5-minute delay, which E005 already showed does not help.

### Secondary: simulated P&L

Development, model prices (a = b = 1.0): version 3 −475, 9a −434, 9b −793; reference: +761, +741, +408. 9a is
slightly better in development under all four pricing cells (it keeps most 10:00 entries and changes a few exits),
9b is worse everywhere. P&L is not a criterion (D011) and does not change the verdict.

### Key Strengths

- Clean run: one commit, clean tree, control identical to the baseline, all 19 structural checks pass (no trade
  added on a v3 no-trade day, no entry earlier than version 3's, 9b never at 10:00, every entry confirmed by an
  eligible same-side step 5 minutes earlier, pricing runs match their identity runs, 9a and 9b identical whenever
  9a does not open at 10:00).
- Backtest and real-time confirmation are the same logic (801-step parity test).

### Key Weaknesses

- The effect being tested hardly occurred (1 removed trade per period).
- Small samples; directions are consistent but not statistically tested.

### Primary Research Priority

Keep version 3. With E005 and E009 both rejected, entry timing (a fixed later start, a one-step confirmation) is not
where entry quality improves on this data. The remaining entry-side directions in the index are the rule ablations
(E003 wall/gamma, E007 VIX, E008 ADD) and the realized-volatility hypothesis (D010), plus the real quote collection
that conditions every P&L question (D011).

## 3. Data Quality & Reliability

Same dataset; all twelve runs from one clean commit; 60-minute coverage 100 % in all runs and periods.
`details.dataQuality` and the step metrics (`stepsDataInsufficient` etc.) of 9a include its 09:55 step on every day,
so they are not comparable with version 3's (descriptive only; ruling in the implementation ledger). Reliability:
data MEDIUM-HIGH, pricing LOW, statistical confidence LOW, reproducibility HIGH.

## 5. Entry Quality Analysis

Development, matched trades (complete pairs): 9a 30 / 60 / 120 minutes better–worse 24–25, 21–28, 18–29 (19 ties
each); 9b 29–39, 28–40, 25–41, medians −0.024 / −0.036 / −0.033 EM and −2.7 / −2.5 / −3.0 points. Changed side on
matched days: 9a 4, 9b 7. Full-horizon breaches (secondary, biased in favour of later entries): version 3 11/69,
9a 14/68, 9b 15/68.

## 9. Diagnosis

No diagnosis changes status. D006's tested part stays rejected (E005); E009 adds that a one-step confirmation,
which on this data acts mostly as a 5-minute delay, does not improve entries either.

## 11. Recommended Next Step

1. The user decides on E009 (recommended: both candidates REJECTED; versions 5 and 6 not adopted; version 3 stays).
2. No search over other confirmation step counts or windows (R008 scope control; the signal barely changes between
   steps).
3. Re-prioritise among the remaining entry-side work: E003 (wall / gamma ablation), E007 / E008 (VIX / ADD
   ablation), D010 (realized volatility), each designed and reviewed before running; real quote collection
   continues.

## 13. Final Recommendation

**KEEP_CURRENT** (version 3 stays; E009 9a and 9b rejected)

### Human Decision

**APPROVED** (user, 2026-12-01):

1. The rejection of E009 is accepted. Versions 5 and 6 are not adopted; version 3 remains the official baseline.
2. The proposed research directions are approved, in this order: E003a (positive-gamma ablation), E003b (wall
   rule ablation), E007 (VIX confirmation ablation), E008 (ADD confirmation ablation), D010 (realized
   volatility hypothesis).
3. Start with the E003 design. The gamma and wall ablations are independent candidates branching from version 3;
   both factors are never removed together; `scoreThreshold` stays 5; all unrelated rules and settings stay
   unchanged.
4. Acceptance criteria are defined before backtesting, prioritising entry quality and underlying price-path
   metrics over simulated P&L, and accounting for changes in trade frequency, entry timing, direction, strike
   selection and removed trades.
5. The design goes to strategy review before implementation; research priorities are reassessed after each
   experiment.
6. E002 and E006 remain deferred; real option quote collection continues independently.
