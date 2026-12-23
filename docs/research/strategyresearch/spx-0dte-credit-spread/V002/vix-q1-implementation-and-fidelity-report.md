# VIX-Q1 implementation and controlled fidelity verification (V002 r5)

Status: **final engineering verification complete; ready for independent Coordinator review.** No historical
backtest, no corrected Experiment A, no Experiment B, no V003. No strategy P&L or outcome was produced or read for
EV-1 to EV-9. **Publication copy:** raw market values, private research content, the five SC-7 reference values and
local system detail are withheld; they are in the private report, so a reader of this copy cannot check them.

**How to read the evidence.** "Checked" means read from source, checksums or Git. "Controlled" means synthetic test
fixtures. "Input level" means computed from historical inputs without running a strategy. Historical strategy
outcomes under VIX-Q1 are **untested**. Storage and duration figures for future runs are **planning estimates**.

**Correction to the first submission.** It estimated a full corrected V002 run at about 0.6 GB and said a full
Experiment A would fit on the `D:` drive. Both were wrong: see section 10.

## 1. Frozen identities

| Item | Identity |
|---|---|
| Frozen policy | StrategyResearch `8c911d9dcd20d2e318509455a610314e11d62421`, `strategies/spx-0dte-credit-spread/versions/V002/historical-input-policy-vix-q1.md` (SHA-256 of the copy read: `913512dfc64a02f8e5d48f17b79229242a7c91e04749b49bf674e44acf8c2bca`) |
| V002 r5 specification | `ceabb539e313e7a03694e6b6f98583b9df845628` |
| Experiment A frozen protocol | `9c05b49823023e0ec0640f9c210be396ae63f147` |
| Previous execution source / publication | `c409e8a30bff57ce95137f6af53722394e29f946` / `7ed5530a37be918f62d1663b8d7c17de6d92b3e7` |
| Baseline | branch `strategy/strategyresearch-spx-v002`, HEAD `513da3557f2c31b3cd64d100ccc07dd2a69fa9c4` (RA-01 publication), equal to remote, clean at start |
| Original validator / `DayData` blobs at baseline | `91d021f0bc78a21f36f00dee928044ec52d39dfb` / `b7ea4400002bc2f0a394031c9497ff0ee1f93845`, both matching the frozen facts |

The superseded factor-2 RA-01 proposal was not used. StrategyResearch was not modified.

Final implementation source and preflight execution source: `ba2c4544eccbb196833727cdde78552213f40144`. This report
is committed afterwards as documentation only and changes no executable source.

## 2. Authorization and Coordinator disposition

First assignment (recorded verbatim): `VIX_Q1_POLICY_FREEZE: AUTHORIZED` · `VIX_Q1_IMPLEMENTATION: AUTHORIZED` ·
`CONTROLLED_FIDELITY_VERIFICATION: AUTHORIZED` · `APPROVED_EVIDENCE_CORRECTIONS: AUTHORIZED` ·
`HISTORICAL_BACKTEST: NOT_AUTHORIZED` · `CORRECTED_EXPERIMENT_A: NOT_AUTHORIZED` · `EXPERIMENT_B: NOT_AUTHORIZED` ·
`V003: NOT_AUTHORIZED`.

Final assignment: source review, minimal corrections, controlled verification, read-only input surveys, regression,
a non-economic preflight, the report, commit and push to the strategy branch. No historical execution, no merge.
Coordinator preliminary disposition: `PRELIMINARY_CONDITIONAL_PASS`, with formal fidelity acceptance pending review
of the published source and report. OD-RA-1 to OD-RA-5 remain approved.

## 3. Architecture

Order per session: raw rows preserved, then the OD-H05 ledger, then VIX-Q1 on the joined VIX list, then the
existing selector. A rejected row only becomes unusable. No value is changed, and the validator's reference is
never given to a consumer. The selector, session logic, MODEL builder and simulator are unchanged.

