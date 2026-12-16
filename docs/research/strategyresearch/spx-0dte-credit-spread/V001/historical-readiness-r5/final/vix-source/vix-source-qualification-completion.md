# V001 r5 VIX Source Qualification Completion Report

**V001_R5_VIX_SOURCE_QUALIFICATION_BLOCKED.** C2 remains OPEN and is the only substantive historical readiness blocker. OD-H03 is Owner-approved. Its capture-clock evidence condition remains unmet. This report does not reopen B2, B3, Governance, or any other accepted part of the historical contract.

## Authority and baseline

TradeEVO branch strategy/strategyresearch-spx-v001 started at 4fd10ac9bc9a0e74d8b531b98fe84457da54d408. StrategyResearch design 86e93134bd6f8049b7bee9fe99409039dc88ebb0, TradeEVO strategy d02c1c409e7c75b14af2df212c215211178447ba, prior source qualification 3ab62f7080d83de44a50dc3352f423d62517a651 and prior runner 7b3d03a09b1196c6e119536a528758c61b7489a4 were verified. The earlier [readiness report](../final-historical-readiness-completion.md), [source evidence](../supplemental-source-qualification.md), [contract amendment](../historical-contract-amendment.md), and their accepted review dispositions remain intact.

## Owner testimony and producer evidence

**OWNER_CONFIRMED_SOURCE_PROCESS.** The Owner reports that TradingView VIX values were acquired automatically and persisted in real time. An early field-mapping defect occasionally put an ADD value into VIX. The Owner reports that the defect was infrequent and that abnormally large values may reflect it. Using the prior five-minute VIX value is the Owner's proposed treatment. The acquisition and persistence testimony identifies the reported operating process. It supplies no row-level capture timestamp, exact writer revision, feed delay or original-vintage attestation. Infrequency is the Owner's characterization, and the observed suspected count below is not a prevalence estimate for every possible misassignment.

| Clock | Engineering finding |
| --- | --- |
| A. TradingView bar timestamp | TradingView's published intraday convention uses bar starts. The inspected feeder requests one-minute bars, even when polling every five minutes, and selects the last row. A code comment calls it completed, but selection by position does not verify completion. The underlying library build, provider response timestamps and timezone interpretation are not preserved in the archive. Chart documentation supplies context for the bar index, without attesting the archived RADARS label. [TradingView time and sessions](https://www.tradingview.com/charting-library-docs/latest/connecting_data/time-and-sessions/) |
| B. Acquisition | The inspected automated feeder defaults to five-minute market polling, aligns to a boundary plus ten seconds, can use an overridden interval, and retries/skips on failures. The later writer has a 15-minute premarket branch. The archive's regular-session labels contain 10,750 five-minute gaps among 11,004 adjacent labels, including rows with missing VIX. This supports an approximate cadence, without proving retrieval in each slot or tying an individual VIX response to the scheduled minute. |
| C. Archived label | In 0DTE-Copilot c9d0a8812c25bd47aa346a43a42d94eb295f8322, the automated writer posts ET wall HH:MM after acquisition. That is a plausible OD-H03 cohort if deployed writer, elapsed timing and rows can be linked. Beginning with source 76ed66a2a1d20e0aecaef69fa073d96c4ed18c33, the supplied label is the maximum bar time across successfully fetched VIX/ADD/TICK. It can be VIX's own bar label or another indicator's later label. Revision d3c3b480ac2d2012be7b0f92657c7ef4751d485e changes concurrent requests to sequential and adds value validation, while retaining the common label. The Owner reports automated collection. The presence of server-default and editable client labels elsewhere in the producer is not evidence that a particular archive row used either path. |
| D. Persistence | The server uses its dated ET wall clock for tradeDate and stores the supplied HH:MM in the same-date upsert key. The inspected OtherIndexSnapshot schema has no creation/update or receipt timestamp. A repeated same-key upsert can replace VIX, and after the fix partial writes can retain previously stored fields. Replay/cache exports preserve the key and stored values, without write times, source symbol responses, writer identity or revision history. Prompt persistence does not establish when the labeled bar was observed or which upsert supplied the exported value. |
| E. Modeled availability | OD-H03 applies only to evidenced minute-truncated capture labels. The observation proxy is capture-minute start in dated America/New_York time, and modeled availability is capture-minute end plus 30 elapsed seconds. For a verified 09:55 capture minute this gives a 09:55:00 proxy and 09:56:30 availability. Actual provider observation, actual provider publication/arrival and archive vintage remain UNKNOWN. There is no defensible availability assignment for the current archive. |

The producer comments describe a possible provider delay of roughly five to seven minutes. They do not measure or bound that delay for the evaluation period. A common bar label plus one-minute duration and a fixed delay could make a later acquired or revised value visible too soon. A five-minute polling schedule does not make the provider bar five minutes long. Neither the committed revision dates nor the cadence establish historical deployment dates. Named local producer/export evidence and schema inspection supplied no deployment roster or matching contemporaneous capture/receipt log for the archived rows. No alternative clock is ready for approval on this evidence.

