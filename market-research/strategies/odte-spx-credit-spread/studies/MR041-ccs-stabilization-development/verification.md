# MR041 synthetic implementation verification

## Scope and freeze

Approved Revision 1 was consolidated before code changes in [specification.md](specification.md). Its SHA-256 is `0ba63806cf61745463fe357240fe03d2ce739a5c882aeccb3fece4f81d5373e3`. The base worktree branch is track-b/initialize-market-research at ce3e6421f224f98d386af94dc0a7f31d849b851f. The freeze is a worktree record. No commit is required for synthetic implementation under the common workflow.

| Implementation file | SHA-256 |
| --- | --- |
| stabilization_development_causal.py | d11dc03e25806ef6b8df6deafadd94a8d73e2f75811c818ca38d4cf3f99531a2 |
| stabilization_development_risk.py | ae6f7498dd46ffa11866136d183dc9130ffd4a5ed4df9cc9adf24794ffb22a29 |
| test_mr041_stabilization_development.py | 6783c5d5c45c7ea6ad3cb805efb71ad17fa7f2bcfd265b06ef331c3b9e31fe50 |

## Verified components

The causal code reuses the MR040 projection of the MR006 Stabilization tag, the inherited morning grid and Session Location and OHLC range helpers, and the original basis-point calculation. It consumes supplied bars only. It produces fresh onsets, censored episodes, observed invalidation, uninterrupted polarity transitions, exact fixed matches and a causal support summary.

The outcome evaluator reuses MR028 label, adverse risk and tail functions and the inherited five-session circular bootstrap. It accepts risk and optional original-window loaders. The causal support gate runs before calling either loader. The two-sided interpretation uses the approved 10 pp reference and keeps insufficient support separate before and after outcome attachment. Post-attachment support loss does not change pair identities.

Twelve focused tests passed. Fixtures cover availability, FALSE-to-TRUE onset, gap and boundary censoring, uninterrupted polarity changes, inclusive calipers, deterministic matching, reference reuse, independence from later persistence, MR028 SLR boundaries and partial-known failures, equal-date weighting, recognition diagnostics and stopping rules.

Two fresh Python processes produced identical canonical SHA-256 values using generated synthetic inputs.

| Synthetic output | SHA-256 |
| --- | --- |
| Causal ledger and fixed pairs | 6ef06ddcad8302375ec5455912c5df164b07287d4c1aca387bf388f19c5c800f |
| Risk evaluation and disposition | fa4ec058881f6b0ec48a577a3c79ed8a834d7af1c46ccf23f3241b4d77ce8455 |

All 400 Track B tests passed, including the 12 MR041 tests. The full suite uses Python's standard platform fallback for optional Windows WMI imports. No method or threshold was changed. No archived data, historical outcome or protected data was opened. Published historical artifacts were only referenced in the design. No historical runner or data-access path was added.

Before any separately authorized historical run, authenticate the exact opened calendar and inherited causal inputs, verify parity, and independently reproduce and freeze the causal support ledger. Open original MR028 Call outcomes only after the approved causal support check passes and outcome attachment is authorized. Historical comparable support and historical parity remain unmeasured.
