# Development Adoption Ledger — odte-spx-credit-spread

**Status: APPROVED (user, 2026-12-07; finalized in the second framework round).** Append-only: one entry per change of
the Development Baseline, upgrade or rollback. An approved entry is never edited; a later entry supersedes its status.
No old strategy version is deleted and no historical record is overwritten. Development Adoption is **not** Formal
Strategy Adoption.

Fields of every entry: **Adoption ID, Parent Version, New Version, Exact Configuration Diff, Research Evidence, Data
Exposure, Candidate Selection History, Known Limitations, Selection Rationale, Approval Date, Rollback Conditions.**
Each entry reports the comparison against the **current Development Baseline** (incremental improvement) and against
the **Original Official Baseline v3** (cumulative improvement), separately.

Rollback entries record: **Rollback Reason, Evidence, Previous Baseline, Restored Baseline, Approval, Effective Date.**

---

## D-001 — v25 registered as Development Baseline (UNVALIDATED)

- **Adoption ID:** D-001. **Approval Date:** 2026-12-07 (user decision, Framework revision 1, Q1; confirmed
  2026-12-07 in the finalization round).
- **Type:** **PRE-PROTOCOL DEVELOPMENT ADOPTION DECISION.** A management decision on known historical results. It is
  **not** a DA-1 result: the DA-1 criteria were not frozen when v25 was selected and v25 is **not claimed** to have
  passed them. It is **not** Formal Strategy Adoption and does not change E022's classification (CLOSED — MIXED,
  INSUFFICIENT REACH).
- **Parent Version:** v3 (Official Baseline; before D-001 also the only development baseline). **New Version:** v25.
- **Exact Configuration Diff:** see [dual-baseline-registry.md](dual-baseline-registry.md) §2 (`call-add-weak`
  `add < 0` → `add < -500`; `put-add-strong` `add > 0` → `add > 500`; nothing else; identities verified against the
  E022 r3 bindings for all four pricing cells).
- **Research Evidence (E022 / A034; base cell a1.0-b1.0; arm E is descriptive, not a formal classification):**

  | | v3 | v25 (E) | v3 → v25 |
  |---|---|---|---|
  | Trades | 111 | 105 | 105/111 = 94.6 % retained |
  | Net P&L (USD) | 286.18 | 635.30 | +349.13 (unrounded) |
  | Development difference | | | +251.22 |
  | Reference difference | | | +97.91 (7 changed days) |
  | Max drawdown | 1058.46 | 672.15 | lower |
  | Gross stop overshoot | 843.04 | 708.11 | lower |
  | Pricing cells | | | 4 of 4 improve: +349.13, +235.93, +128.22, +188.13 |

- **Incremental versus Cumulative:** the parent is v3, so both are the same numbers in this first entry; later entries
  report both separately.
- **Data Exposure:** all 146 opened valid days (2026-04-06..2026-11-24; 95 development, 51 reference) are
  Development Exposure ([data-exposure-registry.md](data-exposure-registry.md)). No post-seal data was used. All E022
  economic results were seen before this decision.
- **Candidate Selection History:** the ADD question was scored on the same 146 days with these arms: remove ADD
  (E008 arm B, v22), ±150 (v23, the **pre-registered primary**, MIXED), ±300 (v24, sensitivity), ±500 (v25,
  sensitivity). v25 was selected after the results were seen, and after the primary candidate failed R3 and R8a.
- **Known Limitations / Disclosures:**
  1. v25 is a **sensitivity candidate of E022**, **not the pre-registered primary candidate**.
  2. The selection was made **after viewing the historical results**.
  3. There is **parameter-selection bias** (one threshold chosen among several scored on the same days).
  4. There is **cumulative overfitting risk** (the 146 days were used by E003–E022).
  5. **No independent forward validation** has been done.
  6. All strategy research shares one history: **statistical dependence**.
  7. Arm E has no formal label; its reference result rests on 7 changed days; E022's INSUFFICIENT REACH applies to
     the primary arm.
  8. The 2026-06-30 contamination day is in the sample; arm E's figures were not decomposed for the decision.
  9. The option prices are simulator model prices.
- **Selection Rationale:** ±500 was the only E022 arm whose descriptive checks were all met, including a positive
  reference result, four of four pricing cells and trade retention above 90 %. The user chose it as the working
  starting point for further development while it stays unvalidated.
- **Rollback Conditions (revised 2026-12-07 before any use; supersedes the earlier draft):**
  - **Grounds for a formal rollback:** a substantive implementation defect; a substantive data-integrity defect (for
    example a correction of historical data that changes the ADD inputs or the arm E result materially); new, clear
    risk evidence; new independent validation evidence; or a manual research-review decision.
  - **Not a ground by itself:** failing a protocol written after D-001. The new DA-1 standards may later be applied to
    v25 as a **descriptive audit** (never described as a pre-registered DA-1 validation), and a failure there does
    not by itself roll v25 back.
  - A rollback is a new ledger entry with Rollback Reason, Evidence, Previous Baseline, Restored Baseline, Approval,
    Effective Date. The history of D-001 is not modified. This round does not rescore v25 and starts no rollback.
- **Comparison rule from now on:** every development experiment is reported against the current Development Baseline
  (v25) **and** against v3, in the same tables, with incremental and cumulative improvement separated.
- **E022 records:** unchanged; A034, the E022 design and all formal outputs are not edited by this entry.
