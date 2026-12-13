# IR011-S4 S4-RUN-001: scientific result verification and evaluation report

**EXPLORATORY - NOT CONFIRMED.** Protocol `IRACS-SEQDECISION-0.1` (revision 1 as amended by Amendment 001, `IRACS-SEQDECISION-0.1-A001`). Data tier `EXPLORATORY_HISTORICAL`, 148 registered dates, 2026-04-01 to 2026-11-24 (months 04 to 11). Result label `COMBINED_EFFECT_OPERATIONAL_AVAILABILITY_AND_DECISION_QUALITY`.

Status of this document: analysis written by the agent for the owner's scientific review. Nothing here changes a threshold, estimator or verdict rule, and nothing was rerun. The owner decides what follows.

| Item | Value |
|---|---|
| Run | `S4-RUN-001`, mode PRODUCTION, confinement LOCKED |
| Completion seal identity | `0f7c2010062b54f6ea94ecc9b4f67c7f36697c447c1ce0b03faaaa23068b4cb3` |
| Implementation commit bound | `f9c92e85450156d223bee4157b5e5745b3fe80b1` (F); owner approval commit `f34f33496e787f7684f89c1d5f494400c616a0b0` (A) |
| `result.json` | sha256 `84fe072879b68c05554d210168f912d80f40112189e3ccbda869716568c6b5ae`, 46,906,256 bytes. Kept outside the repository |
| Aggregate extract (published) | `result-aggregates.json`, sha256 `e60130bdbf154e8f7ab189fb99c00390dee4af77e91238dd1bf08ef391c700a5` |
| Protocol core / registration hash | `aa0a236aeda22070db5df548eb9ad00e55330cfd27aa9e1387efdd381beda200` / `28e8ac9b7c819c2a23b3b8a97432b2283edb6dbad6aa2d944481c16e0baa9e0b` |

## 1. Bottom line

1. **No primary comparison passed.** Of the five registered primary comparisons, **one is FAIL** (PCMP5, risk-based entry versus fixed-clock 10:00 entry) and **four are INCONCLUSIVE** (PCMP1 on `GUARD`, PCMP2 and PCMP3 on `INSUFFICIENT_SUPPORT`, PCMP4 on `PRECISION`). The block-10 sensitivity gives the same verdict for every one.
2. The FAIL is not only an availability artifact. On the 76 dates where both policies can decide, the risk-based policy V03 entered 65 dates with 59 SAFE and 6 UNSAFE, while the fixed-clock policy V01 entered 76 with 70 SAFE and 6 UNSAFE: the same number of unsafe entries and 11 fewer safe ones (secondary, descriptive).
3. The only favourable signal is the P4U risk-evolution variant (PCMP4, V21 against V03): 2 UNSAFE and 1 UNKNOWN entry against 6 UNSAFE, with 13 more SAFE entries. It misses the registered PASS bound (the one-sided upper bound of the unsafe-yield change is +0.0203 against a required -0.02) and is therefore INCONCLUSIVE. It is one of 26 variants and exploratory.
4. The registered evidence does **not** show that ADR gating, NSLR gating, persistence, or the R0 predictor adds decision value over simpler comparators. It neither establishes nor rules out a benefit that the 148 dates and the registered floors could not resolve.
5. Configuration robustness and DELAY5 are `NOT_ASSESSABLE`, as registered. Nothing in S4 speaks to production readiness.

## 2. Verification of the run

### 2.1 What I verified and how

The run directory is service-owned (mode 0500, files 0400) and is closed to the interactive account by design. The owner ran a read-only script as root (`evidence/owner-reports/owner-verify-release-s4.sh`, output `verify-release-1.txt`) that listed the directory, hashed every file, and copied only the five review-publishable files plus the completion ledger to `~/s4-release/S4-RUN-001`. I did not open `verifier-inputs.json` or `verifier-outcomes.json`; only their hashes are cited. I did not rerun the verifier, scoring, the bootstrap or the census.

| Check | Result |
|---|---|
| Run directory holds exactly the seven mandatory files; sealed on disk (directory `dr-x------`, files `-r--------`, owner `iracs-s4`) | PASS (owner listing) |
| The on-disk SHA-256 of every run file, taken by the owner's root script from the originals, equals the digest the seal records for it (`launch-manifest` `4770f0e5...`, `receipt` `5a718970...`, `result` `84fe0728...`, `verification-report` `d6cafa54...`, `verifier-inputs` `bed40274...`, `verifier-outcomes` `6493a35b...`) | PASS |
| Seal identity recomputes from its body with the launcher's canonical form; equals the digest the launch returned and the owner recorded | PASS |
| Completion ledger (`.completion-S4-RUN-001.json`) names the same seal file digest `7f1559e1...`, seal identity and receipt identity; no `.FAILED` directory, no diagnostics directory | PASS |
| Receipt identity `a73e558b...` agrees across seal, manifest, receipt, verification report and ledger; receipt file `5a718970...` equals your assemble report | PASS |
| Bindings: seal, manifest and receipt agree; run bindings equal the pre-run verified bindings in every key but `owner_authorization_record_sha256`, which the pre-run report could not hold | PASS |
| Implementation commit in seal, manifest and receipt is F; owner record digest `7e55cb2e...` is the approved record; field scope `d75ed3fc...`; the one registered grant | PASS |
| Independent verifier (imports no iracs module) report: exit 0, status PASS; digests agree with the seal | PASS |
| Verifier coverage: 3,848 sealed records checked and compared with the sealed S3-C decisions, 83 comparisons estimable and 0 not evaluable, 830,000 bootstrap draws recomputed, 26 hindsight and until-1545 variants recomputed | PASS |
| `result.json` has no never-released field name (433 distinct key names scanned, values not printed); per-date `outcome` holds only the labels SAFE, UNSAFE, UNKNOWN, NOT_ENTERED | PASS (`result-key-scan-output.txt`) |

