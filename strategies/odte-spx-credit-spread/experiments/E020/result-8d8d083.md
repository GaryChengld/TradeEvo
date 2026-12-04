# E020 (M011 X1, strike-touch stop) against v3: exploration result

- Commit `8d8d083`; runs from 2026-04-01..2026-11-24 only. Design: M011 revision 2, sections 6.1, 6.3 and 6.4; extra reporting from A025 section 7. Exploratory: no forward validation.

## Checks

- runs and configs: PASS
- touch timing recomputed from the candles (no look-ahead): PASS
- unchanged exits where X1 cannot act; same fill when the stop time is the same: PASS
- X1 stop times agree across the cells: PASS
- candle files read: PASS
- late exits after a visible touch (stop, TIME_LATE, SETTLED_AT_CLOSE, UNRESOLVED): 0 verified, 0 UNVERIFIED (not counted as passed)

## Classification: **NO ADVANTAGE**

ADVANTAGE needs a mean paired daily difference > 0 in both periods in all four cells and a base-cell max drawdown not larger than v3's in either period; MIXED needs the base cell's combined difference > 0.

Sign of the mean paired daily difference (E020 - v3):

| Cell | development | reference | combined |
|---|---|---|---|
| 1-1 | - | + | - |
| 0.6-0.6 | - | - | - |
| 0.6-1.0 | + | + | + |
| 1.0-0.6 | - | - | - |

## Per cell and period

| Cell | Period | days | net v3 | net E020 | mean diff/day | 95 % CI | max DD v3 / E020 | worst v3 / E020 | worst-5 v3 / E020 | stops v3 / E020 | changed | C6 | C8 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1-1 | development | 95 | -475.14 | -770.59 | -3.11 | -19.97..15.89 | 1058.46 / 2155.69 | -189.82 / -480.24 | -738.38 / -2024.98 | 26 / 9 | 26 | yes | yes |
| 1-1 | reference | 51 | 761.32 | 924.89 | 3.21 | -14.17..22.07 | 199.13 / 498.56 | -106.88 / -498.56 | -460.47 / -684.76 | 8 / 2 | 8 | yes | yes |
| 1-1 | combined | 146 | 286.18 | 154.29 | -0.90 | -13.73..13.15 | 1058.46 / 2155.69 | -189.82 / -498.56 | -742.13 / -2180.51 | 34 / 11 | 34 | yes | yes |
| 0.6-0.6 | development | 95 | -600.12 | -1838.91 | -13.04 | -29.71..6.52 | 774.74 / 2552.99 | -117.89 / -632.94 | -432.11 / -2083.19 | 28 / 10 | 28 | yes | yes |
| 0.6-0.6 | reference | 51 | 162.99 | -65.63 | -4.48 | -20.55..16.57 | 188.43 / 579.53 | -68.13 / -579.53 | -307.18 / -900.75 | 10 / 3 | 10 | yes | yes |
| 0.6-0.6 | combined | 146 | -437.13 | -1904.55 | -10.05 | -23.04..4.61 | 774.74 / 2552.99 | -117.89 / -632.94 | -434.36 / -2424.22 | 38 / 13 | 38 | yes | yes |
| 0.6-1.0 | development | 95 | -2785.36 | -2678.18 | 1.13 | -19.96..25.27 | 2807.69 / 3394.14 | -211.54 / -505.24 | -572.90 / -2221.09 | 57 / 10 | 57 | yes | yes |
| 0.6-1.0 | reference | 51 | -826.50 | -298.18 | 10.36 | -11.93..35.57 | 890.16 / 601.49 | -110.33 / -525.60 | -359.80 / -1120.42 | 24 / 3 | 24 | yes | yes |
| 0.6-1.0 | combined | 146 | -3611.86 | -2976.35 | 4.35 | -12.39..22.33 | 3632.35 / 3481.76 | -211.54 / -525.60 | -608.81 / -2366.98 | 81 / 13 | 81 | yes | yes |
| 1.0-0.6 | development | 95 | 820.46 | -46.57 | -9.13 | -23.61..7.82 | 482.22 / 1517.60 | -120.71 / -607.94 | -540.62 / -1804.19 | 16 / 9 | 16 | yes | yes |
| 1.0-0.6 | reference | 51 | 1381.38 | 1199.62 | -3.56 | -13.38..11.62 | 223.20 / 552.50 | -165.28 / -552.50 | -219.17 / -417.29 | 3 / 1 | 3 | yes | yes |
| 1.0-0.6 | combined | 146 | 2201.83 | 1153.05 | -7.18 | -17.53..5.04 | 482.22 / 1517.60 | -165.28 / -607.94 | -605.67 / -2165.29 | 19 / 10 | 19 | yes | yes |

## Risk and holding time

| Cell | Period | mean loss v3 / E020 | win rate v3 / E020 | profit factor v3 / E020 | losing streak v3 / E020 | mean hold min v3 / E020 | exposure min v3 / E020 |
|---|---|---|---|---|---|---|---|
| 1-1 | development | -88.11 / -325.50 | 0.623 / 0.855 | 0.793 / 0.763 | 4 / 2 | 85.3 / 132.0 | 5885 / 9110 |
| 1-1 | reference | -86.54 / -391.49 | 0.810 / 0.952 | 2.100 / 2.181 | 2 / 1 | 92.5 / 119.0 | 3885 / 5000 |
| 1-1 | combined | -87.74 / -336.50 | 0.694 / 0.892 | 1.096 / 1.038 | 4 / 2 | 88.0 / 127.1 | 9770 / 14110 |
| 0.6-0.6 | development | -53.22 / -282.06 | 0.594 / 0.841 | 0.597 / 0.407 | 4 / 2 | 84.2 / 133.9 | 5810 / 9240 |
| 0.6-0.6 | reference | -55.08 / -310.56 | 0.762 / 0.929 | 1.296 / 0.930 | 3 / 1 | 99.6 / 129.0 | 4185 / 5420 |
| 0.6-0.6 | combined | -53.71 / -288.17 | 0.658 / 0.874 | 0.786 / 0.528 | 4 / 2 | 90.0 / 132.1 | 9995 / 14660 |
| 0.6-1.0 | development | -53.38 / -358.70 | 0.174 / 0.841 | 0.085 / 0.321 | 23 / 2 | 28.5 / 150.7 | 1965 / 10395 |
| 0.6-1.0 | reference | -50.68 / -383.46 | 0.429 / 0.929 | 0.320 / 0.741 | 4 / 1 | 56.9 / 149.9 | 2390 / 6295 |
| 0.6-1.0 | combined | -52.58 / -364.01 | 0.270 / 0.874 | 0.152 / 0.416 | 23 / 2 | 39.2 / 150.4 | 4355 / 16690 |
| 1.0-0.6 | development | -84.69 / -276.32 | 0.768 / 0.870 | 1.605 / 0.981 | 3 / 2 | 89.6 / 107.1 | 6180 / 7390 |
| 1.0-0.6 | reference | -95.18 / -552.50 | 0.929 / 0.976 | 5.838 / 3.171 | 2 / 1 | 71.3 / 81.2 | 2995 / 3410 |
| 1.0-0.6 | combined | -86.35 / -303.94 | 0.829 / 0.910 | 2.342 / 1.379 | 3 / 2 | 82.7 / 97.3 | 9175 / 10800 |

