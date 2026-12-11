# IR011 Amendment 001 and S3-B1 bounded integration completion

Status: **S3_B1_AMENDED_READY_FOR_REVIEW**. Synthetic verification only. No real historical artifact, census, scoring, SAFE/UNSAFE, bootstrap experiment, matching, repricing or backtest. `HISTORICAL_EXECUTION_ENABLED` stays `False`.

| Item | Value |
|---|---|
| Starting commit | `6184d603ff7b8f0ac6bb593cb919e53144af74c2` (S3-B1 accepted as the integration baseline) |
| Amendment registration commit | `1ca4c2cdee2a28ce0969737f856ca231cf1f784a` (before any amended implementation) |
| Accepted S2 implementation | `4ebc55d0fcbe89be306d6f04b58e2e9b845d57de` (unchanged evidence) |
| Superseded core hash (revision 1) | `0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967` |
| **New protocol core hash** | `aa0a236aeda22070db5df548eb9ad00e55330cfd27aa9e1387efdd381beda200` |
| **New registration hash** | `28e8ac9b7c819c2a23b3b8a97432b2283edb6dbad6aa2d944481c16e0baa9e0b` |
| Reason map | `IRACS-IR011-S3-REASON-MAP-2`, identity `ed4c6053676dcc2971c36bcc90626145085973ce88a95ca36b8f3adc1d85340e` |

## Amendment 001
Registered in `research/IR011-S1-protocol-preparation/amendment-001/` (seven amended core documents, manifest, registration record, [amendment record](../../IR011-S1-protocol-preparation/amendment-001/amendment-record.md) with exact old and new text). Revision 1 files are untouched. Registered before implementation as its own commit. The owner supplied no approval time and no signature, so both are `null`; the authorization is the written instruction named in the record.

Amended clause identities: `HEADER-1`, `HEADER-2`, `SD-STA-0`, `SD-STA-1`, new `SD-STA-7`, `SD-GATE-5`, `SD-EVO-1`, `SD-EVO-2`, `SD-EVO-3`, `SD-HASH-1` (directory wording), `VER-STRUCT`, `VER-FIELDS`, `SV-24`, `SV-25`, `SV-26`, `CONF-1`. Variant registry, parameter register, comparison registry and statistical method are byte-identical to revision 1.

Scientific effect, stated plainly: V21 to V24 (P4U, P4A) were NOT_EVALUABLE without exact decimal quantiles. They are now evaluable, so PCMP4 can produce a verdict. Some clock cells can still be locally absent (rank above n, invalid geometry, exact-order mismatch) and then WAIT for P4U and P4A. This is not claimed to leave inference unchanged. Nothing else changes: 26 variants, thresholds, limits, conflict rules, persistence, designations, margins, floors and the bootstrap are untouched.

## F01 to F05 dispositions
| ID | Disposition |
|---|---|
| F01 selection authorization | The broker now registers every forecast record it authenticated for a decision context. `issue_selection_token(ctx, model, pool, profile, limit, clock, side)` takes no selected list; the sealed selection comes from the authenticated record and the token binds forecast row hash, input digest, model, pool, profile, limit, clock, side, date and context. The adapter rejects a caller row whose selection or hash differs from the sealed one. Tests: caller-supplied selection (TypeError), unserved key, record without paths, token before the forecast was read, forged token fields, stale context, dropped, substituted and n-only forged rows |
| F02 current input integrity | Forecast `inputDigest` must equal the support-record digest. Value rows are checked at the broker boundary: source is a SHA-256, `joint` equals the registered `sha256(canonical([VALUES, day, minute, contract, source]))`, contract equals the manifest declaration, PCS and CCS agree on anchor, source and joint, MAE is monotone across gate horizons. Value-source versus support-digest relation cannot be verified on synthetic data and is an explicit S3-B2 check |
| F03 quantile witnesses | Stored witness MAE, anchor, rank, state, joint, set membership and exact ordering are validated. Rounded or float `bp` is reported as a diagnostic (`bp_diagnostic`) and neither authorizes nor blocks. Equal exact values share an order statistic (tie test). Exact-order mismatch is local absence, reported, never repaired. Witness corruption fails closed. Exact rational path enabled for synthetic verification only |
| F04 availability | Reported separately per record and per predictor: current inputs available (checked against the support record, not inferred from the reason), valid estimate, geometry, and the registered supported flag. Gate success is counted separately. Taxonomy priority preserved |
| F05 pairwise populations | `pairwise_populations` per PCMP1 to PCMP5: supported A, supported B, common support and unsupported counts. A test shows pairwise common support differs from all-predictor common support |

