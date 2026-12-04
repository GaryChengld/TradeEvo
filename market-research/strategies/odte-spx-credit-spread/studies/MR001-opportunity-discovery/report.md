# MR001 — Phase 1 opportunity discovery report

Run `20261204T165424Z-0838c836e1` scanned the opened 0DTE SPX archive. It found 8,839 baseline windows in 144 of 145 analyzable sessions. The strongest price and cost stress retained about one quarter of the baseline favorable results in each exit mode. The dataset describes historical, model-estimated opportunities. Real-time identification, executable prices, and trading edge remain untested.

## Scope and coverage

The archive has 154 session files from 2026-04-01 through 2026-12-03. The run processed the 148 opened files through 2026-11-24, produced 148 profiles, and matched 148 input SHA-256 fingerprints before and after execution. Of the 145 analyzable sessions, 133 had at least one missing SPX candle or VIX mark and 12 had complete alignment under the run's coverage checks. April 7, April 14, and May 5 were unassessable because each lacked all 77 scheduled pre-expiration VIX marks. Each retained its profile and scheduled candidates. Seventeen market days lacked an archive file in the opened interval. Six post-cutoff files remained outside this run pending a decision on Track A's seal. [Data inventory](data-inventory.md)

The batch preserved 64,824 scheduled candidate records, including 1,314 on the three unassessable days. The 145 analyzable sessions covered 10,585 scheduled entry times, 9,947 with valid SPX and VIX input. The scan evaluated 29,715 unique put candidates and 29,412 unique call candidates. Every candidate is scoped to one date, entry, direction, and configured spread.

## Preselected configurations

The default five-minute scan evaluates exposed candle completions from 09:35 through 15:35 ET, valued ten seconds after their nominal marks when the VIX input is available. A 09:35 source candle with no 09:30 candle is the first observed candle and completes at 09:40. The 15:35 bound follows the 15-minute minimum before the 15:50 forced mark. On short sessions the clocks follow the configured early close.

The short-strike distance and spread width pairs are 10/5, 10/10, and 20/10 SPX points, with 5-point strike increments and a $100 multiplier. Strikes are selected from entry SPX. The fixed policies use a 50% credit target, 100% credit loss threshold, and 60-minute cap, or a 75% target, 150% loss threshold, and 120-minute cap. Baseline charges $2 round trip and 0.025 spread points per fill. Filters use data availability and practicality criteria, with no indicator-based trade signal.

The provisional favorable definition includes at least 0.30 points of entry credit, at least 3% net return on modeled max risk, marked MAE no greater than half the entry credit, a five-minute minimum hold, and no gap greater than 15 minutes through the exit. Oracle qualification adds a 90-minute hold cap. Neighboring qualifying entries form a window when at least two observations share a side, spread, and exit policy. The original Java calculator uses contemporaneous SPX and VIX, trading-time expiration, and the existing volatility skew. [Configuration](../../config/phase-01.json) · [Research design](design.md) · [Calculator integration](pricing-integration.md)

## Oracle and fixed results

Fixed counts below are candidate-policy cells. Each candidate can contribute to both fixed policies. Windows are counted per compatible configuration, so they may overlap across modes, sides, spreads, or policies. They describe availability of modeled opportunities and cannot be added up as executed trades.

| Mode | Side | Favorable cells | Unfavorable cells | Unassessable cells | Windows | Days with a window |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Oracle | Put | 4,285 | 24,758 | 2,712 | 804 | 141 |
| Oracle | Call | 3,432 | 25,377 | 2,946 | 681 | 138 |
| Fixed | Put | 28,744 | 29,995 | 4,771 | 3,582 | 144 |
| Fixed | Call | 28,040 | 29,966 | 5,504 | 3,772 | 143 |

Oracle windows occurred on 142 days, with 3 days without an oracle window. Fixed exits had windows on 144 days, with 1 day without one. The run retained 4,048 additional single-entry favorable records outside the windows. The non-overlapping selection contains 287 descriptive examples, with at most two per day.

| Mode | Side | Median net P&L | Median marked MAE | Median net return on risk | Median holding time | Median entry-window span |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Oracle | Put | $121 | $30 | 19.4% | 160 min | 15 min |
| Oracle | Call | $133 | $35 | 21.6% | 165 min | 10 min |
| Fixed | Put | $34 | $34 | 5.0% | 60 min | 20 min |
| Fixed | Call | $36 | $38 | 5.2% | 60 min | 20 min |

The candidate medians include valued results that failed the provisional quality gate. The archive retains losses, tail excursions, and gaps. Fixed exit events included 46,879 profit targets, 17,626 stops, and 351 ambiguous competing thresholds. The fixed policies record the first observed event, including a delayed exit when a scheduled mark is unavailable. Ambiguous exits retain their conservative estimated debit and are ineligible for favorable status.

