# MR016 output schemas and table index

All decision times are integer Eastern seconds since midnight. Nominal completion and availability time are distinct. Candidate keys include date, exact available-at time, side and spread. Points refer to SPX unless named credit points (option points) or USD. Archive IDs and the original Baseline/Conservative assessment flags are preserved exactly.

| Artifact | Unit and contents |
| --- | --- |
| `causal-features.jsonl.gz` | One row per scheduled market mark. See [typed groups and availability](feature-dictionary.md). Directional subrecords preserve raw, adverse and MR015 favorable signs. Current SPY volume and RVOL are separate from the trailing raw and relative trend groups. |
| `rsi-volume-history.jsonl.gz`, `volume-audit.json`, `feature-coverage.json` | One row per regular nominal completed slot, exact prior dates, flagged quality and warm-up. |
| `market-risk.jsonl.gz` and `market-path-coverage.json` | One row per market mark and side, with valid fixed and variable horizon subrecords only. Horizon fields include actual end, duration, adverse and favorable maxima, terminal return, continuation type, range and strict exceedances. |
| `market-primary.json` and `market-matches.jsonl.gz` | Eight primary registered comparisons. Same-clock and strict sensitivity separate from primary matched pairs. Causal matches are recorded before path support is evaluated. |
| `market-bins.json`, `market-continuous.json`, `market-secondary.json`, `market-states.json` | Fixed bins, continuous slopes, extension/RSI/volume/combined comparisons, tail risk, directional states, chronology and OR context. |
| `market-timing.jsonl.gz`, `market-cases.json` | Outcomes-independent origin and confirmation identities, shared/fixed/deadline SPX paths and preregistered case identities. Markets with insufficient observations carry a separate status. |
| `associated-candidates.jsonl.gz` | One archived Policy D cell with new descriptive exposure and risk fields. The separate causal tape is the source of entry features. |
| `window-linkage.jsonl.gz`, `inherited-zone-identities.jsonl.gz` | Identical MR015 window and ranking records with first/representative features attached in the linkage. Inherited zone identities remain original. |
| `opportunity-groups.json`, `formation-availability.json` | Full-population and candidate cohort summaries, phase split, fixed time segments, early/multi-mark/robust coverage and observable formation descriptors. |
| `payoff-contrasts.json`, `payoff-continuous.json`, `incremental-payoff.json` | Exact side/spread Baseline and Conservative comparisons and pairing references. Equal-date, within-date and candidate/window summaries retain their distinct denominators. |
| `confirmation-diagnostics.jsonl.gz`, `timing-summary.json` | Per original episode, option configuration, scenario and wait method. Observation status is separate from option exit resolution. Delta is later minus origin. A missing target or P&L remains null. |
| `cases.json`, `atlas/index.html` and its assets | Frozen market-stage case IDs, retrospectively selected option case IDs and charts for the 148 dates. |
| `manifest.json` for each run | Input and output SHA-256 fingerprints, source and software versions, preregistered design hash, and explicit option access stage. |

For extreme and quantile reports, distributions of date-level conditional averages and equal-weighted within-date quantiles are distinct from pooled mark quantiles. Tail probabilities use strict inequality at the stated number of points. Higher tails or matched estimates based on a narrower subset are presented separately.
