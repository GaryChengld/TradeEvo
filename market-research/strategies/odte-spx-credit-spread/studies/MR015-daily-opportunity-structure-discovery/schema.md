# MR015 daily profile and output schema

Schema version `1.0.0` appears on each profile. ET timestamp values are integer seconds since local midnight, nominal time is candle completion, and entry is exact recorded availability. Missing measurements are null or absent horizon keys as documented. Scheduled counts are never inferred from successful trades. Dollar estimates represent one modeled spread, adjusted entry credit and underlying paths use points, and bp values are explicitly labeled.

## Daily profile

| Field | Meaning |
| --- | --- |
| session_date, scheduled_marks, candidate_cells | Daily identities and full scheduled counts. |
| coverage | Complete/incomplete OR, observed SPX marks, accepted indicator levels. |
| spreads | d10w10 primary, d10w5 and d20w10 separate. Each contains Put/Call subprofiles and joint hindsight capacity for that fixed spread. |
| counts and availability | Archived classified, valid, favorable, profitable, robust, stable, baseline-only, unfavorable, losing, stop and unassessable counts. Observed favorable, observed unfavorable with full assessment, insufficient assessment or missing market are explicit. |
| first, windows, representatives | Exact decision seconds and joinable window/candidate identifiers, with null for absent ranks. |
| pre_entry_structures | Observable tags at each retrospective favorable-window start, keyed by window ID. |
| observed_30m_risk_bp | Later SPX outcomes grouped by retrospective favorable or unfavorable label. |
| paired_pricing | Counts on paired-assessable Baseline and Conservative outcomes. |
| capacity | Qualifier count, resolved intervals, unresolved marks, permitted one/two and deterministic witness IDs. Counts expose pairs blocked by overlap. |

## Joins and artifacts

| Artifact | Unit and intended use |
| --- | --- |
| `features.jsonl.gz`, `pre-entry-paths.jsonl.gz` | Exact date plus available-at. No outcome labels. Includes ordered source rows, definitions and missingness. |
| `observed-forward-paths.jsonl.gz` | Date plus available-at and horizon. Observed SPX outcomes separate from pricing. |
| `atlas-observations.jsonl.gz`, `feature-coverage.json` | Daily observed market panel and supported feature counts. |
| `candidate-labels.jsonl.gz` | Full date, available-at, side and spread key, original candidate ID, spot/strikes, Policy D, original cohort zone, clock 0, separate Baseline and Conservative outcomes. |
| `original-policy-d-zones.jsonl.gz` | Inherited exact zone IDs, spans, stable classification and member IDs. |
| `windows.jsonl.gz` | New baseline window ID with status, first/last entry, marks, midpoint ID, member IDs, original zone IDs, variation/consistency and paired pricing. |
| `representatives.jsonl.gz`, `adjacent-window-marks.jsonl.gz` | R01 through R06 and candidate-neighbor relationships. |
| `matched-references.jsonl.gz`, `hard-negatives.jsonl.gz` | Exact endpoint IDs and differences on the feature at its own recorded clock. |
| `daily-coverage.json`, `capacity-summary.json`, `both-directions.json` | Denominator, daily availability, timing, adjacent stability and session capacities. |
| `primary-comparisons.json`, `reference-comparisons.json` | Planned Holm-adjusted and exploratory comparison layers, support, reference reuse and session-block uncertainty. |
| `recurring-structures.json`, `clock-segment-summary.json` | Equal-date, candidate and window views, conditional comparisons, weighting reversals and paired pricing by fixed population. |
| `path-and-context-summary.json`, `observed-risk-summary.json` | Pre-entry aligned SPX and indicator distributions and separate later SPX response. |
| `representative-cases.json`, `atlas/` | Deterministic case keys and associated views, all 148 dated figures, and Put/Call median and IQR pre-entry path figures. |
| `manifest.json` | Pinned source, versioned code, output hashes, feature and discovery lineage, date set and stage. |
