# MR041 historical causal verification

**Stopped before outcome attachment with insufficient comparable support.** The approved comparison produced one pair on one date. The required floors are 50 pairs and 30 dates. No polarity or hypothesis conclusion follows from this support failure.

## Source and onset reconciliation

The approved specification and implementation hashes matched. The MR001/MR002 lineage authenticated 148 exposed dates and the exact 3,552 Call morning marks. There were 71 complete and 77 incomplete opening histories. Both MR040 causal manifests and their six frozen artifacts authenticated. All 3,552 MR041 Stabilization classes and prior signs matched MR040. MR015 supplied verified pre-entry bars and independently stored Stabilization values and numeric prior movement, with 3,327 exact supported numeric comparisons. Location, trailing ranges, morning segment and opening-history status matched the MR028 causal tape at all 3,552 marks.

| Causal item | Result |
| --- | ---: |
| TRUE / FALSE / UNKNOWN | 914 / 2,413 / 225 |
| Fresh onsets / dates | 534 / 145 |
| Upward-prior onsets / dates | 304 / 119 |
| Downward-prior onsets / dates | 230 / 116 |
| Censored origins / dates | 38 / 38 |
| Other uninterrupted TRUE marks | 342 |
| Uninterrupted polarity transitions | 1, downward to upward |

Censored origins split 19/19 by prior polarity. All 225 unknown marks occurred in the 10:00–10:15 segment. Episodes ended with an observed FALSE on 535 runs and the session boundary on 37. The single polarity transition did not generate a new onset.

## Causal matching

| Slice | Upward onsets | Downward onsets | Pairs |
| --- | ---: | ---: | ---: |
| 10:00–10:15 | 8 | 7 | 0 |
| 10:15–10:30 | 45 | 33 | 0 |
| 10:30–10:45 | 45 | 31 | 0 |
| 10:45–11:00 | 39 | 30 | 0 |
| 11:00–11:30 | 91 | 65 | 1 |
| 11:30–12:00 | 76 | 64 | 0 |
| April–June | 120 | 74 | 0 |
| July–September | 115 | 106 | 0 |
| October–November | 69 | 50 | 1 |
| Complete opening | 150 | 129 | 0 |
| Incomplete opening | 154 | 101 | 1 |

All 230 downward onsets had complete controls. Only one was compatible with an upward onset. Of the 303 unmatched upward onsets, 282 had no downward onset in the same date and segment, and 21 had references outside the fixed calipers. Reference reuse was zero. The single November 23 pair had the upward onset at 11:25:10 and downward onset at 11:15:10 ET. The signed upward-minus-downward gaps were +0.02575 Location, −4.64 SPX points for the 15-minute range, 0 for the 30-minute range and −0.72135 bp for prior move magnitude. A single pair cannot establish balance across the onset population.

Independent enumeration reproduced the compatible reference set, selected identities and exact gaps. Reversing causal inputs preserved the result. Two fresh processes produced byte-identical hashes for all eight deterministic artifacts. [Causal freeze and artifact identities](causal-freeze.json)

The approved definitions, thresholds and matching rules were unchanged. The comparison remains stopped. No future-risk records, opportunity labels or economic records were opened. No SLR label or adverse risk was calculated. No conclusion about the research hypothesis or Stabilization overall follows. The approved comparison is not ready for risk evaluation. MR039 independence and all earlier verdicts are preserved.
