# Valuation and exit, amendment 002

**PROPOSED — NOT IMPLEMENTED**

2026-12-08. Version **IRACS-VALUATION-0.3**. Applies K7 (IRD060) to [amendment 001](valuation-amendment-001.md).

A held spread's raw difference `d = shortValue − longValue` is normalized with the rule of
[construction amendment 002](construction-amendment-002.md), except that **0 and 10 are valid held values**:

| Case | `normalizedValue` | Mark state |
|---|---|---|
| within 1e-12 of 0 or of 10 | 0 or 10, normalization recorded | VALID |
| inside (0, 10) | d | VALID |
| below −1e-12 or above 10 + 1e-12 | null | INVALID; not used for triggers |

The original `d` and both leg values are always kept. Scenario debit is computed from `normalizedValue`; its clamp to
[0, 10] is an intended bound, flagged separately from numerical normalization. The existing pricer is not changed.
