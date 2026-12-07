# E023 implementation record (synthetic verification only)

Design: [E023-final-design.md](../E023-final-design.md) (frozen, commit `42cbad2`). **No historical-data run, Coverage, parity,
scoring or economic read has been made.** v3 = OFFICIAL BASELINE; v25 = DEVELOPMENT BASELINE — UNVALIDATED.

## Contents

| File | What it is |
|---|---|
| `v26-*.json`, `v27-*.json`, `v28-*.json` | the 12 candidate configurations (arms B, C, D x four pricing cells) |
| `configuration-manifest.json` | exact difference from the v25 cell and SHA-256 of every file (LF bytes, as stored in git) |
| `generate_configs.py` | create-only generator of the two items above |
| `generate_oracle_vectors.py` | create-only generator of `tradeevo-app/src/test/resources/e023/pcv2-oracle-vectors.json` |
| `run_mutations.py`, `mutation-results-r2.json` | final code: 26 manual mutations, 26 killed, every source file restored byte-identically |
| `mutation-results.json` | earlier round (24 of 24 killed) on the code before the two corrections below; kept as history |

## Verification

- `./mvnw clean verify`: tradeevo-core 63 and tradeevo-app 547 tests, no failure, error or skip.
- New tests: `StrikeSelectorCreditTest`, `OdteSettingsCreditTest`, `CreditStrategyTest`, `Pcv2OracleVectorsTest`,
  `E023EngineTest`. They were written **after** the production code (not test-first); the mutation run is the evidence that
  they detect faults.
- Two gaps against revision 2 section 11 were found in the pre-commit review and corrected test-first (reporting only,
  no trading decision changes): a `CREDIT` decision with no usable SPX or VIX now records `MISSING_MARKET_DATA`
  (MD1 / MD2); a pricer that fails for the whole decision is reported as IP3, not IP2.
- Python tests under `scripts/` were not rerun: no file under `scripts/` changed.

## PCV2 compatibility (final design, section 7)

| Level | State |
|---|---|
| 1 Historical reproduction | **NOT RUN, not PASS** (historical-data run, not authorized) |
| 2 Matched-input selection | synthetic inputs only: 420 vectors; universe and pick from Track B's own `otm_grid` / `nearest` / `choose` read from git at `df5fb9b`; status from a second implementation of the specification **by the same author** as the Java code. Not run equivalence |
| 3 Common Foundation semantics (incl. IR-1) | synthetic tests with hand-derived expected values |

The cross-Track items of final design section 4 stay **UNVERIFIED**.

## Historical compatibility verification plan (needs separate authorization)

1. Rerun v3 and v25, four cells each, on the 146 valid days with the new build; require trades, decisions, facts,
   `strategyHash` and `dataHash` to equal the stored records. Engine version and commit are the expected differences.
2. Coverage for v26-v28 without reading economic results: status and reason rates, Entry Identity Reach, Lifecycle Reach,
   identical entry identity across the four cells (a difference is a G1 failure), IC2 and unresolved counts.
3. Level 1 PCV2 reproduction against the archived decisions, with PCV2 costs and status semantics.
4. Only after 1-3 pass: formal scoring under G1-G4.

## Known limitations

- MD3 covers a missing evaluation time only; a stale SPX or VIX value is reported as MD1 or MD2 (the view does not hand
  the age cause to the selector).
- A chosen side with no `FEASIBLE` spread is reported with the existing reason `INVALID_PRICE`; the real status and reason
  code are in the decision facts (`callSelectionStatus`, `putSelectionStatus` and related keys).
- `CREDIT` values every strike of the universe for both sides at every evaluation step (about 106 strikes per side), so runs
  are slower than `DELTA`. The run time on historical data has not been measured.
- How often historical quotes give `INCOMPLETE_SEARCH` (no entry) is unknown until Coverage.
- Retained: BACKUP NOT AVAILABLE; cumulative overfitting risk; shared-data statistical dependence; option pricing
  simulator limitations; observational-diagnosis limitations; A021 / A022 unchanged.
