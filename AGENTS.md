## Architecture

Read `docs/tradeevo-design-architecture.md` before making architectural changes.

- Java owns formal strategy execution; Python owns post-execution research analysis.
- Standard and Research Backtest share execution logic.
- Standard Backtest returns results without persisting backtest output or creating unnecessary research data.
- Research observation is optional, transparent and lazy; its output is incremental with bounded buffering.
- Use explicitly designated data directories.
- Preserve execution correctness and per-run state isolation, and keep components independently testable.
- Do not recreate obsolete historical experiment infrastructure. Prefer simple solutions over speculative frameworks.

## Context and Token Efficiency

- Read only files relevant to the current task.
- Use targeted searches before reading entire files.
- Avoid recursively reading the entire repository.
- Read only relevant sections of large documents.
- Do not load raw backtest datasets into model context.
- Process large datasets locally using scripts and
  return concise statistical summaries.
- Limit test output to failures and relevant diagnostics.
- Avoid repeatedly reading unchanged files unless
  verification is required.
- Use scoped Git diffs instead of full repository diffs.
- Preserve all mandatory protocol and validation
  requirements.
- Do not sacrifice correctness or testing quality
  to reduce token usage.

## Engineering workflow and artifact policy

Owner approved 2026-12-20. This repository-wide policy supersedes the V002-specific restricted engineering report and private test staging policy. It applies to V001 maintenance, V002, V003 and subsequent strategy versions.

- TradeEVO owns production and shared engineering code, normal module test sources (including exact acceptance, regression, integration and replay tests), engineering reports, inventories, traceability, defect investigations, reproduction instructions and persistent engineering memory. Store strategy-version engineering documentation under `docs/research/strategyresearch/spx-0dte-credit-spread/<version>/` following existing V001 conventions. Maintain one authoritative engineering report per verification phase, with no unnecessary public/restricted duplication.
- StrategyResearch owns approved specifications, design decisions, research governance, research knowledge, scientific interpretation and final analytical reports, archived under `strategies/spx-0dte-credit-spread/versions/<version>/`. The Owner authorizes strategy changes and major phase transitions. The Coordinator independently reviews fidelity and scientific analysis. The Strategy Research Agent maintains the research repository. Codex implements, verifies and repairs ordinary engineering defects autonomously within the authorized phase and maintains TradeEVO engineering memory.
- Store generated test results and historical evaluation evidence under an explicitly designated data directory, following V001 conventions. Separate versions and unique run IDs. Record source revision, environment, configuration, logs, test reports, replay/recording results and relevant checksums. Keep prior failed evidence and never overwrite earlier runs. Keep bulky artifacts and historical datasets outside Git.
- The workflow distinguishes O1 source implementation, O2 executable fidelity verification, and historical evaluation. A single explicit Owner phase authorization may cover implementation, verification, historical integration, preflight, execution, objective results and evidence handoff. Successful prerequisites do not require a separate approval. Source preparation, executed verification and scientific validation are distinct.
- Reuse equivalent shared components and preserve previously accepted behavior. Ordinary engineering corrections within the approved phase do not require separate authorization. Strategy changes, changes to approved parameters and major phase transitions require explicit approval.
- Publication of engineering reports, acceptance test sources and engineering inventories is authorized by this policy. Do not publish credentials, tokens, unrelated private information, licensed raw datasets or wholesale copies of private StrategyResearch documents. Preserve approved specification references and case identifiers.
- No historical evaluation, paper/live trading, or release follows automatically from O2. Future versions inherit these conventions.

## Verification and backtest review workflow

Owner approved 2026-12-20. This clarification supplements the engineering workflow and artifact policy, applies to V001 maintenance, V002, V003 and is inherited automatically by subsequent strategy versions.

- Codex understands and implements approved specifications, executes authorized tests and backtests, retains raw execution evidence, validates execution and accounting integrity, diagnoses engineering defects, calculates objective execution statistics, and prepares factual engineering reports and structured research evidence with traceability and reproduction information. Claude owns final backtest analysis, strategy-level root cause analysis, scientific hypothesis evaluation, economic interpretation, improvements, final research reports and research knowledge. The Coordinator independently reviews engineering fidelity and research conclusions.
- The Coordinator primarily reviews the Diagnostic and Analysis Report, engineering verification summary, material discrepancies and root causes, aggregate performance and risk metrics, data-quality and execution limitations, and evidence references. The Coordinator independently assesses analytical conclusions, methodology, material defects and scientific validity.
- Raw execution results, individual trades and logs remain available for auditability. The Coordinator may request targeted raw evidence or source-level investigation when a discrepancy, unsupported conclusion or material uncertainty warrants it. Exhaustive independent inspection of every raw result is not a prerequisite for submitting the diagnostic report for review.
- Store raw test/backtest results, structured research evidence and handoff packages under an explicitly designated data directory. Maintain engineering implementation, verification and factual historical execution reports and reproduction instructions in TradeEVO. Archive final analytical reports, strategy-level diagnosis, research conclusions, improvement proposals, lessons and knowledge through the StrategyResearch workflow under the relevant strategy version directory, following existing V001 conventions.
- This review process does not grant phase authorization. Historical backtesting and scientific evaluation require explicit Owner authorization. Record version-specific blockers and their approved dispositions in the version's engineering report.

## Shared historical evaluation workflow

Owner approved 2026-12-20. Historical data handling and backtest infrastructure are shared engineering capabilities established during V001. New versions reuse the approved data source, normalization, timing, calendar, pricing, execution, fees, accounting, population scope and storage conventions wherever compatible with their own approved specifications. Do not change shared historical data logic without explicit Owner authorization, or automatically introduce a new data-qualification research phase or Historical Evaluation Contract for each version. Retain ordinary input preflight, provenance and causal integrity checks and inherited limitations. If the Owner grants a combined implementation and historical execution phase, proceed from verified integration and preflight to the authorized backtest and objective evidence handoff without intermediate approvals. Escalate material specification, data or integrity blockers. Preserve version and variant identities, prior failures and comparable populations; never optimize or infer missing observations without authority.

## Acceptance verification lessons

- Check acceptance expectations against normative rule precedence and apply approved fixture or expectation errata with traceable version bindings. A passing test does not establish fidelity if its supplied fixture violates the approved specification.
- Derive decision evaluability from its approved input contract, independently of unrelated state classifications or diagnostic availability. Use both supplied-state rule assertions and executable production-path tests for material interaction requirements.
- Preserve original failed and defective-fixture execution evidence when correcting tests. Re-execute the applicable verification suite against a single identified final source state, and count mapped acceptance obligations separately from distinct JUnit methods.
