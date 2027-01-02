# Strategy research workflow

TradeEvo improves a strategy in a loop:

```
Strategy → Data → Backtest → Evaluate → Test results → Analyze / Diagnose → Improve → New version → Repeat
```

The engine covers the first part: it runs a strategy version on a dataset and writes the run (manifest, metrics,
trades, trace). Everything after that is research done outside the engine, by an LLM (Claude Code, Codex,
ChatGPT) and the user, and recorded as Markdown. The engine has no runtime LLM.

## Three separate records

| Record | Written by | What it holds |
|---|---|---|
| Backtest result | Java engine | Objective evidence: the run JSON with its manifest, metrics, trades and trace |
| Analysis / Diagnosis | LLM | What happened (analysis) and why it may have happened (diagnosis), each claim tied to evidence |
| Improvement proposal | LLM, decided by the user | A testable hypothesis for the next version, with acceptance and rejection criteria |

Facts, inferences and changes stay apart, so a later reader (human or LLM) can tell what was measured, what was
guessed and what was decided.

```
Strategy vN + dataset
  → Backtest result      (engine, objective)
  → Analysis             (LLM: patterns and anomalies)
  → Diagnosis            (LLM: possible causes, how to verify them)
  → Improvement proposal (LLM: one testable hypothesis)
  → Human review         (the user accepts, rejects or revises)
  → Strategy vN+1        (candidate)
  → Backtest & compare   (does the change hold up?)
  → keep the record, repeat
```

## Where it lives

Each strategy keeps its research next to its config:

```
strategies/<strategy-id>/
    <strategy-id>.json        config (with "version")
    README.md                 what the strategy does
    research-index.md         one-line index of analyses, diagnoses and experiments
    lessons-learned.md        what earlier research taught, kept short
    analyses/
        A001-<topic>.md
    experiments/
        E001-<topic>.md
    reviews/
        R001-<topic>.md       a review of earlier analyses, kept separate from them
```

Run JSON files, manifests and traces stay where the engine writes them: the `--out` directory, or
`tradeevo.results-dir` (for ODTE-SPX on the current development machine,
`/home/gary/Data/ODTE-SPX/backtest-results`). Research files refer to them by run ID and strategy
version and do not copy them.

### One new file per run and per analysis

- Every backtest writes a new run file, `yyyyMMdd-HHmmss-<runId>.json`. The engine creates it once and never
  overwrites it. A re-run of the same version is a new file, not a replacement.
- Every analysis is a new file, `analyses/A00N-<topic>.md`, with the next free number, and analyzes one named
  run (its Run ID in the metadata). An experiment's result is analyzed in a new analysis, not added to an old one.
- Once written, run files and analyses are not edited. A correction or a new view of an old run is a new
  analysis that names the one it supersedes in "Previous Analysis IDs". Only the human decision line of an
  analysis may be filled in later.
