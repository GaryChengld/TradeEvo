# M017 report tables: independent verification record

**Result: FORMAL OUTPUT REPRODUCED; ONE KNOWN FAIL-CLOSED DEFECT ACCEPTED** (user, 2026-12-05, Option 1). This is
not an "all tests passed" result.

## Scope

Two different things were verified, and they are reported apart:

| Verification | What it shows | Result |
|---|---|---|
| **Formal research verification** | The recorded report script, run on the unmodified formal score file, reproduces the recorded report tables byte for byte | **PASS** |
| **Synthetic invalid-input verification** | The report script's guards stop on inputs that break the A/B and provenance assumptions | **17 of 18 PASS; 1 FAIL** (uncontrolled stop) |

The integrity of the formal research outputs is accepted. Correct handling of every invalid input is **not** claimed.

## Method

- Script: `score-724e876-report-tables-verification.py`, sha256
  `6e7e8d33ec0006fb45c129c7f187b9dc27ffaed2759c7aa87c61f16ac88bf638`. Run on 2026-12-05. A first version stopped at
  case m_outside_held, because the harness itself did not catch the report script's TypeError. The harness was then
  changed to record such stops as UNCONTROLLED (that change only) and run once more; the table below is that run.
- It imports the recorded `score-724e876-report-tables.py` unchanged and reads the formal score file read-only.
- Every synthetic input and every output is written to a system temporary directory that is deleted after the run.
- For the synthetic copies only, the module's in-memory score pin is set to the copy's own SHA-256 so that the run
  reaches the A/B checks. The pin itself is tested with the recorded value (case "pin").
- A case passes only if the run stops through the script's own controlled check, with the expected message, and
  writes no output. An unhandled exception is recorded as UNCONTROLLED and counts as a failure.

## Cases

| Case | Expected | Observed | Status |
|---|---|---|---|
| control: formal score, unmodified | completes, identical bytes | completed; output sha256 `ed0a921f…`, identical to the recorded tables | PASS |
| pin: modified copy, recorded pin | stops at the SHA-256 check | "the score file differs from the recorded scoring output: stops" | PASS |
| create-only: output file exists | stops, file unchanged | "… exists: create-only"; file unchanged | PASS |
| m_net: B net P&L + 0.01 on one 1-1 trade | stops, no output | "A/B material difference: stops" | PASS |
| m_net_tiny: B net P&L + 1e-7 (1.0-0.6) | stops, no output | same | PASS |
| m_time: B trigger 15:05 instead of 15:00 (0.6-0.6) | stops, no output | same | PASS |
| m_b_missing: B not executed where A is (1-1) | stops, no output | same | PASS |
| m_a_missing: A not executed where B is (1.0-0.6) | stops, no output | same | PASS |
| **m_outside_held: A and B executed on a CLOSED_BEFORE_1500 trade (1-1)** | stops, no output, explicit group message | **UNCONTROLLED TypeError: 'NoneType' object is not subscriptable**; no output written | **FAIL** |
| m_a_not_1500_fill: A and B net both + 0.5 (A no longer at the 15:00 estimated fill) | stops, no output | "A/B material difference: stops" | PASS |
| m_metrics: B reference net P&L metric + 1 (1-1) | stops, no output | same | PASS |
| m_paired: B development paired mean 0.01 (0.6-1.0) | stops, no output | same | PASS |
| m_benefit: B profit sacrifice + 1 (1.0-0.6) | stops, no output | same | PASS |
| m_early: B early-exit count − 1 (1-1) | stops, no output | same | PASS |
| m_bminusa: B − A reference mean −0.01 (0.6-0.6) | stops, no output | same | PASS |
| m_bminusa_ci: B − A interval [0, 0.02] (1-1) | stops, no output | same | PASS |
| m_population: B net P&L in a population + 1 (1-1) | stops, no output | same | PASS |
| m_means: B's D + 0.01 (1.0-0.6) | stops, no output | same | PASS |
| m_trade_count: one trade removed (0.6-1.0) | stops, no output | same | PASS |

## Known defect (accepted, not fixed)

- **Root cause:** the report script's per-trade loop reads `state1500.estPnl` (A's net against the 15:00 estimated
  net) **before** it checks whether the trade belongs to HELD_PAST_1500. A trade outside that group has no 15:00
  state (`state1500` is None), so the read raises an unhandled TypeError. This is an error-handling order defect in
  the report verification code, not a display issue.
- **Expected behaviour:** check the trade's group first, then that the group's 15:00 state exists, then compare the
  values; stop with an explicit, controlled message.
- **Actual behaviour:** the program stops on an unexpected exception and writes no report output.
- **Impact:**
  - the error message does not state the input violation;
  - the intended explicit group check does not run;
  - the program still fails closed: no report file, and so no wrong report file, is produced;
  - the formal scoring and the economic classification are not affected;
  - the formal report tables are reproduced byte for byte (case "control").
- **Why the formal tables are not affected:** this invalid case does not occur in the formal research inputs, and the
  upstream coverage and scoring logic checks confirmed the formal trade groups (four groups = 111 per cell; A and B
  executed only on HELD_PAST_1500 trades). This does not mean such an input can never occur.
- **Decision (user, 2026-12-05):** record the defect without fixing it. `score-724e876-report-tables.py` (sha256
  `5dc0dbb8…`) and its output (`ed0a921f…`) are kept byte for byte. Any future reuse of this logic fixes the order in a
  new implementation, with a synthetic test for this case (lessons learned).

## Formal files (unchanged by the verification)

Checked by full SHA-256 before and after the run:

| File | SHA-256 |
|---|---|
| `score-724e876.json` | `df2a6303d70b7fdd7c3dcd38186c95d7e37dafed0adcb6e3a8170fd7eb191d89` |
| `score-724e876-report-tables.py` | `5dc0dbb8bf6f9e59975f7268a6ffbacaa536853926f845b25e8d7708d6d5027e` |
| `score-724e876-report-tables.md` | `ed0a921f7d659c892eda2c27f11cf8d30de59d67941423df53c065dafb840cc3` |
