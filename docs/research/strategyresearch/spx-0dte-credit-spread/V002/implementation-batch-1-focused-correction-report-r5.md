# V002 r5 O1 Batch 1 focused correction

**Coordinator review requested · partial engineering checkpoint · no verification execution.**

Starting source checkpoint: `ff421c8e95564eb468cf89b526f05bee765dc5ec`.

Frozen specification: `ceabb539e313e7a03694e6b6f98583b9df845628`. Separate supplement V002-r5-S1: `ec7187825dc77f9589b3acddac7dadff3e807a33` (V002-SUPP-001). The Owner-authorized diagnostic-only tolerance and frozen parameters are preserved. E02-07 remains implemented at source level.

## CR21–CR26

| Finding | Disposition | Source evidence and outstanding work |
| --- | --- | --- |
| CR21 | Confirmed; detection and evidence implemented; recovery policy unresolved | `V002Session.advanceTo/AdvanceEvidence/WindowAttempt` captures attempted window, failure stage, progress and actual journal/session/forward/lifecycle state; paired receipt records constructed before append; `ForwardObservations.receive` validates the whole window before mutation. Shared `V001Session.partialLifecycleEvidence` captures available in-memory execution and ledger evidence. `ControlledRun.DriverFailure` retains cursor and receipt collection evidence. No automatic recovery, rollback, retry or new order policy. |
| CR22 | Confirmed; safe capture strengthened; lossless limitations retained | `RecordedPayload`: explicit trusted owner review, restricted generic fill trust, recursive containers, identity-keyed maps/sets, incompatible array types and cyclic references represented explicitly. Opaque detached provider representations are not lossless native capture. |
| CR23 | Confirmed; decoder and storage correction implemented within current scope | `V002Journal.StoredRecord/readInput/read` has explicit direct decoder allowlist and ordinal validation. `JournalMapEvidence` preserves structured known domain map keys alongside existing JSON representations. Controlled save/read source prepared. Full polymorphic and complex domain reconstruction still depends on explicit decoders and E-06. |
| CR24 | Source review supported; causal check strengthened | `RetracementDiagnostics.validAt` checks actual recorded bar status and visibility at the supplied cutoff. Normal R5 binding remains entry-decision anchored. Existing supplemental source has late-VALID, delayed entry, 15:50 and isolation cases. No additional check is scheduled. |
| CR25 | Confirmed; census distinction implemented | `V002Session.InputCensus` and `AdvanceEvidence` distinguish attempted receipt count, journaled ingress, recognized payloads, complete native identity counts, unidentified receipts, separately represented archive rows and last-check selected/valid inputs. Unique identities are not a claim of attestation, eligibility or exposure. |
| CR26 | Confirmed; actual transition recording implemented | `V001Session.transitionTo/LifecycleAudit` retains ordered transitions under each shared causal callback. `V002Session.ExitStart/AccountingChange/PostExitPath` associates actual exit transition, lifecycle ordinal and terminal outcome. Failed callbacks retain partial in-memory evidence rather than asserting a completed outcome. |

### CR21 interrupted-application boundary and escalation

The existing processing call has multiple independent mutation boundaries: attempt and receipt append, session acceptance sequence and history projection, forward observation accumulation, shared lifecycle receipt queue and event application, external submit/cancel callbacks, final-market projection, fee association, census, and completion watermark. The controlled driver additionally advances its input cursor and existing simulator before invoking the session.

The correction preserves original exception propagation and captures evidence available at the failing stage, including the completed watermarks, earlier incomplete attempt identity where available, pending shared transitions and partial in-memory ledger. A failed post-preflight call may already have applied input, state or external execution effects. The last completed watermark is not evidence of rollback. If recording itself fails, the in-memory failure record is exposed where construction succeeds; fatal process or VM failures are outside this guarantee.

**Coordinator decision required before defining post-failure recovery.** The frozen contract supplies no general policy establishing whether or how an interrupted session may resume, be retried, be abandoned or have external orders reconciled following partial application. No such policy is introduced here. Unaffected source work has continued.

## Category A reassessment

