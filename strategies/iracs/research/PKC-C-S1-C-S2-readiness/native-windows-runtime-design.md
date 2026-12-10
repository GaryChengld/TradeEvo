# IRACS native Windows runtime review — design proposal

**PROPOSED — NOT IMPLEMENTED. Design-only review. No historical execution.**

## Decision

Make native Windows a supported research host without making WSL a dependency. Keep scientific code, JSONL schemas, exact-decimal rules, artifact identities, source authorization, and outcome boundaries platform-independent. Add a small Windows runtime adapter for process confinement and NTFS publication; do not change features, matching, pricer settings, thresholds, or research parameters.

The current C-S2 runner remains blocked until a native Windows backend is separately accepted, implemented, and verified. Do not use the WSL/bwrap runner on Windows or silently fall back to an unrestricted process.

## Prior storage evidence

IR009-S01 stopped on April 17, 2026 when publication of L2-SUPPORT failed with `PermissionError [Errno 13]`; on April 28 an OPEN receipt publication failed similarly. One same-volume synthetic rename probe passed, but the later failure recurred. Both quarantine stages, committed DECIDE/support artifacts, and the original Windows run were preserved. The failure cause was not established. A separately authorized copy to native ext4 was hash-verified and retained the original Windows evidence. These results concern access through WSL's mounted Windows volume; they do not establish how native Win32 publication behaves on NTFS. Do not delete, replace, replay, or reinterpret those artifacts.

## Smallest proposed architecture

1. **Keep shared contracts unchanged.** Python venv, Java 25, Maven wrapper, exact JSONL canonicalization, source identities, configuration hashes, phase receipts, and scientific estimands remain as specified. Pin the Python version and dependency hashes in the venv setup; record Java vendor/version, Maven wrapper identity, timezone database, Windows build, NTFS volume identity, and runtime backend in an operational receipt separate from the scientific configuration.
2. **Add a platform-neutral worker-launch contract.** Keep role input/output schemas and `run_worker(input_manifest, output_root, role)` behavior independent of the OS. The existing Linux backend remains Landlock/seccomp where explicitly selected. A Windows backend must launch the Java geometry CLI in an AppContainer with no network capabilities, an explicit package SID, low integrity, and ACL grants only for the exact staged input, read-only Java runtime/classes/dependencies/pricing config, private temp, and designated output directory. Do not grant broad `ALL APPLICATION PACKAGES` access. Keep raw sources and outcome roots outside the worker's accessible ACL set.
3. **Contain the process tree.** Create the worker suspended, assign it to a non-breakaway Job Object before resume, set `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` and `JOB_OBJECT_LIMIT_ACTIVE_PROCESS=1`, and retain no inheritable job handle. Reject or record any unexpected child process. Build/Maven runs stay in the trusted coordinator; only the already-built CLI runs in the restricted role. A small native launcher may be needed because Python's standard library does not establish this token/job boundary. No administrator token is needed at run time; profile/ACL provisioning must be a separately reviewed setup step.
4. **Preserve role separation.** Trusted provisioning authenticates only the authorized source manifest and creates a minimal sanitized decision-time projection. The geometry worker receives the T-only SPX/VIX row, pricing configuration and runtime dependencies. It never receives raw-session files, future bars, risk magnitudes, forecasts, ADR/NSLR, P&L, or protected paths. Any later estimator/value roles keep separate schemas and ACLs. Authorization receipts bind task/run, implementation commit, frozen scientific configuration, source manifest, runtime/backend identity, authorized roots, worker SID/ACL manifest and artifact destination.

Microsoft documents AppContainer's capability and DACL boundary, low-integrity behavior and network isolation; Job Objects provide process-tree limits and kill-on-close; file reparse points require explicit handling. References: [AppContainer](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer), [Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects), [reparse-point operations](https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-point-operations).

## NTFS publication and recovery contract

