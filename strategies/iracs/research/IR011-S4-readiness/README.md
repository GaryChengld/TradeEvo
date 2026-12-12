# IR011-S4 readiness (work register; S4 is NOT authorized)

No scientific execution, outcome join, SAFE/UNSAFE, SEY/UEY, bootstrap, verdict, matching, repricing or backtest. Identity derivation, document analysis and bounded synthetic tests only. Amended core `aa0a236a...da200`. S3 is CLOSED (`../IR011-S3-historical-support-census/s3-closure/s3-closure-record.md`); closure does not authorize S4.

## Files

| File | sha256 |
|---|---|
| `amended-core-traceability-matrix.json` (revision 2, generated) | `a9275a884fd8428e5647fa5f8ad99bd7af8e50a48b9933cb0f7edc64388a7bed` |
| `unit-resolutions.json` (reviewed input to the generator) | `25654613686d2b183ca69e6e3c1ea829743ae17975d2b05d0614fac30332d517` |
| `unit-evidence-test-run.txt` (every test module the matrix cites, run) | see file |
| `stream-registry-exploratory-148.json` | `31aab49cef24522fc9896dc7840b031596cc09e8886097c2db6f111fc8b4e150` |
| `stream-registry-verification.json` | `f1694507311808d612231670db72560da425b2cdcf729fcb3dfb8b0a991e8f60` |
| `scoring-artifact-manifest-draft-unauthorized.json` | `44fb93fa4ec0ab3bd9a5181c4b28802fbeaef94d382d00296413ce702f0892c1` |
| `draft-scoring-receipt-v4-unauthorized.json` and `draft-scoring-receipt-v4-validation-refusal.txt` | `4a27d4996df2d06c8846eb08502f399a6a8e3f1747136f6406d2643b55523cea` |
| `preflight-stage-a-report.json` | `da3e0874b4a4c173e1da842729f7c06549327cb109d4a8d3a4505ce63e692148` |
| Code | `src/python/iracs/s4_preflight.py`; tools `generate_ir011_a001_matrix.py`, `ir011_s4_readiness.py`, `ir011_s4_run_referenced_tests.py` |
| Tests | `test_ir011_s4_unit_evidence.py` (20), `test_ir011_s4_preflight.py` (5), `test_ir011_s4_readiness.py` (5) |

## Register of work and its resolution

### 1. Traceability, reconciled (generated, not hand-edited)

191 units = 181 S2 units + 4 new units of Amendment 001 (`SD-STA-7`, `SV-24`, `SV-25`, `SV-26`) + 6 amended texts that carry no clause marker (`HEADER-1`, `HEADER-2`, `SD-STA-0`, `VER-STRUCT`, `VER-FIELDS`, `CONF-1`; identified by their amendment-record section, mapped without touching the frozen core). The previous count of 185 omitted the six.

| Quantity | Value |
|---|---|
| Units | 191 |
| Applicable to the S4 pre-scoring stage (units minus deferrals) | 179 |
| Deferred to a later authorized stage (preserved, **never counted as verified**) | 12: `PRM-MISS`, `PRM-NCONF`, `CR-T`, `VR-3b`, `VT-3`, `VT-4`, `VT-5b`, `VT-5d`, `CP-1` to `CP-4` |
| Descriptive properties (S2 classification, no code or test required) | 6: `PRM-GATE`, `SD-CON-3`, `SD-EST-8`, `SD-GATE-6`, `SD-SCO-4`, `SM-7` (`PRM-GATE` and `SD-GATE-6` are mapped anyway) |
| Units needing code and test mapping | 173 |
| Mapped to existing code and a test (every reference verified to exist) | **173** |
| Units needing independent inference verification | 77 |
| Independently verified | **77** |
| S2 evidence reused unchanged (same text, CONFORMANT) | 156 |
| Changed by Amendment 001 | 8: `SD-STA-1`, `SD-GATE-5`, `SD-EVO-1`, `SD-EVO-2`, `SD-EVO-3`, `SD-HASH-1`, and the deferred `VT-4`, `CP-2` |
| Requiring a real-artifact structural preflight | 3 (`SD-HASH-1`, `SD-STA-1`, `SD-STA-7`); evidence recorded for 3 |

