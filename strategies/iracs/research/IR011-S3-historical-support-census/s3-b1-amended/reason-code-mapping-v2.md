# Reason-code mapping v2 (`IRACS-IR011-S3-REASON-MAP-2`)

Identity `ed4c6053676dcc2971c36bcc90626145085973ce88a95ca36b8f3adc1d85340e` (`reason_map_identity()` in `s3_reasons.py`). Retained from v1 after checking the producer, `matching.py`. The producer tests, in this order: validity (ERROR), eligibility, source presence, anchor, model feature readiness, supported pool size, constant-feature support, comparable neighbours.

| Producer (state, reason) | Taxonomy | Current inputs expected complete | Support-record check the adapter makes |
|---|---|---|---|
| INELIGIBLE, EARLY_CLOSE | DATA_MISSING_OR_CLOSED | no | `eligible` is false |
| UNKNOWN, SOURCE_MISSING | DATA_MISSING_OR_CLOSED | no | eligible and not `source_present` |
| UNKNOWN, NO_ANCHOR | PREDICTION_UNKNOWN | no | source present and `anchor` is null |
| UNKNOWN, FEATURE_UNAVAILABLE | PREDICTION_UNKNOWN | no | anchor present and `ready[model]` is false |
| UNKNOWN, INSUFFICIENT_SUPPORTED_DATES | NO_SUPPORT_POOL | yes | `ready[model]` is true |
| UNKNOWN, OUTSIDE_CONSTANT_SUPPORT | PREDICTION_UNKNOWN | yes | `ready[model]` is true |
| UNKNOWN, INSUFFICIENT_COMPARABLE_DATES | NO_SUPPORT_NEIGHBOURS | yes | `ready[model]` is true |
| SUPPORTED, no reason, nonempty selection | ESTIMATED | yes | `ready[model]` is true |

`OUTSIDE_CONSTANT_SUPPORT`: some pool feature has zero scale and the current value differs from it, so the estimator cannot compare; the current inputs are complete. A reason code alone never establishes current inputs: a mismatch with the support record raises IntegrityError. Unknown pairs, ERROR and INTEGRITY states fail closed.

Four separate facts per record (F04): `currentInputsAvailable`, `validEstimateAvailable`, `geometryAvailable`, and gate success (counted per gate). The registered supported flag is `validEstimateAvailable` with complete current inputs and a valid session. Taxonomy priority is unchanged: DATA_MISSING_OR_CLOSED, GEOMETRY_UNPRICEABLE, NO_SUPPORT_POOL, NO_SUPPORT_NEIGHBOURS, PREDICTION_UNKNOWN.

Owner confirmation requested for the supported flag (see the README).
