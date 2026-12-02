# D014 stage A - result at script commit b16cf01

- Script: `scripts/d014-strike-selection.py` at commit `b16cf01` (design: [D014](../D014-strike-selection.md),
  revision 1, stage A approved 2026-12-02; plan `docs/superpowers/plans/2026-12-02-d014-strike-selection-stage-a.md`).
- Control run: `20261202-184054-98cce0f1` (the v3 diagnostic baseline, D015). Raw data: `rawdata`,
  2026-04-01..2026-11-24.
- Command: `python scripts/d014-strike-selection.py --control <control run> --raw-dir <rawdata>`; exit 0, all checks
  PASS. Scored once. The preview had been run before, entry-time values only.
- Reading note: the report prints the tail share as a reduced fraction. `p = 49/69` is `1421/2001`, that is
  (1 + 1,420 draws with M_null <= M(W)) / (2,000 + 1) = 0.7101.
- Output below is unedited.

---

# D014 strike selection, stage A

## Inputs

| Run | Run ID | File | Trades | Trace rows |
|---|---|---|---|---|
| control | 20261202-184054-98cce0f1 | C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261202-184054-98cce0f1.json | 111 | 10220 |

Raw files: C:/Workspaces/sharedData/ODTE-SPX/rawdata; mode: full

## Checks

| Check | Result | Detail |
|---|---|---|
| data range | PASS | last trade and trace date 2026-11-24 <= 2026-11-24 |
| pricer parity (trace candidates) | PASS | 19878 candidates checked; price and short delta equal the port |
| S parity (111 trades) | PASS | strikes, entryPrice, entryFill and shortDelta match the entry step and the port |
| entry-time values | PASS | as in the design |
| S development horizon parity | PASS | 69 development trades |
| S development measures parity | PASS | 69 development trades |
| observable sets are strike-independent | PASS | S, W and both shifts agree |
| raw files read | PASS | 69 dates read, none after 2026-11-24 |

Checks: PASS

## Binding preview (entry-time values only)

Groups by version 3's wall comparison (CALL S >= callWall, PUT S <= putWall; a tie is beyond):

| Cell | inside | beyond | wall on the far side of spot | ties | credit W / S |
|---|---|---|---|---|---|
| dev CALL | 14 | 20 | 5 | 3 | 1.074 |
| dev PUT | 19 | 16 | 4 | 1 | 0.993 |
| ref CALL | 6 | 9 | 5 | 0 | 1.082 |
| ref PUT | 1 | 26 | 10 | 1 | 1.182 |

| Period | inside (combined) | beyond (combined) |
|---|---|---|
| dev | 33 | 36 |
| ref | 7 | 35 |

Reference threshold (each combined reference group >= 6): met.
Wall crossings (W on the other side of the wall from S): dev 5, ref 1. Trades without a usable wall: 0.
W tradable (credit - slippage > 0) on every trade: yes; smallest 0.238. W in the money at entry: 0.

Total model credit of S, W and the null (2,000 shuffles of the same +5/-5 moves per period and side; nearest-rank percentiles):

| Period | S | W | null 10th pct | null median | null 90th pct |
|---|---|---|---|---|---|
| dev | 43.7655 | 45.2753 | 45.3797 | 45.7478 | 46.0844 |
| ref | 27.4354 | 31.3586 | 31.2329 | 31.4209 | 31.6206 |

## Development

|  | S | W | null median | null 10th pct |
|---|---|---|---|---|
| M (breaches + near-60 events) | 24 | 29 | 28 | 26 |
| breaches (breach set) | 11 | 13 |  |  |
| near-60 events (near-60 set) | 13 | 16 |  |  |
| M, CALL | 13 | 19 |  |  |
| M, PUT | 11 | 10 |  |  |
| ITM at close | 5 | 4 |  |  |
| total model credit | 43.7655 | 45.2753 |  |  |

Descriptive (not criteria):

|  | S | W |
|---|---|---|
| initial distance, points (median) | 51.94 | 51.18 |
| initial distance, entry EM (median) | 0.693 | 0.705 |
| minimum distance, points (median, complete paths) | 23.68 | 27.07 |
| minimum distance, EM (median, complete paths) | 0.346 | 0.378 |
| short |delta| (median) | 0.0903 | 0.1012 |
| near-strike bars (<= 0.25 EM, complete paths) | 610 | 647 |
| close observable / excluded | 69 / 0 | 69 / 0 |
| CALL trades / breach set / near-60 set | 34 / 34 / 34 | 34 / 34 / 34 |
| PUT trades / breach set / near-60 set | 35 / 35 / 35 | 35 / 35 / 35 |

Trades 69 (combined groups {'inside': 33, 'beyond': 36}); breach set 69, near-60 set 69; unreadable raw days 0. Tail share p = 49/69 (0.7101), ties included.

| Classification | Reason |
|---|---|
| NOT SUPPORTED | p 49/69 > 0.5 |

## Reference

Status: not run: development is NOT SUPPORTED

## Outcome

NOTHING ADVANCES (development NOT SUPPORTED)