| Component | Change |
|---|---|
| `tradeevo/market/VixQualification` (new) | The validator algorithm, moved out of `odtespx` so shared input code does not depend on a strategy package |
| `odtespx/VixValidation` | Delegates to the shared class; same types, limits and callers. `DayData` unchanged |
| `spxv001/VixInputPolicy` (new) | `LEDGER_ONLY` (default, when none is named) or `VIX-Q1`; any other name fails before processing |
| `spxv001/VixQ1` (new) | Applies the policy, builds the selection records and carries the identities |
| `spxv001/V001HistoricalInputs` | A `prepare` overload taking the policy; the old signature means ledger-only. VIX-Q1 is refused outside the exploratory timing mode |
| `spxv001/V002HistoricalPopulation` | Optional seventh argument; its own preflight authorization; policy, ledger, archive and availability identities in the manifest; qualification record written by any policy-enabled launch |

**Activation and isolation.** Only the V002 historical launcher can name the policy. **`RUN` with VIX-Q1 is refused**,
whatever token is given; lifting that needs an authorized source change. A VIX-Q1 `PREFLIGHT` requires
`V002_R5_VIX_Q1_PREFLIGHT_AUTHORIZED`; the earlier backtest token is refused, so it cannot stand for this narrower
step. `ExpAReplay` has no activation.

**Manifest identities** (policy-enabled only): `STRATEGY_SPECIFICATION_ID`, `INPUT_QUALITY_POLICY_ID`,
`VALIDATOR_SOURCE_ID`, `VALIDATOR_LIMITS`. A test ties `VALIDATOR_SOURCE_ID` to the git blob of the source file
(`98a440b3202b425204d7ecfc15c6e0559bde712c`, LF line ends; origin `91d021f0…`). The manifest also names the policy
commit, ledger file and hash, archive-set hash and availability convention. Ledger-only manifests gain no field;
their keys are now written in sorted order. Original manifests were not rewritten.

## 4. SC dispositions

**SC-6, supplied rows.** One validator state per session, supplied with every row of the session file that the
ledger leaves usable, including labels before 09:30 and from 16:00. `DayData`'s drop of rows from 16:00 is parser
behavior and was not imported. A later row cannot change an earlier status. Non-finite values are passed as missing.

| Source rows | Before 09:30 | 09:30 to 15:59 | From 16:00 | Numeric | Missing | Non-finite | Ledger-excluded |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 12,221 | 693 | 11,149 | 379 | 11,935 | 286 | 0 | 24 |

**SC-7, order and duplicates.** Duplicate labels: **0**. Out-of-order rows: **2** (2026-04-01 and 2026-04-02, one
pre-market row each placed after a later label). Order used: label, then availability, then file position. Validating
the two sessions in file order gives **identical statuses**; only the recorded comparison reference differs, on 5 rows,
and no consumer receives it. So the result does not depend on the order, no new conflict rule was needed, and the
existing selector conflict rule is untouched. The implementation stops if rows sharing a label would qualify
differently in another order, if availability order disagreed with label order, or (added in final verification) if
file order and label order would give different statuses. Details of all conditions are under Q1-I05.

**SC-8, identity and equivalence.** Same algorithm and limits: inclusive 5 to 100, step 0.5 in Java double
arithmetic, per-session reference and candidate, no timeout. The source file changed because the code moved. The
original compiled class (frozen Experiment A runtime) and the new build give **identical statuses and references**
over 13,507 rows of all archive day files and 800,000 boundary-weighted random rows (fixed seed).

## 5. Final findings Q1-I01 to Q1-I05

**Q1-I01, final-source regression: PASS.** Section 6.

**Q1-I02, launcher preflight: PASS** (input level), run on the clean implementation commit `ba2c4544eccbb196833727cdde78552213f40144`.

