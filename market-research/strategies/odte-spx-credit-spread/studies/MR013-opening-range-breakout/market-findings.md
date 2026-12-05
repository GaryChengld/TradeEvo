# MR013 frozen observed-market findings

The market-only stage used the [preregistered definitions](specification.md) and authenticated 148 generated market profiles covering 2026-04-01 through 2026-11-24. This freeze uses run `20261205T163844Z-75faf2860b`. A second market-only run, `20261205T163854Z-4c9f96e05b`, reproduced all 13 output hashes. This document and its receipt are committed before any Policy D outcome access for MR013.

## Opening coverage and event development

Exactly 71 dates had all six opening bars and 77 lacked the first bar, the 09:30 start with 09:35 completion. All complete ranges first became usable at 10:00:10 ET. Incomplete dates contributed coverage and market context. Their opening prices were never used as full OR boundaries. There were 3,552 scheduled decision marks across all dates, 1,704 on complete dates and 852 complete-date core marks. Complete-date paths assessed 1,704 marks at 5, 10, 15, 30 and 60 minutes, 1,702 at 90, 1,696 at 120 and 1,680 for the strictly pre-15:00 proxy. This is a selected subset by opening data availability. The 77 incomplete ranges and historical indicator receipt uncertainty limit generalization.

| Boundary | First breaks | All starts | Core starts | Second outside close | Outside retest marks | Repeated inside tests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Upper | 40 dates | 58 | 40 | 41 | 119 | 49 |
| Lower | 39 dates | 67 | 39 | 44 | 106 | 79 |

Upper and lower breakouts returned inside within 30 minutes in 24/54 (44.4%) and 37/57 (64.9%) of episodes with an uninterrupted full follow-up before noon. No direct opposite-side transition ended those episodes. Across all starts, 33 upper and 42 lower episodes returned inside before noon, with 25 noon-censored episodes on each side. Among observed returns, median confirmation took 10 minutes upper and 7.5 lower. These are episode-weighted descriptions. Repeated episodes and the incomplete OR selection keep the 20.5-point failure-rate difference from establishing a general upper/lower asymmetry.

After confirmed returns inside, average 30-minute inward movement was +3.26 bp upper and +0.38 bp lower. The OR midpoint was reached by a later wick after 17/33 upper and 14/42 lower failures. A repeat close breakout occurred after 17/33 upper and 26/42 lower failures. These later events may co-occur without an inferred intrabar order. Inside-return retests coincided with the failure class in this sample. For retests that held outside at the decision clock, unmatched outward returns averaged +0.64 bp on the upper side and −0.37 bp on the lower side.

## Preregistered primary comparisons

All ten tests fell below the minimum common-support gate of 20 matched dates and 30 matched events. Effects are event minus reference in basis points. H01–H04 use the signed return at their actual event clock. H05 uses the change in adverse excursion, with positive values indicating more adverse risk. Intervals are session-block 95% intervals, and Holm p-values cover all ten tests. Intervals on thin support are descriptive.

| Test | Boundary | Matches / dates | Effect [95% interval], bp | Holm p |
| --- | --- | ---: | --- | ---: |
| H01 First breakout | Upper | 13 / 13 | −11.02 [−15.05, −7.18] | <.001 |
| H01 First breakout | Lower | 28 / 28 | −6.25 [−8.85, −3.53] | <.001 |
| H02 Confirmed failure | Upper | 6 / 6 | −4.41 [−7.48, −0.98] | .060 |
| H02 Confirmed failure | Lower | 6 / 6 | −3.78 [−8.63, +1.27] | .800 |
| H03 Acceptance | Upper | 0 / 0 | Unavailable | 1.000 |
| H03 Acceptance | Lower | 1 / 1 | −9.25, interval unavailable | 1.000 |
| H04 Outside retest | Upper | 30 / 19 | +1.52 [−0.56, +3.20] | .800 |
| H04 Outside retest | Lower | 29 / 15 | +1.93 [−1.41, +5.45] | 1.000 |
| H05 Repeated tests | Upper | 10 / 8 | −1.78 [−4.26, +0.72] | .800 |
| H05 Repeated tests | Lower | 11 / 9 | −1.68 [−8.72, +3.27] | 1.000 |

The first-break estimates oppose positive follow-through on both boundaries and remain negative in the looser same-clock sensitivity (−8.47 and −6.32 bp). Upper breakouts averaged −1.65 bp outward across all 40 first events while lower breakouts averaged +2.27 bp across all 39. Matched and unmatched results answer different questions. The matched point estimates and very small p-values do not override the frozen support gate. Confirmed failure did not yield a positive inward advantage on matched support. Acceptance showed too little clock-aligned support (0/1 caliper matches and 1/4 time-only matches) to estimate incremental persistence. Retest estimates increased to +5.08/+4.21 bp when price calipers were dropped, illustrating context sensitivity. Repeat-test estimates were small and uncertain. Horizon, core and chronological subgroup tables are preserved in the run.

## Secondary context and contradictory cases

On first upper breaks with known ADD, mean outward return was −1.88 bp for agreement (27) and −2.08 bp for divergence (8). For first lower breaks it was +1.88 bp for agreement (29) and −2.76 bp for divergence (5). For upper breaks, VIX contraction and expansion groups had mean adverse excursion of 13.95 and 23.19 bp on 27 and 5 events. The lower-side relationship went the other way (16.73 versus 10.36 bp on 8 and 24). TICK persistence cells also had small and uneven counts. In the raw upper same-direction versus opposite group, mean adverse excursion was 15.95 versus 25.47 bp on 20 versus five dates. For lower breaks it was 11.97 versus 15.84 bp on 22 versus eight dates, while average outward return was weaker in the same-direction group. These descriptive groups do not establish incremental information. The stage retains exact recorded alignment, missingness, VWAP proxy and the reported marker-time Gamma context.

The closest contradictory upper pair occurred at 10:05:10 on May 28 and July 22, returning +19.51 and −23.62 bp outward by 30 minutes. The comparable lower pair at 10:05:10 on August 25 and September 17 returned +13.92 and −17.54 bp. These cases were selected using the frozen rule and their identifiers are included in the receipt's case-selection artifact. No primary hypothesis justifies a signal trial from the available evidence.
