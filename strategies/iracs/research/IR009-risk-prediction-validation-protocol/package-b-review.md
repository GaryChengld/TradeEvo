# IR009-B synthetic implementation review

The authorized scope is synthetic Package B only. IR010 remains NOT
AUTHORIZED. Existing IR009-S01 artifacts and all original IR009 documents
are preserved. The value-free [support review](support-review.md) is the
separate empirical feasibility evidence.

| Checklist | Implementation and verification boundary |
|---|---|
| B1 | `risk_values.py` projects separate CCS and PCS records on the exact future slot grid. Both sides share the joint identifier. Complete MAE and observed partial lower bounds stay distinct. |
| B2 | Package A's Landlock/seccomp runner provisions a specific authenticated input file. `value_worker.py` receives only the selected earlier paths. Support has the original value-free schema. Current, future and archive decoys are denied by the OS. |
| B3 | Rank selection consumes the Package A DECIDE selection without re-ranking neighbors by values or changing matching. Ranks use actual n, including REF-ALL. A stable sort retains matching order at equal binary64 MAE bp. |
| B4 | `value_release.py` binds values to authenticated support and the prior value RELEASE chain. Matching and quantile estimates precede support OPEN. A restart verifies committed prediction and value artifacts. |
| B5 | Content-addressed predictions carry every clock/side/model/pool key with selections, rank witnesses and statuses. Prediction DECIDE first checks the sealed matching identity. |
| B6 | `evaluation.py` and the confined evaluation worker implement equal-clock within-date losses, equal-date/equal-cell scores, reproducible date-block intervals, support gates, exact coverage, exceedance and tail diagnostics. |
| B7 | `synthetic_value_walk.py` exercises the walk-forward on invented dated sessions. `verify_synthetic_values.py` reconstructs label and forecast artifacts independently from the invented observations and sealed Package A selections. |
| B8 | `synthetic_value_parity.py` and the Java test oracle compare directional status/magnitude, unsupported and incomplete paths, binary64 quantiles, ranks and stable tie identities. The existing Package A parity still governs neighbor identity and order. |

Package B adds no historical entry point. All value-path execution in this
review uses invented input and private native WSL2 ext4 scratch. DELAY5 uses
the separate reviewed support-only pipeline and has no dependency on these
value modules.

## Verification disposition

**READY_FOR_REVIEW (synthetic only).** All 42 Python synthetic regressions
passed, including isolated value-envelope rejection and inherited access
tests. Java 17 and Java 25 each passed the 142 inherited cases and 55 new
value cases. The byte-level value-parity witness SHA-256 was
`830a7583c9e9f47af7bad1ba9f36c6bb8ba38520420f8b92c6cbf29dd545255b` on both.

Two 66-session isolated walks on invented data produced the same support
tip and value tip `789575fef461db83eb11ac6294daa4d98c18bd99109867ed01e68a7d21763f26`.
Each produced 1,232 supported side/model/pool H120 P90 cells over six dates
with some quantiles. An independent implementation reconstructed and hash
checked all 66 label and 66 forecast artifacts in each walk. The C1 walk
was INCONCLUSIVE on date support. Separate invented evaluation fixtures
produced PASS (60 dates, +80% loss reduction), FAIL/HARM (60 dates,
−400%) and INCONCLUSIVE (59 dates). These are constructed checks.

The first walk preceded the expanded diagnostic report. The final report
was reproduced byte-for-byte in a new confined process at
`ed831f49a4ee78080c26fec9d9b0a3ef4ebc13ee052dee42ff1776e13d1f0b47`.
The independent verifier initially hashed a single row instead of the
canonical result array. The corrected verifier passed both walks. The
restart audit rechecked the last six DECIDE/OPEN/RELEASE sets, rejected
altered DECIDE input and reused committed OPEN without rebuilding values.

Native evidence resides in `/home/gary/iracs-data/work/ir009-package-b-synthetic-001`,
`/home/gary/iracs-data/work/ir009-package-b-synthetic-002` and
`/home/gary/iracs-data/work/ir009-package-b-independent-evaluator-001`.
For synthetic-only reproduction, set `PYTHONDONTWRITEBYTECODE=1` and
`PYTHONPATH=strategies/iracs/src/python:strategies/iracs/tools` in reviewed
WSL2. Run `synthetic_value_walk.py` with a fresh private native path then
run `verify_synthetic_values.py` against that path. Set
`IRACS_ISOLATION_TEST=1` for synthetic unittest discovery. Java parity
uses the test-only oracle with an explicitly chosen JDK.

## Proposed IR010 freeze and authorization

1. Resolve the B / 0.75 support disposition before closing IR009. Preserve
   essential sensitivities that lack support as INSUFFICIENT_SUPPORT. Do not
   modify thresholds, add dates or replace the primary condition.
2. Freeze the base IR009 protocol, [amendment](amendment-001.md), evaluation
   and estimation code and role hashes, support receipts, exact source
   manifest, approved dates, runtime, run identity and all conditions.
   Keep PRIMARY B / 1.00 SHARED as primary and OWN for availability only.
3. Authorize sources and values explicitly for the new IR010 run. Isolate
   the historical data before the first prediction. Generate each session's
   values only after its prediction DECIDE seal, then OPEN and RELEASE in
   order. Estimation admits only earlier released paths selected by the
   matching ledger. Keep L2-SUPPORT and L2-VALUES under different identities.
4. Publish the sealed walk-forward ledger before opening the evaluation
   role. Verify the complete prediction/value join and evaluate C1–C3 with
   Bonferroni; C4 is descriptive. Apply the fixed B / 1.25, B / 0.75 and
   DELAY5 sensitivity scope. Defer A / 1.25. Include fixed block-ten,
   any-clock and points-unit analyses under the original limitations.
5. Report each family and condition with support, scope restrictions and
   every PASS, FAIL and INCONCLUSIVE. No pricing, options, strategy or
   confirmation-data work is part of the proposed underlying study.

An IR010 authorization must be issued separately. This review covers the
synthetic dependency and does not evaluate historical prediction usefulness.