| Verified | Result |
|---|---|
| Source | The launcher confirmed a clean build of that commit |
| Policy, specification | `VIX-Q1` at `8c911d9d`; V002 r5 `ceabb539` |
| Validator and limits | blob `98a440b3` (origin `91d021f0`); 5.0, 100.0, 0.5 |
| Ledger, archive | sidecar `2a1ef58d`; archive set `93a1073e`; population `090b7d57` |
| Configuration, availability | inherited revision `v001-r5-historical-accepted-conventions-1`; mark age 300 s; label + 90 s |
| Records | 148 sessions; ACCEPTED 11,906, MISSING 286, OUT_OF_RANGE 3, JUMP 2, LEDGER_EXCLUDED 24; 10,839 MODEL snapshots; no rejected value in any snapshot or selection |
| Refused, creating no output | `RUN` with either token; `PREFLIGHT` with the earlier backtest token; the VIX-Q1 token without the policy (the default stays ledger-only); an unknown policy |

No strategy session, order, fill or outcome was produced. MODEL values were computed for the input record only.

**Q1-I03, bypass prevention: PASS** (checked and controlled).

| Step | Path |
|---|---|
| Only entry point that names a policy | `V002HistoricalPopulation.main` (7th argument) |
| Activation and ledger | `execute` → `V001HistoricalInputs.prepare(…, policy)` → `join` applies the OD-H05 ledger |
| Shared validator | `VixQ1.apply` → `VixQualification.apply`, on the joined rows |
| Qualified observations | `Prepared.history().vix()`, used for MODEL snapshots and passed to `HistoricalRun.runPrepared` |
| Selection | `runPrepared` projects that same prepared history; consumers call `SessionInputs.vixAt` |
| Ledger-only paths | `ExpAReplay`, the V001 adapter and runner: they cannot name a policy or record its identity |
| Test-only paths | Package-private `HistoricalRun.run` / `runFamily` rebuild VIX from the raw archive; no production caller |

A test fails if production source calls `run` or `runFamily`, or if another production file starts using the policy.
`runPrepared` is public, so new code could still pass it other rows; such a run would carry no VIX-Q1 manifest.

**Q1-I04, qualification provenance: PASS** after a correction (controlled; produced on historical inputs by the
preflight). The first submission's record lacked the source locator, raw text, ledger disposition, reference and
candidate identity, window bounds and MODEL links. The per-session record now holds:
- per row: observation identity (`date#ordinal`), locator, raw label and value, label and availability instants,
  ledger disposition, status, compared value, reference ordinal and candidate ordinal. The status is the rejection
  reason. A `NEW_LEVEL` row is itself the confirming observation and names its candidate;
- per window and for the ruler: bounds, cutoff, newest raw row and status, selected row ordinal, label, availability,
  age, outcome (`NEWEST`, `FALLBACK`, `UNAVAILABLE`), skipped rows and conflicts;
- the consumer legend, the archive hash, and each MODEL snapshot's identity, valuation time, availability and VIX label.

A fill is joined through its attempt time: the latest completed snapshot observed no more than 300 s earlier. Run
journals record the snapshots used; rejection reasons are not duplicated into them. Fill connections can only be
exercised on historical data by an authorized run.

**Q1-I05, ordering: PASS.**

| Condition | Result |
|---|---|
| 1. Deterministic order | Label, then availability, then file position, as policy section 4.1 ("in label order") requires |
| 2. Identical statuses | 0 differences (2026-04-01, 04-02) |
| 3. Identical effective VIX | Effective row lists identical; 0 selection differences in both sessions' windows |
| 4. Identical MODEL inputs | Follows from identical effective rows, the only VIX input to MODEL |
| 5. Five reference differences | 2 on 04-01, 3 on 04-02; diagnostic only, recorded privately |
| 6. Not consumed | Selection reads only whether a status rejects; compared values appear only in records |
| 7. Original conflict rules | Selector and arrival/conflict rules unchanged; no duplicate labels exist |
| 8. Future material conflicts | Run stops on order-dependent same-label rows, on availability disagreeing with label order, and now on file order changing any status |

