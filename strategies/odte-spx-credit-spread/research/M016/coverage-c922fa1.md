# M016 Phase 2 coverage

No counterfactual P&L, estimated P&L value, loss reduction, profit sacrifice, drawdown, worst-k change, classification or joint-value reading is computed here.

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

## 1. Data

### 1-1

- Trades 111; held steps 1843 (1843 before 15:45); valid marks 1843 {'trace': 1843}; no mark {}.
- Trace steps before 15:45: 1843; thesis {'HOLDS': 902, 'INVALIDATED': 940, 'UNKNOWN': 1}; INVALIDATED steps 940 on 74 trades; worsening steps 109 on 55 trades; loss steps blocked by an UNKNOWN thesis 0.
- UNKNOWN sources (item: source, steps): {'call-add-weak: RULE_UNKNOWN_IN_TRACE (add not VALID)': 1}.
- Trace facts present before 15:45: {'vix': 1843, 'add': 1842, 'callWall': 1843}; spx available 1843; path direction {'UNKNOWN': 107, 'AWAY': 841, 'TOWARD': 892, 'UNCHANGED': 3}; OR state available 1843.

### 0.6-0.6

- Trades 111; held steps 1888 (1888 before 15:45); valid marks 1888 {'trace': 1816, 'probe': 72}; no mark {}.
- Trace steps before 15:45: 1888; thesis {'HOLDS': 952, 'INVALIDATED': 935, 'UNKNOWN': 1}; INVALIDATED steps 935 on 76 trades; worsening steps 108 on 55 trades; loss steps blocked by an UNKNOWN thesis 0.
- UNKNOWN sources (item: source, steps): {'call-add-weak: RULE_UNKNOWN_IN_TRACE (add not VALID)': 1}.
- Trace facts present before 15:45: {'vix': 1888, 'add': 1887, 'callWall': 1888}; spx available 1888; path direction {'UNKNOWN': 107, 'AWAY': 853, 'TOWARD': 925, 'UNCHANGED': 3}; OR state available 1888.

### 0.6-1.0

- Trades 111; held steps 760 (760 before 15:45); valid marks 760 {'trace': 623, 'probe': 137}; no mark {}.
- Trace steps before 15:45: 760; thesis {'HOLDS': 574, 'INVALIDATED': 185, 'UNKNOWN': 1}; INVALIDATED steps 185 on 34 trades; worsening steps 6 on 6 trades; loss steps blocked by an UNKNOWN thesis 1.
- UNKNOWN sources (item: source, steps): {'call-add-weak: RULE_UNKNOWN_IN_TRACE (add not VALID)': 1}.
- Trace facts present before 15:45: {'vix': 760, 'add': 759, 'callWall': 760}; spx available 760; path direction {'UNKNOWN': 68, 'AWAY': 369, 'TOWARD': 323}; OR state available 760.

### 1.0-0.6

- Trades 111; held steps 1724 (1724 before 15:45); valid marks 1724 {'trace': 1377, 'probe': 347}; no mark {}.
- Trace steps before 15:45: 1724; thesis {'HOLDS': 696, 'INVALIDATED': 1027, 'UNKNOWN': 1}; INVALIDATED steps 1027 on 74 trades; worsening steps 147 on 55 trades; loss steps blocked by an UNKNOWN thesis 0.
- UNKNOWN sources (item: source, steps): {'call-add-weak: RULE_UNKNOWN_IN_TRACE (add not VALID)': 1}.
- Trace facts present before 15:45: {'vix': 1724, 'add': 1723, 'callWall': 1724}; spx available 1724; path direction {'UNKNOWN': 110, 'AWAY': 745, 'TOWARD': 866, 'UNCHANGED': 3}; OR state available 1724.

## 2-3. Signals and early-exit availability

