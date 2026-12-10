# Package C design amendment 002 — C-S1 corrections and C-S2 freeze

This amendment records implementation corrections and the bounded C-S2 execution contract. It preserves amendment 001 and the accepted IR003/IR006 contracts. No historical run is authorized by this document.

## C-S1 correction and closure

- C-S1 is accepted and closed after the owner-authorized correction. PC1–PC4 form one four-comparison family. The Bonferroni one-sided tail probabilities are exactly `1/80` and `79/80` (98.75% one-sided bounds). Calibration intervals remain 95%; the two-side AUC diagnostic keeps its separately specified 97.5% one-sided rule.
- Before any later C-S4 evaluator, each NSLR record must preserve `J`, `n`, all four marginal passing counts `m15/m30/m60/m120`, risk-limit-vector version, ordered selected path identities, and the exact support/value artifact identities. Common support must be reconciled to those same selected paths; it cannot change matching.
- PC1–PC4 estimands use side-specific populations, equal side weight where a combined estimand is defined, equal-date/equal-cell aggregation, and paired date-block resampling. For a combined side estimand, calculate each side's estimate on its own eligible dates and average the two side estimates equally; bootstrap each side's date series independently using its frozen identity, then average the side estimates within each draw. A missing/degenerate side makes that combined endpoint locally INCONCLUSIVE; it does not stop other endpoints.
- The Java/Python geometry selector exchange contract is `IRACS-CANDIDATE-GEOMETRY-0.1`: canonical UTF-8 JSONL, sorted object keys, compact separators, one LF, no BOM; exact finite decimal values serialized as strings; nulls explicit; one unique `(day, minute, side)` row. Input contracts permit only date, scheduled minute, side, spot, VIX, session eligibility and observation-contract identity. Output fields are the frozen geometry schema and immutable pricer/config identities. Unknown fields, duplicate keys, binary floats and identity mismatches are errors.

## C-S2 owner-gated geometry census

- C-S2 is one outcome-free geometry census over the exact pinned 148-session calendar and source manifest, for `PRIMARY` and `DELAY5`, 24 scheduled clocks per session, and independent PCS/CCS rows. The early-close eligibility state and missing-data states are retained. Only SPX/VIX inputs available at the applicable decision clock may reach the existing Java pricer. No MAE, forecast, selected-risk path, realized label, option valuation history, P&L or protected input is an allowed input.
- C-S2 reports geometry states/reasons, ISD and premium-deviation distributions, credit/structural flags, exact absolute frozen risk limits, and PRIMARY/DELAY5 geometry availability comparisons. It must not estimate breach frequencies or read outcomes to do so. Outputs are immutable and bind calendar, source manifest, observation contract, pricing configuration, Java bridge identity, implementation commit and owner receipt.
- Execution is owner-gated by a receipt binding task, run ID, exact implementation commit, C-S2 configuration hash, design/amendment hashes, calendar/source-manifest hashes, Java pricing configuration hash, approved roots, contracts and output schema. A receipt-template mode is metadata-only. The runner validates the receipt before opening any raw source. A failed identity, isolation preflight, source pin, role-field allowlist, output integrity check or conflicting publication stops the run.
- The exact execution command and receipt fields are in the C-S2 readiness record. C-S2 execution itself remains NOT AUTHORIZED until a separate owner instruction supplies an `OWNER_AUTHORIZED` receipt.

## Remaining later-evaluator integration

Register, without implementing historical outcome work here: per-horizon NSLR counts/path provenance; equal-side estimands; paired date-block resampling with frozen bootstrap identities; local support/degenerate dispositions; and separate PC1/PC2 P90 guards. C-S2 is not an outcome evaluator.
