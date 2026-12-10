# Amendment 003 — PRIMARY-only Package C evaluation

**Status:** owner authorized bounded protocol amendment, Option C. This amendment changes condition scope and deferral reporting only. It does not change the Package C estimands, inputs, populations, thresholds, support floors, inference, P90 guards, or verdict rules.

## Rationale

The original sealed `IR009-S02-001` DELAY5 census dependency is unavailable. The sealed IR010 products retain the DELAY5 forecasts and values, but not the original source feature/support/availability records and census phase receipts needed by the frozen C-S3 adapter to authenticate causal provenance. Those downstream products are insufficient substitutes. This amendment permits a bounded PRIMARY-only evaluation using the original sealed `IR009-S01-001` census and its existing IR010 outputs.

## Frozen condition disposition

1. PRIMARY remains the primary and only assessable Package C research condition for this amendment.
2. Evaluate PC1–PC4 with the existing frozen Package C design and shared evaluator. Preserve all ADR/NSLR definitions, all populations, outcome completeness and partial bounds, support floors, thresholds, bootstrap draw count and date-block rules, paired cross-side dependence, P90 guards, sensitivities that are defined for PRIMARY, and verdict criteria. No estimation rule, feature, model, pricing input, parameter, or threshold changes.
3. DELAY5 supplemental validation is deferred. Every DELAY5 result and DELAY5 sensitivity is reported `NOT_ASSESSABLE` with reason `MISSING_ORIGINAL_SEALED_CENSUS_DEPENDENCY`. Do not compute or report DELAY5 estimates from the downstream-only IR010 material.
4. Package C configuration robustness is `NOT_ASSESSABLE` until DELAY5 has been validated from its original sealed census under an authorized execution. PRIMARY results alone cannot support a robustness claim.
5. After PRIMARY evaluation and separate owner review of its sealed result, subsequent IR011 research may be considered under its own authorization. This amendment grants no IR011 authority.

## Evidence and integrity

The PRIMARY census and IR010 ledgers remain separate immutable sources. The adapter must authenticate PRIMARY feature, availability, support, and phase-receipt artifacts against the original IR009 completion inventory and original census lineage, and authenticate IR010 forecast/value artifacts against the IR010 completion inventory and prediction seal. It must verify the IR010 PRIMARY source-census reference matches the original IR009 seal, tip, and journal lineage. No source archive, inventory, seal, or lineage may be merged, rewritten, or re-identified.

The exact amendment bytes are pinned by the PRIMARY-only execution configuration. The original Package C design and IR009/IR010/C-S2 evidence remain preserved and unchanged.

## Limits

This amendment does not authorize historical outcome interpretation or scoring, matching rerun, census reconstruction, repricing, tuning, backtesting, or C-S4 execution. A separate exact non-authorizing receipt template and frozen command may be prepared. Historical execution still requires a valid owner authorization bound to the final implementation commit, configuration, and complete input manifest.