## How the exits changed (count of v3 trades)

| Cell | Period | stop same time | stop delayed | stop earlier | stop cancelled | new stop | other change | unchanged |
|---|---|---|---|---|---|---|---|---|
| 1-1 | development | 0 | 9 | 0 | 17 | 0 | 0 | 43 |
| 1-1 | reference | 0 | 2 | 0 | 6 | 0 | 0 | 34 |
| 1-1 | combined | 0 | 11 | 0 | 23 | 0 | 0 | 77 |
| 0.6-0.6 | development | 0 | 10 | 0 | 18 | 0 | 0 | 41 |
| 0.6-0.6 | reference | 0 | 3 | 0 | 7 | 0 | 0 | 32 |
| 0.6-0.6 | combined | 0 | 13 | 0 | 25 | 0 | 0 | 73 |
| 0.6-1.0 | development | 0 | 10 | 0 | 47 | 0 | 0 | 12 |
| 0.6-1.0 | reference | 0 | 3 | 0 | 21 | 0 | 0 | 18 |
| 0.6-1.0 | combined | 0 | 13 | 0 | 68 | 0 | 0 | 30 |
| 1.0-0.6 | development | 0 | 9 | 0 | 7 | 0 | 0 | 53 |
| 1.0-0.6 | reference | 0 | 1 | 0 | 2 | 0 | 0 | 39 |
| 1.0-0.6 | combined | 0 | 10 | 0 | 9 | 0 | 0 | 92 |

## By v3 stop class (each cell's own v3 stops; P&L in USD per one-lot)

| Cell | Period | Class | n | net v3 | net E020 | diff | cancelled | delayed | same | earlier |
|---|---|---|---|---|---|---|---|---|---|---|
| 1-1 | development | L | 10 | -1022.68 | -3255.05 | -2232.37 | 1 | 9 | 0 | 0 |
| 1-1 | development | M | 16 | -1268.19 | 668.73 | 1936.92 | 16 | 0 | 0 | 0 |
| 1-1 | development | not stopped (v3) | 43 | 1815.73 | 1815.73 | 0.00 | 0 | 0 | 0 | 0 |
| 1-1 | reference | L | 2 | -193.92 | -782.98 | -589.06 | 0 | 2 | 0 | 0 |
| 1-1 | reference | M | 6 | -498.42 | 254.21 | 752.63 | 6 | 0 | 0 | 0 |
| 1-1 | reference | not stopped (v3) | 34 | 1453.65 | 1453.65 | 0.00 | 0 | 0 | 0 | 0 |
| 1-1 | combined | L | 12 | -1216.59 | -4038.03 | -2821.43 | 1 | 11 | 0 | 0 |
| 1-1 | combined | M | 22 | -1766.61 | 922.95 | 2689.55 | 22 | 0 | 0 | 0 |
| 1-1 | combined | not stopped (v3) | 77 | 3269.38 | 3269.38 | 0.00 | 0 | 0 | 0 | 0 |
| 0.6-0.6 | development | L | 11 | -707.02 | -3102.65 | -2395.63 | 1 | 10 | 0 | 0 |
| 0.6-0.6 | development | M | 17 | -783.16 | 373.69 | 1156.84 | 17 | 0 | 0 | 0 |
| 0.6-0.6 | development | not stopped (v3) | 41 | 890.05 | 890.05 | 0.00 | 0 | 0 | 0 | 0 |
| 0.6-0.6 | reference | L | 3 | -191.48 | -931.69 | -740.22 | 0 | 3 | 0 | 0 |
| 0.6-0.6 | reference | M | 7 | -359.36 | 152.23 | 511.59 | 7 | 0 | 0 | 0 |
| 0.6-0.6 | reference | not stopped (v3) | 32 | 713.83 | 713.83 | 0.00 | 0 | 0 | 0 | 0 |
| 0.6-0.6 | combined | L | 14 | -898.49 | -4034.34 | -3135.85 | 1 | 13 | 0 | 0 |
| 0.6-0.6 | combined | M | 24 | -1142.52 | 525.92 | 1668.44 | 24 | 0 | 0 | 0 |
| 0.6-0.6 | combined | not stopped (v3) | 73 | 1603.88 | 1603.88 | 0.00 | 0 | 0 | 0 | 0 |
| 0.6-1.0 | development | L | 12 | -757.69 | -3925.49 | -3167.80 | 2 | 10 | 0 | 0 |
| 0.6-1.0 | development | M | 45 | -2285.18 | 989.80 | 3274.98 | 45 | 0 | 0 | 0 |
| 0.6-1.0 | development | not stopped (v3) | 12 | 257.51 | 257.51 | 0.00 | 0 | 0 | 0 | 0 |
| 0.6-1.0 | reference | L | 4 | -179.18 | -1133.25 | -954.07 | 1 | 3 | 0 | 0 |
| 0.6-1.0 | reference | M | 20 | -1037.10 | 445.30 | 1482.39 | 20 | 0 | 0 | 0 |
| 0.6-1.0 | reference | not stopped (v3) | 18 | 389.78 | 389.78 | 0.00 | 0 | 0 | 0 | 0 |
| 0.6-1.0 | combined | L | 16 | -936.87 | -5058.73 | -4121.86 | 3 | 13 | 0 | 0 |
| 0.6-1.0 | combined | M | 65 | -3322.28 | 1435.09 | 4757.37 | 65 | 0 | 0 | 0 |
| 0.6-1.0 | combined | not stopped (v3) | 30 | 647.29 | 647.29 | 0.00 | 0 | 0 | 0 | 0 |
| 1.0-0.6 | development | L | 10 | -905.66 | -2480.69 | -1575.04 | 1 | 9 | 0 | 0 |
| 1.0-0.6 | development | M | 6 | -449.40 | 258.61 | 708.01 | 6 | 0 | 0 | 0 |
| 1.0-0.6 | development | not stopped (v3) | 53 | 2175.51 | 2175.51 | 0.00 | 0 | 0 | 0 | 0 |
| 1.0-0.6 | reference | L | 1 | -165.28 | -552.50 | -387.22 | 0 | 1 | 0 | 0 |
| 1.0-0.6 | reference | M | 2 | -120.25 | 85.21 | 205.46 | 2 | 0 | 0 | 0 |
| 1.0-0.6 | reference | not stopped (v3) | 39 | 1666.91 | 1666.91 | 0.00 | 0 | 0 | 0 | 0 |
| 1.0-0.6 | combined | L | 11 | -1070.93 | -3033.19 | -1962.26 | 1 | 10 | 0 | 0 |
| 1.0-0.6 | combined | M | 8 | -569.65 | 343.82 | 913.47 | 8 | 0 | 0 | 0 |
| 1.0-0.6 | combined | not stopped (v3) | 92 | 3842.42 | 3842.42 | 0.00 | 0 | 0 | 0 | 0 |

