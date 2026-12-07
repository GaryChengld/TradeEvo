# Cross-track exposure audit

Track A reference `1de04c3a77df2de0805e3343d015e70452f216f9` contains the unchanged, user-approved exposure registry from `d7dec580399915af70f36dbe8376fccd6cffd381`. The registry documents sealed file names from a dated metadata scan and reports limits on indirect observations. MR039 read those committed records through Git. It did not enumerate the sealed directory or read any protected file, checksum or instrument path.

| Classification | Verified scope | Eligibility for this confirmation |
| --- | --- | --- |
| A — EXPLORATORY_EXPOSED | 148 Track B dates. Track A used 146 and excluded Apr 1 and Apr 2 from its engine. Track B inspected both exclusions. | 0 |
| B — SEALED_HOLDOUT | Seven files recorded by Track A on Dec 7. The older five-file count refers to the Dec 3 inventory. Seal and unassigned status remain in effect. | 0 |
| C — UNTOUCHED_CANDIDATE | No registered date with documented, cross-track positive non-exposure clearance. | 0 |
| D — PROSPECTIVE_NOT_ENROLLED | No dates assigned or enrolled. The prospective calendar rule is dormant. | 0 currently |
| E — EXPOSURE_UNKNOWN | Unenumerated dates and unverified external/manual/dashboard exposure. The available records do not establish a complete population count. | Ineligible pending independent evidence |

The Track A inventory says it knew of no development/paper-trading review of post-seal market paths, signals or economics as of the audit date. That is a bounded registry statement. It cannot attest to what an individual saw off-platform, through manual watchlists, dashboards, other accounts or external analysis. The registry is an append-only research governance specification and initial register. Audited per-file access enforcement and a complete cross-track event feed remain operational prerequisites. Track A reuse, including pricing calibration of part of the reference range, cannot produce an independent C02 sample. MR012 remains a distinct, unactivated design with its own strategy identifiers and 500-slot calendar.

For future authorization, treat exposure as monotonic. Append all manual review, dashboard, paper-trading, strategy and research access events, with provenance and actor/role. A steward must positively reconcile scope and access across these sources before calling a session untouched. Keep the seven known sealed files outside this proposed cohort. Exposure or custody breach during an enrolled study requires a documented invalid disposition, preserving the original schedule and record.

Sources are the pinned Track A [registry](../../../../../strategies/odte-spx-credit-spread/development/data-exposure-registry.md) at the revision above, the [MR012 observation protocol](../MR012-candidate-freeze-readiness/observation-protocol.md), and the MR039 external date inventory. The Track A register is available in the pinned Git revision even where the Track B branch does not contain its path.
