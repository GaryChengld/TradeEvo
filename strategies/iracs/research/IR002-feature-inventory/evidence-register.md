# IR002 evidence register

Audit date 2026-12-08. Code keys (DD, MV, DG, MF, VV, GR, PD, FA, MC, PM, DS, DF, RD, TA) are defined in the
[feature inventory](feature-inventory.md). IR001 evidence is cited as `IR001-Enn`.

Identities: `main` `d5fd5f13c40f63dcd807daa49604995343d3ff0d`; Track B
`ce3e6421f224f98d386af94dc0a7f31d849b851f` (all Python sources used here are committed). Run result
`C:\Workspaces\sharedData\ODTE-SPX\backtest-results\20261202-184054-98cce0f1.json`, SHA-256
`b46a2e17aa32b272ee6440ff00d0bf0fd972bd591c509a5c8c2b7cd73d9f3237`.

Status: VSF verified source fact, RHE reported historical evidence, DA design assumption, UNK unknown.

| ID | Finding | Source | Status | Limitations | Relevance |
|---|---|---|---|---|---|
| G01 | 35 features: 19 with a Java calculation (4 only a variant), 31 with a Python one (5 only a variant), 18 in both, 3 in neither (F11, F15, F35), no exact definition match | Feature inventory | VSF | "Same feature" is IR002's judgement of intent | Reuse cannot be by name |
| G02 | Track B's grid is keyed by bar completion; slots start at 09:35; a slot is usable at completion + 10 s | PD:147, 175-178; `config/phase-01.json` | VSF | — | Notation and anchors |
| G03 | Track B has two lookback forms: anchored (DF `exact`, FA `completed`, RD `completed_range`, DS `price_metrics`) and bars-only (PM `entry_features` range ratio) | DF:61, FA:145, RD:80, DS:31, PM:65-77 | VSF | Same value when both exist; availability differs | O1 |
| G04 | Python uses two basis-point denominators for displacement: current spot (DF) and anchor close (FA) | DF:267-268; FA:53, 166 | VSF | Small numeric difference | O8 |
| G05 | Java `momentum` covers two 10-minute windows (20 minutes), scaled by emDay; no three-segment feature exists in either system | DG:82-103 | VSF | — | F12 new |
| G06 | Java `ModularFacts` "impulse" is a 10-minute move; Java has no 15-minute SPX displacement or trailing 15/30/60-minute range | MF; DG; MV | VSF | Searched the strategy package only | F03, F09 |
| G07 | Acceleration is 10 vs 10 minutes in Java and 15 vs 15 in Track B | DG:82-103; DF:284-293 | VSF | — | O3 |
| G08 | Gamma regime comes from keywords in free text (Java) or from the signs of `net_gex_min/max` (Python) | GR:19; MC:81-82 | VSF | The two can disagree; not measured | F34 |
| G09 | VIX validation is the same algorithm in both; selection differs (carry up to 10 minutes against exact row) | VV:52; PD:62-81; MV:72-82; MC:33-39 | VSF | Both validate premarket rows as part of the chain | D4, O5 |
| G10 | Java requires finite o,h,l,c,vwap to keep a bar and checks price consistency only inside some facts; Python requires consistent OHLC and keeps a bar without vwap | DD:119-150; DG:50; PD:139-149 | VSF | — | O6 |
| G11 | Java fails a whole day on a duplicate or out-of-order time; Python drops duplicated labels and ignores order | DD:137, 160; PD:43-59 | VSF | — | Calendar |
| G12 | Java skips 2026-04-01 (`other_indexes_history` index 6, 09:10) and 2026-04-02 (index 3, 09:00) | Run result warnings | RHE | The message does not say whether the row is duplicated or out of order. Both are premarket rows | Resolves the 146/148 difference |
| G13 | Track A records disagree on the cause: A001 says out-of-order `other_indexes_history`; A023 says out-of-order candles | `analyses/A001`, `A023` | RHE | G12 supports A001. Neither file is edited | Record accuracy |
| G14 | Track B processed all 148 files; 145 were analyzable for option modeling because 04-07, 04-14 and 05-05 have no VIX | MR001, MR002 reports | RHE | Study-specific definition of analyzable | Feature and economics calendars |
| G15 | MR001 reported 17 market days without an archive file in the opened interval | MR001 report | RHE | The list was not checked | The 148 is files held, not every trading day |
| G16 | Track B's configured early closes are 2026-11-27 and 12-24, both outside the 148-day range | `config/phase-01.json` | RHE | A configuration, not an exchange calendar check | IR001 E19 |
| G17 | MR039 counted 3,327 of 3,552 decision marks as lookback-ready. This equals 3,552 − 148 − 77, the pattern of an anchored 30-minute requirement | MR039 report; DF:61 | RHE + IR002 arithmetic | Not a new count | Common population |
| G18 | In 10:00–12:00, accepted VIX was missing at 272 of 3,552 exact slots | MR008 (IR001-E16) | RHE | Joint overlap with G17 unknown | Population bounds |
| G19 | No test was run for IR002 | — | VSF | Test evidence is by file and case name | Verification |
| G20 | IR001 gave 10:00 as earliest T for `VIXChange30m`; under the Track B grid it is 10:05 | G02; IR001 report §D | VSF | IR001 text is left unchanged | Erratum |
| G21 | Canonical definitions, units, sign and validity rules | Proposed dictionary | DA | Not frozen | IR005 |
