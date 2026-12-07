# MR026 Pricing and Stop Threshold Sensitivity Decomposition

**Lower credit contributed more to the same-mark stop margin, but it did not dominate the registered lifecycle comparison.** The credit-only versus debit-only primary effects were under 1.1 percentage points on both sides, below the frozen 10-point reference. Both components were required in most identifiable original Baseline target → Conservative stop transitions. Truncation left only **139 of 5,195 positions** fully resolved under all four combinations.

## 1. Source reconciliation and four component combinations

Reconciled **148 authorized dates, 3,552 scheduled morning marks, 7,104 construction attempts, 5,195 selected positions, 10,390 original scenario lifecycles, 5,123 jointly resolved originals and 4,577 original stops**. Opening-history support was 71 complete and 77 incomplete dates. Retained **433 Put and 515 Call favorable windows**, including **86 Put and 48 Call stable robust windows**, on their exact original identities. The original position selection, raw path inventory, MR025 common marks, historical scenario outcomes and frozen book identities matched their authorized receipts. The experiment contains morning-only entries.

| Combination | Adjusted entry credit | Adjusted exit debit | Standardized fee |
|---|---|---|---:|
| S00 reference | Original Baseline | Original Baseline | $2 |
| S01 credit only | Original Conservative | Original Baseline | $2 |
| S02 debit only | Original Baseline | Original Conservative | $2 |
| S03 combined | Original Conservative | Original Conservative | $2 |

The original price factors are **1.0/1.0** and **0.8/1.2** at entry/exit, with per-spread-execution slippage **0.025/0.05** points and explicit fees **$2/$4**. Credit and debit already include the archived adjustments. Standardized S03 net is $2 above archived Conservative net at the same reproduced exit. It uses the same gross payoff and event clock. The engine applied the inherited inclusive 0.30×credit target debit, strict above-2×credit stop debit, interval ambiguity handling and real deadline priority. It used archived raw interval extrema only to certify the ambiguity predicate at an already available common mark, via inverse thresholds in the raw domain. Execution debits came from archived adjusted marks. Raw valuations after original exits were counted as inventory, without constructing any adjusted path.

## 2. Exact and contiguous support

| Population or support | Put | Call |
|---|---:|---:|
| P0 selected / P1 paired adjusted credits | 2,827 / 2,827 | 2,368 / 2,368 |
| P2 exact common adjusted observations | 2,633 (93.1%) | 2,257 (95.3%) |
| MR025 exact simultaneous marks, all L1 | 29,677 | 18,429 |
| P3 valid first uninterrupted common prefix | 2,517 (89.0%) | 2,162 (91.3%) |
| Contiguous marks, L2 and L3 | 22,999 | 14,800 |
| Median contiguous duration | 30 min | 20 min |
| Complete common prefix through 15 min | 1,836 | 1,397 |
| Complete common prefix through 30 min | 1,352 | 883 |
| P4 original both resolved | 2,779 | 2,344 |
| P5 Baseline target / P6 Baseline stop | 1,859 / 812 | 1,519 / 754 |
| P7 original Conservative stop | 1,547 | 1,464 |
| P8 original target → Conservative stop | 613 | 633 |
| P9 original deadline → Conservative stop | 104 | 68 |
| P10 all four synthetic events resolved | 52 | 87 |
| P11 at least one mixed outcome unresolved | 2,604 | 2,039 |
| P12 any supported frozen book membership, unique selected identities | 347 | 321 |

Exact common support first fell to zero on 194 Put and 111 Call identities. A further 116 Put and 95 Call identities lacked the required first mark despite later simultaneous observations. Missing intermediate adjusted marks truncated 551 Put and 393 Call prefixes. Remaining boundaries were original exits. Raw observations existed after the original Baseline exit on 2,666 Put and 2,267 Call identities and after Conservative exit on 2,737 Put and 2,321 Call. Those records cannot establish missing adjusted observations. No position was liquidated merely because its support ended.

## 3. Same-mark arithmetic and four-bit patterns

All 48,106 original MR025 marks and both same-mark aggregation estimates reproduced. The principal mean averages repeated marks within position, positions within date, then dates.

