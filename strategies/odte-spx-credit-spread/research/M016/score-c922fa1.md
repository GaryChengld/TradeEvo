# M016 scoring

- Commit `c922fa121c91252735901bf1742008054543e4fa`; clean True; core.autocrlf `false`.
- Design: `strategies/odte-spx-credit-spread/research/M016-conditional-early-exit.md` sha256 `707c4d82f0003c92cca12a3c5cd2104b2c9725a7c8f1e8863a8e6a87d4303cec`.
- Scripts (12):
  - `scripts/compare-entry-candidate.py` sha256 `beedd6f57198be550ecd2bd8c399a3298dc32e1d6ffdb9ec93cccd39cdb7ef0c`
  - `scripts/d010-realized-volatility.py` sha256 `c58982bc9509c54c346d8668cc2d6bb4b8fb76b01bd6554a92c9bc1124a4e448`
  - `scripts/d012-replacement-diagnostics.py` sha256 `67e0532c4733cbf88f73c7bfa0d1668686c40eb848ddf58ef15cb0a07b67d70a`
  - `scripts/e003-rule-ablation.py` sha256 `9d8cb53a9271378bb3585d1d2bd436eaa2c77dcc6d0f4c8ae918b11db74e5e29`
  - `scripts/e009-entry-persistence.py` sha256 `8149a29407eeb9e0555c321495a4544fcaa4606913249a3d449ca5b3a1403497`
  - `scripts/e015-cross-divergence.py` sha256 `f2ed7de26b4136bf36edb62f2082e8f9171bd1854f97921d14c241239c498229`
  - `scripts/e021-coverage.py` sha256 `de0d1ad667d172bf577da146a4bb947293e14bf1363febbd926032cd7b874d56`
  - `scripts/m011-exploration.py` sha256 `ec3abfd78984a3f5d7a5508ac4a16e4e81efaa58a1800e20ac13d55d604bd1f8`
  - `scripts/m011-v3-diagnosis.py` sha256 `d32bb3a03ab6e9c69c174fb1b475e8d670b31d84eef64cc470e2dddaca8a0955`
  - `scripts/m012-structure.py` sha256 `c88571c41d017c77692c9a74625d75283aa1a347495e2d639545cde398c4ecf3`
  - `scripts/m015-or-boundary.py` sha256 `c4e1c64edbca7a177c234658ec574124ed164d65f28fbfcbe668d6e4473fcd31`
  - `scripts/m016-conditional-early-exit.py` sha256 `1581a903a6000490a7ed77b7e6c433aa9b4bb7086b1fa85d769d45587bb18986`
- Runs: {'1-1': {'runId': '20261204-011356-60461730', 'sha256': '55c1a97a4464a612076a897fdfd58d132f2cf7ca4fadd2115aaa4da7515a3b60'}, '0.6-0.6': {'runId': '20261204-011406-c748fa3a', 'sha256': 'e8da665d9fd8610f838971e25f3a4f974123783d10d4eb1b6d97ce3f0ce4b131'}, '0.6-1.0': {'runId': '20261204-011415-c2146c24', 'sha256': '6c394e385560a21c078b3e2f6f3c300d2709c0b0e9e36c5b5a430e1c7600965a'}, '1.0-0.6': {'runId': '20261204-011423-543ac7b8', 'sha256': 'a06591edb34b7e68c2cfe8e9a461ade189de9603c944df33639ec5f1a5970916'}}.
- Configs: {'1-1': {'path': 'strategies/odte-spx-credit-spread/odte-spx-credit-spread.json', 'sha256': '7051c9138fa8a87f53f978f3d652955119a27beb86c06ea6c5792362a40e6913'}, '0.6-0.6': {'path': 'strategies/odte-spx-credit-spread/experiments/E004/a0.6-b0.6.json', 'sha256': '3acfa61f636d8350021bdc6883af2576de03c9198c39f7a04681647878631dc9'}, '0.6-1.0': {'path': 'strategies/odte-spx-credit-spread/experiments/E004/a0.6-b1.0.json', 'sha256': '18827cdba4abddd13d4a2ae5613ff53def09d227279130c37f7551b26dc379f9'}, '1.0-0.6': {'path': 'strategies/odte-spx-credit-spread/experiments/E004/a1.0-b0.6.json', 'sha256': 'e3696ee9ed3590ad731968d268dcca401c594476b8967a8e93e8b8335b386518'}}.
- Pricing config: {'path': 'config/pricing-models.json', 'sha256': '932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce'}; run pricingHash `c702a02074f5fe34c8935260227460c766e2c596f58542fb9423517c3463fed8`.
- Raw data: 111 files, overall `9b105566e58a9a96bd34a46b34db2f4e4c25a90bfd0ee39b36db96ec895e4fbe`.
- Probe: {'requests': {'path': 'C:\\Users\\Gary\\AppData\\Local\\Temp\\claude\\d95134acef11d317\\3725793c-cf47-4af4-bcaf-ed79a19697e2\\scratchpad\\m016-out\\m016-probe-requests.json', 'sha256': '97b1e5f4322266356f19b30e7e96720dc0a4cb97f9b7f18271a9a82b48a17bab'}, 'results': {'path': 'C:\\Users\\Gary\\AppData\\Local\\Temp\\claude\\d95134acef11d317\\3725793c-cf47-4af4-bcaf-ed79a19697e2\\scratchpad\\m016-out\\m016-probe-results.json', 'sha256': '05c34ffcf249f20ba40711d6674ef16f4799dc99db901f5f1073904bf301d40a'}}; JAR: {'sha256': '45e6d830beb785552f51a7fcde774c42ac396919aeab4ef58704afbdac065751'}; environment: {'python': '3.12.10', 'numpy': '1.26.4'}.

