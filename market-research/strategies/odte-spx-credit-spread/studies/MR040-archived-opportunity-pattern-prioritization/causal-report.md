# MR040 historical causal classification

**Causal-only freeze verified.** The approved Revision 1 specification hash matched. MR001/MR002 metadata authenticated the exact 148 previously exposed dates, 3,552 scheduled morning marks and 7,104 side-clock records. Opening history was complete on 71 dates and incomplete on 77. The historical runner used MR015 pre-entry OHLC and causal features, MR013 causal events, and the MR020/MR028 causal tapes. It read no opportunity, economic, future-risk, sealed or confirmation files. The working tree freeze is [causal-freeze.json](causal-freeze.json).

Counts are per direction. PCS and CCS have identical causal market tags and pairs because each uses the same SPX observations and the same causal matching eligibility.

| Pattern | Assessable marks / dates | True / false / unknown | Occurrence dates | Episodes | Matched pairs / dates | Unique references / reuse |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Pullback | 3,327 / 148 | 370 / 2,957 / 225 | 121 | 329 | 119 / 81 | 113 / 6 |
| Failed Breakout | 1,704 / 71 | 75 / 1,629 / 1,848 | 47 | 75 | 5 / 5 | 5 / 0 |
| Stabilization | 3,327 / 148 | 914 / 2,413 / 225 | 146 | 735 | 406 / 136 | 350 / 56 |
| Trend Continuation | 3,327 / 148 | 176 / 3,151 / 225 | 96 | 176 | 77 / 57 | 77 / 0 |

- **Polarity.** Prior up/down counts were Pullback 180/190, Stabilization 527/387 and Trend Continuation 101/75. Pullback event direction reversed its prior move and continuation followed it. Stabilization had 475 up and 439 down latest moves. Failed Breakout had 33 upper breaks returning down and 42 lower breaks returning up.
- **Episode span.** Pullback had 291 single-mark episodes, 35 spanning five minutes and three spanning ten. Stabilization had 606 single-mark episodes, 88 spanning five minutes, 33 spanning ten, seven spanning 15 and one spanning 20. Failed Breakout and Trend Continuation were all single-mark episodes. Full censoring and timing records are in the external artifacts.
- **Clock.** True marks, in inherited segment order starting 10:00, 10:15, 10:30, 10:45, 11:00 and 11:30 ET, were Pullback 26/55/59/55/102/73, Failed Breakout 5/10/16/10/18/16, Stabilization 61/123/133/105/258/234 and Trend Continuation 10/35/21/26/46/38.
- **Overlap.** Forty-one shared clocks had two true tags, 28 Failed Breakout with Pullback and 13 Failed Breakout with Stabilization. No other overlap occurred. There were 849 shared OTHER clocks.
- **Missingness and matching.** Incomplete 30-minute history explains 225 unknowns per close-pattern family, all within the 10:00 segment. The 77 incomplete Opening Range dates explain all 1,848 Failed Breakout unknown marks. Unmatched Pullback, Stabilization and Trend Continuation counts were 251, 508 and 99 respectively, mainly outside fixed calipers. Of 70 unmatched Failed Breakouts, 54 lacked a same-boundary, same-age continuation and 16 were outside calipers.
- **Support ceilings.** Both Failed Breakout directions are below the minimum 30 pairs on 20 dates even assuming all matched outcomes are available. All other pairs have enough possible occurrences and causal matches. This establishes only a support ceiling, with eligibility and ranking left pending.

## Historical parity and independent reproduction

Reconstructed 3,552 MR020 and MR028 causal records each, including location, opening history, ranges and clock identity. Reconciled MR013/MR015 spot and opening history at 3,552 clocks, matched all 10,656 original MR006 tag evaluations against per-anchor pre-entry snapshots, and checked MR013 H02 true membership and matched event boundary, age and origin across the schedule. Causal matching was identical with reversed input order. The implementation did not change the approved source definitions, thresholds, matching or specification.

Primary run `20261208T055910Z-3b2f702358` and fresh-process reproduction `20261208T055933Z-4a99471d3f` produced identical file hashes for six artifacts. Both manifests were independently verified against the files. Paths, manifest hashes and artifact hashes are in the freeze receipt. Manifest hashes differ because the run identifiers differ.

The causal ledger is ready for separately authorized attribution. No opportunity rates, economic correspondence, Stage A final dispositions or Stage B ranking were computed.