## Reason map and the support-population finding
The taxonomy map is retained and its producer semantics were checked against `matching.py` (see [reason-code-mapping-v2.md](reason-code-mapping-v2.md)). The S3-B1 proposal to count `INSUFFICIENT_SUPPORTED_DATES`, `INSUFFICIENT_COMPARABLE_DATES` and `OUTSIDE_CONSTANT_SUPPORT` as "causal available" would have enlarged the supported population against the registry's own April to June example and SD-EST-10 (a policy can decide). I did not implement that. The registered supported flag is a valid estimate with complete current inputs. Current-input availability is still reported on its own. Owner confirmation requested; the alternative is not implemented. This does not change the registered population, so no stop was needed.

## Exact-Q implementation status
Enabled for synthetic runs: manifest declares structural capability per predictor; exact rational Q in records; S2 policy and engine accept Fractions (exact conversion). Decisions on Decimal quantiles are byte-identical to the accepted S2 implementation on 1,040 invented decisions ([check](evidence/s2-decision-identity-check.txt)). The three classes are tested: structural absence NOT_EVALUABLE, local absence WAIT, integrity fail closed, and a later missing quantile never alters an earlier entry.

## Boundaries
Chronological broker retained. Value files are authenticated at the permitted boundary (inventory hash and size) and the historical value ledger is never loaded whole. The policy receives normalized records, never capabilities. WSL2 Landlock and seccomp probe repeated on the amended code: census completed inside the sandbox, seal `79e4f23e...1944`, forbidden reads, writes and sockets denied ([output](evidence/os-isolation-probe-output.json)). Real-manifest isolation remains unverified. Windows ACLs untouched.

## Test results
- Targeted and S3-B1: `test_ir011_amendment001`, `test_ir011_s3b1`, `test_ir011_s3b1_amended`: 75 tests OK on Windows and in WSL ([output](evidence/amended-test-output.txt)).
- S2 regression `test_ir011_s2`, `test_ir011_s2_repair002b_unit`: 48 OK ([output](evidence/s2-regression-output.txt)).
- Not rerun: the full S2 statistical experiment and `test_ir011_s2_repair002b` (no scientific requirement changed for them; decision identity checked instead).

## Revised receipt drafts (all unauthorized)
Bound to the amended core and registration, with separate structural, census and scoring authorities. `s3_integration_commit` and manifest identity are null, `os_isolation_tested` is null. Drafts: structural v3 `561b580c5cc0812d81f44f37a4694038e5cd801d39aaaa3f450f851014d37b2e`, census v3 `7840f9a7b91616ba594ea24553c7b38fe8b4cbdf250e730ce39f33ec5acf0093`, scoring v3 `42fd898024f656b9d76d06d266cd9161ef1afd4ff3ceab7e5da6a63c3d836592`, manifest template v2 `96d63011f525213027c1a52fe390d6dfa4dbb30fc192370fce77b2f88b764944`. A scoring receipt never validates in this code. Receipts bound to revision 1 are rejected.

## Remaining owner decisions
1. Confirm the registered supported-population flag (valid estimate with complete current inputs) or direct a different reading (needs its own review).
2. Decide whether an exact-order mismatch should remain clock-local absence (implemented) or fail closed.
3. Authorize the real structural inspection receipt (separate from census and scoring) and bind the final S3 commit.
4. Authorize enabling HISTORICAL execution (code change) only after S3-B2 prerequisites.
5. Confirm D6 guard-cell reading and D10 hashing scope for the real manifest.

See [s3-b2-prerequisites.md](s3-b2-prerequisites.md) for S3-B2 and S4 requirements, and blockers.
