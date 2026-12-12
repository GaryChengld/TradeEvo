# IR011-S3-C Outcome-Free Historical Census: Evidence Report

Status: **S3_C_READY_FOR_REVIEW**. S3 is not closed and S4 is not authorized. Scoring was not started: no outcome field, evaluation artifact,
SAFE or UNSAFE class, SEY or UEY, bootstrap, verdict or backtest was produced or opened.

## Authorization chain

| Record | SHA-256 |
|---|---|
| Owner authorization (S3-C instruction and supplement) | `7ae414fccb67936d4c64098c46dac15ecef9d38822d398b050adcb03ff51058a` |
| Supplement 2 (selected-path compatibility repair) | `a5a4e2a6...2893` (`owner-authorization-s3-c-supplement-2.md`) |
| Supplement 3 (streaming aggregation repair and RUN-006) | `6999df017ddba98d17d8105c44c4bfb0458cf7ca4976b32df8b48f4ef4b1b8d8` |

Signatures are null. The first approval time is recorded as supplied and flagged as anomalous (it precedes the S3-B2 approval). Supplements 2 and 3
carry no approval time and none was invented (`supplement_approval_time` and `supplement_3_approval_time` are null in the receipt).
The record hash is an integrity check, not independent authentication of the owner.

## Executed run

| Item | Value |
|---|---|
| Run identity | `IR011-S3-C-CENSUS-RUN-006` (fresh, from 2026-04-01; nothing resumed or merged) |
| Execution commit | `650fb6205723ffeb7c209d981d2fe23a771ff2bf` (streaming repair; receipt-bound) |
| Census receipt identity | `6591709bf0177e5ff66b151badddd5bba1e64c90b5e4d61a0af228e9668cb724` |
| Preflight hash | `257cab5fc92544718b0ac229857c7a9f3b409607bdabab5243c9f7fe53d399f9` (all checks passed) |
| Census manifest | `8d2668612af2db81f522da44ccb25c2fe89e62c4588817d8358cb985511769e0` |
| Dates, clocks, variants | 148 dates (2026-04-01 to 2026-11-24), 24 clocks, 26 variants |
| Normalized records | 21,312 (expected 21,312); chain `ba148810b0da6cec27b0555d7b258be05085b2769eeacdbd74439b13eb8313f0` |
| Sealed decisions | 3,848 (expected 3,848); seal `da0df322c4c259c5da568eeba74325fefd5a8e5e75869497061b95d8530c5154` |
| Access audit | 366,436 entries; `be3b1bf568df710984e945962a7a615dff725b1b8c00fc5a2a19a9db5ed847bd`; kinds forecast 148, geometry 148, support 17,200, values 348,940 |
| Staged files | 591 (147 value files, each staged only for a strictly later decision date) |
| Completion marker | `census-complete.json` written last; verified by the independent verifier |