All 22 scripted checks are in `independent-verification-output.txt` (22 of 22 PASS), produced by `tools/verify_release.py`.

### 2.2 What I could not do, and the verifier's own limits

- **The launcher's own authentication of the published run did not complete.** My script called `verify_published_run` as root, and the launcher refuses outside the dedicated service account ("deployment admission refused ... not as uid 0"). This is a defect in my script, not in the run, and the launcher-based check is therefore **not part of this evidence**. The independent checks above cover the seal, digests, ledger, receipt and bindings. A service-account version of the script is available on request.
- The owner's listing shows `runs/` holding only the run directory, its ledger and its reservation. I did not confirm that the work area is empty.
- The verifier's own report lists three checks it does **not** perform: policy decisions are not recomputed from predictor states (Audit 001 probe A-POL is the retained evidence); P4 descriptor values and predictor state taxonomy classification are not recomputed; side-restricted V03/V06 decisions are not recomputed (only identity, side constraint, outcomes and statistics).
- The verification profile is `EXPLORATORY`.

### 2.3 Protocol compliance

| Requirement | Observed |
|---|---|
| Registered calendar | 148 dates, hash `c9663ba8...`; 24 clocks 10:00 to 11:55 |
| Registered variants | 26 (V00 to V25); `structurally_not_evaluable` empty for every variant |
| Comparisons | 5 primary plus 5 block-10 sensitivity plus 73 secondary = 83; 0 not evaluable |
| Bootstrap | method `IRACS-JDMB-1`, block 5 (primary) and 10 (sensitivity), 10,000 draws per comparison, no draw excluded, 0 undefined draws on every primary comparison |
| Tails | PASS conditions at tail 1/100 (ranks 101 and 9,900); FAIL conditions at tail 1/200 (ranks 51 and 9,950); secondary two-sided 95% (ranks 251 and 9,750). The reported "adverse" intervals use the PASS tail and the "favourable" intervals the FAIL tail |
| Decisions | the 3,848 decision records equal the authenticated sealed S3-C decisions; `UNTIL_1545` is reported as a diagnostic only and enters no gate, label or verdict |
| Tier label | EXPLORATORY - NOT CONFIRMED on every verdict |

## 3. What S4 measures, and the four labels

An entered candidate is **SAFE** if all four horizons (15, 30, 60, 120 minutes) are complete and within the registered risk limits `a = 0.40, 0.50, 0.80, 1.00` times the entry distance; **UNSAFE** if any horizon breaches (a partial horizon can prove failure); otherwise **UNKNOWN** (never imputed). SAFE means passing the registered risk limits only. It does not mean profitable. S4 is a decision-level test of when to enter. It does not re-measure forecast calibration, which was IR010.

Per date: SafeEntryYield (SEY) = safe entries / 148; UnsafeEntryYield (UEY) = unsafe entries / 148; one date is 0.00676. Paired differences use an **adverse** treatment of unknowns (A's unknowns count as unsafe, B's as favourable to B) and a **favourable** one.

- **Type I** (improvement): PASS iff floors and guards pass, the lower 1/100 bound of dSEY (adverse) is above +0.02 and the upper 1/100 bound of dUEY (adverse) is at most +0.01. FAIL iff the upper 1/200 bound of dSEY (favourable) is below +0.02 or the lower 1/200 bound of dUEY (favourable) is above +0.01.
- **Type F** (filter): PASS iff floors and guards pass, the upper 1/100 bound of dUEY (adverse) is at most -0.02 and the lower 1/100 bound of dSEY (adverse) is at least -0.03. FAIL iff the lower 1/200 bound of dUEY (favourable) is above -0.02 or the upper 1/200 bound of dSEY (favourable) is below -0.03.
- **INCONCLUSIVE** otherwise, with the first failing reason: floors and guards (`INSUFFICIENT_SUPPORT`, `UNKNOWN_OUTCOME_SENSITIVITY`, `GUARD`, `DEGENERATE`) precede `PRECISION`. Floors: coverage at least 0.15, at least 15 decision-discordant dates, at least 10 outcome-discordant dates, at least 10 SAFE entered dates, unknown share at most 0.10, guard ADEQUATE in all 8 side by horizon cells.
- **NOT_ASSESSABLE** is the registered state of items S4 cannot assess at all (here configuration robustness and DELAY5). It is not a weak INCONCLUSIVE.

The margins (+0.02, +0.01, -0.02, 0.03) are exploratory design hypotheses, not economically derived values.

