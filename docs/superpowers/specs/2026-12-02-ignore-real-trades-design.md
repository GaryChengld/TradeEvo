# Ignore real trades in the strategy — short design

- Status: DRAFT for the user's confirmation.
- Decision (user, 2026-12-02): the strategy does not consider real trades. The backtest ignores them. Real-time
  evaluation knows only whether a position is open; with one open it advises whether to close it. Without one it
  advises on entry, and the user decides whether to open. The daily entry limit does not apply in real time.

## Today

`positions` (the file's real trades) is used in three places:

| Where | Use | Effect |
|---|---|---|
| Backtest | `compareRealTrades` writes `details.realTrades` (strategy view and model price at each real entry minute); a parse error adds a warning | Output only; no backtest decision, fill or P&L depends on it |
| Real time | `stateAt` builds the state from the file: the open position, and `entriesToday` = real entries today, open or closed | With `maxEntriesPerDay` 1, a real trade closed earlier today blocks a new entry (`MAX_ENTRIES_REACHED`) |
| Run manifest | The data hash covers the whole file | Unchanged; the data format is kept |

## Change

1. **Backtest:** remove the real-trade comparison and skip `positions` at the parse layer.
   - The backtest parses each day with positions turned off: `DayData.parse(..., readPositions = false)` gives an
     empty list and no positions error, and `positions` is never read.
   - No `details.realTrades` and no "real trades not compared" warning.
   - The 20 extra rule evaluations the comparison made (one per real trade) also disappear. They counted in
     `ruleStats` and in the UNKNOWN warnings derived from them: each rule shows 10,240 evaluations in the D015
     baseline, that is 10,220 trace steps + 20.
2. **Real time:** the state is the open position only.
   - The real-time entry point keeps parsing `positions` (`readPositions = true`).
   - `stateAt` returns the open position at T, if any, and `entriesToday` = 0.
   - So: an open position gives the exit evaluation (HOLD or CLOSE, as today); no open position gives the entry
     evaluation, never `MAX_ENTRIES_REACHED`.
   - The real-time `details` no longer report `entriesToday`, which would always be 0.
   - **Type of `positions`:** missing, null or `[]` means no position. Any other type (an object, a string, a
     number) is an error. Today such a value is silently read as no position.
   - **An error fails the request.** The engine records the run as FAILED, and `POST /api/evaluations` returns
     **HTTP 422** with the record. This applies to a `positions` parse error and to a wrong type, because the open
     position cannot be known.
3. **Unchanged:**
   - the backtest's own simulated state and its `maxEntriesPerDay` (version 3: 1 per day);
   - all rules, prices and exits;
   - the raw data format and the data hash.

## Verification

- Unit tests:
  - real time with a real trade closed earlier today gives an entry evaluation, not `MAX_ENTRIES_REACHED`;
  - real time with an open position gives HOLD or CLOSE;
  - real time with `positions` missing, null or `[]` gives an entry evaluation;
  - real time with `positions` as an object or a string fails, and the API returns 422;
  - the backtest result has no `realTrades`;
  - a backtest over a file with a malformed or wrongly typed `positions` gives no warning and reads no position.
- Regression: re-run version 3 unchanged on the same data and compare with the D015 baseline
  `20261202-184054-98cce0f1`, using a new `compare-diagnostic-runs.py` mode. It requires:
  - `details.realTrades` present in the baseline and absent in the candidate;
  - `ruleStats` of the candidate equal to the per-rule counts (matched / not matched / unknown) recomputed from the
    candidate's trace `ruleResults`;
  - the UNKNOWN warnings of the candidate equal to the ones generated from those counts, in the engine's format;
  - every other warning, every decision, trade, fill, exit, P&L, metric, the strategy config and the data hash
    identical; only the metadata changes already allowed (run ID, times, engine commit) may differ.

  The default mode stays strict.
- The re-run is a correctness check. The D015 baseline stays the v3 diagnostic baseline unless the user decides
  otherwise. The results are identical apart from the dropped field.

## Records

- README: the real-trade comparison and `entriesToday` in real time are removed from the description.
- Index: D003's evidence (the 1.7× from `realTrades`) stays recorded as written. It is no longer computed, and
  pricing research uses quotes (D016).
