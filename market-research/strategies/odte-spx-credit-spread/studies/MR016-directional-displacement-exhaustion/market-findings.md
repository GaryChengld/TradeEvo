# MR016 observed-market findings

This receipt freezes the option-independent stage. The 148 authorized dates and 3,552 scheduled marks are present. All marks support the 5/10/15/30/60-minute forward paths. Supported 90-minute, 120-minute and separate variable pre-15:00 paths number 3,550, 3,544 and 3,528. Primary exposure is 30-minute adverse-signed trailing displacement, positive for a prior rise on Call or a prior fall on Put. The primary endpoint is 30-minute adverse SPX excursion in bp. A negative contrast means less additional adverse movement in the exposed group. Date weights are equal and all intervals use circular five-session resampling.

| Hypothesis | Side | Matched pairs / dates | Mean bp and 95% CI | Holm p | Equal-date p95 difference | Verdict |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| H01 displacement ≥10 vs [0,10) | Put | 533 / 121 | −5.82 [−10.47, −3.02] | .0377 | −4.29 | Supported exploratory reduction |
| H01 | Call | 641 / 124 | −3.98 [−4.95, −2.94] | <.001 | −2.34 | Not practically supported at 5 bp |
| H02 continued deceleration | Put | 138 / 60 | +1.16 [−1.65, +4.84] | .999 | +2.12 | Not practically supported |
| H02 | Call | 208 / 90 | +1.95 [+0.17, +4.12] | .274 | +2.62 | Not practically supported |
| H03 RSI6 weakening | Put | 13 / 13 | +5.87 [+1.16, +12.27] | .211 | +5.87 | Insufficient support |
| H03 | Call | 26 / 22 | +1.54 [−0.72, +4.14] | .894 | +1.49 | Insufficient support |
| H04 declining relative volume | Put | 26 / 20 | +1.02 [−2.80, +5.00] | .999 | +0.53 | Insufficient support |
| H04 | Call | 50 / 35 | +1.06 [−1.25, +3.01] | .999 | +1.26 | Not practically supported |

## Effect shape, tails and time

The primary Put H01 estimate remained negative in all periods (−2.47, −4.02, −14.83 bp) and in tighter matches (−3.91 bp). Its practical magnitude depends on the matching layer and the final period. The Call result stayed negative in the same periods (−4.22, −4.03, −3.38 bp) and tighter matches (−3.91 bp). The within-date continuous slope per +10 bp prior displacement was −1.17 bp Put [−1.48, −0.87] and −1.50 bp Call [−1.78, −1.21]. Fixed-bin estimates were nonmonotonic. For example, Put risk moved from 13.87 bp in (0,10) to 12.14 in [10,20] and 13.15 above 20. Call risk was 11.19, 11.82 and 11.14 respectively in those three bins. Matched comparisons control clock and recent range, so their contrasts need not equal unadjusted bin differences. The positive physical tail of a supported direction is still observable. No primary support implies certainty of reversal. The registered secondary 15-minute, same-clock H01 contrast was −4.82 bp Put and −3.83 Call.

Deceleration showed no practical reduction, with slightly greater marked risk and p95 in both primary matches. Reduced extension also gave +1.42 bp Put and +0.55 Call in clock-aligned comparisons, with both intervals spanning zero. RSI14 showed positive secondary estimates (+3.38 and +4.84), directionally contrary to a reduction. Confirmed RSI divergence comparisons were sparse, with only five Put and two Call dates supporting both sides of the same-clock comparisons. The negative estimates are inconclusive and depend on very limited common support. Raw volume decline corresponded to +2.30 bp Put and +0.78 Call before price-plus-RSI matching. Dropping the RSI restriction for time-normalized volume gave −0.88 bp Put and +1.41 Call. Confirmed climax response clock-aligned comparisons gave +0.56 Put and +0.37 Call with intervals spanning zero. Less adverse movement after some raw climax selections did not carry over to the confirmed response. The selected cases include continuing movement and reduced movement.

## Availability

Across the full authorized session projections, 11,544 regular slots contained 11,447 valid positive SPY volumes, 78 missing normalized values and 19 zeros. No negative, nonfinite, or duplicate-start labels were identified in the authorized generated data. Source normalization can collapse invalid values into missing. There were 137 values flagged at RVOL ≥5, retained unchanged. The first 20 dates have no RVOL reference by design, with the first eligible date May 5. At decision marks, 3,060 had current RVOL and 2,888 had the six-bar trend. SPY is a share-volume proxy and the query used no source data beyond the already admitted sessions. Opening Expected Move was unavailable because the admitted projection does not contain a 09:30 VIX snapshot.

Trailing 15-minute displacement is supported at all marks, including 10:00:10. At 10:00:10 no date supports 30-minute displacement or RSI6. At 10:05:10 71 dates support each and at 10:10:10 all 148 support each. RSI(6) versus 15 minutes prior is first observed at 10:20:10 (71 dates) and unavailable for every eligible decision before that time. RSI(14) starts at 10:45:10 (71 dates). The 30-minute price, RSI6-change and RVOL trend common population has 2,453 of 3,552 marks. Complete OR analysis retains 71 dates and explicitly preserves the 77 incomplete dates. Full feature-quality, common-support, date-level, tail, direction, fixed/variable horizon and sensitivity tables are fingerprinted in the [market receipt](market-freeze.json).

Market cases were frozen before payoff access using the preregistered case categories and deterministic ties. H06 episode origins and peer clocks were also frozen. Option associations and labels are evaluated in the next stage.