| Equal-date same-mark change, option points | Put | Call |
|---|---:|---:|
| Credit component of stop margin | +0.49851 | +0.49861 |
| Debit component of stop margin | +0.22229 | +0.23938 |
| Combined stop-margin change | +0.72080 | +0.73799 |
| Credit share of mean stop-margin difference | 69.2% | 67.6% |
| Credit-only target margin change | −0.07478 | −0.07479 |
| Debit-only target margin change | −0.22229 | −0.23938 |
| Stop-margin arithmetic interaction | 0 within floating precision | 0 within floating precision |

No supported common mark violated monotonic credit or debit ordering. The inverse comparison near floating-point boundaries guards event knownness rather than rounding a strict trigger into equality.

| S00 false and S03 true | Put exact marks | Call exact marks | Put positions at first observed combined crossing, with reference still negative | Call positions at first observed combined crossing, with reference still negative |
|---|---:|---:|---:|---:|
| Credit only sufficient | 135 | 112 | 113 | 94 |
| Debit only sufficient | 0 | 0 | 0 | 0 |
| Either component sufficient | 112 | 137 | 95 | 110 |
| Both components required | 1,111 | 1,071 | 976 | 936 |
| Total | 1,358 | 1,320 | 1,184 | 1,140 |

The first-crossing counts use the contiguous window. An additional 33 Put and 29 Call combined crossings arrived when the reference had already crossed. The exact-mark rows are repeated observations. A 69% arithmetic credit share does not imply 69% of additional stops are attributable to credit.

## 4. Primary threshold and lifecycle comparisons

Differences are **S01 credit only minus S02 debit only**, in percentage points. Intervals are nominal five-session block bootstrap intervals over all 148 calendar slots, using date-level weighting. Full-population bounds retain unknown paired events.

| Registered estimate | Put pairs | Put difference [95% interval] | Call pairs | Call difference [95% interval] |
|---|---:|---:|---:|---:|
| L2 stop crossed by 15 min, identical fully supported prefix | 1,836 | +1.07 [+0.51, +1.69] pp | 1,397 | +0.35 [+0.10, +0.66] pp |
| L2 by 15 min, both outcomes known including early event evidence | 1,904 | +0.99 [+0.48, +1.54] pp | 1,486 | +0.34 [+0.10, +0.65] pp |
| L3 first stop by 30 min, competing exits applied | 1,455 | +0.87 [+0.13, +1.92] pp | 1,047 | +0.65 [+0.17, +1.30] pp |
| L3 by 30 min on the complete common prefix | 1,352 | +1.35 [+0.17, +3.18] pp | 883 | +0.79 [+0.22, +1.50] pp |

The full equal-date L2 15-minute bounds were **[−32.13, +34.90] pp Put** and **[−35.69, +38.35] pp Call**. For L3 by 30 minutes they were **[−47.07, +50.23] pp Put** and **[−53.25, +56.73] pp Call**. All required paired-count, date-count, nominal interval and consistency checks passed in the registered supported populations. The registered date counts were 141 Put and 140 Call for L2, and 140 Put and 138 Call for L3. Both primary contrasts missed the **10 pp** practical threshold, and every full-population bound spans opposite conclusions.

Observed combined stop events show nonlinear interaction. Among all-four-known observations at 15 minutes, mean L2 event interaction was **+6.78 pp Put** and **+8.86 pp Call**. Mean L3 stop interaction by 30 minutes was **+3.35 pp Put** and **+3.79 pp Call**. Among complete 30-minute known outcomes, both components adversely shifted target incidence. In the all-four-known factorial population the two single-factor target effects relative to S00 were each **−1.22 pp Put** and **−1.91 pp Call**. An additive stop margin can therefore exhibit a joint trigger effect when both individual inputs fall short of the strict stop boundary.

### First-crossing times and competing exit support

