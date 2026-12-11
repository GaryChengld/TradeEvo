# IRACS-SEQDECISION-0.1 exploratory and prospective confirmation plans (REGISTERED revision 1)

## 1. Tracks

| Track | Data | Claims allowed | Label |
|---|---|---|---|
| Exploratory development | The existing 148 registered dates (outcomes already seen in IR010 and C-S4) | Hypothesis generation, variant ranking, descriptive and EXPLORATORY verdicts; feeds IR012-IR014 | EXPLORATORY - NOT CONFIRMED |
| Prospective confirmation | Future sessions after policy freeze, untouched by any IR011 design choice | PASS/FAIL/INCONCLUSIVE on the five primary comparisons only | CONFIRMATORY |

Confirmation never blocks exploratory development; IR012-IR014 may proceed on exploratory evidence with the label EXPLORATORY - NOT CONFIRMED (D-S18) carried in every deliverable title block. Exploratory closure does not imply confirmatory success or production readiness. Package C limitations remain: uncertified combined inference, DELAY5 and configuration robustness NOT_ASSESSABLE, exploratory PCS/CCS differences.

## 2. Exploratory plan (S3-S4)

1. S3 outcome-free census under a structural plus census receipt: policy support from causal input availability, gate admissibility rates, same-clock conflict frequency (C1 waits), evolution descriptor availability, exact-rational `Q(p,h)` availability (SD-STA-1, SD-STA-7), preflight.
2. After S3, a change to PRM-COV or to a primary-variant designation, if wanted, is a **formal protocol amendment** (PRM-AMEND): exact old and new values recorded, new `protocol_core_hash`, regenerated stream identities, separate owner approval before any scoring. It is not claimed to leave inferential decision rules unchanged.
3. S4: score all 26 registered variants once on the 148 dates under the scoring receipt; report every variant including failures; primary family reported with EXPLORATORY labels; secondary and side/period analyses descriptive.
4. No parameter is learned. If the owner wishes to try a new variant after S4, it is a new registered variant with an amendment and counts as exploratory only.

## 3. Prospective confirmation plan (S5)

**Policy freeze.** The owner records a freeze document naming, for each primary comparison, one registered variant for A and one for B (default: the designated variants), the commit of the implementation, `protocol_core_hash`, the estimator profile (B/1.00), RLV-0.1, geometry and pricer identities, the freeze timestamp `F`, and a fixed UTC outcome-availability deadline after the final calendar session. The deadline is registered before the confirmation window opens. Nothing may change after `F`: no retuning, no estimator profile change, no new variants for the confirmation family.

**Sample definition.** The confirmation calendar is the first `N_conf = 120` regular trading sessions with date strictly after the calendar date of `F`, in ascending order, collected by the owner outside the engine in the same raw-data format. Rules fixed now:

- A session with a closed marker is not a session (excluded, not replaced). A trading session with missing data stays in the calendar as DATA_MISSING_OR_CLOSED and counts as NO_TRADE for risk-based policies.
- No session is selected, skipped or replaced on any ground other than the closed marker.
- Estimator history continues to expand by the registered prior-session release rule; predictions for confirmation sessions are produced under the frozen configuration only.

**Stopping and analysis rules.**

- Fixed-sample, single analysis. Analyze the fixed 120-session calendar once, after the pre-registered UTC outcome-availability deadline. At that deadline, retain every session and classify any entered candidate whose outcome label is still unavailable as UNKNOWN under SD-EST-4; do not wait for complete labels or extend the deadline. This is the sole analysis time and is not outcome-dependent.
- No interim outcome access and no interim analysis. Interim structural inspections (identities, counts, data quality) are allowed only under a structural receipt and may not expose any outcome-dependent value.
- No early stopping for success or futility. The only early stop is a data failure (for example more than PRM-MISS = 20% of sessions with unresolved missing data), which makes the confirmation INCONCLUSIVE with reason `DATA_QUALITY`.
- No extension in the same registration. If floors fail at 120 sessions the verdict is INCONCLUSIVE `INSUFFICIENT_SUPPORT`; a further confirmation needs a new registration, a new freeze and fresh sessions.
- If fewer than 120 sessions exist, no analysis is run and the status is `CONFIRMATION_PENDING`.

**Statistics.** Same five primary comparisons, population = the registered 120-session calendar (full) with the mandatory common-support secondary analysis, block 5 with block-10 sensitivity, 10,000 draws (all preserved), PASS tail 1/100, FAIL tail 1/200, same margins and floors. Stream identities use tier CONFIRMATORY and the confirmation calendar hash. Predictor guards (PRM-GUARD) use the sealed validation record; the confirmation-window P90 coverage is reported as a diagnostic only.

**Reporting.** The confirmation report states the freeze document, hashes, floors, verdicts and unknown-bound sensitivity, and that a PASS applies only to the frozen policies on those sessions.

## 4. If no confirmation sample accrues

The status stays `CONFIRMATION_PENDING`. Exploratory results remain EXPLORATORY - NOT CONFIRMED; no confirmation, robustness or production-readiness claim is made.

## 5. Sample size note

`N_conf = 120` is a feasibility choice (24 blocks of 5, roughly 5.7 months of sessions). A power calculation would need outcome-derived variances and was not done. It may be revised only before the freeze and only by amendment.
