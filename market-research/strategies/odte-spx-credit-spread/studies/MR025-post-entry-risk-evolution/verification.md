# MR025 verification and reproduction

## Commits and run identities

The initial Track B branch and remote both resolved to `ee195c4046fc35dade03e92dbbf4da54a9fe548a`, the checkout was clean and the registry had no MR025 entry. The primary workspace on main was left alone. Preregistration `d07304595fbafbd1d71aab0cdb989481957a99cd`. Authenticated market-only freeze `56e4997515d24824bb19417c9f441ba1be4d95a1`.

External runs root `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR025-post-entry-risk-evolution/runs/`.

| Stage | Primary run | Independent reproduction | Matching output hashes |
|---|---|---|---:|
| Market only | `20261206T230757Z-b2da85dd70` | `20261206T230757Z-111c980889` | 6 |
| Completed lifecycle, warning and atlas | `20261206T232226Z-2b0e69782d` | `20261206T232226Z-f08fedddb4` | 167 |

Both independent executions are separate invocation processes over the same authorized archive and deterministic implementation. They reproduce all declared data products byte-for-byte. Physical manifest hashes are independently bound and differ by run identity. The completed run contains 149 HTML pages, including an index and 148 date pages. Each date can open any exact selected position. The primary completed run occupies approximately 111 MB, including the atlas. Underlying paths and adjusted modeled marks are separate data products.

## Source authentication and scope

The market-only guard checks the committed specification and code hashes, archive selection and market source identity, exact dates and every deterministic file digest before opening lifecycle, payoff, opportunity and stop archives. Stage A authenticated and reused MR019-S01 selection, MR020 causal profiles and observed risk, and the exact authorized SPX daily profile fingerprints. For supported inherited horizons, recomputed observed SPX paths matched the entire archived risk objects, including the end, direction, steps and strict exceedance clocks.

Completed analysis authenticates MR019-S01 archived lifecycles, exact geometry and labels, MR020 archived supported adjusted debit-buffer marks, MR006-S01 manifest, MR015 discovery receipt, MR016 feature receipt and relevant context, MR017 admission and payoff receipts, MR018 diagnosis, exact PCV2 replay, MR021 admission and analysis, MR022 and MR023 analysis and MR024 admitted and paired outcomes. MR021 and MR024 exact scenario books were checked against their frozen admission ledgers and PCV2 valuation identity. The full audited artifact hashes are in the committed receipts and external manifests. Neither sealed data nor an independent validation cohort was accessed.

## Commands

From the Track B repository checkout with NumPy and the read-only authorized historical archive and configured external output root available.

```powershell
$env:PYTHONPATH = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -m post_entry_market
python -m post_entry_analysis
python -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests
```

Each execution creates a new run ID. Stage B opens only the committed market freeze and its specified reproduction, which already precede Stage B archive access. In this Windows sandbox a process-local `platform.machine=lambda:'AMD64'` compatibility shim was used with `runpy`. **252 Track B tests passed.** Run `python verify.py` from this study’s directory, with an optional external runs root. It checks both manifest and artifact pairs and independently reconciles all 5,195 exact selected identities, 10,390 scenario lifecycles, 4,577 archived stop records, 51,950 candidate-scenario-landmark assessments and the 148 atlas date links.

## Artifact contracts

Market records identify `day`, `entry` available-at seconds, `side` and immutable PCV2 `id`. Position records carry complete exact geometry/configuration, and scenario records carry the original scenario candidate identity and credit. Blank and null support never substitute zero. Defined zero indicates supported zero movement, zero measured margin component, or a known status as documented. Large machine-readable results remain outside Git.

| Stage | Artifact | Contract |
|---|---|---|
| A | `market-summary.json` | Source and population census, side/horizon support, exact inherited parity and named dynamic column schema |
| A | `positions.jsonl.gz` | Complete exact construction, entry-known context, prior PCV1 identity indicator and observed deadline anchor |
| A | `fixed-risk.jsonl.gz` | Exact supported observed future risk by horizon, adverse/favorable, signed terminal, strict exceedance and strike crossing clocks |
| A | `dynamic-buffer.jsonl.gz` | Compact causal completed-bar arrays in documented column order, signed close movement and clearance, net and peak use, rolling ranges, speed, VIX and recovery |
| A | `causal-landmarks.jsonl.gz` | W01–W04 at known exact causal price landmarks before attaching outcome eligibility |
| A | `buffer-states.jsonl.gz` | First state entry, observation occupancy, transitions and first threshold recovery and re-expansion |
| B | `lifecycles.jsonl.gz` | Exact original scenario archive, assessment, original exit, verified actual holding and unresolved tentative diagnostics, contemporaneous archived headroom |
| B | `stops-and-overshoot.jsonl.gz` | Gross and net accounting, strict margin, current and prior clearance and price, supported pre-stop trajectories, overshoot and ambiguity |
| B | `post-stop-recovery.jsonl.gz` | Original stop anchor and price-only exact post-stop observations by horizon and R1–R7 cases |
| B | `scenario-transitions.jsonl.gz` | Same-geometry scenario states, credits, actual payoff arithmetic and supported raw adjustment components |
| B | `common-mark-margin.jsonl.gz` | Exact common timestamps during both supported lifecycles, archived headroom and debit-versus-threshold arithmetic |
| B–D | `lifecycle-summary.json`, `risk-sets-and-competing.json`, `scenario-summary.json`, `dynamic-summary.json`, `chronology.json` | Direction/scenario economic, competing, price-path, opportunity, uncertainty, time strata, recovery and transition summaries |
| C | `warning-observations.jsonl.gz`, `warning-compatible-pairs.jsonl.gz`, `warning-summary.json` | Causal feature availability, at-risk scenario eligibility, stop and price outcomes, false alarms, registered matching calipers and fixed-band exploratory comparisons |
| D | `entry-context.jsonl.gz`, `frozen-book-identities.jsonl.gz`, `frozen-books-summary.json` | Inherited available context, catalog and exact chronological audits with original MR017 and PCV2 replay kept distinct |
| D | `results.json`, `cases.json`, `atlas/*.html` | Reconciled results, deterministic supported and absent cases, daily exact position viewer |

## Technical correction

The first completed integration check identified an unresolved record with an archived tentative exit event and holding diagnostics. The initial check had assumed that every archived holding diagnostic had a resolved lifecycle. The corrected code authenticates tentative holding risk against its recorded tentative anchor and stores it separately. It leaves the outcome unresolved, retains the price-only paths, and does not treat the tentative event as a realized stop or as observed adjusted valuation history. The interval risk-set inventory also explicitly removes entry-censored unresolved records from the opening elapsed denominator and reports new entrants separately for absolute clock intervals. No scientific thresholds, construction, observed market records, or archived exits or payoffs changed.

An initial successful integration run preceded final publication of archived pricing settings, raw-to-adjusted accounting support, inherited RSI and volume context, within-band warning diagnostics, and exact prior-book scenario transitions. Those diagnostics supplement the frozen definitions. Both final run pairs preserve the integration run’s selected identities, lifecycle and opportunity status counts, original economic and risk comparisons, competing-exit results and representative cases.