## 5a. EV-1 to EV-9

| ID | Result | Evidence |
|---|---|---|
| EV-1 | PASS | Section 4 (SC-6, SC-8) |
| EV-2 | PASS | 12,221 availability-prefix qualifications equal the full-session ones; 11,396 consumer windows (148 sessions × 77) select the same row from cut-off data; 0 differences. A new level is usable only from its confirming row (examples) |
| EV-3 | PASS | 11,911 rows enter the validator, 5 rejected, 11,906 accepted: **no difference from the targets** |
| EV-4 | PASS | Below; per-session counts are in the private record |
| EV-5 | PASS | 51 of 51 examples; regression in section 6 |
| EV-6 | PASS | With the policy off, prepared inputs (VIX, bars, MODEL evidence, marks, issues) of all 148 sessions are identical between the frozen runtime and the new build; full regression passes |
| EV-7 | PASS | No rejected row is selected in any window or appears in any MODEL snapshot's VIX evidence; examples cover ruler, gate, entry reference, side state, reference VIX, credits, marks, fills and late hold |
| EV-8 | PASS | All 12,221 rows are available at label + 90 s; the configured `vixDelay` does not apply in this timing mode |
| EV-9 | PASS | 0 mismatches: V002 original run (5 files), V001 run (18), Experiment A evidence (31), runtime (631), recorded inputs (13), 148 pinned archive days; hand-off ZIP hash unchanged |

**EV-4 totals.** ACCEPTED 11,906 · NEW_LEVEL 0 · OUT_OF_RANGE 3 · JUMP 2 · MISSING 286 · LEDGER_EXCLUDED 24.
Rejections at first availability equal the end-of-session totals.

**Rejected rows.**

| Session | Label | Status | First known |
|---|---|---|---|
| 2026-04-06 | 13:45 | OUT_OF_RANGE | 13:46:30 |
| 2026-05-04 | 10:30 | OUT_OF_RANGE | 10:31:30 |
| 2026-06-10 | 09:40 | OUT_OF_RANGE | 09:41:30 |
| 2026-06-16 | 10:40 | JUMP | 10:41:30 |
| 2026-06-29 | 11:00 | JUMP | 11:01:30 |

**EV-7 mechanics.** A MODEL snapshot is valued at a 5-minute time T using the latest usable VIX in
[T − 10 min, T + 1 min] and completes at T + 1 min. A fill takes the latest completed snapshot whose valuation time is
at most 300 s old; two with the same time give none, and a missing leg value gives `NO_ELIGIBLE_MARK`. With no
eligible VIX there is no snapshot for that time and no forward fill. A new observation never reprices a snapshot.

**A consequence for later evaluation.** Modeled listings accumulate through a session, and the strike grid widens
with VIX. Under ledger-only, a rejected value therefore added strikes that stayed listed for the rest of that session.
Under VIX-Q1 they are never listed. Outside the changed windows, every leg present under both policies has the same
value; VIX-Q1 adds no leg outside them. So strike availability, not only VIX values, can differ for the rest of an
affected session.

## 6. Acceptance examples and regression

| Group | A | B | C | D | E | Total |
|---|---:|---:|---:|---:|---:|---:|
| Passed / defined | 18/18 | 10/10 | 7/7 | 10/10 | 6/6 | **51/51** |

**Java, final source: 1,151 tests, 0 failures, 0 errors, 0 skipped.** **Python: 1,545 tests, OK, 21 skipped**, run on the `scripts` tree committed here
(unchanged since that run).

