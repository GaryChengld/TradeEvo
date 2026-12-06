# MR023 verification and reproduction

## Runs and source authentication

Preregistration commit `1b56dd38070b9b86b396c36292781d4a569ad004`. Corrected market-only freeze commit `78e5005f179f0f3fde3336cedb8b22b86fff5991`. The committed source hash and the independent Stage A run hash list must match before any Stage B archive opens.

External root `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR023-price-movement-development/runs/`.

| Stage | Primary run | Independent process |
|---|---|---|
| Market only | `20261206T201231Z-8debf7e1b9` | `20261206T201232Z-1dc61e9feb` |
| Completed archive linkage and atlas | `20261206T201922Z-d65dbb4f97` | `20261206T201922Z-2f60a3575b` |

SHA-256 matched byte-for-byte for all 10 Stage A artifacts and all 159 completed artifacts, including 149 HTML pages. Manifest bytes differ by run ID and are independently bound. Reproduction uses independent invocations over the same authorized archive and implementation. The atlas index links all 148 authorized dates and all supported representative cases. One preregistered case was absent, similar EntryRisk with different ExpansionRisk.

The source manifest binds MR016 features, MR017 receipt, MR019-S01 selection, MR020 risk and causal tapes, MR021 admission identities, MR022 market pairs, authorized daily SPX profiles, preregistration and Stage A implementation. The completed manifest additionally binds archived PCV2 valuation and opportunity hashes, MR020 stop records, MR021 archived books and original later marks, and MR022's later reconciliation. Each PCV2 position record is compared to exact selection identity including strike geometry, and each frozen candidate's outcome is compared in both scenarios.

## Reproduction commands

Run from the authorized Track B checkout with NumPy installed and the shared tree mounted. These commands create new run IDs. They access no sealed session.

```powershell
$env:PYTHONPATH = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -m movement_market
python -m movement_outcomes
python -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests
```

For this sandbox's Windows platform lookup, the verified invocations used a process-local `platform.machine=lambda:'AMD64'` compatibility workaround before `runpy.run_module`. Code, archive data and numerical settings were unchanged. The full Track B suite passed **234 tests**.

To verify physical hashes, run the standard-library-only `verify.py` from this study directory. Its optional first argument is the external runs root. It checks both run pairs, their exact membership and the full directional/identity censuses. It creates no files.

## Artifact schemas

Every per-mark stream keys on session `day`, exact available-at `entry` seconds and `side`. Pair streams use `day,side,exposure,reference,population` where exposure is no-new and reference is new unless a family explicitly defines an ordered movement contrast. JSON null indicates unsupported or unresolved values. Stage receipt and manifest hashes are the artifact version.

| Artifact | Contract |
|---|---|
| Stage A `source.json` | Scope, opening support, conditional populations, exact risk parity counts. |
| `movement-features.jsonl.gz` | Causal inputs, extrema, first observed open, displacement, movement, episode age, origin, support and feasibility identity. |
| `risk.jsonl.gz` | Separate observed future path stream keyed by mark and horizon. Exact bar timestamps, entry, expansion, retracement, signed values, touch and strict break. |
| `risk-decomposition-pairs.jsonl.gz` | Original primary/same-episode, all-pair census and deterministic primary members with signed own and shared decomposition, anchor prices and support. |
| `ordering.json` | Ordered/reused pair counts, covariate balance, separation, tail risk, interaction, common-date results, opening and chronological strata. |
| `episode-populations.json`, `movement.json` | Descriptive stage, composition, horizon distributions and continuous conditional versus all-scheduled associations. |
| `movement-matches.json`, `movement-matches.jsonl.gz` | Frozen movement band and observed episode-stage contrasts, compatible support and leave-one-month-out summaries. |
| Stage A `mr021-admissions.jsonl.gz` | Exact outcome-blind inherited identities only. |
| `pcv2-correspondence.jsonl.gz` | Exact selected lifecycle and opportunity fields for 5,195 positions across 7,104 construction cells. |
| `matched-correspondence.json`, `descriptive-correspondence.json` | Exposure/reference outcome estimands including archived geometry, stop accounting, profitability and complete-case support. |
| `coverage.json`, `favorable-members.jsonl.gz`, `opportunity-onsets.jsonl.gz` | Frozen opportunity identities, denominator-specific precision and recall, observed and censored onset trajectories. |
| `later-opportunities.jsonl.gz`, completed `mr021-admissions.jsonl.gz` | All 60 exact later links and all 196 admission outcomes, with own and common-path later geometry. |
| `results.json`, `cases.json`, `atlas/*.html` | Reconciled summary, deterministic cases, daily research atlas. |

## Technical correction

The first unpushed market receipt lacked the nested reproduction `stage` field. Stage B stopped at its guard before opening option outcome archives. The freeze receipt was amended to include the required schema field. Market code, inputs, output hashes, estimates, support and classifications were unchanged. An initial successful complete smoke run preceded the final addition of later shared-path diagnostics and strike-distance cohort summaries. Only the independently reproduced completed artifacts listed above are the delivery record.
