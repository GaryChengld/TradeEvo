# IR011-S3 closure record

Status: **S3 CLOSED** (owner decision 2026-12-11, `owner-acceptance-record.md`). S4 is **not** authorized by this record.

## Closed scope

IR011-S3: authorized structural inspection (S3-B2) and one outcome-free historical support census (S3-C, RUN-006) over the 148 registered dates, with summaries A to E, the corrected full-calendar coverage summary, and the confined independent verification.

## Accepted identities (unchanged; preserved)

| Item | Value |
|---|---|
| Run | `IR011-S3-C-CENSUS-RUN-006` |
| Census execution commit | `650fb6205723ffeb7c209d981d2fe23a771ff2bf` |
| Decision seal | `da0df322c4c259c5da568eeba74325fefd5a8e5e75869497061b95d8530c5154` |
| Normalized record chain | `ba148810b0da6cec27b0555d7b258be05085b2769eeacdbd74439b13eb8313f0` |
| Protocol core (Amendment 001) | `aa0a236aeda22070db5df548eb9ad00e55330cfd27aa9e1387efdd381beda200` |
| Census receipt identity | `6591709bf0177e5ff66b151badddd5bba1e64c90b5e4d61a0af228e9668cb724` |
| Manifest sha256 | `8d2668612af2db81f522da44ccb25c2fe89e62c4588817d8358cb985511769e0` |
| Preflight hash | `257cab5fc92544718b0ac229857c7a9f3b409607bdabab5243c9f7fe53d399f9` |
| Confined verification report | `10663ed32e9351028b52bbbac8a9e30e8deb17e4d48327151fb32dd2b38fb3b8` |
| Closure-package commit | `ac8edb623e8cc8a0dfa479d30130ffba547a0097` |

148 dates, 21,312 normalized records, 3,848 decision records, 366,436 audited access-log entries. No census rerun, no sealed artifact modified, no outcome access, no Amendment 002.

## Observable-floor results accepted (full-calendar basis)

All five primary comparisons meet the coverage floor (0.15) and the decision-discordant-date floor (15): PCMP1 66, PCMP2 25, PCMP3 26, PCMP4 75, PCMP5 129 (71 on common support). Outcome-dependent floors were not evaluated and remain open for S4.

## Preserved limitations (not waived by closure)

- Package C limitations: uncertified combined inference, DELAY5 and configuration robustness NOT_ASSESSABLE, exploratory PCS/CCS differences.
- REF per-cell guard status UNRESOLVED; REF-ALL guard **NOT_RECORDED** (unchanged).
- Confinement is file-level (Landlock), not field-level; chronological order of value reads is enforced by code and the audit, not by the kernel.
- Authorization-time anomaly recorded as an administrative-record error (`owner-acceptance-record.md`).
- Unrelated Track B files untouched.

## Follow-on

S4 readiness work is registered in `../../IR011-S4-readiness/README.md`. S4 scientific execution needs a separate explicit owner authorization.
