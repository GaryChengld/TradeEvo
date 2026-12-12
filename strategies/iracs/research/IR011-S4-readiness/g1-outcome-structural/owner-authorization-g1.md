# G1 owner authorization: structural inspection of the registered outcome artifacts

Registered before any outcome artifact is accessed. Source: the Project Owner's task statement "Complete IR011-S4 readiness for
independent audit" (baseline commit `216c50434bcf7782a332ae74a7026b830bc1e611`), owner decisions 1 to 4 and the constraints, recorded in substance.

## Decisions recorded
1. **G1 is GRANTED for structural-only inspection of the registered outcome artifacts.**
2. The PRM-GATE alias interpretation is accepted.
3. The VT-5a compensating-evidence approach is accepted, subject to independent conformance audit. The original independence limitation is preserved.
4. The amended wording requirements for VT-4 and CP-2 are accepted at their registered later stages.

## What G1 covers
- Artifact scope: the IR010-001 value-ledger records files, one per registered date (148), exactly as listed in the sealed census manifest
  (`s3-c-historical-census/census-manifest.json`, `inventory.values`, role `records`). Identity (size, SHA-256) is taken from that sealed inventory.
- Permitted: file identity, row and key counts, key-grid equality, field and vocabulary names, the type and decimal-syntax class of the outcome
  fields (never the value), presence-pattern consistency between a cell state and its outcome fields, existence of the (day, clock, side) row
  of each entered decision key, contract, schema and joint-identity equality.
- Prohibited: any observedMae, mae, bp, timeToMae or anchor value; per-state counts; comparisons of a value with a limit, an ISD or another
  value (monotonicity included); SAFE, UNSAFE or UNKNOWN classification; SEY, UEY, bootstrap, verdict or scientific scoring; the evaluation
  artifacts, DELAY5 and the per-date value manifest files.
- Structural access never gives the evaluator, the outcome classifier or the scoring runner access to outcome values. The inspector is a separate
  module that imports none of them; the run result records which forbidden modules are loaded (must be none).

## What is NOT supplied
The owner supplied **no signature and no approval time** with this decision. Both stay null in the receipt (`authorized_at_status:
NOT_SUPPLIED_BY_OWNER_NOT_INVENTED`). The hash of this record is an integrity check, not independent authentication of the owner.

## Not granted
Scientific scoring, outcome-value computation, outcome classification, SEY/UEY, historical bootstrap, verdicts, Amendment 002, a census rerun and
any change to sealed RUN-006 artifacts. REF-ALL stays NOT_RECORDED, PCMP1 keeps its GUARD handling, Package C limitations and all registered
deferrals stay.
