# IR011-S0 validation design (PROPOSED, revision 1)

Nothing here is frozen. Numerical margins, event floors, coverage constraints and variant caps are left for S1 proposals and owner approval. Values from Package C or the owner's review (block lengths 5 and 10, 10,000 draws) are proposed values requiring final registration. See [review response](review-response.md).

## 1. Exact date-level definitions

**Unit: the session date.** A policy emits one record per date: `(date, action in {NO_TRADE, ENTER_PCS, ENTER_CCS}, entry clock, side, state flags)`. Clocks and sides within a date are never independent inference units.

For an entered candidate (date d, clock t_d, side s_d) the outcome label is one of:

- `SAFE`: the candidate passes the registered joint NSLR pass test (IR004/IR006 label) over its horizons;
- `UNSAFE`: the candidate fails that test;
- `UNKNOWN`: the label is unresolved or truncated (registered UNKNOWN or UNRESOLVED-with-bounds states carried from the label contract). Never imputed.

`UNSAFE` is a risk-limit failure, not a monetary loss.

Per-date indicators over a population of N dates:

| Symbol | Definition |
|---|---|
| E_d | 1 if action is not NO_TRADE |
| S_d | E_d x 1[label = SAFE] |
| U_d | E_d x 1[label = UNSAFE] |
| K_d | E_d x 1[label = UNKNOWN] |

Quantities:

| Name | Definition | Bounds with unknowns |
|---|---|---|
| **TradeCoverage** | (1/N) sum E_d | exact (outcome-independent) |
| **SafeEntryYield** | (1/N) sum S_d | lower sum S_d / N; upper sum (S_d + K_d) / N |
| **UnsafeEntryYield** | (1/N) sum U_d | lower sum U_d / N; upper sum (U_d + K_d) / N |
| **Conditional risk-breach rate** | sum U_d / sum E_d, defined when sum E_d > 0 | lower sum U_d / sum E_d; upper sum (U_d + K_d) / sum E_d |

Identity: TradeCoverage = SafeEntryYield + UnsafeEntryYield + UnknownEntryYield, where UnknownEntryYield = (1/N) sum K_d. The conditional rate is selection-conditional: a policy can lower it by trading less, so it is diagnostic and secondary and is never used alone. When sum E_d = 0 the conditional rate is undefined and the endpoint is INCONCLUSIVE with reason `DEGENERATE`.

Unknown outcomes are carried as bounds. A verdict on a comparison is `bound-robust` only if it holds when the unknowns of the policy are treated adversely and those of the comparator favourably; otherwise it is INCONCLUSIVE with reason `UNKNOWN_OUTCOME_SENSITIVITY`.

There is no composite utility and no weighted combination of these quantities.

## 2. Primary candidate and comparisons

**Primary candidate objective: SafeEntryYield with an explicit unsafe-entry constraint.** A policy passes a primary comparison against its comparator only if both hold on the same resampled draws at the same registered level:

1. SafeEntryYield difference (policy minus comparator) exceeds a registered margin (OPEN);
2. UnsafeEntryYield is not worse than the comparator by more than a registered non-inferiority bound, or stays under a registered absolute cap (OPEN).

Both conditions are required (intersection test), so abstention earns no credit (it scores zero SafeEntryYield) and maximizing entries without controlling unsafe entries cannot pass. Coverage is always reported; a registered minimum TradeCoverage may be added (OPEN).

Comparison structure (members OPEN):

- **Primary family (small, Bonferroni controlled):** the few contrasts that answer the central question, for example the registered core sequential policy against P1 fixed-clock entry, and against the same policy structure with REF-ALL.
- **Secondary:** side-specific versions, period splits, P3/P4 against P2, conflict-resolution options, R0 against REF and REF-ALL as plug-ins.
- **Exploratory:** everything else; no confirmatory claim.

Primary versus secondary status is fixed in S1 and cannot change after outcome access.

## 3. Nested comparison and comparison budgets (Q7)