| Item | Value |
|---|---|
| Tested trees | `tradeevo-app` `e8db6377e6f5cc6c573303cfc70069a5a7b3f59c` · `tradeevo-core` `2fb6a75041c0a4408e8536305e4b99259e56044e` · `scripts` `132e1d9860cbfb2bc85e9225bec217bdbd62d325` · `pom.xml` `3d1cdb7f19bb6029b9a744cb791ee4a42b2bcf50` |
| Environment | Windows 11, JDK 25.0.4.1, Maven Wrapper (Maven 3.9.11), offline |
| Commands | `./mvnw -o clean test` excluding `spxv001.**` and `spxv002.**`; then `-pl tradeevo-app -am` for `spxv002.**` and for `spxv001.**` (split for memory) |
| Test-log SHA-256 | `SHA256SUMS` of the five logs: `70191044ad5292ec0ac0688a0165daca28ca9a78138960c5cbf02b2de2b2de10` |

No expected output in the 51 examples was changed. Corrections during development were to fixtures and assertions
that misread existing record formats or timing, and one of the added governance tests, whose out-of-order input now
has to stop. One existing test file only made four helper methods visible.

## 7. Affected sessions

2026-04-06, 05-04, 06-10, 06-16 and 06-29, matching the policy's list. The other **143 sessions have identical
prepared inputs** under both policies.

| Session | Windows whose selected row changes | Session ruler | Bars and settlement |
|---|---|---|---|
| 04-06 | 13:50 uses 13:40 | unchanged | unchanged |
| 05-04 | 10:35 uses 10:25 | unchanged | unchanged |
| 06-10 | 09:45 uses 09:35; 09:50 **unavailable** (no 09:50 snapshot) | unchanged | unchanged |
| 06-16 | 10:45 uses 10:35; 10:50 **unavailable** (no 10:50 snapshot) | unchanged | unchanged |
| 06-29 | 11:05 **unavailable** (no 11:05 snapshot) | unchanged | unchanged |

## 8. Evidence corrections (OD-RA-5)

Derived from retained records only, under a new identity, `EXP-V002-A-CORRECTION-001`
(`V002\verification\exp-a-corrected-001` and its erratum file, outside the repository). Originals are unchanged.

- **CR-A07.** `assessability.json` now covers each measure of each arm and each comparison with A0, naming the
  limitation: missing original journals, unknown settlement charges, unestablished closing-fill bounds, input gaps,
  single execution and known input anomalies. Complete-net *level* is separate from *direction*.
- **CR-A08.** `reproduction.md` gives source, environment, preflight, control, gate, treatments (including the
  single-arm launcher form) and evidence, and names the script by the folder it ran from.
- **CR-A11.** The generator labels ordinary and 15:50 deep breaks separately. One row changes: A2, 2026-07-08, is an
  ordinary deep break. The same wording in `experiment-a-historical-execution-r5.md` section 7.4 should be read that way;
  that report is not edited. Accounting and P&L files are byte-identical.
- CR-A09 stays an acknowledged limitation; CR-A10 and CR-A12 are accepted.

## 9. Readiness (recommendation only; no execution is authorized)

| Stage | Technical readiness | Needs |
|---|---|---|
| **H1.** Full corrected V002, 148 sessions | **Not feasible on current storage** | Owner authorization, a lifted `RUN` guard, and either much more physical space or new launcher work (fewer variants, or compact journals) |
| **H2.** Original versus corrected | Waits for H1 | Comparison of decisions, snapshots, fills, no-trades and accounting per session and variant |
| **H3.** Corrected Experiment A | Not ready | Separately authorized protocol or amendment; targeted or full-population launcher support |

**H1.** The launcher covers the whole calendar with its four variants and needs no configuration beyond the policy
argument, once authorized. Identities required: the pinned bundle and archive, a clean committed source and a new run
identity. Evidence for H2 already exists on the original side as decisions and sessions files; the original journals
are not retained, so journal-level comparison is not possible.

**H2 engineering.** Join by date and variant; compare decisions by nominal time, snapshots by `MODEL:<instant>`,
orders and fills, no-trade reasons and accounting; require the 143 unaffected sessions to be identical apart from run
identifiers.