## Classification

- A: NO ADVANTAGE; B: NO ADVANTAGE; C: NO ADVANTAGE.
- Joint value (read after C's classification): NO JOINT VALUE.

| cell | signal | period | mean paired diff | 95 % interval | net | max loss | avg loss | worst 5 | worst 10 | max DD | winner early-exit rate | net improvement |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1-1 | A | development | -6.06 | -15.38..3.35 | -1050.75 | -189.82 | -31.45 | -624.14 | -871.51 | 1122.75 | 0.651 | -575.60 |
| 1-1 | A | reference | -11.68 | -21.64..-2.34 | 165.77 | -106.88 | -23.26 | -304.79 | -438.69 | 232.54 | 0.500 | -595.55 |
| 1-1 | A | combined | -8.02 | -15.13..-1.02 | -884.97 | -189.82 | -28.86 | -661.42 | -977.83 | 1124.21 | 0.584 | -1171.15 |
| 1-1 | B | development | -3.16 | -11.05..4.48 | -775.79 | -189.82 | -39.98 | -574.07 | -855.22 | 941.30 | 0.442 | -300.65 |
| 1-1 | B | reference | -7.35 | -15.98..1.06 | 386.29 | -87.78 | -30.82 | -273.52 | -437.06 | 174.32 | 0.324 | -375.02 |
| 1-1 | B | combined | -4.63 | -10.66..1.35 | -389.50 | -189.82 | -37.26 | -592.25 | -908.53 | 941.30 | 0.390 | -675.67 |
| 1-1 | C | development | -1.34 | -7.94..5.10 | -602.70 | -189.82 | -45.80 | -628.34 | -950.26 | 796.04 | 0.326 | -127.56 |
| 1-1 | C | reference | -9.15 | -18.30..-0.45 | 294.89 | -106.88 | -35.63 | -339.59 | -508.52 | 240.40 | 0.324 | -466.43 |
| 1-1 | C | combined | -4.07 | -9.66..1.36 | -307.81 | -189.82 | -42.53 | -661.42 | -1025.93 | 796.04 | 0.325 | -593.99 |
| 0.6-0.6 | A | development | -3.17 | -8.29..2.10 | -900.98 | -117.89 | -21.95 | -394.48 | -562.91 | 923.43 | 0.659 | -300.86 |
| 0.6-0.6 | A | reference | -5.13 | -11.19..0.94 | -98.42 | -68.13 | -16.35 | -202.87 | -303.22 | 173.45 | 0.531 | -261.41 |
| 0.6-0.6 | A | combined | -3.85 | -7.82..0.24 | -999.40 | -117.89 | -20.11 | -416.85 | -626.70 | 1045.69 | 0.603 | -562.27 |
| 0.6-0.6 | B | development | -1.43 | -5.74..2.99 | -736.40 | -117.89 | -27.99 | -364.44 | -553.13 | 769.32 | 0.415 | -136.28 |
| 0.6-0.6 | B | reference | -2.35 | -7.87..3.42 | 42.94 | -56.67 | -22.12 | -184.11 | -302.24 | 133.36 | 0.312 | -120.05 |
| 0.6-0.6 | B | combined | -1.76 | -5.29..1.80 | -693.47 | -117.89 | -26.18 | -375.35 | -585.12 | 769.32 | 0.370 | -256.34 |
| 0.6-0.6 | C | development | -1.32 | -4.71..2.24 | -725.47 | -117.89 | -32.56 | -424.59 | -645.64 | 756.67 | 0.317 | -125.34 |
| 0.6-0.6 | C | reference | -3.43 | -9.04..2.34 | -11.91 | -68.13 | -24.86 | -223.75 | -345.11 | 173.01 | 0.312 | -174.90 |
| 0.6-0.6 | C | combined | -2.06 | -5.11..1.13 | -737.38 | -117.89 | -30.04 | -434.36 | -688.41 | 813.29 | 0.315 | -300.24 |
| 0.6-1.0 | A | development | 2.69 | 1.35..3.89 | -2530.06 | -211.54 | -47.68 | -547.29 | -876.43 | 2530.06 | 0.083 | 255.30 |
| 0.6-1.0 | A | reference | -1.00 | -5.17..2.62 | -877.56 | -110.33 | -37.98 | -349.13 | -596.97 | 937.04 | 0.333 | -51.06 |
| 0.6-1.0 | A | combined | 1.40 | -0.41..3.16 | -3407.62 | -211.54 | -44.37 | -585.02 | -931.89 | 3407.62 | 0.233 | 204.24 |
| 0.6-1.0 | B | development | 0.92 | -0.49..1.83 | -2698.39 | -211.54 | -51.86 | -547.29 | -876.43 | 2720.72 | 0.000 | 86.96 |
| 0.6-1.0 | B | reference | 0.65 | -0.32..1.30 | -793.45 | -110.33 | -49.30 | -355.57 | -605.44 | 857.11 | 0.000 | 33.06 |
| 0.6-1.0 | B | combined | 0.82 | -0.19..1.49 | -3491.84 | -211.54 | -51.10 | -585.02 | -931.89 | 3512.33 | 0.000 | 120.02 |
| 0.6-1.0 | C | development | 0.92 | -0.49..1.83 | -2698.39 | -211.54 | -51.86 | -547.29 | -876.43 | 2720.72 | 0.000 | 86.96 |
| 0.6-1.0 | C | reference | 0.15 | -0.15..0.30 | -818.78 | -110.33 | -50.36 | -359.80 | -617.43 | 882.44 | 0.000 | 7.72 |
| 0.6-1.0 | C | combined | 0.65 | -0.31..1.24 | -3517.17 | -211.54 | -51.41 | -585.02 | -931.89 | 3537.66 | 0.000 | 94.69 |
| 1.0-0.6 | A | development | 1.35 | -5.24..7.24 | 948.75 | -96.18 | -18.26 | -348.23 | -487.71 | 189.57 | 0.302 | 128.29 |
| 1.0-0.6 | A | reference | -1.95 | -7.33..2.51 | 1281.85 | -65.10 | -15.60 | -133.67 | -106.41 | 113.54 | 0.154 | -99.53 |
| 1.0-0.6 | A | combined | 0.20 | -4.41..4.42 | 2230.60 | -96.18 | -17.68 | -361.81 | -549.37 | 189.57 | 0.239 | 28.76 |
| 1.0-0.6 | B | development | 2.63 | -4.32..9.01 | 1070.15 | -96.18 | -14.63 | -275.70 | -373.10 | 134.87 | 0.302 | 249.69 |
| 1.0-0.6 | B | reference | -1.17 | -8.36..4.18 | 1321.69 | -57.93 | -11.17 | -94.68 | -66.57 | 73.70 | 0.154 | -59.69 |
| 1.0-0.6 | B | combined | 1.30 | -3.71..6.05 | 2391.84 | -96.18 | -13.87 | -301.18 | -412.77 | 134.87 | 0.239 | 190.00 |
| 1.0-0.6 | C | development | 2.65 | -3.97..8.76 | 1071.81 | -96.18 | -20.12 | -348.23 | -475.50 | 189.57 | 0.245 | 251.35 |
| 1.0-0.6 | C | reference | -4.38 | -7.66..-1.16 | 1157.86 | -165.28 | -29.38 | -257.66 | -230.41 | 237.53 | 0.154 | -223.52 |
| 1.0-0.6 | C | combined | 0.19 | -4.33..4.40 | 2229.67 | -165.28 | -22.31 | -463.30 | -659.94 | 237.53 | 0.207 | 27.83 |