ADR-only and ADR+NSLR policies are compared with all other components identical (predictor, geometry, direction rule, conflict option, unsupported-state action, window, tuning procedure and tuning data). Each arm is given a **registered comparison budget**: the number of variants and the tuning procedure it is allowed, stated in S1 and counted in the multiplicity family. Budgets need to be fair, not identical in size: each arm's natural parameterization determines its grid, and artificial variants are not added merely to equalize counts. The report states each arm's variant count, tuning procedure and selection data. Selecting an arm's variant on confirmation sessions is prohibited.

Known limitation: PCS NSLR false-event support (13 dates against a floor of 15) and PCS R0 NSLR discrimination (AUC point estimate 0.375, INCONCLUSIVE) mean the Q7 comparison may be underpowered or inconclusive for PCS. That is to be reported, not relieved by relaxing criteria.

## 4. Cross-side dependence and resampling

Package C finding: the executed shared union-date bootstrap was not authorized by the frozen independent side-specific rule (Amendment 002) and is NONCONFORMANT; the combined inference is uncertified. IR011 prospectively registers:

- **Joint date-level moving-block resampling over the registered ordered calendar** (preferred). One resampled date sequence per draw is applied jointly to every policy, both sides and every comparator, preserving cross-policy and cross-side dependence. Unsupported dates are retained in their calendar positions with their registered states, so abstention-versus-support structure is resampled consistently with the full-calendar population. Whether any other treatment is used for a secondary population is named in the protocol.
- Block length 5 (primary) and 10 (sensitivity), and 10,000 draws, are **proposed values requiring final registration**.
- Side-specific secondary analyses use the same stream restricted to the side's population, so they are paired with the primary analysis. Independent side streams are used only if the protocol names them as a distinct analysis.
- If a combined estimate is an equal-side mean, the draw recomputes each side estimate from the same resampled dates; a side below its support floor makes that endpoint locally INCONCLUSIVE, as in Package C Amendment 002.
- The calendar for the confirmation track is registered after policy freeze and contains only sessions that arrive afterwards.

## 5. Populations, support and missing data

1. **Full registered calendar (proposed primary strategy-level population).** Every registered date, with unsupported dates counted as NO_TRADE through the taxonomy. Coverage-honest.
2. **Supported population.** Dates where the policy had causal input availability for at least one admissibility evaluation. Reported separately.
3. **Common population.** Dates supported for every compared predictor, so that between-predictor contrasts are paired. Reported separately.

Support must be established from **causal input availability** (S3), not from outcomes. Package C's PRIMARY G4/G5 population (76 dates) is **outcome-conditioned** (it depends on complete outcomes and event conditions of the validation protocol), and it is not a measure of policy availability. It is cited only as a Package C result and is not used to define IR011 populations.

Date support requirements (OPEN, S1 proposal and owner approval): minimum entered dates per policy and per side, minimum SAFE and UNSAFE entered dates for primary endpoints, minimum dates per reporting period. A comparison below its floor is INCONCLUSIVE with reason `INSUFFICIENT_SUPPORT`. Floors cannot be lowered after outcomes are seen.

