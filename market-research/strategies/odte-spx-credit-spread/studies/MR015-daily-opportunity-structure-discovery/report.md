# MR015 daily opportunity structure findings

MR015 reconstructed **all 148 opened sessions, 3,552 scheduled marks and 21,312 archived Policy D candidate cells**. Favorable Put and Call windows were common, and many spanned consecutive entry marks. Their starts tended to follow SPX movement adverse to the intended spread direction. Post-move stabilization was less common at favorable starts in the same-day comparisons. This is retrospective discovery on reused dates. One hypothesis merits formalization in a separately authorized MR016. No chronological experiment or candidate change advanced. [Specification](specification.md) · [Hypothesis register](hypotheses.md)

## Daily availability and timing

These are primary d10w10 results under inherited Baseline favorable criteria. A multi-mark window contains at least two consecutive assessed favorable marks. “Contains stable” refers to inherited zone membership among its marks. A reported span is the time between available entry marks.

| Metric | Put | Call |
| --- | ---: | ---: |
| Scheduled dates | 148 | 148 |
| Dates with any favorable mark | 119 | 122 |
| Dates having a multi-mark favorable window | 111 | 119 |
| Dates with an archived stable robust mark | 76 | 66 |
| Favorable marks | 1,634 | 1,570 |
| Favorable windows | 268 | 283 |
| Multi-mark windows | 196 (73.1%) | 206 (72.8%) |
| Unfavorable windows | 269 | 298 |
| Favorable windows containing stable members | 90 | 74 |
| Baseline-only favorable windows | 128 | 146 |
| Median span, multi-mark only | 25 min | 20 min |
| Median first favorable timestamp | 10:05:10 ET | 10:02:40 ET |

The Call median interpolates across two observed five-minute marks. Both sides were favorable on 98 dates. Five dates had no observed favorable mark on either side. By side, 13 Put and six Call dates were completely assessed without a favorable mark, while 16 Put and 20 Call dates without a favorable mark had incomplete assessment. The coverage ledger retains these distinctions. The 77 incomplete OR dates remain eligible for OR-independent analysis.

Both sides had 79 dates with a qualifying mark at 10:00–10:15. After 11:00, the half-hour bins showed favorable marks on 93/92 Put dates and 95/96 Call dates. These intervals contain twice as many scheduled marks as a 15-minute bin. Equal-date Call modeled P&L in the late bins was +$18.36 and +$27.39 per valid candidate, while Put was −$3.94 and −$12.34. The full bins, support and overlapping outcomes are preserved without choosing a new entry window.

## Pre-entry structure on the same date

The planned Layer C comparisons contrast each favorable window start with an assessed unfavorable mark on the same date, side and time segment. They leave the evaluated movement feature out of the price match. The 95% intervals are circular five-session block intervals. The eight planned tests share one Holm family. A minus in signed SPX return means less favorable movement for the intended spread direction in the 30 minutes before entry.

| Feature | Put matched marks / dates | Put difference [95% CI] | Call matched marks / dates | Call difference [95% CI] |
| --- | ---: | ---: | ---: | ---: |
| Signed SPX return, 30m | 113 / 72 | −8.44 bp [−10.17, −6.71] | 138 / 85 | −6.17 bp [−8.48, −3.73] |
| Post-move stabilization | 113 / 72 | −14.8 pp [−22.3, −7.2] | 138 / 85 | −16.7 pp [−27.1, −5.8] |
| Signed ADD change, 15m | 72 / 55 | −30.0 [−63.5, +0.7] | 94 / 65 | −31.1 [−57.0, −6.2] |
| VIX change, 15m | 70 / 52 | +0.024 [−0.020, +0.070] | 87 / 63 | −0.003 [−0.049, +0.043] |

Signed return and stabilization each passed the preregistered effect, Holm and chronology gates for both sides. The stabilization sign contradicts the favored qualitative story. The unequal feature support matters: trailing 30-minute features were available at 201/268 Put and 214/283 Call starts, with 113 and 138 retained by Layer C. Maximum reference reuse was two. The stronger negative direction-normalized return appears on both secondary spreads (Puts −8.66/−8.85 bp, Calls −7.12/−7.25 bp). Layer D's stricter unfavorable-window reference gave −7.07 bp Put and −4.84 bp Call, with 46 and 51 dates. The last chronological group's Call difference was −0.44 bp. Stabilization intervals spanned zero for the stricter window reference on both sides. ADD and VIX intervals were within their practical bounds. TICK moved differently by side and representative choice in the descriptive distributions. No independent indicator contribution was established.

