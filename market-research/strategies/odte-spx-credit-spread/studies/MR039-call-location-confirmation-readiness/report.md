# MR039 readiness report

**WAITING_FOR_UNTOUCHED_DATA.** The original MR028 C02 association reproduced exactly. The registry documents **zero verified eligible untouched dates**. The proposed fixed confirmation cohort is **720 scheduled prospective sessions**, subject to separate authorization, official calendar registration and a verified stewardship/access boundary. MR039 gathered no independent confirmation evidence.

## Historical parity and yield

MR039 read only the 148 previously exposed Track B sessions, comparing 3,552 SPX decision rows with the original MR020 and MR028 causal artifacts. It rebuilt the Call fixed-horizon paths from authenticated opened MR001 profiles and matched all four paths per anchor, including missingness, to the original Call paths. Inherited location, extrema, exact range values, opening stratum and six clock groups reconciled. The original matching implementation chose reference dates and clocks before MR039 read future outcomes. Exact identity, signed gaps, reference reuse and matched support reconciled. Historical one-per-reference sensitivity reproduced.

- **237 pairs on 81 dates**, all complete after pairing. Causal eligibility was 1,231 exposed and 1,327 reference marks. Pairing used 144 distinct references, with 93 reuses and maximum use of five. The first causal pair per reference sensitivity gave +32.70 pp on 144 pairs and the same 81 dates.
- **+34.93533215755438 pp** equal-date SLR effect, nominal interval **[+26.97, +42.60] pp**. Historical directional p was 6.6229e−18 and the archived six-condition Holm result was 3.9737e−17. The Holm value is inherited from the original family; only C02 was reconstructed for MR039.
- Mean upward adverse excursion differences at 15/30/60/120 were **−3.99, −4.67, −4.88 and −5.18 SPX points**. Common-support 60/120 p95 differences were **−9.32 and −5.95 points**. Strict >30 points at 120 minutes was **−4.80 pp**. Exact incremental, delayed expansion and path diagnostics are in the parity artifact.
- 3,552 location values, 3,327 lookback-ready marks, 3,544 supported 120-minute paths and 3,319 fully supported feature/outcome marks. The 15/30/60 paths each had 3,552 supported marks. The proposed quality rule was met by 147/148 historical dates.
- Historical matched-date yield was **54.73%**; the mean was **2.93 pairs per matched date**. April–June yielded 39/57 matched dates, July–September 26/61 and October–November 16/30. The opening-complete stratum yielded 35/71 dates (88 pairs) and the incomplete stratum 46/77 dates (149 pairs). These differences motivate yield sensitivity while retaining incomplete opening dates in the proposed design.

## Sample planning

The unit is a scheduled session with a supported date-level matched mean, and every scheduled slot contributes to the yield process. The observed supported-date effect variance was **0.2100** in probability-squared units. Blocks resample consecutive sessions with their original pair counts and date effects, retaining overlap and reference reuse inside each date. For planning define the centered score as support times the difference between a supported date's mean and the supported historical mean. The variance of its cyclic sum divided by block length was 0.07553 at five sessions and 0.05126 at ten. Divide by squared matched-date yield to estimate scheduled-date ratio variance. Apply independent thinning and the preregistered variance multipliers for stress. The scheduled variance values were **0.2522, 0.3988 and 0.6219**, respectively, in observed, moderate and conservative planning.

Estimated scheduled sessions for 80% / 90% power to detect a positive effect using the nominal lower confidence bound as the planning criterion

| Fixed true effect | Observed yield 54.73% | Moderate yield 46.52% | Conservative yield 38.31% |
| --- | ---: | ---: | ---: |
| 5 pp | 792 / 1,060 | 1,253 / 1,677 | 1,953 / 2,614 |
| 10 pp | 198 / 265 | 314 / 420 | 489 / 654 |
| 15 pp | 88 / 118 | 140 / 187 | 217 / 291 |
| 20 pp | 50 / 67 | 79 / 105 | 123 / 164 |

These are precision-only requirements and may fall below the practical support floors. The plan uses the conservative 90% requirement at 10 pp (654), applies the 10% buffer and rounds up to the next 30-slot unit, giving **720 dates**. The analytic calculation uses `ceil(tau × (z.975 + z.power)^2 / effect^2)`, where `tau` is scheduled-date variance. The two-sided nominal 95% lower-bound requirement ordinarily dominates a one-sided .05 test for sizing. The future interval uses the exact inherited date bootstrap.

| Scenario at 720 slots | Expected distinct matched dates | Expected supported pairs | Variance-equivalent independent dates |
| --- | ---: | ---: | ---: |
| Observed | 394 | 1,153 | 600 |
| Moderate | 335 | 980 | 379 |
| Conservative | 276 | 807 | 243 |

Effective dates are variance equivalents calculated relative to an independent supported date with the historical conditional variance. The observed five-block variation is lower than the corresponding IID variation; hence its effective equivalent exceeds the expected count. This describes historical negative dependence and creates zero additional dates. The conservative scenario inflates variance, reduces yield and uses the larger historical block-variance estimate.

In 5,000 fixed five-session block planning draws per scenario, conservative support at 720 had a 5th–95th percentile of **253–299 matched dates** and **714–903 supported pairs**. At a true 10 pp effect, **92.38%** had a nominal positive-inference proxy. **50.38%** jointly met that proxy and the observed 10 pp threshold, and **48.62%** also met the simulated pair/date support and chronological sign gates. For 5/15/20 pp, conservative positive-inference estimates were **40.16%, 99.86%, 99.94%**. The simulation uses a fixed planned variance critical value and centered date-level effect shifts; it cross-checks the sizing approximation using whole-date effect scores. It does not simulate tail or market-quality gates or estimate the overall probability of confirmation. At the true 10 pp boundary even a precise estimate can fall below the advancement threshold about half the time.

Future regime shifts could simultaneously weaken effect, match frequency and source quality. Independent thinning and global variance inflation are bounded scenarios. They do not identify biases from informative gaps or long-lived structural change. The 148 exploratory dates are reused planning inputs and cannot establish prospective generalizability. Planning values depend on an empirical date-effect distribution and are estimates, separate from any future readout.

## Availability, gates and recommendation

The verified inventory is 148 exposed dates, seven sealed and unassigned files, zero eligible untouched dates and zero enrolled prospective dates. Exposure outside the documented inventory remains unknown. The audited existing pipeline supported 147 of 148 historical dates under the proposed quality rule. Before registration, its prospective cutoff, export provenance, role separation, manifest and cross-track access log must be verified. See the [exposure audit](exposure-audit.md) and [proposed gates, calendar and custody](confirmation-protocol.md).

**One next study.** Separately authorize a stewarded, fixed 720-session prospective C02 confirmation cohort under the proposed outcome lock after the custodian demonstrates prospective access controls. Preserve the existing sealed holdout, MR012 and all prior research verdicts. MR039 assigned no dates, opened no protected content and ran no strategy economics or independent confirmation.
