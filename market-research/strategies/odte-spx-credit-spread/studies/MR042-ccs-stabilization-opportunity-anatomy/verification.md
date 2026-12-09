# MR042 implementation and synthetic verification

The owner approved Revision 0 and all three design decisions. The local [approved specification](specification.md) was frozen before implementation with SHA-256 `71e4617fdeed25201a9eb11d2f2f4f1b671900292f59bf4701a3b88dbb206c51`. No Git publication was authorized.

## Implementation

- `stabilization_anatomy_causal.py` reconciles the frozen MR040 and MR041 Call calendar, marks, onsets, runs, episodes and transitions. It builds the three OHLC histories using observation and availability clocks, and freezes the causal payload and case rules without loading outcomes.
- `stabilization_anatomy_sources.py` decodes the MR041 causal wire records, checks parent identities, and separates causal projection from the callback that supplies authenticated PCV2 and MR028 inputs. The retrospective entry point checks the expected causal hash before invoking that callback.
- `stabilization_anatomy_outcomes.py` preserves archived classes, position and scenario IDs, four separate population memberships, joint A–D groups, partial-known SLR failures, complete-path support and unknowns. It emits scheduled-date, equal-date and pooled summaries with inherited descriptive blocks.
- `stabilization_anatomy_timing.py` accounts for exact members, censored bounds, fresh anchors, later overlap in the same uninterrupted run and proximity-only records. It retains MR040 episode identities alongside MR041 run identities. A later overlap cannot earn anchor credit.
- `stabilization_anatomy_report.py` reports full-cohort path support, selects cases by the approved hash rule, renders causal OHLC and retrospective labels in separate panels, and summarizes counterexamples and recurrence for one analyst-supplied mechanism. It adds no pattern classifier.
- `test_mr042_stabilization_anatomy.py` supplies the synthetic fixtures. Reused code includes MR040 archive validation and coverage counters, MR041 onset and run reconstruction for parity, MR028 label and path checks, and the inherited circular date-block weights.

## Verification and corrections

All 412 Track B tests passed, including twelve focused MR042 synthetic tests. The fixture uses three synthetic mornings, 72 scheduled marks and six fresh onsets. Assertions cover exact availability, missing slots, censored boundaries, episode and run identities, exact archive membership, joint denominators, no archive callback before freeze verification, partial-known SLR, original candidate IDs, block support, deterministic cases, charts and counterexamples.

Two independent Python processes reproduced the following. The second used reversed source records and another Python hash seed.

| Synthetic artifact | SHA-256 |
| --- | --- |
| Causal artifact | `bc0d5b3fc6782ba5b0f9b3f5601587d17d66f55c0a3a2468835721e41779a542` |
| Frozen causal payload and case rules | `571ba6f63abe7e9671965f0e770ba257537de6c1ecca696aee360d34b914eef4` |
| Retrospective result | `4d7e58b177dc9eba40a245b926f06edc6778d792170e37148f9cdd435f41fba7` |
| Case HTML | `18c7d4003ff0167f62d6576f1169d909144645118a336d8e00638fc45b79e813` |

The initial fixture placed its intended post-expiration example outside the approved proximity band. The fixture was corrected without changing the band. A causal isolation assertion was tightened to look for an attached row field, since the approved frozen case rules legitimately name the joint-group categories. Window recognition was then tied to the uninterrupted MR041 run so that a known polarity change could not create a fresh onset. The corresponding regression test preserves both episode identities. The frozen specification was unchanged.

## Scope and readiness

Tests exercise supplied synthetic records, including the archived wire types and shared archive validators. Historical source parity, complete historical price-view support and the real PCV2/MR028 join are unverified. A separately authorized historical causal stage must authenticate and supply the exact date-local SPX grids and parent receipts, then independently reproduce and freeze the causal artifacts. A separately authorized retrospective stage can then supply the original outcome archives. Case charts supplement the cohort tables. No mechanism has been selected.

No historical outcomes, protected sessions, option prices or payoff evaluations were accessed or generated. MR040's recommendation remains NONE, MR041 remains closed and untested, and MR039 remains independent.
