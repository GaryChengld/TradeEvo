# Proposed prospective market-data contract

Version candidate **1.0**. This is a design for subsequently authorized collection and replay. Use a UTC event store and explicit New York session metadata. Preserve the provider's original timestamp text, precision and units. ISO 8601 timestamps carry offsets. Store normalized UTC separately. Distinguish feed observation, receipt, persistence and usable times.

## Required envelope

| Field | Requirement |
| --- | --- |
| Identity | Immutable event ID, record type, source/feed product, provider symbol, normalized instrument ID, venue or publisher, session ID, and provider sequence or original record ID if supplied. |
| Observation | Observed-as-of timestamp, interval start and expected completion for bars, and final/provisional state. For point data, interval fields are null and observation is the point timestamp. For derived snapshots, record the inputs' as-of times and calculation time. |
| Publication and delivery | Provider publication time and precision if supplied. Local receipt time stamped per response or per symbol at ingress. Collector processing and durable commit times. Use a batch ID for related symbols and retain each symbol's own times. Record clock sync status or uncertainty and monotonic ingress sequence. |
| Value | Original typed payload and content hash. Also store normalized value, unit, transform revision and normalization reference. Separate SPX index OHLC and SPY share volume from the derived VWAP. Include original and transformed values for derivations. |
| Availability and quality | Raw availability, finality, source mismatch, bad units, partial batch, duplicate, revision, delayed, missing, stale, backfilled, out-of-order and provider-error flags. Capture missing expected slots with a status event and reason when known. Record requested interval and coverage. |
| Provenance | Collector commit, configuration hash, parser/schema revision, clock and calendar versions, data feed entitlement, workflow origin, capture host identifier without credentials, and lineage links to source events. Preserve release and configuration transitions in effective-dated manifests. |
| Revisions | Append replacement, correction, cancellation or late events with `supersedes_event_id`, reason and version. Keep both original and corrected rows. Same label with a new receipt is an independent event. Exact duplicate retransmissions are identifiable without deleting timing evidence. |

For Gamma, require publisher/model version, snapshot observation interval, input quote vintage, market coverage, sign convention, dealer-position assumption, nominal vs normalized exposure units and reference spot. Unknown units or observation/receipt lineage are explicit quality failures for quantitative use. Record absolute SPX levels separately from exposure totals and any dimensionless scores.

## Point-in-time reconstruction

1. Use an approved calendar to create expected source and decision times. Resolve actual session boundaries and DST in New York with an explicit UTC offset. Missing dates, holidays and shortened sessions are distinct.
2. For each symbol at decision UTC time T, consider records with proven receipt and successful processing at or before T. For a completed-bar feature also require known finality and bar completion at or before T. Honor any later known publication timestamp and record contradictions. The operational availability time is the maximum of the required observed gates. Multi-input features become available only when all required legs or components are available and quality checks pass.
3. Apply revisions visible by T using source sequence plus deterministic ingress ordering. Revised/backfilled values delivered after T never change the prior state. If the verified receipt is missing, exclude the record from the causal stream. A hypothetical reconstruction can use an explicitly tagged alternative stream, with separately reported counts.
4. Use the predeclared maximum age for that feed and analysis after receipt, and stale age measured from observation (or bar end for bars). Track receipt lag and processing lag separately. If known, compute publication lag and transit lag. Treat an ambiguous time or uncertain age above the gate as unassessable. A last-observed hold is permitted only for a separately declared point-in-time estimator with explicit original observation and age, never as a fabricated bar or quote. Avoid look-ahead interpolation.
5. Produce a decision trace with requested fields, event IDs actually available, age, exclusion reasons, revisions known at T, and feature code hash. Use the same trace semantics for live capture and replay. Keep independent outcomes keyed separately from the feature stream.

Acceptance cases require out-of-order and duplicate deliveries, mixed-symbol snapshot times, late corrections, finalized bar versus provisional updates, clock uncertainty, denied authorization, missing and stale values, DST and shortened holidays, null timestamps, and replay/live parity. Freeze the four observed clocks and quality gates before prospective validation. [Validation protocol](validation-protocol.md)