Missing-data handling: taxonomy states follow [specification section 5](specification.md#5-unsupported-and-missing-states-q8); missing outcomes keep their UNKNOWN label and bounds (section 1) and are never imputed; no outcome-dependent exclusion of dates.

## 6. Bootstrap stream identities

`stream_id = hash(protocol_id, protocol_hash, comparison_id, population_id, calendar_hash, block_length, n_draws, seed_derivation_rule, resampling_method_id)`

- One identity per comparison, population and block length. The seed derives deterministically from it.
- The resampling method has a versioned identifier and a normative description (what is drawn, from which index set, wrap or truncation rule, how pairing across policies and sides is maintained, degenerate-draw handling).
- The evaluator reports the identity it executed. A mismatch with the receipt stops the run.
- Exploratory and confirmatory identities are separate; confirmatory identities are never reused for exploration.

## 7. Multiplicity and variant registry

- The complete list of policy variants (family, predictor, risk basis, conflict option, grid points, unsupported-state action, evolution descriptor set) is registered before outcome access, with a numeric cap proposed in S1 and approved by the owner. Its hash is in the protocol hash.
- Variant search, if any, uses a registered prior-session-only walk-forward and counts toward the family size of the selected policy's inference. Selecting a variant on confirmation sessions is prohibited.
- **Primary family: small, Bonferroni-controlled.** Family size and tails are stated numerically in S1; Package C's 1/80 and 79/80 are not inherited.
- Secondary and exploratory results are descriptive.

## 8. Acceptance and rejection (structure)

Registered before outcomes for each primary comparison: SafeEntryYield margin; UnsafeEntryYield non-inferiority bound or cap; optional minimum TradeCoverage; support floors; prediction-input guards (for example official P90 coverage guards on the predictor); and the verdict vocabulary PASS, FAIL, INCONCLUSIVE with named reasons (`INSUFFICIENT_SUPPORT`, `GUARD`, `PRECISION`, `DEGENERATE`, `UNKNOWN_OUTCOME_SENSITIVITY`).

FAIL is defined: the interval lies on the adverse side of the registered bound. INCONCLUSIVE is never turned into PASS by extra exploration. A PASS permits a statement only about that frozen policy on those dates; it does not address predictor choice, DELAY5 or configuration robustness (NOT_ASSESSABLE since Package C), and an exploratory PASS never implies confirmation or production readiness.

## 9. Evidence tiers

DESCRIPTIVE (outcome-free census, S3), EXPLORATORY (already-exposed 148 dates, S4, any tuning), CONFIRMATORY (frozen policies on future untouched sessions accrued after policy freeze, S5). The existing 148 dates remain exploratory. If no confirmatory sample becomes available, IR012-IR014 may proceed on exploratory evidence, labelled EXPLORATORY - NOT CONFIRMED, and no claim of confirmation is made. Observed PCS/CCS differences from Package C are exploratory evidence and do not establish side-specific trading rules or a side preference.

## 10. Prevention of protocol deviation

All eight controls are retained and apply to S1 onward:

1. **Normative statistical text with exact method identifier**, describing what is drawn from which index set and how pairing works.
2. **Protocol-to-code traceability matrix**, each clause mapped to code and a test.
3. **Independent reference resampler** reproducing registered stream indices bit-for-bit on synthetic data before any historical run.
4. **Receipt binds the method**: protocol hash, method identifier, stream identities, traceability matrix hash.
5. **Pre-execution conformance review**, written and read-only, accepted by the owner before the receipt.
6. **Amendment discipline**: an amendment states clause by clause whether inference changes; silence is not approval; an inference change needs its own identifier and owner decision.
7. **Stop on discovery**: a mismatch found before scoring stops the run; one found afterwards is recorded as a deviation, the verdict labelled uncertified, with no retroactive approval.
8. **Registration-before-outcome-access check** (corrected timing): the evaluator verifies that the protocol and variant registry were registered (committed and owner-approved) **before the authorized research outcome access**, that is, before the receipt that authorizes the run and before any outcome artifact is read by the research evaluator. It does not require that pre-existing historical artifacts (for example IR010 or C-S2 outputs created earlier) were produced after registration, because those already exist. It does require that no registered choice was informed by new outcome access after registration.

## 11. Real-artifact read-only production preflight

Package C repeatedly met compatibility failures only when the production path met real sealed artifacts. Therefore, before any scoring authorization (S4 and S5, and the real-artifact portions of S3):

- A read-only preflight runs the **production** code path against the real authorized artifacts: identity and seal checks, schema and version compatibility, calendar and join resolution, population and support construction, stream-identity and receipt-binding checks, runner entry points.
- It **stops before outcome scoring and before any scientific result publication**. It may read identities, schemas, row counts and structural joins; it must not compute SafeEntryYield, UnsafeEntryYield, any outcome-dependent statistic or any interval, and it must not write result artifacts that look like results.
- Failures and fixes are recorded with evidence and the preflight is repeated until it passes without change to protocol-defined behaviour; any change to protocol behaviour is an amendment under control 6.
- A passed preflight is a precondition recorded in the owner receipt; it is not itself a scientific result.
