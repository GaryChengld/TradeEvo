# MR015 causal feature dictionary

The [specification](specification.md) defines every feature clock before the archived Policy D opportunity join. The feature and ordered-path tapes contain no candidate quality, P&L, future exit, opportunity windows, or representative flags. The separate observed-forward tape comes from authenticated MR013 market paths. The MR001 input container also holds older research sections. The loader authenticates the complete container and consumes lineage, observations and marker metadata only.

| Field | Meaning and restrictions |
| --- | --- |
| day, entry, nominal, spot | Date and exact decision second since ET midnight, nominal completed candle second, completed SPX close in points. |
| price by horizon | Exact trailing 5/10/15/20/30/45-minute history, with native points and bp divided by entry SPX. Efficiency uses signed displacement over absolute path distance. Extrema refer to intervening candles relative to starting close. OLS slope uses actual five-minute grid steps. |
| ordered path | Offsets −45 to 0 in five-minute increments. Each report stores raw OHLC/VWAP, own available-at, accepted indicator snapshot, causal pattern and visible state. Price paths align to zero at entry. Scale is the complete positive trailing 30-minute SPX range; null when missing or zero. |
| structure tags | Frozen MR004 pattern and MR006 stabilization plus fixed overlaps and observable sequences. Prior-trend and recent-move cutoffs are 10 and 5 bp for stabilization. The latest two completed pattern observations determine adjacent changes. Expansion/contraction compares two contiguous trailing three-bar ranges. |
| OR context | Authenticated MR013/MR014 complete range only, age observed up to entry, episode number, known transitions, boundary distances, and visible retest flags. Incomplete ranges have no full-OR state or boundary features. |
| Swing and VWAP | Most recent MR006 two-bar-confirmed swing levels only, with pivot and confirmation times. Existing cumulative VWAP proxy plus signed difference, available slope and recent strict crossings. |
| Indicators | Exact MR009 archived labels accepted by their own decision clocks. All source slots required for 5/15/30-minute changes and window statistics. No imputation or carry forward. TICK is snapshot data. Sign product describes agreement, divergence, or flat/neutral history. |
| Gamma | Same MR009 marker eligibility as MR014. Marker-time reported state and walls/flip, with point and bp distances. Receipt remains unverified. |
| Missingness | Null means unavailable or undefined. A false indicator or structure means the available definition did not hold. A retrospective comparison requiring a price or OR feature excludes unsupported feature rows, while the scheduled diary retains them. |