- Index files (`research-index.md`, the results folder's `README.md`) and `lessons-learned.md` only gain rows or
  lines; existing rows keep their content, except for status and result columns.
- Each experiment is a new file, `experiments/E00N-<topic>.md`. Its result section is filled in once, with the
  run ID and the analysis that judged it.

Candidate versions need not be linear: v3 can branch from v1 without v2's change. Record the base version of each
experiment.

## Writing an analysis

Use [analysis-template.md](analysis-template.md). After a first backtest, these six parts are required; the
others can be added as research goes deeper:

| Part | Purpose |
|---|---|
| Metadata | Make the result traceable (run ID, strategy hash, data hash, engine commit) |
| Data quality | Decide whether the evidence can be trusted |
| Performance analysis | See how the strategy did overall and by segment |
| Rule effectiveness | Find scoring rules worth investigating |
| Diagnosis | State evidence-backed hypotheses about problems |
| Next experiment | Say exactly what the next backtest must test |

Rules for every analysis:

- Every number comes from a named run. Say how it was computed when it is not an engine metric.
- An observation is not a cause. A diagnosis stays a hypothesis until a backtest tests it.
- A rule's win rate when it matched is not its contribution, because the entry also depends on the other rules.
  Use an ablation run (remove the rule, keep everything else) to measure the contribution.
- Check that an effect holds in both the development and the validation period before proposing a change.
- Rejected trades are research candidates, not missed profits.
- Say when the validation data has already been looked at. Once a period has been used to form a hypothesis, it
  can no longer validate it.
- Prefer one primary hypothesis per experiment.
- Give the sample size for every comparison, and the uncertainty where practical. Check how much one large loss,
  one day or one month carries.
- An ablation, a window change or a parameter change is a full re-run. Never estimate it by filtering existing
  trades: the change can move entry time, side, strikes and later state.
- Experiments branch from one common baseline. Combine only accepted changes, then re-run the combination.
- Run official baselines and experiments from a committed engine with a clean working tree.
- Improved P&L alone never accepts a change. Data fixes are judged on correctness.

## Three layers of evaluation

Final P&L mixes three things. Report them separately, because a good entry can lose on a bad price or an early
stop, and a poor entry can win on time decay or a pricing error.

| Layer | Depends on option prices? | Metrics |
|---|---|---|
| Entry signal | No (EM needs VIX) | SPX move toward the short strike after 30, 60 and 120 minutes and at exitBy, in EM and in points; maximum favorable and adverse move; direction accuracy (secondary) |
| Strike selection | No | Initial and minimum distance to the short strike; distance at 30, 60 and 120 minutes and at exitBy; breach while open and over the full horizon; time near the strike; intrinsic value at the close |
| Exit and pricing | Yes | Entry credit, exit debit, maximum simulated profit and loss, stop-loss overshoot, take-profit and stop-loss frequency, holding time, late and unresolved exits, pricing and cost sensitivity |

Underlying observation continues after the simulated trade exits, up to exitBy, so an early stop can be told apart
from a genuinely bad entry. Report horizons that have no data separately, and never fill them with data from
after the session.

## Diagnosis categories

| Category | Covers |
|---|---|
| `DATA_QUALITY` | Missing, stale or bad data |
| `ENTRY_SIGNAL` | Quality of the entry signal |
| `ENTRY_TIMING` | Entering too early or too late |
| `RULE_WEIGHT` | Score weights |
| `RULE_THRESHOLD` | A single rule's threshold |
| `RULE_REDUNDANCY` | Several rules expressing the same information |
| `SCORE_THRESHOLD` | The total score needed to enter |
| `MARKET_REGIME` | Behavior in different market conditions |
| `DIRECTION_BIAS` | Call versus put differences |
| `STRIKE_SELECTION` | Delta, strikes, spread width |
| `EXIT_LOGIC` | Take-profit, stop-loss and time exits |
| `PRICING_MODEL` | Option price estimation error |
| `RISK_MANAGEMENT` | Drawdown, losing streaks |
| `OVERFITTING` | Parameters fitted to noise |
| `IMPLEMENTATION` | Program logic errors |

These categories organize research records only; they are not part of TradeEvo core.

## Diagnosis lifecycle

```
SUSPECTED → SUPPORTED → (experiment) → CONFIRMED or REJECTED
                       ↘ INCONCLUSIVE (keep collecting data)
```

- `SUSPECTED`: an anomaly and a possible cause.
- `SUPPORTED`: more evidence points the same way, but no experiment has tested it.
- `CONFIRMED`: an experiment supports it, under that experiment's conditions only.
- `REJECTED`: an experiment does not support it.
- `INCONCLUSIVE`: the evidence is mixed or too thin.

Never delete a rejected diagnosis. Failed ideas are part of what the research has learned.

## Experiment end states

`ACCEPTED`, `REJECTED`, `INCONCLUSIVE` or `PENDING_VALIDATION` (it passed on development data and waits for
unseen data). An experiment does not have to end in an accepted change. Write the hypothesis, settings, metrics,
acceptance and rejection criteria and the validation evidence needed before the run, never after seeing the
result. Report results per trade and per valid trading day, with paired comparisons on the same days where
possible.

## Final recommendation codes

`KEEP_CURRENT`, `TEST_CANDIDATE`, `COLLECT_MORE_DATA`, `FIX_DATA_QUALITY`, `INVESTIGATE_PRICING`,
`INCONCLUSIVE`. The human decision is `PENDING`, `APPROVED`, `REJECTED` or `REVISED`.
