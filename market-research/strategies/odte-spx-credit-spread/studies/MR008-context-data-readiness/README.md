# MR008 — Research consolidation and market context data readiness

MR008 consolidates MR001–MR007 and their supplements at TradeEvo reference `4de2eaeead2083de1736febd94ded63df0506739`. Its audit uses only previously opened, fingerprinted generated metadata and committed collector, schema and calculator sources. The completed studies remain fixed. The proposed collection and validation designs require separate authorization.

## Consolidated research summary

1. Retrospective fixed-policy opportunities were widespread in the opened sample. MR002-S01 found robust entries after the Opening Range on 142 of 145 analyzable dates and stable coverage on 122. This is conditional on model marks, assessment, spread choice and price stresses. It measures opportunity availability under the historical definition.
2. Timing-local price or VWAP differences were large in small, tightly matched comparisons and much smaller on the full timestamp population. Generic range contraction, uniform continuation and waiting for confirmation did not support a general decision rule. The opened dates contributed to discovery and follow-up, so repeated signs across those studies do not supply independent evidence.
3. Call Consolidation showed conditioned robust-label lift. The frozen MR005 E01 experiment still failed its promotion gate and retains **Further exploratory research required**. Policy D exposed a material split in its modeled economics. The designated one-trade E01 book gained +$3,277 baseline and lost −$13,803 conservative. The same observed SPX risk distribution under all three policies makes model and payoff choices material to the interpretation.
4. Put Continuation retains the MR005 **Advance to independent validation** verdict solely for lower opportunity prevalence. Its modeled trading books lost money. The independent test is a candidate for separate authorization.
5. MR007 froze observed market outcomes first. H01 repeated boundary tests was inconclusive and had an opposite core estimate. H02 consolidation-break relative follow-through was contradicted on the opened sample. Negative and inconclusive results are retained in the linked registers.

## Readiness decision

- SPX OHLC and the archived VWAP proxy can support completed-bar historical analysis with explicit clock assumptions and completeness flags. Original publication and receipt timing remain unverified.
- VIX, ADD and TICK allow explicit hypothetical availability sensitivity on individually supportable observations. The mixture of wall-clock and bar labels, combined timestamps, same-label merges and unknown historical deployment prevents a verified entry-time reconstruction.
- Gamma is reported session context. It is insufficient for a causal intraday predictor or a calibrated exposure series.
- Prioritize per-symbol timing and quote capture under a separate design approval before another option profitability claim. Freeze the current policy, keep the existing sealed holdout unopened and reserve future untouched observations for an independently authorized protocol.

## Deliverables

| Document | Contents |
| --- | --- |
| [Evidence and hypothesis register](evidence-register.md) | Study-by-study rationale, effects, uncertainty, contrary results and status. |
| [Negative findings register](negative-findings.md) | Failed, contradicted and inconclusive claims together with the original verdicts. |
| [Frozen parameters](parameters.md) | Entry windows, Policy D, separate caps and historical controls. |
| [Indicator availability and data quality](indicator-audit.md) | Provenance, timing, schema, coverage, usability and open issues. |
| [Prospective data contract](data-contract.md) | Append-only acquisition and point-in-time replay design. |
| [Option quote validation](option-quote-validation.md) | Quote coverage and decomposition of valuation versus execution effects. |
| [Proposed next studies](research-proposals.md) | Limited proposals with locked inputs, thresholds and decision gates. |
| [Independent validation protocol](validation-protocol.md) | Future admission, access restrictions, information gates, sample and stopping rules. |

## Reproducing the metadata audit

Run `python -B market-research/strategies/odte-spx-credit-spread/studies/MR008-context-data-readiness/audit_generated_metadata.py` for a read-only summary. The optional `--write` flag creates a new external directory and preserves previous audits. The reviewed artifact is `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR008-context-data-readiness/runs/20261205T035611Z-1ae2dedbd2/metadata-audit.json`, SHA-256 `82e547f96cdd03912540b0401703bd5afe4239d1dba2caee53fb34e081cfbbdf`. Counts are from generated records with validated SHA-256 signatures, not from any raw-file read.

## Unresolved limitations

Exact per-session collector deployment, archive revision history, provider publication and receipt times, interval finality of individual internals, Gamma publisher and unit lineage, historical strike listings, and executable option prices remain unresolved. Archived stress magnitudes and VIX timing assumptions cannot calibrate prospective quotes. Independent sample sizes in the proposal are planning floors and require a blinded design check against validated data capture before preregistration. No new strategy experiment or validation was executed in MR008.
