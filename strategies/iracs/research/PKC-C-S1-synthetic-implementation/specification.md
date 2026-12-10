# C-S1 implementation specification

**Controlling freeze:** Package C amendment 001, committed before code at `58a32fb0e2b3766d8c6667b39fb7ec12f1db7e5c`.

## Implemented scope

- Java `PackageCGeometryBridge` calls the existing `ZeroDteOptionPricer`, enumerates the accepted IR003 bounded 5-point universe, uses exact `BigDecimal` premium-distance comparison and farther-OTM tie-break, applies IR003 amendment 002 credit-boundary normalization, and returns separate session-eligibility/state/reason fields. It does not port or calibrate the pricer.
- Python `iracs.package_c` implements side-specific geometry publication, common populations and six-clock-per-date filtering; absolute risk limits; ADR quantile scaling; exact-decimal joint NSLR path classification; event and Brier bounds; equal-date scoring; fixed-band reliability; date-weighted AUC; IR010 P90 coverage/guard; verdict and sensitivity labels; and the IR009 deterministic moving-block stream.
- Geometry publication reuses the IRACS canonical immutable artifact writer and rejects unknown fields, including outcome fields.
- `package_c_reference` is a separate, simple synthetic oracle for resampling, paired loss, joint-path count and AUC. It does not call the production evaluator.

## Boundaries

Only invented data was used. No historical source, IR010 value artifact, pricing data, ADR/NSLR history, or protected data was read. No model matching, production strategy, backtest, or Package A/B verification was repeated. C-S2 and later still need separate authorization.