## 4. Primary scientific verdicts

Population: full calendar (148 dates). All intervals are bootstrap order-statistic bounds; "adv" uses the PASS tail (1/100), "fav" the FAIL tail (1/200). Source: `result-aggregates.json` at `primary_comparisons.<ID>`.

| ID | A vs B | Type | Verdict | Reason | A: entered / safe / unsafe / unknown | B: entered / safe / unsafe / unknown | Discordant (decision / outcome) |
|---|---|---|---|---|---|---|---|
| PCMP1 | V03 vs V11 | I | **INCONCLUSIVE** | `GUARD` | 67 / 61 / 6 / 0 | 51 / 45 / 6 / 0 | 66 / 30 |
| PCMP2 | V06 vs V03 | F | **INCONCLUSIVE** | `INSUFFICIENT_SUPPORT` | 74 / 68 / 6 / 0 | 67 / 61 / 6 / 0 | 25 / 8 |
| PCMP3 | V17 vs V03 | F | **INCONCLUSIVE** | `INSUFFICIENT_SUPPORT` | 67 / 61 / 6 / 0 | 67 / 61 / 6 / 0 | 26 / 4 |
| PCMP4 | V21 vs V03 | F | **INCONCLUSIVE** | `PRECISION` | 77 / 74 / 2 / 1 | 67 / 61 / 6 / 0 | 75 / 17 |
| PCMP5 | V03 vs V01 | F | **FAIL** | none | 67 / 61 / 6 / 0 | 132 / 122 / 10 / 0 | 129 / 76 |

| ID | dSEY point (adv / fav) | dUEY point (adv / fav) | dSEY interval adv (1/100) | dUEY interval adv (1/100) | dSEY interval fav (1/200) | dUEY interval fav (1/200) |
|---|---|---|---|---|---|---|
| PCMP1 | +0.1081 / +0.1081 | 0.0000 / 0.0000 | [-0.0135, +0.2500] | [-0.0203, +0.0203] | [-0.0203, +0.2703] | [-0.0270, +0.0270] |
| PCMP2 | +0.0473 / +0.0473 | 0.0000 / 0.0000 | [+0.0135, +0.0946] | [-0.0203, +0.0203] | [+0.0068, +0.1014] | [-0.0270, +0.0270] |
| PCMP3 | 0.0000 / 0.0000 | 0.0000 / 0.0000 | [-0.0338, +0.0338] | [-0.0338, +0.0338] | [-0.0338, +0.0338] | [-0.0338, +0.0338] |
| PCMP4 | +0.0878 / +0.0946 | -0.0203 / -0.0270 | [+0.0203, +0.1622] | [-0.0608, +0.0203] | [+0.0270, +0.1757] | [-0.0743, +0.0135] |
| PCMP5 | -0.4122 / -0.4122 | -0.0270 / -0.0270 | [-0.5473, -0.2432] | [-0.0676, +0.0135] | [-0.5676, -0.2230] | [-0.0743, +0.0203] |

### Why each verdict is what it is

- **PCMP1 (R0 against the long-history REF-ALL, Type I): INCONCLUSIVE on `GUARD`.** REF-ALL has guard status NOT_RECORDED in all 8 cells (the owner-accepted sealed projection records no status for it), so the registered guard check fails first. Without the guard the verdict would still not be PASS: the lower bound of dSEY (adv) is -0.0135, not above +0.02, and the upper bound of dUEY (adv) is +0.0203, not at most +0.01. It is not FAIL either: the upper bound of dSEY (fav) is +0.2703, not below +0.02. The point estimate (+16 safe entries, 0 change in unsafe) favours R0, but 69 dates have no R0 decision at all and the interval spans zero.
- **PCMP2 (NSLR increment beyond ADR, Type F): INCONCLUSIVE on `INSUFFICIENT_SUPPORT`.** Only 8 outcome-discordant dates against the floor of 10, so the verdict is withheld by rule. It also would not pass on bounds (upper dUEY (adv) +0.0203 against -0.02). The 7 extra safe entries come with 0 change in unsafe entries.
- **PCMP3 (persistence, Type F): INCONCLUSIVE on `INSUFFICIENT_SUPPORT`.** 26 decision-discordant dates but only 4 outcome-discordant, below 10. Aggregates are identical to V03 (61 safe, 6 unsafe).
- **PCMP4 (bounded risk evolution, Type F): INCONCLUSIVE on `PRECISION`.** Every floor and the guard passed, and the safe-loss condition holds (lower dSEY (adv) +0.0203 is above -0.03). The unsafe-reduction condition fails: the upper 1/100 bound of dUEY (adv) is +0.0203, against the required -0.02, a shortfall of 0.0406 on the registered scale. Neither FAIL condition holds. The registered unknown-outcome sensitivity does not rescue it (the favourable pass check also fails).
- **PCMP5 (risk-based against fixed 10:00 entry, Type F): FAIL.** The upper 1/200 bound of dSEY (fav) is -0.2230, far below the allowed loss bound of -0.03, so the safe-yield-loss condition of FAIL holds. The unsafe-reduction condition would also fail on its own terms (upper dUEY (adv) +0.0135, not at most -0.02). V03 entered 67 of 148 dates, V01 entered 132, so the loss is dominated by dates on which V03 cannot decide (section 5). The label for this number is the combined effect of availability and decision quality; the registered rule does not allow reading it as decision quality alone.

