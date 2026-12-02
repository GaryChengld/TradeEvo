# D016 — Real-quote coverage: acceptance design for pricing research (D003, D011)

- Status: DRAFT, for its own review. Design only; nothing is implemented or computed. Updated 2026-12-02 with the
  user's first answers:
  - the quote source is pending;
  - the tolerances are the initial proposal;
  - the denominator comes from an independent target list;
  - the reserve stays sealed;
  - the thresholds stay a draft.
- From: the user's decision of 2026-12-02. "Enough real quotes" is defined in advance, separately for entry quotes
  and for quotes while a position is held. Pricing research starts only once coverage meets these pre-written
  thresholds.
- Category: PRICING_MODEL
- Related:
  - D003 (model prices are about 1.7× real fills; SUSPECTED, decisive);
  - D011 (simulated P&L is not identifiable without real mark prices; CONFIRMED).
- **Unchanged:** quotes keep being collected outside TradeEvo. The raw data format (`rawdata`) is not changed. Data
  after 2026-11-24 stays reserved for validation (see design call 4). E008, E002 and E006 stay deferred.

## Why two thresholds

E004 (A006) showed that the sign of simulated P&L follows the ratio of the mark error to the entry error. These
are two different quantities, measured at different moments:
- **Entry quote error:** the model's entry credit against the real spread quote at the entry step. It decides the
  credit and therefore the take-profit and stop-loss levels.
- **Holding valuation error:** the model's mark against the real spread quote at each later 5-minute step while the
  position is open. It decides when the exits fire.

Each needs its own coverage. Many entry quotes and few held-position quotes would measure only the first error,
which by itself cannot settle D011.

## What exists today (checked 2026-12-02, files up to 2026-11-24 only, field names and counts only)

- The raw files have no bid or ask quotes of option legs.
- `positions` holds the user's real trades: 21 positions on 20 days. Each has a spread fill price at entry
  (`entryPrice`) and its exits (`exits`), but no leg quotes. The strategy and the backtest do not use real trades
  (user, 2026-12-02), so they play no part in this design or in the later pricing research.
- No quote file or quote-collection code was found in the shared data folders or the collector repository. Where
  the quotes are being collected is an open question (design call 1).

## Quote record (logical content; storage format chosen with the source)

One record per option leg per capture:

| Field | Meaning |
|---|---|
| `date` | Trading date (ET) |
| `quoteTime` | The quote's own time stamp, ISO with ET offset and seconds (the time the quote was valid, not when it was saved) |
| `captureTime` | When the collector received it (ISO with offset) |
| `root`, `expiry` | Option root (SPXW) and expiry date (must equal `date`: 0DTE) |
| `right`, `strike` | C or P; strike in index points |
| `bid`, `ask` | Prices; sizes optional |
| `source` | Data source and its version |
| `target` | Why it was captured: `entry` or `holding`, with the target spread it belongs to (below) |

The quotes live in their own dataset, for example `{data}/quotes/{yyyy-MM-dd}.json`, beside `rawdata` and not
inside it. Nothing in the raw files or the engine changes.

**Targets: an independent, pre-declared list** (user, 2026-12-02). The denominator of every coverage share comes
from a target list kept apart from the quote files, for example `{data}/quote-targets/{yyyy-MM-dd}.json`. It is
written when the target is set, not extracted from the quotes afterwards.
- Each target holds:
  - an ID and a side;
  - the short and long strike;
  - for `entry`, the entry step T;
  - for `holding`, the position's entry step and its holding window: the planned exit or `exitBy`. The steps are
    fixed in the list in advance.
- A target whose day has no quote file at all still counts, as missing (`no quote file for the day`). Taking the
  targets from the quote files would drop the days with no capture from the denominator.
- Coverage is never measured against trades derived by running a strategy on reserved dates.

## Matching rules (both legs, by time)

For a target step T (an engine evaluation time, every 5 minutes):

1. **As of T, no look-ahead:** a leg quote matches when `T − 60 s ≤ quoteTime ≤ T`. The latest one in that window
   is used.
