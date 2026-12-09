# IR008-A historical execution readiness review

The owner accepted the core implementation and reported synthetic tests at `fe2f513f2cea4cd30108a48be17bb634ab5913bc`. IR008-A remains open. This follow-up adds execution readiness evidence to the [original report](report.md) and [original tests](test-report.md).

## Corrections

- The coordinator delegates all matrix execution to the WSL-confined matching worker. It verifies the content-addressed L1 and L2-SUPPORT artifacts before provisioning. The worker checks the authenticated envelope, validates the date spine and exact schema, and has no current-session future support in its input.
- Each RELEASE binds the calendar and observation contract, the feature specification and representation, effective config, parent release, exact L1 and L2-SUPPORT artifact identities. The configuration identity is calculated from the actual validated settings, including comparison families and unchanged R2 SHARED requirement. A changed configuration is rejected.
- DECIDE binds the actual immutable 24-row availability artifact and verifies its manifest, hash, clock keys, controls and agreement with sealed L1. OPEN refuses a missing or damaged DECIDE. Restart verifies and returns the existing DECIDE without re-running matching. Conflicting retries preserve the winning phase and create an immutable conflict receipt. Clean interruptions were exercised at all four phase boundaries; an injected DECIDE publication failure was resumed without an early OPEN.
- Support summaries retain all scheduled dates and clocks, selection support and count distributions, unknown/error reasons, selected total/market distances, opening-history coverage, chronological coverage and SHARED/OWN. Current-session realized joint support is shown separately. The aggregate compares all models, R0–REF, R1–R0 and R2–R1. SHARED means R2-qualified historical candidates in all groups.

## Numerical contract

The earlier implementation computed the exact rational basis-point result and then converted it to binary64. This version restores the approved binary64 operation order: divide point value by spot, then multiply by 10000. Exact decimal differences are still formed before conversion. In a synthetic example with spot 1001 and widths 9, 10 and 11, the previous arithmetic placed the R0 market distance just below the 1.00 limit. The approved order placed it just above the limit. With 60 historical dates the result changed from SUPPORTED to UNKNOWN, demonstrating that distances, order and selected identities can differ. The versioned representation identifier is part of the newly sealed configuration. Both languages agree on the checked fixtures.

## Regression evidence

- 24 synthetic tests passed on WSL2, including the negative historical authorization gate, exact numerical boundary, artifact corruption and scope/identity conflicts, same-day support exclusion and recorded denied reads.
- 140 Python/Java operational parity cases passed: 102 matching, 9 support, 28 raw-prefix/feature-availability and 1 reference digest fixture. This includes configuration limits, selected identities and order, exact reasons and outcomes. No Java production integration.
- Restricted matching denied eight content-decoy paths, their symlink alias, subprocess execution and socket creation. The permitted worker produced the entire 24-mark matrix. Unauthorized read tests used invented decoys only.
- The first attempted integration start failed before any session due to Python 3.10 tuple-subscript syntax. The corrected syntax was covered by the two full runs. All test channels were synthetic or published metadata only.


## Full-length integration and independent reproduction

Two separate WSL processes started in empty synthetic roots: /tmp/iracs-readiness-20261209-b and /tmp/iracs-readiness-20261209-replica. Each ran 103 invented dates, 2,472 scheduled clocks and 222,480 matching decisions through SEAL, restricted DECIDE, restricted OPEN and RELEASE. All nine fixed settings ran for every model and both pools. 76,626 of the synthetic decisions had matching support. The first supported clock was 10:00 ET on the synthetic date 2000-02-12. Each model reached supported clocks under the configured population floors. All-model common support under B / 1.00 was 854 clocks across 41 dates in each pool. The C / 1.00 all-model comparison also reached supported matching. These counts characterize the fixture only.

The runs exhibited initial insufficient history, missing features, incomplete opening and historical support, insufficient comparable dates, supported zero-scale comparisons, out-of-range inputs, different selections across models, and exact inclusive distance equality (R0 OWN A / 1.00 at 10:05 on invented date 2000-02-22). Same-day support modification preserved the DECIDE identity in the paired regression and changed the later release. The full run also observed supported matching on marks whose realized current support was incomplete.

Both summaries share SHA-256 a5a6d93221ff2fd4cc691bcb101c5db0fe849a3c752995e565b67f5d2206fb63 and final RELEASE 3233cdd43b77702097a3e1dc190d9c22a685f1d8824bc9f47443f99150233625. A relative-path and byte-hash comparison matched all 1,442 published files. The inventory SHA-256 is 683005e903418f27036e2b523c73b4de96be30fba133869d7d21d6cf841c2ed1.

Wall times were 525.64 and 521.35 seconds with overlapping execution. Peak process/child RSS high-water readings were 274,896 and 277,384 KiB. Each run produced 506,536,305 published bytes and 1,250,729,713 workspace bytes including retained worker staging. These figures are synthetic measurements, not a historical benchmark.

Measured runtime: Ubuntu 22.04.3 LTS, kernel 6.6.87.2-microsoft-standard-WSL2, Python 3.10.12, tzdata 2026e, UID/GID 1000, Landlock ABI 3, libseccomp.so.2. JDK 17 and 25 independently passed the fixture parity command.

Run reproduction using a new private Linux scratch directory for each run:

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=strategies/iracs/src/python python3 strategies/iracs/tools/synthetic_census.py /tmp/iracs-synthetic-new-run

## Disposition

READY_FOR_AUTHORIZATION. Review this result and the actual runtime and storage permissions, then separately authorize source-byte verification and IR009-S01 against the pinned historical inputs. The published source metadata supplies all 148 expected digests; current file bytes and directory access remain unverified by design. IR008-A stays open for human closing review. IR009-S01 remains NOT AUTHORIZED FOR EXECUTION.

## Historical boundary

See [historical runtime](historical-runtime.md) for the approved environment, pinned source/config artifacts, operator command and approval gate. No historical raw data, archive values, MAE, predictions, census, pricing or backtests were accessed or run. No changes to main, the existing pricer, Track A or Track B. Package B and Package C were not started.
