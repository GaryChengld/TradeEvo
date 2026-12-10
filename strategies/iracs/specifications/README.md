# IRACS specifications

Frozen strategy specifications go here. There are none. The first complete specification is the deliverable of
IR012, which is planned and not authorized.

## Proposed, not frozen

| Document | Contents |
|---|---|
| [feature-definitions-amendment-001.md](feature-definitions-amendment-001.md) | Owner dispositions O1–O6 applied to the IR002 feature proposals |
| [feature-definitions-amendment-002.md](feature-definitions-amendment-002.md) | A1 endpoint displacement; premarket VIX reset |
| [construction-amendment-001.md](construction-amendment-001.md) | P1–P4, P8–P10, strike universe, state precedence |
| [valuation-amendment-001.md](valuation-amendment-001.md) | P5–P7, spread value handling, small-credit properties |
| [IR004 data architecture and schemas](../research/IR004-risk-label-architecture/README.md) | Layers, field contracts, joins, fixtures (not implemented) |
| [data-architecture-amendment-001.md](data-architecture-amendment-001.md) | K1–K6, K8–K10: scope, input digest, missing source, parity, added fixtures, versions |
| [feature-definitions-amendment-003.md](feature-definitions-amendment-003.md) | Opening bar versus complete observed history |
| [construction-amendment-002.md](construction-amendment-002.md) | K7: boundary normalization, empty universe |
| [valuation-amendment-002.md](valuation-amendment-002.md) | K7: held-value boundaries |
| [IR005 risk estimator design](../research/IR005-risk-estimation-model-design/README.md) | Estimator, models, matching, quantiles, output (not implemented) |
| [risk-estimator-amendment-001.md](risk-estimator-amendment-001.md) | N1–N9 and IR005 corrections A–E |
| [IR006 ADR and NSLR design](../research/IR006-adr-nslr-specification/README.md) | Mapped ADR, joint probability, gate candidates, record (not implemented) |
| [risk-estimator-amendment-002.md](risk-estimator-amendment-002.md) | IR006 dispositions T1–T13, exact arithmetic, missing-outcome bounds and IR005 errata |
| [IR007 walk-forward architecture](../research/IR007-walk-forward-architecture/README.md) | Calendar, release phases, population contracts and Java artifact |
| [IR008 research isolation and reproducibility](../research/IR008-research-isolation-reproducibility/README.md) | Validator, access and parity contracts, census plan and work packages |
| [IR008-A scope and implementation](../research/IR008-A-support-foundation/README.md) | Current DATA-0.2/DELAY5, canonical artifacts, synthetic access verification and support-only infrastructure |
| [Package C / C-S1 design and amendment](../research/PKC-package-c-research-design/README.md) | Accepted C-S0 design; C-S1 synthetic-only implementation; side-specific support and frozen statistical details |
| [Package C amendment 002](../research/PKC-package-c-research-design/amendment-002.md) | PC1–PC4 Bonferroni correction, NSLR horizon/path provenance, equal-side paired evaluation, canonical geometry protocol, and C-S2 execution boundary |
| [C-S2 geometry census configuration](../config/package-c-s2.json) | Frozen owner-gated PRIMARY/DELAY5 geometry census inputs and artifact identities; execution not authorized |
| [Native Windows Standard Research Mode](../research/PKC-C-S1-C-S2-readiness/native-windows-standard-mode.md) | Owner-accepted weaker Windows mode for C-S2 implementation; no OS-enforced filesystem isolation, not equivalent to Linux; historical execution not authorized |
