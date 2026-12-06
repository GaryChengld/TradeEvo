# E008 configs

Design: `../E008-add-information-value.md` (DRAFT). Nothing here has been run on real data.

**Version 22 is an EXPERIMENTAL CONFIGURATION (arm B, ADD ablation).**
- It is v3 with the weights of `call-add-weak` and `put-add-strong` set to 0.
- The threshold stays 5. The valid-ADD entry gate and every other rule, setting and the pricing are unchanged.
- It is not an approved strategy, not a candidate and does not replace v3.

| File | Cell (entry a, mark b) | Class |
|---|---|---|
| `odte-spx-credit-spread-v22.json` | 1.0, 1.0 (trace on, like v3's base config) | `OdteSpxCreditSpreadStrategy` |
| `v22-a0.6-b0.6.json`, `v22-a0.6-b1.0.json`, `v22-a1.0-b0.6.json` | as named (trace off) | `OdteSpxCreditSpreadStrategy` |
| `research-a1.0-b1.0.json`, `research-a0.6-b0.6.json`, `research-a0.6-b1.0.json`, `research-a1.0-b0.6.json` | as named (trace off) | `AddOverrideOdteStrategy` |

**The research configs are a harness, not strategy versions.**
- Their id is `e008-add-override-research`, version 1.
- Each is the matching v3 cell config with trace off and `settings.addOverride` in REAL mode, which reproduces v3.
- The `e008-batch` command replaces `addOverride` per seed: arm A REAL, arm B NONE, arms C and D SEEDED from the
  frozen manifest.
- No seed gets its own config or strategy version.
