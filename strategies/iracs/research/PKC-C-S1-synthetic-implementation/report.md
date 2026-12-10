# C-S1 implementation report

Disposition: **READY_FOR_REVIEW** for the authorized synthetic-only C-S1 scope.

The implementation reuses the existing Java option pricer, IRACS immutable JSONL artifact writer, IR010 scoring primitives, and accepted IR009 deterministic bootstrap protocol. Python and Java geometry selection use canonical decimal price strings/`BigDecimal.valueOf` and exact decimal comparisons for the target and tie-break. NSLR threshold decisions use exact decimal cross-products; no epsilon or rounding is introduced.

The Package C amendment separately freezes D-C decisions, local support dispositions, per-side common populations, six-clock eligibility, P90 protection, the 10,000-draw bootstrap stream, equal-date AUC, degenerate resamples and sensitivity labels. Geometry census output contains the absolute limit vector only; no breach-frequency estimate is implemented from geometry.

## Limitations

- Synthetic verification does not demonstrate historical data compatibility, source authorization, runtime isolation on a future Package C run, or outcome-ledger integration.
- The implementation does not access or reproduce actual IR010 artifacts and does not validate historical schema compatibility.
- Bootstrap fixtures use reduced draw counts for fast unit assertions; the implementation default remains 10,000 as frozen. The deterministic reproduction script also uses a fixed synthetic 250-draw receipt and is not a research run.
- Calibration status and P90 coverage functions reuse IR010 evaluator conventions; standalone tests validate the exact boundary and labels, not a historical report.
- Local status `INCONCLUSIVE` is returned for support/degeneracy; it does not stop other side/comparison work. Integrity and parity errors still raise/fail.

No deviation from approved scientific definitions is intended. No historical execution readiness or predictive claim is asserted.
