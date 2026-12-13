# IR014-A H2: the economic cost and opportunity value of C1 conflict waiting

**EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.** One targeted study on the 148 registered dates (2026-04-01 to 2026-11-24). Nothing here selects a variant, builds a policy, tunes a threshold or changes a verdict; RUN-001 and the S4 verdicts (PCMP1 to PCMP4 inconclusive, PCMP5 fail, zero primary comparisons passed) are untouched. Dollars are per one-lot spread under the frozen IRACS-ECONOMIC-0.2 rules. Specification: [specification.md](specification.md) (committed before the run). Full tables: [tables.md](tables.md).

## 1. Question and short answer

*When PCS and CCS are both admissible at the same clock, does waiting improve or degrade economic outcomes?*

**In this sample the effect of waiting has no consistent sign.** It depends on the scenario, the policy and what waiting is compared with:

- **Baseline.** Against entering immediately, C1's total is below the better of the two immediate sides for four of the five policies (V03, V11, V17, V21) and above both only for V06. Against no trade, C1 is positive for V06 (+372) and V21 (+58) and negative for V03 (−108), V11 (−16) and V17 (−139).
- **Conservative.** C1 is above both immediate sides for four of five policies (V21 is −20 below immediate PCS), but it is below no trade for all five (−251 to −1,306), and so are both immediate sides. The apparent gain from waiting is mostly that waiting trades less on a day when the average trade loses money (§4.3).
- **Where it comes from.** Same-side timing is negative in Baseline for four of five policies; the direction effect is positive for three policies in both scenarios and negative for V11 in both; the missed-opportunity term is small in Baseline (except V11) and a large positive number in Conservative. None of these signs is shared by all policies and scenarios (§4).
- **Evidence strength.** 225 policy-dates on 71 distinct dates, one regime, policies sharing dates, no multiplicity adjustment. 23 of 60 bootstrap intervals for the paired mean exclude zero, but 20 of those 23 are Conservative and 15 of those compare an arm with no trade, in a scenario where every arm is negative. No conclusion about waiting as a rule is supported.

## 2. What was done

For each of the five conflict-wait (C1) policies (V03, V06, V11, V17, V21), every supported date on which the sealed decision trace shows both sides admissible at one clock was selected **causally from the decision records alone**, before any market file was opened (digest `22184c95…50ff` in the manifest). That gives 225 policy-dates on 71 distinct dates (V03 55, V06 46, V11 68, V17 43, V21 13). 163 of them end in a later C1 entry and 62 in no entry; all are kept.

On each, four arms were priced and simulated with the frozen rules under both execution scenarios (zero-delay fills): immediate PCS and immediate CCS at the first conflict clock (from the sealed geometry), the C1 outcome, and no trade. Strikes, credit and spot come from the sealed geometry; marks, stops, targets, fees and scenario adjustments are RUN-001's.

Controls (from the manifest, commit `6e8a0ffe…`, clean tree, one run, no retry, 71 raw day files read, none after 2026-11-24):

- All 403 counterfactual and C1 entries were repriced by the Java pricer and agree with the sealed geometry premiums (806 legs, 0 mismatches).
- The C1 arm reproduces RUN-001 exactly on all 450 policy-date-scenario rows (status, reason, net bounds): 0 mismatches.
- No trade was unresolved in any arm, so every bound in this study has equal ends. The registered bounds were still computed and carried.
- Tests: 28 synthetic hand-calculated tests for the study and 6 for the data inspection; with the existing economic and diagnosis suites, 138 pass ([output](python-test-output.txt)). A mutation check detects 18 of 18 mutations ([output](mutation-check-output.txt)).

## 3. Context: what an immediate entry at a conflict clock is worth

Pooling the 155 distinct (date, first conflict clock) pairs once each (the five policies overlap):

