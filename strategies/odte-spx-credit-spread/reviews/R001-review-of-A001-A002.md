# R001 — Review of A001 and A002

- Review ID: R001
- Reviewed: A001, A002, E001, research-index.md, lessons-learned.md, the v1 config, `MarketView`, `Evaluator`,
  `BacktestReplay`
- Reviewer: another LLM model (external review, provided by the user on 2026-11-29)
- Reviewer's decision: APPROVED WITH MINOR CHANGES. Primary recommendation FIX_DATA_QUALITY, strategy optimization
  DEFER, next experiment E001.
- Response by: Claude Opus 5.5 (`claude-opus-5-5`), 2026-11-29
- Follow-up analysis: [A003](../analyses/A003-clean-baseline.md)

The reviewer did not recompute metrics or run backtests. The items below were checked against the code and the
run files before acting on them.

## Diagnoses

| Diagnosis | Reviewer | Response |
|---|---|---|
| D001 Invalid VIX values | Agreed, P0. Validate VIX centrally, including `vixOpen` | **Accepted, and the issue is wider than A001 found.** `MarketView` takes `vixOpen` from the first raw point after 09:30 with only a > 0 check. On 06-25 and 07-07 it was 478 and 483, so `vixChange` and `emDay` were wrong all day. On 05-29 the opening value was negative: `vixOpen` was left out of the facts, but `vixChange` was still computed from it (432.59 all day). New diagnosis D007 in A003 |
| D002 Premature stop-loss | Partially agreed. Separate the observation from the hypothesis; status SUSPECTED | **Accepted.** Status changed from SUPPORTED to SUSPECTED in the index. The observation (30 of 34 stopped trades out of the money at exitBy) stands; "a wider stop is better" is an untested hypothesis. The 2.0 stop stays |
| D003 Pricing model | Agreed, P1. Run a pricing sensitivity test before entry-rule work | **Accepted.** Added as experiment E004 |
| D004 Unstable rule effects | Agreed. Ablation must re-run the full backtest | **Accepted.** Already the plan; the rule is now written in the research workflow |
| D005 Market regime | Further research. Add descriptive features to the trace first | **Accepted.** Listed as a diagnostic-capability item, not an experiment |
| D006 Entry time | Experiment required, full re-run | **Accepted.** Added as E005 |

## Other recommendations

| Item | Response |
|---|---|
| Establish a clean v1 baseline before E001 | **Done.** Committed as `e3d817e`, re-run as `20261130-033108-8ec0c9cf` with `engineDirty: false`. It is identical to the A001 and A002 runs (A003) |
| Revise E001 acceptance criteria: not an exact list of 9 steps; more test cases; open-position handling | **Accepted.** E001 rewritten with the reviewer's criteria, the known anomalies as a minimum list, and a stated open-position rule |
| Centralize VIX validation, keep raw data, record rejections | **Accepted** in the E001 design |
| Evaluate entry signal, strike selection and exit/pricing quality separately; observe the underlying after the trade exits | **Accepted** as the standard for future analyses (docs/research). Some metrics need new trade fields; listed under diagnostic capability |
| Add metadata: working tree status, pricing model hash, parent run, experiment ID | **Accepted** in the template. The manifest has no pricing model hash yet; the pricing parameters are recorded in `assumptions.pricing` |
| Report sample sizes and uncertainty | **Accepted** in the analysis rules |
| Experiments branch from one v2 baseline; integrate only accepted changes and re-run the combination | **Accepted.** The index now lists E002 to E009 from v2 |
| Keep this review separate from the historical reports | **Done.** A001 and A002 are unchanged |

## Not taken, or taken with a change

- **"Accept a new level after two consecutive observations" needs more thought.** The idea is kept, because
  without look-ahead there is no other way to accept a real jump. It is tightened: the two points must agree with
  each other, and both must be inside the plausible range. Two identical bad prints would pass this rule. None
  occur in the data (each bad print is isolated), and a test pins the behavior.
- **Asymmetric entry/exit pricing errors in the sensitivity test.** These are kept as scenarios, but they need a
  pricing hook that does not exist yet. E004 starts with a symmetric multiplier.
