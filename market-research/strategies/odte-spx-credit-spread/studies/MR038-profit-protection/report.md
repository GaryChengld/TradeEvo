# MR038 Profit Protection Experiment

**D04 did not advance.** Module support and economic progression were **INSUFFICIENT SUPPORT**. Archive and causal integrity **PASSED**. Realized downside reduction was **SUPPORTED** for the registered fallback on the reused 148 sessions. The avoided losses did not offset the profit sacrificed in either pricing scenario.

D04 preserved all 143 frozen entries (59 Put and 84 Call), the five no-trade dates, and all 49 SLR captures (34.27% precision). The disabled module reproduced 286/286 original Policy D lifecycles exactly. The enabled worker consumed one scenario and one released clock at a time. The archive remained immutable. Comparative economics were opened after the decision hashes were reproduced and committed. The original exits, marks and scenario fees were preserved at each applicable valuation, with the actual archived closing debit used for each protection exit.

## Support

| Measure | Baseline | Conservative |
| --- | ---: | ---: |
| Admissions | 143 | 143 |
| Fully assessable histories | 84 (58.74%) | 102 (71.33%) |
| Original exit before activation, with no prior disable | 28 | 77 |
| Supported activation dates | 63 | 26 |
| Protection exit dates | 14 | 4 |
| Active, original target | 42 | 21 |
| Active, original stop / deadline | 0 / 0 | 0 / 0 |
| Active, original ambiguity | 0 | 1 |
| Disabled before activation | 52 | 40 |
| Disabled after activation | 7 | 0 |
| Original unresolved | 1 | 2 |
| D04 resolved | 142 (99.30%) | 141 (98.60%) |

Full support uses the actual terminal clock and requires a supported close and original required interval history through that clock. A missing required close or interval permanently disables the additional rule. The difference between the 41 Conservative incompletely assessed histories and 40 permanent disables includes the original ambiguous event with an active module. The original unresolved counts and disable counts can overlap.

## Economics

Dollar values are per trade unless labeled as totals or per scheduled date. Drawdown is calculated on known payoffs, with the unresolved days excluded. Loss p95 uses the positive loss magnitude.

| Measure | Baseline D01 | Baseline D04 | Conservative D01 | Conservative D04 |
| --- | ---: | ---: | ---: | ---: |
| Known net, total | $1,286.15 | $1,271.55 | −$7,441.56 | −$7,498.54 |
| Resolved expectancy | $9.06 | $8.95 | −$52.78 | −$53.18 |
| Known contribution per scheduled date | $8.69 | $8.59 | −$50.28 | −$50.67 |
| Contractual schedule total | [$402.06, $1,402.06] | [$387.46, $1,387.46] | [−$9,269.09, −$7,269.09] | [−$9,326.08, −$7,326.08] |
| Win rate | 66.90% | 69.72% | 34.75% | 34.75% |
| Average win | $79.88 | $70.47 | $60.63 | $57.78 |
| Average loss | −$134.10 | −$132.67 | −$113.18 | −$112.28 |
| Break-even win rate | 62.67% | 65.31% | 65.12% | 66.02% |
| Profit Factor | 1.204 | 1.223 | 0.285 | 0.274 |
| Known maximum drawdown | $685.13 | $667.14 | $7,503.59 | $7,560.57 |
| Known realized downside, total | $6,302.81 | $5,704.71 | $10,412.58 | $10,329.91 |
| Known positive payoffs, total | $7,588.96 | $6,976.26 | $2,971.03 | $2,831.37 |
| Realized loss p95 | $195.13 | $176.77 | $165.84 | $165.84 |
| Worst realized loss | −$267.44 | −$267.44 | −$371.23 | −$371.23 |
| Stop / target / deadline / protection | 45 / 93 / 4 / 0 | 41 / 83 / 4 / 14 | 92 / 49 / 0 / 0 | 91 / 46 / 0 / 4 |
| Mean hold, minutes | 96.23 | 89.30 | 59.43 | 57.87 |
| Mean holding MAE / MFE | $64.02 / $61.76 | $60.43 / $60.58 | $87.68 / $24.28 | $87.04 / $23.95 |
| Original-stop overshoot, total | $1,245.06 | $1,115.37 | $2,257.17 | $2,238.99 |

Baseline paired value was **−$14.60 total, −$0.10/date** (nominal 95% interval [−$5.85, +$6.65], directional p = .5123). Conservative paired value was **−$56.99 total, −$0.39/date** (nominal 95% interval [−$1.89, +$1.12]). The contractual paired bounds collapse to the corresponding point value in both scenarios because all 18 changed outcomes resolve and all unchanged unknowns cancel exactly. Absolute unresolved payoffs remain open.

