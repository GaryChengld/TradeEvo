# MR029 verification and artifact schemas

Authorized base `959dd26c61c408dc1391e212cc5d5e4c536babb2`. Preregistration `438b1e0248a70c23afc72d7bafa424d4a839f370`. Market-only freeze `3b63f5e94e943bfdcfc8083db98c9e3ea52b66ed`. The dedicated Track B checkout and remote were checked against the base before implementation. No earlier studies were rewritten.

| Stage | Primary run | Independent reproduction | Matching outputs |
| --- | --- | --- | ---: |
| Market-only | `20261207T024855Z-6631413f8e` | `20261207T025026Z-377afabfc4` | 9 |
| Frozen admission diagnosis and atlas | `20261207T025452Z-521bdd5f21` | `20261207T025721Z-346c67cf12` | 158 |

All 285 Track B tests passed. The Stage A runs authenticate the exact parent market calendar and hash the causal episode and pre-outcome pair tapes before opening the archived MR028 future-risk and SLR windows. At final serialization the run verifies that those causal hashes are unchanged. Stage B authenticates both committed Stage A outputs and code before opening MR021 admission and exact PCV2 tapes. It verifies the original frozen schedule and payoff identities, reuses the original PCV2 construction universe and uses no pricer.

One pre-freeze presentation correction displays origin-stratified estimates in later-minus-origin orientation, identical to the primary orientation. Only the sensitivity content of the market `primary.json` changed. The causal tapes, primary effect, gates and episode counts stayed fixed. The Stage B summary was expanded to expose the count of exact later window starts at each eligibility layer and the first cap-only mark changes. No identity, endpoint, admission, lifecycle, economic estimate or market result changed.

The verifier independently reconstructs the exact 15-minute pair identities, episode continuity and range bounds, checks all 249 episodes, the 470-window catalog, the 109-admission archive, the 63 original later-window cases, the 55 cap-only admission dates, the 223 cap-only later marks and the 40 exactly eligible first later window starts. It checks and compares hashes for every declared output, including all 148 atlas dates and the atlas index.

## Reproduction

From the dedicated Track B checkout with the authorized archive available:

```powershell
$env:PYTHONPATH = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -c "import platform,runpy; platform.machine=lambda:'AMD64'; runpy.run_module('location_formation_market',run_name='__main__')"
python -c "import platform,runpy; platform.machine=lambda:'AMD64'; runpy.run_module('location_formation_join',run_name='__main__')"
python market-research/strategies/odte-spx-credit-spread/studies/MR029-call-location-slr-opportunity-formation/verify.py
python -c "import platform,unittest; platform.machine=lambda:'AMD64'; s=unittest.defaultTestLoader.discover('market-research/strategies/odte-spx-credit-spread/tests'); raise SystemExit(not unittest.TextTestRunner().run(s).wasSuccessful())"
```

The phase commands write unique external run IDs. Stage B always reads the exact committed market freeze. External root `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR029-call-location-slr-opportunity-formation/runs/`.

| Artifact | Contract |
| --- | --- |
| `source-reconciliation.json` | Matched original calendars, parent fingerprints, and fixed cohort and SLR counts |
| `causal-episodes.jsonl.gz` | Exact daily decision clocks, Location, episode origin knownness and causal descriptors |
| `pre-outcome-pairs.jsonl.gz` | All fresh origins, exact +15-minute target, rejection reason, and paired range gaps |
| `primary.json`, `pair-outcomes.jsonl.gz` | Later-minus-origin tests, tail and support gates, and exact joined pair outcomes |
| `episode-formation.jsonl.gz` and `formation-summary.json` | Completed duration and termination, SLR first/last, sequence structure and observed age summaries |
| `opportunity-formation.jsonl.gz`, `slr-window-correspondence.jsonl.gz` | Separate realized underlying path labels and exact inherited window relationships |
| `admission-diagnosis.jsonl.gz` | Exact E02 selection, causal age, unchanged modeled lifecycle and SLR join |
| `later-feasibility.jsonl.gz`, `later-first-per-layer.jsonl.gz`, `diagnosis.json` | Later timestamps, all explicit entry checks, original position state, first per layer, exact window-start funnel and exclusive/overlapping reasons |
| `missed-windows.jsonl.gz` | All 470 captured or missed windows with reason precedence and state overlap |
| `frozen-books.jsonl.gz`, `book-comparison-days.jsonl.gz`, `economics.json` | Unchanged reference books, applicable date masks, and archived economics by opportunity or episode class |
| `cases.json`, `atlas/index.html` | Deterministic case index and 148 daily pages |

Causal and future-derived data remain physically separate. Null age for a left-censored state represents unknown true age. Zero scheduled capture for known no admission differs from an admitted non-SLR outcome.
