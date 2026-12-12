# WinError 5 evidence (delta audit 001, A06)

**Preserved as found.** The independent audit's targeted rerun produced one `PermissionError [WinError 5]` at `os.rename(staging, final)` in the successful-publication test. Its probe output is in `../repair-001/delta-audit-001/probe-output.txt` and is unchanged. The audit did not establish a cause beyond the observed denial, and neither does this document. The earlier decoy PASS is not erased by it.

**What changed in the code.**

* The final directory rename is `s4_launcher._rename_directory`. On Windows it retries a `PermissionError` up to six times with a short delay (transient sharing violations from scanners or indexers are the usual benign cause). A denial that persists is raised unchanged.
* Any exception, including `OSError` and `KeyboardInterrupt`, raised after the run id is reserved is recorded by `_record_failure` as `<run-id>.FAILED/FAILURE.json`. The reservation stays, no completion seal is written, and marker absence stays decisive. The previous catch of selected exception types is gone.
* Publication reuses the write-once publisher (`s3_stream._publish`: temporary file, fsync, hard link) for every file and fsyncs the directory.

**Where it is proved.**

| Question | Evidence |
|---|---|
| An OS error at the final rename leaves evidence, the reservation and no seal | `FC4PublicationRules::test_an_os_error_at_the_final_rename_keeps_the_evidence_and_the_reservation` (Windows record) |
| An OS error during the run is a failed run | `FC4PublicationRules::test_launch_records_an_os_error_during_the_run_as_a_failed_run` |
| Successful publication and audit on the intended filesystem (native ext4 under WSL2, not NTFS) | `FC6LockedLaunch` (Linux record) |
| A killed or terminated launch on ext4 leaves no marker; recovery is audited | `FC7InterruptionAndRecovery` (Linux record) |

**What this does not show.** The Windows `WinError 5` denial was not reproduced or explained. Production execution is specified for WSL2 ext4 only (`s4_trust.measure_environment` refuses any other filesystem), so the Windows rename path matters only for development and the decoy regression tests.
