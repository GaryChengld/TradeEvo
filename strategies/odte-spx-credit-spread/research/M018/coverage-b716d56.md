# M018 coverage (outcome-free)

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

**Status: COMPLETE.** Cutoff 14:00 (entries at or after it are removed); last entry evaluation 13:55.

- C6 fail by construction: False

## Cell 1-1

| period | trades | valid days | retained | removed | removed share | removed by side |
|---|---|---|---|---|---|---|
| development | 69 | 95 | 67 | 2 | 2.9 % | {'CALL': 2} |
| reference | 42 | 51 | 42 | 0 | 0.0 % | {} |
| combined | 111 | 146 | 109 | 2 | 1.8 % | {'CALL': 2} |

- Entry times (combined, all trades): {'10:00': 59, '10:05': 14, '10:10': 3, '10:15': 3, '10:20': 5, '10:25': 2, '10:30': 4, '10:35': 1, '10:40': 3, '10:45': 2, '10:55': 1, '11:05': 2, '11:15': 2, '12:05': 1, '12:20': 1, '12:25': 1, '12:30': 2, '12:40': 1, '12:55': 1, '13:05': 1, '14:05': 1, '14:10': 1}
- Removed entry times: {'14:05': 1, '14:10': 1}
- C6: {'retained': 109, 'total': 111, 'minRetained': 89, 'maxRemoved': 22, 'pass': True}

## Cell 0.6-0.6

| period | trades | valid days | retained | removed | removed share | removed by side |
|---|---|---|---|---|---|---|
| development | 69 | 95 | 67 | 2 | 2.9 % | {'CALL': 2} |
| reference | 42 | 51 | 42 | 0 | 0.0 % | {} |
| combined | 111 | 146 | 109 | 2 | 1.8 % | {'CALL': 2} |

- Entry times (combined, all trades): {'10:00': 59, '10:05': 14, '10:10': 3, '10:15': 3, '10:20': 5, '10:25': 2, '10:30': 4, '10:35': 1, '10:40': 3, '10:45': 2, '10:55': 1, '11:05': 2, '11:15': 2, '12:05': 1, '12:20': 1, '12:25': 1, '12:30': 2, '12:40': 1, '12:55': 1, '13:05': 1, '14:05': 1, '14:10': 1}
- Removed entry times: {'14:05': 1, '14:10': 1}
- C6: {'retained': 109, 'total': 111, 'minRetained': 89, 'maxRemoved': 22, 'pass': True}

## Cell 0.6-1.0

| period | trades | valid days | retained | removed | removed share | removed by side |
|---|---|---|---|---|---|---|
| development | 69 | 95 | 67 | 2 | 2.9 % | {'CALL': 2} |
| reference | 42 | 51 | 42 | 0 | 0.0 % | {} |
| combined | 111 | 146 | 109 | 2 | 1.8 % | {'CALL': 2} |

- Entry times (combined, all trades): {'10:00': 59, '10:05': 14, '10:10': 3, '10:15': 3, '10:20': 5, '10:25': 2, '10:30': 4, '10:35': 1, '10:40': 3, '10:45': 2, '10:55': 1, '11:05': 2, '11:15': 2, '12:05': 1, '12:20': 1, '12:25': 1, '12:30': 2, '12:40': 1, '12:55': 1, '13:05': 1, '14:05': 1, '14:10': 1}
- Removed entry times: {'14:05': 1, '14:10': 1}
- C6: {'retained': 109, 'total': 111, 'minRetained': 89, 'maxRemoved': 22, 'pass': True}

## Cell 1.0-0.6

| period | trades | valid days | retained | removed | removed share | removed by side |
|---|---|---|---|---|---|---|
| development | 69 | 95 | 67 | 2 | 2.9 % | {'CALL': 2} |
| reference | 42 | 51 | 42 | 0 | 0.0 % | {} |
| combined | 111 | 146 | 109 | 2 | 1.8 % | {'CALL': 2} |

- Entry times (combined, all trades): {'10:00': 59, '10:05': 14, '10:10': 3, '10:15': 3, '10:20': 5, '10:25': 2, '10:30': 4, '10:35': 1, '10:40': 3, '10:45': 2, '10:55': 1, '11:05': 2, '11:15': 2, '12:05': 1, '12:20': 1, '12:25': 1, '12:30': 2, '12:40': 1, '12:55': 1, '13:05': 1, '14:05': 1, '14:10': 1}
- Removed entry times: {'14:05': 1, '14:10': 1}
- C6: {'retained': 109, 'total': 111, 'minRetained': 89, 'maxRemoved': 22, 'pass': True}

## REMOVED trades (base cell; the identities are verified equal in all four cells)

| date | period | side | entry | short | long |
|---|---|---|---|---|---|
| 2026-06-17 | development | CALL | 14:05:00 | 7485.0 | 7495.0 |
| 2026-08-04 | development | CALL | 14:10:00 | 7765.0 | 7775.0 |

