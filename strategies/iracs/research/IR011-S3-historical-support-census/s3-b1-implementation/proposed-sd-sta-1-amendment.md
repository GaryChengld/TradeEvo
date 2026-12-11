# Proposed SD-STA-1 amendment (PROPOSAL ONLY, not applied)

Status: proposal for owner review. No frozen core document, registration or S2 code was changed.

## Finding (D2)
SD-STA-1 requires an exact decimal Q(p,h) in the underlying prediction record, with no approximation from floating ADR. The IR010 rows store the quantile as `bp = repr(float)`, plus exact decimal `mae` and `anchor` of the witness path. The exact value Q = mae / anchor x 10000 is rational and in general non-terminating (for example mae 1, anchor 3). It is therefore not an "exact decimal stored in the record", and a decimal rendering would be an approximation.

## Consequence now
S3-B1 sets `EXACT_Q_DECISION_USE = False`. Predictors report no exact-quantile capability, so P4U and P4A (V21-V24) are NOT_EVALUABLE under the existing S2 mechanism. P4N and all gates are unaffected (gates use exact integer m_h, J and n, per D3). The exact rational Q, rank check and witness check are still computed and stored as diagnostics marked `NOT_A_DECISION_INPUT_PENDING_SD_STA_1_AMENDMENT`.

## Proposed text
Add to SD-STA-1: "Exact Q(p,h) may be taken as the exact rational mae / anchor x 10000 of the sealed order-statistic witness, derived from stored exact decimals, provided (a) the stored rank equals the registered rank r(p,n), (b) the witness is a member of the sealed selected set, (c) the exact ordering of the selected paths puts that witness at that rank, and (d) comparisons use exact rational arithmetic (cross-multiplication, no division in the decision path, SD-EVO-1). Any failure of (a)-(d) makes P4U and P4A NOT_EVALUABLE for that cell. A sealed witness is never replaced."

## Open point
The stored float `bp` ordering can differ from the exact ordering on near-ties. The tests show this is reported as ORDER_MISMATCH, never repaired. Whether such cells should be NOT_EVALUABLE is part of the amendment decision.