| Scenario | Arm | Total | Mean per trade | Win % | Stop % | Median / p10 / p90 |
|---|---|---|---|---|---|---|
| Baseline | Immediate PCS | +25.83 | +0.17 | 67.7 | 32.3 | +20.78 / −53.60 / +27.35 |
| Baseline | Immediate CCS | +290.44 | +1.87 | 67.7 | 32.3 | +31.89 / −71.45 / +41.52 |
| Conservative | Immediate PCS | −4,038.75 | −26.06 | 24.5 | 75.5 | −33.62 / −46.50 / +14.78 |
| Conservative | Immediate CCS | −4,637.44 | −29.92 | 30.3 | 69.7 | −43.54 / −65.53 / +25.74 |

An immediate entry at a conflict clock earns about nothing per trade in Baseline (a median trade of +$21 to +$32 but a 10th percentile of −$54 to −$71) and loses about $26 to $30 per trade in Conservative. Every comparison below sits on top of this: in Baseline the arms are separated by a few dollars per date, in Conservative by the scenario's friction.

## 4. The five separations

Let M be the mean of the two immediate sides on a date. On a date where C1 entered side S later: timing = C1 − (immediate S) and direction = (immediate S − immediate other side) / 2; where C1 never entered: missed opportunity = 0 − M. These add exactly to C1 − M (checked in the tests and in the tables).

### 4.1 Same-side timing (C1 against entering the same side at the conflict clock)

| Policy | Baseline total (dates) | Conservative total | Baseline mean per entering date |
|---|---|---|---|
| V03 | −573.95 (43) | −67.64 | −13.35 |
| V06 | +41.32 (41) | +342.42 | +1.01 |
| V11 | −44.99 (35) | +332.70 | −1.29 |
| V17 | −345.69 (32) | −109.29 | −10.80 |
| V21 | −134.57 (12) | −54.26 | −11.21 |

The sign agrees across scenarios for four policies (negative V03, V17, V21; positive V06) and differs for V11. By wait length (Baseline), V03 is negative at every length (−8.97 at 5 minutes to −21.54 beyond 30 minutes); V06 is negative up to 30 minutes and +17.80 per date beyond (17 dates); other policies have too few dates per cell to read. In Baseline the wait changes exit outcomes: of the 43 V03 dates, 8 turned an immediate target into a stop and 2 an immediate stop into a target (tables.md, last section).

### 4.2 Direction selection (the side C1 eventually took against the other side at the conflict clock)

| Policy | Baseline total | Conservative total | C1 side better / worse than the other immediate side (Baseline; Conservative) |
|---|---|---|---|
| V03 | +309.99 | +87.96 | 27 / 16; 23 / 20 |
| V06 | +214.89 | −59.76 | 23 / 18; 21 / 20 |
| V11 | −279.01 | −246.16 | 9 / 26; 16 / 19 |
| V17 | +198.10 | +102.32 | 18 / 14; 21 / 11 |
| V21 | +70.39 | +71.63 | 6 / 6; 6 / 6 |