| cell | signal | trades | trigger steps | by v3 exit | by period | by side | minutes after entry | clock hour | earliest | minutes before v3 exit | same step as v3 exit only | no condition before exit |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1-1 | A | 70 | 563 | {'STOP_LOSS': 25, 'TAKE_PROFIT': 45} | {'development': 47, 'reference': 23} | {'CALL': 32, 'PUT': 38} | {'0-9': 28, '10-14': 10, '15-29': 14, '30-59': 10, '60-119': 8} | {10: 51, 11: 11, 12: 4, 13: 3, 15: 1} | 10:05 | {'0-9': 2, '10-14': 5, '15-29': 9, '30-59': 13, '60-119': 20, '120-239': 20, '>=240': 1} | 5 | 36 |
| 1-1 | B | 55 | 109 | {'STOP_LOSS': 25, 'TAKE_PROFIT': 30} | {'development': 37, 'reference': 18} | {'CALL': 27, 'PUT': 28} | {'10-14': 17, '15-29': 20, '30-59': 10, '60-119': 7, '120-239': 1} | {10: 39, 11: 10, 12: 3, 13: 2, 15: 1} | 10:10 | {'0-9': 7, '10-14': 3, '15-29': 6, '30-59': 8, '60-119': 14, '120-239': 16, '>=240': 1} | 4 | 52 |
| 1-1 | C | 47 | 90 | {'STOP_LOSS': 22, 'TAKE_PROFIT': 25} | {'development': 30, 'reference': 17} | {'CALL': 24, 'PUT': 23} | {'10-14': 14, '15-29': 15, '30-59': 9, '60-119': 7, '120-239': 2} | {10: 32, 11: 8, 12: 4, 13: 2, 15: 1} | 10:10 | {'0-9': 6, '10-14': 3, '15-29': 6, '30-59': 8, '60-119': 11, '120-239': 12, '>=240': 1} | 5 | 59 |
| 0.6-0.6 | A | 73 | 622 | {'STOP_LOSS': 29, 'TAKE_PROFIT': 44} | {'development': 48, 'reference': 25} | {'CALL': 34, 'PUT': 39} | {'0-9': 28, '10-14': 11, '15-29': 15, '30-59': 12, '60-119': 6, '120-239': 1} | {10: 55, 11: 9, 12: 5, 13: 3, 15: 1} | 10:05 | {'0-9': 2, '10-14': 4, '15-29': 11, '30-59': 13, '60-119': 21, '120-239': 20, '>=240': 2} | 5 | 33 |
| 0.6-0.6 | B | 55 | 108 | {'STOP_LOSS': 28, 'TAKE_PROFIT': 27} | {'development': 37, 'reference': 18} | {'CALL': 27, 'PUT': 28} | {'10-14': 16, '15-29': 20, '30-59': 10, '60-119': 7, '120-239': 2} | {10: 38, 11: 10, 12: 4, 13: 2, 15: 1} | 10:10 | {'0-9': 6, '10-14': 3, '15-29': 7, '30-59': 8, '60-119': 15, '120-239': 15, '>=240': 1} | 5 | 51 |
| 0.6-0.6 | C | 47 | 89 | {'STOP_LOSS': 24, 'TAKE_PROFIT': 23} | {'development': 30, 'reference': 17} | {'CALL': 24, 'PUT': 23} | {'10-14': 13, '15-29': 15, '30-59': 9, '60-119': 7, '120-239': 3} | {10: 31, 11: 8, 12: 5, 13: 2, 15: 1} | 10:10 | {'0-9': 5, '10-14': 3, '15-29': 7, '30-59': 8, '60-119': 12, '120-239': 11, '>=240': 1} | 7 | 57 |
| 0.6-1.0 | A | 30 | 133 | {'STOP_LOSS': 23, 'TAKE_PROFIT': 7} | {'development': 17, 'reference': 13} | {'CALL': 16, 'PUT': 14} | {'0-9': 11, '10-14': 4, '15-29': 3, '30-59': 7, '60-119': 5} | {10: 22, 11: 5, 12: 2, 13: 1} | 10:05 | {'0-9': 6, '10-14': 8, '15-29': 4, '30-59': 3, '60-119': 6, '120-239': 3} | 28 | 53 |
| 0.6-1.0 | B | 6 | 6 | {'STOP_LOSS': 6} | {'development': 3, 'reference': 3} | {'PUT': 3, 'CALL': 3} | {'15-29': 2, '30-59': 3, '60-119': 1} | {10: 5, 11: 1} | 10:15 | {'0-9': 4, '10-14': 1, '30-59': 1} | 17 | 88 |
| 0.6-1.0 | C | 4 | 4 | {'STOP_LOSS': 4} | {'development': 3, 'reference': 1} | {'PUT': 2, 'CALL': 2} | {'30-59': 3, '60-119': 1} | {10: 3, 11: 1} | 10:30 | {'0-9': 3, '10-14': 1} | 17 | 90 |
| 1.0-0.6 | A | 37 | 258 | {'STOP_LOSS': 15, 'TAKE_PROFIT': 22} | {'development': 28, 'reference': 9} | {'CALL': 15, 'PUT': 22} | {'0-9': 3, '10-14': 7, '15-29': 12, '30-59': 8, '60-119': 5, '120-239': 2} | {10: 23, 11: 7, 12: 4, 13: 3} | 10:05 | {'0-9': 2, '10-14': 2, '15-29': 4, '30-59': 2, '60-119': 14, '120-239': 13} | 2 | 72 |
| 1.0-0.6 | B | 38 | 100 | {'STOP_LOSS': 16, 'TAKE_PROFIT': 22} | {'development': 30, 'reference': 8} | {'CALL': 16, 'PUT': 22} | {'10-14': 9, '15-29': 14, '30-59': 6, '60-119': 7, '120-239': 2} | {10: 22, 11: 10, 12: 3, 13: 3} | 10:10 | {'0-9': 2, '10-14': 1, '15-29': 6, '30-59': 3, '60-119': 13, '120-239': 13} | 1 | 72 |
| 1.0-0.6 | C | 32 | 88 | {'STOP_LOSS': 13, 'TAKE_PROFIT': 19} | {'development': 25, 'reference': 7} | {'CALL': 13, 'PUT': 19} | {'10-14': 7, '15-29': 11, '30-59': 6, '60-119': 6, '120-239': 2} | {10: 19, 11: 8, 12: 2, 13: 3} | 10:10 | {'0-9': 1, '10-14': 1, '15-29': 5, '30-59': 3, '60-119': 11, '120-239': 11} | 2 | 77 |

