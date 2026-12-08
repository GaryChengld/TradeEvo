# E023 Final Closing Report

2026-12-07. **E023 is CLOSED — NOT ADOPTED.** One local closing commit; nothing pushed; no next study started.
This report was written after the commit and is **not committed**.

## 1. Closing commit

`56d633475c039a81b2d85fb72fb0875c4a2119ff` (parent `1de04c3`), "Close E023: credit-based strike selection, not adopted".

## 2. Committed files (38: 36 added, 2 modified, under `strategies/odte-spx-credit-spread/`)

| Location | Files |
|---|---|
| `experiments/E023/phase2/` (5, added) | `E023Matched.java`, `level1.py`, `level1-result.json`, `level2.py`, `level2-result.json` |
| `experiments/E023/phase3/` (21, added) | `E023-final-research-review.md`, `g2.py`, `g2-result.json`, `gate.py`, `input-provenance-decision.md`, `mutate.py`, `mutation-results.json`, `mutation-results-r2.json`, `output-manifest.json`, `parity.py`, `parity-result.json`, `pre-backtest-gate.json`, `pre-backtest-hold.md`, `render.py`, `run.py`, `score.py`, `score-result.json`, `score-tables.md`, `storage.py`, `test_parity.py`, `test_score.py` |
| `experiments/E023/closing/` (10, added) | `audit.py`, `audit-result.json`, `E023-pre-closing-integrity-review.md`, `closing-file-manifest.json`, `final-adjudication-record.md`, `final-closing-record.md`, `closing-readiness-report.md`, `finalize.py`, `final-integrity-manifest.json`, `final-integrity-manifest-r2.json` |
| strategy root (2, modified) | `research-index.md`, `lessons-learned.md` |

These are the 37 registered files plus `final-integrity-manifest-r2.json`, which exists because the original manifest had to
be kept. The attribution correction was appended to `closing-readiness-report.md` section 13, not placed in a new file.
No backtest output, raw data, credential or machine memory file is in the commit; total 911 KB.

## 3. Final classification

| | v26 (primary) | v27 (secondary) | v28 (secondary) |
|---|---|---|---|
| G2 | PASS | PASS | PASS |
| G3 | RISK CONCERN | RISK CONCERN | RISK CONCERN |
| Economics against v25 | NO HISTORICAL ECONOMIC ADVANTAGE (G4) | no historical economic advantage | no historical economic advantage |
| Result | RESEARCHED — NOT ADOPTED | RESEARCHED — NOT ADOPTED | RESEARCHED — NOT ADOPTED |

Against v3 the label stays MIXED, which is not an advantage. v28 is not adopted as an Experimental Common Foundation
strategy version. The Common Trading Specification remains a research constraint for future independent strategies.

## 4. EPD-1

Post-outcome human adjudication, unchanged: non-Base runs re-ran entry scoring, against the execution authorization. Found
before any economic read, not put to the user under STOP, and first reported as an unconditional G1 PASS. G1 is **PARTIAL
ACCEPTANCE**; the unconditional PASS is not restored. [Record](final-adjudication-record.md).

## 5. Formal evidence eligibility

3 Base candidate runs: formal. 9 non-Base candidate runs: NON-COMPLIANT (EPD-1), exploratory only. E4 pricing robustness:
**NOT ASSESSABLE**, neither pass nor failure.

## 6. Final integrity manifest

| Manifest | SHA-256 |
|---|---|
| [final-integrity-manifest-r2.json](final-integrity-manifest-r2.json) (current) | `a389e8b9e708dfcbd0b254089e9a495f42a6ca77534af7e4bc25ee28781c7aa9` |
| [final-integrity-manifest.json](final-integrity-manifest.json) (original, kept) | `710885478d7be1de6a9acbdaaad391f2a3d647b30232836b9ce652b085f308ac` |

Reason for revision 2: three listed files changed on closing (readiness report correction, closing record status line, index
status cell). Before the commit: 12 candidate runs, 8 baseline records, frozen design, 12 candidate configurations, scoring
tools (by `finalize.py`); implementation clone and production code (git commands); JAR, 36/36 Coverage Harness freeze
entries, 8/8 baseline configurations (SHA-256 in the verification script, JAR also by `sha256sum`). The verification script
is not committed; its source and hash are inside revision 2.

## 7. Fresh clone verification (repository)

New clone, line-ending conversion off for that clone command only (no configuration changed).

| Check | Result |
|---|---|
| HEAD is the closing commit; clean tree | yes |
| Committed file list equals manifest plus itself | 38/38 |
| Manifest SHA-256; listed repository files | `a389e8b9…` equal; 37/37 |
| Original manifest kept | yes |
| Frozen design; configuration manifest | match |
| Candidate / baseline configurations | 12/12, 8/8 |
| Implementation `4255d8b` is an ancestor; production code equal to it | yes |
| Scoring tools; committed Coverage Harness files | 9/9, 11/11 |
| Research index status | CLOSED — NOT ADOPTED |
| Synthetic tests (`test_score`, `test_parity`, `test_analyze`) | 22, 11, 8: all OK |

Not run: Java tests, backtests, scoring, economic analysis.

## 8. External storage verification

| Check | Result |
|---|---|
| Files under `sharedData/ODTE-SPX/backtest-results/E023/` | 63/63 match, none unlisted |
| Candidate runs | 12/12 |
| Baseline records | 8/8 |
| Executable JAR `aeec37ff…` | matches, but **only in the session scratchpad (temporary); no copy in `sharedData`** |
| Backup | **BACKUP NOT AVAILABLE** |

## 9. Research index

E023 status cell: **CLOSED — NOT ADOPTED**, with EPD-1, G1 partial acceptance, E4 not assessable, v26–v28 not adopted,
baselines unchanged. Earlier status text kept. No other line changed: M022 DRAFT — DEFERRED, M024 BACKLOG, M025 BACKLOG,
priorities unchanged.

## 10. Baselines

v3 = OFFICIAL BASELINE. v25 = DEVELOPMENT BASELINE — UNVALIDATED. No configuration changed; no upgrade or rollback.

## 11. Git status

At the commit: working tree clean. `main` is **5 ahead, 0 behind** `origin/main` (last known remote state; not fetched).
This report is now the only untracked file. Nothing pushed.

Track B: its branch moved from `c13923d` (recorded at the E023 runs) to `ce3e642` by commits in its own worktree, all under
`market-research/`. E023 did not write to it and the closing commit does not touch it.

## 12. Known limitations

- EPD-1; non-Base evidence exploratory only, with 187 exits not independently verifiable.
- Every version loses in development; model prices, not fills; reused 146 days and overfitting risk.
- v25 UNVALIDATED; Q9 UNVERIFIED; PCV2 Level 1 PASS on the authorized subset only.
- D1 composite verification (two excluded files not re-verified); Historical Regression non-semantic exception.
- The JAR is not durably stored; rebuilding from `4255d8b` is not shown to give the same bytes.
- Hashes are of LF bytes. A checkout with `core.autocrlf=true` converts line endings, so working-file hashes of such a
  clone would differ; compare committed blobs or clone with conversion off.
- BACKUP NOT AVAILABLE. All STOP and failure records are kept.

## 13. Update (appended 2026-12-07)

The user then asked to commit and push all changes. This report is committed on top of the closing commit and `main` is
pushed to `origin`. The statements above about "not committed" and "nothing pushed" describe the state before that request.
