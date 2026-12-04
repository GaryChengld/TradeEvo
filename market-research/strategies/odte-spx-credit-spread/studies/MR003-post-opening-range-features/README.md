# MR003 — Post-Opening Range opportunity feature analysis

The scope is 10:00 inclusive to noon exclusive, with 10:00–11:00 designated core and 12:00–12:30 comparison-only. The 09:30–10:00 Opening Range, 13:00 exit deadline, pricing scenarios, fixed policies, strikes and quality gates come from MR002-S01. The opened generated dataset through November 24, 2026 is the approved population. No prices are refreshed and no raw or sealed session contents are used.

[Results](report.md) · [Method and timing audit](design.md) · [Feature dictionary and output map](feature-dictionary.md) · [Candidate hypotheses](hypotheses.md)

## Reproduction

Use the repository root on the authorized Track B branch and the existing Python environment with NumPy and SciPy.

```powershell
$features = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
python -B -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests -v
python -B "$features/run_mr003.py"
$runId = Read-Host "Enter the MR003 run ID printed above"
python -B "$features/summarize_mr003_sessions.py" $runId
```

In the last command, substitute the identifier printed by the main run. The runner uses preexisting MR001 profiles, MR002 Scenario B rows, and MR002-S01 zone, noon-comparison and representative artifacts. It checks the parent checksums and records normalized source hashes in its manifest. The session analysis fingerprints its main run inputs and records its own code hashes. The commands use the authorized generated output root and assign new IDs. Tests use synthetic input where they exercise data loading.

## Outputs

The reviewed main run is `20261204T191501Z-067182e9df`. Its day-level comparison is `20261204T191652Z-764ce408cb`, under `session-analysis/` within the main run. Review the main `manifest.json` for the Git base, collector reference, code hashes and environment. The early MR003 run `20261204T190451Z-bfabe51090` remains available. The reviewed run adds Gamma context at each lag and clarifies consolidation units. The causal feature and candidate datasets reproduced exactly. The primary statistical tables reproduced within floating-point tolerance.

```text
C:\Workspaces\sharedData\ODTE-SPX\market-research\MR003-post-opening-range-feature-analysis\runs\20261204T191501Z-067182e9df
```

- `datasets/` holds the causal feature stacks, context-only breadth and Gamma, full population and sample subsets, both match sets, and day-level opening and case data.
- `summary/` holds the feature dictionary, population support, distributions, ranks, context and MAE tables, and case annotations.
- `session-analysis/20261204T191652Z-764ce408cb/` holds per-session opportunity exposure, complete versus partial Opening Range associations, time-only and configuration-only margins, and matched versus unmatched entry contrasts.
- `charts/` holds the 13 SVGs, including the October 12 and contrasting September cases.
