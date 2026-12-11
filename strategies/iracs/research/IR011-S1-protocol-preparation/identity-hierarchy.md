# IRACS-SEQDECISION-0.1 identity hierarchy

This non-normative record explains the acyclic hash dependencies. Normative document ordering, content canonicalization, and framing are fixed by protocol clause SD-HASH-1. The seven-document `core-manifest.json` records each canonical document's byte length and SHA-256 and the resulting core hash.

```text
Seven normative core documents
              |
     protocol_core_hash
       /           \
      /             \
owner registration   stream registry
record/hash          (core + calendar identities)
      \             /
       \           /
        later receipt <--- traceability matrix/hash
              ^             (core + implementation/tests)
              |
  implementation commit + preflight evidence
```

The registration record is created and committed before implementation. It binds the core hash and written owner decision; it does not contain implementation- or test-derived identities. The traceability matrix is generated after implementation from the registered clauses and code/tests. Stream identities are generated only for an explicitly supplied ordered calendar, comparison, population, tier, and block length. S2 uses invented calendars only and labels those streams synthetic. The registration record is never edited to add later layers; receipts join the already established identities. No branch points back to the core or registration record.

The registration JSON uses UTF-8, sorted keys, compact separators, no BOM, and one final LF; its registration hash is stored in the adjacent `registration_record.sha256` file, avoiding a self-reference.