## ADD-to-VIX defect and source-only classifications

The d3c3b48 fix records a concrete failure mechanism. Parallel VIX, ADD and TICK requests used one TvDatafeed instance with a shared socket and reused request context, so a response could be read by the wrong request. Sequential requests and a producer/API sanity envelope of VIX 1–150 and ADD −5,000–5,000 were introduced. The previous writer lacked that envelope. The source commit substantiates the defect mechanism, without proving deployment dates or which archived response was shifted.

The [audit script](qualify-vix-source.py) applies a predeclared diagnostic rule. CONFIRMED_ADD_SHIFT requires independent symbol-specific response or comparable contemporaneous row evidence of a misassignment. SUSPECTED_ADD_SHIFT requires a finite number outside the documented producer VIX envelope, inside the producer ADD envelope, and integral or exactly matching a finite same-row ADD. This is a combined producer-envelope and source-signature screen, not a strategy limit and not proof of symbol identity. OTHER_INVALID_VALUE covers malformed, nonfinite or producer-envelope-invalid values with no ADD signature. VALID_VIX means the row passes this value screen, with clock qualification tracked separately. MISSING_VIX means absent or null. Exact in-range VIX/ADD equality is flagged separately as ambiguous and retained in value-pass diagnostics. The screen cannot detect all plausible-range shifts.

| Classification | Records | Disposition |
| --- | ---: | --- |
| CONFIRMED_ADD_SHIFT | 0 | No symbol-specific record trace was available. |
| SUSPECTED_ADD_SHIFT | 24 | All are ADD-range integers outside the documented VIX envelope. All 24 differ from their same-row ADD and TICK. None equals an archived ADD exactly five label minutes before or after. Attribution remains suspected. |
| OTHER_INVALID_VALUE | 0 | All 10 formerly invalid numeric values are in the suspected group. They remain invalid independently of defect attribution. |
| VALID_VIX | 11,911 | Previously value-valid 11,925 minus 14 positive suspected rows. Includes two ambiguous in-range VIX/ADD exact matches. No row is timing-qualified. |
| MISSING_VIX | 286 | Absent or null in the original archive. |

The 24 suspected rows span 18 dates. Dates with two cases are 2026-06-08, 06-15, 06-18, 06-25, 07-07 and 07-23. Dates with one are 2026-04-08, 04-09, 04-24, 05-29, 06-01, 06-02, 06-23, 06-29, 07-02, 08-13, 08-17 and 08-26. The two in-range ambiguities occurred on 2026-06-17 and 06-22. Timing, range and equality alone neither prove that a later record is safe nor identify an affected producer deployment date. The existing r5 adapter rejects nonpositive/nonfinite points and can reject source-unusable input. It does not independently reject a positive out-of-envelope point. The 14 positive suspects therefore merit an explicit source-quality disposition once a usable clock cohort is established.

The controlled row evidence records original values and labels, ordinals, source fingerprints, corroboration and proposed dispositions, separately from strategy inputs and outside Git. No raw archive record was changed.

## Preceding observation and r5 fidelity

V001 r5 §2.3 and P7 select the latest eligible valid observation in the inclusive window [T−10 min, τ_T] with availability by τ_T, then apply latest-arrival and conflict rules. Section 2.4 uses the earliest valid ruler observation in [09:35,09:55] available by the 10:01 cutoff. The implementation follows these rules in SessionInputs.vixAt, V001Session and the historical adapter. Treating a corrupt point as source-unusable lets the existing selector use an eligible earlier observation at its original age and availability, when the applicable window and cutoff permit. This applies to prior observations generally and gives no special preference to exactly five minutes earlier.

Of the 24 suspects, 18 have a same-date value-screen-passing row at exactly five label minutes earlier. In the diagnostic clock, 18 such pairs occur at adapter nominal times and ten at decision nominal times. In both diagnostics the earlier row is five label minutes old at T, six minutes old at τ_T, and its modeled availability is before τ_T; prior-row clock qualification is still zero. These are conditional input checks, not actual selections or ruler outcomes. An earlier point outside the applicable window, not yet available, unqualified or from another session does not substitute. If the Owner intended a newly timestamped copy or a mandatory prior-five-minute replacement, it would change r5 input/selection semantics. That treatment was not adopted. No additional data-quality or strategy decision is needed for ordinary causal selection after a source-validity disposition.

## Coverage comparison

The pinned population is 2026-04-01 through 2026-11-24 inclusive, 238 calendar dates, 165 scheduled normal sessions, 73 closed dates, 148 present source files and 17 absent scheduled files. One of the present files has no index history. The other 147 are capture-clock unqualified. All original file hashes checked. The earlier +30-second and +90-second diagnostic runs reproduced exactly before test-masking the 24 suspects. No diagnostic interprets its delay as actual historical availability.