### Block-10 sensitivity (cannot change the block-5 verdict)

`primary_block10_sensitivity`: PCMP1 INCONCLUSIVE (`GUARD`), PCMP2 and PCMP3 INCONCLUSIVE (`INSUFFICIENT_SUPPORT`), PCMP4 INCONCLUSIVE (`PRECISION`), PCMP5 FAIL. Every `block10_sensitivity` flag is `NOT_BLOCK_SENSITIVE`. Block-10 adverse intervals widen modestly, for example PCMP4 dUEY [-0.0608, +0.0135] and dSEY [+0.0203, +0.1824]; PCMP5 dSEY (fav) [-0.6081, -0.1757].

## 5. Support, availability and historical matching

**State records.** 21,312 records (148 dates x 24 clocks x 2 sides x 3 predictors); preflight PASS with no outcome field opened. Taxonomy (`taxonomy_state_counts`):

| Predictor | AVAILABLE | NO_SUPPORT_POOL | NO_SUPPORT_NEIGHBOURS | GEOMETRY_UNPRICEABLE | PREDICTION_UNKNOWN | of |
|---|---|---|---|---|---|---|
| R0 | 3,098 (43.6%) | 2,626 | 700 | 544 | 136 | 7,104 |
| REF | 3,868 (54.4%) | 2,692 | 0 | 544 | 0 | 7,104 |
| REF-ALL (RALL) | 3,868 (54.4%) | 2,692 | 0 | 544 | 0 | 7,104 |
| Total | 10,834 (50.8%) | 8,010 | 700 | 1,632 | 136 | 21,312 |

R0 loses an additional 836 records to a neighbour-support or unknown-prediction state that REF does not have.

**Supported dates** (at least one clock with causal input availability; `support_population_flags`, `support_population_counts`, `availability_decomposition.A_UNSUPPORTED`): R0 **79 of 148**, so **69 dates (46.6%)** give any R0-based policy no decision. By month the R0 support is 0 of 18 (April), 0 of 18 (May), 0 of 21 (June), 12 of 19 (July), 21 of 21 (August), 21 of 21 (September), 22 of 22 (October) and 3 of 8 (November): **no R0-based decision exists for any of the 57 April to June dates**, plus 7 July and 5 November dates. REF-ALL is supported on 84 dates, with the same zero in April to June. The risk-based policies V03, V06, V11 and V21 make no entry in April to June, while the fixed-clock V01 enters 45 of those 57 dates (14, 14 and 17 by month). For V01, 132 dates are tradeable (geometry valid) and 16 are not.

Consequence: every full-calendar primary comparison against a fixed-clock policy is dominated by availability. Section 2.1 of the registry requires the common-support analysis beside it (next table).

**Common-support (secondary, SCMP13, descriptive, two-sided 95%).** The verdict-free versions:

| Comparison | Dates | A: entered / safe / unsafe | B: entered / safe / unsafe | dSEY (adv) [95%] | dUEY (adv) [95%] |
|---|---|---|---|---|---|
| PCMP1 V03 vs V11 | 79 | 67 / 61 / 6 | 51 / 45 / 6 | +0.203 [+0.011, +0.408] | 0.000 [-0.035, +0.037] |
| PCMP2 V06 vs V03 | 79 | 74 / 68 / 6 | 67 / 61 / 6 | +0.089 [+0.032, +0.153] | 0.000 [-0.035, +0.035] |
| PCMP3 V17 vs V03 | 79 | 67 / 61 / 6 | 67 / 61 / 6 | 0.000 [-0.049, +0.049] | 0.000 [-0.049, +0.049] |
| PCMP4 V21 vs V03 | 79 | 77 / 74 / 2 (+1 unknown) | 67 / 61 / 6 | +0.165 [+0.068, +0.259] | -0.038 [-0.104, +0.026] |
| PCMP5 V03 vs V01 | 76 | 65 / 59 / 6 | 76 / 70 / 6 | -0.145 [-0.240, -0.055] | 0.000 [-0.059, +0.060] |

The common-support PCMP1 verdict is again `INCONCLUSIVE` on `GUARD` (REF-ALL not recorded).

## 6. ADR and NSLR performance (decision-level)

The table gives the outcome of each variant's entries on all 148 dates (`date_level_estimands`; UNSAFE share of entries is derived: unsafe / entered; no interval was registered for it, it is a descriptive diagnostic).

