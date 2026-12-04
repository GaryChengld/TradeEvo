# MR001 data inventory

The shared archive contained 154 date-named JSON files from April 1 through December 3, 2026. The opened scope contains 148 sessions from April 1 through November 24. The six later file names were excluded from the batch under Track A's committed seal. The November 27 early close is among the excluded dates. All 148 opened sessions were scheduled to 16:00 ET. The study uses the [Cboe options calendar](https://www.cboe.com/about/hours/us-options); a synthetic test covers shortened sessions. Seventeen scheduled dates in the opened interval had no archive file. They are listed in the archived inventory and are outside the candidate denominators.

| Observation | Coverage within the opened sessions |
| --- | --- |
| SPX OHLC | 11,466 valid five-minute bars out of 11,544 expected. 77 days begin with the 09:35 candle. Another day has an internal gap. |
| VWAP and volume | 11,466 observations each. The archive uses SPY volume for the SPX VWAP proxy. |
| VIX | 10,562 accepted time-matched marks out of 11,396 pre-expiration slots. 834 expected marks are missing, rejected, or unavailable by valuation time. |
| ADD and TICK | 10,611 and 10,595 time-matched observations, respectively. |
| Gamma | Timestamped summary fields exist on 141 days. These are irregular summary snapshots. Definitions and units vary across sources. |
| Duplicates and bar quality | Zero duplicate candle or indicator timestamps and zero invalid OHLC values in the opened inputs. |
| Opening range | 71 days support the full 09:30–10:00 opening range. The observed partial range remains labeled by coverage. |

136 opened sessions have at least one missing candle or expected VIX mark, while 12 have full OHLC and VIX alignment by these checks. Data gaps remain visible rather than inferred. The archive contains separate close prints on some days. The scan uses the last completed regular candle as the terminal spot proxy.

Timestamp and collection semantics are described in the [MR001 design](design.md) and the [pinned Track A reference index](../../findings/track-a-references.md). Each run's external `inventory.json` records missing fields, timestamps, duplicates, file hashes, and coverage by session.
