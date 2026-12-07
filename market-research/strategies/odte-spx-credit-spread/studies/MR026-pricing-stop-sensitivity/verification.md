# MR026 verification and reproduction

## Commits and runs

Authorized base `c1fdf285a8288671946ff96ca58dd7cb22bf9d89`. Local Track B branch, remote, worktree and prior registry were checked before implementation. Preregistration `b7c80d24acf1b8816dbfaa24d357793bb7fa0e6a`. Archive support freeze `5329f3051c89800dd0588d77d981d9b28bb302ea`. The separate primary workspace on main was left alone.

External root `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR026-pricing-stop-sensitivity/runs/`.

| Stage | Primary run | Independent reproduction | Matching output hashes |
|---|---|---|---:|
| Archive support | `20261206T234713Z-d42b34dab0` | `20261206T234713Z-c1a95671d7` | 4 |
| Component analysis and daily atlas | `20261206T235411Z-13dfcb55c4` | `20261206T235524Z-15460de563` | 159 |

The completed artifact inventory includes 149 HTML pages, with one index and 148 date pages. Every date supports the exact position viewer. Both run pairs were separately invoked and reproduced byte-for-byte across all declared outputs. Manifests have unique run identifiers and individually authenticated physical hashes.

## Archive validation

The support stage authenticates all original selection identities, MR019-S01 revaluation and opportunity labels, adjusted stop-buffer trace lineage from MR020, raw mark metadata through the exact MR019 archive reference or PCV2 new path, and MR025 position, lifecycle, common-mark and scenario transition receipts. The exact authenticated phase-01 parameters identify the pricing factors, per-spread slippage, fee and multiplier. Archive source IDs and hashed calendar profiles are bound from committed receipts. MR006-S01, MR017 payoff and preserved replay, MR018, MR021, MR023 and MR024 are authenticated even when only book or historical context is relevant. Case and freeze files never contain sealed dates. The completed analysis is guarded by the committed support receipt and exact code/manifest link.

The 5,195 selected identities were checked against full exact geometry, credits, width, side, original timestamps and model configuration fingerprints. Canonical L1 common debit values exactly reproduce the stored MR025 inverse-headroom encoding. At a directly archived exit, timing evaluation uses the exact original episode debit. No missing adjusted values are derived from raw marks. At a supported common interval, a conservative inverse threshold test uses archived raw extrema solely to certify whether the unchanged Policy D ambiguity branch applies. The test never emits a synthetic adjusted interval quote. Non-exit floating-boundary uncertainty and indeterminate raw interval predicates remain explicit missingness where relevant.

Event parity verified all 1,411 fully observable original S00 and 2,463 S03 events, balancing the S03 fee standardization against actual original fees. Unknown exits retain null payoffs. Existing outputs for MR017, MR021, MR024, MR025 and the selected opportunity identities are unchanged.

## Reproduction

Run in the Track B checkout with NumPy, the authorized data root mounted and the shared research directory writable.

```powershell
$env:PYTHONPATH = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -m pricing_sensitivity_support
python -m pricing_sensitivity_analysis
python -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests
```

Each invocation writes to a distinct run ID. The analysis reuses the **committed** support run and its separately verified reproduction. Commands in this Windows environment used the process-local `platform.machine=lambda:'AMD64'` workaround with `runpy`. **All 260 Track B tests passed.** From this study directory, run `python verify.py` to verify both run pairs including ordered common prefix, simultaneous debit identity, 20,780 scenario rows, stop arithmetic, original parity and atlas date links. An optional path overrides the external run root.

The first full test invocation identified a synthetic fixture missing the nested archived position’s entry timestamp. The fixture was corrected to include it and the floating-envelope assertion was adjusted for numeric precision. The preregistration, analysis code, all archived data, estimates and run hashes were unaffected.

## Artifact schemas

All position rows use `day`, `entry` available-at seconds, `side` and exact PCV2 `id`. Valuation marks add the exact available-at `at` identity. Scenario rows add S00/S01/S02/S03 and declared credit and debit sources. Null means unobserved, ineligible or unresolved as indicated by status. Numeric zero is a known value. Bulk tapes and the atlas stay in the run directories.

| Stage | File | Contract |
|---|---|---|
| A | `support-summary.json` | Original selection, fees, opportunity, states, exact simultaneous and contiguous support census |
| A | `positions.jsonl.gz` | Immutable PCV2 geometry, original lifecycle, adjusted credits, exact label and causal entry-known context |
| A | `support-windows.jsonl.gz` | Exact effective deadline, both original exits, both adjusted trace clocks, frozen prefix and gap reason, raw inventory and unresolved tentative flags |
| A | `exact-common-marks.jsonl.gz` | Entire original MR025 pair intersection and primary flag. Original credit-linked headrooms and debit encoding, exact original exit debit when recorded and raw interval support metadata |
| B | `same-mark-components.jsonl.gz` | Four-bit mechanical threshold flags, four margins, mark arithmetic, net snapshots, supported alive marks and additive identities |
| B/C | `position-crossings-and-horizons.jsonl.gz` | First supported stop/target thresholds, first combined attribution, at-risk masks, horizon knownness, original transition attribution and parity flags |
| C | `synthetic-lifecycles.jsonl.gz` | Four rows per selected identity, supported first event or censored/unsupported/invalid status, credit, fee, exact debit, payoff and support boundary |
| C | `paired-payoff-accounting.jsonl.gz` | Same-identity resolved scenario-pair credit, debit, fee and net components and exact outcome timestamps |
| C | `underlying-stop-correspondence.jsonl.gz`, `market-correspondence.json` | Exact stop anchor, observed clearance, peak risk, crossing ambiguity, prior mark and observed SPX-only subsequent horizons. Original archived stop benchmark summaries retained separately |
| D | `frozen-book-links.jsonl.gz`, `frozen-books-summary.json` | Original archived admitted identities by book and scenario, paired support, primary bounds, synthetic resolution and unchanged original economics |
| B–D | `results.json`, `cases.json`, `atlas/*.html` | Arithmetic and event effects, dates, confidence and identification bounds, period/month/geometry strata, competing incidence, transition matrices, payoff support and deterministic case links |

Representative case categories absent inside primary support were debit-only additional stop, strictly earlier paired credit-only or debit-only stop, lower-credit or higher-debit strictly later target, resolved S00 target to synthetic stop, target then later mechanical stop, and an earlier observed stop with lower overshoot. Delayed or earlier possibilities beyond the common observed path remain explicitly unidentified.