Large outputs (normalized records 161.5 MB, audit log 135.3 MB, decision seal 45.6 MB, worker daily files) are in
`C:\Workspaces\sharedData\IRACS\runs\IR011-S3-C-CENSUS-RUN-006\`; inventory `inventory.sha256`
(`0820f12c2f9a8fd38485723940a61ab8975b31e0d99000e359ce4089ba2f87f0`, 459 inventory lines). Small outputs are in `run-006/` here.

## Source representation (selected-path repair)

| Count | Value |
|---|---|
| Dates with digest form only | 84 (first 2026-07-14) |
| Dates with side form only | 0 |
| Dates with mixed forms | 0 (`rows_mixed_form` 0) |
| Dates without selected paths | 64 (2026-04-01 to 2026-07-13 region; only audit reads) |
| Selected digests / equality verified | 617,688 / 617,688 |
| Witness digests / equality verified | 154,524 / 154,524 |
| Excluded non-registered forecast rows | 85,248 |

## Census summary (reports A to E, `run-006/census-summary.json`)

- A availability: R0 3,098 valid estimates (79 supported dates); REF and REF-ALL 4,004 each (84 supported dates); 79 dates have all predictors supported.
- B risk admission (clock-side counts over the supported estimates): for example REF-ALL PCS AD1 1,781 of 1,934, NS2 1,057; REF-ALL CCS NS2 760.
- C policies: V00 never supported (148 NO_TRADE); V01 132 and V02 138 supported dates (all ENTER); the other variants have 79 or 84 supported dates.
- D primary comparisons, observable floors only: common support 79 (PCMP1 to PCMP4) and 76 (PCMP5); observable coverage floor 0.15 and the observable
  decision-discordance floor of 15 are MET for all five (discordant dates 66, 25, 26, 75, 71). Outcome-dependent floors are not reported.
- E exact-Q: all predictors have exact capability; valid witnesses R0 12,392, REF 15,472, REF-ALL 15,472; zero order mismatches, unsupported ranks,
  structural absences or tied values.

These are availability and decision-count diagnostics only. They are not performance results.

## Independent verification (honest scope)

Full calendar, 148 dates. A stdlib-only exact verifier (no production derivation or policy code, exact rationals) re-derived every normalized record
from the released real files and every decision: 21,312 records, 43,336 witness cells, 10,656 PCS/CCS pairs and 3,848 decisions, plus the pairwise
populations, gate counts, decision seal hash, completion marker and the full 366,436-entry audit log. Result **PASS**, zero mismatches.
All verifier value reads were of strictly earlier dates (143 files); no audit entry was late and no unauthorized kind appeared.
Limits: the verifier shares the project's registered constant tables (reason map, comparison ids) and a person-level review of its independence
remains; it cannot detect an error that is in the data itself. It reads support files of earlier dates only to authenticate digests.

## Streaming repair and memory

Implementation: coordinator keeps compact daily-file metadata; `s3_stream.aggregate_stream` handles one date at a time with temporary files, exclusive
finalization and a completion marker; the verifier and summarizer stream. Equivalence tests on invented synthetic fixtures (`StreamingEquivalence`)
show byte-identical normalized records, audit log, decision seal and census result against the accepted in-memory path, identical record-chain and seal
identities, identical flags, and an identical summary. Stress test (invented data, separate processes): input volume 23 MB to 93 MB (4x) raised the
aggregator peak RSS 27.8 to 29.4 MB and the summarizer stayed near 25 MB; reader tests show flat traced memory. Interrupted finalization leaves only
`*.tmp` files and no marker; missing, corrupted, swapped or forged daily files are rejected.

| Stage (RUN-006) | Peak RSS |
|---|---|
| Coordinator after workers | 30.3 MB |
| Worker (max / median of 148) | 66.0 / 49.9 MB |
| Aggregator | 56.6 MB |
| Independent verifier | 118.5 MB |
| Summarizer | 28.1 MB |

Telemetry (10 s samples streamed to disk, both populated): WSL available memory never below 7,165 MB; Windows available memory 6.0 GB at start
and a minimum of **3,518 MB** during the run. That minimum is below the 4 GB headroom requested at the start of the census; the run was not stopped
because the 4 GB gate was checked and met at start, the safe-stop protection was active and memory use by the census itself was under 150 MB.

## Aborted attempts (all preserved, none is census evidence)

Attempt 1 (environment and commit guard interruption), attempt 2 `ABORTED_SOURCE_SCHEMA_COMPATIBILITY`, run 003 `ABORTED_RESOURCE_EXHAUSTION`, run 004
`ABORTED_TOOL_DEFECT_SEAL_CHECK` (aggregation seal-check implementation failure), run 005 `ABORTED_RESOURCE_EXHAUSTION` (aggregation held all daily
results; reaped under machine-wide memory pressure). See `aborted-attempts.md` (`c01eab676bee0d0bbd826471c94c02fd46f52018e637341480cb1fa5777ac1b1`).

## Deviations and limitations

1. Verifier defect: on first real-data use the verifier rejected the sealed digest form. It was fixed (commit `7c94ba88`, regression tests) and re-run
   on the unchanged RUN-006 outputs. The census commit `650fb620` does not contain this fix; the verifier is not part of the receipt-bound execution.
2. WSL git needed `core.autocrlf=true` supplied by environment variables to match the Windows checkout for the clean-commit guard.
3. The run tool checks the streamed seal file (hash, header, trailer) instead of rebuilding the full seal bundle; the in-memory bundle verification
   remains covered by tests.
4. Isolation: the OS grants one worker the released earlier-date value files; the broker restricts reads to sealed selections. File metadata calls
   are not mediated. Staging is on native ext4 because Landlock fails on the Windows mount.
5. The approval-time anomaly of the first authorization and the missing times for supplements 2 and 3 are recorded, not corrected.
6. Windows available memory dipped to 3,518 MB (see above).

## Remaining S4 prerequisites (not met)

100 percent registered traceability, and completeness of the independent inference-test verification. S3 is not closed here and S4 is not authorized.

## Files

`owner-authorization-s3-c*.md`, `census-manifest.json`, `census-receipt.json` (`a7f0fb9e853c53e5abbc5c7f245b72ca989684d119c78e54e89d58cc288d22f2`),
`trusted-expected-identities-census.json`, `preflight-evidence.json`, `isolation-probe-evidence.json`, `test-output.txt`, `aborted-attempts.md`,
`run-006/`.
