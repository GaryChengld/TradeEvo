# E023 Final Closing Readiness Report

Date 2026-12-07. **Ready for closing; waiting for the closing commit authorization.** Not committed, not pushed, E023 not
marked CLOSED, no next study started.

## 1. EPD-1 final adjudication

Registered (Option B, **post-outcome human adjudication**). The frozen design's requirement was met; the execution
authorization's requirement (no entry scoring in non-Base scenarios) was violated. Found before any economic read but not
put to the user under STOP, then reported as an unconditional G1 PASS: a research execution management error. Observed
identity consistency was verified; enforced frozen identity was not implemented.
[Record](final-adjudication-record.md).

## 2. G1 final status

**PARTIAL ACCEPTANCE — BASE EVIDENCE RETAINED — NON-BASE EVIDENCE NON-COMPLIANT.**

| Candidate runs | Count | Eligibility |
|---|---|---|
| Base (a1.0-b1.0) | 3 | FORMAL |
| Other cells | 9 | EXPLORATORY ONLY — NON-COMPLIANT (EPD-1) |

## 3. E4 evidence eligibility

**NOT ASSESSABLE — INSUFFICIENT COMPLIANT SCENARIOS**, all comparisons. Neither a pass nor a failure. No label changes:
the primary conclusion rests on Base E1. `score-result.json` is unchanged.

## 4. Final candidate classification

| | v26 | v27 | v28 |
|---|---|---|---|
| Practical suitability | PASS | PASS | PASS |
| Risk | RISK CONCERN | RISK CONCERN | RISK CONCERN |
| Historical economic advantage | NO | NO | NO |
| Result | RESEARCHED — NOT ADOPTED | RESEARCHED — NOT ADOPTED | RESEARCHED — NOT ADOPTED (also not as Experimental Common Foundation) |

Not a proof of statistical disadvantage: the Base intervals against v25 cross zero. Against v3 the label stays MIXED.

## 5. Baseline confirmation

v3 = **OFFICIAL BASELINE**. v25 = **DEVELOPMENT BASELINE — UNVALIDATED**. No configuration changed; no upgrade or rollback.

## 6. Lessons-learned changes

[lessons-learned.md](../../../lessons-learned.md): 16 lines appended, nothing else changed. Seven E023 entries: the six you
listed (A–F) and the earlier reviewed "common trading specification is not a strategy". The SREP document is **not**
modified; the STOP conditions are recorded in the [closing record](final-closing-record.md) section 5.

## 7. Research index changes

[research-index.md](../../../research-index.md): one line, the E023 status cell, now "FINAL ADJUDICATION RECORDED, CLOSING
PREPARED, **NOT CLOSED**". Earlier status text is kept in the cell. No row added; M022, M024, M025 and priorities unchanged.

## 8. Complete closing file list (37 files, under `strategies/odte-spx-credit-spread/`)

| Location | Files |
|---|---|
| `experiments/E023/phase2/` (5) | `E023Matched.java`, `level1.py`, `level1-result.json`, `level2.py`, `level2-result.json` |
| `experiments/E023/phase3/` (21) | `E023-final-research-review.md`, `g2.py`, `g2-result.json`, `gate.py`, `input-provenance-decision.md`, `mutate.py`, `mutation-results.json`, `mutation-results-r2.json`, `output-manifest.json`, `parity.py`, `parity-result.json`, `pre-backtest-gate.json`, `pre-backtest-hold.md`, `render.py`, `run.py`, `score.py`, `score-result.json`, `score-tables.md`, `storage.py`, `test_parity.py`, `test_score.py` |
| `experiments/E023/closing/` (9) | `audit.py`, `audit-result.json`, `E023-pre-closing-integrity-review.md`, `closing-file-manifest.json`, `final-adjudication-record.md`, `final-closing-record.md`, `closing-readiness-report.md`, `finalize.py`, `final-integrity-manifest.json` |
| strategy root (2) | `research-index.md`, `lessons-learned.md` (both modified) |

Not committed: the external outputs under `sharedData/ODTE-SPX/backtest-results/E023/`.

## 9. Final integrity manifest