| Mode | Side | Assessable cells | 50% target | 75% target | 100% loss threshold | 150% loss threshold |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Oracle | Put | 29,043 | 85.5% | 81.6% | 20.0% | 12.3% |
| Oracle | Call | 28,809 | 88.0% | 84.7% | 19.6% | 11.6% |
| Fixed | Put | 58,739 | 50.7% | 22.2% | 21.6% | 10.4% |
| Fixed | Call | 58,006 | 53.9% | 25.2% | 19.7% | 9.2% |

Threshold rates measure observed gross P&L crossings within the selected holding period, divided by assessable cells. They differ from fixed exit-reason counts because each assessable cell is compared against all four thresholds.

## Time of day

The table counts unique sessions with a baseline window touching each half-hour bin. The denominator for each bin is 145 analyzable days. The complete distribution is in `summary/intraday_opportunity_distribution.csv`; missing observations can reduce apparent presence. Later bins were the most common in all four comparisons. This phase did not test explanations or real-time time filters.

| Mode | Side | Three most frequent half-hour starts ET and session counts |
| --- | --- | --- |
| Oracle | Put | 15:00 (123), 14:30 (119), 15:30 (36) |
| Oracle | Call | 14:30 (124), 15:00 (110), 10:00 (26) |
| Fixed | Put | 15:00 (122), 14:30 (120), 13:00 (118) |
| Fixed | Call | 14:30 (126), 14:00 (125), 13:30 (123) |

## Pricing sensitivity

The conservative case lowers model entry credit by 20%, raises pre-expiry exit debit by 20%, and doubles assumed costs and slippage. The optimistic case reverses those price changes and sets costs and slippage to zero. IV scenarios change the calculator's base multiplier by ±20% while retaining its clamps. All scenarios preserve the spread bounds and use the same intrinsic close proxy.

| Scenario | Oracle favorable | Oracle baseline retained | Fixed favorable | Fixed baseline retained |
| --- | ---: | ---: | ---: | ---: |
| baseline | 7,717 | 100.0% | 56,784 | 100.0% |
| conservative | 1,974 | 25.6% | 13,913 | 24.5% |
| optimistic | 13,530 | 100.0% | 86,806 | 100.0% |
| iv-lower | 7,274 | 93.5% | 55,440 | 96.6% |
| iv-higher | 9,281 | 98.2% | 61,881 | 98.2% |

4,559 oracle cells and 24,389 fixed-policy cells qualified exclusively in the optimistic case among the five scenarios. Per-window scenario fractions and candidate status fields allow finer analysis of pricing sensitivity.

## Descriptive examples

| Date | Side | Exit mode or policy | Spread | Entry window ET | Representative exit ET | Estimated net P&L | Marked MAE |
| --- | --- | --- | --- | --- | --- | ---: | ---: |
| 2026-04-08 | Put | oracle | d10w5 | 15:00:10–15:10:10 | 16:00 | $86 | $-0 |
| 2026-11-05 | Call | half-credit-60m | d10w10 | 10:30:10–10:45:10 | 10:50:10 | $248 | $33 |
| 2026-04-02 | Put | half-credit-60m | d10w5 | 10:15:10–10:20:10 | 10:40:10 | $125 | $-0 |

April 1 was analyzable and had zero baseline windows. Representative examples are descriptive selections from the full dataset. They were ranked by conservative-scenario retention, number of eligible entries, and median modeled return on risk, with overlapping holding periods omitted.

## Provenance and handoff

- Pipeline revision `5d6ffbbe457cde2bc5217f927abc0edc5bdd6960`. Calculator revision `e3d817e652adf6fd55bff1ca8b357188e6ae7c1c`. The run manifest retains input, source and dependency hashes.
- Output location `phase-01-opportunity-discovery/runs/20261204T165424Z-0838c836e1/` beneath the external shared market-research directory. It contains the manifest, log, inventory, 148 daily profiles, 148 compressed candidate files, six SVGs, and the machine-readable summary. The [output schema](../../schemas/phase-01.md) identifies the artifacts.
- Verification included 14 Track B tests, 52 existing calculator tests, exact sample-to-batch candidate replay for six sessions apart from run IDs, and a full output audit. [Validation record](validation.md)
- Reproduce the opened-scope batch from the pipeline revision with the standard runner and JDK 25. Each execution gets a new run ID. [Reproduction instructions](../../README.md)

The modeled paths lack historical leg bid/ask quotes and historical strike listing checks. Fixed policy exits use observed snapshots and the true intrabar event order can be unknown. Model calibration partly overlaps the archive. Data gaps, the sealed remainder, cash-settlement approximations, and the exposure noted in the [validation record](validation.md) constrain the strength of any later validation claim.

Potential Phase 2 questions include whether the late-day concentration persists under stricter fill assumptions and coverage-matched comparisons, how much apparent opportunity duplicates across configurations, and what entry-time features distinguish stable windows from losing and unassessable candidates. Any follow-up would need separate authorization.
