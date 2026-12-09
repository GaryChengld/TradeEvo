# MR043 closure and existing onset evidence

**CLOSED. Official mechanism recommendation: NONE.** The owner accepted the [completed MR043 report](report.md). The completed-bar rejection failed the approved SLR, interval, chronological and tail-risk gates. The confirmation definition, published negative findings, counterexamples and verification records are preserved. The selected two-clock comparison did not identify a causal effect of waiting. The original onset evidence is reviewed below on its own terms.

## Preserved records

| Record | SHA-256 |
| --- | --- |
| [Approved specification](specification.md) | `86681c050a2c83105323e43caedcc917c23a8b82768bf8e54a399027abf358a0` |
| [Causal freeze](causal-freeze.json) | `e74512bf49ade9470800ca1f517bcc70d3ebae70bd442205d8da84d3bede07b8` |
| [Attribution receipt](attribution-receipt.json) | `b7273a49bc188ea84cb14a9c963be8ce0d893fa93c11cfcaaedc93417892333b` |

The receipts preserve the causal and retrospective run IDs, manifest hashes and all artifact identities. Both accepted retrospective manifests and all six artifact hashes for each run were rechecked. Review used the published report and the existing `absolute_by_polarity["-1"]["onset"]` and lifecycle summary fields in `evaluation.json`. No historical regrouping or outcome calculations were run.

## All 156 eligible bearish onsets

The cohort spans 90 dates. All 156 marks have complete four-horizon market-risk support. PCV2 supplied 109 exact positions on 69 supporting dates. Both scenarios resolved all 109 positions. The remaining 47 onsets have no exact PCV2 position and have unknown favorable and stable robust membership.

| Existing population | Positive / assessed | Pooled | Equal-date, nominal 95% interval | Supporting dates |
| --- | ---: | ---: | --- | ---: |
| Favorable | 53 / 109 | 48.62% | 45.29% [34.47%, 56.62%] | 69 |
| Stable robust | 1 / 109 | 0.92% | 0.36% [0.00%, 1.19%] | 69 |
| SLR | 47 / 156 | 30.13% | 32.02% [22.47%, 42.45%] | 90 |
| Stable SLR | 16 / 156 | 10.26% | 11.85% [6.01%, 18.52%] | 90 |

Supporting dates have assessed marks. They include dates without positive outcomes. The single stable robust onset is on one distinct date. The summaries do not publish distinct positive dates for full-cohort favorable, SLR and stable SLR membership. The 12 favorable confirmation dates and MR040's 68 favorable dates for the broader Call Pullback tag have different scopes.

| Outcome | Existing full-cohort result |
| --- | --- |
| Baseline, pooled / equal-date payoff | +$0.65 / −$8.63 per resolved candidate |
| Conservative, pooled / equal-date payoff | −$52.14 / −$54.98 per resolved candidate |
| Mean adverse excursion, 15 / 30 / 60 / 120 min | 8.20 / 11.09 / 15.06 / 19.86 SPX points |
| 60 / 120 min pooled p95 | 39.87 / 50.67 SPX points |
| Strict 120 min above 30 points, pooled / equal-date | 25.00% / 24.07% |
| Delayed expansion among early-safe marks | 26.56% pooled among 64 assessed early-safe marks |

Causal setup coverage was 63/63/30 in April–June, July–September and October–November. The existing outcome-period table concerns the 53 selected confirmation pairs. A period breakdown of favorable, stable robust, SLR, stable SLR, tails and archived payoff for all 156 onset marks remains unpublished. The positive MR040 matched favorable correspondence in all three periods belongs to the broader CCS Pullback tag.

## Retrospective selection

| Later status | Setups | Onset favorable | Onset SLR | Onset pooled Baseline / Conservative |
| --- | ---: | ---: | ---: | --- |
| Confirmed | 55 | 30 / 36 assessed | 30 / 55 | +$55.27 / +$0.80 |
| Invalidated | 57 | Unpublished separately | Unpublished separately | Unpublished separately |
| Expired | 44 | Unpublished separately | Unpublished separately | Unpublished separately |
| Invalidated and expired combined | 101 | 23 / 73 assessed | 17 / 101 | −$26.28 / −$78.25 |

These outcome summaries condition on a lifecycle that was still in the future at onset. Pooling all eligible origins is the relevant starting point for an entry research decision. The published results give a substantially weaker picture for that population than for the eventual confirmers. Future lifecycle status is ineligible as an entry condition.

## Recommended development decision

**C — Defer CCS Pullback development and move the next allocation to a different pattern candidate, subject to separate human authorization.** The existing evidence does not justify a Track A onset strategy. The slight pooled Baseline gain changes sign with equal-date weighting, Conservative correspondence is negative under both weightings, stable robust support is one mark and longer-horizon adverse risk is material. The original tag may still have research value. The decision does not make extra confirmation a prerequisite for a credit spread opportunity.

If the owner later wishes to resolve the archival gaps before revisiting this allocation, a bounded archival diagnostic is to publish one descriptive table from the existing frozen 156 endpoint identities and original archive membership. It would show unique positive dates, three-period outcome support and payoff/risk summaries, and separate invalidated from expired for diagnosis. No threshold changes, additional data, survivor-based selection, new matched experiment or strategy simulation are needed for that narrowly scoped diagnostic. It was neither executed nor selected as the next research priority here.

MR043 is closed. MR044 has not begun. MR039 remains independent and all earlier verdicts are preserved.
