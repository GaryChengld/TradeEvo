# PKC-C-S2-001 — Seal-only finalization and verification

Status: **ACCEPTED / CLOSED**

## Outcome

The existing completed PRIMARY and DELAY5 geometry artifacts were verified and sealed. No recovery, raw-source access, Java execution, repricing, outcome access, ADR/NSLR calculation, or C-S3 work occurred during finalization.

| Item | Verified identity or count |
|---|---|
| Original execution commit | `0ad2ced5e0db099e2ff44574145f7f05b91fb1c2` |
| Recovery implementation commit | `232876a2492edb401d70dac54552269bbc49e1b9` |
| Original finalizer implementation commit | `c861442a7f66e4aa8d284604fe8671d8daa2efd2` |
| Read-only verification implementation commit | `bd53ad3779580291b5f7beb51466d0c7e36bc0f3` |
| Preserved original inventory | `0651085d3bf1d6c2e11b5d2360eced90fbeec0a9b5a4762894a23ef34e428086` |
| Corrected superseding inventory | `7356143e23739221d1d239377ff74eec05b5e0c6397a55ecedfa815b67e2ee23` |
| Final seal | `131c1144a291db32d1c2b33915f39694c683d94fcd3cca52c74478ae2d7c2ab9` |
| PRIMARY geometry | 148 dates; 7,104 records |
| DELAY5 geometry | 148 dates; 7,104 records |
| Total geometry | 14,208 records; 3,552 scheduled clocks |

The corrected inventory explicitly supersedes the original inventory and records its snapshot digest. The seal binds both inventories' lineage, original and recovery authorization hashes, original execution and recovery commits, and the original finalizer commit. The later verifier commit is recorded separately and is not substituted into the immutable seal.

## Verification

The approved native Windows Python 3.12 virtual environment independently verified the existing seal and corrected inventory in a separate process. It authenticated the inventory snapshot and publication state, the supersession digest against the original inventory, the receipts, and the seal's bound implementation lineage. PRIMARY, DELAY5, summary, comparison, recovery-audit and baseline evidence checks passed.

The post-publication verifier regression suite passed 17 tests. Synthetic adversarial cases confirmed that an unrelated file addition and a corrupted seal payload fail closed. Legacy-only publication roots, mixed legacy/marker artifacts, supersession, and complete seal generation are covered.

The earlier `post-publication tree differs from the final seal inventory` failure was caused by the verifier filtering seal publication entries but not the filesystem snapshot. The read-only correction filters both consistently. It did not rewrite or republish historical artifacts.

The final seal retains two pre-existing uncommitted/quarantine records. They were included in the sealed publication inventory and left unchanged. Native Windows Standard Research Mode still does not provide OS-enforced filesystem isolation.

## Repository lineage

The seal-only implementation was first committed at `c596db0458a95fb420c096c0b90a5b0e97833f74`; its calendar-byte correction was committed at `c861442a7f66e4aa8d284604fe8671d8daa2efd2`, the commit bound by the seal. The post-publication verification correction and synthetic regressions were committed at `c359745b9f74314138431aeb0e6ae2a393b73556` and completed with the lineage checks at `bd53ad3779580291b5f7beb51466d0c7e36bc0f3`.

No source data or historical run files were changed during verification. C-S3 remains planned and unauthorized.