| Item | Source status | Remaining work or source evidence |
| --- | --- | --- |
| E01-01 | Partial | Source-specific input and rejected-window evidence strengthened; pre-envelope adapter and actual provider coverage pending. |
| E01-02 | Source complete | Prior constructed-window rejection plus interrupted-application evidence. Runtime recovery disposition remains separate. |
| E01-03 | Source complete | Prior fixed sample and member-history linkage retained. |
| E01-04 | Source complete | Receipt, attempt, timer, designation and lifecycle identity linkage retained. |
| E01-05 | Partial | Archive record identity remains separate from modeled receipt; full variant concordance pending. |
| E01-07 | Partial | Structured map evidence, ordinal and direct-type retrieval; complex nested domain decoders and lossless opaque capture pending. |
| E02-01 | Partial | Explicit input census distinctions and last-check statistics; full quality summaries pending. |
| E02-02 | Partial | Existing member and source notices preserved; complete ADD/SPY quality classifications pending. |
| E02-03 | Partial | Actual selected/valid last-check counts distinguished from native identity and receipt counts; complete per-side diagnostic mapping pending. |
| E02-04 | Source complete | Existing actual attempt lifecycle event representation retained. |
| E02-05 | Partial | Prior candidate and gate trace retained; exhaustive listing and failure trace pending. |
| E02-06 | Partial | S1 causal eligibility reviewed; full structural and VIX diagnostic history pending. |
| E02-08 | Source complete | Actual late check and final-market diagnostic source retained. |
| E02-09 | Source complete | Ordered actual shared exit transitions and post-exit finalized market path with closure association for completed calls. |
| E03-01 | Partial | Causal transition and failure evidence improved; complete corrective chain and external failure policy unresolved. |
| E03-02 | Source complete | Ordered execution and timer identities, plus exact state transitions within callback. |
| E03-03 | Partial | Actual shared transitions and ledger retained; intermediate ledger and rare allowance paths remain. |
| E03-04 | Partial | Existing reported per-fill association retained; correction semantics and terminal provider costs remain unverified. |
| E03-05 | Partial | Actual terminal state and ledger associations improved; full correction/supersession verification remains. |
| E03-06 | Partial | New controlled source cases prepared; remaining original lifecycle cases pending. |

Category A source-complete: **7/20**. Partial: **13/20**. Source completeness is a mechanism-level assessment only. E-01, E-02, E-03 and E-04 remain partial. E-05 and E-06 remain deferred. All seven O1 work packages remain partial.

## R1–R11

| Requirement | Status |
| --- | --- |
| R1 | Partial; receipt, malformed envelope, captured raw graph and archive evidence |
| R2 | Partial; ordered receipt pairs, attempts and interrupted-application evidence |
| R3 | Source present; existing timer identity links |
| R4 | Source present; actual provider designation qualification pending |
| R5 | Partial; existing decision snapshot, S1 causal check and lifecycle-linked post-exit evidence |
| R6 | Partial; frozen/supplement identity retained, actual mode configuration binding pending |
| R7 | Partial; stored structured valuation key evidence; actual typed reconstruction deferred |
| R8 | Partial; actual execution causes and interrupted-lifecycle evidence |
| R9 | Partial; ordered state transitions and partial/terminal ledger evidence |
| R10 | Partial; terminal closure association and supplied settlement evidence |
| R11 | Partial; session context and separate receipt, identity and selected-input census |

## Stored representation scope

Direct typed-read support is explicitly limited to the concrete record shapes listed in `V002Journal.DIRECT_DECODERS`: strategy/supplement identity, native-key and reading metadata, simple source notices, session and prior context, concrete SPX/VIX/bar statuses, listing/series/contract identities, settlement and simple position diagnostics. Actual round-trip behavior remains to be verified.

Compound polymorphic receipt audits, lifecycle and decision snapshots, arbitrary provider objects and complex valuation/exposure/fill map decoding require explicit typed decoders. Ordinary JSON string map keys are not a valid reconstruction basis. Domain-key entry lists added by `JournalMapEvidence` preserve their original structured key representation alongside the stored record. No replay behavior is implemented.

## Verification and protected shared sources

Original source preparation: 43/226; mapping 226/226. Supplemental source preparation: 16/18; separate mapping 18/18. The two supplemental outstanding assertions remain E-06 replay binding and mode-specific recording verification. Five additional generic test sources were prepared. No verification was executed.

Shared `V001Session.java` changes add read-only completed-watermark/partial-lifecycle evidence and record actual state assignments through the same existing assignment path. The original trading conditions, transition targets, timing, order behavior and accounting are unchanged by design. Existing V001 without a grid policy takes the same assignments; no shared behavioral verification has been executed. The generic early-close regression source compares existing V001 behavior to the observed-callback path.

## Source inventory

Under `tradeevo-app/src/main/java/com/tradeevo/strategies/spxv002/`:
- Added `JournalMapEvidence.java`.
- Modified `ControlledRun.java`, `ForwardObservations.java`, `RecordedPayload.java`, `RetracementDiagnostics.java`, `V002Journal.java`, `V002Session.java`.

Shared source: `tradeevo-app/src/main/java/com/tradeevo/strategies/spxv001/V001Session.java`.

Generic tests: modified `V002Batch1PreparationTest.java` and `RetracementDiagnosticsPreparationTest.java`.

## Review boundary

No strategy rule, trading parameter, historical input representation or external provider policy changed. No build, tests, model, simulation, replay, historical qualification, backtest or operational execution. V001 behavior preservation and implementation fidelity remain NOT_VERIFIED. E-05/E-06 untouched. Batch 2 has not begun. The detailed private evidence and exact proprietary fixtures remain local. Await independent Coordinator review.