## Tail: are many small gains offset by a few large losses? (per-trade E020 - v3)

| Cell | Period | improved n / sum | worsened n / sum | total | worst 3 diffs | E020 losses beyond v3's worst | few large offset many |
|---|---|---|---|---|---|---|---|
| 1-1 | development | 17 / 2006.97 | 9 / -2302.42 | -295.45 | -896.90 | 9 | yes |
| 1-1 | reference | 6 / 752.63 | 2 / -589.06 | 163.57 | -589.06 | 2 | no |
| 1-1 | combined | 23 / 2759.60 | 11 / -2891.48 | -131.88 | -1018.48 | 11 | yes |
| 0.6-0.6 | development | 18 / 1176.41 | 10 / -2415.20 | -1238.79 | -1203.84 | 10 | yes |
| 0.6-0.6 | reference | 7 / 511.59 | 3 / -740.22 | -228.62 | -740.22 | 3 | yes |
| 0.6-0.6 | combined | 25 / 1688.01 | 13 / -3155.42 | -1467.41 | -1421.09 | 13 | yes |
| 0.6-1.0 | development | 46 / 3338.31 | 11 / -3231.13 | 107.18 | -1230.37 | 10 | no |
| 0.6-1.0 | reference | 21 / 1540.80 | 3 / -1012.47 | 528.33 | -1012.47 | 3 | no |
| 0.6-1.0 | combined | 67 / 4879.11 | 14 / -4243.60 | 635.51 | -1311.78 | 13 | no |
| 1.0-0.6 | development | 7 / 786.60 | 9 / -1653.62 | -867.03 | -1123.02 | 9 | no |
| 1.0-0.6 | reference | 2 / 205.46 | 1 / -387.22 | -181.76 | -387.22 | 1 | yes |
| 1.0-0.6 | combined | 9 / 992.06 | 10 / -2040.84 | -1048.79 | -1235.63 | 9 | no |

"Few large offset many" (descriptive): more trades improved than worsened, yet the total difference is <= 0.

## M and L trades (each cell's own v3 stops; diff > 0 = smaller loss)

| Cell | Period | M n | M v3 | M E020 | M diff | L n | L v3 | L E020 | L diff |
|---|---|---|---|---|---|---|---|---|---|
| 1-1 | development | 16 | -1268.19 | 668.73 | 1936.92 | 10 | -1022.68 | -3255.05 | -2232.37 |
| 1-1 | reference | 6 | -498.42 | 254.21 | 752.63 | 2 | -193.92 | -782.98 | -589.06 |
| 1-1 | combined | 22 | -1766.61 | 922.95 | 2689.55 | 12 | -1216.59 | -4038.03 | -2821.43 |
| 0.6-0.6 | development | 17 | -783.16 | 373.69 | 1156.84 | 11 | -707.02 | -3102.65 | -2395.63 |
| 0.6-0.6 | reference | 7 | -359.36 | 152.23 | 511.59 | 3 | -191.48 | -931.69 | -740.22 |
| 0.6-0.6 | combined | 24 | -1142.52 | 525.92 | 1668.44 | 14 | -898.49 | -4034.34 | -3135.85 |
| 0.6-1.0 | development | 45 | -2285.18 | 989.80 | 3274.98 | 12 | -757.69 | -3925.49 | -3167.80 |
| 0.6-1.0 | reference | 20 | -1037.10 | 445.30 | 1482.39 | 4 | -179.18 | -1133.25 | -954.07 |
| 0.6-1.0 | combined | 65 | -3322.28 | 1435.09 | 4757.37 | 16 | -936.87 | -5058.73 | -4121.86 |
| 1.0-0.6 | development | 6 | -449.40 | 258.61 | 708.01 | 10 | -905.66 | -2480.69 | -1575.04 |
| 1.0-0.6 | reference | 2 | -120.25 | 85.21 | 205.46 | 1 | -165.28 | -552.50 | -387.22 |
| 1.0-0.6 | combined | 8 | -569.65 | 343.82 | 913.47 | 11 | -1070.93 | -3033.19 | -1962.26 |

## v3's winning trades

