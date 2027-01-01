# V002 r5 — VIX-Q1 corrected historical evaluation

Publication-safe engineering report. Run `v002-r5-vix-q1-exploratory-001`,
classification `CORRECTED_EXPLORATORY_HISTORICAL_MODEL_EVALUATION`.

V002 is **not** scientifically validated by this run. RA-01 scientific impact stays open, and Experiment A is not
accepted or re-evaluated here. All results are MODEL-priced with simulated execution.

Withheld from this report: raw market values, times and per-session amounts of the affected sessions, private policy
text, local system detail, and the evidence packages.

## 1. Owner authorization

The Owner authorized this work package: retention verification, minimal launcher changes and their verification, one
corrected 148-session four-variant evaluation, reconciliation, research evidence and publication. Corrected
Experiment A, Experiment B, V003, further evidence deletion, adoption, trading and merge were not authorized and
were not performed.

## 2. Frozen source identities

| Item | Commit |
|---|---|
| V002 r5 specification | `ceabb539e313e7a03694e6b6f98583b9df845628` |
| VIX-Q1 input policy | `8c911d9dcd20d2e318509455a610314e11d62421` |
| Accepted VIX-Q1 implementation | `ba2c4544eccbb196833727cdde78552213f40144` |
| Previous publication (baseline) | `1a93dab5c795c1fd06cd7ed58aace2937db65544` |
| Original V002 execution source | `ecbdd58f55d1d30b62913edba080d41fbf03f9a2` |
| **Execution source of this run** | `65296e20c07904f2c25bff600dd4f6dbe1fb84ce` |

## 3. Previous engineering acceptance

The Coordinator accepted the VIX-Q1 implementation with historical strategy fidelity pending. The validator was not
changed: its source file is identical to the accepted one, and the only production files changed since are the
launcher and the new storage class.

## 4. Launcher changes

- A dedicated authorization runs the corrected evaluation, under one fixed run identity. The earlier backtest and
  preflight authorizations do not run it, and it authorizes nothing else. VIX-Q1 is still not a default.
- The output directory is created new, NTFS-compressed and checked before anything is written into it.
- A storage budget (estimated peak plus a 20 GB reserve) is required to start. Free space is checked before every
  session-variant, logged after it, and a projected breach stops the run.
- A stopped run records its boundary, writes no completion record and is never resumed.
- The ledger-only path keeps its earlier behavior and outputs.

## 5. Controlled verification

Java results are for the execution source. The pre-execution Python run skipped 19 end-to-end tests that need the
built application; they ran and passed in the final run.

| Check | Result |
|---|---|
| Java tests | 1,168 passed, 0 failures (1,151 earlier tests plus 17 new) |
| VIX-Q1 acceptance examples | 51 of 51 passed; no expected result changed |
| Python tests | 1,553 run, 0 failures, 2 skipped (final tree, module by module) |
| Packaged launcher, seven wrong launches | all refused, no output created |

The seven were: earlier backtest authorization, preflight authorization, missing authorization, unknown policy, other
source commit, other run identity, and the new authorization without the policy. Dirty source, existing output,
wrong population, compression failure, insufficient budget and the runtime storage stop are covered by tests with
controlled fixtures. A synthetic one-session test drives the real execution loop.

## 6. Original evidence retention event

Before this work, 572 Experiment A journals (143 sessions in each of four arms) were deleted on Owner instruction to
free storage. The deletion record lists exactly those files; the 20 remaining journals are the five affected sessions
in four arms, at their recorded sizes. No checksum of those 20 existed beforehand; one was recorded now. Every
original file with a previously recorded checksum matched, and every evidence archive was readable.

| Measure | State |
|---|---|
| Retained evidence integrity | verified where a prior checksum exists |
| Original evidence completeness | **incomplete** |
| Original journal completeness | **incomplete**: the deleted Experiment A journals, and the original V002 run's journals, which are absent from its folder (cause not established) |

This is an evidence retention event. No economic result was modified and no journal was reconstructed.

**Deviation:** the work order requires this verification before the corrected run is created. Before launch only the
original run's checksums and the record's readability had been checked; the full verification ran while the run was in
progress. It found no discrepancy.

## 7. Physical storage assessment

Only the physical disk was counted; virtual Linux storage was not used. Free space before the run was 139.0 GB
against a required 134 GB (114 GB estimated peak plus 20 GB reserve), a margin of 5 GB.

## 8. Compression verification

Compression was verified on the new directory and on a child directory and file before any output was written. The
observed ratio held at about 4.0 to 1 throughout.

## 9. Historical preflight

Passed on the execution source, without strategy execution. Strategy identities, population hash, variants,
configuration, fees and MODEL parameters equal the original run's manifest; 148 archive pins and the quality ledger
hash match.

| Population | Count |
|---|---|
| Sessions (present / missing / closed) | 148 / 17 / 73 |
| Source rows / numeric / missing | 12,221 / 11,935 / 286 |
| Excluded by the quality ledger | 24 |
| Into the validator / rejected / accepted | 11,911 / 5 / 11,906 |
| Affected / unaffected sessions | 5 / 143 |

Affected: 2026-04-06, 2026-05-04, 2026-06-10, 2026-06-16, 2026-06-29. All counts equal the accepted targets.

## 10. Actual historical execution

One sequential execution from the clean committed runtime, 2026-12-22 22:24 to 2026-12-23 04:58 (local), 6 h 33 min,
exit status 0, no errors on the error stream. It was not repeated or resumed.