2. **Legs together:** the two legs' quote times are at most 15 s apart.
3. **Valid quote:** bid ≥ 0, ask > 0, ask ≥ bid, and both are finite. A locked or crossed leg (ask ≤ bid with
   bid > 0) is invalid.
4. **Same contract:** the root, the same-day expiry, the right and the strikes equal the target.
5. **Spread prices** (a credit spread: sell the short leg, buy the long leg):
   - entry natural credit = short.bid − long.ask;
   - closing natural debit = short.ask − long.bid;
   - mid = short.mid − long.mid.

   These are recorded for the later research and not compared here.
6. **The step is matched** when rules 1–4 hold for both legs. Otherwise it is missing, with the first failing reason
   below.

**Missing reasons** (first that applies): `no quote file for the day`, `short leg missing`, `long leg missing`,
`stale` (no quote in the 60 s window), `legs not synchronized` (more than 15 s apart), `invalid or crossed`,
`contract mismatch`, `outside session`.

## Coverage report (counts only)

- **Entry:** per trading day and per side, the declared entry targets, the matched ones, the coverage share and
  the missing count by reason.
- **Holding:** per trading day and per side:
  - the declared positions and their target steps (every 5 minutes from entry + 5 to the exit or `exitBy`);
  - the matched steps;
  - the share of each position's steps that matched;
  - the missing steps by reason.

  Also matched steps by time-of-day bucket: 10–11, 11–12, 12–13, 13–14 and 14–15:45.
- **Totals and minimums** against the thresholds below. Each threshold shows PASS or NOT YET.

The coverage report reads quotes only. It computes no model price and no error, so the pricing research stays
blind until the thresholds are met.

## Thresholds ("enough real quotes"; proposed, fixed at approval)

Pricing research starts when **both** the entry and the holding thresholds pass on the same dataset.

**Entry quotes**
- E1: at least 60 matched entry targets, at least 25 per side;
- E2: matched on at least 20 distinct trading days;
- E3: coverage at least 80 % of declared entry targets overall, and at least 70 % per side, so that missing quotes
  cannot hide a selection;
- E4: no single day holds more than 10 % of the matched entries.

**Holding quotes**
- H1: at least 40 positions with at least 80 % of their target steps matched ("covered positions"), at least 15
  per side;
- H2: at least 1,000 matched holding steps in total;
- H3: at least 100 matched steps in each time-of-day bucket, because the mark error may change as expiry
  approaches;
- H4: covered positions on at least 20 distinct trading days;
- H5: step coverage at least 80 % overall. The share of positions excluded for coverage below 80 % is reported,
  with their sides.

**Why these sizes.** D003's 20 real fills gave model/real ratios from 0.20 to 2.46. A median and a spread of the
error per side need several dozen observations at least, and the holding error needs them across the day. The
numbers are a proposal for review. Once approved, they are not changed after any error is seen.

## Not in scope

- No model-versus-quote error is computed. That is the later pricing research, whose own design will state the
  measures (for example entry error = model credit / natural credit and model credit / mid; holding error = model
  mark / natural debit and model mark / mid) and its criteria.
- No collector change is designed here. The quote source, format and storage follow design call 1.
- No engine change; `rawdata` is unchanged.

## Design calls for review

1. **Quote source (pending, user 2026-12-02).** The fields and the time precision are confirmed once a sample
   from the source is available. The record above is the logical content the coverage check needs.
2. **Matching tolerances: the initial proposal** (user, 2026-12-02): an as-of window of 60 s before T and legs at
   most 15 s apart. They are confirmed with the source sample.
3. **Real trades are not used** (user, 2026-12-02). `positions` plays no part in the strategy, the backtest, this
   coverage check or the later pricing research.
4. **The validation reserve** (user, 2026-12-02). The strategy validation reserve after 2026-11-24 stays sealed.
   - Coverage may be counted from the independent target list and the quote files only.
   - Before any pricing research that needs SPX and VIX, a set of dates separate from strategy validation is
     defined and approved.
5. **Thresholds (draft).** E1–E4 and H1–H5 stay a draft. They are frozen once the quote source and the target
   list are confirmed, and before any pricing error is looked at.
