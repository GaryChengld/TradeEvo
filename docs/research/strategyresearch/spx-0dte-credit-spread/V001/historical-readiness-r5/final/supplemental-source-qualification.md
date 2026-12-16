# Supplemental historical source qualification — V001 r5

## OD-H03 · VIX capture-clock evidence

**CONVENTION_APPROVED / REMAINING_BLOCKER.** The modeled rule is ET minute start as observation proxy and end of that minute +30 seconds as availability. For 09:55 that is a 09:55:00 proxy, a 09:55–09:56 capture interval and 09:56:30 availability. The observation window and availability cutoff are separate. Use a dated America/New_York conversion. Actual provider observation, actual provider publication and arrival, and first-release vintage remain UNKNOWN. The clock is approved only for values with defensible capture-minute provenance.

Read-only investigation of the producer repository found these materially different writer paths.

| Evidence | What the label establishes |
| --- | --- |
| 0DTE-Copilot c9d0a8812c25bd47aa346a43a42d94eb295f8322, 2026-04-17, tools/tv_feed.py | The automated loop posts wall-clock ET formatted as HH:MM after the fetch. This is consistent with a minute-truncated acquisition or capture proxy for records evidenced to come from this path. |
| 76ed66a2a1d20e0aecaef69fa073d96c4ed18c33, 2026-04-20, tools/tv_feed.py | The automated loop derives the label from provider bar index times. It selects the maximum across fetched instruments and posts afterward. VIX can carry the bar label of a different instrument or a prior bar minute. |
| d3c3b480ac2d2012be7b0f92657c7ef4751d485e, 2026-09-14, tools/tv_feed.py | Input extraction changes from concurrent to sequential, while bar label derivation and multi-instrument maximum remain. Neither implementation exports receipt or polling times per archived row. |
| ff86295fa13c0049af3e475b6a4a9f4cf887d190, client/src/components/OtherIndexesPanel.tsx and server/src/routes/otherIndexes.ts | The client populates the editable label when the panel opens. The server accepts a supplied HH:MM and defaults to its own ET minute only if none is supplied. A manually saved value may carry an earlier label. The default is persistence-request timing, and only qualified writer evidence could bind it to capture. |
| ff86295fa13c0049af3e475b6a4a9f4cf887d190, server/src/db/otherIndexesRepository.ts and server/src/routes/replay.ts | Upsert by ET trade date and label can replace the VIX value. Replay exports stored label and fields without writer, receipt-time or revision history. Cached exports do not attest which writer populated a row. |

A local commit date identifies a source revision, without attesting deployment date or row-level writer. The existing source lineage does not delimit a defensible wall-clock cohort, even on dates before April 20. The producer also treats TradingView bar indices as ET in that writer path without preserving the vendor timestamp/offset in the exported row. The available exports therefore establish zero qualified capture rows. They do not establish that valid archive values are wrong or that every writer used the same timing.

The [per-date coverage diagnostic](vix-capture-coverage.json) covers all 238 dates. The fixed 148 present source files had 12,221 index rows, including 286 absent/null VIX values, 10 invalid values, 11,925 valid VIX values with unqualified clocks, and zero malformed normalized labels, duplicate labels or conflicting labels. One file contains no index history. Missing files and closed days remain distinct. Original labels and raw values were read without edits. The script uses the existing ruler and decision/adapter windows, without V001 evaluation.

| Coverage diagnostic only | Prior label +30 s | Proposed minute end +30 s |
| --- | ---: | ---: |
| Ruler windows covered, out of 148 | 144 | 144 |
| Files covering all 25 decision windows | 141 | 135 |
| Uncovered decision windows, out of 3,700 | 116 | 138 |
| Files covering all 77 adapter windows | 134 | 105 |
| Uncovered adapter windows, out of 11,396 | 422 | 482 |

The additional minute moves 22 decision and 60 adapter windows beyond their availability cutoffs. Neither diagnostic qualifies those windows for a run. The minimum resolution is trustworthy row/cohort provenance tying archived values to contemporaneous ET capture, or an independently qualified provider/input source under separately reviewed evidence. OD-H03 does not authorize use of the vendor bar label as an alternative clock.

## OD-H04 · Date-level rule evidence and settlement reconciliation

**CONVENTION_APPROVED / EVIDENCE_QUALIFIED.** Rules effective before and during the population support PM SPXW every normal business day in this scope. The 2023 SEC approvals made the PM program permanent, including weekly Monday–Friday and end-of-month expirations, and separately preserved PM third-Friday expirations alongside AM SPX. The 2026 filing describes the existing PM programs when proposing a distinct AM expansion. The pinned 2026 calendar Final v2 WF-242411 supplies expirations and holidays for the period. The PM series is normalized to SPXW:YYYY-MM-DD:PM with modeled availability 09:30 ET and normal expiration 16:00 ET. Actual listing time and actual strikes remain UNKNOWN. [SEC 34-98008](https://www.govinfo.gov/content/pkg/FR-2023-08-02/html/2023-16388.htm), [SEC 34-98454](https://www.sec.gov/files/rules/sro/cboe/2023/34-98454.pdf), [Cboe RG17-054 conversion](https://cdn.cboe.com/resources/regulation/circulars/regulatory/RG17-054.pdf), [2026 Cboe rules context](https://www.sec.gov/file/34-105320), [Cboe calendar WF-242411](https://cdn.cboe.com/resources/options/Cboe2026OPTIONSCalendar.pdf), [Cboe Options hours and holidays](https://www.cboe.com/about/hours/us-options)

The [modeled series mapping](modeled-pm-eligibility.json) is derived from the accepted calendar and product rules before reading the retrospective identity field. It distinguishes weekly, third-Friday PM and end-of-month PM, with quarter-end overlaps on June 30 and September 30 kept as single dated SPXW identities. June 18 is the holiday-shifted June standard PM session. April 2 and July 2 are Friday-holiday shifted weekly dates. May 26 and September 8 retain one SPXW key despite the Monday-holiday overlap. The manifests preserve all sessions. The reconciliation step compared independent root/date/PM and expected reference table against the accepted historical product mapping. All 165 matched, including 150 W, eight S and seven M, with zero unresolved identity or table conflicts. No settlement value, its presence, or market result contributes to generating the before-use identity. A failed retrospective reconciliation is a separate integrity exception and withholds an affected session.

The accepted official-value companion manifest has SHA-256 535a00e94a38e39a65c553315e820517bfa89898d738a443e74ce9d20d60765b and remains outside Git. Its values and response hashes remain distinct from rule-based eligibility and modeled 16:20 ET settlement availability. The settlement archive cannot establish executable prices or actual listing time. The bounded C3/C7/G7 evidence components are recommended for review. Actual runner readiness depends on qualification of C2 and formal acceptance. No underlying final-close proxy applies.

Reproduce the source-only diagnostics with python qualify-supplemental-sources.py <RADARS archive> <output directory>. The input population and each present file are SHA-256 verified. The generator never calls the strategy or pricer.

Per-row rule references resolve as follows. WEEKLY_PM, END_OF_MONTH and END_OF_MONTH_QUARTER_END reference SEC 34-98008 (2023-07-27), and the period calendar WF-242411 for 2026 session dates. THIRD_FRIDAY_PM references SEC 34-98454 (2023-09-20) and the established SPXW designation in RG17-054 (conversion 2017-05-01). The effective periods precede and cover the entire bounded 2026 sample. Calendar adjustments use the previously pinned 2026 Cboe holiday calendar. The 2026 regulatory record 34-105320 corroborates these previously effective PM regimes.
