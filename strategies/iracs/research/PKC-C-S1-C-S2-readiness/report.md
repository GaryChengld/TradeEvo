# Readiness report

## Disposition

- C-S1 corrections: **ACCEPTED / CLOSED** as the implementation result prepared for owner review.
- C-S2 geometry census: **BLOCKED pending runtime isolation verification**. No owner execution receipt was installed and no historical source was read or priced.
- C-S1 PC1–PC4 one-sided Bonferroni probabilities are 1/80 and 79/80.
- Evaluator integration requirements now explicitly include NSLR horizon counts and joint path provenance, equal-side estimands, and paired date-block resampling.

## Implemented scope

- Canonical exact-decimal geometry record serialization shared by Python and Java.
- Java geometry CLI invoking the existing Java pricer without porting or recalibrating it.
- Shared synthetic selector protocol fixture for PCS and CCS.
- C-S2 config and receipt-template builder bound to the exact design, amendments, calendar, source manifest, pricing config, repository build inputs, roots and implementation commit.
- Outcome-free PRIMARY and DELAY5 geometry input projection and census summary, including state/reason counts, geometry/credit diagnostics, VIX available/missing strata, absolute risk limits and cross-contract geometry comparison.
- Owner-gated runner that requires a clean `strategy/iracs` checkout, authenticates pinned source files before use, checks runtime/storage, and runs Java with bwrap and exact staged inputs. No unrestricted fallback is present.
- Immutable output publication and inventory seal use the existing artifact infrastructure.
- Worker namespace now includes a PID namespace, and the seal persists the complete pre-seal file inventory (including the inventory artifact) with its hash and file identities.
- Pricing configuration is bound to the accepted IR003 committed-byte SHA-256 `932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce`; CRLF checkout transport is normalized to LF before hash verification and staging.
- Credit flags use exact rational thresholds `13/120`, `13/48`, and the exact decimal stop intervals from IR003 valuation amendment 001.

## Contract boundary

C-S2 classifies geometry and reports absolute risk limits. It does not calculate realized risk-breach frequencies, MAE, ADR, NSLR, forecast outcomes, or P&L. Input fields are restricted to decision-time SPX/VIX observations and contract/pricer identities. Historical execution requires a separate owner receipt in the private native Linux authorization directory.

VIX availability is reported as available/missing-or-unsupported. Numerical VIX band thresholds were not frozen in the accepted design; none were invented here. If VIX-bucket summaries are required, the owner must specify/freeze the bins before authorizing execution.

## Limitations

The prior WSL Ubuntu runtime lacked both `bwrap` and Java, so the Linux isolated Java CLI probe was not run. The owner has now stopped WSL installation and requested a native Windows design. Native Windows process isolation and NTFS publication are not implemented or verified; C-S2 remains blocked until a separate implementation and synthetic verification review. This review does not establish historical data integrity, pricer behavior on historical inputs, or C-S2 feasibility results. See [native Windows runtime design](native-windows-runtime-design.md).