| Variant | Predictor / gate | Entered | Safe | Unsafe | Unknown | SEY | UEY | Unsafe share of entries |
|---|---|---|---|---|---|---|---|---|
| V00 | never trade | 0 | 0 | 0 | 0 | 0.000 | 0.000 | n/a |
| V01 | fixed 10:00 | 132 | 122 | 10 | 0 | 0.824 | 0.068 | 7.6% |
| V02 | fixed 11:00 | 138 | 130 | 8 | 0 | 0.878 | 0.054 | 5.8% |
| V03 | R0 AD1 (ADR, registered limits), C1 | 67 | 61 | 6 | 0 | 0.412 | 0.041 | 9.0% |
| V04 | R0 AD2 (uniform P90) | 71 | 67 | 4 | 0 | 0.453 | 0.027 | 5.6% |
| V05 | R0 NS1 (ADR + NSLR 0.80) | 67 | 61 | 6 | 0 | 0.412 | 0.041 | 9.0% |
| V06 | R0 NS2 (ADR + NSLR 0.90) | 74 | 68 | 6 | 0 | 0.459 | 0.041 | 8.1% |
| V07 | REF AD1 | 69 | 66 | 3 | 0 | 0.446 | 0.020 | 4.3% |
| V08 | REF AD2 | 75 | 73 | 2 | 0 | 0.493 | 0.014 | 2.7% |
| V09 | REF NS1 | 69 | 66 | 3 | 0 | 0.446 | 0.020 | 4.3% |
| V10 | REF NS2 | 73 | 71 | 2 | 0 | 0.480 | 0.014 | 2.7% |
| V11 | REF-ALL AD1 | 51 | 45 | 6 | 0 | 0.304 | 0.041 | 11.8% |
| V12 | REF-ALL AD2 | 58 | 53 | 5 | 0 | 0.358 | 0.034 | 8.6% |
| V13 | REF-ALL NS1 | 51 | 45 | 6 | 0 | 0.304 | 0.041 | 11.8% |
| V14 | REF-ALL NS2 | 60 | 58 | 2 | 0 | 0.392 | 0.014 | 3.3% |
| V15 | R0 AD1, C2 | 79 | 71 | 8 | 0 | 0.480 | 0.054 | 10.1% |
| V16 | R0 NS2, C2 | 79 | 71 | 8 | 0 | 0.480 | 0.054 | 10.1% |
| V17 | R0 AD1, persistence k=2 | 67 | 61 | 6 | 0 | 0.412 | 0.041 | 9.0% |
| V18 | R0 AD1, k=3 | 65 | 61 | 4 | 0 | 0.412 | 0.027 | 6.2% |
| V19 | R0 NS2, k=2 | 72 | 68 | 4 | 0 | 0.459 | 0.027 | 5.6% |
| V20 | R0 NS2, k=3 | 68 | 66 | 2 | 0 | 0.446 | 0.014 | 2.9% |
| V21 | R0 AD1, P4U evolution | 77 | 74 | 2 | 1 | 0.500 | 0.014 | 2.6% |
| V22 | R0 NS2, P4U | 76 | 73 | 2 | 1 | 0.493 | 0.014 | 2.6% |
| V23 | R0 AD1, P4A | 77 | 74 | 2 | 1 | 0.500 | 0.014 | 2.6% |
| V24 | R0 NS2, P4A | 76 | 73 | 2 | 1 | 0.493 | 0.014 | 2.6% |
| V25 | R0 NS2, P4N | 76 | 70 | 6 | 0 | 0.473 | 0.041 | 7.9% |

**ADR (V03 against V01).** The gate lowers coverage from 0.892 to 0.453 and does not lower the unsafe share of entries: 9.0% against 7.6% (6 of 67 against 10 of 132). On common support the unsafe count is equal (6 and 6).

**NSLR.** NS1 (V05) is **identical in every decision** to V03 (0 decision-discordant dates, SCMP7), so the 0.80 NSLR fraction adds nothing at this calibration. NS2 (V06, PCMP2) adds 7 safe entries and 0 unsafe change; the gain comes through the conflict rule (a stricter gate removes a same-clock conflict that the C1 rule would otherwise wait on, as the registry notes), not through unsafe reduction. A stricter uniform ADR gate (V04, SCMP6) gives dSEY +0.041 [+0.014, +0.074] and dUEY -0.014 [-0.041, +0.014] against V03.

**Historical matching: R0 against REF and REF-ALL.** R0 is not better than the simpler reference in these results. REF at the registered limits (V07) has 3 unsafe of 69 entries against R0's 6 of 67; SCMP4 (V03 against V07): dSEY -0.034 [-0.108, +0.041], dUEY +0.020 [-0.007, +0.054], both spanning zero. REF-ALL has the lowest coverage (0.345) and the highest unsafe share at AD1 (11.8%), but its guard is NOT_RECORDED so no registered verdict can use it. `SCMP5` (V06 against V14) is INCONCLUSIVE on `GUARD`.

## 7. Directional risk: PCS and CCS (SCMP11, exploratory, no verdict)

Side-restricted runs force the other side to NO_TRADE and are compared with the corresponding fixed-clock side run. The registry states these results never support a side preference or side-specific rule.

| Side | Policy | Entered | Safe | Unsafe | Unknown | Unsafe share | Fixed-clock V01 same side | dUEY (adv) [95%] | dSEY (adv) [95%] |
|---|---|---|---|---|---|---|---|---|---|
| PCS | V03 | 79 | 75 | 3 | 1 | 3.8% | 132 entered, 124 safe, 8 unsafe (6.1%) | -0.027 [-0.068, +0.014] | -0.331 [-0.453, -0.176] |
| CCS | V03 | 79 | 71 | 8 | 0 | 10.1% | 132 entered, 123 safe, 9 unsafe (6.8%) | -0.007 [-0.041, +0.027] | -0.351 [-0.473, -0.196] |
| PCS | V06 | 79 | 75 | 3 | 1 | 3.8% | same as above | -0.027 [-0.068, +0.014] | -0.331 [-0.453, -0.176] |
| CCS | V06 | 79 | 69 | 10 | 0 | 12.7% | same as above | +0.007 [-0.034, +0.047] | -0.365 [-0.486, -0.216] |

