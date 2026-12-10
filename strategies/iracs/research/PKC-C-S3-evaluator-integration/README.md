# PKC C-S3 evaluator integration

Status: **PARTIAL — synthetic integration proof passed; full C-S4 evaluator and historical execution are not authorized.** C-S3 binds the C-S2 final seal and IR010 sealed identities as metadata only. The runner below creates invented fixtures and does not open source, forecast, value, or outcome artifacts.

The implementation reuses C-S1 scoring, support, outcome, exact-path and immutable-publication primitives. Combined PC1/PC2 and PC3/PC4 estimands use one shared date-block stream across PCS and CCS, with side-specific support retained. Path records preserve ordered identities, marginal counts, vector version, and support/value artifact identities.

See [synthetic execution report](report.md), [frozen design](../PKC-package-c-research-design/validation-design.md), and [C-S2 seal record](../PKC-C-S1-C-S2-readiness/seal-finalization.md).
