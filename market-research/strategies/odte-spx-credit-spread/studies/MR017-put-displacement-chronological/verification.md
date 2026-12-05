# MR017 validation and reproduction

The preregistration was committed at `66906fa4112b925568aa314ae92f759b52276d2a`. Selected chronological identities, quote projection, admission code and artifacts were frozen at `706bd7aff25b7d6b7b39ad2a0ab150b428cdd77b` before MR017 decoded or linked any historical event or opportunity classification. The archive's compressed replay blobs contained both entry quotes and outcomes. The entry reader skipped non-entry values structurally and admitted only from the authenticated scalar projection. The post-freeze entry point independently verifies the exact committed source and output receipts.

| Stage | Verified run | Independent reproduction | Deterministic outputs |
| --- | --- | --- | ---: |
| Entry-only selection | `20261205T231805Z-a50ec8acab` | `20261205T232136Z-07cf5b648b` | 5 |
| Archived payoff and opportunity join | `20261205T232715Z-066932252d` | `20261205T232851Z-cdb6d8d4a9` | 180 |

All 185 deterministic outputs matched byte for byte. Run-specific manifest IDs and software revision metadata are excluded from this comparison. Outputs are stored under `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR017-put-displacement-chronological\runs\`. In the verified payoff run, open `atlas/index.html` for the 148 dated SVGs, 15 case pages and the index.

The 156-test Track B regression suite passed, including 14 MR017 synthetic tests. The stage runs reconciled all 148 scheduled sessions, 3,552 decision marks, 21,312 Policy D identities, 4,251 inherited MR015 windows and 567 robust zones. Payoff-stage checks verified each selected quote/strike/spot, original clock and scenario, frozen exit reason and emitted Policy D arithmetic. The verifier checks the 2,664 exact book-day admissions across 18 books, date-ordered attempts, one admission per book-day, chronology, no-trade zeros and unresolved payoff nulls. It validates both reproduce pairs, every SVG and all local index/case links. Exact selected candidate IDs are unchanged from the committed entry freeze. Older research is read-only and authenticated by its original digests. Raw data, sealed sessions, Track A and prior verdicts were left untouched. No repricing or independent validation was performed.

Reproduce using the [study commands](README.md). Local test execution set `OPENBLAS_NUM_THREADS=1` and returned AMD64 from the Python process's platform lookup to avoid environment WMI delays.

## Technical correction

The initial post-freeze diagnostic run `20261205T232441Z-9dd415e80d` compared different spreads using spread-specific IDs, which undercounted shared spread entry times. The final sensitivity table compares across spreads by exact date/timestamp and across pricing scenarios by exact candidate ID. The verified runs also export the post-Control-B-warm-up estimate, full tail cases, and realized strike-penetration summaries. A test fixture prompted an earlier lookup return for a captured window before scanning missed-member records. These corrections affected diagnostics or test coverage and preserved all frozen admission and payoff identities, primary estimates, preregistered rules and the earlier run directory.