The equal-date mean signed return before a favorable start was −7.63 bp Put and −7.73 bp Call, compared with +4.62 and +5.90 bp before unfavorable window starts. Earliest-favorable picks averaged −24.50 and −22.86 bp, versus −8.03 and −7.98 bp for highest-P&L picks and −5.16 and −5.61 bp for longest-window midpoints. Thus rank and clock matter to what the average path looks like. Native, bp and trailing-range-normalized path figures preserve individual tracks alongside session-weighted medians and IQRs.

One deterministic hard negative pair occurred on September 1, 11:35:10 and 11:30:10 ET for Calls. Its trailing five-minute return, 15-minute range and VWAP distance differed by only 0.46, 0.46 and 0.64 bp, respectively. Its modeled outcomes differed by $5.26 despite different favorable quality classifications. The full hard-negative table allows other pairs to be examined without selecting on future extremes.

## Recurrence, direction and pricing

Consolidation and continuation regularly preceded both classes. At fixed spread the consolidation tag occurred at 29 favorable and 21 unfavorable Put starts and at 31 favorable and 41 unfavorable Call starts. Directional continuation occurred at 37/27 Put and 38/36 Call starts. Favorable starts with stabilization tags included 17 post-up and 12 post-down for Puts, and 20 post-up and 16 post-down for Calls. These overlaps are not an exhaustive partition. Stable-containing Put windows had less negative pre-entry signed return than Baseline-only windows (−5.46 vs −8.97 bp). Calls had the opposite ordering (−8.78 vs −4.65 bp). The stable subset is not a uniform stronger version of the same market context.

Equal-date conditional option results were asymmetric. For assessed consolidation candidates the d10w10 Baseline equal-date mean was −$22.71 Put and +$38.16 Call. For stabilization after an upward move it was −$39.70 Put and +$39.67 Call. The signs do not establish chronological payoff. The Put outside-then-consolidation tag reversed from +$47.70 candidate-weighted to −$23.42 equal-date and its within-date contrast was −$31.87. Call retest reversed from +$16.49 to −$3.58, with a near-zero within-date contrast (+$1.64). Put post-down stabilization and Call reversal changed from negative candidate-weighted to positive equal-date. The date/period and top-contribution checks are retained for each spread and pricing case. Paired availability limits claims about changes under Conservative.

The 30-minute mean observed adverse move per equally weighted date was 5.31 vs 15.54 points for favorable versus unfavorable Puts and 4.82 vs 14.44 for Calls. Stable robust marks averaged 1.63 and 1.57 adverse points while Baseline-only favorable marks averaged 6.65 and 5.77. These groups use subsequent option outcomes in the selection. The later SPX comparisons are outcome-conditioned. They cannot validate an entry predictor. The output keeps strict strike penetrations, fixed-distance tail exceedance, and the variable pre-15:00 horizon separate from fixed horizons.

## Timing stability and hindsight capacity

| Population at d10w10, either direction | At least one | Exactly one | Two non-overlapping |
| --- | ---: | ---: | ---: |
| Baseline favorable | 143 | 48 | 95 |
| Robust | 139 | 92 | 47 |
| Stable robust | 119 | 98 | 21 |

Of multi-mark favorable windows, all representative +5m marks remained favorable by the earlier-midpoint rule used to construct windows. At +10m, 141/172 assessed Put neighbors and 140/179 Call neighbors were favorable. At −5m the counts were 163/183 and 174/197. Outside-window, unassessable and missing marks are kept separate, with exact peer identity, P&L differences, strike variation and pricing support. Adjacency describes historical timing variation within the hindsight windows. The 95 two-position certificates use known future exits and distinct windows. Holding overlap prevented a pair despite multiple distinct favorable windows on 38 dates.

## Decision

H15-01 is the single proposed MR016 research question. Test the fixed pre-entry signed return definition across complete candidate and window populations, with equal-date support and a fixed time/context reference, before considering a forward-style admission rule. Contradictions, sector-clock imbalance, repeated candidates, missing receipts, selected OR coverage and hypothetical prices remain material. MR015 leaves MR016, independent validation, the 500-session observation cohort and the holdout untouched. [Hypothesis register](hypotheses.md) · [Negative findings](negative-findings.md) · [Verification](verification.md)
