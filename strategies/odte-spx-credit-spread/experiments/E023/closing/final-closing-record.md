# E023 — Final Closing Record (prepared; NOT CLOSED)

**Status update 2026-12-07: CLOSED — NOT ADOPTED** (closing approved; local commit only, no push). The text below was written before that approval and is kept as written. [Authorization and correction](closing-readiness-report.md#13-correction-and-closing-authorization-appended-2026-12-07).

Credit-based Strike Selection & Common Trading Foundation. Prepared 2026-12-07. **E023 is not marked CLOSED until the
closing is approved.** No commit, no push.

## 1. Outcome

- Adjudication: [final-adjudication-record.md](final-adjudication-record.md) (Option B, post-outcome).
- G1: **PARTIAL ACCEPTANCE** — Base evidence retained, non-Base evidence non-compliant (**EPD-1**).
- E4: **NOT ASSESSABLE — INSUFFICIENT COMPLIANT SCENARIOS.**
- v26: practical PASS, **RISK CONCERN, NO HISTORICAL ECONOMIC ADVANTAGE**, not adopted. v27, v28: the same, not adopted.

## 2. Baselines

| Version | Status |
|---|---|
| v3 | OFFICIAL BASELINE |
| v25 | DEVELOPMENT BASELINE — UNVALIDATED |
| v26, v27, v28 | RESEARCHED — NOT ADOPTED |

No strategy configuration was changed; no adoption or rollback.

## 3. Common Trading Specification (not an adopted strategy)

E023 did not show that the existing score-based strategy obtains a historical economic advantage **and** acceptable risk
under credit-first conditions. It does not reject these practical research constraints, which may be used to design future,
independent strategies:

| Constraint | Value |
|---|---|
| Target credit | 1.10 |
| Credit band | [1.00, 1.20] |
| Spread width | 10 |
| Entry window | 10:00–12:00 |
| Maximum entries | 1 per day |
| Take profit | 70% |
| Stop loss | 100% |
| Latest planned exit | 15:45 |

A **Common Trading Specification** is not an **Adopted Strategy**. Not adopting v28 does not abandon the credit-first
direction. The specification is not unified across Tracks (Q9 UNVERIFIED).

## 4. Findings (Base)

- v25 → v26: average win 42 → 84 USD, average loss 89 → 148, stop rate 27.6% → 34.0%, maximum drawdown 672 → 978, paired
  difference −146 USD with an interval crossing zero.
- Dollar risk rose while loss ÷ credit fell (1.52 → 1.33). The frozen dollar verdict is unchanged.
- v27 vs v26: economic increment near zero (+18), drawdown and overshoot lower, reference reach insufficient.
- v28 vs v27: −124 USD; nine lifecycle changes. Trigger basis and take-profit fraction changed together and cannot be
  attributed separately.
- Every version loses in development; every positive combined result depends on the reference period.
- Detail: [Pre-closing Integrity Review](E023-pre-closing-integrity-review.md) sections 4–6. The entry-class and
  43-day attribution tables are POST-HOC EXPLORATORY ANALYSIS and establish no causes.

## 5. Research lessons

Added to [lessons-learned.md](../../../lessons-learned.md) (seven entries, marked E023): contract selection interaction;
practical suitability vs economics; absolute vs normalized risk; execution protocol compliance; entry identity vs execution
mechanism; evidence eligibility; common specification vs strategy.

**SREP:** EPD-1 shows the STOP rule must be applied strictly. Pause at once when execution would not match the
authorization, a frozen requirement cannot be met, a new integrity exception is needed, the executed scope changes, or a
result difference cannot be explained — even if no effect on results is expected. Lessons only: the formal protocol is
**not** changed without a separate approval.

## 6. Future research (registered only)

- M025 Gamma Wall: BACKLOG. M022: DRAFT — DEFERRED. M024: BACKLOG.
- Route A: continue improving v25. Route B: a new market-pattern and risk-driven entry strategy under the credit-first
  constraints.
- No new research started; priorities unchanged; no wall weight change, delta ceiling, credit target search or Paper Trading.

## 7. Known limitations and retained records

- Model prices, not fills; commission 0 and 0.05 slippage are assumptions; simulator limitations.
- Reused 146 days; cumulative overfitting risk; shared-data dependence; v25 UNVALIDATED; observational diagnostics.
- **EPD-1.** Non-Base candidate evidence is exploratory only. In it, a0.6-b1.0 loses heavily.
- Non-Base exit verification (exploratory): 572 recomputed equal, **187 not independently verifiable**, 3 settlements. Not a
  full step-by-step lifecycle verification.
- **Q9 — UNVERIFIED.** **PCV2 Level 1 — PASS, AUTHORIZED SUBSET** (146 of 148; not a full reproduction).
- D1 / D2 adjudications ([record](../phase3/input-provenance-decision.md)); the two excluded files were not re-verified.
- Historical Regression non-semantic exception (original 8/8 FAIL kept; post-result adjudication).
- All STOP and failure records are kept: [Phase 1 regression stop](../phase1/regression-stop-report.md),
  [pre-backtest hold](../phase3/pre-backtest-hold.md), and the failure records in the
  [Phase 1 review](../phase1/phase1-review.md) section 12.
- A021 / A022 unchanged. Paper Trading DEFERRED. **BACKUP NOT AVAILABLE.**
