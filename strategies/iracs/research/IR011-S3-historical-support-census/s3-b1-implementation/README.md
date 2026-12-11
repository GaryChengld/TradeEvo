# IR011-S3-B1 Outcome-Free Integration: implementation report

Status: **S3_B1_READY_FOR_REVIEW**. Synthetic verification only. No real historical artifact, outcome, census or score was touched. Base commit ddba772; S2 implementation 4ebc55d; core hash 0f48fa7a...8967.

## Implemented (`src/python/iracs/`)
| Module | Role |
|---|---|
| `s3_exact.py` | Exact decimal parsing (no floats), pass indicator, m_h, J, n, exact rational Q, witness and rank checks |
| `s3_reasons.py` | Reason-code map (D4), fail closed |
| `s3_broker.py` | Deny-by-default restricted broker with separate capabilities |
| `s3_normalized.py` | Read-only adapters, joins, derived normalized risk record |
| `s3_receipts.py` | Fail-closed receipt validation and unauthorized drafts |
| `s3_runner.py` | Outcome-free census runner (no S2 outcome engine import) |

## D1-D11 dispositions
| ID | Disposition |
|---|---|
| D1 | Implemented with every restriction: earlier dates only, release lineage and availability, sealed-set membership via tokens bound to one decision context, exact identity checks, chronological contexts, no whole-ledger load |
| D2 | Exact rational Q is computed as a diagnostic. It is not "exact decimal Q" and is non-terminating in general, so an SD-STA-1 amendment is needed. The affected P4U/P4A path is **stopped** (NOT_EVALUABLE); amendment proposed, not applied ([proposal](proposed-sd-sta-1-amendment.md)). Sealed witnesses are never replaced |
| D3 | No quantile-only fallback. Gates use exact integers m_h, J, n |
| D4 | Mapping defined ([mapping](reason-code-mapping.md)); one column awaits owner confirmation |
| D5 | PRIMARY, SHARED, Profile B, limit 1.00; R0, REF, REF-ALL; R1 and R2 skipped unread; 24 clocks, 26 variants |
| D6 | Recorded guard cells only, no recomputation, no transfer between models (REF-ALL stays NOT_RECORDED) |
| D7 | This implementation (code and synthetic tests only) |
| D8 | DELAY5 denied; configuration robustness stays NOT_ASSESSABLE |
| D9 | [Manifest template](draft-s3-artifact-manifest.json) reuses inherited identities; inventory generated only under a structural receipt |
| D10 | Hashing is a separate capability; hashing of the values kind is denied in the broker |
| D11 | Probe passed in WSL2 on synthetic data (below). Repetition on the real manifest is still required |

## Normalized risk adapter
Pass indicator `MAE_i,h x S_current <= a_h x ISD_current x S_i`, exact rational. It derives m_h, J, n; checks completeness, exactness, n and identity; never drops incomplete paths or alters n. It matches an independent integer reference (no shared code) on 40 random sets and on every ESTIMATED synthetic record. Derived records are labelled `DERIVED_S3B1_NOT_A_SEALED_IR010_ARTIFACT` and carry a record hash.

## Exact quantile status
Rank, witness membership, exact ordering and stored-bp consistency are checked (statuses CONSISTENT, CONSISTENT_UNSUPPORTED, RANK_MISMATCH, ORDER_MISMATCH, WITNESS_*, BP_*). Exact Q is not a decision input: `EXACT_Q_DECISION_USE = False`, V21-V24 NOT_EVALUABLE. No float fallback.

## Isolation and broker
- Broker (software, in process): exact inventory, hash and size check, traversal and symlink refusal, root containment, evaluation/delay5/evidence kinds refused, separate capabilities, monotonic decision contexts, release boundary, forged-token rejection. Policy modules receive projected records only. Limit: it protects a cooperating process; it cannot stop code that bypasses it.
- OS level: WSL2 Ubuntu-22.04 (kernel 6.6.87.2) with the repository's `iracs.sandbox.restrict` (Landlock plus seccomp). With only 48 manifest files granted (the last date's values withheld), the full census **completed inside the sandbox** with the same decision seal as on Windows (`8f5ec2e5...ce3c`). Reads of the evaluation decoy, the ungranted final-date values and `/etc/hostname`, writes outside the output directory, and socket creation were all denied; a granted file still read. Evidence: [probe output](evidence/os-isolation-probe-output.json). Limit: synthetic only; file placement (ext4 vs `/mnt/c`) and real file counts must be re-tested at S3-B2. Windows ACLs untouched.

## Receipt validation
The validator rejects: drafts, identity mismatch, any binding mismatch (core, registration, S2 and S3 commits, manifest, calendar, traceability, environment), HISTORICAL tier, a structural receipt carrying values, a census without a passed structural identity, missing release restrictions, missing signature or timestamp. The runner also binds the receipt calendar hash to the manifest calendar. Revised drafts stay unauthorized (null approval, signature, timestamp).

## Synthetic test results
`tests/test_ir011_s3b1.py`: 49 tests OK on Windows and in WSL ([output](evidence/s3b1-test-output.txt)). Regression `test_ir011_s2` + `test_ir011_s2_repair002b_unit`: 48 OK ([output](evidence/s2-regression-output.txt)). The full S2 experiment was not rerun. Mutation checks (inclusive threshold, date boundary) were caught by the tests; the date-boundary test was added after the first mutation survived.

## Protocol compatibility findings
1. SD-STA-1 needs an amendment for rational Q.
2. SD-GATE-5 says "stored record"; m_h and J are derived, not stored. Proposed reading: derived records are acceptable evidence. Owner confirmation needed.
3. The causal-availability column in the reason map is a proposal.
4. The `limit` text format ("1.0" in fixtures) and the pool/profile fields must be confirmed at real inspection.
5. The relation between value-row `source` and inputDigest is unverified; integrity uses the support-record digest and the quantile `joint`.
6. UNTIL_1545 is excluded from gates.

## Revised draft identities (unauthorized)
- Structural receipt v2: `9c3ad73416308115c28ceca60206dfdec8b51ce90b3ed5404f47f4cb4bcc2821`
- Census receipt v2: `845a1b3506fe36033c52c5174f9ff4b617a9e6f6e65f31e3bfc63bf1ca7e5f19`
- Manifest template: `c37993963e58db291195cbd631e5ec73dc555cd470fbbe7ecdcb2e75e734894f`
- `s3_integration_commit` stays null: a commit cannot name itself. Set it to the S3-B1 commit when authorizing.

## Remaining owner decisions and blockers
Decisions: approve or reject the SD-STA-1 amendment; confirm the reason-map causal column; confirm the SD-GATE-5 reading; authorize the real structural inspection (separate receipt); bind the real S3 commit; authorize enabling HISTORICAL execution; repeat the isolation test on the real manifest. Blockers: B2 (receipts unauthorized), B4 (REF/REF-ALL guard), B5 (exact Q, now the amendment), B6 (S4 traceability).