| Cell | Period | v3 winners | changed | became losses | net v3 | net E020 | diff |
|---|---|---|---|---|---|---|---|
| 1-1 | development | 43 | 0 | 0 | 1815.73 | 1815.73 | 0.00 |
| 1-1 | reference | 34 | 0 | 0 | 1453.65 | 1453.65 | 0.00 |
| 1-1 | combined | 77 | 0 | 0 | 3269.38 | 3269.38 | 0.00 |
| 0.6-0.6 | development | 41 | 0 | 0 | 890.05 | 890.05 | 0.00 |
| 0.6-0.6 | reference | 32 | 0 | 0 | 713.83 | 713.83 | 0.00 |
| 0.6-0.6 | combined | 73 | 0 | 0 | 1603.88 | 1603.88 | 0.00 |
| 0.6-1.0 | development | 12 | 0 | 0 | 257.51 | 257.51 | 0.00 |
| 0.6-1.0 | reference | 18 | 0 | 0 | 389.78 | 389.78 | 0.00 |
| 0.6-1.0 | combined | 30 | 0 | 0 | 647.29 | 647.29 | 0.00 |
| 1.0-0.6 | development | 53 | 0 | 0 | 2175.51 | 2175.51 | 0.00 |
| 1.0-0.6 | reference | 39 | 0 | 0 | 1666.91 | 1666.91 | 0.00 |
| 1.0-0.6 | combined | 92 | 0 | 0 | 3842.42 | 3842.42 | 0.00 |

## Holding time and risk (trades E020 held longer or shorter than v3)

| Cell | Period | longer n | extra min | diff | improved / worsened | worst diff | shorter n | min | diff |
|---|---|---|---|---|---|---|---|---|---|
| 1-1 | development | 26 | 3225 | -295.45 | 17 / 9 | -329.97 | 0 | 0 | 0.00 |
| 1-1 | reference | 8 | 1115 | 163.57 | 6 / 2 | -391.68 | 0 | 0 | 0.00 |
| 1-1 | combined | 34 | 4340 | -131.88 | 23 / 11 | -391.68 | 0 | 0 | 0.00 |
| 0.6-0.6 | development | 28 | 3430 | -1238.79 | 18 / 10 | -538.78 | 0 | 0 | 0.00 |
| 0.6-0.6 | reference | 10 | 1235 | -228.62 | 7 / 3 | -511.41 | 0 | 0 | 0.00 |
| 0.6-0.6 | combined | 38 | 4665 | -1467.41 | 25 / 13 | -538.78 | 0 | 0 | 0.00 |
| 0.6-1.0 | development | 57 | 8430 | 107.18 | 46 / 11 | -430.60 | 0 | 0 | 0.00 |
| 0.6-1.0 | reference | 24 | 3905 | 528.33 | 21 / 3 | -479.02 | 0 | 0 | 0.00 |
| 0.6-1.0 | combined | 81 | 12335 | 635.51 | 67 / 14 | -479.02 | 0 | 0 | 0.00 |
| 1.0-0.6 | development | 16 | 1210 | -867.03 | 7 / 9 | -538.78 | 0 | 0 | 0.00 |
| 1.0-0.6 | reference | 3 | 415 | -181.76 | 2 / 1 | -387.22 | 0 | 0 | 0.00 |
| 1.0-0.6 | combined | 19 | 1625 | -1048.79 | 9 / 10 | -538.78 | 0 | 0 | 0.00 |

## Dependence on the largest gains

| Cell | Period | total diff | top 3 gains | total without top 3 |
|---|---|---|---|---|
| 1-1 | development | -295.45 | 511.90 | -807.35 |
| 1-1 | reference | 163.57 | 396.34 | -232.77 |
| 1-1 | combined | -131.88 | 511.90 | -643.78 |
| 0.6-0.6 | development | -1238.79 | 239.98 | -1478.77 |
| 0.6-0.6 | reference | -228.62 | 241.98 | -470.61 |
| 0.6-0.6 | combined | -1467.41 | 247.65 | -1715.07 |
| 0.6-1.0 | development | 107.18 | 357.27 | -250.09 |
| 0.6-1.0 | reference | 528.33 | 322.40 | 205.92 |
| 0.6-1.0 | combined | 635.51 | 383.38 | 252.13 |
| 1.0-0.6 | development | -867.03 | 391.51 | -1258.54 |
| 1.0-0.6 | reference | -181.76 | 205.46 | -387.22 |
| 1.0-0.6 | combined | -1048.79 | 391.51 | -1440.30 |

## Worst 5 trades (combined period)

Cell 1-1, E020's worst five (v3 on the same entry):

- 2026-09-28 10:55:00 CALL: E020 -498.56 STOP_LOSS; v3 -106.88 STOP_LOSS
- 2026-06-09 11:15:00 PUT: E020 -480.24 STOP_LOSS; v3 -150.27 STOP_LOSS
- 2026-06-17 14:05:00 CALL: E020 -428.18 STOP_LOSS; v3 -189.82 STOP_LOSS
- 2026-07-02 10:00:00 PUT: E020 -420.69 STOP_LOSS; v3 -123.87 STOP_LOSS
- 2026-06-22 10:00:00 PUT: E020 -352.84 STOP_LOSS; v3 -90.20 STOP_LOSS

Cell 1-1, v3's worst five (E020 on the same entry):

- 2026-06-17 14:05:00 CALL: v3 -189.82 STOP_LOSS; E020 -428.18 STOP_LOSS
- 2026-06-01 10:00:00 CALL: v3 -171.30 STOP_LOSS; E020 43.30 TAKE_PROFIT
- 2026-06-09 11:15:00 PUT: v3 -150.27 STOP_LOSS; E020 -480.24 STOP_LOSS
- 2026-07-02 10:00:00 PUT: v3 -123.87 STOP_LOSS; E020 -420.69 STOP_LOSS
- 2026-09-28 10:55:00 CALL: v3 -106.88 STOP_LOSS; E020 -498.56 STOP_LOSS

Cell 0.6-0.6, E020's worst five (v3 on the same entry):

- 2026-06-09 11:15:00 PUT: E020 -632.94 STOP_LOSS; v3 -94.16 STOP_LOSS
- 2026-09-28 10:55:00 CALL: E020 -579.53 STOP_LOSS; v3 -68.13 STOP_LOSS
- 2026-07-02 10:00:00 PUT: E020 -449.22 STOP_LOSS; v3 -78.32 STOP_LOSS
- 2026-06-17 14:05:00 CALL: E020 -392.51 STOP_LOSS; v3 -117.89 STOP_LOSS
- 2026-05-21 10:20:00 CALL: E020 -370.02 STOP_LOSS; v3 -75.87 STOP_LOSS

