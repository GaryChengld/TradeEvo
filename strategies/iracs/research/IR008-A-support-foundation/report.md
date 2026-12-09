# IR008-A implementation report

**READY_FOR_REVIEW.** Package A uses the separately authorized branch `strategy/iracs` from reviewed base `ed3083dd566f65650bf16d78f94f5757131e9f6e`. Architecture acceptance is recorded separately from this implementation and verification.

| Component | Implementation and verification |
|---|---|
| A1 Calendar | `calendar.py`, `config/authorized-calendar.json`. Exact allow-list, 24 ET clocks, real IANA offsets, early-close eligibility, per-source identity/absence. Calendar digest equals IR007. |
| A2 Validator | `data.py`. Completed SPX OHLC, exact VIX row and DELAY5, regular-session reset, missing/invalid, duplicate and order audit. Same digest across observationally identical prefixes. |
| A3 Features | `features.py`. Exact endpoint/path windows, observed-session and opening flags, segments/B1/B2, original R0–R2 inputs, decimal and basis-point representations, model readiness, immutable causal digest. |
| A4 Support | `support.py`. Price-free slot projection, all four primary horizons and UNTIL_1545 diagnostic, explicit support states and joint completeness. |
| A5 Matching | `matching.py`. REF/REF-ALL/R0/R1/R2, SHARED/OWN, fixed profiles and limits, prior-only scaling, exact support reasons, deterministic unique-date selection. |
| A6 Release | `release.py`, `pipeline.py`. Prior support through validated SEAL/DECIDE/OPEN/RELEASE receipts. Immutable phase identities, restart/replay and duplicate rejection. |
| A7 Publication | `artifacts.py`. Schema/tag and identity checks, canonical ordered JSONL, verified counts/hashes, same-volume write-once publication and quarantine. |
| Support isolation | `access.py`, `provision.py`, `sandbox.py`, `worker.py`. Trusted typed provisioning, Linux process restriction verified on unprivileged WSL2 with synthetic denials. Trusted orchestration holds phase access; the worker receives one sealed price-free input. |
| Python/Java | Standalone Java test namespace and `tools/synthetic_java_parity.py`. Independent synthetic causal replay, feature representations, digest, support states and matching decisions. No production Java integration. |

Implementation paths above are relative to `strategies/iracs/src/python/iracs/` except config, tools and Java. The [contracts](../../contracts/support-foundation.md) record phase/persistence semantics and actual boundary. No IR009-S01 parameter was selected. Profile B/1.00 remains provisional. Future feasibility reporting evaluates all-model common support and each registered model contrast independently, so insufficient R2 support does not invalidate otherwise feasible lower-model comparisons.

## Historical execution blockers

Owner review of this package, a separately authorized IR009-S01 execution, and approval of the historical runtime, source manifests, instrumented role provisioning, artifact roots and retention policy are required. The verified OS support role runs under WSL2/Linux x86-64, not native Windows Python. The other research modules are coordinated by the trusted parent in this synthetic implementation. Review any deployment that changes the kernel, role identities, source permissions or trust boundary. Native Windows Python on this machine lacks IANA tzdata; use the verified WSL runtime or provision tzdata on an independently reviewed runtime.

No raw historical file, archive values or protected input was opened. No historical features, support, MAE, predictions, risk estimates, pricing or backtests were run. No strategy, pricing, Track A or Track B code changed. No Package B or C work began.