**Affected-session execution and reuse (H3).** Neither launcher can target sessions: `ExpAReplay` requires the full
143/5 population and `V002HistoricalPopulation` walks the whole calendar.

| Prerequisite | State |
|---|---|
| 1. Affected sessions identified | Established (input level) |
| 2. No cross-session dependency | Checked in source for the V002 launcher: only prior-session bars and source label carry over, and bars are identical under both policies. Not shown by execution |
| 3. Identical qualified inputs elsewhere | Established: 143 sessions |
| 4. Identical consumer and MODEL behavior | Inputs identical; behavior not run |
| 5 to 9. Original reproduction, corrected control, fixed-entry invariance, accounting and exposure reconciliation | Require authorized execution |
| 10. Aggregate and path measures over the full ordered population | Required of any combined result |
| 11 and 12. Provenance per session; new identity and manifest | Required; not designed here |

Unchanged inputs alone do not establish identical results. Treatment results from different control entries must not
be pooled, and a five-session run is not a corrected Experiment A.

**Recommended sequence.** Keep H1 → H2 → H3 scientifically, but resolve H1's storage first. The cheapest route is a
small authorized launcher change for a session list and a variant list: the five affected sessions with four variants
need about 3 GB compressed, and could serve as the diagnostic stage in policy section 7.1 before any full run.

## 10. Physical storage

The host has one physical disk, with **49.5 GB free** at the time of checking. `D:` is virtual Linux storage, a
dynamically expanding virtual disk kept on that same physical disk. Its reported free capacity is **not** physical
space and is not counted. Result folders do not inherit NTFS compression; the retained runs enabled it on their own
directory, and doing so for a new run is part of that run's authorization. Compression ratios do not carry over to the
Linux filesystem.

| Planning estimate | Uncompressed | NTFS-compressed (4:1 observed) | Fits 49.5 GB |
|---|---|---|---|
| H1, full V002: 148 sessions × 4 variants with journals | about 340–390 GB | about 85–97 GB | **No** |
| Five affected sessions × 4 variants or arms | about 13 GB | about 3.3 GB | Yes |
| Full Experiment A: 148 × 4 arms | about 388 GB | about 97 GB | **No** |

Basis (checked): one variant's journals for 148 sessions measure 84 GB logical, 22.7 GB stored; the held arm 102 GB.
The original V002 run wrote 592 journals with compression; they are no longer in its folder, which is why that folder
is small. Peak adds build output under 0.1 GB and temporary files; allow a few GB of margin. About 6.5 hours per full
run. This verification itself used under 0.2 GB. Nothing was deleted, moved, resized or compacted.

## 11. Original evidence

0 mismatches: V002 original run (5 files), V001 run (18), Experiment A evidence (31), runtime (631), recorded inputs
(13), 148 pinned archive days; hand-off ZIP hash unchanged. Corrected derived evidence sits beside the originals under
its own identity. RA-01 and earlier partial investigation outputs were not touched.

## 12. Blockers and limitations

**Blockers to any evaluation:** separate Owner authorization; the `RUN` guard; physical storage for a full run.
**No blocker to Coordinator review.**

- No historical strategy execution under VIX-Q1 has happened; strategy behavior under it is unverified.
- The test-only unprepared path applies neither the ledger nor VIX-Q1.
- The launcher's `vixConvention` text is unchanged under VIX-Q1; the policy identity fields identify it.
- Original V002 journals are not retained.
- VIX-Q1 limits stand: in-range errors within a 50 % step pass, repeated errors can confirm a wrong level, and the
  limits were chosen on this same archive and period, so this is not independent confirmation.
- CR-A09 remains: repeat-run determinism of A1 to A3 is not established. Journal-level reproducibility of the original
  run stays not assessable. CR-A10 and CR-A12 remain accepted within their earlier scope.
