# IR011-S2 Final SM-16 Verification (supplement to delta-audit-001)

Status: FINAL_S2_VERIFICATION_READY_FOR_REVIEW. S2 is not closed here and S3 is not authorized.
Pinned implementation: `4ebc55d0fcbe89be306d6f04b58e2e9b845d57de` (production and test sources are identical to it; nothing under `src/` or `tests/` was changed).
All data is invented. The fixture is branch-coverage evidence only, not trading performance.

## Clause under test

SM-16: the block-10 sensitivity uses its own `stream_id` and cannot change a verdict. A verdict that depends on the block length is reported as `BLOCK_SENSITIVE` beside the primary verdict.
The delta audit kept SM-16 PARTIALLY_VERIFIED because no end-to-end fixture had produced unequal verdicts.

## Fixture (invented)

- Registered primary comparison PCMP5 (V03 versus V01, Type F). 60 dates from 2026-04-01 to 2026-05-30.
- V01 (fixed 10:00 entry) enters every date. Over the last 26 dates its outcome is UNSAFE (one contiguous episode). V03 (first-admissible, R0) abstains on 23 of those dates and enters SAFE on three. Earlier dates are mixed and identical between the policies (codes in `sm16_fixture.py` and `results.json`).
- Realised as full predictor states for all clocks, sides and models plus an outcome tape, then run through the unmodified `run_synthetic`. Guards are the registered statuses (R0 ADEQUATE, REF UNRESOLVED, REF-ALL NOT_RECORDED).
- Support floors and guards: no failure reason in either block (`all_failures` empty). Decision-discordant dates 60 (floor 15), outcome-discordant dates 26 (floor 10).
- Registered parameters are untouched: 10,000 draws per block length, blocks 5 and 10, ranks 1/100 and 1/200, Type F margins -0.02 and -0.03.
- The date-level pattern was chosen with the independent verifier's integer code (a structured random search of 280 candidate patterns, 8 of which gave unequal verdicts). Selecting a pattern to exercise a branch is the purpose of this fixture.

## Production results (real `evaluate_comparison`, real `run_synthetic` flag code)

| | Block 5 (primary, FULL) | Block 10 (sensitivity, FULL_BLOCK10_SENSITIVITY) |
|---|---|---|
| stream_id | `0fb12e2f...b77046b` | `3697bef4...fbc5` |
| draws | 10,000 | 10,000 |
| dUEY adverse interval at 1/100 | [-3/4, -7/60] | [-17/20, 0] |
| dSEY adverse interval at 1/100 | [0, 7/60] | [0, 1/12] |
| Type F PASS test | UB -7/60 ≤ -1/50 and LB 0 ≥ -3/100: met | UB 0 > -1/50: not met |
| FAIL test (1/200 favourable bounds) | not met | not met (UB dSEY fav 1/10, LB dUEY fav -11/12) |
| Verdict | PASS | INCONCLUSIVE, reason PRECISION |

`run_synthetic` reported `block10_sensitivity = BLOCK_SENSITIVE`. The primary verdict stays PASS and equals the value the real `evaluate_comparison` returned before the flag was added. The block-10 result carries no flag of its own.
Full-precision values: `evidence/sm16-pcmp5-extract.json`. Full result SHA-256 `efbf5a92d14c4beae69af529e97ac184326acb1a9348597c55ffe8eba864a3a6` (123 MB, not stored); a second run reproduced it byte for byte.

## How production was exercised in bounded time

`run_sm16_production.py` calls the unmodified `seqdecision_engine.run_synthetic`. In that process only, the module name `evaluate_comparison` is wrapped: calls for PCMP5 (block 5 and block 10) go to the real function unchanged and are logged. Every other comparison (about 100 secondaries, side runs, SCMP13 and SCMP14) returns an inert placeholder with status `NOT_RUN_SM16_BOUNDED`. No production file was edited. Run time 43 s.

## Independent verification

`verify_sm16.py` runs `tests/verify_ir011_synthetic_result.py` and `reference_jdmb.py` in a separate process (they import no `iracs` module). It recomputed both streams and matched them to the receipt registry, regenerated 20,000 draws, recomputed the intervals and both verdicts, and rechecked the decision seal, joins, support flags, estimands and availability decompositions. Status PASS. Its own verdicts (PASS, INCONCLUSIVE) give BLOCK_SENSITIVE, which agrees with the production report. The verifier's built-in flag check runs only when every comparison is recomputed, so `verify_sm16.check_flag` derives the flag from the verifier's verdicts, and a test shows a wrong or missing reported flag is rejected.

## Executable test

`test_sm16_block_sensitive.py`: 8 tests, OK (`evidence/test-output.txt`). They cover the fixture and registered parameters, stream identities and draw counts, unequal verdicts with floors met, the interval endpoints against the registered margins, the production BLOCK_SENSITIVE report with an unchanged primary verdict, the separate-process verifier, six corruptions the verifier rejects (verdicts, endpoints, stream id, index digest) and wrong-flag detection.
Run: `SM16_ARTIFACTS=<dir> python -I -B -X utf8 test_sm16_block_sensitive.py` (without the variable it regenerates the artifacts, about 2 minutes in total).

## Remaining limitations

1. One comparison (PCMP5, Type F) and one direction (PASS versus INCONCLUSIVE) ran end to end. Other directions (for example FAIL versus PASS) and Type I are covered only by the delta audit's expression probe.
2. Non-PCMP5 comparisons were not run in the bounded run; their entries in the result file are placeholders and the full run is not repeated here (per the task).
3. The independent verifier does not recompute policy decisions from predictor states; Audit 001 probe A-POL remains the evidence for that.
4. The pattern is designed, so the block sensitivity shown here says nothing about how often real data would produce it.

## Recommended disposition

SM-16: PARTIALLY_VERIFIED to CONFORMANT for the S2 synthetic implementation, if the reviewer accepts limits 1 to 4. SD-SCO-3: CONFORMANT as independently verified by the delta audit (recorded in `clause-matrix-supplement.json`; not re-verified here). No other requirement is newly verified. The open non-blocker units from the delta audit (SD-SCO-2, SM-19, VT-2, VT-5a), AF-12 and the 12 registered deferrals are unchanged. The S2 closure and S3 decisions remain with the reviewer.

## Files

`sm16_fixture.py`, `run_sm16_production.py`, `verify_sm16.py`, `test_sm16_block_sensitive.py`, `results.json`, `clause-matrix-supplement.json`, `evidence/`, `hashes.sha256`.
