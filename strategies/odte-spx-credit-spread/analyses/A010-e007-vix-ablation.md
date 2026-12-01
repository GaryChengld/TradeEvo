# A010 — E007: VIX confirmation rule ablation

Price-path outcomes are primary; P&L figures are per one-lot spread on model prices and are secondary (D011). The
full tables are in [experiments/E007/result-2f161fe.md](../experiments/E007/result-2f161fe.md), produced by
`scripts/e007-vix-ablation.py` and unedited.

## 1. Metadata

- Analysis ID: A010
- Strategy ID: `odte-spx-credit-spread`
- Strategy Versions: candidate 9 (`call-vix-rising` and `put-vix-falling` weights 0) against version 3 (official
  baseline); threshold 5 and everything else unchanged
- Run IDs: v3 `20261201-210247-cbc01df1`, candidate `20261201-210300-a5e1d4ec`, plus six pricing-cell runs
  `20261201-210322-f826628b` … `20261201-210425-0cc394e7` (list in the result file)
- Parent / Baseline Run ID: `20261201-032900-a25a579d` (version 3 official); the v3 run reproduces it exactly
  (compare script PASS)
- Experiment ID: E007
- Dataset: `rawdata`, hash `cd4d8831d7be…` (unchanged)
- Backtest Period: 2026-04-01 to 2026-11-24 (development 95 valid days, reference 51)
- Engine Version / Commit: 0.1.0-SNAPSHOT, `2f161fe` for all eight runs
- Working Tree Status: clean (`git status --porcelain` empty before and after the build; `engineDirty: false`)
- Pricing Model: black-scholes, `pricingHash` unchanged
- Analysis Date: 2026-12-01
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A009. Reviews: R001–R005, R008; the E007 design review (in the E007 spec)

**Blindness disclosure.** During implementation (Task 3), a one-off real-data check of the script printed version
3 outcome figures, including the development blocked/passing near-strike counts (7/41 vs 6/28). This was before
the official run but after the criteria, verdict order and thresholds had been fixed and committed (`35e4e55`,
design reviewed). Nothing in the design or the script's criteria was changed afterwards. The user was told at the
time.

## 2. Executive Summary

### Overall Assessment

**The candidate is REJECTED** by the criteria fixed before the run (verdict step 3: criterion 1 in the wrong
direction, and the blocked trades were not riskier than the passing ones). All checks pass, including the frozen
replay, the score check and the winning-side invariant; the binding counts equal the pre-run estimate (41 blocked,
49 candidate trades in development). REJECTED establishes only **"keep the version 3 VIX weights at threshold
5"**. Evidence source: both the filter and the replacements.

| Development | B: version 3 | F: filter-only | C: candidate |
|---|---|---|---|
| Trades | 69 | 28 | 49 |
| Near-strike at 60 minutes | 13/69 (18.8 %) | 6/28 (21.4 %) | 13/49 (26.5 %) |
| Near-strike per valid day | 13/95 | 6/95 | 13/95 |
| In the money at the close | 5/69 | 3/28 | 4/49 |

Decomposition of near-strike events: C − B = 0 = (F − B = −7) + (C − F = +7). The filter removed 7 events by
removing 41 trades; the replacement entries on 21 of those days brought 7 back.

### The filter: the VIX point did not admit riskier trades

- Blocked (the 41 version 3 trades that needed the VIX point at their entry step) against passing (28): near-strike
  7/41 (17.1 %) vs 6/28 (21.4 %), in the money at the close 2/41 vs 3/28. By these the blocked trades were, if
  anything, safer. Their median 60-minute distance was closer (0.663 vs 0.736 EM), so the picture is mixed, as with
  gamma in E003a; there is no sign that the VIX point admitted riskier entries.
- The 20 removed trades (blocked, no replacement) were among the safest: near-strike 2/20, none in the money.
- Reference: blocked 1/16 vs passing 2/26, median 0.783 vs 0.734 EM: no agreement with a "riskier" direction either.
- Descriptive (control only): version 3 trades with their own side's VIX rule TRUE at entry 11/55 near-strike
  (median 0.663 EM), not TRUE 2/14 (0.736 EM). Small and mixed; not a criterion.

### The replacements: worse again (D012)

- 21 blocked development days traded later instead (median 30 minutes later), **15 of 21 on the other side**.
- Replacement quality, paired against version 3's trade of the same day: 7 better, 14 worse at 60 minutes (median
  −0.096 EM, −9 points); 7 better, 14 worse at 30 minutes; 8–12 at 120 minutes. At the close they were better more
  often (12 vs 9, median +0.16 EM), so the disadvantage is mainly in the first hours after entry.