[final-integrity-manifest.json](final-integrity-manifest.json): SHA-256 of the 36 other closing files and 63 external files,
the 12 candidate runs with their eligibility, and the 8 baseline records. It does not list itself.
`closing-file-manifest.json` is the earlier snapshot; the only file it lists that has changed since is
`research-index.md` (the status cell).

## 10. Storage verification ([finalize.py](finalize.py), hashes only)

| Check | Result |
|---|---|
| Candidate runs / baseline records | 12/12, 8/8 |
| Frozen design, configuration manifest, 12 candidate configurations | match |
| Scoring tools equal the pre-backtest freeze; Phase 1 entry-identity manifest | match |
| Implementation `4255d8b` clean clone and JAR `aeec37ff…`; repository code unmodified | match |
| Earlier external outputs | unchanged |
| LF, no BOM | yes |
| **Backup** | **NOT AVAILABLE** |

Accepted earlier: 1,080 metrics, 96 paired differences and 768 risk results recomputed equal. Non-Base exit checks
(exploratory): 572 equal, 187 not independently verifiable, 3 settlements.

## 11. Git status

HEAD `1de04c3`; local `main` is 4 commits ahead of `origin/main` (nothing pushed).

```
 M strategies/odte-spx-credit-spread/lessons-learned.md
 M strategies/odte-spx-credit-spread/research-index.md
?? strategies/odte-spx-credit-spread/experiments/E023/closing/
?? strategies/odte-spx-credit-spread/experiments/E023/phase2/
?? strategies/odte-spx-credit-spread/experiments/E023/phase3/
```

## 12. Known limitations

EPD-1; non-Base candidate evidence exploratory only, with 187 exits not independently verifiable; every version loses in
development; model prices, not fills; reused 146 days and overfitting risk; v25 UNVALIDATED; Q9 UNVERIFIED; PCV2 Level 1
PASS on the authorized subset only; D1 composite verification (two excluded files not re-verified); Historical Regression
non-semantic exception; BACKUP NOT AVAILABLE. All STOP and failure records are kept.

---

## 13. Correction and closing authorization (appended 2026-12-07)

Sections 1-12 above are unchanged (SHA-256 of this file before this section:
`c54c7fea6d1548f6b2997c31cae7bc66e1e278b1572cfa63abbf6a78ac98d476`, as listed in the original manifest).

### 13.1 Correction to section 10: who performed each check

The section 10 heading names `finalize.py`. That is wrong for one row.

| Section 10 row | Actually performed by |
|---|---|
| Candidate runs, baseline records | `finalize.py` |
| Frozen design, configuration manifest, 12 candidate configurations | `finalize.py` |
| Scoring tools, Phase 1 entry-identity manifest | `finalize.py` |
| Implementation `4255d8b` clean clone and JAR `aeec37ff…`; repository code unmodified | **Not `finalize.py`.** Separate commands during closing preparation: `git rev-parse HEAD` in the clone, `sha256sum` of the JAR (only the first 16 characters printed), `git status --porcelain` on `tradeevo-app` and `tradeevo-core`. Clone cleanliness and the full JAR hash were checked by `audit.py` (`integrity.implementationClone`, `integrity.jarSha256`) |
| Earlier external outputs | `finalize.py` |
| LF, no BOM | `finalize.py` |
| Backup | No check: a statement |

`finalize.py` only writes the implementation commit and JAR hash constants into the manifest (`implementationCommit`,
`jarSha256Recorded`); it does not verify them. No historical backtest was re-run for this correction.

### 13.2 Closing authorization

The user accepted this report and approved the closing and one local closing commit. **No push.** E023 is
**CLOSED — NOT ADOPTED**.

Governance rule confirmed by the user: when execution does not match the frozen design or the execution authorization,
STOP and put it to the user **in the conversation** for a ruling. A local record or a machine memory note does not replace
the formal research governance record.

### 13.3 Manifest update

The original [final-integrity-manifest.json](final-integrity-manifest.json) is kept unchanged
(SHA-256 `710885478d7be1de6a9acbdaaad391f2a3d647b30232836b9ce652b085f308ac`).
[final-integrity-manifest-r2.json](final-integrity-manifest-r2.json) replaces it for verification because three listed files
changed: this report (this section), `final-closing-record.md` (status line) and `research-index.md` (E023 status cell).
The closing commit is the 37 files of section 8 plus the updated manifest.
