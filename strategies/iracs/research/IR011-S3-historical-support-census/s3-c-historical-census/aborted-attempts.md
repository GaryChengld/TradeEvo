# IR011-S3-C aborted census attempts

Neither attempt is census evidence. Neither is certified, resumed or merged into the fresh run.

## Attempt 1 — ENVIRONMENT_COMMIT_GUARD_INTERRUPTION

- Implementation commit: `33ad303086f39ede04d025102c65b5a194243a84`; receipt `d33902232b1425c14a04256d1c2da3f2ac3628d4edab9b74b8998ee34c65e738`.
- The runner stopped at its committed-implementation guard before staging any file or starting any worker.
- Cause: git inside WSL has no `core.autocrlf`, so the CRLF Windows checkout looked modified. No code or receipt was changed; the
  fresh run sets `core.autocrlf=true` for git through the environment (GIT_CONFIG_COUNT) only.
- Output: none. Access audit: none (no broker read).

## Attempt 2 — ABORTED_SOURCE_SCHEMA_COMPATIBILITY

- Same implementation commit and receipt as attempt 1.
- 64 consecutive confined workers completed (2026-04-01 to 2026-07-13). The worker for 2026-07-14 stopped fail-closed with
  `AdapterError: the third field of a selected-path identity is not a side label; it is never read as an inputDigest`.
- Finding: from 2026-07-14 (at least) the sealed selected-path triples and quantile witness paths use the form
  `[historical_date, integer_minute, inputDigest]`; earlier dates used `[historical_date, integer_minute, side]`.
  The owner's premise (third field is never a digest) did not hold for these dates.
- No aggregation, decision seal, normalized-record file or census result was produced. Partial per-date worker results and their
  access audit logs were retained unmodified at `C:\Workspaces\sharedData\IRACS\runs\IR011-S3-C-ABORTED-ATTEMPT-2\`
  (129 files, 65 worker directories, the last holding only the grant list of the failed date). Inventory identity
  (sha256 of `inventory.sha256`): `9742a5208365cdb719a12b582472f8e65c94c8164b5a534d888223753650ca9c`.
- Access audit: those workers read only forecast, support and geometry files of their own date, support files of earlier dates and
  value files of strictly earlier dates. No evaluation, DELAY5, current-date or later-date value file was granted or read.
- Disposition: ABORTED_SOURCE_SCHEMA_COMPATIBILITY. Repaired by the owner-approved compatibility change (supplemental
  authorization, `owner-authorization-s3-c-supplement-2.md`).

## Run 003 — ABORTED_RESOURCE_EXHAUSTION

- Implementation commit `2a02f57fdabe4e98157689cb896fc61021ae749b`; receipt `6508e5863cab596b962a2c505401c3cbdb4348a94cbd1fd3e2f17cf2aa7e73d0`.
- Claude Code reaped the background shell because Windows physical memory was critically low (free 962 MB, 587 MB when idle afterwards).
  The run had lasted about one minute with about 25 MB of retained results, so the kill was machine-wide pressure, not application accumulation.
- Completed: 65 daily workers (2026-04-01 to 2026-07-14, the first date with selected paths, digest form accepted). 66th never started.
  No aggregation, seal or census result. No per-process memory telemetry existed.
- Partial output preserved at `C:\Workspaces\sharedData\IRACS\runs\IR011-S3-C-CENSUS-RUN-003-ABORTED_RESOURCE_EXHAUSTION\`
  (130 files; inventory sha256 `7bba0187625e6d02a9943a494389e124de1cc4643cf4c4f31d8e709950581161`). Not merged into any run.

## Run 004 — ABORTED_TOOL_DEFECT_SEAL_CHECK

- Same implementation commit and receipt as run 003. Memory was adequate (Windows free memory stayed at or above 1.9 GB, sampled every 10 s).
- All 148 daily workers completed. The coordinator then stopped at its own decision-seal check: `verify_decision_seal` returns the verified
  calendar on success and raises on failure, but the runner treated any non-empty return as a failure. Nothing was sealed or written.
- Mechanical defect in the run tool only; no scientific rule, receipt scope or data access was involved.
- Partial output preserved at `C:\Workspaces\sharedData\IRACS\runs\IR011-S3-C-CENSUS-RUN-004-ABORTED_TOOL_DEFECT_SEAL_CHECK\`
  (296 files; inventory sha256 `8ed9c83a10580b7978773a56f1098edb480481248767ec187b71c7ff20bc7847`). Not merged into any run.
- Repaired in implementation commit 66c0ca5c (owner disposition: aggregation seal-check implementation failure).

## Run 005 — ABORTED_RESOURCE_EXHAUSTION

- Implementation commit 66c0ca5cde455b56bc6459526aac4dbf464653b6, receipt 6d348a2d4f16749738a46c0d5d05c895a44f90975e872b42f5a97daef37082dc, preflight
  c6bb8b3271845cb8a9d23629faeb381bcff9832731ccf34d017bb124ad438dbc. All 148 daily workers completed (last daily file 18:20:28).
- The run, and its memory sampler, were then stopped by the harness because the machine was critically low on memory (Windows free memory sampled
  falling from about 4.1 GB to about 1.75 GB). Aggregation, sealing and output writing never completed; no census output, decision seal or result exists.
- Diagnosis: the final aggregation held every daily result (333 MB of JSON, about 1.3 GB as Python objects) plus rebuilt states, decisions and whole-file
  byte joins. The WSL columns of the sampler were empty because of a quoting defect (a recorded monitoring defect, repaired before RUN-006).
- Partial output preserved at `C:\Workspaces\sharedData\IRACS\runs\IR011-S3-C-CENSUS-RUN-005-ABORTED_RESOURCE_EXHAUSTION\`
  (296 files; inventory sha256 `517a969a7697669c746500f3c6171b9c9d6a8a12c53a2044ff2978dac99bae4a`). Not resumed and not merged into any run.
- Owner approved a bounded streaming-aggregation repair and one fresh RUN-006 (supplement 3); no scientific rule changed.

## Fresh run

A new run identity and output directory are used (RUN-006) and the fresh census starts again from 2026-04-01; no partial decision is reused.
