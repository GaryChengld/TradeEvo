# IR011-S0 validation design (PROPOSED)

Nothing here is frozen. Items marked OPEN require an owner decision (see [owner-decisions.md](owner-decisions.md)). Numerical margins, draw counts, block lengths, support floors and error rates are deliberately left unspecified, with candidate options given only where Package C or IR009 already used a value.

## 1. Evaluation unit and estimand families

**Unit: the session date.** A sequential policy emits one decision record per date: `(date, action in {NO_TRADE, ENTER_PCS, ENTER_CCS}, entry clock, state-taxonomy flags)`. Clocks within a date are serially dependent and are never independent inference units. Sides within a date share the same market path and are not independent either.

Estimand families (exact definitions are fixed in S1; proposed forms only):

| Family | Quantity per date | Comment |
|---|---|---|
| R - Risk quality of entered trades | Indicator that the entered candidate fails the registered NSLR joint pass test, and/or normalized realized excursion relative to the candidate's ISD (ADR realization). | Defined only on traded dates; reported with coverage. |
| C - Coverage | Indicator the policy enters on the date; entry clock. | Opportunity measure; credit economics are IR012. |
| U - Unconditional risk yield | Indicator of (enter and pass) and of (enter and fail), per eligible date. | Avoids comparing policies on different traded subsets. |
| T - Timing | Entry clock relative to a comparator policy on the same date. | Opportunity cost of waiting (Q6). |

Selection issue: two policies trade different dates, so the conditional failure rate alone is biased toward policies that trade less. The primary estimand therefore pairs R and C (or uses family U), so that a policy cannot look better by abstaining. Choice of primary estimand is OPEN (D-S2); at least one estimand must penalize abstention.

## 2. Primary and secondary comparisons

Proposed structure (members OPEN, D-S3):

- **Primary comparisons** (a small, registered number): the two or three policy contrasts that answer the central question, for example the best registered R0-based sequential policy versus P1 fixed-clock entry, and versus the same policy structure with REF-ALL.
- **Secondary comparisons**: side-specific versions (PCS-only, CCS-only), month/period splits, the persistence and wait-for-improvement families against P2, the direction rules against each other.
- **Q7 comparison (NSLR increment)**: policy with ADR+NSLR versus policy with ADR only. All other components (predictor, geometry, direction rule, unsupported-state action, window, parameter provenance class) are identical, and the registered grid for the NSLR component is separate from the grid for ADR. The comparison is reported as a difference in family U (and in family C, to show coverage cost).
- **Reference comparisons**: R0 versus REF and versus REF-ALL within an identical policy structure (P6).

Primary versus secondary status is fixed in S1 and cannot be changed after any outcome is accessed.

## 3. Nested comparison rule (Q7)

ADR and NSLR derive from the same R0 forecast. The increment of NSLR is meaningful only if the ADR-only policy is tuned by the same procedure and the same grid size as the ADR+NSLR policy. Registering a richer grid for the NSLR arm is a pre-registration violation. Known limitation: PCS NSLR event support (13 false-event dates against a floor of 15) and PCS R0 NSLR discrimination (AUC point estimate 0.375, INCONCLUSIVE) mean the Q7 comparison may be underpowered or inconclusive for PCS; this is expected and must be reported rather than resolved by relaxing criteria.

## 4. Cross-side dependence and resampling

Package C finding: the executed shared union-date bootstrap was not authorized by the frozen independent side-specific rule (Amendment 002) and is NONCONFORMANT. The preferred prospective direction (owner-approved in principle, not registered) is cross-side paired date-block resampling. The IR011 proposal makes this explicit and prospectively registered:

- Because IR011 estimands are date-level and a policy may choose either side, the resampling unit is the **date block over the registered calendar**, not a side-specific series. A single resampled date sequence is applied jointly to all policies, both sides and all comparators within a draw. This preserves within-date cross-side and cross-policy pairing.
- Moving-block resampling over the **registered ordered calendar** (all registered dates, including unsupported ones, which enter with their registered states), not over a union of supported dates. Whether dates with no support or no outcome are retained in the block structure or removed is OPEN (D-S6), and the choice must be named in the protocol; the Package C failure arose from an unnamed choice.
- Side-specific secondary analyses use the same stream restricted to the side's population, so they are paired with the combined analysis. Side estimates are never bootstrapped on independent streams unless the protocol names that as a separate analysis.
- Relationship to an equal-side estimand: if a combined estimate is the equal-weight mean of side estimates, the protocol states whether the draw recomputes each side estimate from the same resampled dates (proposed) and how a draw with a side below its support floor is handled (local INCONCLUSIVE for that endpoint, consistent with Package C Amendment 002).
- Block length, number of draws and sensitivity block length are OPEN (D-S6). Package C used block 5 (primary), block 10 (sensitivity) and 10,000 draws; they are candidates, not defaults.

## 5. Populations, support and missing data

Populations (each reported; the primary one is OPEN, D-S5):

1. **Full-calendar population**: all 148 registered dates. Dates with no supported prediction count as NO_TRADE by the unsupported-state rule. This is the conservative, coverage-honest population and the one that prevents abstention from being hidden.
2. **Supported population**: dates on which at least one clock has a supported admissibility evaluation for the model, as in the G4/G5-style support groups of Package C (76 PRIMARY dates in the sealed report). Support must be determined by outcome-free flags only.
3. **Common population**: dates supported for every compared model, so comparisons are paired. Required for every between-model contrast.

Side-specific and common populations are both registered. A side's eligibility is never inferred from outcomes.

