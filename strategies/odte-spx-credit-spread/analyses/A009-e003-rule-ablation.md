# A009 — E003: positive-gamma and wall rule ablation

Price-path outcomes are primary; P&L figures are per one-lot spread on model prices and are secondary (D011). The
full tables are in [experiments/E003/result-ab01492.md](../experiments/E003/result-ab01492.md), produced by
`scripts/e003-rule-ablation.py` and unedited.

## 1. Metadata

- Analysis ID: A009
- Strategy ID: `odte-spx-credit-spread`
- Strategy Versions: candidates 7 (3a: `positive-gamma` weight 0) and 8 (3b: both wall weights 0) against version
  3 (official baseline); threshold 5 and everything else unchanged
- Run IDs: v3 `20261201-200452-927a4760`, 3a `20261201-200503-8086435a`, 3b `20261201-200516-1c0b8e5b`, plus
  nine pricing-cell runs `20261201-200526-5d25914c` … `20261201-200638-049affcb` (list in the result file)
- Parent / Baseline Run ID: `20261201-032900-a25a579d` (version 3 official); the v3 run reproduces it exactly
  (compare script PASS)
- Experiment ID: E003 (3a, 3b)
- Dataset: `rawdata`, hash `cd4d8831d7be…` (unchanged)
- Backtest Period: 2026-04-01 to 2026-11-24 (development 95 valid days, reference 51)
- Engine Version / Commit: 0.1.0-SNAPSHOT, `ab01492` for all twelve runs
- Working Tree Status: clean (`git status --porcelain` empty before and after the build; `engineDirty: false`)
- Pricing Model: black-scholes, `pricingHash` unchanged
- Analysis Date: 2026-12-01
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A008. Reviews: R001–R005, R008; the E003 design review (in the E003 spec)

## 2. Executive Summary

### Overall Assessment

**Both candidates are REJECTED** by the criteria fixed before the run (verdict step 3). All 26 checks pass,
including the frozen replay: every candidate entry equals the replay of the version 3 trace, and the candidate
scores equal the expected scores at every common timestamp. So the weight changes did exactly what was intended.
The binding counts match the pre-run estimate (3a 39, 3b 55 development trades).

| Development | version 3 | 3a (gamma 0) | 3b (walls 0) |
|---|---|---|---|
| Trades | 69 | 39 | 55 |
| Identical / changed / removed | — | 28 / 11 / 30 | 35 / 20 / 14 |
| Near-strike at 60 minutes | 13/69 (18.8 %) | 9/39 (23.1 %) | 15/55 (27.3 %) |
| In the money at the close | 5/69 | 3/39 | 5/55 |
| Removed vs identical, near-strike (v3 outcomes) | — | 4/30 vs 5/28 | 2/14 vs 6/35 |
| Removed vs identical, median 60-minute EM | — | 0.681 vs 0.797 | 0.831 vs 0.663 |
| Changed trades, 60-minute pairs better / worse | — | 3 / 8 | 7 / 13 |
| Median initial distance | 0.693 EM | 0.685 EM | 0.693 EM |

REJECTED establishes only **"keep the version 3 weight at threshold 5"** (spec). The evidence source is "both" for
both candidates, but its strength differs a lot between them.

### 3b — the wall rules: a consistent rejection

- **The removed trades were the safer ones**, in both periods: development 2/14 near-strike vs 6/35 for identical
  trades, median 60-minute distance 0.831 vs 0.663 EM; reference 1/21 vs 1/7, median 0.979 vs 0.653 EM. The wall
  points were admitting trades whose short strike stayed farther away.
- **The replacement trades were worse**: development 13 of 20 changed pairs worse, near-strike count +4 on the
  changed days; 9 of 20 changed side. Reference: 8 of 14 worse, +3.
- The reference period agrees (steps 5 and 6 would both downgrade). Only the close-in-the-money count of the removed
  development trades points the other way (3/14 vs 2/35).
- Reading: with the threshold at 5, the wall rules carry useful entry information on this data. This is the first
  direct evidence for D004's wall part; it says nothing about the 2-point weight being optimal.

### 3a — positive gamma: rejected, but the removal evidence is weak

- **Removed trades vs identical: mixed.** By the criterion (near-strike rate) they look slightly safer, 4/30 vs
  5/28, a difference of about one trade. By the median 60-minute distance they look riskier, 0.681 vs 0.797 EM, and
  none of them closed in the money (0/30 vs 3/28). In the reference period they look riskier on both measures
  (1/5 vs 2/34; 0.621 vs 0.789 EM), on 5 trades. So the "removed trades safer" half of the rejection is fragile.
- **The replacement trades decide it.** 11 development trades moved later (median 20 minutes, 4 to the other side);
  8 of 11 were worse at 60 minutes (median −0.081 EM). With 28 identical and 30 removed trades, these 11 replacements
  made the per-trade near-strike rate higher (9/39). In the reference period all 3 changed trades were worse.
