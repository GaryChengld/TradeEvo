# MR014 frozen observed-market findings

The [preregistered analysis](specification.md) used four authenticated MR013 market artifacts from 148 already-opened dates. The 71 complete Opening Ranges contributed 1,704 classified marks, with 852 before 11:00. The 77 incomplete dates contributed 1,848 unknown full-range marks. All lacked the first 09:30 start candle. Both date groups support the separately defined 25-minute partial range. The frozen run `20261205T171422Z-9f0e039896` reproduced all 26 outputs against `20261205T171447Z-3e068459fa`. No Policy D file was opened or used for these findings or the ten selected charts.

## Coverage and transitions

| Complete-OR state | 10:00–12:00 marks | 10:00–11:00 marks | Dates |
| --- | ---: | ---: | ---: |
| Inside | 810 | 522 | 71 |
| Above | 472 | 173 | 40 |
| Below | 422 | 157 | 39 |

All classified marks had contiguous 5, 10, 15, 30 and 60-minute paths. The 90-minute, 120-minute and variable pre-15:00 paths assessed 1,702, 1,696 and 1,680 marks respectively. There were 200 known morning transitions, including 58 inside-to-above, 67 inside-to-below, 33 above-to-inside and 42 below-to-inside. No direct above-to-below or below-to-above transition was visible at the morning decision clocks. There were no observed gaps in those complete-date morning chains. All six transition types are retained in coverage. After the 58 observed transitions above, 32 (55.2%) stayed above at every next five-minute close through 30 minutes. Of the 67 transitions below, 23 (34.3%) stayed below throughout. These descriptive figures reuse the dates behind MR013.

## Frozen primary results

Effects are exposure minus matched reference in basis points of 30-minute adverse SPX excursion. Positive effects mean larger adverse movement. Each source date has equal weight. Intervals use the preregistered circular five-session blocks. The four Holm-adjusted comparisons use Layer B only.

| Hypothesis | Pairs / source dates | Matched effect [95% interval] | Holm p | Verdict |
| --- | ---: | ---: | ---: | --- |
| H01 Below vs inside, Call adverse | 84 / 35 | +3.56 [+1.91, +5.07] | .000034 | Hypothesized 5 bp reduction unsupported |
| H02 Above vs inside, Put adverse | 56 / 30 | +5.25 [+3.70, +6.88] | <.000001 | Contradictory |
| H03 Established vs initial below, Call adverse | 6 / 5 | +2.64 [−0.71, +6.08] | .251 | Insufficient support |
| H04 Established vs initial above, Put adverse | 10 / 5 | +0.77 [−1.51, +2.31] | .413 | Insufficient support |

The raw contrasts had lower adverse excursion outside: Call below averaged 12.28 versus 14.05 bp inside, and Put above averaged 12.71 versus 14.98 bp inside. Both signs reversed after matching. Those conditional effects were positive in each of Apr–Jun, Jul–Sep and Oct–Nov. In the core window, the H01 and H02 matched effects were +3.64 and +4.84 bp, the latter on 29 pairs. With equal VIX band, they were +4.04 and +4.89 bp. H02 clears the frozen practical point-estimate and uncertainty gates in the primary specification, while these sensitivities fall below 5 bp. The point estimate does not establish an unconditional risk ordering. In the reverse-direction diagnostic on the same matched pairs, adverse risk decreased by 6.97 bp for Puts below and 7.13 bp for Calls above. Directional adverse outcomes come from the same paths and are not independent corroboration.

The raw 95th-percentile Call adverse move was 23.47 SPX points below and 29.57 inside. The corresponding Put tail was 29.75 points above and 34.76 inside. Raw risk and matched effects describe different populations. H03 had 275 established and 67 initial below marks, but only six eligible paired links; H04 had 339 established and 58 initial above marks, with ten links. The matched and unmatched age contrasts do not establish incremental age information.

Layer C exact-clock cross-date matching added 249/264 pairs for H01/H02 and 21 each for H03/H04. It gave −0.82/+3.36/−0.37/+0.06 bp respectively. The respective source-date counts were 33, 35, 8 and 12, and reference-date counts were 47, 45, 10 and 9. For H01 its sign differed from Layer B and varied by chronology. Reference reuse reached six on H01. Layer C reports no confidence interval or p-value. Its deletion sensitivity removes every link incident to each date in either role and still cannot establish interchangeability of dates.

## Retests, consolidation, partial range and examples

- Outside-close retests covered 119 upper and 106 lower marks, while inward retests covered 33 and 42. The same-date age-aligned comparison indicated −2.37 bp of Put adverse excursion for upper retests and −2.41 bp of Call adverse excursion for lower retests. Requiring no interaction in the comparator gave −2.29 and −2.63 bp. Those comparisons covered 15 and 13 dates. Cross-date estimates were positive for both under the broader reference and nearer zero under the stricter reference. The apparent lower risk is reference-dependent. MR013's retest verdicts stand.
- The inherited Consolidation pattern appeared at 71/422 below and 101/472 above marks. Its same-date age-aligned adverse effect was −1.30 bp below [−3.43, +1.08] and +0.42 bp above [−1.26, +2.34]. Cross-date effects were both positive near +3.2 bp. The raw VWAP, ADD and TICK distributions differed markedly by state (for example, median TICK −130 below versus +94 above), while median VIX was similar (16.39 below, 16.32 above). These distributions describe context without establishing an incremental indicator contribution.
- With one fixed 25-minute range on both populations, raw below-minus-inside Call adverse effects were −1.72 bp on complete dates and −0.45 bp on incomplete dates. Above-minus-inside Put effects were −2.88 and −0.88 bp. The raw signs recur while the magnitude attenuates on incomplete dates. This sensitivity uses a different boundary and supplies no matched full-range inference on those 77 dates.
- The closest eligible same-state opposite-return example pair was at 10:25:10 ET on July 16 and October 15. Both were above the OR in the same age bin, with 30-minute outward returns of −1.84 and +21.27 bp. Other frozen cases include failed initial breaks, established states, consolidation on both boundaries, outside retests, a return inside and recurrent state changes. Shading on the charts marks later SPX paths.

The observable state does not show the hypothesized directional-risk reduction in the registered primary analyses. H02 points the opposite way on supported matched dates with only a modest margin over the practical threshold. Neither established-state analysis supports a claim about incremental duration. Any next comparison should improve clock-aligned support and prespecify a test of the sign reversal using separate authorization. No finding here advances a chronological signal experiment.