## 11. Population coverage

148 sessions × 4 variants (`EP_H1`, `EP_H2`, `EP_H3`, `E0_H`) = 592 of 592 session-variants, all completed, none
missing or duplicated; the 73 closed and 17 missing-source dates are recorded as in the original.

## 12. Runtime and storage usage

Peak process memory 0.73 GB. Run output about 370 GB logical and 92.8 GB allocated at completion of execution. Free
space fell from 139.0 GB to a minimum of 35.6 GB, which includes other use of the disk and stayed above the reserve.

## 13. Engineering reconciliation

Entry attempts, closing orders, filled orders, fill legs, positions, closures, settlements and no-trade records are
equal between the original and corrected runs for every variant. Filled quantities reconcile to fills; no residual
exposure is left unsettled; fees reconcile; there are no accounting integrity discrepancies.

| Corrected run | EP_H1 | EP_H2 | EP_H3 | E0_H |
|---|---|---|---|---|
| Entry attempts | 6 | 6 | 6 | 168 |
| Positions | 6 | 6 | 6 | 143 |
| No-trade sessions | 142 | 142 | 142 | 5 |
| Settled positions | 0 | 0 | 0 | 1 |

## 14. Original-versus-corrected comparison

Records were joined by session date and variant, and decisions by their nominal time, against the original run's
retained session and decision records. Values compare exactly, with no tolerance. Excluded: run identifiers and the
execution source commit.

One field needed a rule that was not anticipated: a listing's strike list is a set, and its serialization order
differs on every JVM launch. It is compared sorted by value. Compared as written, 412 of 572 unaffected records match
and the other 160 differ only in that order.

The comparison tool was corrected twice after the execution (the set ordering above, and an order-to-fill check that
compared a quantity map with a flag). Execution source and results did not change.

## 15. Unaffected-session equivalence

**572 of 572 session-variant records of the 143 unaffected sessions are identical**, over 42,032 decision records in
total across both groups. MODEL preparation evidence (snapshot times and the VIX observation each used) and coverage
records also match for all 572, compared against the Experiment A control's ledger-only preparation.

Not assessable: journal-level records and MODEL mark values of those sessions.

## 16. Affected-session differences

| Observable difference | Scope |
|---|---|
| Direct VIX input, downstream MODEL input, listing universe | all five sessions |
| Strategy state | all 20 records |
| Entry and contract selection | none |
| Exit and accounting | `E0_H` on 2026-06-16 and 2026-06-29 only |

On those two sessions the original loss-type exits do not occur and the positions close as harvests. The other
affected sessions keep their outcomes although their marks, listings or states differ. These are observed
differences; this report asserts no economic cause.

## 17. Aggregate metrics

Recomputed over the complete corrected population with the original definitions. `EP_H1`, `EP_H2` and `EP_H3` results
are unchanged.

| E-0/H (MODEL, USD) | Original | Corrected |
|---|---|---|
| Trades | 143 | 143 |
| Gross P&L | −183.69 | 570.77 |
| Known fees | 855.00 | 855.00 |
| Known-fee-adjusted P&L | −1,038.69 | −284.23 |
| Expectancy | −7.26 | −1.99 |
| Wins / losses | 63 / 80 | 65 / 78 |
| Profit factor | 0.81 | 0.94 |
| Maximum realized drawdown | 1,774.21 | 1,227.90 |
| Worst trade | −349.08 | −138.09 |
| Sum of worst 5% of trades | −1,371.39 | −985.97 |

| Unchanged variants | EP_H1 | EP_H2 | EP_H3 |
|---|---|---|---|
| Trades | 6 | 6 | 6 |
| Gross P&L | 127.98 | 127.98 | 123.58 |
| Known-fee-adjusted P&L | 91.98 | 91.98 | 87.58 |

`E0_H` remains negative after known fees. Complete net is unavailable for it in both runs.

## 18. Assessability limitations

Settlement charges are unknown. VIX availability (stored label plus 90 seconds) is unverified. MODEL marks and
simulated fills are not executable market evidence. VIX-Q1 limits were chosen on this same data. The difference in
`E0_H` comes from two sessions and supports no estimate of a general data-quality effect. Missing original evidence is
listed in section 6.

## 19. Research handoff package

A private package holds the manifests, corrected and original result tables, equivalence and affected-session
comparisons, qualification counts, retention summary, execution and storage records, Experiment A readiness facts,
derivation tools, data dictionary, reproduction instructions and checksums. Its members were verified against its
manifest. Journals are not duplicated in it; all 592 corrected-run journals are retained, with checksums recorded.

## 20. Corrected Experiment A readiness

Not executed. `E0_H` entries and contracts are identical in all 148 sessions; two control exits and the control totals
changed, so the frozen protocol's fixed control totals no longer apply. Treatment records of the 143 unaffected
sessions are candidates for reuse only under an approved reconciliation contract; all treatments on the five affected
sessions would need re-execution. The launcher would need VIX-Q1 support, session targeting, its own authorization and
new control expectations. Estimated storage: about 6 GB for the five-session treatments, about 76 GB for all
treatments, about 100 GB with a control replay. Scope is not decided here.

## 21. Remaining blockers and limitations

- Coordinator and Research Agent review is pending.
- Corrected Experiment A needs a protocol decision, authorization and launcher work; a full execution also needs more
  storage than is free.
- Original journal evidence is incomplete and will stay so.
- Repeat-run determinism of the Experiment A treatment arms remains unestablished.
