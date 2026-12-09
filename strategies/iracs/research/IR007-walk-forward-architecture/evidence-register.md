# IR007 evidence register

**PROPOSED — NOT IMPLEMENTED.**

| Evidence | Identity and scope |
|---|---|
| Review base | Main `0ac066512df6eddf02344dd4a9b0478bb676e82c`, parent `cba171e153f4c5dffbe71d7fea4e7c72a1aef32e`. IR004/IR005 evidence and the owner IR006 review anchor the design. |
| MR001 calendar metadata | `phase-01-opportunity-discovery/runs/20261204T165424Z-0838c836e1/manifest.json` under the existing shared research root, SHA-256 `6491eb354e241985b325a95670c94a7c597dd47ace8b393f2c72d521bb668a6a`, pinned by MR009. Date keys from selection and source hash maps agree. |
| MR043 calendar metadata | `MR043-ccs-pullback-development/runs/20261208T180959Z-a1257b04f7/causal-calendar.json`, SHA-256 `3430d3d67434f6c81cdebcbdea751a9b1c44196b398d958a99e4ab45551415b5`, pinned by MR043 causal freeze receipt in repository history. Its dates equal the MR001 dates. |
| Definitions | [IR004 data architecture](../IR004-risk-label-architecture/research-data-architecture.md), [IR005 matching](../IR005-risk-estimation-model-design/historical-matching-contract.md), [estimator amendment 001](../../specifications/risk-estimator-amendment-001.md) and [amendment 002](../../specifications/risk-estimator-amendment-002.md). |
| Documented constraints | [IR001 report](../IR001-data-readiness/report.md) reports calendar gaps, missing opening bars and timestamp uncertainty. No raw source integrity or live arrival timing was newly tested. |
| Proposed, unverified | Release broker, manifests, chronological transactions, model artifact and runtime controls. No historical source or archive value files opened. |