- Use an owner-approved local NTFS active root (the existing `C:\Workspaces\sharedData\IRACS` root is a candidate, subject to volume and ACL preflight); do not use a network share, sync folder, reparse target, or WSL mount as the active root. Keep the root configurable. Any alternate root requires an authorization receipt that binds it.
- Stage each artifact in a unique quarantine directory on the same volume as its content-addressed destination. Create files exclusively, write canonical bytes, flush file handles, close handles, verify record counts and hashes, then publish with a same-volume no-replace directory rename. Never use copy/delete, replacement, overwrite, or a cross-volume rename as fallback. `MoveFileExW` supports same-drive directory moves and a write-through flag; the Windows implementation must test the selected API on the owner's actual NTFS volume before claiming the recovery contract. See [MoveFileEx](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexa), [moving directories](https://learn.microsoft.com/en-us/windows/win32/fileio/moving-directories), and [FlushFileBuffers](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-flushfilebuffers).
- Resolve all artifact paths under an opened root, verify volume identity, reject reparse points at every path component, and use handle-based identity checks to avoid junction/symlink substitution races. Do not rely on string prefix checks alone. Microsoft documents `FILE_FLAG_OPEN_REPARSE_POINT` and related reparse handling [here](https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-point-operations).
- Keep the append-only phase journal and DECIDE/OPEN/RELEASE semantics. On restart, authenticate the journal and full immutable inventory, verify every committed artifact, reuse committed phases, and refuse mismatches. If a target already exists, accept only exact matching content and lineage; otherwise preserve quarantine and stop. Persist a complete inventory listing every pre-seal file and hash in the immutable seal, with an explicit self-exclusion rule. Preserve all failure evidence and original run IDs.
- Treat process termination and simulated phase failures separately from sudden-power-loss durability. Do not claim power-loss durability solely from a successful rename or file flush; test and document the exact supported guarantee. Never silently fall back to Linux/ext4 or WSL storage.

## Required synthetic acceptance checks

Before any native Windows historical authorization: prove the worker token is the expected AppContainer/low-integrity identity, Job Object membership and limits are active before Java resumes, network is denied, and no process escape is possible in the tested configuration. Run the actual Java CLI on invented rows and verify exact output/parity. Use existing host decoy files for denied raw-source, future/outcome, unauthorized-date, protected-path, registry, network, child-process and output-path probes; verify allowed staged inputs work. Include traversal, junction, symbolic-link and hard-link attempts, tampered/corrupt artifacts, wrong receipt/config/root, and ACL inheritance errors.

Exercise NTFS publication repeatedly with unique synthetic records, concurrent same-identity writers, target collisions, disk-full/permission-denial injection, and interruption before flush, after flush/before rename, after rename/before journal release, and after release. Reopen from a fresh process, verify complete inventory hashes, reuse committed phases, and preserve quarantine on conflicts. No destructive power-loss simulation is part of this design. Native Windows tests must run as the owner's non-administrator account and verify no broad privilege or security-setting changes are required.

## Minimal implementation packages and gate

1. Platform-neutral artifact-store and worker interfaces plus contract tests shared by existing Linux and proposed Windows backends.
2. Native Windows AppContainer/Job Object launcher and exact-file ACL provisioning helper.
3. Native NTFS atomic publisher/recovery adapter using the same canonical artifact contract.
4. C-S2 Windows runner selecting the backend only from a separately owner-approved operational runtime manifest; preserve the frozen scientific config and original receipts.
5. Synthetic end-to-end isolation, parity, publication and restart tests on this actual Windows host.

Historical execution remains blocked until all synthetic acceptance checks pass, the actual active root/ACLs and Windows runtime are recorded, and a new owner receipt authorizes the native Windows backend and root. This design itself grants no source or outcome access.

## Decisions for owner review

- Approve AppContainer plus Job Object as the required worker boundary, or choose Windows Sandbox if Java compatibility or the threat model requires a VM boundary. Do not weaken to an unrestricted child process.
- Approve the active NTFS root and whether the existing sharedData root is sufficiently private; otherwise name a local private path.
- Define the durability claim required after sudden power loss. The public user-mode file APIs and synthetic process-interruption tests do not, by themselves, prove power-loss persistence of directory namespace updates.
- Approve whether a small native launcher may be added and maintained, and whether Windows SDK build tools are available without administrator privileges.
- Separately authorize implementation and synthetic verification after this design review. Keep WSL installation stopped.
