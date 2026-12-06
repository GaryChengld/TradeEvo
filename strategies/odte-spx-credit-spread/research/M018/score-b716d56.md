# M018 scoring

- Commit `b716d5612ae696358728ef853ceab5d4db32d2b9`; clean True; core.autocrlf `false`.
- Design `strategies/odte-spx-credit-spread/research/M018-entry-cutoff-1400.md` sha256 `27880906c94475db30f10f87d99193b41063b8deacd7e6c1dbfa9bd78f1efda9`.
- Scripts (14):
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
  - `scripts/m017-late-session-risk.py` sha256 `ad05d7a10f447321190bedc9fcc6e019f9590acaee92ce8cc0fd2eee63d63dfb`
  - `scripts/m018-entry-cutoff.py` sha256 `990de3e4476299169c0cc9cff748845a5cfe264b3dec468424003eda154f2766`
- Runs: {'1-1': {'runId': '20261204-011356-60461730', 'sha256': '55c1a97a4464a612076a897fdfd58d132f2cf7ca4fadd2115aaa4da7515a3b60'}, '0.6-0.6': {'runId': '20261204-011406-c748fa3a', 'sha256': 'e8da665d9fd8610f838971e25f3a4f974123783d10d4eb1b6d97ce3f0ce4b131'}, '0.6-1.0': {'runId': '20261204-011415-c2146c24', 'sha256': '6c394e385560a21c078b3e2f6f3c300d2709c0b0e9e36c5b5a430e1c7600965a'}, '1.0-0.6': {'runId': '20261204-011423-543ac7b8', 'sha256': 'a06591edb34b7e68c2cfe8e9a461ade189de9603c944df33639ec5f1a5970916'}}.
- Configs: {'1-1': {'path': 'strategies/odte-spx-credit-spread/odte-spx-credit-spread.json', 'sha256': '7051c9138fa8a87f53f978f3d652955119a27beb86c06ea6c5792362a40e6913'}, '0.6-0.6': {'path': 'strategies/odte-spx-credit-spread/experiments/E004/a0.6-b0.6.json', 'sha256': '3acfa61f636d8350021bdc6883af2576de03c9198c39f7a04681647878631dc9'}, '0.6-1.0': {'path': 'strategies/odte-spx-credit-spread/experiments/E004/a0.6-b1.0.json', 'sha256': '18827cdba4abddd13d4a2ae5613ff53def09d227279130c37f7551b26dc379f9'}, '1.0-0.6': {'path': 'strategies/odte-spx-credit-spread/experiments/E004/a1.0-b0.6.json', 'sha256': 'e3696ee9ed3590ad731968d268dcca401c594476b8967a8e93e8b8335b386518'}}.
- Pricing config: {'path': 'config/pricing-models.json', 'sha256': '932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce'}; expiration 16:00.
- Valid days: {'count': 146, 'first': '2026-04-06', 'last': '2026-11-24', 'sha256': 'c979126c1b3f023fd63daef1ea90b8f37c3f7457140370b4a252d8914d651a0e', 'source': "each pinned run's dataDates minus its dataErrors (m016.valid_days)"}.
- Environment: {'python': '3.12.10', 'numpy': '1.26.4'}.
- Coverage record sha256 `17706267857822c40455e42947986d0500d05241d235801d3901405ae9f8af73`.

**Classification: MIXED** (R7 role: descriptive).

Flags: ['NO_REMOVED_TRADE_IN_REFERENCE (base cell)', "LARGEST_REMOVED_LOSS_DATES {'1-1': '2026-06-17', '0.6-0.6': '2026-06-17', '0.6-1.0': '2026-06-17', '1.0-0.6': '2026-06-17'}"]

