# IR007 — Walk-forward architecture

**PROPOSED — NOT IMPLEMENTED.** Compare underlying directional risk estimates for REF, REF-ALL, R0, R1 and R2 under the amended IR005 contracts.

## Authorized exploratory calendar

Expand each year-month and day below to an ISO date. The sorted ISO dates encoded as UTF-8, one per line with final LF, have SHA-256 `c9663ba89908304fee6288cc2c06011cbfe41a529431667e3677b5cd6c2dda3f`. Exactly 148 unique dates. The [evidence register](evidence-register.md) identifies the two independently published metadata sources. This is the approved file population, with gaps, rather than a full exchange calendar.

| Month | Authorized days |
|---|---|
| 2026-04 | 01, 02, 06, 07, 08, 09, 13, 14, 15, 16, 17, 20, 22, 23, 24, 27, 28, 29 |
| 2026-05 | 01, 04, 05, 06, 07, 11, 13, 14, 15, 18, 19, 20, 21, 22, 26, 27, 28, 29 |
| 2026-06 | 01, 02, 03, 04, 05, 08, 09, 10, 11, 12, 15, 16, 17, 18, 22, 23, 24, 25, 26, 29, 30 |
| 2026-07 | 01, 02, 06, 07, 08, 09, 13, 14, 15, 16, 20, 21, 22, 23, 24, 27, 28, 29, 30 |
| 2026-08 | 03, 04, 05, 06, 07, 10, 11, 12, 13, 14, 17, 18, 19, 20, 21, 24, 25, 26, 27, 28, 31 |
| 2026-09 | 01, 02, 03, 04, 08, 09, 10, 11, 14, 15, 16, 17, 18, 21, 22, 23, 24, 25, 28, 29, 30 |
| 2026-10 | 01, 02, 05, 06, 07, 08, 09, 12, 13, 14, 15, 16, 19, 20, 21, 22, 23, 26, 27, 28, 29, 30 |
| 2026-11 | 02, 03, 04, 05, 06, 09, 23, 24 |

Use 24 ET clocks, 10:00 through 11:55 in five-minute steps, with both directions preserved. The spine has 3,552 clocks and 7,104 direction-specific evaluation keys. Record expected source identity and hash for each allowed date from the reviewed manifest, and schedule identity and source status on L0. Missing date files retain all rows with sourceStatus SOURCE_FILE_MISSING. A present but wrong hash, date, filename, internal session key or disallowed path blocks publication. Calendar corrections require an approved new version. No directory discovery, additions from an exchange calendar, later sessions, protected data, or new observations. Session schedule sources and closed/early-close flags must come from approved metadata. If an authorized date is identified as an early close, keep its scheduled rows and mark ineligible per IR004.

## Layers and identities

| Layer | Release object and input boundaries |
|---|---|
| L0 | Calendar spine keyed by session date and canonical ET decision clock, with offset, session bounds, source identity and support state. |
| L1 | Same spine plus causal cutoff, versioned feature representations, accepted-input digest, opening and history completeness, status and reason. Join by date, clock and observation contract. |
| L2-SUPPORT | Exact horizon slot schedules, validity flags, reason codes and directional support, no numeric prices, anchor, extrema, excursion or pass/fail labels. Publish independently from sanitized slot validity. Future flags are isolated even though magnitude-free. |
| L2-VALUES | Package B only. Joint directional horizon paths keyed to the matching L0/L1 anchor and separate outcome identity. Keep complete, partial and unknown states, expiry and diagnostic support if authorized. Exact horizons 15/30/60/120. |

Fail duplicate or conflicting keys. Align exact clock and observation contract, with explicit joins from L0. Leave IR004 L3 construction, L4 normalized labels and L5 economics optional and separately authorized. The underlying pipeline has no pricing dependency.

## Model comparisons and populations

For each scheduled mark record model-specific causal availability and reason. For prior sessions use one eligible historical clock per date in the inherited ±15-minute window. Select the clock by the amended IR005 time rule on the applicable candidate universe. Apply minimum supported dates before distance filtering. Fit scales and transforms on eligible history only and use inherited zero-scale, comparable-date, rank and tie rules. Keep one joint selection across both directions and horizons per model. REF uses the matching time-only profile. REF-ALL uses one clock per eligible prior date, choosing minimum absolute clock gap then the earlier clock. It includes all such dates subject to the applicable pool floor and preserves its actual n.

For a preregistered model comparison, SHARED means the intersection of prior released candidate rows with all compared feature and historical support requirements before choosing one clock per date, shared across the compared methods including references. Model-specific comparable sets and selected neighbors may still differ after model-specific distance checks. OWN means each model uses only its own applicable prior-date and feature support. References require only the fields their profile uses. Keep both profiles and separately identify each comparison family. No intraday warm-up, same-day support filter, fallback between models or model-specific adjustment to the chronology.

Report separately: full scheduled spine, per-model current feature support, prior candidate row and distinct-date label support, estimation support after pool and comparability gates, and common evaluation population once records are OPEN. Common evaluation uses identical keyed marks with all required estimates and common supported outcomes, without feeding that mask to any estimator. Preserve per-model UNKNOWN/ERROR reasons, full date slots and chronological blocks. Compute mark-level losses or paired differences within a date, then average dates equally, with unsupported dates and denominators shown. IR009 owns the final scoring, inference and empirical criteria.