Overlap of triggered trades across the four cells: {'A': {'allCells': 9, 'anyCell': 80}, 'B': {'allCells': 2, 'anyCell': 61}, 'C': {'allCells': 1, 'anyCell': 53}}.

## 3b. v3 stop timing

- 1-1: {'stops': 34, 'at5': 4, 'at10': 2, 'noWorseningBeforeOrAtStop': 5, 'firstWorseningAtStop': 4, 'worseningBeforeStop': 25, 'cStrictlyBeforeStop': 22}
- 0.6-0.6: {'stops': 38, 'at5': 4, 'at10': 3, 'noWorseningBeforeOrAtStop': 5, 'firstWorseningAtStop': 5, 'worseningBeforeStop': 28, 'cStrictlyBeforeStop': 24}
- 0.6-1.0: {'stops': 81, 'at5': 43, 'at10': 9, 'noWorseningBeforeOrAtStop': 58, 'firstWorseningAtStop': 17, 'worseningBeforeStop': 6, 'cStrictlyBeforeStop': 4}
- 1.0-0.6: {'stops': 19, 'at5': 1, 'at10': 1, 'noWorseningBeforeOrAtStop': 2, 'firstWorseningAtStop': 1, 'worseningBeforeStop': 16, 'cStrictlyBeforeStop': 13}

## 4. BROKEN-TOWARD

- 1-1: {'heldStepsWithState': 1843, 'firstStateAvailable': {'0-9': 111}, 'tradesWithBrokenToward': 29, 'vsFirstThesisInvalidated': {'after': 17, 'before': 5, 'same': 5, 'no firstThesisInvalidated': 2}, 'vsFirstWorseningLoss': {'same': 8, 'before': 7, 'after': 10, 'no firstWorseningLoss': 4}}
- 0.6-0.6: {'heldStepsWithState': 1888, 'firstStateAvailable': {'0-9': 111}, 'tradesWithBrokenToward': 29, 'vsFirstThesisInvalidated': {'after': 17, 'before': 5, 'same': 5, 'no firstThesisInvalidated': 2}, 'vsFirstWorseningLoss': {'same': 7, 'before': 8, 'after': 10, 'no firstWorseningLoss': 4}}
- 0.6-1.0: {'heldStepsWithState': 760, 'firstStateAvailable': {'0-9': 111}, 'tradesWithBrokenToward': 4, 'vsFirstThesisInvalidated': {'no firstThesisInvalidated': 1, 'same': 1, 'after': 2}, 'vsFirstWorseningLoss': {'no firstWorseningLoss': 4}}
- 1.0-0.6: {'heldStepsWithState': 1724, 'firstStateAvailable': {'0-9': 111}, 'tradesWithBrokenToward': 38, 'vsFirstThesisInvalidated': {'after': 24, 'before': 4, 'same': 7, 'no firstThesisInvalidated': 3}, 'vsFirstWorseningLoss': {'before': 9, 'after': 10, 'no firstWorseningLoss': 12, 'same': 7}}

## Logic consistency

- 1-1: 0 problems []
- 0.6-0.6: 0 problems []
- 0.6-1.0: 0 problems []
- 1.0-0.6: 0 problems []