- Reading: the positive-gamma point does not show clear information either way. Removing it is not an improvement
  at threshold 5, mainly because the days it no longer opens at its version 3 time get later, worse entries.

### Secondary: simulated P&L

Development, model prices (a = b = 1.0): version 3 −475, 3a +354, 3b −1,851; reference: +761, +389, +235. 3a is
better in development under all four pricing cells and worse in the reference period under all four, so its P&L
reverses between periods (the D004 pattern; A001 and A004 already saw gamma TRUE trades doing worse). 3b is worse
everywhere. P&L is not a criterion (D011) and does not change either verdict.

### Key Strengths

- Clean run from one commit; control identical to the baseline; 26 of 26 structural checks pass, including the
  replay of every day and the score check at every common timestamp.
- The mechanism under test did occur on a large scale (E009's lesson): 30 and 14 development trades removed, 11 and
  20 changed.

### Key Weaknesses

- Small samples, especially for 3a's reference removed trades (5) and changed trades (3).
- Removed-vs-identical comparisons are observational within version 3: the groups differ in time, side and market
  conditions, not only in the rule.

### Primary Research Priority

Keep version 3 with both rules. The common thread of E005, E009 and now E003: whenever a change makes version 3
enter later than its first eligible step, the later entries are worse. The next experiments in the user's order are
E007 (VIX confirmation ablation) and E008 (ADD ablation). They are ablations of the same kind and will remove trades
and push some entries later, so their designs should expect replacement effects and report them separately, as E003
did.

## 3. Data Quality & Reliability

Same dataset; all twelve runs from one clean commit; 60-minute coverage 100 % in every run and period. The replay
reproduced all 111 version 3 trades and every stored score. Reliability: data MEDIUM-HIGH, pricing LOW,
statistical confidence LOW, reproducibility HIGH.

## 5. Entry Quality Analysis

Development, changed trades, paired candidate − version 3 at 30 / 60 / 120 minutes: 3a better–worse 4–7, 3–8, 3–7
(medians −0.023, −0.081, −0.057 EM); 3b 6–14, 7–13, 5–13 (medians −0.133, −0.135, −0.096 EM). Full-horizon breaches
(secondary): version 3 11/69, 3a 6/39, 3b 13/55. 3b's reference initial distance is 0.646 vs 0.717 EM (outside
±0.05; informational), because its later reference entries are closer.

## 9. Diagnosis

- **D004** (rule effects reverse between periods): the wall part moves from INCONCLUSIVE to **SUPPORTED that the
  wall rules carry useful entry information at threshold 5** (E003b, consistent in both periods). The gamma part
  stays INCONCLUSIVE: no clear information on price paths; P&L of the gamma ablation reverses between periods.
- **D006** (entry timing): adds a third case where later-than-first-eligible entries are worse (E003 replacements),
  observational for the reasons in A007.

## 11. Recommended Next Step

1. The user decides on E003 (recommended: 3a and 3b REJECTED; versions 7 and 8 not adopted; version 3 stays with
   both rules and threshold 5).
2. No weight or threshold search on the wall or gamma rules (scope control).
3. Next in the user's order: E007 (VIX confirmation ablation), designed and reviewed before running; reuse the
   E003 script structure (replay, removed vs identical, replacement trades). Reassess priorities first, as decided.

## 13. Final Recommendation

**KEEP_CURRENT** (version 3 stays; E003 3a and 3b rejected)

### Human Decision

**APPROVED** (user, 2026-12-01); final recommendation KEEP_CURRENT_AND_TEST_VIX_RULE_EFFECTIVENESS:

1. E003 rejected: version 7 (3a) and version 8 (3b) REJECTED; version 3 remains the official baseline. All
   experiment results are preserved; the predefined acceptance criteria are not modified; no optimization of the
   gamma weight, the wall weights or the score threshold at this stage.
2. Walls: the existing wall scoring is retained. E003b supports retaining the wall rules at their current
   weights and `scoreThreshold` 5; it does not establish that the weights are optimal or that walls have
   proven independent predictive value.
3. Positive gamma: the existing contribution is retained. E003a rejects the tested removal at threshold 5; the
   independent information value of gamma remains INCONCLUSIVE. The mixed findings are preserved: better
   development simulated P&L, lower absolute risk-event counts, weaker replacement trades.
4. New diagnosis D012, replacement entry degradation: across E005, E009 and E003, blocking the original
   version 3 entry often produced replacement entries with worse post-entry price paths. Not proof that
   earlier entries are universally better; future analyses separate timing, direction changes, strike
   selection and market conditions where practical.
5. E007 approved for design (VIX confirmation ablation; requirements in the E007 spec), to be submitted for
   strategy review before implementation and formal backtesting.
6. Priorities: E007, E008 (ADD ablation), D010 (realized volatility), D012 (replacement effect research),
   then a future layered entry architecture; reassessed after each experiment. E002 and E006 stay deferred;
   real option quote collection continues independently.