Cell 0.6-0.6, v3's worst five (E020 on the same entry):

- 2026-06-17 14:05:00 CALL: v3 -117.89 STOP_LOSS; E020 -392.51 STOP_LOSS
- 2026-06-09 11:15:00 PUT: v3 -94.16 STOP_LOSS; E020 -632.94 STOP_LOSS
- 2026-07-02 10:00:00 PUT: v3 -78.32 STOP_LOSS; E020 -449.22 STOP_LOSS
- 2026-05-21 10:20:00 CALL: v3 -75.87 STOP_LOSS; E020 -370.02 STOP_LOSS
- 2026-09-28 10:55:00 CALL: v3 -68.13 STOP_LOSS; E020 -579.53 STOP_LOSS

Cell 0.6-1.0, E020's worst five (v3 on the same entry):

- 2026-09-28 10:55:00 CALL: E020 -525.60 STOP_LOSS; v3 -46.57 STOP_LOSS
- 2026-06-09 11:15:00 PUT: E020 -505.24 STOP_LOSS; v3 -74.64 STOP_LOSS
- 2026-06-17 14:05:00 CALL: E020 -449.89 STOP_LOSS; v3 -211.54 STOP_LOSS
- 2026-07-02 10:00:00 PUT: E020 -447.49 STOP_LOSS; v3 -45.34 STOP_LOSS
- 2026-05-21 10:20:00 CALL: E020 -438.77 STOP_LOSS; v3 -41.15 STOP_LOSS

Cell 0.6-1.0, v3's worst five (E020 on the same entry):

- 2026-06-17 14:05:00 CALL: v3 -211.54 STOP_LOSS; E020 -449.89 STOP_LOSS
- 2026-05-18 12:25:00 PUT: v3 -114.10 STOP_LOSS; E020 22.61 TAKE_PROFIT
- 2026-09-25 10:00:00 PUT: v3 -110.33 STOP_LOSS; E020 17.34 TAKE_PROFIT
- 2026-08-28 10:00:00 CALL: v3 -98.21 STOP_LOSS; E020 20.79 TAKE_PROFIT
- 2026-06-09 11:15:00 PUT: v3 -74.64 STOP_LOSS; E020 -505.24 STOP_LOSS

Cell 1.0-0.6, E020's worst five (v3 on the same entry):

- 2026-06-09 11:15:00 PUT: E020 -607.94 STOP_LOSS; v3 -69.16 STOP_LOSS
- 2026-09-28 10:55:00 CALL: E020 -552.50 STOP_LOSS; v3 -165.28 STOP_LOSS
- 2026-07-02 10:00:00 PUT: E020 -422.42 STOP_LOSS; v3 -112.79 STOP_LOSS
- 2026-06-17 14:05:00 CALL: E020 -370.79 STOP_LOSS; v3 -96.18 STOP_LOSS
- 2026-06-22 10:00:00 PUT: E020 -211.64 STOP_LOSS; v3 -120.71 STOP_LOSS

Cell 1.0-0.6, v3's worst five (E020 on the same entry):

- 2026-09-28 10:55:00 CALL: v3 -165.28 STOP_LOSS; E020 -552.50 STOP_LOSS
- 2026-06-22 10:00:00 PUT: v3 -120.71 STOP_LOSS; E020 -211.64 STOP_LOSS
- 2026-07-02 10:00:00 PUT: v3 -112.79 STOP_LOSS; E020 -422.42 STOP_LOSS
- 2026-05-13 10:05:00 CALL: v3 -105.46 STOP_LOSS; E020 -181.98 STOP_LOSS
- 2026-05-19 10:20:00 CALL: v3 -101.43 STOP_LOSS; E020 -177.43 STOP_LOSS

## Every trade: class x exit change (combined period; n / diff)

| Cell | Class | stop same time | stop delayed | stop earlier | stop cancelled | new stop | other change | unchanged |
|---|---|---|---|---|---|---|---|---|
| 1-1 | L | - | 11 / -2891.48 | - | 1 / 70.05 | - | - | - |
| 1-1 | M | - | - | - | 22 / 2689.55 | - | - | - |
| 1-1 | not stopped (v3) | - | - | - | - | - | - | 77 / 0.00 |
| 0.6-0.6 | L | - | 13 / -3155.42 | - | 1 / 19.57 | - | - | - |
| 0.6-0.6 | M | - | - | - | 24 / 1668.44 | - | - | - |
| 0.6-0.6 | not stopped (v3) | - | - | - | - | - | - | 73 / 0.00 |
| 0.6-1.0 | L | - | 13 / -4237.78 | - | 3 / 115.91 | - | - | - |
| 0.6-1.0 | M | - | - | - | 65 / 4757.37 | - | - | - |
| 0.6-1.0 | not stopped (v3) | - | - | - | - | - | - | 30 / 0.00 |
| 1.0-0.6 | L | - | 10 / -2040.84 | - | 1 / 78.59 | - | - | - |
| 1.0-0.6 | M | - | - | - | 8 / 913.47 | - | - | - |
| 1.0-0.6 | not stopped (v3) | - | - | - | - | - | - | 92 / 0.00 |

## Every trade, base cell 1-1 (111 trades; all cells in the JSON)