Protection avoided four Baseline losses totaling **$598.10** and retained **$76.76** of new positive payoff on those same four positions. Ten original target winners lost **$689.46** of positive payoff. The net positive-payoff change was **−$612.70**. In Conservative, one original stop loss shrank by **$82.67** and three original target winners sacrificed **$139.66** of profit. No changed position produced an additional realized loss relative to the original. One Conservative protection payoff remained negative. Four Baseline and one Conservative original stop were displaced, alongside ten Baseline and three Conservative target exits.

Identified downside reduction was **$4.04/date Baseline** and **$0.56/date Conservative**. Both contractual bounds are point-identified at those positive values on the frozen calendar. The nominal 95% downside intervals are [0, $8.86] and [0, $1.68], respectively. Known drawdown improved **$17.99** in Baseline and worsened **$56.99** in Conservative. The unchanged worst day and flat Conservative loss p95 limit the interpretation of the paired downside result.

## Original giveback and stability

Original D01 had 101 Baseline and 51 Conservative positions with an observed 50% gross-profit close during the original holding. Seven Baseline and one Conservative later ended at a known net loss. Two Baseline and one Conservative had complete prefix support for that transition. A 50%-qualifying close can be an original target at the same clock. D04 preserves Policy D precedence and consequently has fewer supported activations than this retrospective original-life count.

The prefix-supported original 50% census was 65 Baseline and 27 Conservative. Of these, 49 and 24 subsequently reached the original target with supported history, and 9 and 4 recorded a later supported close at zero gross profit or below. Sixty-four Baseline and 41 Conservative original paths had incomplete transition support. The giveback ledger preserves first observed and first prefix-supported clocks. Each intervention's support record includes the causal activation clock and debit, actual protection gross payoff, maximum observed gross payoff and giveback, minutes to activation and protection, and the original terminal clock and reason. These records use original holding observations through the original terminal clock.

Median activation was 35 minutes after entry in Baseline and 50 minutes in Conservative. On protection exits, median time from activation to exit was 15 and 25 minutes, and the original exit came 72.5 and 30 minutes later. Median observed peak gross, actual protection gross and paired per-position giveback were $68.84, $19.21 and $48.44 in Baseline, and $49.01, $16.34 and $31.76 in Conservative.

Baseline paired totals were +$674.86 in April–June, −$337.14 in July–September and −$352.32 in October–November. All identified Baseline downside reduction occurred in April–June. The summary artifact contains fixed month, leave-one-month-out, Put/Call, clock segment, opening-history, VIX, trailing range and initial-relative-buffer strata. These descriptions inherit the same frozen calendar and are exploratory.

## Progression gates

| Gate | Result | Evidence |
| --- | --- | --- |
| G01 Support | Fail | Both assessability rates below 90% and both intervention counts below 20. Both resolution rates passed 90%. |
| G02 Entry preservation | Pass | Exact frozen calendar, entries, directions and SLR outcomes. |
| G03 Baseline absolute | Fail | Known net and contractual schedule lower bound were positive. $8.95 expectancy fell below $10. |
| G04 Baseline relative | Fail | Mean and lower bound below $15/date, interval lower bound below zero, directional p above .05. |
| G05 Conservative | Fail | Negative paired value and contractual lower bound. Absolute net remained negative. |
| G06 Downside | Pass | Positive paired and contractual downside improvement in both scenarios for the operational fallback. |
| G07 Stability | Fail | Positive Baseline paired value in one of three inherited periods. |
| G08 Integrity | Pass | Exact disabled parity, released-clock ordering, exact identities and fees, actual supported debit, no delayed exits, unchanged archive. |

The registered fallback is fully specified for these archives. The effect of an ideally observed protection policy remains unidentified for histories with missing valuation support. Path completeness limits the observed intervention count, and repeated exploratory sessions limit external validity. The smaller MAE reflects an earlier actual modeled exit. The entry-anchored risk population did not change.

**Next research question.** Can the already-frozen MR028 Call Session Location association replicate on a separately authorized, untouched confirmation cohort? This would test the entry association without another profit-protection threshold or an alternate exit rule. No cohort access is authorized by MR038.

D01 remains the unchanged exploratory baseline. D02 failed progression, D03 remains insufficiently supported, and MR028 C02 stays frozen. Location + Momentum and Pricing and Stop Sensitivity remain closed.