In both credit-only and debit-only comparisons against S00, exact paired stop clocks were the **same observation** in all **33 Put** and **29 Call** paired crossings. The p25/median/p75/p90 of exact paired advancement were all zero. When credit-only crossed with no observed S00 crossing, there were **208 Put** and **204 Call** one-sided lead observations, with median lower bound zero because the combined stop usually exhausted the common clock. The corresponding debit-only counts were 95 and 110. This design does not resolve earlier crossing lead beyond that observation. Historical MR025 exactly observed earlier Conservative stops in **765 Put** and **709 Call** positions with original stops in both scenarios, through their different supported original lifecycles. Those clocks cannot serve as paired synthetic timing observations once either adjusted series ends.

Of **749 Put** supported S00 targets, S01 retained **95** at the same clock and left **654** censored, while S02 retained **100** and left **649** censored. Of **600 Call** supported S00 targets, S01 retained **190** and left **410** censored, while S02 retained **197** and left **403** censored. These absent targets remain unobserved beyond the support boundary. No supported L3 deadline exit survived the required complete prefix. No target-before-later-mechanical-stop or exact strictly later target case was present within the primary archive window. The transition and incidence artifacts retain all scenario pairs, competing-event counts, support and timing.

## 5. Original Conservative-only stops and identification

| Original target → Conservative stop | Put | Call |
|---|---:|---:|
| All original transitions | 613 | 633 |
| Original stop clock identifiable in primary support | 532 | 550 |
| Credit only sufficient | 45 | 39 |
| Debit only sufficient | 0 | 0 |
| Either sufficient | 25 | 33 |
| Both required | 462 | 478 |
| Unidentified | 81 | 83 |
| Both required, identified fraction | 86.8% | 86.9% |
| Both required, original denominator bounds | [75.4%, 88.6%] | [75.5%, 88.6%] |

Of the target transitions with an unavailable comparison, Baseline had already exited before Conservative stop observation in **21 Put** and **22 Call**. The remaining unidentified cases lacked exact primary support at the required clock. Original deadline → Conservative stop was **unidentified for all 104 Put and 68 Call**, so each component attribution class is bounded from 0% to 100% there. Across all Conservative-only original statuses, there were **735 Put and 710 Call**, including unresolved originals. **203 Put and 160 Call** remained unclassified. The corresponding all-transition both-required bounds are **[62.9%, 90.5%] Put** and **[67.3%, 89.9%] Call**. Zero debit-only identifications leaves a nonzero possible share in both original populations. No unsupported transition was removed from these denominators.

## 6. Synthetic economics and overshoot

Each row uses standardized $2 fees. Resolved means describe different support-selected subsets. Their levels cannot be compared as full-population estimates.

| Side / combination | Target | Stop | Resolved total | Censored | Unsupported | Equal-date resolved net | Median stop overshoot |
|---|---:|---:|---:|---:|---:|---:|---:|
| Put S00 | 749 | 33 | 782 | 1,735 | 310 | +$66.19 | $25.77 |
| Put S01 | 95 | 241 | 336 | 2,181 | 310 | −$52.51 | $13.00 |
| Put S02 | 100 | 128 | 228 | 2,289 | 310 | −$35.84 | $20.44 |
| Put S03 | 19 | 1,217 | 1,236 | 1,281 | 310 | −$103.53 | $15.78 |
| Call S00 | 600 | 29 | 629 | 1,533 | 206 | +$60.45 | $20.37 |
| Call S01 | 190 | 233 | 423 | 1,739 | 206 | −$41.79 | $16.10 |
| Call S02 | 197 | 139 | 336 | 1,826 | 206 | −$24.63 | $22.83 |
| Call S03 | 58 | 1,169 | 1,227 | 935 | 206 | −$100.32 | $15.52 |

S00 reproduced all **1,411** fully observable original Baseline events and S03 all **2,463** fully observable original Conservative events. Timing, reason, debit, gross and fee-adjusted net matched. Remaining original events were outside the exact primary surface or unresolved in the source archive.

| Resolved matched comparison | Put identities / equal-date net delta [95% interval] | Call identities / equal-date net delta [95% interval] |
|---|---:|---:|
| S01 − S00 | 128 / −$24.90 [−$25.15, −$24.67] | 219 / −$25.12 [−$25.32, −$24.90] |
| S02 − S00 | 133 / −$14.42 [−$18.63, −$10.56] | 226 / −$15.23 [−$19.63, −$11.28] |
| S03 − S00 | 52 / −$53.75 [−$61.12, −$46.18] | 87 / −$47.15 [−$53.51, −$40.99] |

