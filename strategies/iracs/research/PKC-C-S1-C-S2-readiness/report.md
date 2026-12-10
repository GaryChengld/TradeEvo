# Readiness report

## Disposition

- C-S1 corrections: **ACCEPTED / CLOSED** as the implementation result prepared for owner review.
- C-S2 native Windows Standard Research Mode adaptation: **READY_FOR_REVIEW** after synthetic checks. Historical execution remains **NOT AUTHORIZED**; no owner execution receipt was installed and no historical source was read or priced.
- C-S1 PC1–PC4 one-sided Bonferroni probabilities are 1/80 and 79/80.
- Evaluator integration requirements now explicitly include NSLR horizon counts and joint path provenance, equal-side estimands, and paired date-block resampling.

## Implemented scope

- Canonical exact-decimal geometry record serialization shared by Python and Java.
- Java geometry CLI invoking the existing Java pricer without porting or recalibrating it.
- Shared synthetic selector protocol fixture for PCS and CCS.
- C-S2 config and receipt-template builder bound to the exact design, amendments, calendar, source manifest, pricing config, repository build inputs, roots and implementation commit.
- Outcome-free PRIMARY and DELAY5 geometry input projection and census summary, including state/reason counts, geometry/credit diagnostics, VIX available/missing strata, absolute risk limits and cross-contract geometry comparison.
- Separate owner-gated native Windows runner using a Python 3.12 venv, Java 25, the Maven wrapper, strict decision-time projection, receipt-bound roots, and NTFS write-once artifacts. Standard Research Mode runs the Java child under the current user's OS permissions and provides **no OS-enforced filesystem isolation**; it is not equivalent to the preserved Linux backend.
- NTFS preflight and inventory checks, stable file hashes, reparse-point rejection, explicit incomplete-attempt quarantine retention, and synthetic-only publication/recovery checks. Sudden-power-loss durability is not claimed.
- Immutable output publication and inventory seal use the existing artifact infrastructure.
- Worker namespace now includes a PID namespace, and the seal persists the complete pre-seal file inventory (including the inventory artifact) with its hash and file identities.
- Pricing configuration is bound to the accepted IR003 committed-byte SHA-256 `932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce`; CRLF checkout transport is normalized to LF before hash verification and staging.
- Credit flags use exact rational thresholds `13/120`, `13/48`, and the exact decimal stop intervals from IR003 valuation amendment 001.

## Contract boundary

C-S2 classifies geometry and reports absolute risk limits. It does not calculate realized risk-breach frequencies, MAE, ADR, NSLR, forecast outcomes, or P&L. Input fields are restricted to decision-time SPX/VIX observations and contract/pricer identities. Future historical execution requires a separate owner receipt at the Windows authorization root and an exact clean implementation checkout.

VIX availability is reported as available/missing-or-unsupported. Numerical VIX band thresholds were not frozen in the accepted design; none were invented here. If VIX-bucket summaries are required, the owner must specify/freeze the bins before authorizing execution.

## Limitations

The prior WSL Ubuntu runtime lacked `bwrap` and Java; that Linux probe remains not run and WSL installation remains stopped. Native Windows synthetic verification exercises NTFS publication and the actual Java CLI, including schema rejection. It does not test or claim filesystem access denial. Historical source integrity, pricer behavior on historical inputs, and C-S2 feasibility remain unassessed. See [Standard Research Mode limits](native-windows-standard-mode.md).
