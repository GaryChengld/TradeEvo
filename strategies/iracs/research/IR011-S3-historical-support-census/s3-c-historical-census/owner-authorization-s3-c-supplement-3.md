# IR011-S3-C Owner Authorization Supplement 3: Streaming Aggregation Repair and RUN-006

Record kind: Explicit Owner Written Approval (chat instruction), recorded verbatim in substance by the implementing agent.
Owner: Gary Cheng. Authority: Project Owner. Signature: null. Approval time: not supplied with the instruction and not invented here.
Starting commit: 66c0ca5cde455b56bc6459526aac4dbf464653b6

Title of the instruction: "IRACS - S3-C Streaming Aggregation Repair and RUN-006 Authorization".

The owner approved the bounded streaming-aggregation repair and one fresh RUN-006 execution, conditional on the checks below.
This is an execution-resource optimization, not a scientific protocol change.

## Approved scope

1. Preserve RUN-004 (record as an aggregation seal-check implementation failure) and RUN-005 (record as ABORTED_RESOURCE_EXHAUSTION).
   Preserve inventories, logs, partial outputs and failure evidence. Do not resume or merge them into RUN-006; neither is census evidence.
2. Streaming coordinator: s3_coordinator.py must not retain complete daily worker results; retain paths, identities, hashes and compact metadata.
   Preserve chronological worker execution and every release and isolation boundary. No change to daily scientific calculations.
3. Streaming aggregation in s3_census.py (implemented as a streaming module): one date at a time; verify identity and completeness; reconstruct
   states; recompute and compare decisions; update incremental counters and hashes; write normalized records and access audit incrementally;
   release each daily result. No whole-file byte joins. Preserve canonical serialization, record order, newline framing, exact arithmetic and
   identities. Do not change the seal contract. Temporary files and exclusive finalization; incomplete outputs must never look like a sealed census.
4. Independent verification (tools/s3c_independent_verify.py): no full-file loading; bounded caches and mismatch diagnostics; full verification
   scope preserved; independence from production scientific calculations preserved; historical-value access stays within the chronological
   and isolation boundaries.
5. Summary (tools/s3c_summarize.py): no loading of all records at once; summaries A-E by incremental statistics; every statistic and denominator kept.
6. Scientific equivalence on invented synthetic fixtures between the accepted in-memory implementation and the streaming implementation
   (records, decisions, support flags, pairwise populations, evolution diagnostics, gate and availability counts, audit content and order,
   canonical bytes, record-chain identities, decision seal identity, summaries). Operational fields may differ and are documented separately.
   Synthetic stress test with many daily files; measure peak RSS during aggregation, verification and summarization; memory must not grow in
   proportion to retained daily record volume; test interrupted finalization and corrupted or missing daily files.
7. Resource monitoring: repair the WSL sampler quoting defect; verify both Windows and WSL telemetry are populated before RUN-006; record
   Windows available memory, WSL available memory, coordinator, worker, aggregator, verifier and summary peak RSS, completed workers and output
   sizes; stream samples to disk; require at least 4 GB of available Windows physical memory before the fresh census, otherwise STOP and ask the
   owner; keep the critical-memory safe-stop; do not modify WSL configuration, Windows ACLs or unrelated processes.
8. No scientific protocol amendment. Targeted tests and relevant regressions. Commit and push the repair, repeat the isolation probe at the new
   commit, regenerate bindings, preflight and receipt, bind the existing owner authorization and this supplement. Do not fabricate approval
   timestamps and do not reuse receipt identities bound to the previous commit.
9. Fresh IR011-S3-C-CENSUS-RUN-006 from 2026-04-01 in a new run directory: 148 dates, 24 clocks, 26 variants, 21,312 normalized records,
   3,848 decisions. No resume. Daily workers, streaming aggregation, decision sealing, independent verification, summaries A-E, final outcome-free
   preflight and evidence publication, executed sequentially. On memory exhaustion or an integrity failure STOP safely and do not restart automatically.
10. Publication: record all aborted-run dispositions, resource measurements, equivalence results and implementation evidence; publish the evidence
    and research record updates to strategy/iracs; verify local HEAD equals remote HEAD; report the actual worktree status; preserve unrelated Track B files.
11. Restrictions: no scientific rule change, protocol amendment, new variants, parameter tuning, current-date or future-date value access,
    SAFE or UNSAFE classification, SEY or UEY, scientific bootstrap or verdict, backtest or S4 execution.
12. Return the previously required S3-C results plus: the streaming repair commit, equivalence results, stress-test results, peak memory by
    stage, RUN-004 and RUN-005 dispositions, RUN-006 status, verification scope and results, deviations and remaining blockers.
    STOP at S3_C_READY_FOR_REVIEW.

The record hash binds this text as an integrity check; it is not independent authentication of the owner.
