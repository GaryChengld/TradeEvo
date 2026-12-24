# EXP-V002-A-Q1: implementation and controlled verification (G1a to G4)

Date: 2026-12-23. Status: focused fidelity closeout done, ready for Coordinator review. **No historical arm-session was run and no corrected treatment result was produced.** G1b is not authorized.

Status terms: **IMPLEMENTED**, **CONTROLLED_VERIFIED** (synthetic fixtures), **PRE_EXECUTION_VERIFIED** (real inputs, no strategy session), **PENDING_AUTHORIZED_HISTORICAL_EXECUTION**, **NOT_ASSESSABLE**.

Private evidence is kept outside Git in the verification directories `exp-a-q1-implementation-001` (first pass, unchanged) and
`exp-a-q1-implementation-closeout-001` (this closeout), each with a `SHA256SUMS` file.

## 1. Protocol identity

- Frozen protocol commit: `315132933291399117f3a63cafeb405ebceacbbc`.
- File: `versions/V002/research/exp-v002-a-vix-q1-corrected-protocol.md`, SHA-256 `1924b22cc6c5c9b1fbe438d5fe1dacd773c09b7809c72b888930c65464bef5e8`.
- The file header still reads `DRAFT_3 NOT_FROZEN`. The freeze rests on the Owner's approval of the commit.
- StrategyResearch was not modified.

## 2. Source identity

- Baseline `98e5d0d09a0fbaf92a5fc7eb3aba5d2be549fce8`, branch `strategy/strategyresearch-spx-v002`.
- The implementation is committed as an **engineering review checkpoint**, first in `0b7e1ad` and completed by
  the commit that follows it. It is **not** an accepted historical execution source.
- The private evidence holds the file hashes. The historical launcher refuses a dirty revision.

## 3. Architecture (IMPLEMENTED)

All new production classes are in `strategies/spxv001`, beside the replay they reuse.

| Class | Role |
|---|---|
| `ExpAQ1` | Launcher: `PLAN`, `REGISTER`, `PREFLIGHT`, `G5`, `G6A`, `G6C`, `G7`; authorization, receipts, create-only outputs, storage guard |
| `ExpAQ1Plan` | Experiment identity, authorization tokens, the exact 63 units |
| `ExpAQ1Evidence` | Pinned reference and original records; entry comparison |
| `ExpAQ1Compare` | Exact comparator and the field-path register; streaming journal comparison |
| `ExpAQ1Preflight` | G3 lifecycle preflight |
| `scripts/v002-exp-a-q1-population.py` | G8: combined population, provenance, accounting, invariance, export |

There is no second simulator. Sessions run through the existing `HistoricalRun.runPrepared` with a fixed entry.

## 4. Shared-component reuse

| Change | Reason | Effect on existing behavior |
|---|---|---|
| `ExpAReplay`: `read(...)` factored out; `sessions(...)` takes the input policy | Load entries from the corrected run under VIX-Q1 | Original Experiment A still passes `LEDGER_ONLY` |
| `FixedEntry.Experiment` carries a name; `V002Session` records it | The journal must identify EXP-V002-A-Q1 | Default stays `EXP-V002-A` |
| `HistoricalAtomicSimulator.wakeTimes`; `ControlledRun`; `FixedEntry.Port` wakes at them | The replay took one clock step fewer than the original at each entry order | Only for EXP-V002-A-Q1; original Experiment A unchanged |
| `HistoricalStorage.requireBudget(free, estimatedPeak)` | Stage-specific budget | Old method delegates to it |

## 5. Changed files

- Modified: `ExpAReplay`, `HistoricalStorage`, `HistoricalAtomicSimulator`, `ControlledRun`, `FixedEntry`,
  `V002Session`, and two tests.
- `V002ExpAExitArmTest`: its VIX rows now pass through VIX-Q1 (fixture F1).
- `VixQ1GovernanceTest`: the guard that lists the production files allowed to name the input policy was extended to the two new classes and `ExpAReplay`. It now also pins which policy each of those three uses.
- New: the five `ExpAQ1*` classes, five test files, the population script and its tests, and this report.

## 6. Treatment preservation (CONTROLLED_VERIFIED)

The only change to `V002Session` is the experiment name written to the journal. No exit rule, parameter, arm
definition or fill behavior changed. The replay now visits the same clock instants as the original (section 9). All 14 parent exit-arm cases pass with VIX-Q1 qualifying their readings.

## 7. VIX-Q1 fidelity

- The validator and its fallback are unchanged. Corrected stages select VIX-Q1 explicitly.
- PRE_EXECUTION_VERIFIED: the five rejected readings are all in the five affected sessions. No other session has a rejection.
- CONTROLLED_VERIFIED: an unnamed policy keeps ledger-only; an unknown one stops.