| Metric | Prior label +30 s | Mask suspects, label +30 s | Prior candidate minute-end +30 s | Mask suspects, candidate minute-end +30 s | Qualified source |
| --- | ---: | ---: | ---: | ---: | ---: |
| Value-pass VIX rows | 11,925 | 11,911 | 11,925 | 11,911 | 0 |
| Covered ruler windows / 148 present | 144 | 144 | 144 | 144 | 0 |
| Unavailable decision windows / 3,700 present | 116 | 116 | 138 | 139 | 3,700 |
| Unavailable adapter windows / 11,396 present | 422 | 425 | 482 | 489 | 11,396 |
| Present files covering all decision windows | 141 | 141 | 135 | 134 | 0 |
| Present files covering all adapter windows | 134 | 134 | 105 | 101 | 0 |

Under candidate minute-end timing after masking, decision gaps are 116 with no valid screened label in the window and 23 with availability after cutoff. Adapter gaps split 425 and 64 respectively. Four ruler windows remain without even a candidate point under either timing. Qualified missing-window reasons are unqualified capture clock or absent index history on present sources. The fixed population additionally includes 17 absent scheduled files, contributing 17 ruler, 425 decision and 1,309 adapter windows unavailable before any source-window check. No sessions were removed, reclassified as no-trade, or evaluated.

## Readiness recommendation and minimum outstanding evidence

| Item | Disposition |
| --- | --- |
| OWNER_CONFIRMED_SOURCE_PROCESS | Reported automatic TradingView retrieval and contemporaneous save. |
| TIMESTAMP_SEMANTICS_QUALIFIED | NOT_SATISFIED. No row or defensible cohort links the stored label to the VIX capture minute. |
| DATA_QUALITY_RULE_QUALIFIED | Producer-supported diagnostic screen. No individual ADD-shift attribution confirmed, no blanket run-time filter introduced, and no substituted values. |
| MODELED_AVAILABILITY_APPROVED | OD-H03 approved for qualified capture minutes only. |
| ENGINEERING_VERIFIED | Prior selector and sidecar behavior inspected. Source-only reprojection and six synthetic audit classification assertions passed. No production code changed and no Maven tests were rerun. Previous 95 focused and 705 full passes, zero failures/errors/skips, and 30 complete normative examples remain the accepted prior evidence. |
| ACCEPTED_RESEARCH_LIMITATION | UNKNOWN first-release vintage and unavailable provider observation, publication and arrival times. Complete data on every date is not required. |
| REMAINING_BLOCKER | Keep C2 OPEN. Obtain a contemporaneous producer log, export manifest, or equivalent evidence linking dated archive rows/cohorts and their VIX values to verified ET capture minutes, with enough information to distinguish bar labels and later same-key writes. A dated writer/deployment record plus representative logging and explicit, defensible cohort boundaries can suffice. Qualify only that cohort and rerun source coverage. If no such evidence exists, qualify another source separately. |

This is an evidence request, rather than a request to approve a speculative delay. For verified capture rows continue to use the existing OD-H03 rule and preserve unknown vintage. If the recoverable evidence instead establishes a bar-to-collection mapping, bring a single separately scoped clock proposal with the verified interval, dated timezone, conservative receipt bound, formula and concrete example. No new clock formula is applied here.

The [candidate overlay](vix-qualification-candidate-overlay.json) records the evidence status without replacing the prior candidate or embedding an authorization. B2 stays ACCEPTED. B3 stays ENGINEERING_REVIEW_ACCEPTED. No additional major engineering development was undertaken.

## Reproduction and review boundary

Run the source-only audit with Python 3.12 from TradeEVO, using the pinned archive and a controlled output directory outside Git. The script writes an aggregate/date summary and a restricted row evidence file, without calling the evaluator, pricing model or simulator.

~~~text
python docs/research/strategyresearch/spx-0dte-credit-spread/V001/historical-readiness-r5/final/vix-source/qualify-vix-source.py <RADARS archive> <controlled output>
~~~

The repeated audit reproduced the prior diagnostics and matched its own derived outputs and census. The controlled aggregate summary SHA-256 is 80a9c41fc1904703f08b907dc81dcdc99d0d218eca5957a2fc0cfb5ab6649384. The restricted row evidence SHA-256 is 3dda492930f0e4ba35ad1bf0651b4bd4de4c4ecd633135800f1847db6a77c02e.

V001 remains DRAFT / NOT_VALIDATED / NOT_FROZEN. BACKTEST_READY, PAPER_TRADING_READY and LIVE_TRADING_READY remain NOT_READY, with formal readiness acceptance PENDING. Strategy freeze, historical replay, first backtest, optimization and transfer to Claude remain NOT_AUTHORIZED. No historical initialization outcomes, signals, MODEL valuations, simulated executions, fills, trades or P&L were generated. No publication, push or merge occurred.
