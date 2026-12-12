# G1 registration: structural inspection of the registered outcome artifacts

This directory is committed and pushed BEFORE any outcome artifact is opened. The inspection launcher refuses to read an outcome file unless
the receipt, manifest and entered-key list are tracked, unmodified and reachable from the pushed `origin/strategy/iracs`, and the
implementation under `src/` and `tools/` is unchanged since the receipt-bound commit.

| File | Content |
|---|---|
| `owner-authorization-g1.md` | The owner decision (G1 granted, structural only), what it covers and prohibits. No signature and no approval time were supplied; none is invented. |
| `g1-outcome-manifest.json` | Exact artifact scope: the 148 value-ledger records files of the sealed census manifest (sealed size and SHA-256). Nothing was opened to build it. |
| `g1-entered-keys.json` | The 782 distinct (date, clock, side) keys of ENTER records in the sealed RUN-006 decision seal (`da0df322...`). Decisions only, no outcome. |
| `g1-structural-receipt.json` | The `S4_G1_OUTCOME_STRUCTURAL_RECEIPT`: one grant `OUTCOME_STRUCTURE_READ`, permitted fields, prohibited fields, denied artifacts, release restrictions, bindings. |
| `g1-trusted-expected-identities.json` | Identities the validator compares the receipt against (the receipt never supplies them). |
| `g1-isolation-probe-evidence.json` | Decoy-only WSL2 Landlock/seccomp probe of the production launcher path at the receipt-bound commit (15 of 15 expectations met). |

Implementation commit bound by the receipt: `588b7012b3110dbdff73106ef5c09997f67cff8b`. Baseline: `216c50434bcf7782a332ae74a7026b830bc1e611`.
