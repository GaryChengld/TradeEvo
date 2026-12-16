# OD-H05 Owner approval and accepted exploratory amendment

**OD-H05: OWNER_APPROVED.** The Owner approved all terms and scientific limitations in the [reviewed proposal](exploratory-evaluation-preparation.md) without modification. This record extends the prior Owner decisions and the [accepted historical contract amendment](../historical-contract-amendment.md). It applies only to EXPLORATORY_HISTORICAL_MODEL_EVALUATION. Approval covers this convention and readiness preparation. Formal readiness review, freeze and any release or execution authorization remain separate.

| Reviewed input | SHA-256 of reviewed bytes |
| --- | --- |
| Exploratory preparation report | 9f1e694c58c6f4684d6002b8a8e1134cf10aa687b9dc027c3febd65ed9093615 |
| Exploratory candidate configuration | b919c6b0a907e3d363108ab8a31a6ba8e039f18cae213e4d3b9fe5d850fbb365 |
| Approved exact VIX quality sidecar | 2a1ef58d5bcbd3175a156486e88257596eb00bc948f47d6cf61c05f568bdc351 |

## Accepted VIX terms

Use the existing byte-pinned RADARS TradingView archive. Interpret each original archived label on the dated America/New_York exchange clock. The label is the unverified observation proxy. Modeled availability is the label instant plus **90 elapsed seconds**. For label 10:00:00 ET, observation proxy is 10:00:00 ET and assumed availability is 10:01:30 ET. The observation window and availability cutoff are distinct. Actual observation time, actual availability time and archive vintage remain UNKNOWN. Report UNVERIFIED_RADARS_LABEL and ASSUMED_EXPLORATORY. The 90 seconds are stipulated and do not establish a capture clock, measured provider delay, actual receipt or an upper bound on availability.

Use the approved sidecar bytes. Mark the exact 24 SUSPECTED_ADD_SHIFT records SOURCE_UNUSABLE and keep the exact two ambiguous in-range matches RETAIN_FLAGGED. The sidecar retains its reviewed proposal identifiers to preserve its digest. Its approval is recorded here. Do not confirm shifts, add a threshold, expand exclusions dynamically or alter the original archive. There are 12,221 archived VIX rows, 24 suspects, 11,911 value-screen-passing rows including the two flagged rows, and 286 missing/null. Use the existing r5 validity and selection rules. Earlier eligible observations retain their original proxy, availability, age and provenance. There is no substitution, copying, forward-fill, interpolation, backdating or cross-session carry.

Record potential historical timing bias as NOT_EXCLUDED. The scope supports descriptive exploration under the assumed clock. It cannot establish a qualified causal backtest, independent validation or historical executable profitability. OD-H03 remains Owner-approved and evidence-unqualified. Original C2 remains NOT_EVIDENCE_QUALIFIED. HC01–HC07 and OD-H01–OD-H04 retain their approved scopes, including the fixed census, option pricer, simulator, fees and official settlement. The three scientific layers, seven original hypotheses, F15 and F16 retain their exploratory reporting boundaries.
