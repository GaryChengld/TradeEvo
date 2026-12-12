# IR011-S3-C supplemental owner authorization (selected-path compatibility repair)

- Authorized by: Gary Cheng (owner), Project Owner
- Method: Explicit Owner Written Approval (bounded continuation of the S3-C authorization)
- Signature: null
- Approval time: NOT SUPPLIED with this supplement. None is recorded or invented. The original S3-C authorization time
  (2026-12-11T19:00:01Z, see owner-authorization-s3-c.md) is the only authorization timestamp the receipt carries.
- Recorded verbatim below by Claude Sonnet 5.5.

# IRACS — S3-C Selected-Path Compatibility Repair

Starting commit:
33ad303086f39ede04d025102c65b5a194243a84

Owner: Gary Cheng
Authority: Project Owner

I approve the proposed digest-or-side adapter
fix, subject to the requirements below.

This is a bounded continuation of the existing
S3-C authorization.

## 1. Decision

Approve mechanical compatibility with both
sealed selected-path identity representations:

A. [historical_date, integer_minute, side]

B. [historical_date, integer_minute, inputDigest]

Do not perform a separate unrestricted scan
of all 148 forecast files.

Collect representation counts during the
authorized chronological census.

Do not bypass any tool permission restriction.

## 2. Identity validation

For representation A:

- Validate the registered side-label semantics.
- Obtain inputDigest from the authenticated
  historical support record.

For representation B:

- Require a valid lowercase SHA-256 digest.
- Require exact equality with inputDigest
  from the authenticated historical support
  record for that date and clock.

Reject all other representations.

Preserve original sealed triples.

Normalize both representations into the same
registered internal historical path identity.

Do not substitute, reorder or regenerate
selected paths.

Do not change n.

Validate duplicates after normalization.

Apply the same rules to quantile witness paths.

Preserve witness membership, rank, MAE, anchor,
joint identity and exact-order validation.

Any identity mismatch fails closed.

## 3. Scientific boundary

This is a source-schema compatibility repair.

No scientific rule changes are authorized.

Preserve Amendment 001, all 26 variants,
risk limits, admission gates, population rules,
release rules and statistical parameters.

No protocol amendment is authorized.

## 4. Targeted verification

Add tests for:

- Valid side representation.
- Valid digest representation.
- Incorrect digest rejection.
- Mixed valid representations.
- Invalid third-field rejection.
- Quantile witness digest mismatch.
- Duplicate normalized identities.
- Equivalent decisions from both representations.
- Preservation of original source identities.

Run targeted tests and relevant regressions.

Repeat the isolation probe against the new
implementation commit.

Do not redesign the existing chronological
worker architecture.

## 5. Aborted attempts

Preserve both earlier aborted attempts.

Record attempt 1 as an environment/commit
guard interruption.

Record attempt 2 as:

ABORTED_SOURCE_SCHEMA_COMPATIBILITY

Retain its failure evidence and partial
access audit records.

Do not treat partial outputs as completed
scientific or census evidence.

Do not retroactively certify either attempt.

## 6. Fresh execution

Commit and push the bounded repair.

Regenerate affected implementation bindings,
preflight evidence and receipt identities.

Bind the existing owner authorization and
this supplemental approval.

Preserve the actual authorization timestamps.
Do not invent a new approval timestamp.

If a separately required timestamp cannot
be obtained from trusted metadata, ask the
owner rather than fabricating it.

Do not reuse a receipt bound to the old
implementation commit.

After all required checks pass, execute one
fresh census from the first registered date.

Use a new run identity and output directory.

Do not resume or merge partial decisions
from the aborted attempt.

## 7. Reporting

In addition to the previously required
S3-C deliverables, report:

- Side-form selected-path counts.
- Digest-form selected-path counts.
- Dates using each representation.
- Mixed-representation counts.
- Digest equality verification results.
- Quantile witness representation counts.
- Both aborted attempt dispositions.

Preserve the complete access audit evidence.

## 8. Restrictions

All previous S3-C restrictions remain binding.

No current-date or future-date value access.
No scientific scoring.
No SAFE, UNSAFE, SEY or UEY.
No bootstrap, matching, repricing or backtest.
No parameter tuning.
No new policy variants.
No S4 execution.

Commit and push the authorized repair and
final census evidence to strategy/iracs.

Verify remote HEAD equals local HEAD.
Report actual worktree status.

STOP at S3_C_READY_FOR_REVIEW.

END OF SUPPLEMENTAL AUTHORIZATION.
