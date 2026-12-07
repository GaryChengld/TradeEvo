# MR027 evidence register

| Evidence | Status | Basis |
| --- | --- | --- |
| Original post-exit raw availability | Reproduced | Exact MR019/MR019-S01 raw identities and MR026 original exit timestamps |
| Full raw valuation capability | Insufficient under registered gate | 868 Put and 720 Call complete paths. Missing intermediate marks dominate the support loss |
| Original deadline-to-stop raw capability | Insufficient under registered gate | 35 Put and 16 Call complete paths. All 172 deadline closes exist |
| Original lifecycle parity and mixed scenario outcomes | Unreached | Stage A STOP precedes reconstruction and replay |
| Economic and causal interpretation | Unsupported by MR027 | The analysis is limited to archive structure |

## Deterministic diagnostic examples

Earliest date, entry and exact identity for each available side and capability class. Entry and gap are seconds from local midnight. IDs use the common prefix `MR019-S01/PCV2/`.

| Side/class | Date | Entry | First gap | Position suffix |
| --- | --- | ---: | ---: | --- |
| Put A | 2026-04-08 | 41410 | — | 76fa145dbb06b2e453c9327a5d491c542a4e310d3c9cc2c04bb5aeb5f659aa44 |
| Put B | 2026-04-01 | 41410 | 41710 | 8565f80a529dc5027f21082311bb2e77bf08d9950cbc5969d7a7b095cc8fb4b6 |
| Put C | 2026-04-01 | 36010 | 36310 | cd4e26aab0ba191555690ff901ea77617a5e99c6669fd973488d997eb4650707 |
| Call A | 2026-04-08 | 41410 | — | 9b710a858da7101dc8f8b610e985370b137d8d758d3b97801da20267f7182b41 |
| Call B | 2026-04-01 | 41410 | 41710 | 287fec2e9e4dd4446188be51afbc7413cffffe10fe1a128347cd605c549374e2 |
| Call C | 2026-04-01 | 36010 | 36310 | d5370aadc3356db4db7920c5f06b9310df0e26b02918fc6f7bfb241a391bcf59 |

D, E and F examples are absent under the exclusive precedence. The ledger retains their component missingness flags where applicable.
