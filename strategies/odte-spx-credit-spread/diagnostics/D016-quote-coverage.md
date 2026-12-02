# D016 — Real-quote coverage: acceptance design for pricing research (D003, D011)

- Status: **ON HOLD** (user, 2026-12-02). There is no API for option quotes, so pricing continues with the model
  (the engine's Black-Scholes pricer). The design stays a DRAFT, revision 2, and resumes only when a quote source
  exists. Nothing is implemented or computed. Pending at that point: the quote source, how targets are generated,
  and the separate pricing-research dates.
  - Already settled: the denominator comes from an independent target list; the reserve stays sealed; the
    thresholds stay a draft.
  - Revision 1 adds:
    - the collection schedule and target registration;
    - executable matching rules;
    - H2/H3 counted on covered positions only;
    - the split between the collection inventory and admission to pricing research.
  - Next (user): get a sample from the quote source, settle target generation and time matching, then freeze
    E1–E4 and H1–H5.
- From: the user's decision of 2026-12-02. "Enough real quotes" is defined in advance, separately for entry quotes
  and for quotes while a position is held. Pricing research starts only once coverage meets these pre-written
  thresholds.
- Category: PRICING_MODEL
- Related:
  - D003 (model prices are about 1.7× real fills; SUSPECTED, decisive);
  - D011 (simulated P&L is not identifiable without real mark prices; CONFIRMED).
- **Unchanged:** quotes keep being collected outside TradeEvo. The raw data format (`rawdata`) is not changed. Data
  after 2026-11-24 stays reserved for strategy validation (design call 4). E008, E002 and E006 stay deferred.

## Why two thresholds

E004 (A006) showed that the sign of simulated P&L follows the ratio of the mark error to the entry error. These
are two different quantities, measured at different moments:
- **Entry quote error:** the model's entry credit against the real spread quote at the entry step. It decides the
  credit and therefore the take-profit and stop-loss levels.
- **Holding valuation error:** the model's mark against the real spread quote at each later 5-minute step while the
  position is open. It decides when the exits fire.

Each needs its own coverage, and on the **same spreads**. Many entry quotes and few held-position quotes would
measure only the first error, which by itself cannot settle D011.

## What exists today (checked 2026-12-02, files up to 2026-11-24 only, field names and counts only)

- The raw files have no bid or ask quotes of option legs.
- `positions` holds the user's real trades: 21 positions on 20 days, with fill prices and exits but no leg quotes.
  - Real-time mode still uses `positions` to know whether a position is open now.
  - The backtest does not read it (user, 2026-12-02), and it plays no part in this design or in the later pricing
    research.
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
| `targetId` | The target it was captured for. **Optional:** under option A (a cached chain) quotes are kept by contract and time before any target exists, and are linked to targets only by matching |

The quotes live in their own dataset, for example `{data}/quotes/{yyyy-MM-dd}.json`, beside `rawdata` and not
inside it. Nothing in the raw files or the engine changes.

## Schedule and targets (the denominator)

**Collection schedule.** A schedule file, for example `{data}/quote-schedule.json`, lists the dates on which
collection is planned. It is written in advance and only ever extended forward. It is independent of the target
lists and the quotes, so a day whose target list was never written still shows up:
- **No plan:** an unscheduled date. It is not part of any denominator.
- **Target list missing:** a scheduled date without a target list. It is a day-level gap and counts against
  coverage. Its expected targets are counted by the generation rule below.
- **No quote file:** a scheduled date with a target list but no quote file. Every target of the day is missing.

**Expected slots (the real denominator).** For each scheduled date, the schedule defines the expected slots before
the day starts:
- entry steps: 10:00, 11:00, 12:00, 13:00 and 14:00;
- sides: CALL and PUT;
- for each (date, step, side), one entry slot and one linked holding slot.

The holding slot's steps run every 5 minutes from T + 5 to `exitBy` (15:45, inclusive).

| Day | Entry slots | Holding slots | Holding steps |
|---|---|---|---|
| Normal | 10 | 10 | 450 (per side: 69 + 57 + 45 + 33 + 21) |
| Early close | From the schedule's closing time and `exitBy` for that day, fixed in advance | Same | Same |

Every expected slot is in the denominator whatever the target files contain. A slot ends in exactly one status:

| Status | Meaning | Counts as |
|---|---|---|
| `target registered` | One valid target fills the slot | Then matched or missing by the rules below |
| `target list missing` | The day has no target list | Missing |
| `side missing` | The list has the step but not this side | Missing |
| `candidate unavailable` | The rule could not produce a spread (for example, no valid candidate at the lock time) | Missing; reason recorded |
| `registered late` | The target was registered after its deadline (below) | Missing |
**Duplicates are an exception reported apart, not a status.** When a slot has more than one target, the first valid
one fills it, and the slot counts once: matched if that target matched, otherwise missing. The extra targets are
listed as anomalies.

A slot still counts as exactly one missing in each of these cases:
- the whole step was never registered;
- only late registrations exist;
- the holding target's link to its entry target is invalid.

A target outside every slot (an unscheduled step or date) is ignored and reported. A holding target is valid only
when it is linked by `entryTargetId` to the entry target of the same slot and the same spread.

**Target timing (depends on the quote source; design call 1).** The spread must be known before the quotes can be
captured. Which option applies depends on what the source can deliver:
- **A. The source caches the full option chain before T.** The spread is decided at T from information available
  at T: the call and put candidate that real-time evaluation reports at T, with the delta rule and 10-point width.
  It is registered by T + 60 s. The leg quotes are then taken from the chain as it was visible at T. The target
  records `decidedAt` = T.
  - The real-time result at T (its `candidates` field) or the request record is kept as a snapshot. It proves that
    the spread registered by T + 60 s is the one selected at T.
  - Quotes are stored by contract and time without a `targetId`, and are linked to the target only by matching.
- **B. The source can only subscribe to named contracts.** The spread is locked before T by a fixed rule: the
  real-time evaluation's candidate at the lock time L = T − 5 min. It is registered by L + 60 s, and the
  subscription runs from then on. Quotes are still matched at T. The target records `lockedAt` = L, and the gap
  between the locked strike and the candidate at T is reported, not used.
  - The 10:00 target is locked at 09:55. The engine produces candidates before its entry-window check and returns
    them in the real-time result's `candidates`, so this works mechanically.
  - B is usable only if the sample shows two things: valid SPX and VIX at 09:55, and both legs' quotes arriving
    before T after subscribing.
  - A candidate that cannot be produced at L still counts in its slot (`candidate unavailable`).

The candidate is taken whether or not the strategy would enter, so the targets depend on no decision or outcome.

## Matching rules (executable order, per leg, then per spread)

For a target step T (an engine evaluation time, every 5 minutes), for each leg:

1. **Contract:** keep the leg's quotes whose root, expiry (= date), right and strike equal the target's.
2. **Visible at T:** keep the quotes with `quoteTime ≤ T` **and** `captureTime ≤ T`, and with `quoteTime ≥ T − 60 s`.
   A quote that arrived after T was not visible at T.
3. **Latest:** take the one with the latest `quoteTime`. On a tie, take the latest `captureTime`; on a further tie,
   the last record in file order.
4. **No fall-back:** the validity check is applied to that latest quote only:
   - bid and ask finite, bid ≥ 0, ask > 0;
   - **ask > bid**. A locked quote (bid = ask) or a crossed one (bid > ask) is invalid. Revision 1 had written
     ask ≥ bid by mistake; the exclusion of locked quotes from the first draft is kept.

   If the check fails, the leg is `invalid, locked or crossed`, and no earlier quote is used. A trader at T would
   have seen this quote.

Then, for the spread:

5. **Legs together:** the two latest quotes' `quoteTime` differ by at most 15 s. Otherwise the step is `legs not
   synchronized`, with no fall-back to older pairs.
6. **Spread prices** (a credit spread: sell the short leg, buy the long leg):
   - entry natural credit = short.bid − long.ask;
   - closing natural debit = short.ask − long.bid;
   - mid = short.mid − long.mid.

   These are recorded for the later research and not compared here.

**Missing reasons** (per leg, the first that applies, in order):
1. the slot statuses above (`target list missing`, `side missing`, `candidate unavailable`, `registered late`);
2. `no quote file for the day`;
3. `short leg missing` or `long leg missing`: no quote for the contract at all;
4. `no quote in window`: no quote with `T − 60 s ≤ quoteTime ≤ T`, whenever it arrived;
5. `captured after T`: quotes exist in that window, but none had `captureTime ≤ T`;
6. `invalid, locked or crossed`;
7. `legs not synchronized`;
8. `outside session`.

Reasons 4 and 5 are tested in this order, so a late arrival is never counted as stale.

**Historical variant (reported apart, never counted).** The same matching with only the arrival condition
(`captureTime ≤ T`) removed. The 60 s age limit on `quoteTime` stays. It shows how much is lost to delivery delay
and can serve as a historical reference, and it never counts toward E or H.

The 60 s window and the 15 s synchronization are initial values, to be confirmed with the source sample.

## Two reports: inventory and admission

- **Collection inventory** (all collected dates, reserved ones included).
  - It reads only the schedule, the target lists and the quotes: coverage per day and side, missing reasons, and
    days by status.
  - It reads no candle, no SPX or VIX value and no strategy result.
  - It never decides whether pricing research may start.
- **Admission to pricing research.** E1–E4 and H1–H5 are computed **only on the dates approved for pricing
  research**, a list kept separate from strategy validation (design call 4). Quotes on other dates cannot push the
  research sample over the thresholds.

Neither report computes a model price or an error, so the pricing research stays blind until admission.

## Thresholds (draft; frozen after the source sample and target rules are settled, before any error is seen)

Admission passes when **both** the entry and the holding thresholds pass on the approved pricing-research dates.

**Entry quotes**
- E1: at least 60 matched entry targets, at least 25 per side;
- E2: matched on at least 20 distinct trading days;
- E3: coverage at least 80 % of expected entry targets overall (target-list-missing days included), and at least
  70 % per side. E3 limits the missing share but cannot rule out selection bias, so the coverage by side, step and
  day is always reported beside it;
- E4: no single day holds more than 10 % of the matched entries.

**Holding quotes** (the sample is the **covered positions**: holding targets with at least 80 % of their steps
matched **and** their linked entry target matched)
- H1: at least 40 covered positions, at least 15 per side;
- H2: at least 1,000 matched steps **within covered positions**;
- H3: in each time-of-day bucket (10–11, 11–12, 12–13, 13–14, 14–15:45), at least 100 matched steps within covered
  positions, **from at least 10 distinct trading days**. This keeps a few dates with long runs of consecutive steps
  from filling a bucket;
- H4: covered positions on at least 20 distinct trading days;
- H5: step coverage at least 80 % over all expected holding steps. The positions excluded from the covered set are
  reported by side and reason.
- **Reported beside H2 and H3 (before they are frozen): the de-duplicated holding steps.** The same spread can be
  chosen at several entry steps of a day, and then its holding windows share the same quotes. The report counts
  the distinct (date, short contract, long contract, step) observations within covered positions, next to the
  raw step counts.
  - **User preference (2026-12-02, to confirm at freezing):** H2 and H3 use the de-duplicated steps as their
    minimum sample, because holding windows that share one quote add no valuation observation.
  - H1 and H5 keep measuring coverage over the pre-declared holding targets.

**Why these sizes.** D003's 20 real fills gave model/real ratios from 0.20 to 2.46. A median and a spread of the
error per side need several dozen observations at least, and the holding error needs them across the day.

## Not in scope

- No model-versus-quote error is computed. That is the later pricing research, whose own design will state the
  measures (for example entry error = model credit / natural credit and model credit / mid; holding error = model
  mark / natural debit and model mark / mid) and its criteria.
- No collector change is designed here. The quote source, format and storage follow design call 1.
- No engine change; `rawdata` is unchanged.

## Design calls for review

1. **Pending: the quote source, how targets are generated, and the separate pricing-research dates.**
   - The source sample confirms the fields, the time precision, and whether a full chain can be cached before T
     (option A) or only named contracts can be subscribed (option B, with a lock 5 minutes before T).
   - Also open: who runs the target rule and writes the schedule (the collector or a TradeEvo script), and whether
     the proposed steps are right (10:00–14:00 hourly, both sides).
2. **Matching:**
   - contract, then visible at T (`quoteTime` and `captureTime` ≤ T), then the latest quote;
   - no fall-back for an invalid latest quote or unsynchronized legs;
   - the tie order: `captureTime`, then file order;
   - 60 s and 15 s as initial values;
   - the historical variant reported apart.
3. **Real trades.** Real-time mode uses `positions` only for the current open position. The backtest, this design
   and the later pricing research exclude it.
4. **Dates.** The strategy validation reserve after 2026-11-24 stays sealed.
   - The inventory may count all collected dates from the schedule, target lists and quotes only.
   - Admission and any pricing research use only an approved list of pricing-research dates, separate from
     strategy validation.
5. **Thresholds (draft):**
   - E1–E4 and H1–H5, with H2 and H3 counted on covered positions;
   - H3's per-bucket day floor;
   - E3 reported with its selection diagnostics.

   They are frozen before any pricing error is looked at.

## Review (2026-12-02) — changes in revision 1

| # | Point | Change |
|---|---|---|
| 1 | Who generates targets, when, by what rule; a target list can itself miss a whole day; holding must link to entry | Collection schedule with "no plan" vs "target list missing"; mechanical target rule registered at or before T; holding targets linked to an entry target for the same spread; who runs it stays open |
| 2 | Executable matching order; fall-back; ties; visibility at T | Contract → visible at T (`quoteTime` and `captureTime` ≤ T) → latest → validity, with no fall-back; tie order; `captured after T` reason; historical variant reported apart |
| 3 | H2/H3 on the same sample as H1; H3 day floor; E3 and selection bias | H2/H3 on covered positions; H3 needs at least 10 days per bucket; E3 reported with coverage by side, step and day |
| 4 | Inventory vs admission | Inventory on all dates (schedule, targets, quotes only); E/H thresholds only on the approved pricing-research dates |
| — | Small edits | Real time still uses `positions` for the open position; the reports read the target lists and the quotes |

## Review (2026-12-02) — changes in revision 2

| # | Point | Change |
|---|---|---|
| 1 | Target registration vs quote capture timing | Option A (a cached chain: decided at T, registered by T + 60 s) or option B (contract subscription: locked at T − 5 min, registered by L + 60 s, matched at T); chosen with the source sample |
| 2 | The denominator must cover partial gaps | Expected slots per date, step and side from the schedule (10 entry, 10 holding, 450 holding steps on a normal day; early closes fixed in advance); slot statuses for a missing side, an unavailable candidate, late registration and duplicates |
| 3 | Missing-reason order, historical variant, locked quotes | `no quote in window` before `captured after T`; the historical variant drops only `captureTime ≤ T` and keeps the 60 s age; locked quotes (bid = ask) invalid again, since revision 1's ask ≥ bid was an unintended change |
| — | Shared holding quotes | De-duplicated holding steps reported beside H2/H3 before they are frozen |

## To confirm with the source sample, before finalizing (user, 2026-12-02)

1. **Option A:**
   - quote records may have no `targetId`; quotes are kept by contract and time and linked by matching;
   - the T-time candidate snapshot or request record is kept, to verify the registration by T + 60 s.
2. **Option B:**
   - the 10:00 target is locked at 09:55;
   - it is usable only with valid SPX and VIX at 09:55 and both legs' quotes arriving before T;
   - a missing candidate still counts in its slot.
3. **Duplicates** are an anomaly reported apart. A slot whose first valid target matched counts once as a success.
   A step never registered, a step with only late registrations, or an invalid holding link counts once as missing.

Also recorded: H2 and H3 will most likely use de-duplicated steps; H1 and H5 measure coverage over the declared
holding targets. The thresholds stay a draft.