## 8. Corrected entry loading

- Entries come from the corrected control run `v002-r5-vix-q1-exploratory-001`, variant E0_H, pinned by checksum. Nothing is reselected or recomputed.
- PRE_EXECUTION_VERIFIED: the recorded entry loads, with a matching series and settlement, for all 143 traded sessions.
- Each replayed unit compares the position record (contract, credit, costs, filled legs, activation, decision time, pivot, spot), the recorded entry state (spot, VIX, cushion, line, buffer, side state, valuation identity), and the entry orders and fills. G5 and G6 also compare every decision row, which holds side states, ruler and context.
- Historical entry invariance: PENDING_AUTHORIZED_HISTORICAL_EXECUTION.

## 9. Comparison and exclusion register

Revision 002: private file `comparison-register-002.json`.

| Value | SHA-256 |
|---|---|
| Register file bytes | `e459cde1de964b14af21206539a573dd7c3ad2a9a3717950b1bd14c06a245f34` |
| Digest an authorization record quotes (`comparisonRegisterSha256`): compact JSON of the register | `edd5d075dc252d391c62aad59d034e03171aeeee7108620012da2481df93c6cd` |

48 rules: 32 applied by the code (2 authorized by the protocol text, 30 readings of a protocol category), 15
`PROPOSED` and off, 1 `WITHDRAWN`. **None is Coordinator accepted.** Paths are exact; there are no wildcards. Maps
are compared as mappings; lists stay ordered. The first-pass register is preserved.

| Item | Outcome |
|---|---|
| `R-ENTRY-MATCH-ADVANCE` | **Withdrawn.** The extra reference step was a replay defect: only the recorded report time was scheduled, not the order's first match and expiry boundary. The replay was corrected |
| `R-EXPERIMENT-IDENTITY` | Proposed. The record is validated field by field before it may be omitted; an invalid one is a difference |
| `J-SET-01` to `J-SET-14` | Proposed. Exact listing strike paths: 10 for the control replay and repeats, 4 more for repeats only |

The strike lists are unordered Java sets whose iteration order differs between processes. Protocol section 2.3
permits set equality only on two decision paths, so **the 14 journal paths need a protocol amendment**. Without it
the control replay is expected to stop on element order alone.

A read-only audit parsed 15 corrected control journals and 20 original journals (39 record types). Derivative
copies of three control journals showed that every record type's mutation and a removed record are detected.
What a real replay writes is not known before G5.

## 10. Numerical comparison (CONTROLLED_VERIFIED)

- Exact numeric equality everywhere; decimal scale may differ. The Z_F tolerance is not applied to any field.
- A non-finite input number compares equal only to its own recorded text.
- A mismatch records both values and stops the stage.

## 11. Reuse contract U1 to U8

| Gate | Status |
|---|---|
| U1 eligibility and inputs | PASS, PRE_EXECUTION_VERIFIED: whole-session inputs equal in the 143 unaffected sessions |
| U2 session context | PASS, PRE_EXECUTION_VERIFIED: 148 of 148 |
| U3 fixed entries | IMPLEMENTED, CONTROLLED_VERIFIED; historical comparison pending |
| U4 rules and simulator | CONTROLLED_VERIFIED (replay clock corrected); final execution source not yet accepted |
| U5 original evidence | PASS within retained-record scope; files re-hashed |
| U6(a) control paths | PASS within retained-control scope (earlier readiness work); G5 pending |
| U6(b) treatment paths | PENDING_AUTHORIZED_EXECUTION |
| U7 accounting | Machinery CONTROLLED_VERIFIED; combined population pending |
| U8 provenance | Schema IMPLEMENTED, CONTROLLED_VERIFIED; final records pending |

## 12. Lifecycle matrix (G3)

Input-only preflight over 148 sessions (143 traded, 5 no-trade). Strategy sessions run: 0.

| Item | Status |
|---|---|
| LC-1 entry to settlement | PASS, 143 |
| LC-2 permitted gaps | PASS. The 18 unaffected sessions with gaps equal the original list. New gaps: 2026-06-16 10:50 and 2026-06-29 11:05, each at the rejected reading |
| LC-3 after control exit | PASS, 128 (whole-session equality) |
| LC-4 settlement | PASS, 143 |
| LC-5 capability | CONTROLLED_VERIFIED by fixtures |
| LC-6 prior context | PASS, 148 |

A first preflight attempt stopped on a non-finite input number that the comparator could not convert. The comparator was fixed, a test added, and the preflight rerun into a new directory. The preflight ran from the uncommitted build.

## 13. Fixtures (G4)

