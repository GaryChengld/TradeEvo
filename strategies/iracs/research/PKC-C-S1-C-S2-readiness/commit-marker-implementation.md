# C-S2 Windows write-once commit-marker implementation

**Status: synthetic verification complete; no C-S2 recovery or continuation executed.** This Windows-specific protocol replaces directory rename for every publication made by `package_c_s2_windows.py`. `artifacts.publish()` and the Linux C-S2 runner are unchanged. Native Windows Standard Research Mode still has no OS-enforced filesystem isolation and does not guarantee sudden-power-loss durability.

## Publication contract

The logical artifact identity remains the SHA-256 of the canonical legacy `IRACS-MANIFEST-0.1` bytes. This preserves identities and keeps old `<root>/<identity>/manifest.json` plus `records.jsonl` artifacts readable. New Windows publications use:

```text
.iracs-attempts/<artifact-identity>/<attempt-uuid>/records.jsonl
.iracs-attempts/<artifact-identity>/<attempt-uuid>/manifest.json
.iracs-commits/<artifact-identity>/commit-<attempt-uuid>-<marker-sha256>.json
```

Payload files and the canonical `IRACS-WINDOWS-COMMIT-MARKER-0.1` marker are created with exclusive-create mode, flushed and closed. Payload hashes and manifest identity are checked before a marker is written. The marker binds artifact identity, unique attempt identity and path, manifest and row hashes, record schema and key fields. **No directory rename is used** in this Windows publication route. A reader accepts a payload only after canonical marker and payload verification; it accepts the legacy content-addressed layout, and if both forms exist requires byte-equivalent scientific payloads. Multiple complete markers are idempotent only when all immutable claims and payloads agree; conflicting claims fail closed.

An interruption before the complete marker leaves the attempt in place and classifies it as uncommitted. Invalid/incomplete marker files remain in the inventory as uncommitted evidence. A hash-valid but malformed marker or a marker whose payload no longer verifies is an integrity error. The recursive inventory records the complete filesystem tree and separates verified committed artifacts from uncommitted attempts/quarantines. Publication never cleans these records.

## Bounded PKC-C-S2-001 recovery procedure (not executed)

The original run remains blocked and unchanged. Any recovery requires a separately approved supplemental receipt bound to the recovery implementation, original execution and owner receipt, frozen configuration, source manifest, original partial inventory, and verified migration/output identities. The template command below emits only `OWNER_AUTHORIZATION_REQUIRED`; it does not inspect source files or the run directory.

After separate authorization, a recovery operator must:

1. Reauthenticate the original run inventory and preserve a copy of the pre-recovery inventory. Verify the 35 already published PRIMARY date artifacts through the legacy-compatible reader. Never overwrite them.
2. Verify the previously authenticated 7,104-row PRIMARY Java output against SHA-256 `d5109f7103361599ccda2dd1fc5ab0112f2bf97633931a3761eaab2ac5a51222`, its paired 7,104-row input against `729fa37376eee5c2259763e65a9f30c2be0fe87da17c944a56ebfb226e5619b9`, and exact schema/date/contract/pricer lineage. Reuse that output to publish only the missing PRIMARY date records. Do not invoke Java or reprice PRIMARY.
3. Preserve and separately classify the failed May 29 stage (`manifest`/artifact identity `55136660b27f25bdc8f65b143b426845fc04336f25845439742e795f22420a1c`; records SHA-256 `89196494948f664762ff8bb6b901fc1056f863252288b10df12ed638e3a035ae`). If it does not validate exactly, stop. Never replace or delete it.
4. Only after every PRIMARY date is verified and accounted for may a separately authorized continuation process the existing authorized sources for DELAY5 under the frozen configuration. Preserve the original execution and recovery receipts; do not change run ID or scientific lineage.
5. Before final seal, publish the recursive inventory with committed and uncommitted classifications. The final seal binds that complete inventory and the publication-state digest. Preserve failed attempts and all receipts.

This document does not provide authorization or implement/run the recovery. The implementation task did not inspect the original run, its partial files, raw sources, or pricing outputs.

Non-authorizing receipt template generation after this implementation is committed:

```powershell
$env:PYTHONPATH='strategies/iracs/src/python'
python strategies/iracs/tools/package_c_s2_windows.py `
  --recovery-receipt-template (git rev-parse HEAD) `
  > C:\Workspaces\sharedData\IRACS\authorization\PKC-C-S2-001-recovery.template.json
```

The generated template must be reviewed and separately approved. It is not an execution command. No recovery-runner invocation is authorized by this implementation task.

## Verification and limitations

The Windows synthetic test module exercises interrupted payload publication, hash/canonical verification, corruption, concurrent identical writers, idempotent retry, conflicting valid markers, recursive committed/uncommitted inventory, and legacy artifact compatibility. Tests use invented records in a temporary synthetic subtree of the approved NTFS test root. They do not inspect the actual failed run. These checks validate this implementation on the tested Windows runtime; Standard Research Mode is not a security boundary against the same user or a privileged process.
