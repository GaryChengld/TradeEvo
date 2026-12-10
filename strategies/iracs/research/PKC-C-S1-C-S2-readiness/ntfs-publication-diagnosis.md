# PKC-C-S2-001 native NTFS publication diagnosis

**Disposition: BLOCKED; no run resumption authorized.** Diagnosis used the failed run's existing outcome-free artifacts and a separate synthetic publication experiment. No source files were reopened, no prices were recalculated, and no existing partial-run artifact was changed or deleted. Only new synthetic diagnostic artifacts were created.

## Failure and publisher path

At 2026-12-10, the C-S2 runner failed while publishing PRIMARY geometry for 2026-05-29. `artifacts.publish()` had written and flushed `records.jsonl` and `manifest.json` under a unique `.quarantine-*` directory, closed both file handles, then called `Path.rename(stage, target)`. Windows returned `PermissionError: [WinError 5] Access is denied`. The expected content-addressed target did not exist when inspected after the failed process. The existing exception handler can recognize an already-present, byte-identical target, but it cannot recover this case where rename failed and the target is absent.

The code closes each staged file before the directory rename; the Java subprocess had already exited. Afterward, exclusive read-only opens succeeded for the staged manifest, records, and complete PRIMARY Java output, so no current conflicting handle remained. This cannot identify a short-lived handle or filter-driver condition at failure time. The target parent DACL grants the authenticated user Modify; the staging directory is owned by the same user and its protected DACL grants OWNER RIGHTS Full Control, plus SYSTEM and Administrators. These inspected ACLs do not show an obvious missing rename/delete right, but they do not prove the effective security decision at the instant of failure. The exact Win32 error does not identify whether an ACL, race, or filesystem filter caused the denial.

The synthetic reproduction called the same shared `artifacts.publish()` directory-rename path for 100 distinct invented artifacts on the approved NTFS volume. All 100 completed. Diagnostic artifacts are preserved at `C:\Workspaces\sharedData\IRACS\runs\PKC-C-S2-publication-diagnosis-20261210-001`. Inventory: 200 files, 200 directories; inventory SHA-256 `3d47fc4d33e618175cacc8a0f30d3beab87e503051cd15de313607c1a3f007c5`. Artifact identity-list SHA-256: `a575474c3ee770df1ca8ecce4b073e8657b928814536b49fb0eaf4e0fa1e681b`. The failure was not reproduced. The original cause therefore remains unresolved; the successful synthetic runs do not rule out an intermittent or path-specific NTFS/security-filter failure.

## Preserved partial run and integrity

Run root: `C:\Workspaces\sharedData\IRACS\runs\PKC-C-S2-001`. A read-only inventory of the current partial tree contains 77 files in 78 directories; canonical partial-inventory SHA-256 is `210d3a645bb577c863ea4c73c882c400087aa7c2511ce0f3936a4dba241c423a`. This is a diagnostic snapshot, not a final run inventory or seal.

- The preflight artifact is valid and has identity `629d5440d869633d73828aa1a33711d0d439c8c3aff5fff593f0fadd45e492c9`.
- 35 PRIMARY date artifacts are fully published and hash-verified: 1,680 geometry records across 35 dates.
- The May 29 staging directory remains present. Its manifest SHA-256 and expected content identity are both `55136660b27f25bdc8f65b143b426845fc04336f25845439742e795f22420a1c`; its records SHA-256 is `89196494948f664762ff8bb6b901fc1056f863252288b10df12ed638e3a035ae`. The manifest, record digest, canonical serialization, 48-row population, geometry schema, date, contract and pricer/configuration identities all verify. The matching target directory is absent.
- The preserved PRIMARY Java output contains all 7,104 expected records, validates against the frozen schema and identities, and has SHA-256 `d5109f7103361599ccda2dd1fc5ab0112f2bf97633931a3761eaab2ac5a51222`. Its paired 7,104-row decision-time input has SHA-256 `729fa37376eee5c2259763e65a9f30c2be0fe87da17c944a56ebfb226e5619b9`. The staged pricing-model bytes match the accepted IR003 SHA-256 `932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce`.
- Therefore all PRIMARY geometry results from the completed Java invocation remain recoverable without repricing: 35 dates are already published, one date is in the verified failed stage, and the rest remain in the complete verified Java output. This diagnosis did not republish them.
- DELAY5 was not started. No DELAY5 output, final summary, complete inventory, or seal exists. The run is not complete and no seal identity is assigned.

The failed attempt remains at the original run path, along with the exact owner receipt. No retry, resumption, overwrite, deletion, source access, or outcome access occurred during diagnosis.

## Smallest proposed correction

The 100 successful synthetic renames show that simply changing to another rename API is not supported by the evidence. A bounded retry may mask a transient denial but would not explain or reliably recover the observed failure. The recommended Windows-specific correction is a write-once commit-marker publication protocol, leaving the Linux publisher and existing scientific configuration unchanged:

1. Write each payload and manifest into a unique immutable attempt location using exclusive-create files; flush, close, and verify their hashes before exposing a commit reference. Never rename a directory into the content-addressed target.
2. Create a separate commit marker with exclusive-create semantics. The marker binds the logical artifact identity, payload location, manifest hash, record hash, schema, and lineage. Use a unique marker-attempt identity so an interrupted/invalid marker is preserved and a later, separately authorized recovery can publish a new marker without replacing it.
3. Readers accept only a fully parseable canonical marker whose own identity and every referenced payload hash verify. Ignore incomplete markers; reject conflicting valid markers. Keep the existing directory-based format readable for already published artifacts and use an explicitly versioned Windows adapter for marker-backed artifacts.
4. On recovery, validate and reuse completed payloads first. Do not rerun Java for verified PRIMARY results. Preserve incomplete attempts; if their payload bytes do not verify, stop for review rather than overwrite or delete them.

The marker changes publication mechanics only; it does not change geometry, pricing, input schemas, contracts, thresholds, or source lineage. It still cannot guarantee sudden-power-loss durability, which remains deferred. Implementation and any resumption require a new owner authorization bound to the recovery commit and protocol.

## Verification boundary and owner decisions

The synthetic experiment verified 100 successful directory-renames, not an OS cause for the historical failure. Post-failure exclusive opens show no current handle; historical handle state cannot be recovered. The full PRIMARY Java output is independently schema/population validated, but no final C-S2 run-level reconciliation or census seal can be claimed.

Owner decisions required before further work:

1. Accept or amend the proposed marker protocol and authorize its synthetic-only implementation.
2. After implementation review, authorize recovery of `PKC-C-S2-001`, prioritizing republishing the verified PRIMARY output without rerunning its Java pricing, and then decide whether to continue DELAY5 under the original scientific contract. Any receipt must bind the recovery implementation and preserve the existing receipt and partial run.

Until those decisions, the run remains BLOCKED and untouched.
