# MR003 entry-time feature dictionary and output map

The key is `date/available-at ET`. Causal snapshots cover entry and exactly 5, 10, 15, and 30 minutes earlier on the archived clock. They require a completed bar and contiguous completed intervals where path statistics use the intervening returns or ranges. Missing values stay null. The generated `feature-dictionary.json` lists every ranked field and its units. Its Gamma timestamp refers to the archived report marker. Actual publication and receipt times remain unverified.

| Family | Definitions |
| --- | --- |
| Opening Range | Width relative to opening price, directional open-to-close move, close location in range, and OR-end VWAP distance. Full range requires all six candles. Partial observed width and movement have separate fields. |
| OR state and path | Close below/above OR, range-width location, outside/inside completed-close runs, first breaks, return inside after an outside run, pullback toward boundary, and same-side boundary touch with close still outside. Only known completed OHLC contributes. |
| Consolidation | Inside close run and observed 15-minute high-low compression when all three post-OR candles fit inside the complete range. |
| SPX price action | Signed 5/10/15/30-minute returns, completed candle range and close location, trailing ranges, return RMS, and signed path efficiency. Distances/returns use bp. |
| VWAP proxy | Close distance, 15- and 30-minute changes, and trailing observed sign crossings. The proxy weights SPX prices using SPY volume. |
| Context-only breadth and volatility | VIX, ADD, TICK snapshots and 15-minute, OR and since-OR changes under source-label-delay sensitivities. Receipt timing is unresolved. |
| Context-only Gamma | At each requested lag, a same-day marker at or before the snapshot allows context-only sign from the ordered reported exposure bounds and contemporaneous SPX distances to the reported levels. The marker does not identify receipt time. The study excludes reported exposure magnitudes because units are inconsistent. |

The external run contains the causal snapshot dataset, auxiliary indicator/Gamma context, full candidate universe and separate positive/negative/unassessable datasets, directional timestamp rollup, matched pairs, and an opening/market plot archive for case review. Join through `feature_id`. P&L, MAE, future zone stability, selector flags and other outcome fields live outside the causal snapshots.

Summary CSVs contain candidate and directional-timestamp feature distributions, configuration/time references, block intervals and chronological effects for match variants, feature rankings, continuous MAE contrasts, and delayed breadth/Gamma context. Use the case and population tables for session support and contradictory examples.