| Date | Entry | Side | Class | Change | v3 exit | v3 net | E020 exit | E020 net | diff | hold +min |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-04-09 | 10:10:00 | CALL | M | stop cancelled | STOP_LOSS 11:55:00 | -100.88 | TAKE_PROFIT 15:45:00 | 53.77 | 154.64 | 230 |
| 2026-04-13 | 10:05:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 12:25:00 | 44.58 | TAKE_PROFIT 12:25:00 | 44.58 | 0.00 | 0 |
| 2026-04-15 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 15:45:00 | 58.62 | TAKE_PROFIT 15:45:00 | 58.62 | 0.00 | 0 |
| 2026-04-16 | 10:40:00 | CALL | M | stop cancelled | STOP_LOSS 11:10:00 | -75.08 | TAKE_PROFIT 14:00:00 | 42.79 | 117.87 | 170 |
| 2026-04-20 | 10:20:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 11:10:00 | 47.91 | TAKE_PROFIT 11:10:00 | 47.91 | 0.00 | 0 |
| 2026-04-22 | 10:30:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 13:40:00 | 38.51 | TAKE_PROFIT 13:40:00 | 38.51 | 0.00 | 0 |
| 2026-04-23 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 13:00:00 | 46.61 | TAKE_PROFIT 13:00:00 | 46.61 | 0.00 | 0 |
| 2026-04-27 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 12:35:00 | 35.83 | TAKE_PROFIT 12:35:00 | 35.83 | 0.00 | 0 |
| 2026-04-29 | 11:15:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 12:35:00 | 43.86 | TAKE_PROFIT 12:35:00 | 43.86 | 0.00 | 0 |
| 2026-05-01 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 13:45:00 | 32.48 | TAKE_PROFIT 13:45:00 | 32.48 | 0.00 | 0 |
| 2026-05-04 | 10:20:00 | PUT | L | stop delayed | STOP_LOSS 11:20:00 | -84.58 | STOP_LOSS 12:10:00 | -310.85 | -226.27 | 50 |
| 2026-05-06 | 12:55:00 | CALL | L | stop cancelled | STOP_LOSS 14:20:00 | -89.09 | TIME 15:45:00 | -19.05 | 70.05 | 85 |
| 2026-05-07 | 12:20:00 | CALL | M | stop cancelled | STOP_LOSS 12:25:00 | -51.87 | TAKE_PROFIT 13:30:00 | 37.87 | 89.74 | 65 |
| 2026-05-11 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 13:00:00 | 44.34 | TAKE_PROFIT 13:00:00 | 44.34 | 0.00 | 0 |
| 2026-05-13 | 10:05:00 | CALL | L | stop delayed | STOP_LOSS 11:40:00 | -72.93 | STOP_LOSS 13:10:00 | -343.03 | -270.10 | 90 |
| 2026-05-14 | 10:00:00 | CALL | M | stop cancelled | STOP_LOSS 10:20:00 | -73.80 | TAKE_PROFIT 15:30:00 | 55.03 | 128.83 | 310 |
| 2026-05-18 | 12:25:00 | PUT | M | stop cancelled | STOP_LOSS 12:30:00 | -90.59 | TAKE_PROFIT 14:00:00 | 36.77 | 127.36 | 90 |
| 2026-05-19 | 10:20:00 | CALL | L | stop delayed | STOP_LOSS 12:45:00 | -86.56 | STOP_LOSS 13:25:00 | -337.19 | -250.62 | 40 |
| 2026-05-20 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 10:55:00 | 41.05 | TAKE_PROFIT 10:55:00 | 41.05 | 0.00 | 0 |
| 2026-05-21 | 10:20:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 12:50:00 | 39.34 | TAKE_PROFIT 12:50:00 | 39.34 | 0.00 | 0 |
| 2026-05-22 | 10:05:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 13:20:00 | 40.06 | TAKE_PROFIT 13:20:00 | 40.06 | 0.00 | 0 |
| 2026-05-26 | 11:05:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 11:45:00 | 33.59 | TAKE_PROFIT 11:45:00 | 33.59 | 0.00 | 0 |
| 2026-05-27 | 12:40:00 | PUT | M | stop cancelled | STOP_LOSS 13:10:00 | -84.45 | TAKE_PROFIT 14:20:00 | 32.86 | 117.31 | 70 |
| 2026-05-28 | 10:05:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 10:55:00 | 42.22 | TAKE_PROFIT 10:55:00 | 42.22 | 0.00 | 0 |
| 2026-06-01 | 10:00:00 | CALL | M | stop cancelled | STOP_LOSS 13:45:00 | -171.30 | TAKE_PROFIT 15:40:00 | 43.30 | 214.61 | 115 |
| 2026-06-02 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:10:00 | 40.72 | TAKE_PROFIT 11:10:00 | 40.72 | 0.00 | 0 |
| 2026-06-03 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 11:50:00 | 47.46 | TAKE_PROFIT 11:50:00 | 47.46 | 0.00 | 0 |
| 2026-06-04 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:10:00 | 45.16 | TAKE_PROFIT 11:10:00 | 45.16 | 0.00 | 0 |
| 2026-06-05 | 10:00:00 | CALL | M | stop cancelled | STOP_LOSS 10:10:00 | -69.60 | TAKE_PROFIT 11:35:00 | 43.22 | 112.82 | 85 |
| 2026-06-09 | 11:15:00 | PUT | L | stop delayed | STOP_LOSS 11:25:00 | -150.27 | STOP_LOSS 11:30:00 | -480.24 | -329.97 | 5 |
| 2026-06-10 | 10:00:00 | PUT | L | stop delayed | STOP_LOSS 11:00:00 | -67.03 | STOP_LOSS 14:55:00 | -319.73 | -252.70 | 235 |
| 2026-06-15 | 10:05:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:40:00 | 37.76 | TAKE_PROFIT 11:40:00 | 37.76 | 0.00 | 0 |
| 2026-06-16 | 10:05:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 10:35:00 | 40.35 | TAKE_PROFIT 10:35:00 | 40.35 | 0.00 | 0 |
| 2026-06-17 | 14:05:00 | CALL | L | stop delayed | STOP_LOSS 14:10:00 | -189.82 | STOP_LOSS 14:20:00 | -428.18 | -238.36 | 10 |
| 2026-06-22 | 10:00:00 | PUT | L | stop delayed | STOP_LOSS 10:25:00 | -90.20 | STOP_LOSS 10:45:00 | -352.84 | -262.64 | 20 |
| 2026-06-23 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 12:30:00 | 40.38 | TAKE_PROFIT 12:30:00 | 40.38 | 0.00 | 0 |
| 2026-06-26 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:10:00 | 37.31 | TAKE_PROFIT 11:10:00 | 37.31 | 0.00 | 0 |
| 2026-06-29 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 10:15:00 | 61.52 | TAKE_PROFIT 10:15:00 | 61.52 | 0.00 | 0 |
| 2026-06-30 | 10:35:00 | PUT | M | stop cancelled | STOP_LOSS 10:55:00 | -61.47 | TAKE_PROFIT 12:15:00 | 35.44 | 96.91 | 80 |
| 2026-07-01 | 10:05:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:05:00 | 36.69 | TAKE_PROFIT 11:05:00 | 36.69 | 0.00 | 0 |
| 2026-07-02 | 10:00:00 | PUT | L | stop delayed | STOP_LOSS 10:30:00 | -123.87 | STOP_LOSS 11:10:00 | -420.69 | -296.83 | 40 |
| 2026-07-06 | 10:00:00 | CALL | M | stop cancelled | STOP_LOSS 10:30:00 | -64.61 | TAKE_PROFIT 15:35:00 | 40.31 | 104.92 | 305 |
| 2026-07-07 | 10:05:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 10:35:00 | 49.60 | TAKE_PROFIT 10:35:00 | 49.60 | 0.00 | 0 |
| 2026-07-08 | 10:30:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 11:25:00 | 57.47 | TAKE_PROFIT 11:25:00 | 57.47 | 0.00 | 0 |
| 2026-07-09 | 10:00:00 | PUT | M | stop cancelled | STOP_LOSS 10:20:00 | -103.12 | TAKE_PROFIT 11:45:00 | 39.53 | 142.65 | 85 |
| 2026-07-13 | 10:00:00 | PUT | L | stop delayed | STOP_LOSS 10:20:00 | -68.33 | STOP_LOSS 15:30:00 | -243.26 | -174.93 | 310 |
| 2026-07-15 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 11:15:00 | 48.33 | TAKE_PROFIT 11:15:00 | 48.33 | 0.00 | 0 |
| 2026-07-16 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 10:45:00 | 36.48 | TAKE_PROFIT 10:45:00 | 36.48 | 0.00 | 0 |
| 2026-07-20 | 10:15:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 12:45:00 | 45.90 | TAKE_PROFIT 12:45:00 | 45.90 | 0.00 | 0 |
| 2026-07-21 | 10:00:00 | CALL | M | stop cancelled | STOP_LOSS 11:30:00 | -68.32 | TAKE_PROFIT 14:35:00 | 46.09 | 114.41 | 185 |
| 2026-07-23 | 12:30:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 15:25:00 | 44.07 | TAKE_PROFIT 15:25:00 | 44.07 | 0.00 | 0 |
| 2026-07-24 | 10:10:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:15:00 | 44.83 | TAKE_PROFIT 11:15:00 | 44.83 | 0.00 | 0 |
| 2026-07-28 | 10:30:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:20:00 | 42.48 | TAKE_PROFIT 11:20:00 | 42.48 | 0.00 | 0 |
| 2026-07-29 | 13:05:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 14:05:00 | 43.49 | TAKE_PROFIT 14:05:00 | 43.49 | 0.00 | 0 |
| 2026-08-03 | 10:30:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:50:00 | 35.35 | TAKE_PROFIT 11:50:00 | 35.35 | 0.00 | 0 |
| 2026-08-04 | 14:10:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 15:30:00 | 38.34 | TAKE_PROFIT 15:30:00 | 38.34 | 0.00 | 0 |
| 2026-08-05 | 10:05:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 10:40:00 | 39.54 | TAKE_PROFIT 10:40:00 | 39.54 | 0.00 | 0 |
| 2026-08-06 | 10:00:00 | PUT | M | stop cancelled | STOP_LOSS 11:45:00 | -63.62 | TAKE_PROFIT 14:15:00 | 41.72 | 105.34 | 150 |
| 2026-08-07 | 10:20:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:30:00 | 41.02 | TAKE_PROFIT 11:30:00 | 41.02 | 0.00 | 0 |
| 2026-08-11 | 10:00:00 | PUT | M | stop cancelled | STOP_LOSS 13:15:00 | -56.66 | TAKE_PROFIT 15:15:00 | 34.11 | 90.76 | 120 |
| 2026-08-12 | 10:25:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 13:05:00 | 36.82 | TAKE_PROFIT 13:05:00 | 36.82 | 0.00 | 0 |
| 2026-08-13 | 10:45:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 11:15:00 | 36.96 | TAKE_PROFIT 11:15:00 | 36.96 | 0.00 | 0 |
| 2026-08-17 | 12:05:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 13:10:00 | 40.97 | TAKE_PROFIT 13:10:00 | 40.97 | 0.00 | 0 |
| 2026-08-18 | 10:05:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 12:50:00 | 33.66 | TAKE_PROFIT 12:50:00 | 33.66 | 0.00 | 0 |
| 2026-08-24 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 12:00:00 | 41.66 | TAKE_PROFIT 12:00:00 | 41.66 | 0.00 | 0 |
| 2026-08-25 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 10:50:00 | 36.95 | TAKE_PROFIT 10:50:00 | 36.95 | 0.00 | 0 |
| 2026-08-26 | 10:00:00 | PUT | M | stop cancelled | STOP_LOSS 10:30:00 | -60.64 | TAKE_PROFIT 13:55:00 | 39.11 | 99.75 | 205 |
| 2026-08-28 | 10:00:00 | CALL | M | stop cancelled | STOP_LOSS 10:45:00 | -72.18 | TAKE_PROFIT 12:00:00 | 46.81 | 118.99 | 75 |
| 2026-08-31 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 12:00:00 | 45.45 | TAKE_PROFIT 12:00:00 | 45.45 | 0.00 | 0 |
| 2026-09-01 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 10:35:00 | 39.48 | TAKE_PROFIT 10:35:00 | 39.48 | 0.00 | 0 |
| 2026-09-02 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 10:35:00 | 38.75 | TAKE_PROFIT 10:35:00 | 38.75 | 0.00 | 0 |
| 2026-09-03 | 10:00:00 | CALL | L | stop delayed | STOP_LOSS 11:15:00 | -87.04 | STOP_LOSS 14:05:00 | -284.42 | -197.38 | 170 |
| 2026-09-04 | 10:05:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 10:45:00 | 50.39 | TAKE_PROFIT 10:45:00 | 50.39 | 0.00 | 0 |
| 2026-09-08 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 12:15:00 | 50.35 | TAKE_PROFIT 12:15:00 | 50.35 | 0.00 | 0 |
| 2026-09-09 | 10:00:00 | PUT | M | stop cancelled | STOP_LOSS 11:15:00 | -88.00 | TAKE_PROFIT 13:50:00 | 41.81 | 129.81 | 155 |
| 2026-09-10 | 10:40:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 13:55:00 | 33.86 | TAKE_PROFIT 13:55:00 | 33.86 | 0.00 | 0 |
| 2026-09-16 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 12:50:00 | 34.14 | TAKE_PROFIT 12:50:00 | 34.14 | 0.00 | 0 |
| 2026-09-17 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 13:25:00 | 43.52 | TAKE_PROFIT 13:25:00 | 43.52 | 0.00 | 0 |
| 2026-09-21 | 10:15:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:15:00 | 36.30 | TAKE_PROFIT 11:15:00 | 36.30 | 0.00 | 0 |
| 2026-09-22 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 11:35:00 | 49.26 | TAKE_PROFIT 11:35:00 | 49.26 | 0.00 | 0 |
| 2026-09-23 | 10:05:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 11:30:00 | 51.79 | TAKE_PROFIT 11:30:00 | 51.79 | 0.00 | 0 |
| 2026-09-24 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 12:20:00 | 39.20 | TAKE_PROFIT 12:20:00 | 39.20 | 0.00 | 0 |
| 2026-09-25 | 10:00:00 | PUT | M | stop cancelled | STOP_LOSS 10:05:00 | -87.78 | TAKE_PROFIT 12:05:00 | 37.79 | 125.57 | 120 |
| 2026-09-28 | 10:55:00 | CALL | L | stop delayed | STOP_LOSS 11:10:00 | -106.88 | STOP_LOSS 12:30:00 | -498.56 | -391.68 | 80 |
| 2026-09-29 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 11:20:00 | 40.45 | TAKE_PROFIT 11:20:00 | 40.45 | 0.00 | 0 |
| 2026-10-01 | 12:30:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 13:20:00 | 30.21 | TAKE_PROFIT 13:20:00 | 30.21 | 0.00 | 0 |
| 2026-10-05 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:00:00 | 41.16 | TAKE_PROFIT 11:00:00 | 41.16 | 0.00 | 0 |
| 2026-10-06 | 10:25:00 | CALL | M | stop cancelled | STOP_LOSS 11:15:00 | -81.70 | TAKE_PROFIT 13:15:00 | 54.04 | 135.74 | 120 |
| 2026-10-07 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 15:05:00 | 56.17 | TAKE_PROFIT 15:05:00 | 56.17 | 0.00 | 0 |
| 2026-10-08 | 10:00:00 | PUT | M | stop cancelled | STOP_LOSS 13:05:00 | -90.77 | TAKE_PROFIT 14:30:00 | 40.00 | 130.78 | 85 |
| 2026-10-09 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:20:00 | 37.52 | TAKE_PROFIT 11:20:00 | 37.52 | 0.00 | 0 |
| 2026-10-12 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 12:25:00 | 45.76 | TAKE_PROFIT 12:25:00 | 45.76 | 0.00 | 0 |
| 2026-10-13 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 13:40:00 | 35.35 | TAKE_PROFIT 13:40:00 | 35.35 | 0.00 | 0 |
| 2026-10-14 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 11:05:00 | 40.30 | TAKE_PROFIT 11:05:00 | 40.30 | 0.00 | 0 |
| 2026-10-15 | 10:05:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:00:00 | 44.03 | TAKE_PROFIT 11:00:00 | 44.03 | 0.00 | 0 |
| 2026-10-16 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 11:10:00 | 54.26 | TAKE_PROFIT 11:10:00 | 54.26 | 0.00 | 0 |
| 2026-10-19 | 10:15:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:35:00 | 39.56 | TAKE_PROFIT 11:35:00 | 39.56 | 0.00 | 0 |
| 2026-10-20 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 10:30:00 | 48.06 | TAKE_PROFIT 10:30:00 | 48.06 | 0.00 | 0 |
| 2026-10-21 | 10:00:00 | PUT | M | stop cancelled | STOP_LOSS 10:15:00 | -66.65 | TAKE_PROFIT 11:35:00 | 41.58 | 108.23 | 80 |
| 2026-10-22 | 10:00:00 | PUT | M | stop cancelled | STOP_LOSS 10:25:00 | -83.52 | TAKE_PROFIT 15:30:00 | 38.98 | 122.49 | 305 |
| 2026-10-23 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:30:00 | 44.14 | TAKE_PROFIT 11:30:00 | 44.14 | 0.00 | 0 |
| 2026-10-26 | 10:05:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 10:55:00 | 45.48 | TAKE_PROFIT 10:55:00 | 45.48 | 0.00 | 0 |
| 2026-10-27 | 10:40:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:25:00 | 39.68 | TAKE_PROFIT 11:25:00 | 39.68 | 0.00 | 0 |
| 2026-10-28 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 12:05:00 | 40.05 | TAKE_PROFIT 12:05:00 | 40.05 | 0.00 | 0 |
| 2026-10-29 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 11:30:00 | 36.88 | TAKE_PROFIT 11:30:00 | 36.88 | 0.00 | 0 |
| 2026-11-02 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 10:30:00 | 37.53 | TAKE_PROFIT 10:30:00 | 37.53 | 0.00 | 0 |
| 2026-11-03 | 10:10:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 12:25:00 | 42.18 | TAKE_PROFIT 12:25:00 | 42.18 | 0.00 | 0 |
| 2026-11-05 | 10:00:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 10:20:00 | 51.33 | TAKE_PROFIT 10:20:00 | 51.33 | 0.00 | 0 |
| 2026-11-06 | 10:00:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 13:50:00 | 42.72 | TAKE_PROFIT 13:50:00 | 42.72 | 0.00 | 0 |
| 2026-11-23 | 11:05:00 | CALL | not stopped (v3) | unchanged | TAKE_PROFIT 12:45:00 | 54.90 | TAKE_PROFIT 12:45:00 | 54.90 | 0.00 | 0 |
| 2026-11-24 | 10:45:00 | PUT | not stopped (v3) | unchanged | TAKE_PROFIT 12:15:00 | 38.90 | TAKE_PROFIT 12:15:00 | 38.90 | 0.00 | 0 |

## Exits later than the touch's first visible step

- none