| Fixture | Result |
|---|---|
| F1 parent section 13.3 cases, VIX-Q1 active | PASS, 14 of 14 (on the parent's controlled fixture, variant EP_F) |
| F2, F3a, F3b, F4a to F4d, F5 to F10, F12 | PASS |
| F11 unnamed and unknown policy | PASS |
| F13 two separate processes | F1: 45 journals identical. F2 to F12: 46 outputs match; 39 journals differ only in set order, so this part rests on the proposed set paths |

VIX-Q1 acceptance examples: validation 28, consumer 20, exit 2, governance 13, original-validator isolation 1, all passing.

## 14. Regressions

- Java: **1,215 tests in 115 classes, 0 failures, 0 errors, 0 skipped**, one clean run on the final source.
- Python: **54 files, 1,606 tests, 0 failures, 2 skipped**.
- The governance guard changed as described in section 5.
- After that run, two test files were changed to use independently chosen synthetic input values. The 14
  fixtures and F11 passed again in two separate processes with identical outputs; the governance guard (13)
  and comparator controls (22) passed. No production code changed.

## 15. Authorization and gates (CONTROLLED_VERIFIED)

- A historical stage needs a record naming experiment, execution token, protocol commit, source commit, VIX-Q1, register hash, AQ1-R03 `CLOSED` and Coordinator acceptance. Original V002, Experiment A and preflight tokens are refused.
- The packaged jar refused G5, G6A and G7 without a record, and the preflight with the execution token. No output directory was created.
- G6A requires the passed G5 receipt, G6C requires G6A, G7 requires G6C. A receipt with changed files is refused.
- A stopped stage leaves `incomplete.json` and no receipt. Outputs are create-only. No unit is substituted.
- No authorization record was issued.

## 16. The 63-unit plan

| Stage | Units |
|---|---|
| G5 control replay | 15 |
| G6a treatment verification | 30 |
| G6c repeats (A1 05-15, A2 04-24, A3 04-09) | 3 |
| G7 affected treatments | 15 |

Final population: 148 control reference + 429 reused + 15 new = 592. Verification and repeat runs are never population members.

## 17. Provenance (CONTROLLED_VERIFIED)

Each population record carries session, arm, entry identity, source run, evidence, checksum, source commit, input policy, reuse eligibility, gate and verification status, and assessability per measure. Labels: `CORRECTED_CONTROL_REFERENCE`, `REUSED_ORIGINAL_POLICY_RECORD`, `CORRECTED_POLICY_REEXECUTED_RECORD`, `NOT_ASSESSABLE`. A failed or missing gate never yields a reused record.

## 18. Accounting (CONTROLLED_VERIFIED)

Per-leg, order, fill, fee, position, settlement and gross checks, with exact decimals. Unknown settlement charges stay `UNKNOWN`; complete net stays unavailable. The full `build` command passes on synthetic stage directories at protocol cardinality and refuses without the G5 and G7 receipts.

## 19. Storage

| Item | Value |
|---|---|
| Physical free | 105.3 GB |
| Minimum before launch | 41.2 GB (21.2 planning peak + 20 reserve) |
| Feasibility | Yes |
| Corrected E0_H journals retained | 148 (86.7 GB) |
| Original affected-session journals retained | 20 (34.8 GB) |

Of 2,404 files listed for the corrected run, 1,960 verify unchanged. The other 444 are the EP_H1, EP_H2 and EP_H3 journals whose deletion the Owner had approved. Nothing was deleted or moved in this work.

## 20. AQ1-R03

`PENDING_EXTERNAL_EVIDENCE`. No receipts were supplied. Archive integrity does not prove the extracted research copies, which remain `NOT_VERIFIED`. The isolated research environment was not accessed.

## 21. What only authorized execution can show

G5 control replay; G6a to G6d treatment reproduction and repeats; G7 affected treatments and entry invariance; G8 population, accounting and arm invariance; G9 review. No claim of historical treatment fidelity is made here.

## 22. Limitations

1. The proposed rules (section 9) and Coordinator acceptance of the register.
2. No stage has run with real inputs; real replay differences are unknown.
3. The comparator was measured on real journals: the largest reference journal needs about 310 MB of heap, the
   largest original journal (4.56 GB; no stage reads it) fails at 900 MB and passes at 1,800 MB. The replay process
   itself was not measured, and free physical memory on this machine was as low as 0.3 GB.
4. The committed source is a review checkpoint, not an accepted execution source.
5. `CR-A09` stays open: three repeats do not establish repeatability for other sessions or for the original runs.

## 23. Conclusion

The execution path, gates, comparator, preflight and population machinery are implemented and verified in
controlled tests. The full-population lifecycle preflight passes. Historical execution is not ready: it needs a
protocol decision on the set paths, Coordinator acceptance (including the experiment record rule), AQ1-R03 closure,
an accepted final source commit and explicit Owner authorization.
