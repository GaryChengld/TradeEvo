# H04 pricing clock review

**Supported for further experimentation.** The 15-minute hypothetical delay crossed the predeclared label-turnover cutoff. Retention at the cell and zone level was lower than stability of overall date coverage. Later comparisons retain the original labels and show sensitivity to the delayed labels separately.

| VIX source-label delay | Baseline assessable primary cells | Paired assessable | Robust cells | Original robust retained | Original stable zones overlapping | Days with robust out of 145 | Days with stable zones |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 38,890 | 38,871 | 4,140 | 4,140 / 4,140 | 217 / 217 | 142 | 122 |
| 5 minutes | 38,982 | 38,956 | 4,204 | 3,806 / 4,140 | 195 / 217 | 142 | 122 |
| 10 minutes | 38,925 | 38,908 | 4,149 | 3,734 / 4,140 | 190 / 217 | 141 | 120 |
| 15 minutes | 38,765 | 38,736 | 4,139 | 3,712 / 4,140 | 188 / 217 | 141 | 124 |

Zero-delay repricing reproduced every inherited baseline and conservative fixed-policy assessment, event and modeled credit. A join to MR003 independently reproduced the frozen stable versus isolated labels across 53,280 primary and extended cells. The median first robust entry in the primary interval remained 10:10:10 ET for each scenario. Among original robust cells that stayed paired-assessable, retention was 96.1%, 95.9% and 95.3%. The 15-minute case preserved 2,280 of 2,649 original stable constituents as stable. New and lost opportunities can offset in the aggregate.

For the 15-minute case, paired baseline entry credit changed by a median +0.0016 points, with 5th–95th percentiles of −0.0468 to +0.0477 (37,680 cells). Paired baseline net P&L changed by a median +$0.09, with percentiles −$7.88 to +$7.92 (37,052 cells). Marked MAE changes had a zero median and percentiles −$5.67 to +$6.07. Paired estimates exclude cells where either scenario could not assess the applicable outcome. Pre-deadline pricing coverage fell in the 15-minute scenario because exact source slots were absent or their values were unavailable or rejected. The inventory records 367 absent source slots, 274 missing or after-mark indicators, and 77 missing candles across the sampled marks through 12:55:10. No accepted VIX from another slot was substituted.

Five-minute SPX return differences on the full primary directional universe remained weak when pooled across dates. Pooled robust-minus-unfavorable differences ranged from +0.06 to +0.44 bp for puts and +0.20 to +0.48 bp for calls. Giving each supported session equal weight produced −2.35 to −2.56 bp for puts and +2.96 to +3.56 bp for calls. No delay produced a sign reversal with 95% block intervals on opposing sides of zero. The full-pool and same-session estimands answer different questions.

The study changes the VIX source label only. The archived VIX acceptance gate uses contemporary and previously seen values. Each exact lag assumes the same original ten-second offset. Marks, day horizons, strikes, fixed policies, model version, and option quality criteria remain fixed. The candidate grid also includes observed SPX slots whose parent VIX mark was unavailable, so a delayed case can gain coverage under the same strike rule. The H04 scenarios are hypothetical. Collector deployment and true per-symbol receipt times remain unresolved. Only the existing baseline and conservative pricing cases determine robust labels. Existing opportunity gates were used throughout.

Clock run `20261204T193609Z-52471317d3`, H04 review `20261204T193947Z-8f0a618976`. See `overview.json`, `day-coverage-and-first-opportunities.csv`, and `price-action-association-by-clock.csv` under the reviewed run. [MR004 design](design.md)