| criterion | pass | detail |
|---|---|---|
| R2 | False | {"combined": true, "development": true, "pass": false, "reference": false} |
| R3 | True | {"cellsImproved": ["1-1", "0.6-0.6", "0.6-1.0", "1.0-0.6"], "pass": true} |
| R4 | False | {"netWithoutLargestLoss": 38.34284237878977, "pass": false} |
| R5 | True | {"combined": {"candidate": 868.6428967221264, "pass": true, "v3": 1058.4639365584671}, "development": {"candidate": 868.6428967221264, "pass": true, "v3": 1058.4639365584671}, "pass": true, "reference": {"candidate": 199.13440702020625, "pass": true, "v3": 199.13440702020625}} |
| R6 | True | {"maxRemoved": 22, "minRetained": 89, "pass": true, "retained": 109, "total": 111} |
| R7 | descriptive (not classified) | {"pathRisk": {"fixedHorizonMarketPath": {"nearStrikeAt60m": {"fisherP": 0.019656019656019656, "removed": {"hits": 2, "known": 2, "rate": 1.0, "total": 2, "unknown": 0}, "retained": {"hits": 14, "known": 109, "rate": 0.12844036697247707, "total": 109, "unknown": 0}}}, "holdingPeriod": {"stop": {"fisherP": 0.5207207207207207, "removed": {"hits": 1, "known": 2, "rate": 0.5, "total": 2, "unknown": 0}, "retained": {"hits": 33, "known": 109, "rate": 0.30275229357798167, "total": 109, "unknown": 0}}, "touch": {"fisherP": 1.0, "removed": {"hits": 0, "known": 2, "rate": 0.0, "total": 2, "unknown": 0}, "retained": {"hits": 1, "known": 109, "rate": 0.009174311926605505, "total": 109, "unknown": 0}}}}, "role": "descriptive"} |

| cell | period | days | v3 net | candidate net | mean paired diff | interval | removed (W/L) | removed net | v3 PF | cand. PF | v3 max DD | cand. max DD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1-1 | development | 95 | -475.14 | -323.66 | 1.59 | -2.81 .. 4.40 | 2 (1/1) | -151.48 | 0.79 | 0.85 | 1058.46 | 868.64 |
| 1-1 | reference | 51 | 761.32 | 761.32 | 0.00 | 0.00 .. 0.00 | 0 (0/0) | 0.00 | 2.10 | 2.10 | 199.13 | 199.13 |
| 1-1 | combined | 146 | 286.18 | 437.66 | 1.04 | -1.83 .. 2.86 | 2 (1/1) | -151.48 | 1.10 | 1.16 | 1058.46 | 868.64 |
| 0.6-0.6 | development | 95 | -600.12 | -501.24 | 1.04 | -1.64 .. 2.68 | 2 (1/1) | -98.89 | 0.60 | 0.63 | 774.74 | 656.85 |
| 0.6-0.6 | reference | 51 | 162.99 | 162.99 | 0.00 | 0.00 .. 0.00 | 0 (0/0) | 0.00 | 1.30 | 1.30 | 188.43 | 188.43 |
| 0.6-0.6 | combined | 146 | -437.13 | -338.25 | 0.68 | -1.07 .. 1.75 | 2 (1/1) | -98.89 | 0.79 | 0.82 | 774.74 | 656.85 |
| 0.6-1.0 | development | 95 | -2785.36 | -2524.60 | 2.74 | -2.23 .. 5.49 | 2 (0/2) | -260.76 | 0.08 | 0.09 | 2807.69 | 2546.93 |
| 0.6-1.0 | reference | 51 | -826.50 | -826.50 | 0.00 | 0.00 .. 0.00 | 0 (0/0) | 0.00 | 0.32 | 0.32 | 890.16 | 890.16 |
| 0.6-1.0 | combined | 146 | -3611.86 | -3351.10 | 1.79 | -1.45 .. 3.57 | 2 (0/2) | -260.76 | 0.15 | 0.16 | 3632.35 | 3371.59 |
| 1.0-0.6 | development | 95 | 820.46 | 885.56 | 0.69 | -1.67 .. 2.35 | 2 (1/1) | -65.11 | 1.61 | 1.70 | 482.22 | 402.53 |
| 1.0-0.6 | reference | 51 | 1381.38 | 1381.38 | 0.00 | 0.00 .. 0.00 | 0 (0/0) | 0.00 | 5.84 | 5.84 | 223.20 | 223.20 |
| 1.0-0.6 | combined | 146 | 2201.83 | 2266.94 | 0.45 | -1.08 .. 1.53 | 2 (1/1) | -65.11 | 2.34 | 2.47 | 482.22 | 402.53 |
