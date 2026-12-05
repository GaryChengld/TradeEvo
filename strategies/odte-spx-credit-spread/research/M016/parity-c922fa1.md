# M016 parity (P1 probe vs base trace; P2 replay vs every cell's trades)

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

**Result: PASSED.**

A pass shows that the prices that can be checked (the base trace's marks, the entry prices) and every cell's original exits are reproduced. The three other cells have no trace of their own, so their intermediate marks are not independently verified step by step: a known limit of the reconstruction.

- P1 problems: 0
- P1 scenario 1-1 (entry fill and exit-step mark rebuilt from the raw price): 0 problems
- P1 scenario 0.6-0.6 (entry fill and exit-step mark rebuilt from the raw price): 0 problems
- P1 scenario 0.6-1.0 (entry fill and exit-step mark rebuilt from the raw price): 0 problems
- P1 scenario 1.0-0.6 (entry fill and exit-step mark rebuilt from the raw price): 0 problems
- P2 1-1: 0 problems
- P2 0.6-0.6: 0 problems
- P2 0.6-1.0: 0 problems
- P2 1.0-0.6: 0 problems
