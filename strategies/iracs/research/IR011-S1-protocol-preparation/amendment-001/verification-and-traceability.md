# IRACS-SEQDECISION-0.1 verification, traceability, preflight and authorization (REGISTERED revision 1)

## 1. Synthetic verification requirements (S2, synthetic data only)

Each requirement has an ID; S2 cannot close with any requirement unmet.

| ID | Requirement |
|---|---|
| SV-01 | Causal truncation: replacing every input after clock t (same date) by poison values leaves the decision at t unchanged, for P1-P4 and both conflict rules. |
| SV-02 | One trade maximum: property test over random synthetic sessions; no variant emits two entries. |
| SV-03 | Side independence: replacing the other side's records leaves a side's admissibility and descriptors unchanged (conflict resolution excepted, tested separately). |
| SV-04 | Gate exactness: AD1, AD2, NS1, NS2 evaluated by integer rules for n in {30, 31, 60, 61, 90}; boundary cases at `m_h = r(p,n) - 1, r, r + 1` and `J = ceil(rho n) - 1, ceil, +1`; agreement with an independent exact-decimal recomputation from synthetic path sets. |
| SV-05 | First-admissible: the earliest qualifying clock is chosen; no later clock considered once entered. |
| SV-06 | Conflict: C1 waits and re-evaluates; C2 matches the SHA-256 rule on a fixed vector of (date, clock) pairs; both sides valid or one side valid for P1. |
| SV-07 | P3 run length: k = 2 and 3, run broken by any non-admissible state, no confirmation before the k-th clock, run restarts after a lapse. |
| SV-08 | P4 descriptors U, A, N on exhaustive sign tables, including zero quantiles (0 to 0, 0 to positive, positive to 0), equal values, ISD step changes, spot changes, n change for N. No logarithm or division in the decision path (static check). |
| SV-09 | EVOLUTION_UNAVAILABLE scope: P4 inadmissible at 10:00 and after a missing previous clock; P1, P2, P3 unaffected in the same inputs. |
| SV-10 | Diagnostics: attribution table for all 9 (sQ, sG) sign pairs; NSLR change classes SAMPLE_SIZE, SAME_PATHS, PARTIAL_OVERLAP, DISJOINT computed on **full path identities (historical date and historical clock)**, including cases where dates coincide but clocks differ (must not count as the same path) and cases of identical date-clock pairs with different inputDigest (integrity failure); continuity values; recovery flag. |
| SV-11 | Taxonomy: every synthetic state maps to exactly one reason in the registered priority order; P1 ignores prediction states. |
| SV-12 | Outcome classification truth table: UNSAFE from partial failure, SAFE only with all four horizons complete, UNKNOWN otherwise; boundary equality passes; exact decimal arithmetic (the V01-type float failure case must not occur). |
| SV-13 | Estimands: identities (coverage = SEY + UEY + unknown yield), bounds, adverse/favourable treatments, undefined conditional rate with no entries. |
| SV-14 | Verdict truth table: exhaustive combinations of floors, guards, adverse and favourable bounds for Type I and Type F, including tie values at the margins. |
| SV-15 | Reference resampler parity: two independent implementations (second written by a separate process from the text only) produce identical **rejection-sampled block starts** (including adversarial test vectors that force rejection and multiple attempts, and a check of exact uniformity on a small M), identical index sequences for all draws, block lengths 5 and 10, calendars of several sizes including N not divisible by b; identical order statistics and ranks 101, 9,900, 51, 9,950, 251, 9,750. |
| SV-16 | Undefined statistics: all B draws are preserved; a zero denominator in any draw makes the interval UNDEFINED and the dependent verdict INCONCLUSIVE `DEGENERATE`; full-calendar yields are never undefined; the conditional rate diagnostic does not alter a verdict. |
| SV-17 | Hash layers: `protocol_core_hash` is unchanged by any stream identity, traceability matrix, registration record or receipt; layers depend only on earlier layers (acyclic dependency graph test); the evaluator recomputes stream identities and stops on any mismatch; an amendment produces a new core hash and invalidates earlier streams and receipts. |
| SV-18 | Isolation: policy modules cannot import or read outcome artifacts (static dependency test); the evaluator joins outcomes only after a sealed decisions file exists. |
| SV-19 | Determinism: repeated runs and different process orders give byte-identical decision and result files. |
| SV-20 | Preflight behaviour: the preflight stops before scoring and cannot write result-like artifacts (see section 4). |
| SV-21 | Verdict and multiplicity: PASS (intersection, tail 1/100) and FAIL (union, tail 1/200) never both hold on property-tested synthetic draws; exhaustive truth table for Type I and Type F; comparison type is read from the registry and cannot be overridden. |
| SV-22 | Discordance: decision-discordant and outcome-discordant counts computed separately; identical outcome classes with different decision records are counted as decision-discordant only. |
| SV-24 | Exact rational quantile (Amendment 001): non-terminating Q, zero Q, equal-valued witness ties, an exact-order mismatch reported and not repaired, corrupted witness MAE, anchor or joint failing closed, a rounded `bp` never authorizing or blocking, the three availability classes of SD-STA-7, causal truncation (a later missing quantile never alters an earlier entry), and all four P4U and P4A variants. |
| SV-25 | Derived normalized records (Amendment 001): provenance and record hash, strictly earlier-date derivation, selection authorized only from the authenticated sealed forecast record (forged membership rejected), current inputDigest equal to the support digest, no quantile-only gate, agreement with an independent exact reference. |
| SV-26 | Receipt binding (Amendment 001): receipts bound to a superseded core hash are rejected. |
| SV-23 | Guard handling: UNRESOLVED and NOT_RECORDED guard statuses never evaluate as ADEQUATE; no predictor inherits another's status. |

