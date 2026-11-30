# Research index — odte-spx-credit-spread

How this research is done: [docs/research/README.md](../../docs/research/README.md). Run files are in
`C:\Workspaces\sharedData\ODTE-SPX\backtest-results` (their index is its `README.md`).

Every run and every analysis is a new file; old ones are not edited. A new view of an old run is a new analysis
that names the one it supersedes. This index only gains rows.

## Analyses

| ID | Date | Strategy version | Run | Recommendation | Human decision |
|---|---|---|---|---|---|
| [A001](analyses/A001-baseline-analysis.md) | 2026-11-29 | 1 | `20261130-013644-fd1ec3ed` | FIX_DATA_QUALITY | PENDING |
| [A002](analyses/A002-rerun-reproducibility.md) | 2026-11-29 | 1 | `20261130-031303-eebbeee9` (re-run, identical to A001's run) | FIX_DATA_QUALITY | PENDING |

## Diagnoses

| ID | Title | Category | Severity | Status | Source |
|---|---|---|---|---|---|
| D001 | Impossible VIX values pass as valid | DATA_QUALITY | HIGH | SUPPORTED | A001 |
| D002 | The 2× stop exits trades that would have recovered | EXIT_LOGIC | HIGH | SUPPORTED | A001 |
| D003 | Model prices are about 1.7× real fills | PRICING_MODEL | HIGH | SUSPECTED | A001 |
| D004 | Rule effects reverse between periods | RULE_WEIGHT | MEDIUM | INCONCLUSIVE | A001 |
| D005 | Results depend on the period | MARKET_REGIME | MEDIUM | SUSPECTED | A001 |
| D006 | Entries crowd at 10:00 | ENTRY_TIMING | LOW | SUSPECTED | A001 |

## Experiments

| ID | Hypothesis | Baseline | Candidate | Result |
|---|---|---|---|---|
| [E001](experiments/E001-vix-sanity-check.md) | Rejecting implausible VIX prints changes only the two trades they decided | v1 | v2 | Proposed |
| E002 | `stopLossMultiple` 2.5 / 3.0 with take-profit fixed at 0.25 (C002, needs the user's decision) | v2 | v3a, v3b | Not started |
| E003 | Ablation of the wall rules and positive gamma (C003) | v2 | v4a, v4b | Not started |

Candidate versions do not have to build on each other: v3 and v4 both start from v2.

## Data periods

- Development: 2026-04-01 to 08-31.
- 2026-09-01 to 11-24: seen in A001, so it cannot validate hypotheses formed there. It also holds the pricing
  calibration days (11-02 to 11-19).
- Validation for new hypotheses: data after 2026-11-24.
