# IR011-S3 closure package (for owner review)

Status: **S3_CLOSURE_READY_FOR_REVIEW**. S3 is **not** marked CLOSED and S4 is **not** authorized. Nothing here changes a sealed RUN-006 artifact, reruns the census, joins an outcome or applies a scientific rule change. No Amendment 002.

## 1. Accepted census candidate (recommendation: ACCEPT as the S3 census candidate)

| Item | Value |
|---|---|
| Run | `IR011-S3-C-CENSUS-RUN-006` |
| Census execution commit | `650fb6205723ffeb7c209d981d2fe23a771ff2bf` |
| Starting commit of this task | `5bcb4c6fcd3f97be19dd93dd996d1bbf2a421ccb` |
| Decision seal | `da0df322c4c259c5da568eeba74325fefd5a8e5e75869497061b95d8530c5154` |
| Normalized record chain | `ba148810b0da6cec27b0555d7b258be05085b2769eeacdbd74439b13eb8313f0` |
| Protocol core | `aa0a236aeda22070db5df548eb9ad00e55330cfd27aa9e1387efdd381beda200` |
| Census receipt identity | `6591709bf0177e5ff66b151badddd5bba1e64c90b5e4d61a0af228e9668cb724` |
| Manifest sha256 | `8d2668612af2db81f522da44ccb25c2fe89e62c4588817d8358cb985511769e0` |
| Preflight hash | `257cab5fc92544718b0ac229857c7a9f3b409607bdabab5243c9f7fe53d399f9` |
| Access log | 366,436 entries, sha256 `be3b1bf5...ed847bd` |

Dates 148, variants 26, normalized records 21,312, decision records 3,848, common-support dates (all predictors) 79. Evaluation artifacts, outcome fields, SAFE/UNSAFE, bootstrap and scoring: none (`outcome_fields_used` empty). The sealed artifacts, receipt, manifest, preflight, seal, records and inventory are preserved. The five aborted attempts stay separate (`../s3-c-historical-census/aborted-attempts.md`).

## 2. Coverage-floor correction (PRM-COV)

The original summary (`run-006/census-summary.json`, preserved) reported coverage on the common-support denominator. PRM-COV is registered as full-calendar TradeCoverage, entries / 148. The corrected summary is the **new** file `run-006/census-summary-corrected.json` (schema `...SUMMARY-0.2`, produced by commit `5b29e77d`). Common-support coverage is kept as a labelled diagnostic. Decision-discordance is reported on both the full calendar and common support.

| Comparison | A / B | Entries A / B | Full-calendar coverage A / B (floor 0.15) | Discordant dates, full / common support (floor 15) | Observable floors |
|---|---|---|---|---|---|
| PCMP1 | V03 / V11 | 67 / 51 | 0.453 / 0.345 | 66 / 66 | MET |
| PCMP2 | V06 / V03 | 74 / 67 | 0.500 / 0.453 | 25 / 25 | MET |
| PCMP3 | V17 / V03 | 67 / 67 | 0.453 / 0.453 | 26 / 26 | MET |
| PCMP4 | V21 / V03 | 77 / 67 | 0.520 / 0.453 | 75 / 75 | MET |
| PCMP5 | V03 / V01 | 67 / 132 | 0.453 / 0.892 | 129 / 71 | MET |

All five meet the observable floors on the registered full-calendar basis. PCMP5 is the only comparison where the full-calendar and common-support discordance counts differ (129 vs 71), which is why both are reported. Outcome-dependent floors (outcome-discordance, SAFE entries, UNKNOWN outcome share) were **not** evaluated. Synthetic tests: `tests/test_ir011_s3c.py::CoverageFloor` (the corrected summary equals the original except the D section and schema).

## 3. Exact-Q findings

Valid witnesses R0 12,392, REF 15,472, REF-ALL 15,472. Mismatches, unsupported ranks, structural absences, ties and integrity failures: 0 in every group. REF and REF-ALL carry 136 permitted `LOCAL_ABSENCE_GEOMETRY_NOT_VALID` cells; R0 carries none.

## 4. Independent verifier scope and limits

See `verifier-review.md`. Short form: the first verification (`run-006/independent-verification.json`, retained) was a **numerical** re-derivation that PASSED. It was unconfined and did not hash files, check release lineage or cache-minimize value rows. The hardened verifier (commit `5b29e77d`) adds the access-control checks; its confined run on the unchanged RUN-006 outputs also PASSED (`run-006/independent-verification-confined.json`).

## 5. Deviation dispositions

See `deviation-dispositions.md`.

## 6. Authorization clarification still required

See `owner-clarification-draft.md` (append-only, unsigned, nothing invented). The S3-C approval time (19:00:01Z) precedes the S3-B2 approval time (19:43:00Z) and supplements 2 and 3 carry no times.

## 7. Unresolved S4 prerequisites

See `../../IR011-S4-readiness/README.md`. Traceability and independent inference completeness are **not** established, so S4 cannot be authorized on the current evidence.

## Recommendation

Accept RUN-006 as the completed census candidate. Hold S3 open until the owner (a) reviews this package, (b) decides on the authorization-time clarification and (c) rules on the deviations. Closing S3 and authorizing S4 are separate owner decisions not taken here.

## Closure status update (appended 2026-12-11)

The owner accepted RUN-006, the corrected coverage summary, the confined verification and the deviation dispositions, and confirmed the authorization sequence. S3 is **CLOSED**; see `owner-acceptance-record.md` and `s3-closure-record.md`. The text above is the review package as submitted and is not edited. S4 remains unauthorized.
