# IR011 S2 — Sequential decision engine

**Status: READY_FOR_REVIEW — synthetic implementation and verification only**

## Registered identity and boundary

S2 implements registered protocol `IRACS-SEQDECISION-0.1`, revision 1, under the owner registration committed before implementation. The seven normative core documents were not modified or re-registered. The core hash is `0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967`; the separate registration record hash is `1669a2fa5b40e46e9b78845c715f9ef77b48074ef0ce4933ac83c227daa6df6c`.

All implementation inputs and execution evidence in this package are invented synthetic data. No historical artifacts or outcomes were read. The engine has no historical data adapters. It keeps policy decisions outcome-blind, seals decisions before it accepts labels, validates the S2 receipt and configuration against the registration, and includes a structural preflight function with no outcome parameter. Package C findings and limitations remain unchanged. DELAY5 and configuration robustness are `NOT_ASSESSABLE`.

S2 stops at `READY_FOR_REVIEW`. It does not authorize or start S3, S4, IR012, backtesting, repricing, matching, or historical scoring.

## Implementation

- `src/python/iracs/seqdecision_inputs.py`: exact-decimal predictor/geometry adapters, state taxonomy and full selected-path identities.
- `src/python/iracs/seqdecision_policy.py`: one reusable 26-variant engine with exact integer gates, independent PCS/CCS predicates, P0–P4 policies, persistence, evolution descriptors, and C1/C2 conflicts.
- `src/python/iracs/seqdecision_evaluation.py`: sealed decision/outcome join, SAFE/UNSAFE/UNKNOWN labels, date estimands and bounds, registered primary/secondary comparisons, support floors, guard checks, and frozen verdict rules.
- `src/python/iracs/seqdecision_resampler.py`: `IRACS-JDMB-1`, exact SHA-256 rejection sampling, 10,000 retained draws, fixed order-statistic ranks and undefined-draw handling.
- `src/python/iracs/seqdecision_protocol.py` and `seqdecision_config.py`: registration, receipt and frozen S2 configuration validation.
- `src/python/iracs/seqdecision_engine.py`: synthetic-only orchestration, structural preflight, sealed decisions, primary and secondary outputs, availability populations, and a separately labelled non-executable hindsight diagnostic.

The engine takes its registered variants, block lengths, draw count, tails, margins, support floors, guard requirement, and outcome limits from the frozen configuration, which rejects any changed or missing setting.

One implementation compatibility defect found during synthetic verification was that the policy path initially treated the session calendar as the intraday clock grid. The policy now evaluates the frozen 24-clock grid independently of the ordered session calendar. The canonical result writer also normalizes integer diagnostic keys before serialization, allowing a separate process to verify exact result bytes. The registered protocol was not changed.

## Verification

The registered SV-01 through SV-23 requirements are exercised in `tests/test_ir011_s2.py`. The independent reference resampler in `tests/reference_jdmb.py` was written from the registered SM-1 through SM-16 method and imports no production resampler code.

Synthetic test results:

- IR011 non-end-to-end suite: 23 tests passed.
- Production-format synthetic end-to-end run: passed for 12 invented dates, 312 sealed decisions, all five primary comparisons, five block-10 sensitivity comparisons, 38 applicable secondary comparisons, and 10,000 draws per comparison.
- Separate-process result verification: passed against canonical result bytes, the registered core and configuration identities, draw counts, decision seal, and preserved scope limitations.
- Independent reference resampler: bit-identical rejection-sampled index sequences for block lengths 5 and 10 over three calendar sizes, 10,000 draws each; adversarial rejection, retry cap, residue coverage and registered ranks also passed.
- Existing IRACS foundation regression suite: 14 passed, 2 skipped by their existing platform guards (IANA timezone data and Linux process isolation).
- Python compilation: passed for the IRACS Python package, S2 tests and traceability generator.

The traceability matrix is generated from clause identifiers in the seven registered core documents. It contains 122 clause rows; 122 map to code and tests, and all 57 clauses designated as inference clauses have independent test coverage. Matrix SHA-256: `0bb10de5eb7978a0e619ed4bf7de488682980c439c461f99ec764271ba7b0cef`.

## Synthetic evidence

The `evidence/` directory contains the canonical synthetic-only receipt, the complete synthetic result (including all policy decision records and comparison outputs), the independently generated verification record, and a run manifest with artifact hashes. The synthetic run took 123.565 seconds. Result SHA-256: `136910cba4b19894e961842df9707f2101629ca490313b88cb5e1b9317b93b4f`.

## Deviation and next gate

No protocol deviation or scientific-rule change was made. The owner-approved guard rule remains intact: REF and REF-ALL are not presumed ADEQUATE; UNRESOLVED and NOT_RECORDED remain distinct, and absent qualifying guard evidence makes affected comparisons `INCONCLUSIVE` with reason `GUARD` at a future authorized scoring stage.

S2 is submitted for review. No subsequent stage has started.
