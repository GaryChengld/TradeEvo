# S3-A artifact inventory

Machine-readable form: `artifact-inventory.json`. Method: repository records, the owner-authorized C-S4 PRIMARY input manifest (identities and paths only), directory-name existence checks and repository config hashes. **No artifact file was opened, hashed or decoded. No outcome record was opened.**

Status words: `RECORDED_IN_REPO` means the identity comes from a sealed repository record and was not re-verified here. `PATH_PRESENT` means the directory exists and nothing inside was checked.

| ID | Artifact | Identity (bound by) | Status | Use in S3 |
|---|---|---|---|---|
| A01 | Protocol core and registration | core `0f48fa7a...8967`; registration `1669a2fa...df6c`; commit `75bf96dd...` | recorded | rules, floors, guards |
| A02 | S2 implementation | commit `4ebc55d0...`; closure `dff958f1...`; matrix `b30ba3e7...` | recorded | engine, 26 variants |
| A03 | Authorized calendar | file `f3744cef...`; SD-HASH calendar `c9663ba8...` | recorded; equals the C-S4 manifest calendar (148 dates, 2026-04-01 to 2026-11-24) | calendar |
| A04 | IR009-S01-001 support census | inventory `97f87247...`; tip `e228210f...`; lineage `4d80ae62...`; ZIP `feb03d91...` | recorded; 148 of 148 per-date feature directories present | support flags, `inputDigest` |
| A05 | IR010-001 PRIMARY forecast ledger | prediction seal `2a837046...`; inventory `71971ce3...`; lineage `2fb4fa61...` | recorded; 148 of 148 per-date prediction directories present | `n`, selected paths, Q levels, state, reason |
| A06 | IR010-001 value ledger | same lineage and inventory | recorded; 148 of 148 directories present | **protected** (see access plan) |
| A07 | IR010-001 evaluation envelopes | report `559d1fe1...` | recorded | **denied** |
| A08 | C-S2 PRIMARY geometry | seal `131c1144...`; corrected inventory `7356143e...` | recorded | `S`, `ISD`, geometry state |
| A09 | C-S4 PRIMARY input manifest | `15e70587...` | read for identities only | per-date roots and identities |
| A10 | IR010-D02 guard source | `dad5a692...` | recorded; contents not opened | PRM-GUARD (after a receipt) |
| A11 | IR006 normalized risk records | none | **no sealed artifact exists** (schema is PROPOSED, not implemented) | derive in an adapter; not regenerated |
| A12 | IR010 DELAY5 ledgers | lineage `f3c6914c...` | recorded | **not used** (NOT_ASSESSABLE) |

Expected coverage per model: 148 dates x 24 clocks x 2 sides = 7,104 forecast rows (SHARED pool, Profile B, limit 1.00) for R0, REF and REF-ALL. The IR010 ledger also holds R1 and R2 rows, which are excluded (D-S12). Geometry PRIMARY has 7,104 records. Joins: forecast to geometry on (day, minute, side); forecast to support on (day, minute) through `inputDigest`; each selected path `(day, minute, inputDigest)` must be a strictly earlier date. All joins are EXPECTED_NOT_INSPECTED.

Directory existence is not validity. Every identity above must be re-authenticated under a structural receipt before use. Nothing missing was regenerated; the only missing sealed class is A11.
