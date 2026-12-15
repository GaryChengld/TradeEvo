# RADARS Data and TradeEVO Interface Contract

Evidence basis is the TradeEVO daily file parser and as-of market view, the producer's documented live and daily payload shapes, and synthetic verification of the V001 projection. This contract describes available software interfaces. StrategyResearch data specification rev 0.5 still tracks C1–C7 as OPEN.

## Canonical payload and clock

| Field | Existing format and use |
|---|---|
| `timestamp` | Daily wrapper uses an ET date/time string. Existing TradeEVO parser can extract the date prefix. The wrapper time carries no individual row arrival evidence. |
| `market_data.spx.candles_5m[]` | Five-minute SPX rows. `t` is an ET text label, `o/h/l/c` are numeric index points, `v` is numeric, and `vwap` is optional in the producer and present on the documented daily shape. V001 reads OHLC without requiring VWAP or interpreting volume. |
| `market_data.other_indexes_history[]` | ET text `time` label and optional numeric `vix`, `add` and `tick` fields. VIX is in volatility percentage points. The producer can omit null fields and the entire history section when empty. V001 uses only VIX. |
| `market_data.spx.daily_stats`, `market_data.spy`, `market_summary`, `positions` | Existing context. The V001 projection does not consume these fields. |
| `session: "closed"` | TradeEVO day-file sentinel where supplied. Calendar sessions and early closes require a separate classification. |

The inspected daily payload contains the full regular-session candle series. The inspected live analysis payload carries the latest six five-minute candles and a growing index history where available. A live consumer would need independently evidenced accumulation from the open, preserving first deliveries and revisions across requests. Operational cadence, latency and coverage require provider confirmation. Web or file creation timestamps and equal labels across feeds cannot establish each record's first availability.

TradeEVO's existing intraday view assumes that a candle becomes eligible five minutes after its label and treats history labels as the point clock. Its daily parser reads file order, rejects duplicate/out-of-order labels and requires VWAP for its usable candle list. Its VIX quality policy is specific to existing consumers. V001 requires explicit label-to-bar-end mapping, distinct observed and available times, provider quality, and first-delivery finality. Those differences require the separate read-only `RadarsHistory` projection. It consumes the original fields, preserves numeric units and row order, and retains numeric omissions as unusable input. An unparseable label blocks the join because the row cannot be attributed to a slot. Existing parsers and strategy data policies were left in place.

## Conditional adapter

`RadarsV001Adapter` joins numeric RADARS rows to caller-supplied evidence in row order, with matching labels. It checks that mapped candle ends land on the regular five-minute exchange grid and VIX observations belong to the session date. The caller supplies the exchange date, bar-end mapping, first-availability times, effective quality, and any missing-slot declarations. Multiple deliveries must remain distinguishable in the accumulated history. Equal labels do not establish revision order. The adapter requires all relevant rows and evidence rather than filling gaps from a later snapshot.

V001 uses `America/New_York` for the grid and `Instant` for observations, availability and cutoffs. An exchange calendar supplies date classifications. The session ledger checks numeric OHLC, provider usability, approved grace when available, and first delivery at each causal cutoff. It logs late deliveries and ignored revisions. Explicit missing declarations are optional events; absence before a slot's deadline is pending. Passing a deadline may establish missing under the provisional V001 policy. After a valid/invalid/missing decision, later bars cannot alter that slot. VIX selection uses separately supplied observation and availability times, even when points and candles share a label.

## C1–C7 capability matrix

The classifications describe technical capability, independent of owner acceptance. Historical capabilities below reflect code and schema inspection.

| Group | Existing TradeEVO | Historical simulation input | Actual live input evidence | Future provider or execution dependency |
|---|---|---|---|---|
| C1 SPX bars | PARTIALLY SUPPORTED. OHLC, ET labels and causal slicing by label. | PARTIALLY SUPPORTED. Daily file has full labels and values. First availability, feed flags and revision history are absent from the inspected shape. | PARTIALLY SUPPORTED. Inspected published shape has a rolling six bars. Independently verified first availability, finality and capture continuity are UNKNOWN. | Accumulated session history, first-bar mapping, first delivery, quality, missing announcements and revision ordering. |
| C2 VIX | PARTIALLY SUPPORTED. Point values and labels, with separate legacy validation rules. | PARTIALLY SUPPORTED. Labels and values are recorded. Independent availability is absent. | PARTIALLY SUPPORTED. Producer exposes label and value. Source cadence, observation semantics, usability and first availability are UNKNOWN. | Confirm source timing/cadence, effective quality and deterministic tie behavior. |
| C3 option series and valuations | PARTIALLY SUPPORTED. Configurable deterministic spread pricers with points, strikes, spot, VIX and time as inputs. | PARTIALLY SUPPORTED. MODEL pair marks can be calculated. Historical listings, coherent quote snapshots, closing-mark conventions and arrival evidence are absent from the inspected payload. | UNKNOWN for a usable chain or valuation feed. The inspected RADARS shapes lack the required C3 snapshot interface. | Exact PM series and strike listing, coherent timestamped values, value/precision rules, opening and closing mark conventions, and optional underlying reference. |
| C4 calendar | PARTIALLY SUPPORTED. Exchange timezone and configurable pricing expiration clock. | PARTIALLY SUPPORTED. Dates and a closed-session file marker are recognized. | UNKNOWN for an authoritative holidays, early close and settlement calendar. | Explicit date classification and applicable exchange schedule. |
| C5 order status | NOT SUPPORTED as a production execution interface. Position snapshots and a synthetic X1 contract are present. | NOT SUPPORTED for real acknowledgment, order status and cancellation races. | UNKNOWN for any future broker. | Correlated working, rejected, cancelled, filled and unresolved events, actual residual exposure and atomic combination support. |
| C6 fills, costs and latency | PARTIALLY SUPPORTED. Existing valuation/simulation code can represent modeled prices and execution assumptions. | PARTIALLY SUPPORTED for modeled execution only. V001-specific fill and cost policy is open. | UNKNOWN for actual fill events, event arrival and fee evidence. | Causal events, observed fills and quantities, costs, submission policy and latency. |
| C7 official settlement | NOT SUPPORTED as a sourced official value. V001 accepts a supplied notification and computes spread intrinsic debit. | PARTIALLY SUPPORTED for payoff arithmetic. Official settlement evidence is absent from the inspected payload. | UNKNOWN for an official source connected to TradeEVO. | Series-matched official value, availability and reconciliation of outstanding orders and exposure. |

## Valuation, execution and storage boundaries

TradeEVO's `SpreadPricer` interface is compatible with conditional MODEL valuations. Pricing configuration remains external to V001. The valuation provider must certify listing and snapshot coherence and supply observation and record-availability timestamps. Marks carry MODEL or QUOTE and zero can be a valid mark. A mark never supplies fill price or settlement. The inspected payload does not establish coherent option quotes or whether an underlying reference travels with those quotes.

The draft X1 interface supplies order submissions, status and cancellation, actual net credit/debit, residual exposure, optional dollar costs and official settlement notifications. A future X1 provider must reconcile canceled orders before confirming zero fill and keep event time distinct from availability. Local order IDs are scoped to a session, so an external provider would need session/series and order correlation. Broker execution, marketable order construction, crash recovery and reconciliation across sessions are future dependencies.

TradeEVO can store create-only diagnostic artifacts under a run identifier. The diagnostic artifact remains internal. Any future externally released English Markdown report derives its destination from the approved strategy ID, version ID and run ID. This interface describes capabilities without certifying a live feed or setting StrategyResearch's confirmation statuses.
