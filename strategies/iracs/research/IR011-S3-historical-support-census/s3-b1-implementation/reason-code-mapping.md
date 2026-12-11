# S3-B1 outcome-free reason-code mapping (D4)

Mapping id `IRACS-IR011-S3-REASON-MAP-1`, implemented in `src/python/iracs/s3_reasons.py`. Derived from the producer semantics of IR010 and IR009 (state and reason fields), not from any outcome.

| Producer (state, reason) | SD-STA-3 status | Causal input available (proposal) |
|---|---|---|
| INELIGIBLE, EARLY_CLOSE | DATA_MISSING_OR_CLOSED | no |
| UNKNOWN, SOURCE_MISSING | DATA_MISSING_OR_CLOSED | no |
| UNKNOWN, NO_ANCHOR | PREDICTION_UNKNOWN | no |
| UNKNOWN, FEATURE_UNAVAILABLE | PREDICTION_UNKNOWN | no |
| UNKNOWN, OUTSIDE_CONSTANT_SUPPORT | PREDICTION_UNKNOWN | yes |
| UNKNOWN, INSUFFICIENT_SUPPORTED_DATES | NO_SUPPORT_POOL | yes |
| UNKNOWN, INSUFFICIENT_COMPARABLE_DATES | NO_SUPPORT_NEIGHBOURS | yes |
| SUPPORTED, no reason, nonempty selected set | ESTIMATED | yes |

Fail closed (raises `ReasonCodeError`): ERROR or INTEGRITY states, any unregistered code, a SUPPORTED row with a reason or an empty selected set, an UNKNOWN row with a selected set or no reason.

The "causal input available" column decides which dates count as supported (SD-EST-6/7). It is my proposal, not a registered rule. **Owner confirmation needed** before any real census.
