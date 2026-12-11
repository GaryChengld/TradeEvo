# IR011-S3-A: artifact inventory and structural preparation

Status: **S3_A_READY_FOR_REVIEW** (2026-12-11). Preparation only. S3-B, the real structural inspection, the real census and all scoring are not authorized.

Starting commit `dff958f12979b1b887c12d45147fe4381100b670`. Accepted S2 implementation `4ebc55d0fcbe89be306d6f04b58e2e9b845d57de`. Protocol IRACS-SEQDECISION-0.1 revision 1, registration commit `75bf96dd2ed1afecad98c55992ed4686c6cefa3a`, core hash `0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967`.

## What was and was not done

- Read: the registered protocol (confirmation plan, verification and traceability, parameter register, comparison registry), the S2 closure record, IR009, IR010, Package C and IR006 records, S2 and Package C code, repository configs, and the owner-authorized C-S4 PRIMARY input manifest for identities and paths.
- Checked: per-date directory existence for the forecast, support and value roots (148 of 148 each) and repository config hashes.
- Not done: no artifact file was opened, hashed or decoded; no outcome record, evaluation envelope, value row or guard value was read; no code was run against historical data; no production file changed.

## Documents

| File | Content |
|---|---|
| `artifact-inventory.json`, `.md` | 12 artifacts A01-A12 with identities, roots, fields, coverage |
| `structural-access-plan.md` | field classes and the fail-closed broker design |
| `schema-compatibility-assessment.md` | per-item status: confirmed, expected, missing, inspect |
| `integration-plan.md` | minimum S3-B work and remaining S4 requirements |
| `draft-structural-inspection-receipt.json` | unauthorized draft |
| `draft-census-receipt.json` | unauthorized draft |
| `blockers-and-owner-decisions.md` | B1-B6 and D1-D11 |

## Draft identities (SHA-256 of canonical JSON without the identity field)

- Structural inspection receipt draft: `d2fa793f3b9e67f1e37c0123b15e7a34db826d9ac89fce145671ca908f5c99d0`
- Outcome-free census receipt draft: `68f0f1117e5faf00680a5181049af8c32fd47840ebd884cb0c2b5c5276fa3f59`
- Artifact inventory file SHA-256 (as bound by both drafts): `b504f613454908a994a6e60a4603eb2c3d9b6c5e046370dafc6ed898d4118c3e`

Both drafts have `authorized: false` and no owner identity, signature or timestamp. The S3 adapter commit and the traceability matrix hash are unset on purpose.

## Headline findings

1. The per-date forecast, support and value roots all exist; identities come from sealed records and are not yet re-verified.
2. `m15..m120` and `J` are **not stored** in the IR010 prediction rows, and no IR006 normalized records exist. They can only come from earlier-date path values in the value ledger, a file format that also holds protected outcomes. This is the main blocker (B1, decision D1).
3. Exact `Q(p,h)`: the stored `bp` is a float representation and is not usable. An exact rational can be formed from the stored `mae` and `anchor` if inspection confirms them (D2). Status UNRESOLVED.
4. Guards: R0 documented ADEQUATE, REF per-cell UNRESOLVED, REF-ALL NOT_RECORDED. Unchanged.
5. S2 closure does not waive the S4 rule of 100% traceability.

Inherited limitations are preserved: Package C combined inference uncertified, DELAY5 and configuration robustness NOT_ASSESSABLE.
