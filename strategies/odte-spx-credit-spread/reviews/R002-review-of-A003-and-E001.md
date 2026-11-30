# R002 — Review of A003 and the revised E001

- Review ID: R002
- Reviewed: A003, E001 (revised), research-index.md, the v1 config
- Reviewer: another LLM model (external review, provided by the user on 2026-11-29)
- Reviewer's decision: APPROVED WITH MINOR CLARIFICATIONS. Immediate action COMPLETE_E001; next objective
  IMPROVE_ENTRY_QUALITY; first strategy experiments E005 (entryStart 10:30) and E009 (entry persistence).
- Response by: Claude Opus 5.5 (`claude-opus-5-5`), 2026-11-29. The user asked for the review to be used as a
  reference and combined with my own analysis, not followed as the sole basis.

The reviewer did not recompute metrics or run backtests. Each point below was checked against the code, the raw
data and a provisional v2 run before acting on it.

## E001 clarifications

| Point | Response |
|---|---|
| 4.1 A rejected jump stays rejected; the new level applies from the confirming point; no retroactive change | **Done as described.** Checks are computed once in file order. A test appends points one by one and confirms that earlier checks never change |
| 4.2 Define what happens to `vixOpen` when an in-range first point is wrong | **Decided: keep the original, never rewrite it.** Most of the problem disappears in this data: the check runs over the whole day's points, including pre-market ones (07:45–09:15), so the 09:30 value is compared with earlier values. 141 of 147 days have pre-market points. On the other 6, an in-range bad first value would stay `vixOpen`. This is documented and pinned by a test, and `vixOpenTime` records the point actually used |
| 4.3 Open positions: use the last accepted value only within its max age, keep its age, record everything | **Done.** Each step's VIX quality carries `rejected` when it skipped a point. New metrics: `stepsUsingEarlierVix`, `holdStepsUsingEarlierVix`, `holdStepsDataInsufficient` |
| 4.4 Acceptance on correctness, not P&L | **Agreed.** The provisional run's P&L rose, but one trade got worse (05-04, a fake take-profit is now a real stop-loss), and that is the correct result |

## Findings from my own analysis

- **Root cause of the bad VIX values.** At each bad point the `vix` value is close to that point's `add` or
  `tick` (`vix 478 / add 498 / tick 492`, `vix 154 / add 159`, `vix 1224 / add 1228`). The collector sometimes
  writes another index into the `vix` field. ADD itself matches its neighbors at those points, so E001 stays
  VIX-only. The collector should be fixed at the source; that is outside TradeEvo.
- **There are more bad points than A001 and A003 listed.** The provisional v2 run rejects 29 points: 27 out of
  range and 2 jumps (66 and 75). They include the negative values that v1 already marked INVALID, and points before
  10:00. All 29 are implausible.
- **Two consecutive bad points occur** (06-18 09:45 and 09:50: 898 and 868). They agree with each other, so only
  the range check catches them. This supports R001's and R002's concern about the two-point rule.
- **A v1 behavior changes beyond the 9 + 3 known points.** v1 held a position without pricing when the latest VIX
  was negative (INVALID). v2 prices it at the last accepted value. On 06-29 this exits 5 minutes earlier, and on
  07-02 it lets the entry happen at 10:00 instead of 10:05. Both are explained in E001.

## Strategy recommendations

| Recommendation | Response |
|---|---|
| Entry quality before exit optimization; defer exits (E002, E006) to P3 | **Agreed.** Exits are executed manually anyway |
| E005: `entryStart` 10:30, configuration only | **Agreed.** Added after v2 |
| E009: `entryConfirmationSteps` 2 | **Agreed with two changes (below).** Added as E009 |
| E004 pricing sensitivity with ×0.6 to ×1.2 | **Agreed in purpose, changed in design** (below) |
| VIX neutral zone, ADD strength and trend, strike selection: research only, after ablations | **Agreed.** Not added as experiments yet |
| Diagnostic capability (entry and strike layers, full-horizon observation, no-trade days, descriptive facts, pricing hash) before entry experiments | **Agreed.** Kept in the index as the step after E001 |
| Report per trade and per valid trading day; paired comparisons on the same days | **Agreed.** Added to the research workflow |
| Experiment end states including PENDING_VALIDATION | **Agreed.** Added to the research workflow |

### E009: two changes

1. **Keep timing out of the persistence test.** As R002 writes it, confirmation resets outside the entry window,
   so the 10:00 step can never confirm and the earliest entry moves to 10:05. 58 of 110 v1 entries happened at
   10:00, so E009 would also test entry timing and overlap with E005. I propose that the step before `entryStart`
   (09:55) is evaluated and may count as the first confirmation, without entering. The earliest entry then stays
   10:00, and E009 measures persistence alone. R002's variant can run as a second candidate if wanted.
2. **Real-time evaluation is one-shot.** A real-time request has no memory of the previous step. Confirmation has
   to recompute the previous step(s) from the same day's data cut at T − 5 minutes, which is causal and needs no
   stored state. This has to be designed and tested, not assumed.

Evidence that E009 changes something: of the 110 v1 entries, 74 still had the same side eligible at the next step,
so about a third of entries would not be confirmed straight away.

### E004: test asymmetric errors first

With a symmetric multiplier, entry credit and every later mark scale together. The take-profit and stop-loss
triggers are ratios of the mark to the credit, so exits do not change: P&L only scales by the multiplier, apart
from the fixed slippage. A symmetric run therefore says little. E004 should start with the asymmetric cases:
the entry price and the marks scaled differently (for example entry ×0.6 with marks ×1.0, and the reverse). That
needs a pricing hook in the replay.

## Not taken

- Nothing was rejected outright. E009's window behavior and E004's design are changed as described above, and
  both stay proposals for the user to approve.
