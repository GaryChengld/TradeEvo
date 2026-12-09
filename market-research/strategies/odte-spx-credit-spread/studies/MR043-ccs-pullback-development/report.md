# MR043 — CCS Pullback outcome evaluation

**Complete, awaiting human review. Mechanism recommendation: NONE.** The tested completed-bar rejection cleared both support floors but did not identify a better CCS opportunity phase. On the 53 frozen bearish confirmation pairs, equal-date SLR decreased by 24.80 percentage points and all three tail measures deteriorated. Positive examples and new archived opportunities remain in the record.

## Population and risk

Authenticated the approved specification and both causal manifests, and checked all nine causal artifact hashes in each run. Reconstructed the frozen causal payload and the exact earliest representative for every confirmation mark. The authorized PCV2 and MR028 receipts authenticated seven original archive files. The shared adapter verified original position/candidate IDs, classification, resolution and opportunity window membership. All 329 original episodes remain in the ledger. The 156 eligible bearish setups include 55 confirmed, 57 invalidated and 44 expired. Nine additional bearish origins were left-censored and no known-origin bearish setup was newly censored. Two confirmation marks each had a second setup. Neither alternate entered the primary comparison. All 53 representatives on 41 dates had common four-horizon support.

| Primary risk endpoint | Setup | Confirmation | Change |
| --- | ---: | ---: | ---: |
| Pooled SLR | 28/53 (52.83%) | 17/53 (32.08%) | −20.75 pp |
| Equal-date SLR | 54.88% | 30.08% | −24.80 pp |
| Pooled mean 15-minute adverse excursion | 4.41 | 9.17 | +4.76 points |
| Pooled mean 30-minute adverse excursion | 5.41 | 11.10 | +5.69 points |
| Pooled mean 60-minute adverse excursion | 6.72 | 14.90 | +8.18 points |
| Pooled mean 120-minute adverse excursion | 10.21 | 19.22 | +9.02 points |
| Pooled 60-minute p95 | 16.37 | 36.81 | +20.45 points |
| Pooled 120-minute p95 | 31.60 | 50.64 | +19.04 points |
| Equal-date strict 120-minute >30 points | 8.54% | 20.73% | +12.20 pp |

The two-sided nominal 95% circular five-session date-block interval over 2,000 draws was **[−41.67, −9.47] pp**. Seventeen pairs lost SLR, six gained SLR, 11 retained it and 19 had neither endpoint qualify. Early safety fell from 33/53 to 20/53. Delayed expansion affected 5/53 versus 3/53 overall and 5/33 versus 3/20 among early-safe observations. The smaller unconditional count coincided with fewer early-safe marks.

| Period | Marks / dates | Equal-date paired SLR change |
| --- | ---: | ---: |
| April–June | 24 / 19 | −29.82 pp |
| July–September | 22 / 16 | −21.88 pp |
| October–November | 7 / 6 | −16.67 pp |

All 156 eligible bearish tags had assessed setup SLR, 47/156 overall. At setup, 30/55 eventual confirmers were SLR versus 17/101 nonconfirmers. That selection difference is descriptive. The mirrored context had 58 confirmations on 53 distinct marks across 46 dates. Its broad pooled SLR was 41/156 at eligible origins and 20/53 at confirmation marks. It had no primary inference or progression test.

## Timing, opportunity turnover and archived economics

The 53 primary representatives had median latency of 10 minutes (IQR 5–30) and median setup-to-confirmation SPX close change of −10.54 points. The 17 confirmation SLR marks had median latency 20 minutes and move −9.95 points. The 36 non-SLR confirmations had median latency 10 minutes and move −10.78 points. At five and ten minutes, respectively, five of 14 and three of 13 confirmations were favorable. Those latency groups had markedly overlapping outcomes. The timing tables preserve exact elapsed minutes, movement, both opportunity labels, and each horizon's risk distribution. No latency or displacement threshold was selected.

Opportunity turnover below counts bearish setup occurrences, including unconfirmed setups where applicable. Original identity, distinct marks, windows or zones and dates remain in the artifact. A setup may miss its original window and gain a different one. Later-only records earn no confirmation credit.

