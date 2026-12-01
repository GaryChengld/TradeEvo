# A007 — E005: starting entries at 10:30

Price-path outcomes are primary; P&L figures are per one-lot spread on model prices and are secondary (D011). The
full tables are in [experiments/E005/result-2a038b6.md](../experiments/E005/result-2a038b6.md), produced by
`scripts/compare-entry-candidate.py` and unedited.

## 1. Metadata

- Analysis ID: A007
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: candidate 4 (version 3 with `entryStart` 10:30) against version 3 (official baseline)
- Run IDs: v3 `20261201-151421-2f58074b`, v4 `20261201-151431-8349f5d7`; pricing cells a = b ∈ {0.6, 0.8, 1.2}:
  v3 `…151440-52a56aef`, `…151453-58e64f73`, `…151510-fd7bf4ca`; v4 `…151446-2fd80012`, `…151502-94f54d8f`,
  `…151524-e209bc97`
- Parent / Baseline Run ID: `20261201-032900-a25a579d` (version 3 official, A005); the v3 run above reproduces it
  exactly (compare script PASS)
- Experiment ID: E005
- Dataset: `rawdata`, hash `cd4d8831d7be…` (unchanged)
- Backtest Period: 2026-04-01 to 2026-11-24 (development 04-01 to 08-31, reference 09-01 to 11-24)
- Engine Version / Commit: 0.1.0-SNAPSHOT, `2a038b6` for all eight runs
- Working Tree Status: clean (`git status --porcelain` empty before and after the build; `engineDirty: false`)
- Pricing Model: black-scholes, `pricingHash` unchanged
- Analysis Date: 2026-12-01
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A006. Reviews: R001–R005; two E005 design reviews (in the E005 spec)

## 2. Executive Summary

### Overall Assessment

**E005 is REJECTED** by its own criteria, fixed before the run. Waiting until 10:30 gives entries that SPX
threatens *more*, not less, in both periods:

| Development (decides) | v3 (10:00) | v4 (10:30) |
|---|---|---|
| Near-strike at 60 minutes (≤ 0.5 EM) | 13 / 69 (18.8 %) | 15 / 67 (22.4 %) |
| Matched days, 60-minute distance better / worse | — | 21 / 27 |
| Median paired 60-minute difference | — | −0.034 EM, −5.0 points |
| In the money at the close | 5 / 69 | 2 / 67 |
| Trades | 69 | 67 |
| Median initial distance | 0.693 EM, 51.9 pt | 0.693 EM, 48.4 pt |

The reference period points the same way and more strongly (near-strike 3 / 42 → 10 / 39; 60-minute pairs 10
better, 23 worse, −0.113 EM, −9.8 points). Simulated P&L is also worse in every pricing cell and in both periods
(e.g. development at model prices −475 → −1,012; reference +761 → +50), although P&L is not a criterion.

### Why the A005 observation did not carry over

A005 found that version 3's 10:00 entries were closer to the strike 60 minutes later than its 10:05–10:55
entries. That was a comparison between trades the version 3 score had selected at different times, on different
days. E005 changes the strategy on the same days: on 50 development days the trade moves from before 10:30 to
10:30 or later (38 same side, 10 other side, 2 no trade). On those days, the later entry did worse. The earlier
subgroup difference was a property of which days produced late entries, not an effect of the clock. This is the
selection-bias limitation R005 (12.3) and A005 warned about.

### Key Strengths

- Clean experiment: one commit, clean tree, control identical to the baseline, all structural checks passed
  (the 25 post-10:30 trades identical, no trade on a v3 no-trade date, no candidate trade before 10:30).
- Criteria were fixed in advance, with exact count comparisons; the result does not depend on rounding.
- Strike placement is not the explanation: the median initial distance in EM is unchanged (criterion 5).

### Key Weaknesses

- 50 matched development days; the evidence is a consistent direction, not a statistical test.
- The only metric that improved, in the money at the close in development (5 → 2), is 3 trades.

### Primary Research Priority

Keep version 3's 10:00 start. Proceed with E009 (entry persistence), as approved, branching from version 3 and
judged the same way.

## 3. Data Quality & Reliability

Same dataset as A005; all eight runs from one clean commit; 60-minute coverage 100 % in both runs and periods
(the missing-data rule did not apply); 120-minute coverage 67/69 vs 65/67 in development. Data reliability
MEDIUM-HIGH, pricing LOW (secondary here), statistical confidence LOW, reproducibility HIGH.

## 4. Performance Analysis (secondary)

| Period | Pricing a = b | v3 net / PF | v4 net / PF |
|---|---|---|---|
| Development | 0.6 / 0.8 / 1.0 / 1.2 | −600 / −472 / −475 / −425 (PF 0.60–0.84) | −710 / −823 / −1,012 / −1,181 (PF 0.52–0.62) |
| Reference | 0.6 / 0.8 / 1.0 / 1.2 | +163 / +460 / +761 / +1,121 (PF 1.30–2.52) | −137 / −13 / +50 / +81 (PF 0.79–1.06) |

The candidate is worse in all eight period/pricing comparisons, with more stops (development 26 → 28, reference
8 → 13 at model prices).

## 5. Entry Quality Analysis

Criteria (development): 1 wrong direction (15/67 vs 13/69); 2 wrong direction (21 better, 27 worse; −0.034 EM,
−5.0 points); 3 pass (2/67 vs 5/69); 4 pass (67 of 69); 5 pass (0.693 vs 0.693 EM). Reference: 1 and 2 wrong
direction, 3 fails (2/39 vs 2/42), 4 and 5 pass.

Other fixed horizons agree: on matched development days the candidate is worse at 30 minutes (19 better, 29
worse) and 120 minutes (18 / 30) and at the close (22 / 26). The full-horizon fields, which favour the later entry
because its horizon is shorter, show almost no difference (breach 11/69 vs 10/67; median MAE 0.326 vs 0.321 EM).

## 9. Diagnosis

| ID | Title | Status before | Status now | Note |
|---|---|---|---|---|
| D006 | Entries crowd at 10:00 | SUPPORTED | **REJECTED** (as a cause of worse entries; E005) | The crowding is a fact (57 of 69 development entries in the 10:00 hour), but moving the start to 10:30 made the same days' entries worse. A005's subgroup difference reflected selection, not timing |

Other diagnoses unchanged.

## 11. Recommended Next Step

1. The user decides on E005 (recommended: REJECTED; keep `entryStart` 10:00 in version 3).
2. E009 (entry persistence), as approved in principle: design and acceptance criteria before the run, branching
   from version 3, evaluated with `scripts/compare-entry-candidate.py` (reusable) on price-path outcomes, with
   matched days. Its design needs its own matched-day definition, because persistence moves some entries by a
   step rather than to a fixed time.
3. Real quote collection continues independently (A006).

## 13. Final Recommendation

**KEEP_CURRENT** (version 3 stays; E005 rejected)

### Human Decision

APPROVED (2026-12-01): E005 REJECTED; version 4 not adopted; version 3 stays the official baseline with
`entryStart` 10:00; no retrospective change of criteria; no search over other fixed start times (R008).
