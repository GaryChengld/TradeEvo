# MR019 verification and reproduction

| Checkpoint | Identifier |
| --- | --- |
| Preregistration | `19acdc3f9f3a55b0871523312e4731c2f24b07c5` |
| Selection freeze | `0d8d361e303380c426adff2933364a18d31ae4fc` |
| Selection census | `20261206T043700Z-342da047ea` |
| Independent selection reproduction | `20261206T044207Z-cf174eef00` |
| Completed revaluation | `20261206T050249Z-bcbb7206a9` |
| Independent revaluation reproduction | `20261206T050250Z-fd11aa03c2` |

The 182 Track B tests pass, including 12 new tests for exact grid and distance boundaries, width, credit selection and ties, bounded search, unknown inputs, future quote isolation, identical stressed strikes, strict stops, overshoot and fees, missing outcomes, path gaps, buffer and crossing semantics, separate windows and equal-date statistics. The established date bootstrap uses 2,000 circular five-session block samples.

The independently computed selection files have matching fingerprints for all four artifacts. The full revaluations have matching SHA-256 fingerprints across all 458 artifacts. Thirty-two archived R1/R2 scenario paths across eight E01 dates passed credit, quality and core exit/payoff parity before the study priced new paths. The verifier checks 14,208 selection cells at 3,552 market marks, stage hashes, frozen geometry and entry quote parity, 5,062 PCV1 and 277 R3 positions, all 2,664 fixed comparison book-days, 3,793 practical window segments, and 445 atlas assets. The legacy counts are 148 dates, 21,312 Policy D candidates, 4,251 opportunity windows and 567 inherited robust zones. Each replay has the same 124 original E01 dates and timestamps.

Technical corrections were recorded before the completed runs. The inherited entry feasibility function takes VIX inside the pricing-clock object. The initial selection attempt stopped when that field was absent, before it wrote a completed artifact. The first revaluation attempts stopped before new valuation because the inherited descriptor index needed a materialized list and the historical archive attached strike diagnostics separately from the core Policy D event. The corrected parity check compares every core event field at the frozen reference geometry. The 32 parity checks passed with the same expected outcomes. The final artifact audit also caught a manifest counter that recorded the size of an overlap-summary row instead of the 2,664-row original ledger. The counter was corrected and two full revaluations were repeated. The corrected manifests record the full book count, and all 458 result fingerprints matched the first revaluation outputs. These corrections left the preregistered design and committed selections intact.

The original generated files and research ledger were checked against their archived fingerprints. Market analysis used only the opened dates. New prices came from the unchanged calculator, with no raw or production data changes. The runner passed a process-local AMD64 override to avoid a Windows host probe and set a single OpenBLAS thread, with unchanged repository dependencies. [Source authentication](source-authentication.md) · [Selection receipt](selection-freeze.json) · [Revaluation receipt](revaluation-receipt.json)
