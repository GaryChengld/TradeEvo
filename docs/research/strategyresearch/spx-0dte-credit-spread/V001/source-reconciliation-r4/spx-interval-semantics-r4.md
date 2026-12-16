# V001 r4 SPX interval semantics and normalization proposal

**PROPOSED / OWNER_DECISION_REQUIRED.** This document describes a source-only comparison for 2026-04-01 through 2026-11-24. It authorizes no mapping outside the evidenced cohort and implements no normalization.

## Evidence and findings

- The RADARS producer checkout at ff86295fa13c0049af3e475b6a4a9f4cf887d190 requests Yahoo Finance ^GSPC five-minute chart quotes in fetchSpxReplayData, serializes the vendor timestamp directly to ET minute labels, rounds OHLC to two decimals, and filters provider records through an inclusive 09:30–16:00 timestamp check. Its candle completion helper uses start plus five minutes. The separate fifteen-minute aggregation path explicitly identifies and skips a post-close 16:00 print. The replay export path has no corresponding boundary exclusion. Its volume field uses the matching SPY row or zero, so zero or positive archived volume cannot identify the SPX record type.
- Producer commit 8a24553983a8a80e55b0e6622c659df6f331f5ce introduced the shared export path. The CLI, API and UI serialize cached ReplayData without a bar transformation or per-record provenance. Existing files are skipped by default. The producer can serve cached payloads and upsert revisions. The fixed 16:00 wrapper time is an ET date wrapper, without any evidence of per-row completion or first receipt.
- The producer's local export directory overlaps 106 candidate files. 105 are byte-identical, including 48 of the 60 dual-endpoint files. The remaining overlapping file, September 14, differs including its SPX rows. No overwrite was attempted. An exact exported copy verifies the file family, not its creation time, vendor data vintage, or which source produced a particular endpoint. The separate TradingView OHLC exporter writes CSV. No manifest links that exporter to these JSON files. [TradingView intraday timestamp convention](https://www.tradingview.com/charting-library-docs/latest/connecting_data/time-and-sessions/)
- I independently queried Yahoo Finance chart for ^GSPC and five-minute regular session data for October 16 and October 17 through November 24, with a separate overlapping request for October 19–22. I used the returned per-session UTC bounds and offsets and compared the archived OHLC tuple at the same ET label to the provider's two-decimal OHLC. Appendix entries in the candidate config pin the three response byte hashes and exact query windows. The comparisons validate current provider intervals for the matching archive rows and cannot establish first-release values. Response records outside the requested candidate dates or regular session were disregarded.

| Observed group | Count and interpretation |
| --- | --- |
| Date/label/OHLC verified against complete provider regular grid | 19 present candidate sessions, 1,474 matching archived OHLC rows; no comparable OHLC mismatch |
| Complete archive under verified start mapping | 11 sessions, including October 16 and October 20 |
| Missing opening interval under verified start mapping | 8 sessions, all missing the 09:30 start, equivalent to the 09:35 bar-end slot |
| Boundary rows kept outside the proposed regular grid | October 16, 19 and 20 have an extra archived 16:00 label absent from the independently matched provider grid |
| Unresolved present files | 129, including 58 of the 60 dual-endpoint files |
| Unavailable source files | 17 scheduled sessions retained as missing |

October 16 and October 20 each have a source-verified 09:30 opening five-minute interval and all 78 regular starts through 15:55. Neither 09:30 is an extra opening observation. The 16:00 rows are outside the regular start grid, consistent with the producer's documented close-boundary print path. Exact endpoint payload type and vintage for these extra rows remain UNRESOLVED, so preserve rather than reinterpret them. October 19 is a caution against trusting apparent grid shape. Its 09:35–16:00 labels look like a complete end grid, but the 77 rows through 15:55 reconcile at their original start labels. The archive lacks the opening interval, and the 16:00 row cannot fill it. The later provider copy contains the missing bar, but it was used only as comparison evidence.

None of the 60 dual-endpoint files has flat OHLC at 16:00. The archived volume proxy can be zero or nonzero there. None of their 16:00 OHLC tuples equals its own 15:55 tuple. These checks prevent labeling all extra rows as flat points or duplicated closes. They do not establish the endpoint semantics for dates without raw provider evidence. No verified end-labeled cohort or independently typed extra opening point was found. There is evidence of mixed archive shapes, with no evidence of mixed actual interval semantics on the 19 verified dates.

## Proposed contract — spx-verified-start-r4-1

| Area | Contract |
| --- | --- |
| Eligibility | SOURCE_VERIFIED for the evidenced rows only. Bind series ^GSPC, source filename hash, session date, original row/label and verified provider interval evidence. No heuristic or per-day switching based on row count or price behavior. |
| Regular intervals | ET label L from 09:30 to 15:55 inclusive represents the five-minute interval from L through its next five-minute boundary. Normalize completion to L +5 minutes using America/New_York with the dated exchange offset. First completion 09:35, final completion 16:00. Preserve raw OHLC. |
| Boundary rows | Keep the three verified out-of-grid 16:00 records as excluded-from-regular-bars source records with a reason and position in the original file. Do not use them as pricing bars, missing-bar replacements or proxy settlement. Other endpoint records are UNRESOLVED until typed by source evidence. |
| Counts | Normal regular grid 78 slots. A scheduled 13:00 early close would have 42 slots if source intervals were verified. The proposed period has no early closes and V001 excludes early closes under its existing policy. |
| Duplicate and invalid inputs | Keep each raw record. Compare normalized interval identity, source identity and vintage. An evidenced exact repeat can be identified idempotently with a retained audit reference. Preserve revisions separately with evidence. Conflicting or invalid rows without usable evidence remain flagged, with no inferred first delivery or synthetic substitution. R4 first-decisive-event semantics remain unchanged. |
| Missing slots | Retain missing slot and session statuses. Do not backfill from this later Yahoo query, invent missing-declaration times or silently remove the date. Leave all 8 missing opening slots unresolved unless separately sourced and approved. |
| Availability | Use usable evidenced first arrivals first. Otherwise the candidate adds 30 seconds to the verified interval end, MODELED and OWNER_DECISION_REQUIRED. The provider snapshots are later observations of archived values. Record UNKNOWN_VINTAGE separately. |
| Provenance | Record original and comparison digests, vendor and endpoint, query and retrieval date, calendar version, row ordinal and original label, normalized interval, classification, available-time source, excluded-record reason and contract version. Keep original files read-only. |

## Evidence requested for remaining dates

Supply original Yahoo chart responses or another authoritative, dated archive of ^GSPC five-minute intervals with event/record IDs, explicit open/end timestamps, session boundaries and separate endpoint observations. Supply RADARS extraction run ID or producer revision, provider query and timestamp fields, and a file or row mapping from each capture to its exported JSON. Specifically identify how 09:30 and 16:00 were serialized, filtered, copied or manually combined for the 58 unresolved dual-endpoint dates. For first-release use, provide per-event arrivals, snapshot cache times and any revisions or quality flags. A dated, owner-provided export manifest with verifiable examples and exact cohort boundaries may substitute for missing original raw responses if it establishes interval and endpoint semantics. A general description of what the producer normally does cannot attest individual rows.

Applying this proposal later would require an explicitly authorized source-normalization layer or verified sidecar before the strict RADARS adapter. No data, schema, adapter or strategy was changed.
