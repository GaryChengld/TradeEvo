# V001 r5 supplemental local runner freeze and approval request

**V001_R5_LOCAL_AUTHORIZATION_SIMPLIFICATION_COMPLETE.** The Owner authorized a limited execution-control revision for local historical research. The original strategy freeze v001-r5-exploratory-freeze-2026-12-16, tag object 9d971d0b603a6164416447ea1e9d4b7ece2a1688, and original manifest SHA-256 4c50b522752810a6eec7c3b3cf7e4a1d1acf2d0a573188d2253544079a2cadf6 are unchanged. The supplemental runner-only freeze is v001-r5-exploratory-local-runner-freeze-2026-12-16. The normative strategy implementation remains d02c1c409e7c75b14af2df212c215211178447ba. No StrategyResearch repository, strategy rule, parameter, OD-H05 input assumption, qualification rule, fee or scientific interpretation changed.

## Exact runner changes

Runner revision 24635d495f41bbc225e9e5689d4d0e6a91c70ea4 replaces the mandatory signature, trust resource and expiry check in the local historical entry point with an explicit JSON Owner-approval record. The old signed runner remains preserved at 4ec67b5528ff7e7ed07e3cc51faa68dec5530f8d. The new deployment uses no trust overlay. The record is an operational control with no cryptographic identity claim. It does not extend historical approval to paper trading, live trading or broker access.

The record requires format LOCAL_HISTORICAL_BACKTEST_AUTHORIZATION_V1, decision OWNER_APPROVED, a nonempty approvalSource identifying the Owner's explicit approval, a valid approvedAt timestamp no later than execution, and the exact binding. This includes the frozen strategy revision, exact packaged runner revision, contract and amendment digests, population and raw release configuration digests, run ID, canonical output parent, scope, Owner decision, exploratory amendment digest and quality sidecar digest. Codex may record these values only after the new explicit Owner approval. The release status by itself grants no authority. A missing, malformed, future-dated or mismatched record fails before loading historical inputs. There is no mandatory authorization window.

The runner compares the full release revision with clean build metadata and retains the separate qualified and exploratory evidence checks. The existing atomic run-directory creation refuses to overwrite prior results or reuse an existing run identity at the approved parent. The historical runner now saves the exact accepted release and authorization bytes in the newly reserved run directory before evaluator or pricing work. Existing evaluation and report calculations were preserved. All 245 prior application classes outside the runner were byte-identical in the rebuilt deployment. Core class bytes and non-core dependency bytes also matched the original deployment.

## Verification

Windows PowerShell, JDK 25.0.4.1, Maven Wrapper 3.9.11, offline. The focused suite passed **112** tests and the full reactor passed **722** (63 core, 659 app), with zero failures, errors or skips. All 30 normative examples remain covered. The tests exercise missing/malformed approvals, configuration/revision/run/output mismatches, scope isolation, an exact valid local record, duplicate output preservation and deterministic synthetic runner behavior.

The new classpath passed source-only preflight. Original archive hashes and the fixed census were reconciled without evaluating historical data. The period remains 2026-04-01 through 2026-11-24 inclusive, with 238 calendar dates, 165 normal sessions, 73 closed dates, 148 present files and 17 absent scheduled files. Exact sidecar, contract and official settlement digests matched. The normal preflight VIX counters do not replace the accepted OD-H05 evidence. The approved output parent is accessible under its intended local permissions, and the run child is absent.

## Prepared deployment and one remaining decision

| Item | Exact value |
| --- | --- |
| Run ID and scope | v001-r5-exploratory-001 / EXPLORATORY_HISTORICAL_MODEL_EVALUATION |
| Frozen strategy revision | 4ec67b5528ff7e7ed07e3cc51faa68dec5530f8d |
| Updated runner revision | 24635d495f41bbc225e9e5689d4d0e6a91c70ea4 |
| Updated release configuration SHA-256 | efc47ae1f06ceaa1e6e8bd27622668a12b9a2ae0b37ef7ed6f348738564c1dc4 |
| Updated deployment JAR SHA-256 | 9c4bc01afff957d1e7faf2dac5792499bbdc37ef823bd14235afbbe1559f685f |
| Ordered classpath inventory SHA-256 | 4450364c258ddb5da22747524819cfd56d092c0f7d01f5f25f13ad5d6a35fe85 |
| Canonical output parent | C:\Workspaces\sharedData\ODTE-SPX\V001\backtest-restuls |

The [supplemental freeze and release manifest](local-runner-supplemental-freeze-manifest.json) records the full pins. The updated JSON only changes runnerRevision and adds authorizationMode relative to the previously reviewed release. The original files remain available as evidence. No remaining material engineering blocker was identified. The older authorization named different release bytes. An explicit Owner instruction for the revised release is pending.

To approve, reply: **I authorize one execution of v001-r5-exploratory-001 using the reviewed release.** No signing material is needed. After receiving approval, Codex may create the exact local record and invoke the guarded bridge once with HISTORICAL, the revised release file, local authorization JSON, frozen evidence bundle and canonical output parent. No authorization record or historical output was created during this revision. No optimization, transfer, push or merge occurred.
