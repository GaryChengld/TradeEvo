# Operational deviations: dispositions proposed for owner ruling

| # | Deviation | Facts | Proposed disposition |
|---|---|---|---|
| 1 | 4 GB Windows memory condition | The condition was a **startup gate**, not a continuous minimum. RUN-006 started with 6 GB available. The observed minimum of 3,518 MB is **telemetry**, not a gate violation. The critical-memory protection and all resource evidence (`telemetry-run006-*.csv`, `operational-metrics.json`) are preserved. | Record as telemetry; no violation. |
| 2 | Five aborted attempts | Attempts 1, 2 and runs 003, 004, 005 (RUN-005 was reaped by the harness for machine-wide low memory and was not restarted without owner approval). Each has its own inventory; none is merged into RUN-006. | Preserved separately in `aborted-attempts.md`. |
| 3 | Verifier digest-form defect | Original verifier rejected digest-form selected paths in real data; fixed in `7c94ba88` (authenticated `inputDigest` equality). | Retained with its fix; census commit `650fb620` did not contain it. |
| 4 | Verification was numerical only | See `verifier-review.md`. | Superseded by the confined run for access-control claims; original retained. |
| 5 | Original coverage summary used common-support denominator | PRM-COV is full-calendar. | Corrected as a new file; original retained. |
| 6 | WSL git autocrlf | WSL git needs `core.autocrlf=true` supplied via environment to avoid spurious diffs. | Environment note only; no data effect. |
| 7 | Landlock limits | Fails on `/mnt/c`; staged ext4 copies required; file-level only. | Documented limit. |
| 8 | Authorization time anomaly | See `owner-clarification-draft.md`. | Owner clarification required. |

None of these changes a scientific rule, a sealed artifact or a census result.
