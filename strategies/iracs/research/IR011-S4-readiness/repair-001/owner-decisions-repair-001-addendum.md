# IR011-S4 Repair 001: owner dispositions, addendum (recorded 2026-12-12)

Source: the owner's instruction to complete the Repair 001 evidence and publication. It extends `owner-decisions-repair-001.md`. It is not an authorization of scoring.

| # | Owner disposition | How it is applied |
|---|---|---|
| D1 | Accept the narrowly scoped `.gitattributes` change that preserves exact evidence bytes. | One line, `strategies/iracs/research/IR011-S4-readiness/repair-001/** -text`, so that checkout never converts line endings in the repair-001 evidence (its hashes are pinned in the receipt and the matrix). No other path is affected. |
| D2 | Accept ranks 251/9750 for the conditional breach-rate diagnostic interval as a prospective reporting convention. It must never affect verdicts. | Interpretation recorded for the independent delta audit: the registry fixes the conditional rate (U/E and (U+K)/E per draw) but names no tail for its interval, so the diagnostic reports the secondary two-sided percentile ranks 251 and 9750 of 10,000 draws. It is a reporting convention adopted prospectively, before any historical outcome is read. `used_for_verdict` is `false`; the verdict logic, gates and labels do not read it; a test shows the verdict is invariant. No paired conditional difference is computed. This is not a registered scientific rule change and not Amendment 002. |
| D3 | Conditionally accept the alternative value validation. Document every support-flag-dependent check that cannot be performed and its implications. Do not claim full producer-validator equivalence. Retain any unresolved mandatory check as a blocker. | See "D3: checks that cannot be performed" below. |

## D3: checks that cannot be performed

The producer validator `risk_values.validate_values(rows, support, day, contract)` takes a per-day support artifact (the 24 per-clock `anchor_valid` and per-horizon `state`, `expected`, `valid`, `missing` flags). That artifact is not in the sealed census inventory (`298e98aa…`) and is not an authenticated input of this launch. The loader (`s4_outcome_adapter.validate_value_rows`) therefore does **not** claim equivalence with `validate_values`.

| Producer check (needs the support artifact) | Performed by the loader? | Instead enforced | Implication of the gap |
|---|---|---|---|
| `validate_support(support, day, contract)`: the support artifact's own schema, day, contract and identity | No | Not applicable (no artifact) | The sealed value files are not tied to a support artifact at load. Integrity of the values rests on the inventory length and SHA-256 authentication, which is exact for the sealed bytes. |
| Row `anchor` is present exactly when `flags["anchor_valid"]` | No | Anchor is a positive decimal when present; the twin rows must agree | A sealed row whose anchor presence disagrees with the producer's support decision would not be caught. Scientific effect: none unless the producer itself erred; it would be a sealed producer defect, not a load-time forgery. |
| Cell `state` equals the support flag state (COMPLETE, PARTIAL, NOT_APPLICABLE) | No | Each state must be consistent with its own fields (COMPLETE carries mae, observedMae and bp; PARTIAL carries only observedMae; mae/bp/timeToMae absent otherwise) | A self-consistent but wrongly classified cell would be accepted. UNKNOWN is not manufactured: only an unobstructed PARTIAL path becomes UNKNOWN. |
| Slot accounting `expected`, `valid`, `missing` equals the support flag | No | Internal accounting must hold: end, missing, expected and valid are consistent with each other and with the state | A cell with consistent but different counts than the support artifact would be accepted. |

Checks that **are** equivalent or stronger than the producer's: the ordered 24 x 2 grid; twin-row identity (joint, anchor, source); the exact field set; schema, day and contract; the joint-identity derivation; five horizons; COMPLETE `observedMae == mae`; the basis-point representation; monotone observed MAE; timeToMae on the 5-minute producer grid; strict JSON with no float or NaN; per-file length and SHA-256 equal to the sealed inventory before any parsing.

Blocker assessment: none of the four items is retained as a mandatory blocker for readiness. Each is a cross-check of the producer against its own earlier artifact, and the sealed values are bound by exact hashes. They are residual limitations for the independent delta audit to confirm. If the owner or auditor treats the support cross-check as mandatory, the remedy is to inventory the support artifact (a data-identity addition, not a rule change) and call `validate_values`; that step is not taken here.
