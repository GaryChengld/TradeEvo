# MR012 — Candidate strategy freeze and validation readiness

**C01 Call Consolidation and C02 Call Consolidation plus ADD Divergence are frozen, exploratory research candidates.** Their exact archived trading rules and verdicts carry forward. Candidate definitions, historical reports and the scheduled analysis stay separate. The proposed 500-session cohort is observation-only. The historical paired variability implies up to 3,830 scheduled sessions for a $15 effect under the base planning estimate and up to 6,299 with the stated variance and attrition allowance. Independent validation is not ready at the frozen observation length. The existing holdout remains sealed. No new market sessions, trades, pricing runs or strategy searches were accessed or executed.

| Deliverable | Reference |
| --- | --- |
| Formal registry and frozen candidate specs | [Registry](candidate-registry.json) · [Specifications and historical results](candidates.md) |
| Consolidated and negative evidence | [MR001–MR011 evidence](evidence.md) · [Updated negative register](negative-findings.md) |
| Future cohort and quantitative support | [Fixed observation protocol](observation-protocol.md) · [Sample-size assessment](sample-size.md) |
| Candidate assessment and late-morning question | [Evaluation specification](evaluation.md) · [Late-morning protocol](late-morning.md) |
| Open questions | [Independent research backlog](backlog.md) |

## Consistency and reproduction

The [historical evidence receipt](historical-evidence.json) records the archived candidate and control results, all 148 planning dates as a count and range, source revisions, authenticated artifact hashes and calculated variability. The verifier checks threshold edge cases, unknown latch behavior, strict stops and configuration parity. It also verifies all 3,552 existing market decision marks against the exact pinned feature and signal implementation. The historical MR005 candidate and MR010 verdicts and MR011's date accounting are checked against their source artifacts. The program reads generated parent artifacts and committed source, writes only stdout, and never constructs trades, runs the pricer or opens new/raw or sealed inputs. The separately approved data path and run lock for any future cohort are governed by the [protocol](observation-protocol.md).

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$trackB = 'market-research/strategies/odte-spx-credit-spread'
python -B "$trackB/studies/MR012-candidate-freeze-readiness/verify_readiness.py"
```

All 93 Track B regression tests passed. The evidence verifier reproduced the committed-form receipt, and 95 relative documentation links resolved. The printed JSON must match the committed receipt as structured data. Code hashes are normalized to the committed LF representation. Reproduction assumes the existing parent generated-artifact root and tool environment. No MR013 or independent validation is initiated by this handover.
