# IR014-A H2: the economic cost and opportunity value of C1 conflict waiting — study specification

**EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.** Written and committed before the study run. It builds no policy, selects no variant, tunes no threshold, and does not touch RUN-001 or the S4 verdicts.

## Question

When PCS and CCS are both admissible at the same clock, does waiting improve or degrade economic outcomes?

## Scope

- The registered 148-date calendar only; no date after 2026-11-24 is opened.
- The five C1 policies of RUN-001: V03 (reference), V06, V11, V17, V21. V01 (fixed 10:00) and V00 have no conflict wait and are out of scope.
- Reused unchanged: the sealed decision records (`IR011-S3-C-CENSUS-RUN-006`), the sealed PKC-C-S2-001 geometry, the pricing configuration, the Java mark adapter and the IRACS-ECONOMIC-0.2 simulation rules (credit and debit adjustments, fees, stop 2.00C, target 0.30C, deadline mark, first test at T+5, ADVERSE and FAVOURABLE treatment of unresolved trades, contractual bounds). Both execution scenarios (BASELINE, CONSERVATIVE) are used, zero-delay fills only.

## Selection (causal, outcome-free)

For policy p and date d, the **first conflict clock** is the earliest clock in the sealed decision trace at which both PCS and CCS are `admissible`. It is read from the decision record alone, before any market file is opened; a digest of the full selection is recorded in the manifest. Every such date is retained, including dates on which C1 finally makes no entry. A date on which the policy entered before any both-admissible clock is not a conflict date and is not in the study. Consistency checks stop the run: a conflict clock without a recorded conflict wait, or a C1 entry not later than the conflict clock.

## Arms (paired, same policy, same date)

| Arm | Content |
|---|---|
| `I_PCS` | PCS entered at the first conflict clock, from the sealed geometry row |
| `I_CCS` | CCS entered at the same clock |
| `C1` | what the policy did in RUN-001: its entry, or no trade |
| `NO_TRADE` | zero |

Each entered arm is priced and simulated with the frozen rules. Strikes, credit and spot come from the sealed geometry row at the entry clock; a row that is not `VALID`/`OK` makes the arm NOT_EXECUTABLE and keeps the date. Every counterfactual entry is repriced by the Java pricer and checked against the geometry's own sealed premiums, and the run stops on any difference. **Control:** the `C1` arm must reproduce RUN-001's zero-delay trade (status, reason, net bounds) for every policy, date and scenario, or the run stops (no retry).

## Separations

Let `M` be the mean of the two immediate sides' net results on a date (what an observer who picked a side at random at the conflict clock would get in expectation).

1. **Same-side timing** (dates where C1 entered side S at a later clock): `timing = C1 − I_S`.
2. **Direction selection**: `direction = (I_S − I_other) / 2`. Together, `timing + direction = C1 − M` exactly.
3. **Missed opportunity** (dates where C1 never enters): `missed = 0 − M`.
4. **Spread geometry and credit**: raw credit of the two sides at the conflict clock; credit and short strike change of the C1 side from the conflict clock to its entry; description only, with a rank correlation against the timing effect. Not attributed.
5. **Transaction costs and missing-mark exposure**: market P&L, scenario adjustments and fees reported separately (net = market + adjustments − fee) for C1 − same-side-immediate and for I_PCS − I_CCS; gap-exposed and gap-free resolved totals, and gaps before exit.

The decomposition uses dates on which all three arms are resolved or no-trade. Dates with an unresolved arm are counted separately and carry their contractual bounds in the all-dates totals.

## Reporting

- Per policy and scenario: distribution of each arm (dates, trades, no-trade, unresolved, total with bounds, mean per date with bounds, resolved-trade mean, net quantiles, win rate, stop/target/deadline counts, gross profit and loss, market, adjustments, fees, friction, gap-exposed split).
- Paired differences (C1 − I_PCS, C1 − I_CCS, C1 − NO_TRADE, I_PCS − NO_TRADE, I_CCS − NO_TRADE, I_PCS − I_CCS) on identical dates; bounds pair one arm adverse with the other favourable (low = A_low − B_high, high = A_high − B_low). Block bootstrap of the bound series (block 5, 10,000 draws, seed 20261214) and an exact two-sided sign test on dates where both are resolved; the sign test is descriptive, unadjusted and not used to select anything.
- Totals, means and the paired bounds are contractual bounds; quantiles, win rate and rates are scenario results on resolved trades only.
- The same date may be a conflict date for several policies; policies are therefore **not independent**. A pooled view counts each distinct (date, first conflict clock) once.
- **Ex-post best side** (the better of the two immediate sides, chosen after the outcome) is reported only inside a block labelled `NON_EXECUTABLE_HINDSIGHT_DIAGNOSTIC`, to size the gap between the sides. No rule can use it.

## Prohibitions honoured

No new policy; no direction chosen from future outcomes; no threshold or minimum-credit search; no rerun or change of RUN-001; no variant selected; no date after 2026-11-24; no IR013 or IR014-B; no H5 execution.

## Outputs and storage

New directory `C:\Workspaces\sharedData\IRACS\runs\IR014-A-H2-CONFLICT-WAIT-RUN-001` (created first by the run, create-only files): `results.json`, `observations.jsonl` (per policy, date and scenario; **stays external**), `manifest.json` (input, commit, pricer and output hashes; selection digest). A failed run leaves `FAILED.json`, is not retried, and needs the owner's decision. Aggregates and the report are published; per-date and per-trade rows are not.

## Limitations stated in advance

- One period of 148 dates (71 of them conflict dates for at least one policy), a single regime, no confirmation sample. Dates after 2026-11-24 stay reserved.
- Model-priced: option values come from the pricing model with bar-close SPX and a single VIX value, not quotes; the scenarios are assumptions.
- Counterfactual immediate fills at the first conflict clock use the same fill rule as RUN-001; no intrabar path.
- Observations are clustered by date and shared across policies; the bootstrap and sign test do not remove that dependence.
- The geometry credit at the conflict clock is the sealed one; any minimum-credit floor was applied by the policies, not here, so immediate arms may include entries a policy would have rejected. They are counterfactual arms, not a policy.
