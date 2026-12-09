# Package B implementation checklist

**NOT AUTHORIZED.** Underlying risk validation infrastructure for a later IR010. Reuse the accepted Package A foundation (`src/python/iracs`: calendar, data validator, features, matching, release ledger, canonical artifacts, role access, sandbox). Do not redesign the matching engine. Active research artifacts live on persistent native WSL2/Linux storage in new run directories; the IR009-S01 artifacts stay immutable and read-only. A Windows archive is made only after verification.

Each item needs synthetic tests with decoy values, independent hash reproduction and owner review before any historical run.

| # | Component | Requirement | Verification |
|---|---|---|---|
| B1 | Joint MAE label builder (L2-VALUES) | One joint path record per (date, clock, direction) with horizons 15/30/60/120 and the separate 15:45 diagnostic. IR004 definitions: anchor close S_T, exact future bars, MAE ≥ 0, intrabar order unknown. COMPLETE / PARTIAL / UNKNOWN / NOT_APPLICABLE states, `observedMae` kept, no repair. Exact decimals; bp value computed once per the IR005 binary64 contract. Same path identity across both sides and all horizons | monotonicity over horizons; PARTIAL never used as exact; fixtures for gaps, early close, ties at 0 |
| B2 | Risk-value isolation | Values live in a separate artifact class and identity from L1 and L2-SUPPORT. Only the estimator role may read values of sessions strictly before the current date (after their RELEASE). Only the evaluation role may read the current date's values and only after that DECIDE seals. Decoy values for current and future dates must be unreadable by the OS-enforced role | denied-read tests; process-level isolation (Landlock/seccomp) reused from Package A |
| B3 | Historical quantile estimator | Reuse the Package A selection (60 / 30 / 30, limit 1.00, ±15 min, one clock per date). Quantiles at ranks `(p(n+1)+99)//100` of the selected paths' bp values per side and horizon; rank > n gives an unsupported flag, no interpolation. REF-ALL with its actual n. Record selected neighbour identity at each rank. Monotone in p and in horizon; ERROR otherwise. 15:45 diagnostic separate and null unless all neighbours are complete | rank fixtures n = 30 (16/25/28), n = 40 (21/33/37); ties; zero values |
| B4 | Prior-session value release | RELEASE(D) appends D's complete joint paths to the value history only after OPEN(D); earlier phases immutable; compare-and-set to the ledger tip; DECIDE reuse after restart; no same-day or future values in any history view | prefix-stability test (early prediction unchanged when later data are added); release-chain tests |
| B5 | Sealed predictions | One record per (date, clock, side, model, pool, contract, versions) with quantiles, n, comparable dates, neighbour identities, status/reason and input digest. Sealed with the DECIDE receipt before the date's outcome opens. Every scheduled key present, with UNKNOWN reasons | key completeness; hash reproduction; byte-identical restart |
| B6 | Evaluation and reporting | Frozen evaluator implementing the [protocol](validation-protocol.md) exactly: populations P0–P5, pinball in bp and points, equal-date aggregation, Z_d, θ, block bootstrap with the deterministic stream, Bonferroni bounds, calibration status, coverage (strict, inclusive, exact cross-multiplication), exceedance, directional separation, incomplete-path bounds, period and cohort splits, verdicts. Deterministic report with all denominators and every UNKNOWN | hand-computed synthetic fixtures; zero-loss and zero-reference cases; paired-key identity checks |
| B7 | Independent reproduction | A second implementation (new code, shared specification only) reproduces the label hashes, sealed predictions and the verdict table. Disagreement blocks the run | independent hashes match |
| B8 | Python/Java operational parity | Python is the research system; Java must agree **exactly** on the operational path: status and reason, selected paths and order, ranks, quantile values (binary64 identity), ERROR states. Evaluation statistics stay Python-only | Java 17 and 25 on synthetic fixtures, including ties, ranks, zero scale, absent values |

## Run order for IR010 (if authorized)

1. Owner authorizes Package B build and the exact IR009 protocol hashes.
2. Synthetic verification of B1–B8, then owner review.
3. Optional value-free DELAY5 support census (D5) before S3.
4. Historical run: Stage 1 walk-forward under the DECIDE → OPEN → RELEASE chain, then Stage 2 frozen evaluation.
5. Report every verdict, including FAIL and INCONCLUSIVE; no rerun to alter a result.

Separate authorizations are required for the build, for any historical access to values and for the run. Package C (ADR, NSLR, pricing, economics) is separate.
