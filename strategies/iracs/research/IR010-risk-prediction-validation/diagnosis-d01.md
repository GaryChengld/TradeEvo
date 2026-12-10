# IR010-D01 - IR010 Diagnosis

**Status: READY_FOR_REVIEW. Diagnosis only.** This review uses the frozen IR010 report and approved IR005 model definitions. It performs no new historical calculations, predictions, or model changes. All IR010 verdicts, populations, parameters, and sensitivity labels remain unchanged.

## Findings

### R0 improvement and limits

R0 added VIX level and 15/30-minute ranges to the time-only REF model. Those features describe current volatility and recent movement scale, so a plausible explanation is that nearest historical paths from similar volatility/range states provide more relevant adverse-movement magnitudes. The evidence is consistent across the four frozen conditions: C1 passed in each, with 5.50%-8.22% normalized-loss improvement; the primary estimate was +7.20%, positive in both reported late periods and all four opening-history/period strata.

This does not identify which R0 input contributed the gain. VIX and both ranges enter as one grouped feature addition; no frozen result ablates them separately. Under the actual IR010 Profile B / 1.00 configuration, REF selects the 30 most recent same-clock eligible dates, while REF-ALL uses all qualifying dates, so REF is a recency-based time reference rather than a long-run unconditional forecast. R0's advantage is predictive correspondence in this historical population, not causal effect, independent validation, trading value, or proof that each input is useful. The earlier 40-neighbor statement in this diagnosis carried over the provisional IR005 proposal and is corrected here; the frozen IR010 forecasts and parameters are unchanged.

### R1/R2 and feature-weight dilution

R1 adds location and displacement groups to R0; R2 adds movement-change, range-evolution, and extrema groups. Under the frozen equal-group weighting, the volatility groups' combined share falls from 2/3 in R0 to 2/5 in R1 and 2/8 in R2. Time share likewise falls from 1/3 to 1/5 and 1/8. Thus each nested comparison changes both available information and the relative distance weights. R1/R2 results cannot distinguish unhelpful features from useful features whose influence was diluted, or from changed neighbor identities caused by the full representation.

The primary C2 estimate was +0.027% with a block-5 interval spanning -2.434% to +2.309%; it is inconclusive under GUARD_OR_PRECISION, not evidence of equivalence. C3 was -0.763% with an interval spanning -1.376% to +1.098% and failed the 2% practical-benefit rule. R1/R2 therefore add no demonstrated incremental benefit under the frozen representations. These results do not test alternative weights, and do not justify changing them after outcomes.

### Support, side and horizon limits

Although the calendar contains 148 sessions, the primary supported comparisons cover 74-76 dates; C1 uses 1,535 clocks and C2/C3 use 1,377/1,352 clocks. Evaluation is date-weighted and resampled in date blocks, so intraday clock counts are not independent sample size. The later-period C1 support is 24 dates, and C2/C3 have 24/26; estimates for those periods and block sensitivities retain material uncertainty. The B/0.75 C2/C3 support failures remain INCONCLUSIVE and must not be interpreted as negative effects.

P50/P80/P90 calibration and eight direction-by-horizon P90 cells are reported separately in IR010. Supported primary P90 cells were not classified UNDERSTATED. However, P90 directional agreement was only about 49%-52% for primary C1 R0, so calibrated magnitude estimates do not establish reliable direction ranking. Side and horizon coverage and exceedance magnitudes vary; pooled summaries can obscure these differences. None of these diagnostics supports changing the frozen forecast or risk limits.

### R0 versus REF-ALL

The existing C4 comparison evaluates REF against REF-ALL on its own 84-date/1,994-clock common population; its -2.806% estimate favors REF-ALL descriptively. C1 evaluates R0 against REF on a different pairwise population. The report's all-model C1 estimate remains R0 versus REF on the registered all-model population; it is not R0 versus REF-ALL. No R0-versus-REF-ALL score on a shared identical population is present in the existing report. Comparing the separate estimates or their absolute-loss tables would confound model and population. Therefore, IR010-D01 makes no claim about R0 versus REF-ALL.

## Architecture recommendation

Keep adverse-movement magnitude estimation and direction selection as separate research components. IR010 supports evaluating conditional risk magnitudes and their calibration; its direction-agreement diagnostic does not support using these forecasts alone to choose PCS versus CCS. A future direction component would need its own prespecified objective, paired population, uncertainty method, and decision criteria. No direction rule is proposed here.

## Minimum independent historical reproduction

The existing independent aggregate check verified published verdict and sensitivity labels, and the artifact audit verified source identities, release chains, forecast/value populations, selected-path provenance, clock membership, and report bindings. It did not independently recompute historical loss scores or bootstrap intervals: the approved independent oracle remains synthetic-only, and that boundary was preserved.

Before relying on the historical inferential calculations beyond the reported evaluator, the minimum follow-up is a separate read-only evaluation process that consumes only the sealed forecast/value artifacts and frozen evaluation specification. It should independently reconstruct exact comparison membership, equal-date/equal-cell pinball losses, reference scales, block-5 and block-10 resamples (including gaps, truncation, degenerate draws and quantile extraction), Bonferroni bounds, calibration/coverage, verdicts, and sensitivity labels. Compare all outputs and deterministic hashes against the sealed report. Do not rerun predictions, alter model parameters, or access raw market files. This follow-up needs separate authorization.

## Recommended next priority

Prioritize that bounded independent statistical reproduction before another model experiment. If it confirms the report, any later feature-attribution study should first separate the R0 feature bundle from its weight allocation and compare R0 with REF-ALL on one frozen common population. Such work would be new exploratory analysis and requires separate authorization; it must not be used to revise IR010.

## Evidence and limits

- [IR010 report](report.md), including frozen comparisons, calibration, eight-cell P90 diagnostics, direction agreement, period/cohort stability, and verification limitations.
- [IR005 model definitions](../IR005-risk-estimation-model-design/proposed-model-definitions.md), including group weights, REF/REF-ALL distinction, and the previously identified dilution risk.
- No independent historical score/bootstrap recomputation; no feature ablation; no R0-versus-REF-ALL identical-population estimate; no strategy economics.
