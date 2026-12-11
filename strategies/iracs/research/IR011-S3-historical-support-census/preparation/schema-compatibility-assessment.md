# S3-A schema compatibility assessment

Sources: registered protocol, S2 code (`seqdecision_inputs.py`), IR010 and Package C code (`risk_values.py`, `package_c_evaluator.py`), IR006 schema text, IR010 report, C-S2 seal record. No artifact content was read.

Legend: **CONFIRMED** (existing evidence), **EXPECTED** (documented, not inspected), **MISSING**, **INCOMPATIBLE**, **INSPECT** (needs the structural receipt).

| Item | Finding | Evidence | Status |
|---|---|---|---|
| Calendar keys | 148 dates, 24 clocks, PCS/CCS; config equals the C-S4 manifest | calendar and manifest check | CONFIRMED |
| `n` | Field `n` and `selected` list in `IRACS-PREDICTION-0.1` | `PREDICTION_ROW_FIELDS`, `risk_values.predict` | EXPECTED, INSPECT |
| Full selected path identities | `selected` = (day, minute, inputDigest) of earlier paths; checked strictly earlier by the producer and the evaluator | `risk_values.predict`, evaluator line ~483 | EXPECTED, INSPECT |
| `inputDigest` | In forecast rows and A04 features; evaluator cross-checks the two | evaluator | EXPECTED, INSPECT |
| `S` and `ISD` | Exact decimals in C-S2 geometry, validated by the existing seal verifier | seal-finalization record | CONFIRMED (identity), INSPECT (fields) |
| Predictor status and reason | `state` and `reason` in forecast rows; IR009 reasons are INSUFFICIENT_SUPPORTED_DATES, INSUFFICIENT_COMPARABLE_DATES, FEATURE_UNAVAILABLE. No registered map to NO_SUPPORT_POOL, NO_SUPPORT_NEIGHBOURS, PREDICTION_UNKNOWN exists | IR009 completion, SD-STA-3 | EXPECTED; map is a decision (D4) |
| `normalizedEstimateStatus` | IRACS-NORMRISK-0.1 is PROPOSED, NOT IMPLEMENTED; no sealed normalized records exist | IR006 schema, IR010 report | **MISSING** (A11) |
| `m15, m30, m60, m120` | **Not in the prediction row.** Gates need integers (SD-GATE-5, "stored record"). Derivable from selected-path `mae` against `a_h x ISD`, which needs A06 earlier-date rows. AD1 and AD2 are equivalent to a test on the stored Q level (quantile-gate identity), so they could be decided from Q without `m_h` | `PREDICTION_ROW_FIELDS`, protocol SD-GATE-1/5 | **MISSING as stored fields**; D1, D3 |
| `J` | **Not stored anywhere.** Needs the joint pass of all `n` selected paths at four horizons, so only A06 earlier rows can give it. NS1 and NS2 depend on it | same | **MISSING**; needs D1 |
| Exact decimal `Q(p,h)` | Forecast `bp` is `repr(float)` of `mae/anchor x 10000`, an approximation, and must not be used (SD-STA-1, no float ADR). Each quantile level also stores `mae` and `anchor` as exact decimal text. `Q = mae/anchor x 10000` is an exact rational, usually not a terminating decimal | `risk_values.bp`, `predict`, validator `repr(bp(...)) == cell["bp"]` | **UNRESOLVED**: exact rational derivable if the fields are exact; INSPECT; D2 |
| S2 type for Q | `ClockState.quantiles_bp` is typed `Decimal`; the P4 code already builds `Fraction(q)` and cross-multiplies | `seqdecision_policy.py` lines ~155-165 | small adapter change (integration plan) |
| Horizons | Five-horizon IR010 schema; UNTIL_1545 diagnostic only; the S2 engine uses four | evaluator projection | CONFIRMED (handling exists in Package C) |
| Model filter | IR010 ledger has R0, R1, R2, REF, REF-ALL rows; S3 uses R0, REF, RALL | D-S12, SD-SCO-3 | EXPECTED, INSPECT |
| Pool and profile | SHARED, Profile B, limit 1.00 (IR010 report, Package C G2) | IR010 report | EXPECTED; bind in D5 |
| Release lineage | per-date identities and one lineage per condition, in the C-S4 manifest | manifest | CONFIRMED (identities), INSPECT (chains) |
| Support-flag source | A04 feature journal, 148 of 148 directories present | directory check | EXPECTED |
| `UNKNOWN` support coverage | R0 feasible on 79 of 148 dates and REF/REF-ALL on 84 (SHARED B/1.00, IR009) before any gate. First supported date 2026-07-14 for SHARED. PRM-COV 0.15 is a full-calendar floor | IR009 completion | CONFIRMED (support only) |
| Guards | R0 documented ADEQUATE; REF per-cell UNRESOLVED; REF-ALL NOT_RECORDED. Not read or assumed | PRM-GUARD | CONFIRMED as recorded |
| Incompatible items | none found at schema level. The stored-integer clause (SD-GATE-5) conflicts with the actual record content: `m_h` and `J` are not stored | above | flagged, D1/D3 |

## Exact quantile availability status

**UNRESOLVED, with a candidate path.** Exact `Q` can be formed as a rational from `mae` and `anchor`, never from `bp`. Whether those fields are exact decimal text, present at every supported level, and consistent with `bp` is only knowable by structural inspection. Whether a rational satisfies "exact decimal" in SD-STA-1 is an owner decision (D2). If neither holds, P4U and P4A variants are NOT_EVALUABLE by the registered rule.

Rounded values are never used to reconstruct a quantile. REF and REF-ALL guards are not assumed ADEQUATE.