All published S00 paired completed comparisons shared the exact exit clock. Their arithmetic differences are distinct from full realized differences in archived lifecycles with different stop times. On all-four-resolved identities the payoff interaction was zero to numerical precision. That does not imply zero event interaction in the larger common sample. The eventual modeled exit envelope on S03−S00 was **[−$660.25, +$625.92] Put** and **[−$592.66, +$623.56] Call** per candidate, conditional on an eventual valid modeled event and clipped debit. This bound cannot identify a full-population payoff. Overshoot differences also depend on which events resolve. Credit-only median overshoot fell on both sides, while Call debit-only median overshoot was higher than its supported S00 median. No scenario replaces an observed mark with a theoretical threshold fill.

## 7. Observed risk, frozen books and stability

For supported credit-induced modeled stops with another 30 minutes of observed SPX, **101/208 Put** and **72/204 Call** paths extended another ten points strictly adversely. **36/208 Put** and **42/204 Call** recovered to entry on a close. These outcomes may overlap. The observed path is shared across all four component combinations, with different supported event anchors. The underlying-response tape retains clearance, signed and peak use, stop-bar ambiguity, VIX, trailing range and post-trigger support. No synthetic option value is calculated after an exit.

| Exact frozen book | Selected original identities | All-four complete | Original Conservative-only stops identified as credit only / debit only / either / both | Original Conservative-only unidentified |
|---|---:|---:|---:|---:|
| MR019-S01 replay of MR017 E01 | 109 | 1 | 2 / 0 / 1 / 19 | 8 |
| MR021 Put E01 | 87 | 0 | 1 / 0 / 2 / 20 | 8 |
| MR024 E01 | 123 | 4 | 1 / 0 / 1 / 30 | 10 |
| MR024 A | 144 | 6 | 2 / 0 / 1 / 29 | 7 |
| MR024 B | 75 | 4 | 1 / 0 / 1 / 13 | 3 |

The exact MR021 Call book and all applicable controls are in the frozen-book output. MR024 E01 retains **122 resolved Baseline**, **47 Baseline stops**, **89 Conservative stops**, expectancy **−$4.51 Baseline / −$68.17 Conservative** and verdict **V03**. For its 42 additional Conservative stops, 32 could be attributed and 10 remain unknown. Both-required bounds are **[71.4%, 95.2%]** across all 42. Four all-scenario complete histories cannot account for E01’s original full chronological economic deterioration.

Known 15-minute crossing effects favored credit over debit by April–June, July–September and October–November on Put (**+0.64 / +1.33 / +1.27 pp**) and by the first two intervals on Call (**+0.13 / +0.70 / 0.00 pp**). Known 30-minute L3 differences were **+0.20 / +1.86 / 0.00 pp Put** and **+0.57 / +0.28 / +1.58 pp Call**. This was not practical dominance. Monthly, leave-one-month-out, morning core/extension, six segments, opening completeness, prior feasibility, entry-credit, range, initial buffer and VIX strata retain their knownness and censoring denominators in the analysis data. No strata were selected as new trading conditions.

## 8. Limitations, evidence and one next question

The supported claims are **arithmetic decomposition**, **small observed threshold and truncated lifecycle effects** and **partial identification of original transitions**. They are model-sensitive. Actual executable valuation and live trading profitability remain outside this design. Exit-dependent missingness is informative. Inherited historical per-symbol capture timing and modeled valuation tolerances remain unverified. No code repriced a raw mark or extended an adjusted path, and exact underlying five-minute OHLC cannot order intrabar price movement or establish fills. Prior warning, admission and policy verdicts remain in force.

**One recommended next research question.** Would a separately authorized fixed-geometry valuation-path reconstruction narrow the lifecycle identification bounds enough to distinguish credit-only, debit-only and joint stop effects, particularly for original deadline-to-stop transitions? MR026 performed no reconstruction beyond its frozen adjusted archive. Work ends with this sensitivity study.

[Evidence register](evidence-register.md) · [Verification, schemas and artifacts](verification.md)
