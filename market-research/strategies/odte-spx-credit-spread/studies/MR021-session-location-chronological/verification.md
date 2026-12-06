# MR021 verification and reproduction

## Pinned sources

| Source | Authenticated record |
| --- | --- |
| Research base | `9c544f466c2ca0ef8a344ffb875b5eff275bc0bd` |
| MR021 preregistration | `243a9311e2c9066911f6ef99e5f76c9d5431c455` |
| MR021 admission freeze | `5e05641ac983b8ce75268fd6e83bf65b7c33dc21` |
| MR020 causal and separate price-free risk | [Market freeze](../MR020-adverse-movement-risk-discovery/market-freeze.json) |
| MR020 observed stop-buffer and archived quote alignment | [Joined receipt](../MR020-adverse-movement-risk-discovery/joined-receipt.json) |
| PCV2 all scheduled cell identities | [Selection freeze](../MR019-S01-unconstrained-target-credit/selection-freeze.json) |
| PCV2 original lifecycles and opportunity identities | [Revaluation receipt](../MR019-S01-unconstrained-target-credit/revaluation-receipt.json) |

The first stage opened only the MR020 causal feature tape and PCV2 construction outputs. It authenticated those inputs against committed receipts. The price-free future risk tape, MR020 stop diagnostics, completed daily market profiles for independent extrema audit, and PCV2 archived lifecycle and opportunity labels were accessed by the analysis only after it authenticated both admission ledgers and the Git commit. Both stages enforce the approved chronological scope. The original joined and archive artifacts were read-only. No prices, historical configurations or earlier verdicts changed.

## Deterministic runs

Root outside Git is `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR021-session-location-chronological/runs/`.

| Stage | Primary | Independent invocation | Identical artifacts |
| --- | --- | --- | ---: |
| Admission | `20261206T175712Z-38e0812b3d` | `20261206T175712Z-026d22eafd` | 5 |
| Outcome and diagnostics | `20261206T180632Z-f621f10aa0` | `20261206T180633Z-569b68cf97` | 159 |

[Admission receipt](admission-freeze.json) · [Final analysis receipt](analysis-receipt.json)

The full Track B suite passed **216 tests**. The verifier additionally checked 1,776 scenario records against original outcomes and all frozen admissions, 2,844 book/window records, 148 daily atlas pages, exact unresolved identity cancellation, and the equality of core outputs against the first successful analysis. Registered risk and payment decisions remained identical.

## Implementation corrections and disclosures

The first post-freeze attempt stopped on a lookup that passed a three-field directional key to the two-field causal-feature dictionary. It produced zero report or book artifacts and changed no admissions. The technical correction slices the causal lookup to date and timestamp while retaining the direction on the risk and outcome keys. The first successful run after the correction, `20261206T180442Z-00158d8267`, was retained. Supplemental context and atlas presentation were then completed. Both final invocations agree byte for byte on all deterministic artifacts and the unchanged primary results agree with the first successful run. No registered thresholds, endpoints, masks or verdict logic changed.

The verified post-freeze study uses completed historic profiles to audit the causal extrema. Historical external TradingView receipt timing is assumed as recorded and remains unverified. Forecast support is based on the archived five-minute sampling and cannot establish intrabar order.

## Local reproduction

From the Track B branch root with the standard research environment and authenticated sources present:

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
python -m location_admission
python -m location_analysis
python market-research/strategies/odte-spx-credit-spread/studies/MR021-session-location-chronological/verify_reproduction.py
python -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests
```

Run the first two commands as independent invocations and compare deterministic output maps, keeping the committed receipt intact. Both generate unique external directories. In a locked Windows research shell where the scientific stack's host probe is denied, the tests and runs can use the inherited process-local `platform.machine` override for the known AMD64 host. It affects import discovery only.
