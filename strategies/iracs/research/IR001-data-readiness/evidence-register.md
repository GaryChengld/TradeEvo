# IR001 evidence register

Audit date 2026-12-08. Paths are relative to the repository root unless absolute.

## Source identities

| Key | Source | Identity |
|---|---|---|
| M | `main` worktree `C:\Workspaces\TradeEvo` | commit `d5fd5f13c40f63dcd807daa49604995343d3ff0d`, clean at start |
| TB | Branch `track-b/initialize-market-research` (read with `git show`) | commit `ce3e6421f224f98d386af94dc0a7f31d849b851f` |
| TBW | Uncommitted files in `C:\Users\Gary\AppData\Local\Temp\TradeEvo-track-b-init-431a1b8` | SHA-256 per file, below |
| RAW | `C:\Workspaces\sharedData\ODTE-SPX\rawdata\2026-11-02.json` (the one file opened) | SHA-256 `53f3c8295868dcf46e65ea8776cb365a12149ebb3ead940e00dd076aba9c2734`, 28,820 bytes |
| REG | `strategies/odte-spx-credit-spread/development/data-exposure-registry.md` | SHA-256 of working file `7c309238b505be06b5e1df017b8f78f161b539b17a642b2f70667c329a1e3e4f` (line endings are local) |

TBW file hashes (all under `market-research/strategies/odte-spx-credit-spread/`):

| File | SHA-256 |
|---|---|
| `findings/track-b-research-handoff.md` | `f8925d696636980004c4aa1e1432d3b94960f06b120e79869e5d7945ae5d2329` |
| `decision-log.md` | `0927ef5ba6974a90cd74c2cc85df88b29698e8f2c5940e2b6e4b08d2f687a6d7` |
| `studies/MR040-archived-opportunity-pattern-prioritization/report.md` | `5f8218822c3c43e3ee87c2331dc2125fbcacd67e4a791ea023d143dcf6e152f9` |
| `studies/MR041-ccs-stabilization-development/closure.md` | `844052eb505da9d4f5fbf90ed1a27b1d855615ad00b3be9aebf6a149e869a866` |
| `studies/MR042-ccs-stabilization-opportunity-anatomy/closure.md` | `7e46c221a8b9be9ef7d4a56fa29100ead2886cee8bc36a294b8c43a3c9b31ba6` |
| `studies/MR043-ccs-pullback-development/closure.md` | `7d5a7bb5cb3dbe03f663f553f2e7b9589fccf5d32d2c23175e54e24cf3731ea4` |

Hashes are of the bytes on this machine on the audit date.

## Statuses

VSF = VERIFIED SOURCE FACT. RHE = REPORTED HISTORICAL EVIDENCE (from an earlier study, not recomputed).
DA = DESIGN ASSUMPTION. UNK = UNKNOWN. UNS = UNSUPPORTED.

## Findings

Abbreviations: `odtespx/` = `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/`;
`TA/` = `strategies/odte-spx-credit-spread/`; `MR/` = `market-research/strategies/odte-spx-credit-spread/studies/`;
`opp/` = `market-research/strategies/odte-spx-credit-spread/src/opportunities/`.

