# Dual Baseline Registry — odte-spx-credit-spread

**Status: APPROVED (user, 2026-12-07).** **Management record (2026-12-07).** This file registers which strategy version is the Official Baseline and which is
the Development Baseline. It does not belong to any experiment: it does not rewrite A034, the E022 design or any
E022 formal output, and it does not change any version's frozen configuration. Entries are append-only; a status cell
may change only by a new ledger entry in [adoption-ledger.md](adoption-ledger.md).

## 1. Current registration

| Role | Version | Status | Registered | Decision |
|---|---|---|---|---|
| **OFFICIAL BASELINE** | v3 | official, permanent | 2026-11-30 (A005) | unchanged |
| **DEVELOPMENT BASELINE** | **v25** (ADD ±500) | **UNVALIDATED** | 2026-12-07 | D-001 (user decision, ledger entry D-001) |
| Not adopted | v22 (ADD removed), v23 (±150), v24 (±300) | EXPERIMENTAL / NOT ADOPTED | A033, A034 | unchanged |

v25 is **not** a production trading strategy, is not automatically one, and is not validated. It carries this label
in every record that names it: "Development Baseline v25 (unvalidated)".

## 2. Identity of v25 (verified 2026-12-07, read-only, before registration)

v25 already exists as E022 arm E; nothing was reimplemented. The files below are the committed configurations, each
re-hashed and compared with the full SHA-256 bound in the E022 r3 `bindings.json`
(`9e4bb7e2a7838bede19f66ac78bbcb69696a6512a6fa8510c6cd3a062e3c48b3`).

| Pricing cell | File | SHA-256 | Bound value matches |
|---|---|---|---|
| a1.0-b1.0 (base) | `experiments/E022/v25-a1.0-b1.0.json` | `fa806d31ff4943b616325cf2c96029fc73146cc5856e4c205d4b5371b31f5b4a` | yes |
| a0.6-b0.6 | `experiments/E022/v25-a0.6-b0.6.json` | `326c75e3d225ffdfc8c56dfe5c81515c23410ab858c2718aca419b825ea52c45` | yes |
| a0.6-b1.0 | `experiments/E022/v25-a0.6-b1.0.json` | `42b3a26d862962d588a0ad83992aaab4ce00764e501ee1193074b566fa8c13f0` | yes |
| a1.0-b0.6 | `experiments/E022/v25-a1.0-b0.6.json` | `240d603087ac33cf46e90b51df79873f5b7e8078b17ccf86a3b870cfe273386e` | yes |

Reference v3 configurations (same bindings): base `odte-spx-credit-spread.json`
`7051c9138fa8a87f53f978f3d652955119a27beb86c06ea6c5792362a40e6913`; `a0.6-b0.6` `3acfa61f…`, `a0.6-b1.0` `18827cdb…`,
`a1.0-b0.6` `e3696ee9…` (full values in the bindings).

**Exact configuration difference, v3 → v25, in all four cells** (compared rule by rule and key by key):

| Rule | v3 | v25 |
|---|---|---|
| `call-add-weak` (action SCORE_CALL) | `add < 0` | `add < -500` |
| `put-add-strong` (action SCORE_PUT) | `add > 0` | `add > 500` |

- The only other differences are the metadata keys `version` (25) and `description`. Every other rule, every
  setting, the score threshold, the valid-ADD gate and the pricing parameters are identical to v3's.
- Neutral zone: `-500 <= ADD <= +500` scores no ADD point for either side (strict inequalities).
- E022 formal source of the arm: implementation `7ff4af7f371e056ecfc5056a0e07ffb4d90737f9`; arm E run records in
  `E022/phase2-r3/` listed with full SHA-256 in `phase2-r3-storage.json`
  (`6fb9d14a77bce59358bc5b0a54e2545ffd8100f208864114e0bb62efd3b05f59`); scoring `E022/phase3/score.json`
  (`44fc33f78cc22b35d7b4d35c9ac2ba84b8bd49a8778db93dbdc1d0f6981b242f`); closing A034 at commit `cea5d54`.

## 3. Mandatory disclosures (stated with every use of v25)

1. v25 was a **sensitivity arm** of E022, **not the pre-registered primary candidate** (arm C, ±150, was).
2. It was selected **after** the historical results were seen.
3. There is **parameter-selection bias** and **cumulative overfitting risk**: the 146 opened days have been used by E003–E022; for the ADD question
   alone, the thresholds ±150, ±300, ±500 and the removal of ADD (B) were all scored on them.
4. There is **no independent forward validation**. Rescoring the same days is not validation.
5. All strategy research shares one opened history, so results are **statistically dependent**.
6. The DA-1 protocol is **not yet fixed**; v25 is **not claimed** to satisfy it (see
   [adoption-ledger.md](adoption-ledger.md) D-001).
7. E022 remains **CLOSED — MIXED, INSUFFICIENT REACH**; E022's formal classification is unchanged.

## 4. What the label allows and forbids

- **Allowed:** being the starting version for new development experiments; being compared against v3 in every such
  experiment; being run in Development Paper Trading.
- **Scope:** v25 is the Development Baseline of the existing scored strategy only; other independent strategies
  keep their own development baselines and are not required to use v25.
- **Forbidden:** describing v25 as validated or formally adopted; using it as the Official Baseline; automatic
  promotion to production; changing its frozen configuration (a changed rule is a new version); counting it as the
  start of M023 forward validation.

## 5. Rollback
Grounds, records and the rule that a post-hoc protocol failure is not by itself a ground are in
[adoption-ledger.md](adoption-ledger.md) (D-001). No rollback is started.

## 6. Backup and storage

BACKUP NOT AVAILABLE remains a known risk: the large E022 and E008 data exist only on drive C: (sharedData).
This registry holds only small records and hashes.
