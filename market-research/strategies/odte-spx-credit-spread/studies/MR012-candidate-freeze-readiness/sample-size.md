# Sample-size and support assessment

## Archived planning inputs

Use 148 scheduled MR010 dates with authenticated original-clock Baseline, `d10w10`, one-trade day ledgers. True zero-admission dates remain in the scheduled vector. Unresolved pairs are masked within the session block resamples. All dates are opened exploratory observations, with few regimes and shared underlying paths. The scale forecasts below are estimates for design, and future process, pricing and feed stability are uncertain. [Verified historical receipt](historical-evidence.json)

| Pair | Resolved pairs | Joint assessed active dates | Mean per resolved session, USD (95% block interval) | Known pair subtotal ÷ 148 | Sample SD / block planning scale |
| --- | ---: | ---: | ---: | ---: | ---: |
| C01 vs Time-only | 146 | 114 | +29.01 [−14.09, +73.74] | +28.62 | 262.82 / 279.86 |
| C02 vs Time-only | 147 | 60 | +42.81 [−4.63, +90.07] | +42.52 | 281.51 / 286.88 |
| C02 vs C01 | 147 | 60 | +11.62 [−16.74, +41.29] | +11.54 | 194.85 / 182.82 |

The archived 148-date trade-frequency denominator includes no-entry dates, with 143 assessed Time-only trades (96.6%), 114 C01 (77.0%) and 60 C02 (40.5%). The observed frequencies linearly project about **483 / 385 / 203** assessed trades at 500 scheduled dates, while the common active forecasts are about **385 / 203 / 203** for the three pairs. These are planning projections. The fixed gates of 350 / 300 / 150 assessed trades and 275 / 130 / 130 common active dates protect minimum support under a worse sample. The absolute $10 per assessed-trade benchmark corresponds to about $7.70 per scheduled session for C01 and $4.05 for C02 at observed frequencies. The paired $15 practical benchmark has a different estimand and does not scale with traded-day count.

## Planning model and fixed horizon

For each pair obtain 2,000 circular five-session draws over the chronological 148-day clock (seed 20261204). Multiply the sample SD of the bootstrapped paired means by the square root of 148 to estimate a scheduled-session scale. For 80% approximate power against a zero difference, use a two-sided family level .05 and Bonferroni planning at .05/3 per contrast, with N equal to the ceiling of the squared product of the normal critical-value sum and the planning scale divided by 15. Bonferroni plans conservatively for the reporting Holm family. This calculates the approximate chance to reject zero at a true $15 effect. The chance to pass an additional point-estimate ≥$15 gate can be lower at the boundary. The stress uses 1.25 times the larger of the block scale and ordinary paired SD and reserves 5% unresolved calendar pairs. That is an explicit design allowance, with no distributional or sampling guarantee.

| Contrast | Approx. sessions for $15, block estimate | With variance/attrition allowance | Approx. detectable effect at 120 / 250 / 500 scheduled dates | At 500 with allowance |
| --- | ---: | ---: | ---: | ---: |
| C01 vs Time-only | 3,645 | 5,994 | $82.66 / $57.27 / $40.50 | $51.94 |
| C02 vs Time-only | 3,830 | 6,299 | $84.74 / $58.71 / $41.51 | $53.24 |
| C02 vs C01 | 1,556 | 2,906 | $54.00 / $37.41 / $26.45 | $36.16 |

The common requirement is about **3,830 sessions** under historical block scale and **6,299** with allowance. The longer horizon may span enough years for nonstationarity or pipeline changes to make extrapolation unreliable. MR012 freezes a **500 scheduled session observation-only cohort with at least 475 resolved pairs**. It has useful coverage for observing feasibility and larger effects. It cannot resolve a material $15 effect with adequate power across this family. The earlier MR008 120-session prospective proposal serves a different research and data-qualification scope. Neither target starts now. A separate independent validation protocol would have to establish acceptable power and stability before enrollment. Finishing the observation period or seeing favorable outcomes does not authorize a sample extension.

Late-morning support is thinner than the total active counts. The assessed 11:30–12:00 Baseline sample was 14 C01 and 23 C02 in 148 dates, which projects about 47 and 78 at 500 under unchanged frequencies. The [late-morning protocol](late-morning.md) requires at least 60 assessed late admissions per arm and 30 jointly assessed late dates for within-date inference. Even the fixed observation window may therefore leave timing comparisons inconclusive.