| ID | Finding | Source (identity) | Status | Limitations | Relevance to IRACS |
|---|---|---|---|---|---|
| E01 | A raw day holds `timestamp`, `market_data.spx.{daily_stats,candles_5m}`, `market_data.spy.daily_stats`, `market_data.other_indexes_history`, `positions`, `market_summary`. No schema version field; no SPY candles | RAW | VSF | One file; other days may differ | Data dictionary |
| E02 | Candle keys `t,o,h,l,c,v,vwap`; history keys `time,vix,add,tick`; an absent value is an absent key | RAW | VSF | One file | Missing-data handling |
| E03 | Candle `t` is the bar start; the bar labelled `t` is complete at `t+5`; `16:00` is a closing print, not a bar | `TA/README.md` "Timestamp conventions"; `TA/diagnostics/D013-data-quality.md` (M) | RHE (collector code confirmed by owner 2026-12-02) | Collector code not re-read in IR001 | Decision clock |
| E04 | Candle `v` is SPY share volume. `vwap` is a cumulative SPX typical-price average weighted by SPY volume, starting at the first kept bar | `TA/README.md`; `MR/MR008-context-data-readiness/indicator-audit.md` (M, TB) | RHE | 19 of 11,466 bars had zero SPY weight (MR008). No SPX volume exists | VWAPDistance, RelativeVolume |
| E05 | History points are 1-minute TradingView bar closes polled about every 5 minutes; one combined label per row; no per-symbol receipt time; rows can be overwritten before export | MR008 indicator audit (TB) | RHE | A collector comment estimates 5 to 7 minutes of index datafeed delay; unverified per observation | VIX, ADD, TICK causality |
| E06 | MR008 classed no historical indicator as verified causal entry-time availability. SPX bar completion is only a lower bound for visibility | MR008 indicator audit (TB) | RHE | Classes are A to D; none is A | Live-time realism |
| E07 | VIX = CBOE index level; ADD = NYSE advancers minus decliners; TICK = NYSE upticks minus downticks | MR008 indicator audit (TB) | RHE | Provider definitions, not re-verified | Data dictionary |
| E08 | The Java reader parses candles (`o,h,l,c,vwap` all required), `vix`, `add`, GEX walls and regime, positions. It does not parse `v` or `tick` | `odtespx/DayData.java` (M) | VSF | Describes this reader only | TICK and volume features need a reader or the Python path |
| E09 | Engine cut at T: candles with `t ≤ T−5`, points with `time ≤ T`, GEX only if stamped on the date at or before T | `odtespx/MarketView.java` (M) | VSF | The point labelled T is captured about 10 s after T (E05) | Causality |
| E10 | VIX validation: range 5 to 100, 50% step, new level confirmed by the next point, checked against earlier points only. ADD and TICK have no validation | `odtespx/VixValidation.java`, `DayData.java` (M) | VSF | A plausible wrong value can pass | VIXLevel |
| E11 | The engine uses the last accepted VIX or ADD up to 10 minutes old; Track B extraction requires the exact label and fills nothing | `MarketView.java`, `TA/README.md` (M); MR008 (TB) | VSF / RHE | Two incompatible policies | Design decision |
| E12 | Engine lookbacks: VIX/ADD change accepts a reference up to 5 minutes older than the horizon; `change30mPct` accepts any older candle; `momentum` uses exact labels | `odtespx/DiagnosticFacts.java`, `MarketView.java` (M) | VSF | Tolerance can silently lengthen a window | Do not inherit |
| E13 | Track B lookback of h minutes requires every completion slot from T−h to T, including the anchor slot. No slot completes at or before 09:30, so a 30-minute lookback is absent at 10:00 on every day | `opp/displacement_features.py` `exact`, `opp/risk_discovery_market.py` `completed_range` (TB) | VSF | Consistent with MR039's 3,327 of 3,552 lookback-ready marks (225 = 148 + 77); that reconciliation is IR001 arithmetic, not recomputation | Entry-window readiness |
| E14 | 148 files 2026-04-01..11-24: 71 have the 09:30 candle, 77 start at 09:35 (collector drops a zero-volume ^GSPC bar) | `TA/diagnostics/D013-data-quality.md` (M); MR008, MR028 (TB) | RHE | Not recounted | Opening history |
| E15 | `daily_stats.o` matches the 09:30 open on the 71 complete files, but `daily_stats` is written after the close | D013; `TA/README.md` (M) | RHE | Must not be used intraday | Session anchor |
| E16 | In 10:00–12:00, 148 dates: SPX OHLC missing 0/3,552; accepted VIX missing 272 (7.66%); ADD 259 (7.29%); TICK 244 (6.87%) | MR008 indicator audit (TB) | RHE | Exact-label counting, grid denominator | Model coverage |
| E17 | GEX is one dated snapshot per day: present on 141/148, usable before the first decision on 136/148; no verified publication or receipt time; units and method not identified | MR008, D013 (TB, M) | RHE | In the opened file the text describes the previous session's close | Gamma features |
| E18 | Days 04-01 and 04-02 have duplicate or out-of-order times; the engine skips them (146 valid days). Track B studies use 148 | `TA/README.md`, REG (M); MR028 (TB) | RHE | Calendars differ by 2 days | Calendar choice |
| E19 | There are no closed-session files or early-close marks | D013d (M) | RHE | A gap cannot be told from a holiday | Calendar |
| E20 | The `vix` field sometimes holds another symbol's value; E022 flags contamination days (L1 9, L2 7, L3 1) | `TA/lessons-learned.md`, REG (M) | RHE | Detection is plausibility-based | Data quality |
| E21 | 146 valid days are DEVELOPMENT_EXPOSED; 11-02..11-19 also calibrated the option simulator; dates after 11-24 are sealed | REG (M) | RHE | Registry cannot see off-record viewing | Protected data |
| E22 | Eight raw file names exist after 11-24 (11-25, 11-27, 11-30, 12-01, 12-02, 12-03, 12-04, 12-07). The registry lists the first seven; 12-07 is sealed by its default rule | Directory listing; REG §4.2 | VSF | Names only; none opened | Boundaries |
| E23 | MR039 found zero verified eligible untouched dates; its 720-session confirmation protocol waits | `MR/MR039-*/report.md`, `exposure-audit.md` (TB) | RHE | — | No independent validation available |
| E24 | MR028 reproduced 7,104 side paths over 148 sessions, 3,552 decisions (24 per day, `10:00 ≤ available-at < 12:00`). Support: all through 60 min, 3,550 at 90, 3,544 at 120, 3,528 at the deadline, per side | `MR/MR028-*/report.md`, `MR016` specification (TB) | RHE | 12:00 is not a mark | Label reuse |
| E25 | Adverse excursion = `max(0, sign × (extreme − spot))` over completed bars after the anchor, exact contiguous bars required | `opp/risk_discovery_market.py` `path` (TB) | VSF | 5-minute bars give no intrabar order | Matches the proposed IRACS definitions |
| E26 | The inherited path deadline is 15:00 (Policy D). No 15:45 horizon is stored | `MR/MR020` specification, `opp/chronological_source.py` (TB) | VSF | Stored tapes not opened | 15:45 labels |
| E27 | MR028 market run `20261207T020549Z-c8416220a4` has `causal.jsonl.gz` and `future-risk.jsonl.gz` separately; reproduction run `20261207T020603Z-5bcfa6b294`; hashes pinned in `market-freeze.json` | `MR/MR028-*/market-freeze.json`, `verification.md` (TB); directory listing of `C:\Workspaces\sharedData\ODTE-SPX\market-research\` | RHE (hashes), VSF (files exist) | Tapes not opened and not re-hashed | Reuse candidate for IR004 |
| E28 | Call Session Location: +34.94 pp matched SLR difference [26.97, 42.60], 237 pairs, 81 dates; exploratory association on a future-derived label | MR028 report (TB) | RHE | Not an executable edge | Context only |
| E29 | MR029 failed both support gates and advances no waiting rule; MR030 to MR033 failed progression; MR034 stopped on archive capability; MR035 to MR037 are archive infrastructure; MR038 did not advance (insufficient support); MR037 found 1,588 of 5,195 positions with complete valuation prefixes | Reports (TB), handoff (TBW) | RHE | Report summaries read, not recomputed | Owner's §7 statements confirmed |
| E30 | MR040 NONE; MR041 insufficient comparable support; MR042 NONE; MR043 NONE. D125 paused pattern work; D126 accepted the handoff and put Track B on standby | Closures, decision log, handoff (TBW) | RHE | **Uncommitted** | §7 confirmed; no pattern research restarted |
| E31 | Track A newer decision: E023 closed, not adopted; v3 official, v25 development baseline (unvalidated) | `TA/experiments/E023/closing/E023-final-closing-report.md` (M) | RHE | — | No earlier verdict changed |
| E32 | Most modeled stops in MR025 had no observed short-strike touch; a low underlying excursion can coexist with an unfavorable modeled payoff | `current-research-state.md`, handoff (TB, TBW) | RHE | Model-priced | ADR and NSLR are not premium stop risk |
| E33 | Historical value of live-time latency for SPX, VIX, ADD, TICK, GEX | No receipt data exported (E05, E06, E17) | UNK | Cannot be resolved from this archive | Executability |
| E34 | Intraday gamma history; SPX volume; intrabar price order; per-symbol receipt times | E04, E17, E25, E05 | UNS | Not in the data | Excluded capabilities |
| E35 | IR001 treats a point labelled `time ≤ T` and a candle with `t ≤ T−5` as available at T for historical research | Accepted by the owner for Track A (2026-12-02) and used exploratorily by Track B (D035) | DA | Not accepted by the owner **for IRACS** yet | All readiness statuses rest on it |

## Access note

The structure listing of RAW also printed that date's `daily_stats` (end-of-day) values for `spx` and `spy` and the
first entry of a few arrays. `positions` was not expanded. No value was used in any finding other than field names,
types and time formats. The date is DEVELOPMENT_EXPOSED.
