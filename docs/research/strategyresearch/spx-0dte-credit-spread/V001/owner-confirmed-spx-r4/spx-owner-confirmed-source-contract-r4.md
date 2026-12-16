# V001 r4 owner-confirmed SPX source contract

**OWNER_CONFIRMED_SOURCE_CONTRACT.** The owner confirms Yahoo Finance as the origin of the five-minute SPX archive and confirms that each five-minute **bar** label is the interval start. This is owner confirmation, independent of the earlier provider comparisons for 19 sessions. It applies to the fixed proposed population 2026-04-01 through 2026-11-24. It does not accept historical evaluation, any other source, or simulated execution and settlement.

## Input and timing

| Item | Contract |
| --- | --- |
| Source | RADARS daily JSON under the previously fingerprinted rawdata archive, market_data.spx.candles_5m[].t/o/h/l/c. Preserve the source file, row index and original label. |
| Calendar | Use the qualified dated exchange calendar in America/New_York. For a normal session use the 09:30–16:00 ET regular session. The grid bridge receives session open and close and can project a 13:00 early close separately. Closed days have no regular grid. V001 continues to exclude early closes. |
| Normalized completion | Use source start +5 minutes. The 09:30 bar covers 09:30–09:35, the 09:35 bar covers 09:35–09:40, and 15:55 covers 15:55–16:00. The normal grid is 78 slots with starts 09:30 through 15:55. |
| Close-boundary record | Preserve any record labeled the session close (16:00 normal) in the original input and retain its source ordinal in the audit manifest. Do not include it as a regular bar, valuation input, or final-close substitute. |
| Opening gap | If the 09:30 label is absent, retain 09:35 as the first source bar where present. Its completion remains 09:40. Record the missing 09:30 interval separately; do not repair it with later records or invalidate the entire file. An earliest present label says nothing about delivery. |
| Internal or closing gap | Keep the expected slot absent. Do not reorder intervals, insert data or add a declaration. Record incomplete coverage separately from row validity. |
| Duplicates and invalidity | Preserve source row order and duplicate slots for existing causal evidence and conflict handling. Keep invalid OHLC in its attributable slot for existing validity checks. Unparseable or unexpected off-grid labels are explicit input errors; no timestamp guessing. The one recognized close boundary is retained for provenance outside the grid. |
| Availability | Use any independently evidenced per-row actual usable availability first. The candidate MODELED convention schedules availability at the completed bar end +30 seconds where actual timing is missing. For a 09:35 source row the modeled availability is 09:40:30. Strategy cutoffs consider completed bars only when eligible by delivery time. |
| Vintage | Actual archived availability and first-release values are UNVERIFIED. Assigning modeled delivery conveys no independent vintage or provider-timing evidence. |

## Strategy boundary

At StrategyResearch fac43e87fda13ce885a8acc621ebd0a77084431b, V001 r4 §§1.3 and 2.2 define the first interval as 09:30–09:35. Section 2.4 defines the volatility ruler using C₁ at the 10:00 nominal decision (10:01 evaluation under P16). An INVALID or MISSING first bar produces NO_TRADE_DATA_GAP. A valid 09:35–09:40 interval remains the second bar even when it is the first available source row. Section 4.4 independently requires all bar slots through its decision time to be VALID and preserves the existing data-gap behavior. These are strategy requirements distinct from file validity.

Claude Independent Research Agent remains V001's author and research driver. No trading rule, parameter, evaluator or settlement policy was changed.