Date support requirements (OPEN numeric floors, D-S8): minimum traded dates per policy and per side, minimum dates with each outcome class (failure and pass) for each primary endpoint, minimum dates per reporting period. A comparison below its floor is `INCONCLUSIVE` with reason `INSUFFICIENT_SUPPORT`; floors cannot be lowered after outcomes are seen. The Package C analog was a false-event floor of 15 dates, which PCS did not meet (13).

Missing-data handling:

- Unsupported, missing, closed and unpriceable states follow the taxonomy in [specification section 5](specification.md#5-unsupported-and-missing-states-q8). Classification is outcome-free.
- Missing outcomes (for example unresolved or truncated paths) keep their registered label (UNKNOWN or UNRESOLVED with bounds). They are never imputed. Treatment in a policy's endpoint (exclude with disclosure, or bound) is registered in S1 and reported with counts.
- No outcome-dependent exclusion of dates.

## 6. Bootstrap stream identities

Every resampling stream has an identity that is registered before scoring and recorded in the receipt:

`stream_id = hash(protocol_id, protocol_hash, comparison_id, population_id, calendar_hash, block_length, n_draws, seed_derivation_rule, resampling_method_id)`

- One identity per (comparison, population, block length). The seed derives deterministically from the identity.
- The resampling method has its own versioned identifier and a normative description in the protocol (what is drawn, from which index set, how blocks wrap or truncate, how pairing across policies and sides is maintained, how degenerate draws are handled).
- The evaluator must report the identity it executed. A receipt bind (below) rejects any mismatch.
- Identities for exploratory analyses are separate from confirmatory ones; reuse of a confirmatory identity for exploration is prohibited.

## 7. Multiplicity and variant registry

- Before outcome access, register the **complete list of policy variants** (family, predictor, risk basis, direction rule, parameter grid points, unsupported-state action). The count of variants is capped (OPEN, D-S3) and recorded in the protocol hash.
- Variant search, if any, is performed inside a registered, prior-session-only walk-forward and counted as part of the family size for the selected policy's inference. Selecting the best variant on the confirmatory dates is prohibited.
- Control for the primary family: a registered Bonferroni, fixed-sequence or gatekeeping structure, with the family size and tails stated numerically in the protocol. Package C used one-sided Bonferroni with tails 1/80 and 79/80 for four comparisons; IR011 values are not inherited. OPEN (D-S7).
- Secondary and exploratory comparisons have no confirmatory claim. Their intervals are reported as descriptive and labelled.

## 8. Acceptance and rejection criteria (structure only)

For each primary comparison the protocol registers, before outcomes:

- the direction and margin (OPEN, D-S8) of the required improvement in family U, or in family R together with a non-inferiority bound on coverage so that abstention cannot satisfy the criterion;
- a minimum coverage requirement (the policy must trade on a registered minimum share of supported dates);
- support floors and probability-guard requirements (for example the official P90 coverage guards from IR010/D02, applied to the model's prediction input, not to the policy);
- one of the verdicts PASS, FAIL, INCONCLUSIVE with named reasons (`INSUFFICIENT_SUPPORT`, `GUARD`, `PRECISION`, `DEGENERATE`), following the IR009/Package C verdict vocabulary.

Rejection (FAIL) must be defined, not only PASS: a policy whose interval excludes the margin in the adverse direction is FAIL. INCONCLUSIVE is never converted to PASS by additional exploration. A PASS on the confirmatory tier permits only a statement about that frozen policy on those dates, not about model selection, DELAY5 or configuration robustness (both NOT_ASSESSABLE from Package C).

## 9. Exploratory versus confirmatory evidence

Three tiers with distinct allowed claims (see [evidence register](evidence-register.md#c-evidence-tiers)): DESCRIPTIVE (outcome-free census), EXPLORATORY (already-exposed dates, any tuning), CONFIRMATORY (frozen policy on dates not used for any IR011 design choice). Package C and IR010 outcomes have already been seen for the registered calendar, so the existing calendar cannot by itself provide confirmatory evidence for policies whose design was informed by those results. Whether and how confirmatory dates exist is the first owner decision (D-S1).

The observed PCS/CCS differences in sealed results (for example CCS R0 AUC 0.582 supported versus PCS R0 AUC 0.375, and the difference in false-event support) are exploratory evidence. They may motivate separate side-specific parameters or separate side-specific questions, but they do not establish a side-specific trading rule or justify a side preference in the direction rule.

## 10. Prevention of protocol deviation

The Package C deviation (shared union-date stream executed where independent side-specific streams were frozen) is addressed by these controls, to be adopted in S1 (D-S15):

1. **Normative statistical text with exact method identifier.** The protocol describes the resampling procedure at the level of what is drawn, from which index set and how pairing works, not only as a name.
2. **Protocol-to-code traceability matrix.** Each protocol clause maps to a code location and a test. Absence of a mapped test blocks authorization.
3. **Independent reference resampler.** A second implementation, written from the protocol text by a separate process on synthetic data, must reproduce the registered stream indices bit-for-bit before any historical run.
4. **Receipt binds the method.** The owner receipt includes the protocol hash, method identifier, stream identities and the traceability-matrix hash. The evaluator refuses to run on any mismatch.
5. **Pre-execution conformance review.** A written, read-only comparison of the implemented method to the protocol, accepted by the owner before the receipt is issued.
6. **Amendment discipline.** An amendment that changes scope must state, clause by clause, whether inference is unchanged; silence is not approval. An amendment that touches inference requires its own identifier and owner decision.
7. **Stop on discovery.** A discovered mismatch between protocol and implementation before scoring stops the run; after scoring it is recorded as a deviation and the verdict is labelled uncertified. No retroactive approval.
8. **Frozen-before-outcome check.** The evaluator records a hash of the protocol and variant registry and verifies that their commit predates the outcome artifacts it reads.