## 2. Protocol-to-code traceability design

- Every normative clause carries an ID (`SD-*`, `SM-*`, comparison and parameter IDs). The traceability matrix has one row per clause with: clause ID, SHA-256 of the clause text, code location(s), test ID(s) from section 1 or the unit suite, independent-implementation test (yes/no), status.
- Completeness rule: authorization of S4 requires 100% of clauses mapped to code and to at least one test, and 100% of inference clauses (`SM-*`, SD-EST, verdict rules) mapped to an **independent** test (the reference resampler or an independent recomputation).
- The matrix is generated by a script from clause markers in the protocol; manual rows are not allowed. Its hash is bound by the receipt.
- A clause with no mapped code or test blocks the receipt. A code path implementing inference not mapped to a clause is flagged as unregistered and blocks the receipt.
- Any change to an inference clause after registration needs an amendment (section 5).

## 3. Authorization classes (structural versus scientific)

| Class | Receipt | May do | May not do |
|---|---|---|---|
| STRUCTURAL_INSPECTION | `STRUCTURAL_INSPECTION_RECEIPT` naming artifact identities, allowed fields and forbidden fields | Read identities, hashes, seals, schemas, row counts, join-key coverage, calendar membership, support flags that are outcome-free; verify field availability (for example the exact quantile witness fields of SD-STA-1); run the production code path up to joins and population construction | Open outcome labels for any computation; compute SAFE, UNSAFE, SEY, UEY or any outcome-dependent statistic or interval; write results; publish scientific artifacts |
| SCIENTIFIC_SCORING | `SCIENTIFIC_SCORING_RECEIPT` | Score sealed decisions against outcomes under the registered protocol | Anything outside the named protocol, variants and streams |

- A structural receipt can never authorize scoring and uses a different identifier prefix and signature. A scoring receipt requires: registered protocol approval (owner), a passed structural preflight (hash recorded), the traceability matrix (100%), the independent reference resampler parity result, the written conformance review accepted by the owner, and a registration commit that precedes the receipt (control 8).
- S3 uses a structural receipt plus an outcome-free census receipt (forecasts and geometry only). S4 and S5 each use their own scoring receipt.

## 4. Real-artifact read-only production preflight

Before any scoring authorization (S4 and S5), the production path runs against the real authorized artifacts, **stopping before outcome scoring and scientific result publication**.

Required checks:

1. Artifact identity: file hashes, seals, release lineage and inventory match the receipt; no path outside the allowed roots.
2. Schema and version compatibility with the registered contracts (IR005 prediction records, IR006 normalized records, IR010 value artifacts, C-S2 geometry census); explicit support for the five-horizon IR010 schema with UNTIL_1545 retained as diagnostic only.
3. Field availability: `n`, `J`, `m15..m120`, selected path identities, geometry `ISD` and `S`, exact rational `Q(p,h)` derived under SD-STA-1, predictor guard records.
4. Calendar and joins: exact registered calendar, ordered-date and calendar hash, per-date and per-clock coverage, no duplicates, taxonomy states reconcilable to source reason codes.
5. Population construction: full-calendar, supported and common populations from outcome-free flags only; counts reported.
6. Production runner path: decision generation, record sealing, stream-id recomputation, evaluator entry points, resource and isolation checks, receipt validation.
7. Negative checks: the evaluator refuses to run with a mismatched protocol core hash, stream registry, matrix hash or implementation commit; refuses to open an outcome artifact under a structural receipt.

Permitted outputs: identities, schemas, counts, boolean check results, and failure evidence. Forbidden outputs: any outcome-dependent value, any interval, any verdict. Failures and fixes are retained with evidence and repeated until clean; a fix that changes protocol behaviour is an amendment. The passed preflight hash is recorded in the scoring receipt. A preflight is not a scientific result.

## 5. Deviation prevention (all controls accepted, D-S15)

1. Normative text with exact method identifier (`IRACS-JDMB-1`; this protocol).
2. Traceability matrix (section 2).
3. Independent reference resampler (SV-15).
4. Receipt binds method: `protocol_core_hash`, `stream-registry` hash, matrix hash, method identifier, implementation commit.
5. Pre-execution conformance review: a written, read-only comparison of the implementation to every inference clause, accepted by the owner before the scoring receipt.
6. Amendment discipline: every change to a core document (including an S3-informed change to a coverage floor or a primary-variant designation) is a **formal protocol amendment** with its own identifier. It records the exact old and new values, states clause by clause which inferential decision rules are affected (a floor or designation change is not claimed to leave inference unchanged), produces a new `protocol_core_hash`, regenerates stream identities and the traceability matrix, and needs separate owner approval before any scoring. Silence is not approval.
7. Stop on discovery: a protocol/implementation mismatch found before scoring stops the run; found afterwards it is recorded as a deviation, the verdict labelled uncertified, and no retroactive approval is given.
8. Registration before outcome access (corrected): the protocol and registries are registered (committed, and recorded in an explicit owner `registration_record` containing `protocol_core_hash`) before the authorized research outcome access, that is before the scoring receipt and before the evaluator reads outcomes. The receipt binds `registration_hash`. Artifacts that already existed (IR010, C-S2 outputs) need not post-date registration, but no registered choice may be informed by new outcome access after registration.
9. (Added) Structural versus scientific authority separation (section 3).
10. (Added) Real-artifact production preflight (section 4).