Descriptively, gating shows a lower unsafe share on the put side (3.8% against 6.1%) and a higher one on the call side (10.1% and 12.7% against 6.8%), but every unsafe-yield interval spans zero and the counts are 3 to 10 dates. This is an exploratory asymmetry, not a result.

## 8. Persistence and risk evolution

**Persistence (P3).** `V17` (k = 2, PCMP3) leaves the aggregate result of V03 unchanged (61 safe, 6 unsafe) with only 4 outcome-discordant dates. Sensitivities (SCMP8): V18 against V03 dUEY -0.014 [-0.047, +0.014], dSEY 0.000 [-0.034, +0.034]; V19 against V06 dUEY -0.014 [-0.041, +0.014], dSEY 0.000 [-0.027, +0.027]. None identifies an effect.

**Risk evolution (P4), one-clock lookback.** The U (underlying forecast) and A (ADR) non-deterioration variants V21 to V24 each have 2 unsafe entries (plus 1 unknown) on 76 to 77 entries; the N (NSLR) variant V25 has 6 unsafe of 76. Secondary comparisons against the matching baseline (SCMP9): V23 against V03 dSEY +0.088 [+0.034, +0.155], dUEY -0.020 [-0.068, +0.020]; V24 against V06 dSEY +0.034 [-0.007, +0.081], dUEY -0.020 [-0.061, +0.020]; V22 against V06 (SCMP8c) dSEY +0.034 [-0.007, +0.081], dUEY -0.020 [-0.054, +0.014]; V25 against V06 dSEY +0.014 [-0.027, +0.061], dUEY 0.000 [-0.041, +0.041]. On common support PCMP4 gives dSEY +0.165 [+0.068, +0.259], dUEY -0.038 [-0.104, +0.026]. Evolution is computable on a minority of rows: for V21, of 4,284 evolution rows, 406 had status AVAILABLE and 3,878 were `EVOLUTION_UNAVAILABLE` (at 10:00 no previous clock exists by construction).

The attribution diagnostic classifies each horizon's change into forecast and geometry causes. For V21 (ADR kind, 15-minute horizon) the 406 available rows split into 159 ALIGNED, 62 GEOMETRY and 185 OFFSETTING; the other horizons are similar. A large share of the between-clock ADR movement is therefore offsetting or geometry-driven rather than a forecast change alone. The registry designates these as diagnostics, not gates.

## 9. Sequential decision performance and conflicts

- **Entry timing (V03).** 45 of 67 entries occur by 10:15 (12 at 10:00, 7 at 10:05, 20 at 10:10, 6 at 10:15); a tail of 3 entries at 11:55.
- **Same-clock conflicts under C1 wait** (`c1_conflict_wait_aggregates`). V03: 55 dates with at least one wait, 417 waits in total, 43 dates entered after a wait and 12 never entered. V11 (REF-ALL AD1): 68 dates with waits, 1,136 waits, 33 dates that never entered. V21 (P4U): 13 dates with waits, 16 waits in total.
- **Conflict rule sensitivity (SCMP10).** C2 (a reproducible random tie-break instead of waiting) increases entries: V15 against V03 dSEY +0.068 [+0.027, +0.122], dUEY +0.014 [-0.014, +0.041]; V16 against V06 dSEY +0.020 [-0.014, +0.054], dUEY +0.014.
- **Fixed-clock anchors.** 10:00 entry (V01): 122 safe, 10 unsafe on 132 dates; 11:00 entry (V02): 130 safe, 8 unsafe on 138 dates. SCMP3 (V03 against V02): dSEY -0.466 [-0.601, -0.318], dUEY -0.014 [-0.068, +0.041]; SCMP2 (V06 against V01): dSEY -0.365 [-0.493, -0.209], dUEY -0.027 [-0.061, +0.007].
- **NON-EXECUTABLE hindsight diagnostic** (never used for a decision or verdict). Over the full candidate grid, 144 of 148 dates contain at least one geometry-valid SAFE candidate (6,145 SAFE candidates in total). V03 made no trade on 81 dates, and 77 of those had a SAFE candidate somewhere in the grid. This only shows the room a perfect-hindsight policy would have had.
- **UNTIL_1545 diagnostic.** Only the `state` field was released; the diagnostic shows 1 PARTIAL state per variant (0 for V14 and V20) and is not used in any gate, label or verdict.

## 10. Bootstrap confidence intervals

All intervals above are exact order-statistic bounds over all 10,000 joint date-level moving-block draws (block 5; block 10 as sensitivity), with no draw excluded and 0 undefined statistics on every primary comparison. They are what the verdict rules consume; they are one-sided bounds, not two-sided 95% intervals, for the primary family. The secondary families use two-sided 95% intervals and carry no verdict and no multiplicity claim.