The direction total is positive for V03, V17 and V21 in both scenarios (on 12 to 43 dates; V21's side counts are even, 6 and 6) and negative for V11 in both: V11's later side was the worse immediate side on 26 of 35 dates in Baseline and 19 of 35 in Conservative. V11's first conflict clock is 10:00 on 66 of 68 dates. The two sides do differ: the ex-post best minus worst immediate side averages $40 to $61 per date in every policy and scenario, so the choice of side matters at the scale of a typical trade. This is a description of dispersion; it is not a rule anyone can follow (§6).

### 4.3 Missed opportunity (dates where C1 never enters, 62 of 225)

| Policy | No-entry dates | Baseline total | Baseline per date | Conservative total | Conservative per date |
|---|---|---|---|---|---|
| V03 | 12 | +17.02 | +1.42 | +312.96 | +26.08 |
| V06 | 5 | +10.60 | +2.12 | +169.53 | +33.91 |
| V11 | 33 | +228.44 | +6.92 | +957.13 | +29.00 |
| V17 | 11 | −7.64 | −0.69 | +271.59 | +24.69 |
| V21 | 1 | −1.47 | −1.47 | +3.51 | +3.51 |

A positive entry means the skipped immediate trades would have lost money on average. In Baseline the term is close to zero except V11 (+228 over 33 dates). In Conservative it is large and positive for every policy with more than a handful of dates because the average Conservative trade loses $25 to $35, so not trading is worth about that much per date. This is why C1 − M is positive in Conservative for every policy (+21 to +1,044) while C1 is below no trade for every policy: the gain is trading less, not choosing better.

### 4.4 Spread geometry and credit (description only; not attributed)

- CCS had the higher raw credit at the conflict clock on **every** policy-date (225 of 225); the mean PCS − CCS difference is −$0.13 to −$0.16 per policy. The same asymmetry appears in RUN-001's fixed 10:00 entries (V01 mean raw credit PCS 0.356, CCS 0.511).
- Waiting raised the same-side credit on average by +$0.029 to +$0.048 (raw credit; credit rose on 125 of the 163 entering dates and fell on 38) and moved the short strike by +2.5 to +7.0 points on average (entry minus conflict clock). The rank correlation between the credit change and the Baseline timing effect is positive in all five policies (+0.14 to +0.48), so dates where waiting raised the credit more tended to have better timing results. This association is described, not interpreted.
- Because the Conservative scenario's credit haircut and debit markup scale with credit and spread value, the higher-credit side (CCS) carries more scenario friction: the PCS − CCS difference in scenario adjustments is +$71 to +$363 per policy in Conservative and exactly zero in Baseline (fixed $0.025 per leg).

### 4.5 Transaction costs and missing-mark exposure

- Fees: $2 (Baseline) and $4 (Conservative) per trade. The arms differ in fees only through the number of trades; the fee line of the paired differences is zero on dates where both arms trade. The no-entry dates (62) carry no fee, which is part of the missed-opportunity term.
- Scenario adjustments: zero difference between sides in Baseline; the Conservative PCS − CCS and C1 − same-side adjustment differences are in tables.md. No arm had an unresolved trade.
- Gap exposure (resolved trades with at least one missing mark before the exit): in Baseline V03, immediate PCS earns +229.98 on its 18 gap-exposed trades against a total of +218.12, so its gap-free trades sum to −11.86; C1 earns +155.51 on 11 gap-exposed trades against a total of −108.26. The Baseline PCS − CCS difference for V03 (+158.87) is +291.63 on gap-exposed trades and −132.76 on the rest, and the same pattern holds for V06 and V17, which is consistent with the RUN-001 diagnosis (D4): Baseline sign differences between sides lean on trades whose exits were evaluated across missing marks.

## 5. Opportunity distributions and paired differences

Totals per policy and scenario are in §4 and tables.md; the per-arm distributions (trade count, win rate, stop rate, quantiles, gross profit and loss, market, adjustments, fees, friction, gap-exposed split) and all six paired differences with sign counts and block-bootstrap intervals are in tables.md. The points that matter for reading them:

- Paired comparisons use identical dates. The paired bounds pair one arm adverse with the other favourable; with no unresolved trade they collapse to the point values. The mean-per-date block bootstrap (block 5, 10,000 draws, seed 20261214) resamples dates within a policy and does not remove the overlap between policies.
- Of 60 paired comparisons (5 policies × 6 pairs × 2 scenarios), 23 have a bootstrap interval that excludes zero and 26 have a two-sided sign-test p below 0.05, with no adjustment for 60 comparisons. 20 of the 23 are Conservative, and 15 of those compare an arm with no trade, in a scenario where every arm sits below zero.
- Comparisons of C1 with an immediate side whose interval excludes zero: Baseline V21 C1 − immediate CCS (−137.48, interval −26.07 to −1.71); Conservative V03, V06 and V11 C1 − immediate CCS (+590, +736, +1,003) and V11 C1 − immediate PCS (+1,084). No Baseline comparison of C1 with an immediate side other than V21's has an interval excluding zero.
- C1 against no trade in Conservative: −31.58 to −12.87 (V03), −26.93 to −11.02 (V06), −19.16 to −5.68 (V11), −31.95 to −11.92 (V17), −35.66 to −5.88 (V21) per date. Waiting does not rescue the Conservative scenario.

## 6. Ex-post best side (NON-EXECUTABLE hindsight diagnostic)

Choosing the better immediate side after the outcome would have returned, in Baseline, +1,702 (V03), +1,408 (V06), +1,947 (V11), +1,318 (V17) and +433 (V21) against C1's −108, +372, −16, −139 and +58; in Conservative −327, −392, −198, −386 and +31 against −1,306, −955, −880, −977 and −251. This figure uses information no rule has and is reported only to size the spread between the two sides (mean best minus worst per date of $40 to $61). It must not be read as the value of a direction rule: no information available at the conflict clock is shown here to predict the better side. No direction was chosen from future outcomes anywhere in this study.

## 7. What this does and does not show

Shown: in this sample, waiting at a conflict clock was neither reliably a cost nor reliably a gain; its sign depends on the scenario and the policy; it traded less (62 of 225 policy-dates with no entry), and the largest consistent effect is the scenario's cost of trading at all.

Not shown, and not claimed: that any waiting rule, any side preference or any threshold is better; that a conflict clock should be resolved in any particular way; that results transfer to quotes, to fills, or to dates after 2026-11-24.

Limitations:

1. One period, 71 distinct dates, 148-date calendar; one regime; no confirmation sample (later dates stay reserved).
2. Model-priced with bar-close SPX and a single VIX value; the scenarios are assumptions. Stops and targets are tested at five-minute marks only (see the H5 note).
3. The policies share dates; the sign tests and bootstraps are descriptive and unadjusted.
4. The immediate arms are counterfactual: they include entries a policy's own gate might have blocked on the other side, and use the same fill rule as RUN-001. They are not policies.
5. Missing marks affect 7.9% of marks; gap-exposed trades carry a large part of the Baseline sign differences between sides.
6. Credit asymmetry between sides (CCS higher on every conflict date) is a fact of the sealed geometry and is not explained here.

## 8. H5 data availability (not executed)

See [h5-data-availability.md](h5-data-availability.md). In short: the existing five-minute candles carry high and low that lie outside open and close in about 91% of bars, so a bounded screening count of possible intrabar crossings of the stop or target is feasible without new data; it cannot resolve the order or time of a touch, the VIX during the bar, or a realizable fill. An actual H5 diagnostic needs one-minute or finer SPX bars, an intrabar VIX series and real option quotes. 7.9% of marks are unusable and one date has no VIX channel.

## 9. Events and corrections

- The first H5 inspection attempt stopped at the first VIX label that did not match `HH:MM`, wrote nothing, and its empty output directory was left in place; the tool was corrected, tested and run into a new directory. The H2 study itself ran once with no failure.
- The `mvn dependency:build-classpath` step was unavailable offline; the Java classpath was assembled from the compiled classes and the Jackson 2.19.4 jars in the local repository. The compiled adapter and pricer class hashes are identical to those recorded for RUN-001.

## 10. Artifacts

| Item | Location |
|---|---|
| Specification | [specification.md](specification.md) |
| Report and tables | this file, [tables.md](tables.md) (generated by [make_tables.py](make_tables.py)) |
| Aggregate results | [h2-results-aggregate.json](h2-results-aggregate.json) (sha256 `790ceffe…13bf6`), manifest [h2-run-manifest.json](h2-run-manifest.json) (`857acda4…8b7e`) |
| H5 | [h5-data-availability.md](h5-data-availability.md), [h5-inspection-aggregate.json](h5-inspection-aggregate.json), [h5-inspection-manifest.json](h5-inspection-manifest.json) |
| Tests and mutation check | [python-test-output.txt](python-test-output.txt), [mutation_check.py](mutation_check.py), [mutation-check-output.txt](mutation-check-output.txt) |
| External, not published | `C:\Workspaces\sharedData\IRACS\runs\IR014-A-H2-CONFLICT-WAIT-RUN-001\observations.jsonl` (per policy, date and scenario rows), `IR014-A-H5-DATA-INSPECTION-001` (empty) and `-002` |
| Code | `src/python/iracs/conflict_wait.py`, `tools/ir014a_h2_conflict_wait.py`, `tools/ir014a_h5_data_inspection.py`, tests in `tests/` |

Stopped for scientific review. IR013, IR014-B, H5 execution, any rerun, any new date, any new policy and any merge to main need the owner's authorization.
