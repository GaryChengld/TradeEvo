# Current research state

| Question | State |
| --- | --- |
| What is complete? | MR001 through MR011 and [MR012 candidate freeze and validation readiness](studies/MR012-candidate-freeze-readiness/README.md). |
| What is frozen? | C01 Call Consolidation and C02 Call Consolidation plus ADD Divergence. Existing Time-only comparator, original-clock Baseline with Conservative stress, d10w10 primary and both alternate spreads, Policy D, and one-trade primary cap with up to two secondary. [Specifications](studies/MR012-candidate-freeze-readiness/candidates.md). |
| What do the prior studies show? | MR011 attributed C02's marked improvement to omitted other dates. It found lower selected-path risk with no shared-date payout gain. Exact late-clock comparison support was thin and early suitability tests failed. Both candidates keep their exploratory verdicts. [Evidence and negatives](studies/MR012-candidate-freeze-readiness/evidence.md). |
| What protocol is ready? | A separately authorized, fixed 500-scheduled-session model-based observation, with a minimum of 475 resolved pairs and explicit trade/missingness gates. The cohort is underpowered for independent validation at the $15 practical benchmark. [Design](studies/MR012-candidate-freeze-readiness/observation-protocol.md) · [Sample-size assessment](studies/MR012-candidate-freeze-readiness/sample-size.md). |
| What is active? | No enrollment, independent validation, strategy search, pricing run, new data access or production integration. |
| What limitations remain? | Historical receipt and provenance, executable option quotes, future variance, and time-of-day support. MR012 uses the approved archived clock and approximate pricing assumptions. |
| What is authorized next? | Await separate instructions. The [independent questions](studies/MR012-candidate-freeze-readiness/backlog.md) remain in the backlog and do not change the candidates. |
| What restrictions apply? | Keep the holdout sealed. Preserve raw data, Track A, production code, pricing, collection, historical outputs and all prior verdicts. |

See the [research index](research-index.md) and [strategy instructions](AGENTS.md).