The conditional risk-breach rate is a **diagnostic only** and never a verdict criterion. Its 95% intervals (unknown counted as breach or not) are in `conditional_breach_diagnostic`. The intervals are wide: PCMP1 A [1/37, 11/67] against B [1/24, 5/24]; PCMP5 A [2/77, 11/65] against B [5/131, 4/33]. On the registered evidence, a 9.0% against 7.6% difference in unsafe share (V03 against V01) is well inside bootstrap noise.

The reproducibility chain: each comparison carries `stream_id`, the bootstrap index sequence hash and the calendar hash (`result-aggregates.json`). The independent verifier recomputed 830,000 draws and all 83 comparison inventories.

## 11. Guard and robustness

- **Guard statuses** (`guard_statuses`): R0 and REF are ADEQUATE in all 8 side by horizon cells. REF-ALL is NOT_RECORDED in all 8. The source is the owner-accepted sealed D02 projection; its stated limitation is that it is a six-clock IR010 C1 PRIMARY B/1.00 validation population and "does not establish 24-clock policy calibration". It is accepted evidence for the guard, not a calibration of the 24-clock sequential policy.
- **Consequence.** Every comparison whose A or B predictor is REF-ALL (PCMP1, SCMP5, and common-support and supported-population versions of PCMP1) cannot return a verdict under the registered guard rule.
- **Block-10 sensitivity:** no verdict changes (section 4).
- **Configuration robustness: NOT_ASSESSABLE. DELAY5: NOT_ASSESSABLE.** Both are carried as registered limitations; S4 does not evaluate them.
- **Period splits (SCMP14).** Every monthly comparison is INCONCLUSIVE with `DEGENERATE` (the monthly populations have too few entered dates for the registered statistic to be defined in all draws); PCMP1 months additionally carry `GUARD`. They carry no verdict by registration.

## 12. Negative and inconclusive findings (complete list)

1. PCMP5 FAIL, and the same FAIL under block 10.
2. PCMP1 INCONCLUSIVE (GUARD), PCMP2 and PCMP3 INCONCLUSIVE (INSUFFICIENT_SUPPORT: outcome-discordant 8 and 4 against 10), PCMP4 INCONCLUSIVE (PRECISION).
3. 69 of 148 dates (46.6%) have no R0 decision; April to June have none.
4. ADR gating at the registered limits does not reduce the unsafe share of entries against the fixed-clock baseline (9.0% against 7.6%), and does not reduce the unsafe count on common support (6 against 6).
5. The NSLR 0.80 baseline (NS1) is decision-identical to ADR-only (0 discordant dates); NS2 adds safe entries but no unsafe reduction.
6. Persistence (k = 2) changes no aggregate outcome; its effect cannot be identified (4 outcome-discordant dates).
7. R0 is not shown to beat the simpler REF predictor (SCMP4), and REF-ALL cannot be assessed (guard NOT_RECORDED).
8. On the call side, gated entry has a higher unsafe share than fixed-clock entry (10.1% and 12.7% against 6.8%).
9. The P4N (NSLR evolution) variant V25 does not show the improvement seen in the U and A evolution variants.
10. All period splits are DEGENERATE; configuration robustness and DELAY5 are NOT_ASSESSABLE.
11. UNKNOWN outcomes: 1 entry for each of V21 to V24, 0 elsewhere; the unknown share limit (0.10) is not an issue for any primary comparison.
12. Method limits: the 148 dates were already seen in IR010 and C-S4, so this is not out-of-sample; the safe share at fixed-clock entry is already about 92%, which leaves little room for any filter to show a registered improvement; 83 comparisons and 26 variants were evaluated, and only the five primary verdicts carry a multiplicity guarantee.

## 13. What supports and what weakens the IRACS hypothesis

The hypothesis under test (IR011 S0): that candidate-relative risk predictions (ADR and NSLR from R0 PRIMARY B/1.00) can be turned into causal, chronological, one-trade-per-session entry decisions that deliver more SAFE and fewer UNSAFE entries than non-risk-based entry.

**Weakens**

- PCMP5 FAIL: the risk-based policy loses 41 percentage points of safe yield against fixed 10:00 entry, and on common support delivers the same unsafe count with 11 fewer safe entries.
- ADR and NSLR gates do not reduce the unsafe share against the baseline; NS1 adds nothing; NS2 adds only safe entries.
- No evidence that R0 beats REF; the long-history comparator cannot be assessed.
- Persistence shows no effect.
- Call-side gating shows a higher unsafe share than fixed clock.
- Half of the calendar cannot be decided by the registered predictor.

**Supports (weakly, exploratory, not confirmed)**

- The P4 evolution family (V21 to V24) shows 2 unsafe entries (and 1 unknown) against 6 for V03, with 12 to 13 more safe entries than V03; the safe-loss bound holds in PCMP4; the point estimate of the unsafe-yield change (-0.0203 adverse, -0.0270 favourable) is near the registered -0.02 requirement. The upper bound does not reach it.
- A stricter uniform ADR gate (V04) shows dSEY +0.041 [+0.014, +0.074] and dUEY -0.014 [-0.041, +0.014] against V03 (secondary, descriptive).
- Put-side gating shows a lower unsafe share (3.8%) than fixed clock (6.1%) (secondary, spans zero).
These supportive items are secondary or inconclusive results that were not confirmatory, are concentrated in one family, and are chosen after the fact from 26 variants. They carry no confirmatory weight.

