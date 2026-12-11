# S3-A blockers and owner decisions

## Blockers

| ID | Blocker | Why | Clears when |
|---|---|---|---|
| B1 | Historical selected-path values (`J`, `m_h`, and `mae`/`anchor` in quantiles) live in artifacts that also hold protected outcomes (A06, A05 quantile fields). The access boundary cannot be enforced at field level inside a file; enforceable at artifact and date level only | access plan | Owner decides D1 (and D2, D3) |
| B2 | Both receipts are unauthorized drafts; no owner approval, signature or timestamp exists | by design | Owner approves a structural receipt, then a census receipt |
| B3 | No S3 adapters, broker or runner exist; the receipts need the S3-B implementation commit | integration plan | S3-B implementation is authorized and committed |
| B4 | REF per-cell guard UNRESOLVED; REF-ALL guard NOT_RECORDED. Affected comparisons stay INCONCLUSIVE `GUARD` (PCMP1, SCMP5) | PRM-GUARD | Qualifying sealed evidence under a receipt, or the owner accepts the outcome |
| B5 | Exact-decimal Q availability unresolved | SD-STA-1 | Structural inspection plus D2 |
| B6 | S4 100% traceability and independent-verification completeness not met | S2 closure | Before any scoring receipt (S4), not before S3-B |

B1 and B5 gate the structural inspection; B3 gates the census. S3-A itself is complete as preparation.

## Owner decisions

| ID | Decision | Recommendation |
|---|---|---|
| D1 | May earlier-date (strictly before the decision date) selected-path values in A06 be read through the broker for `J` and `m_h`? Or are they protected? | Yes, narrowly: earlier dates only, only the named selected paths, only `state, mae, anchor`. These are causal at `t` by the registered release rule. Otherwise NS1 and NS2 (and any `m_h` integer) are NOT_EVALUABLE |
| D2 | Is an exact rational `Q = mae/anchor x 10000` from stored exact decimals acceptable as "exact decimal Q" (SD-STA-1)? | Yes if inspection confirms exact text; never `bp` |
| D3 | If D1 is refused, may AD1 and AD2 be decided from the Q level through the quantile-gate identity (SD-GATE-1), instead of stored `m_h`? | Yes; it is the registered identity, but SD-GATE-5 says "stored record", so state it explicitly |
| D4 | Register an outcome-free map from IR010/IR009 `state` and `reason` to SD-STA-3 (NO_SUPPORT_POOL, NO_SUPPORT_NEIGHBOURS, PREDICTION_UNKNOWN) before inspection | Register it as a short document, derived from the code and the reason inventory |
| D5 | Bind pool, profile and models: SHARED, Profile B, limit 1.00, models R0, REF, REF-ALL; R1 and R2 excluded | Confirm |
| D6 | May the structural receipt re-read the PRM-GUARD cells (A10)? They are outcome-derived calibration values | Yes for R0 and REF cells (they only confirm the recorded status); REF-ALL stays NOT_RECORDED unless a sealed source exists |
| D7 | Authorize S3-B: broker, adapters, runner, preflight tests (code only, no real artifact read) | Authorize separately from the receipts |
| D8 | Confirm DELAY5 and configuration robustness stay NOT_ASSESSABLE and DELAY5 stays unused | Confirm |
| D9 | Name the artifact manifest for S3: reuse the C-S4 PRIMARY manifest identities or generate a new one under the structural receipt | New manifest under the receipt, same sources |
| D10 | Hashing of artifact files in structural inspection (needed for identity checks) | Approve for A04, A05, A08, A10; not A06/A07 content |
| D11 | Execution environment: native Windows (no OS-enforced isolation) or WSL2 with Landlock and seccomp as for IR010 | WSL2, if the artifacts can be reached there |

Nothing here is approved. No decision above has been assumed in the drafts: the receipts list the decisions they depend on.

## Remaining blockers summary

B1 to B6 as above. None blocks the S3-A review.
