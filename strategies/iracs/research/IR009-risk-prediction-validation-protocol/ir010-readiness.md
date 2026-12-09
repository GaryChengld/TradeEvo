# IR010 readiness review

**Package B READY_FOR_REVIEW. IR010 NOT AUTHORIZED.**

The owner accepted and closed IR009-S01, IR009-S02 and IR009 and accepted
D1–D8 and amendment 001. For B / 0.75, C1 is assessable. C2, C3 and ALL
remain INSUFFICIENT_SUPPORT. Retain the any-clock diagnostic and the
six-clock and 60/20/20 floors. The two census runs remain immutable.

## Execution freeze

The [execution configuration](../../config/ir010-execution.json) has LF
SHA-256 `50310301ff3f57de6e7840e4f9de0aeed423b39b28fc42e58802a732844440d8`.
PRIMARY B / 1.00 is primary. The essential sensitivities are PRIMARY
B / 1.25, PRIMARY B / 0.75 and DELAY5 B / 1.00. Preserve all five
models. Forecast and score SHARED only. Read OWN availability from the census
DECIDEs and generate no OWN forecasts. A / 1.25 remains
deferred. The [accepted amendment](amendment-001.md) controls the
statistics. The estimator and accepted comparisons remain unchanged.

The runner projects the frozen B conditions from the sealed census
DECIDEs without recomputing matching or opening same-day realized
support. For each session, commit the two contract prediction receipts
before reading that day's separately approved source. Release values
only after OPEN. Both census journals stay read-only. The in-process
cache retains only previously authenticated released records. Restart
authenticates the earlier records from disk, and final evaluation
rechecks the complete value and census phase links.

After every session releases, seal the full prediction ledger and
authorize the confined evaluator to receive a single condition’s
sealed forecasts and labels. Historical population acceptance uses
the pinned outcome-free support reviews. Expect 148 dates, 3,552
clocks, 142,080 SHARED forecast rows and 14,208 directional value rows
across both observation contracts. Any-clock output is descriptive.
IR010 remains NOT AUTHORIZED.

## Authorization and exact command

Use a clean reviewed `strategy/iracs` checkout in non-root Ubuntu 22.04
under WSL2. Confirm that HEAD is the exact implementation commit the
owner approves and has the frozen configuration hash above.

The following template command reads repository documentation and
configuration only. It produces a canonical draft with status
`OWNER_AUTHORIZATION_REQUIRED`.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=strategies/iracs/src/python \
python3 strategies/iracs/tools/ir010.py --receipt-template "$(git rev-parse HEAD)"
```

The template binds task IR010, run IR010-001, scope
`IR010-PINNED-UNDERLYING-RISK-ONLY-0.1`, the exact authorized commit,
configuration, base protocol, criteria, amendment, source manifest,
approved source root, native artifact root, and both census seals.
Only a separate owner decision may change the draft status to
`OWNER_AUTHORIZED`. Provision the exact canonical JSON as
`/home/gary/iracs-data/authorization/IR010-001.json` with mode 0600.
Supply its independently trusted SHA-256. No historical receipt has
been issued or installed during readiness.

Once separately authorized, use this exact command. A safe resume uses
the same checkout, private receipt and run ID.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=strategies/iracs/src/python \
python3 strategies/iracs/tools/ir010.py \
  --authorization-sha256 "${IRACS_OWNER_IR010_SHA256:?owner receipt hash required}"
```

The run writes only under `/home/gary/iracs-data/runs/IR010-001`.
Stop if either census identity, source identity, support population, or
operational integrity check differs. Preserve evidence for owner review.

## Synthetic evidence

The 128-session fixture has 3,072 scheduled clocks and complete synthetic
support for both contracts. The sealed fixture includes confined matching
witnesses before and after the B pool floor. Its synthetic all-model common
population has 68 dates and 1,564 clocks in each frozen condition, including
34 July–September and 31 October–November dates. It therefore exercises both
bootstrap lengths and calibrated verdicts above the support floors.

The rehearsal first injected an interruption before current values could
open and then was deliberately interrupted after 54 releases per contract
to test the authenticated cache and restart. The earlier releases were
reused. The independent oracle reproduced support counts, equal-date/equal
cell scores, bootstrap bounds and degeneracy accounting, all eight cells
per level, P90 calibration, verdicts and sensitivity labels for each
condition. Numerical diagnostics used a 2e-12 absolute and relative
tolerance. Operational statuses and counts matched exactly. Stationary
fixture comparisons C1–C3 yielded FAIL/NO_PRACTICAL_BENEFIT; C4 was
descriptive. These are synthetic checks.

The initial rehearsal included synthetic OWN quantiles. Final integration
projects SHARED forecasts only and derives OWN availability directly from
the sealed census. The output risk boundary is stricter and the accepted
statistical protocol is unchanged. No historical forecasting was performed.

The 44-test Python suite passed with WSL2 isolation enabled. The pinned
outcome-free support receipts matched all four conditions; modified counts
failed validation. The synthetic oracle and receipt work do not grant
historical execution authority.

The rehearsal seal is
`303b5ad1817e7d9da320f4e61ad17b3045f05fe3acf9caf809f5ba5e087c9ad3`
and its independently reproduced report is
`7c7cbd0d395734ee0574fb81c343ebbf0cad19ed542a8dbc3a4379e9e29a0eef`.
The final SHARED-only rehearsal generated 122,880 forecast rows and
12,288 directional value rows. Its prediction seal is
`87737e462860691827f3a3facf6cff1aea740df852d47c212051f50f678d576e`.
Every retained forecast and every value row matched the independently
verified rehearsal byte-for-byte. The census seals were identical and
the final ledger contained zero OWN forecasts. The projection proof
SHA-256 is
`8e68639d7433ef060ab15437afe4f766f10177c8b33f493d42261e1f9ea7c408`.
Independent census-only availability diagnostics also matched exactly
(`367323b6d5a1370708919244a7941647ac1002ba806fa5aae88a005a81ec5ab9`).
The final replay's live PRIMARY B / 1.00 evaluator envelope was identical
apart from the newly sealed prediction identity. The duplicate scorer
was stopped after these equivalence checks. The complete four-condition
statistical reproduction is the first rehearsal's report. The second
rehearsal verifies the final release chain and SHARED-only projection.
Its scoring-verification receipt SHA-256 is
`babaafc6cf43ed70008b03e625df41f79c7a98a8a8aff3ac8053d455c540e08e`.
Native evidence is under `/home/gary/iracs-data/work/ir010-synthetic-integration-001`
and `/home/gary/iracs-data/work/ir010-synthetic-integration-002`.

For an independent invented-only rerun in reviewed WSL2, use a fresh
directory under the private native work root.

```sh
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=strategies/iracs/src/python:strategies/iracs/tools
synthetic_run=/home/gary/iracs-data/work/ir010-synthetic-reproduction
python3 strategies/iracs/tools/synthetic_ir010.py "$synthetic_run"
python3 strategies/iracs/tools/verify_ir010_statistics.py "$synthetic_run"
```