## 14. Does the registered evidence support proceeding to economic backtesting?

**Assessment: the registered S4 evidence does not support proceeding on the premise that risk-based sequential entry has been shown to improve decision quality. The owner decides whether to proceed for other reasons.**

- By the registered criteria there is no PASS; the one decided primary comparison is a FAIL against the fixed-clock baseline, and the four undecided ones are undecided for reasons (guard, floors, precision) that more of these same dates would not resolve.
- The protocol itself does not make a PASS a precondition: the confirmation plan states that "IR012-IR014 may proceed on exploratory evidence with the label EXPLORATORY - NOT CONFIRMED" and that confirmation "never blocks exploratory development". So proceeding is permitted by the protocol, but it would rest on the exploratory P4 signal alone, and it would not be evidence that the risk gate adds value.
- Economic backtesting would add credit, costs, stops and holding rules (out of scope for S4, SD-SCO-4). S4's fixed-clock baseline is strong on safe yield; any economic case would need to beat that benchmark, which S4 does not show on its own terms.
- Options for the owner's decision (not a recommendation to tune anything): (A) stop here and record S4 as a negative-or-inconclusive result for the sequential risk-gating hypothesis; (B) proceed to IR012-IR014 explicitly as exploratory work with the fixed-clock V01 as the benchmark and the designated primary variants only, with no variant chosen from these outcomes; (C) plan the prospective confirmation (S5) of a frozen policy on fresh sessions, which is the only route to a confirmatory statement.
I have not optimized or re-selected anything from these results, and I have not started economic backtesting.

## 15. Limitations of this evaluation

- Analysis uses only the released aggregates; per-date rows and decision records remain in the protected run.
- The launcher-based post-run authentication did not run (section 2.2); the independent checks substitute for it.
- The verifier's "not performed" list (section 2.2) applies.
- All derived percentages (unsafe share, rates) are my arithmetic on registered counts; no new statistic with an interval was computed.
- The analysis is exploratory on dates previously seen; no claim extends beyond them.

## 16. Evidence references

| Artifact | Path (under `research/IR011-S4-readiness/s4-run-001-evaluation/`) | sha256 |
|---|---|---|
| Completion seal | `evidence/run-files/COMPLETION-SEAL.json` | `7f1559e134ba802f37cd54da39319560a6d46dba3698f8c1f960bcf065634354` |
| Launch manifest | `evidence/run-files/launch-manifest.json` | `4770f0e5b38682763c900bd34823483be97fb325d5954508a9214ef3405a82e3` |
| Receipt | `evidence/run-files/receipt.json` | `5a7189702f2ec79e8879c50d17196930fde31e0fbecae57f08cdf2ec298982bb` |
| Verification report | `evidence/run-files/verification-report.json` | `d6cafa54aa30319f72619d01f67a2c21bc4131e0431d455f7ea088ec99fc6b51` |
| Completion ledger | `evidence/run-files/completion-S4-RUN-001.json` | `250b2b9d6794c12e49224dc559d2c5d119348f8dc4da3f0db2d991ca1946b1a7` |
| `result.json` (outside the repository) | owner release `~/s4-release/S4-RUN-001/result.json` | `84fe072879b68c05554d210168f912d80f40112189e3ccbda869716568c6b5ae` |
| Verifier inputs (protected, not opened) | run directory | `bed4027422b4690615bd9b09b32bee29a165eaaf1ef92ba6b0cc773a89a31a45` |
| Verifier outcomes (protected, not opened) | run directory | `6493a35b42212fc3cb4a84a203ed88460caa6eff2187ed80e74926dba708d3b9` |
| Aggregate extract | `result-aggregates.json` | `e60130bdbf154e8f7ab189fb99c00390dee4af77e91238dd1bf08ef391c700a5` |
| Independent verification output | `independent-verification-output.txt` (22 of 22 PASS) | via `tools/verify_release.py` |
| Key-name scan | `result-key-scan-output.txt` | via `tools/scan_result_keys.py` |
| Owner reports | `evidence/owner-reports/` (refresh, assemble, launch, verify-release) | files as released |

Where each section's numbers live in `result-aggregates.json`: section 4 `primary_comparisons`, `primary_block10_sensitivity`; section 5 `taxonomy_state_counts`, `support_population_counts`, `availability_decomposition`, `secondary_comparisons.SCMP13-*`; section 6 `date_level_estimands`, `secondary_comparisons.SCMP4/SCMP5/SCMP6/SCMP7`; section 7 `secondary_comparisons.SCMP11-*`; section 8 `secondary_comparisons.SCMP8*/SCMP9*`, `evolution_diagnostics`; section 9 `c1_conflict_wait_aggregates`, `entry_clock_distribution`, `non_executable_hindsight_diagnostic.summary_by_variant`, `until_1545_diagnostic`; section 11 `guard_statuses`, `guard_evidence`, `configuration_robustness`, `delay5`.
