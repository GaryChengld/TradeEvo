# MR019-S01 verification

| Checkpoint | Identifier |
| --- | --- |
| Preregistration | `29818ccc783a70adc26ddfc257af67dfc2200503` |
| Selection freeze | `97b920915180cd5fc9d4618fc7ff4b63c99f5519` |
| Selection run | `20261206T060043Z-10646a66f5` |
| Independent selection reproduction | `20261206T060130Z-adbe32b54a` |
| Corrected revaluation run | `20261206T061150Z-0d03dd9255` |
| Independent corrected revaluation reproduction | `20261206T061149Z-b73721ae46` |

The external selection manifests bind the old MR019 freeze, calculator source/config/runtime and audited quote grid. Stage A independently reproduced three artifacts before the selection freeze. The complete PCV2 universe is 148 dates, 3,552 market clocks and 7,104 scheduled side/marks. Relative to MR019 width 10, 4,431 original selected spreads retain both legs and scenario credits. The 764 additions reconcile to 368 Put and 396 Call. There were no regressions or changed selections. PCV2 authenticates MR017 original entries and MR019 comparison ledgers and keeps all original raw books, models and study verdicts.

Thirty-two scenario lifecycle checks repriced the deterministic sample of 16 unchanged positions, and checked dated raw payoff paths, entry credits, capped debits, assessment and inherited Policy D accounting. Full revaluation reused 4,431 authenticated original paths and generated 764 new paths. The verifier walks 888 PCV2 replay book-days, checks the 124 E01, 144 A and 63 B original timestamps in both scenarios, audits the market and opportunity grids, and validates all 297 atlas assets. The full revaluation contains 314 deterministic artifacts. The 195-test Track B suite includes 13 new PCV2 regressions.

After the initial run, the paired bounds were tightened for an unresolved PCV1/PCV2 pair when both entries shared the exact same archived outcome identity. The payoff stays null in each individual ledger, while the common unknown cancels in the paired difference. Only the fixed replay summary and pair tape fingerprints changed. The corrected full study and its independent reproduction preserve all construction, risk, and known modeled results. Both runs use the existing Java and Python dependencies. A process-local AMD64 host-probe override and single-thread OpenBLAS were used on this Windows runner.

[Selection receipt](selection-freeze.json) · [Revaluation receipt](revaluation-receipt.json) · [Verifier](verify_reproduction.py)
