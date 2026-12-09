# IR009-S01 — BLOCKED

`IR009-S01-001` stopped after a recurring atomic directory publication denial on the approved Windows volume mounted in WSL. The trusted source preflight verified **148 of 148** authorized files. There were no missing files, hash mismatches or other source identity discrepancies. Package A remains ACCEPTED / CLOSED. This census produced no final feasibility result.

## Execution and stop

The unchanged reviewed runner at `661ec64a1f6824edb919eedbe5e44dbeaa895343` stopped on 2026-04-17 when WSL returned `PermissionError [Errno 13]` moving the staged L2-SUPPORT directory to its content-addressed destination. Ten earlier dates had RELEASE receipts. The 2026-04-17 DECIDE was already committed. A restart preflight verified 148 published journal files, the staged support bytes, absence of OPEN/RELEASE for that day and absence of orphan phase locks. A same-volume synthetic atomic publication also passed. The same run then completed 2026-04-17 and reused its exact DECIDE receipt and availability artifact.

On 2026-04-28 the storage volume rejected atomic publication again, this time for the OPEN receipt. The reviewed runner stopped. Its DECIDE and L2-SUPPORT artifact are present, and OPEN and RELEASE are absent. The two failed stages remain in quarantine. The source files, storage permissions, configuration, runner and published entries were left as found. No full-population summary was published. The trigger for the two storage denials has not been established.

## Verified population and support prefix

| Quantity | Expected | Verified at stop |
|---|---:|---:|
| Unique raw files authenticated | 148 | 148 |
| Scheduled dates with DECIDE | 148 | 17 |
| Scheduled dates with RELEASE | 148 | 16 |
| Decision clocks/L1 records | 3,552 | 408 |
| Published L2-SUPPORT records | 3,552 | 408 |
| Released L2-SUPPORT records | 3,552 | 384 |
| Model × pool × setting decisions | 319,680 | 36,720 |

The prefix runs from April 1 through April 28, with RELEASE through April 27. Every observed clock has incomplete opening history. Released current-session joint support was complete at 384 of 384 released clocks. This descriptive realized-support count was separate from matching availability.

Each of the nine settings was applied to 408 clocks for each model and pool. All 36,720 prefix decisions were UNKNOWN, with zero operational ERROR states in the recorded availability artifacts. Neither pool had supported clocks or dates in this prefix for ALL, R0–REF, R1–R0 or R2–R1. Seventeen calendar dates are below even the smallest 40-date minimum pool. The following preferred-setting counts are identical in SHARED and OWN.

| B / 1.00 model | Current feature ready | Feature unavailable | Insufficient historical pool | Supported clocks / dates |
|---|---:|---:|---:|---:|
| REF | 408 | 0 | 408 | 0 / 0 |
| REF-ALL | 408 | 0 | 408 | 0 / 0 |
| R0 | 297 | 111 | 297 | 0 / 0 |
| R1 | 285 | 123 | 285 | 0 / 0 |
| R2 | 285 | 123 | 285 | 0 / 0 |

The 90 model/pool/setting rows and 72 comparison/pool/setting rows are retained as prefix-only audit artifacts. No neighbor or distance distribution exists in this prefix because no matching decision passed the minimum pool. July–September and October–November were unreached. The 30-date/two-period feasibility rule, final matrix comparison and alternative ranking are **not assessed**, including for B / 1.00. B / 1.00 remains provisional and no estimator parameter was selected.

## Execution audit and disposition

The two runner attempts took 33.38 s and 38.41 s, with maximum RSS of 37,312 KiB. The immutable journal contains 234 verified files and 9,307,363 bytes. The whole retained external run directory, including audit and quarantine, occupies 9,420,128 bytes at final inventory. All 148 unique authorized raw filenames were opened in preflight. The chronological attempts reached raw opens for 11 and 17 dates respectively, for 176 inferred opens including preflight and 148 unique files. No risk magnitudes, risk predictions, pricing, backtests or protected data access occurred.

Keep IR009 and Packages B/C unauthorized. Separately review and verify a bounded correction for atomic publication on the approved volume, using synthetic data. Preserve the same run ID, source pins, configuration and DECIDE/RELEASE history for any subsequently approved resume. Do not freeze a feasibility conclusion from this prefix.