- Replacement exposure: +7 near-strike events against filter-only. Reference: all 5 changed trades worse at 60
  minutes (median −0.318 EM); candidate near-strike per valid day 4/51 vs 3/51.

### Reading

The VIX confirmation rule (VIX above or below its opening level) shows no clear entry information on this data:
removing it does not filter out riskier trades. The candidate is worse mainly because the strategy then enters
later, often on the opposite side, and those replacement entries are threatened more in the first 30–120 minutes.
This is the fourth case for D012. Notably, the filter-only arm (just skipping the blocked days) would have had fewer
near-strike events per valid day (6/95 vs 13/95; reference 2/51 vs 3/51), simply by trading less; its per-trade rate
is not better (21.4 % vs 18.8 %). That is a frequency effect, not evidence that the VIX rule identifies risk.

### Secondary: simulated P&L

Development, model prices (a = b = 1.0): version 3 −475, candidate +77; reference +761 vs −122. The candidate is
better in development under all four pricing cells and worse in the reference period, the same reversal as E003a.
P&L is not a criterion (D011) and does not change the verdict.

### Key Strengths

- Clean run, control identical to the baseline, all structural checks pass; the three-arm decomposition is exact.
- The mechanism bound strongly (41 of 69 development entries), so the test was meaningful.

### Key Weaknesses

- Small samples; observational filter view (blocked and passing trades differ in time, side and conditions).
- Blindness was partly broken before the run (disclosed above); the criteria were already fixed.

## 3. Data Quality & Reliability

Same dataset; all eight runs from one clean commit; 60-minute coverage 100 % in every arm and period, so the
criterion 7 bounds are exact. Reliability: data MEDIUM-HIGH, pricing LOW, statistical confidence LOW,
reproducibility HIGH.

## 9. Diagnosis

- **D012** (replacement entry degradation): strengthened. E007 adds a fourth experiment with the same pattern; here
  most replacements also switch side, so timing and direction are confounded.
- No status change for other diagnoses. The VIX rule's independent information value: INCONCLUSIVE (no evidence it
  admits riskier trades; removal rejected at threshold 5).

## 11. Recommended Next Step

1. The user decides on E007 (recommended: REJECTED; version 9 not adopted; version 3 keeps the VIX weights).
2. No weight or threshold search on the VIX rules.
3. Reassess before E008 (ADD ablation): E003a and E007 both show the same structure — the removed rule's blocked
   trades are not riskier, and the result is decided by replacement entries. E008 would very likely repeat this, so
   it adds little unless its design asks a different question. D012 (why replacement entries are worse: timing,
   side, strike distance, market state) may now be the more informative next step, followed by D010.

## 13. Final Recommendation

**KEEP_CURRENT** (version 3 stays; E007 rejected)

### Human Decision

**APPROVED** (user, 2026-12-01); final recommendation KEEP_CURRENT_AND_INVESTIGATE_REPLACEMENT_EFFECT:

1. E007 rejected: version 9 not adopted; version 3 remains the official baseline with both VIX confirmation
   weights at 1 and `scoreThreshold` 5. All E007 results are preserved; no optimization of the VIX weights or
   thresholds. The independent information value of the VIX confirmation rules remains INCONCLUSIVE.
2. D012 is the next research priority: a focused diagnostic investigation of replacement entry degradation
   using the existing E005, E009, E003a, E003b and E007 results, separating (A) entry timing, (B) direction
   selection (direction changes are not automatically wrong), (C) strike selection (initial distance against
   subsequent SPX movement, in points and EM), (D) counterfactuals where practical (original time and direction;
   replacement time with the original direction; replacement time and direction), clearly marked hypothetical,
   (E) the three-arm method (exposure against F, quality against B), and (F) sample independence (overlapping
   dates across experiments are not independent; development and reference reported separately).
3. Scope: a diagnostic investigation, not a strategy. No change to version 3, no new version, no new scoring
   factors, no weight or threshold optimization, no new diagnostic framework, no new pricing experiments; existing
   run files, traces and raw data only; focused and limited; unseen validation data preserved. Deliverable: a
   small number of actionable strategy hypotheses, if the evidence supports them. The research plan is reviewed
   before execution.
4. E008: DEFERRED_PENDING_D012 (not rejected); reassessed after the D012 findings.
5. D010 remains a future candidate; E002 and E006 stay deferred; real option quote collection continues; all
   historical experiments and lessons are preserved.