| Population | Retained | Known missed | Missed unresolved | Known new at confirmation | New unresolved | Later-only setups |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Favorable | 8 | 13 | 32 | 5 | 2 | 4 |
| Stable robust | 1 | 0 | 0 | 2 | 0 | 0 |
| SLR | 9 | 30 | 8 | 9 | 0 | 22 |
| Stable SLR | 5 | 6 | 5 | 5 | 0 | 19 |

Of the 13 known missed favorable setup opportunities, 11 occurred in setups that later confirmed and two in setups that expired. On the 53 distinct confirmation marks, 14 were favorable on 12 dates, 22 assessed unfavorable, and 17 had no exact position. Across the 156 original eligible setup marks, favorable was 53/109 known, stable robust 1/109 known, and stable SLR 16/156. Confirmation counts were 14/36, 3/36 and 10/53 respectively.

Archived payoff per resolved candidate is shown separately by scenario. Distinct onset and confirmation positions may differ. These are archived observations, with no trading admissions or portfolio return implied.

| Bearish scope | Baseline count, pooled mean | Conservative count, pooled mean |
| --- | --- | --- |
| All eligible setup marks | 109, +$0.65 | 109, −$52.14 |
| Primary representative setup marks | 35, +$54.34 | 35, −$1.10 |
| Distinct confirmation marks | 36, −$12.08 | 36, −$69.01 |

On the 29 representatives across 23 dates with resolved archive outcomes at both clocks, equal-date confirmation-minus-setup payoff differences were −$51.81 Baseline and −$81.25 Conservative. The candidate resolution and exact absence of positions remain disclosed. The economic results are secondary correspondence.

## Counterexamples and decision

The deterministic case panel includes apparent successes, failures, retained and missed windows, an invalidation, an expiration and a censored origin. On July 2 at 11:05:10 ET, the earliest representative confirmed after 15 minutes and gained SLR with 6.36 points of 120-minute adverse excursion. April 6 at 10:50:10 retained its favorable window but lost SLR after only five minutes. On April 28 at 10:55:10 a previously favorable setup confirmed after ten minutes, after its favorable window had ended. On November 2 at 11:40:10 a five-minute confirmation lost SLR despite only 5.62 points of 120-minute excursion, illustrating failure at an earlier horizon. These cases sit within the full published ledger, including cases with no exact position and no event.

| Frozen progression gate | Result |
| --- | --- |
| At least 30 common-supported marks and 20 dates | PASS, 53 / 41 |
| At least +10 pp equal-date SLR | FAIL, −24.80 pp |
| Two-sided nominal 95% lower bound above zero | FAIL, −41.67 pp |
| Positive difference in at least two periods | FAIL, zero of three |
| At least ten favorable confirmation dates | PASS, 12 |
| 60-minute p95 increase <5 points | FAIL, +20.45 |
| 120-minute p95 increase <5 points | FAIL, +19.04 |
| Strict 120-minute >30-point increase <5 pp | FAIL, +12.20 pp |

**Next decision:** retain the negative result and advance no mechanism for targeted verification. The two anchors occur at different prices and clocks with overlapping future paths and a selected confirmation cohort. The result does not estimate a causal benefit or cost of waiting. It does not settle the value of other Pullback mechanisms. No new retention floor was applied.

## Verification and boundaries

Two independent processes authenticated both causal runs and reproduced six retrospective artifact hashes. The replica reversed archive source order and changed the hash seed. An independent audit reconciled each frozen representative and exact candidate/risk join, reproduced the date-block interval and all progression gates, and checked turnover identities and distinct counts against endpoint memberships. The first verification stopped before publication because a NumPy mean and the inherited date-level mean differed in the last binary digit. The audit was corrected to use the inherited operation for the exact comparison. No research definition, frozen reference or published outcome changed.

[Attribution receipt](attribution-receipt.json) records run manifests, archive lineage, and the exact artifact inventory. Reused historical sessions supply exploratory evidence only. No repricing, new backtest, strategy change or protected data access occurred. Prior verdicts and MR039 independence remain intact. No later study began.