**What the 100% means.** All 173 applicable units are mapped and all 77 inference units are independently verified, on evidence the generator checks exists. **The S4 completeness rule (verification-and-traceability section 3) is nonetheless NOT satisfied**: one blocker remains (section 3 below). Mapping is not authorization.

How the former gaps were closed:

- **20 not-located S2 units.** The S2 text was a multi-line requirement. A whitespace-normalized multi-line comparison now locates 17 as UNCHANGED in both revisions; they reuse their accepted S2 evidence. Two (`VT-4`, `CP-2`) are CHANGED by Amendment 001 (the exact-decimal to exact-rational wording) and stay deferred, flagged to follow the amended text at their later stage; this was a previously unreported change. `PRM-GATE` has no defining row in the frozen register: see section 4.
- **Changed and new units** (`SD-STA-1`, `SD-GATE-5`, `SD-EVO-1..3`, `SD-HASH-1`, `SD-STA-7`, `SV-24..26`) were reviewed against the amended text and mapped to named functions and tests in `unit-resolutions.json`, including real-artifact evidence (S3-B2 structural receipt, S3-C census, independent verifier).
- **Units with no test** (`PRM-COV`, `CR-F1`, `CR-F3`, `CR-F9`, `CR-V4`, `PRM-SAFEN`, `SCMP1`, `VR-2`, `PRM-AMEND`, `VT-5c`, `VT-2`) received existing tests or new bounded synthetic tests in `test_ir011_s4_unit_evidence.py`: boundary-exact floors on a full-calendar denominator, the registered failure order, a grid of every verdict boundary against a registry-text reference, order-statistic ranks, stream and core-hash recomputation.
- **Nine inference units** (`SM-13`, `SM-19`, `SM-21`, `CR-M1`, `CR-M2`, `SD-STA-7`, `SV-24`, `SV-25`, `SV-26`) now rest on standard-library references that do not import the code under test (ranks by integer ceiling, SM-18 stream identity by hashlib, SD-HASH-1 core hash, the verdict rules as written in the registry, exact cross-multiplication) and on the independent census verifier (`tools/s3c_independent_verify.py`, confined run PASS, `10663ed3...b38fb3b8`).
- **`SM-19`, `VT-5a`**: the binding of stream registry, matrix, method and implementation commit by the receipt is now enforced by `s4_preflight.binding_mismatches` and tested (every binding changed, missing or malformed is rejected; null bindings never pass). **`VT-2`**: the matrix carries clause text hashes, code, tests, independence and status per unit, and the completeness rule is a tested gate (`completeness_blockers`).

### 2. Stream registry (unchanged, still verified)

83 EXPLORATORY ids recomputed independently (SM-18) equal the production derivation; the core hash and calendar hash match the registered and census-receipt values; every registered secondary id maps to a stream. No stream was drawn.

### 3. Remaining blocker (one)

`SD-SCO-2` (label-contract compatibility). Estimator, geometry, ADR-mapped and NSLR input contracts are shown compatible on the real artifacts by S3-B2 and the S3-C census. The **outcome/label artifact schema** has never been inspected, so compatibility with `classify_outcome` is shown only on synthetic data. Resolving it needs **owner grant G1**: a structural-only inspection receipt for the outcome (evaluation) artifacts (schema, identities, lineage and coverage; no outcome value). Nothing was opened.

### 4. Frozen-text interpretations needing owner acknowledgement (not blockers)

