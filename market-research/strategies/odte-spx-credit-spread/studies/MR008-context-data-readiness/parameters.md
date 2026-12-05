# Frozen Track B research parameters

| Parameter | Frozen specification |
| --- | --- |
| Time zone | America/New_York with exchange calendar and actual session close. |
| Opening Range | 09:30–10:00 ET, six completed five-minute bars for a full range. Partial and absent histories remain explicit. |
| Primary entry | 10:00 inclusive, 12:00 exclusive ET at actual permitted availability. |
| Core entry | 10:00 inclusive, 11:00 exclusive ET. |
| Primary exit | `credit70-stop100-deadline1500`. Gross estimated spread profit at least 70% of adjusted entry credit. Stop when gross loss strictly exceeds 100% of that credit. No maximum holding duration. Force liquidation by 15:00 ET or session close if earlier. |
| Evaluation | Primary one trade per session. Secondary chronological maximum two with no overlap and explicit actual second-trade reporting. Missing exits remain unresolved and do not free admission. |
| Spreads | Existing short-strike distance/width 10/5, 10/10 and 20/10 SPX points and 5-point grid as configured. Use $100 multiplier for the modeled SPXW contracts. Listed strikes must be confirmed prospectively. |
| Controls | A `half-credit-60m` and legacy `three-quarter-credit-120m` retain their original 13:00 ET deadline, comparators and 60/120-minute maximum holds. MR006-S01 B/C and inclusive D remain historical comparisons. |
| Modeled pricing cases | Preserve baseline, conservative, optimistic and IV perturbations where originally defined. Preserve original and delayed-clock scenario labels and report coverage loss separately. |
| Policy D replay boundary | The source clock's usual final observable proxy was 14:55:10 ET. A 15:00:10 mark is ineligible. Unavailable proxy marks are unresolved. Future confirmation of receipt must use the prospective clock contract. |

Prospective protocols in MR008 are design proposals. Policy selection, signal definitions, opportunity gates, and price stresses retain the earlier research semantics. Analysis cutoffs and gates for future data are specified separately from strategy parameters. [Policy study and configuration](../MR006-S01-realistic-exit-policy/specification.md) · [Archived pricing cases](../../config/phase-01.json)
