# Research index — odte-spx-credit-spread

How this research is done: [docs/research/README.md](../../docs/research/README.md). Run files are in
`C:\Workspaces\sharedData\ODTE-SPX\backtest-results` (their index is its `README.md`).

Every run and every analysis is a new file; old ones are not edited. A new view of an old run is a new analysis
that names the one it supersedes. This index only gains rows.

**Official baseline: version 2, run `20261130-041421-81f7c529` (commit `61354af`, clean), A004. Approved by the
user on 2026-11-29.** Earlier: version 1, run `20261130-033108-8ec0c9cf` (commit `e3d817e`), A003.

## Analyses

| ID | Date | Strategy version | Run | Recommendation | Human decision |
|---|---|---|---|---|---|
| [A001](analyses/A001-baseline-analysis.md) | 2026-11-29 | 1 | `20261130-013644-fd1ec3ed` | FIX_DATA_QUALITY | PENDING |
| [A002](analyses/A002-rerun-reproducibility.md) | 2026-11-29 | 1 | `20261130-031303-eebbeee9` (re-run, identical to A001's run) | FIX_DATA_QUALITY | PENDING |
| [A003](analyses/A003-clean-baseline.md) | 2026-11-29 | 1 | `20261130-033108-8ec0c9cf` (clean commit, identical; official baseline) | FIX_DATA_QUALITY | PENDING |
| [A004](analyses/A004-v2-vix-validation.md) | 2026-11-29 | 2 | `20261130-041421-81f7c529` (E001, clean commit `61354af`) | TEST_CANDIDATE | APPROVED (v2 is the baseline) |

## Reviews

| ID | Date | Reviewed | Decision | Response |
|---|---|---|---|---|
| [R001](reviews/R001-review-of-A001-A002.md) | 2026-11-29 | A001, A002, E001 | Approved with minor changes | Accepted; clean baseline (A003), E001 revised, D002 → SUSPECTED, D007 found |
| [R002](reviews/R002-review-of-A003-and-E001.md) | 2026-11-29 | A003, E001 | Approved with minor clarifications | E001 implemented; E009 added with a window change; E004 to start with asymmetric errors |

## Diagnoses

| ID | Title | Category | Severity | Status | Source |
|---|---|---|---|---|---|
| D001 | Impossible VIX values pass as valid | DATA_QUALITY | HIGH | CONFIRMED (E001, A004) | A001 |
| D002 | The 2× stop exits trades that would have recovered | EXIT_LOGIC | HIGH | SUSPECTED (was SUPPORTED; R001) | A001 |
| D003 | Model prices are about 1.7× real fills | PRICING_MODEL | HIGH | SUSPECTED | A001 |
| D004 | Rule effects reverse between periods | RULE_WEIGHT | MEDIUM | INCONCLUSIVE | A001 |
| D005 | Results depend on the period | MARKET_REGIME | MEDIUM | SUSPECTED | A001 |
| D006 | Entries crowd at 10:00 | ENTRY_TIMING | LOW | SUSPECTED | A001 |
| D007 | The opening VIX is not validated | IMPLEMENTATION | HIGH | CONFIRMED (E001, A004) | A003 |
| D008 | The collector writes other indexes into the VIX field | DATA_QUALITY | MEDIUM | SUPPORTED | A004 |

## Experiments

Phase 1 (E001) makes the baseline reliable. After it, every candidate branches from the same v2 baseline. Only
accepted changes are combined, and the combination is re-run, because changes can interact.

| ID | Hypothesis | Baseline | Candidate | Result |
|---|---|---|---|---|
| [E001](experiments/E001-vix-sanity-check.md) | Central VIX validation removes impossible values and changes only what depended on them | v1 | v2 | ACCEPTED (data fix): all 12 criteria met, A004; approved by the user |
| E002 | `stopLossMultiple` 2.5 / 3.0 with take-profit fixed at 0.25 (C002, needs the user's decision) | v2 | v3a, v3b | Not started |
| E003 | Ablation of the wall rules and positive gamma (C003) | v2 | v4a, v4b | Not started |
| E004 | Pricing sensitivity: do the conclusions hold if model prices are ×0.6, ×0.8, ×1.2? (R001) | v2 | pricing scenarios | Not started |
| E005 | `entryStart` 10:30 instead of 10:00, full re-run (D006) | v2 | v5 | Not started |
| E006 | `takeProfitFraction` alone, separate from E002 (R001) | v2 | v6 | Not started |
| E007 | Ablation of the VIX confirmation rules (R001) | v2 | v7 | Not started |
| E008 | Ablation of the ADD confirmation rules (R001) | v2 | v8 | Not started |
| E009 | Entry persistence: `entryConfirmationSteps` 2; the 09:55 step may count as the first confirmation, so timing stays out of the test (R002, changed in its response) | v2 | v9 | Not started |
| [E009](experiments/E009-entry-persistence.md) (revised) | Both window variants, as separate versions (user, 2026-11-29): 9a lets 09:55 confirm, 9b resets outside the window (R002 original) | v2 | v9a, v9b | Proposed |

Order after E001 (R001, revised by R002): diagnostic capability (no decision changes) → E004 → E005 and E009
(independently, each against v2) → E007, E008, E003 → regime research (D005) and strike selection → E002, E006.
v2 becomes the official baseline only after E001's official run passes and the user approves it.

## Diagnostic capability (no change to trading decisions)

- Underlying observation continues after a trade exits, to exitBy: distance to the short strike at 30, 60 and 120
  minutes and at exitBy, minimum distance, and time near the strike (R001).
- Descriptive market facts in the trace, not scored: opening range against EM, 30- and 60-minute SPX trend,
  realized volatility, ADD trend, distance to each wall (D005, R001).
- A pricing model hash in the run manifest.

## Data periods

- Development: 2026-04-01 to 08-31.
- 2026-09-01 to 11-24: seen in A001, so it cannot validate hypotheses formed there. It also holds the pricing
  calibration days (11-02 to 11-19).
- Validation for new hypotheses: data after 2026-11-24.
- Data-quality fixes such as E001 use the whole period, because they are judged on correctness, not performance.