- `PRM-GATE`: SD-GATE-5 cites `PRM-GATE-*`; the register has no such row (accepted at S2 closure as a documentation defect). Traceability reads it as the gate parameter family `PRM-RLV`, `PRM-QLV`, `PRM-RANK`, `PRM-AD2`, `PRM-RHO1`, `PRM-RHO2` (S2 finding AF-12), each CONFORMANT with code and tests. The frozen core is not edited.
- `VT-5a`: S2 finding AF-11 (reference resampler authored in the same commit as the production code) is not removable; compensating independent evidence (standard-library recomputations) was added. `PRM-SAFEN` (A-side floor) and `SD-GATE-6` (n = 30 example) were accepted at S2 closure.
- `VT-4`, `CP-2`: their later-stage evidence must follow the amended wording.

### 5. S4 implementation, scoring manifest and preflight (prepared, not executed)

- **Implementation** is the existing frozen engine (`seqdecision_*`: decisions sealed in RUN-006, `join_outcomes`, `evaluate_comparison`) plus `s4_preflight.py` (binding negative checks, the completeness gate, the draft-manifest validator). The scoring path stays disabled in `s3_receipts` (`SCORING` never validates). No scoring entry point was added. A final S4 implementation commit, bound in the receipt, does not exist.
- **Scoring manifest draft** (`scoring-artifact-manifest-draft-unauthorized.json`): decision side bound to the sealed RUN-006 identities; the outcome inputs name their roles and their required grants and carry no path, hash or length.
- **Preflight procedure.** Stage A (outcome-free, repository identities only; run, `preflight-stage-a-report.json`): core hash, calendar hash, stream registry, matrix, completeness gate, draft refusal, binding negative checks including a receipt bound to the superseded core. Stage B (real artifacts; **NOT RUN**): outcome-artifact identities and lineage, label-contract schema (`SD-SCO-2`), the production runner path through sealing, join and evaluator entry points, and the negative checks against the real receipt. Stage B needs grant G1 and the S4 implementation commit.
- **Unauthorized receipt draft** (`draft-scoring-receipt-v4-unauthorized.json`): status `DRAFT_UNAUTHORIZED`, authorization null, grants empty, `access.outcome_artifacts` `NOT_GRANTED`, `s4_implementation_commit`, `s4_preflight_hash` and `artifact_manifest_sha256` null, completeness rule not satisfied. `validate_receipt` refuses it; tests assert it can never validate.
- **Registered consequence to expect** (not changed): REF per-cell guards are UNRESOLVED and REF-ALL is NOT_RECORDED, so a comparison that uses REF-ALL (PCMP1, B = V11) can end only INCONCLUSIVE with reason `GUARD`.

## Owner decisions and grants genuinely required before S4

1. **G1** (blocker): grant a structural-only inspection of the outcome artifacts (section 3).
2. Acknowledge the interpretations in section 4.
3. Later, separately: review the S4 implementation commit and the inventoried scoring manifest, then decide whether to authorize scoring.

## Independent audit handoff

An auditor with no access to this conversation should: (1) recompute the amended core hash from `amendment-001/*.md` with the SD-HASH-1 framing (`tools/ir011_s4_readiness.py::independent_core_hash`); (2) rerun `tools/generate_ir011_a001_matrix.py` and `tools/ir011_s4_readiness.py` and compare the file hashes above; (3) read `unit-resolutions.json` against the clause text and confirm each named function and test supports its clause (the generator proves existence, not adequacy); (4) run `tools/ir011_s4_run_referenced_tests.py` on the matrix and compare with `unit-evidence-test-run.txt`; (5) confirm the sealed S3 artifacts are unchanged against `run-006/census-complete.json` and `confined-census-artifact-hashes-after.txt`; (6) confirm the confined verification report binds verifier commit `5b29e77d`. Handoff location: this directory, with the S3 side in `../IR011-S3-historical-support-census/s3-closure/`.

## Status note, S4 readiness completion (appended)

Sections 3 and 5 above describe the state at the first readiness round. They are superseded by `final/README.md`: G1 was granted and used for a structural-only
inspection (RUN-001, RUN-002), SD-SCO-2 is resolved, the matrix is revision 3 with no completeness blocker, the scoring manifest is inventoried, Stage B passed and
the S4 production runner is complete and gated. Scientific scoring remains unauthorized. Earlier files in this directory are preserved unchanged.
