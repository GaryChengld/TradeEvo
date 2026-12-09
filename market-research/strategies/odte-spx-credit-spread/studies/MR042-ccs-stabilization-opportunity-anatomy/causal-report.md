# MR042 historical causal verification

**Verified and frozen.** The approved specification matched SHA-256 `71e4617fdeed25201a9eb11d2f2f4f1b671900292f59bf4701a3b88dbb206c51`. The causal payload and case-rule hash is `50d23734c6d8c05879a5db2b0d70fd6a47d285146ebddace5caf25fb5c624d52`. The [causal freeze](causal-freeze.json) retains the original parent receipts, runner fingerprints, both run manifest hashes and all deterministic artifact hashes.

## Source reconciliation and timing

- Authenticated both frozen MR040 runs, both frozen MR041 runs, the MR001/MR002 opened calendar and every one of its 148 daily market profiles, and the MR015 causal receipts. All 3,552 scheduled Call marks reconciled across the parent causal records. The MR015 pre-entry tape supplied 35,520 exact slot checks, including 33,655 supported OHLC comparisons. All 534 anchors matched the archived price and observed-session extrema. An independent per-anchor enumeration verified exact OHLC, observation clocks, availability and missing slots. Projecting from anchor-only prefixes reproduced all 534 price views at all three lengths.
- Preserved 914 Stabilization TRUE marks, 534 fresh onsets on 145 dates, and fixed polarity of 304 upward-prior onsets on 119 dates and 230 downward-prior onsets on 116 dates. The 572 uninterrupted MR041 runs and 735 MR040 polarity-specific episodes retained separate source identities. An observed FALSE ended 535 MR041 runs and the session boundary ended 37. All 38 left-censored run origins followed unknown observations. The MR040 episodes had 38 left-censored and 37 right-censored boundaries.
- On April 1 the downward-to-upward transition at 10:15:10 ET started a new MR040 episode within the same left-censored MR041 run, whose first observed TRUE mark was at 10:10:10 ET. The transition generated no fresh onset and did not assign an otherwise unknown recognition clock. Every verified fresh onset followed an adjacent supported FALSE.

## Path support

| View | Complete anchors | Recorded supported / expected slots |
| --- | ---: | ---: |
| Trailing 30 minutes | 534 / 534 | 3,738 / 3,738 |
| Trailing 60 minutes | 402 / 534 | 6,545 / 6,942 |
| Observed session through anchor | 534 / 534 | 9,573 / 9,573 |

The 132 partial 60-minute views lack 397 slots before the first observed session bar, including 331 with no source slot and 66 source slots with no completed candle. No verified view had an internal gap. Observed-session completeness begins at the first available completed record. There were 71 complete and 77 incomplete opening histories among the 148 dates. No anchor was dropped for missing extended history. The 30-minute and observed-session views are complete for every listed group.

| Stratum | Anchors | Complete 60-minute |
| --- | ---: | ---: |
| Upward prior | 304 | 227 |
| Downward prior | 230 | 175 |
| April–June | 194 | 150 |
| July–September | 221 | 164 |
| October–November | 119 | 88 |
| Clock segment starting 10:00 | 15 | 0 |
| 10:15 | 78 | 0 |
| 10:30 | 76 | 37 |
| 10:45 | 69 | 69 |
| 11:00 | 156 | 156 |
| 11:30 | 140 | 140 |
| Complete opening history | 279 | 213 |
| Incomplete opening history | 255 | 189 |

## Reproduction and access boundaries

Independent process runs `20261208T155112Z-aa8794981d` and `20261208T155112Z-3c005a8d5e` matched all ten artifact hashes. The replica reversed input order and used another Python hash seed. Twelve focused MR042 tests also passed. An initial write attempt, `20261208T155042Z-781c0dcf66`, failed because the inherited tape serializer expected plain JSON records. The runner was corrected to convert dataclass records before writing. The incomplete directory has no accepted manifest, and neither it nor the correction changed the approved design or causal computations.

The case-selection rules were frozen without selecting any cases. Opportunity, future-risk and economic outcome files stayed closed. No protected or untouched data were accessed. There were no unresolved source, timing or reproduction discrepancies. The causal inputs are ready for separately authorized opportunity anatomy analysis. MR040's official recommendation remains NONE, MR041 remains closed and untested, and MR039 remains independent.
