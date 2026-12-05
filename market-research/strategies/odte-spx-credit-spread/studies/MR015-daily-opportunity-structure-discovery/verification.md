# MR015 verification and reproduction

The preregistration was committed as `6c4e490de101d9ab43abfb99b12bc4d158c204ce`. The feature definitions, source and artifact fingerprints were committed as `ac28bedf6f8d6ded74a558a5180324fe836f9d1e` before the outcome join. The discovery selects using archived outcomes by design. The [feature receipt](feature-freeze.json) and [discovery receipt](discovery-receipt.json) pin the original stage manifests and every deterministic file.

| Stage | Original run | Reproduction |
| --- | --- | --- |
| Causal feature freeze | `20261205T203439Z-bd8fd4237b` | `20261205T203456Z-dc539db8c9` |
| Retrospective discovery | `20261205T204450Z-2e165dea87` | `20261205T204653Z-ed3107e6e6` |

All runs are under `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR015-daily-opportunity-structure-discovery\runs\`. Open `atlas/index.html` under the original discovery run.

## Validation

- The 130-test Track B regression suite covers exact candidate identity, inherited zones, interruption and tie rules, known feature clocks, MR006 swing availability, missing indicator history, non-overlap at equal mark times, same-date matching, adverse excursion thresholds and sign reversals under different weights.
- The read-only verifier reconciles all 148 profiles, 3,552 market feature/path identities, 21,312 candidates and inherited outcome fields against authenticated historical cells. It tests all 4,251 new windows for exact membership and adjacency and all 567 inherited zones for stable or isolated identity. It distinguishes unavailable P&L from zero and checks capacity witness exits.
- Two runs per stage reproduced five feature and 187 discovery artifacts byte for byte. The verifier parses 148 dated SVGs and 20 additional SVG views and checks atlas navigation. It confirms the 45-minute arrays terminate at the available-at mark and that no original candidate or future outcome flags appear in the causal feature tape.
- Completed source manifests timestamp stages independently and preserve code, parent hashes and outcome access boundaries. Output hashes exclude run manifests because independent run IDs differ.

From the Track B worktree, after reproducing the runs described in the [README](README.md), the committed receipts can be independently verified with:

```powershell
python -B "market-research/strategies/odte-spx-credit-spread/studies/MR015-daily-opportunity-structure-discovery/verify_reproduction.py"
```

## Technical corrections

The first discovery attempt `20261205T204153Z-c6c9cf4df7` completed the tables but stopped when the aggregate renderer read the support field one nesting level too early. The failed run remains in its own directory. The renderer now handles unsupported offsets and produces separate bp, point and normalized views. The final runs also retain the original zone and hindsight window in case details. These corrections changed the presentation and provenance exports while preserving the frozen feature definitions, window rules, comparison cohorts and statistics. Only the finalized runs appear in the receipts.

Historical per-symbol receipt timing and pricing accuracy remain unverified. The inputs are authenticated generated artifacts from the opened archive. No new raw, unopened or sealed observations, pricing calculations or chronological books were needed.
