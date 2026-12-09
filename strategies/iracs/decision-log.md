# IRACS decision log

Append-only. "Owner" is the project owner. No acceptance of IR001 has been recorded.

| ID | Date | Decision | Made by | Reason |
|---|---|---|---|---|
| IRD001 | 2026-12-08 | Establish IRACS as an independent strategy; authorize IR001 only | Owner | Assignment |
| IRD002 | 2026-12-08 | Documentation lives in `strategies/iracs/` with the suggested layout; `analyses/` and `experiments/` are not created yet; `specifications/` holds a short README so the folder exists | Claude, approved with the plan | Repository convention `strategies/<strategy-id>/` |
| IRD003 | 2026-12-08 | For IR001, one exploratory raw file dated on or before 2026-11-24 may be opened for structure only | Owner | Needed to check field meanings |
| IRD004 | 2026-12-08 | The file opened was `2026-11-02.json` | Claude | Recent exposed day |
| IRD005 | 2026-12-08 | Read the uncommitted Track B records (MR040–MR043, handoff, D126) without writing, and record their hashes | Claude, approved with the plan | They are the latest official decisions and exist nowhere else |
| IRD006 | 2026-12-08 | Readiness statuses assume the historical replay convention (candle `t ≤ T−5`, point `time ≤ T`) | Claude; **not yet accepted by the owner** (D1) | No receipt times exist; the convention is the one already in use |
| IRD007 | 2026-12-08 | No IRACS files are staged, committed or pushed | Owner (assignment) | Overrides the earlier session instruction to commit and push on change |
| IRD008 | 2026-12-08 | IR001 ACCEPTED and CLOSED; data readiness remains CONDITIONAL | Owner | IR001 review |
| IRD009 | 2026-12-08 | D1 conditionally accepted: VIX/ADD/TICK available at their time label as an assumed historical contract; a 5-minute delay is a future sensitivity. This supersedes the "not yet accepted" note in IRD006 | Owner | IR001 review |
| IRD010 | 2026-12-08 | D2 accepted as initial canonical candidate: Track B exact completed-bar lookback; no shortening or substitution; missing gives UNKNOWN; document Java/Python differences first. Model readiness and trading eligibility are separate | Owner | IR001 review |
| IRD011 | 2026-12-08 | D3 accepted: keep incomplete-opening dates, report both groups, separate observed from complete session location | Owner | IR001 review |
| IRD012 | 2026-12-08 | D4 deferred to risk model design: preserve missing and invalid VIX, no automatic carry-forward; any bounded last-value policy is specified before validation | Owner | IR001 review |
| IRD013 | 2026-12-08 | D5 accepted: entry window [10:00, 12:00) ET, 24 clocks | Owner | IR001 review |
| IRD014 | 2026-12-08 | D6: 146-day recommendation rejected; the 148-session calendar stays; investigate the difference; keep authorized, feature, label, model and economics calendars separate | Owner | IR001 review |
| IRD015 | 2026-12-08 | D7 accepted: no premarket or previous-session data as lookback substitutes | Owner | IR001 review |
| IRD016 | 2026-12-08 | D8 accepted: gamma excluded from initial R0/R1/R2; kept in the inventory | Owner | IR001 review |
| IRD017 | 2026-12-08 | Preservation risk recorded: Track B MR040–MR043, the handoff and D126 are uncommitted in `C:\Users\Gary\AppData\Local\Temp\TradeEvo-track-b-init-431a1b8`. The owner will arrange preservation in a separate Track B session; IRACS tasks do not touch those files | Owner | IR001 finding L1 |
| IRD018 | 2026-12-08 | IR002 authorized (read-only inventory, IRACS documentation writes only); no new AI memory records without authorization; repository documents are the official record | Owner | Assignment |
| IRD019 | 2026-12-08 | IR002 submitted as READY_FOR_REVIEW. Its canonical definitions are proposals; no owner decision on O1–O8 is recorded | Claude | Task completion |
| IRD020 | 2026-12-08 | The IR001 report is left unchanged; one erratum (earliest time of 30-minute row changes) is recorded in IR002 evidence G20 | Claude | Assignment: do not rewrite IR001 |
| IRD021 | 2026-12-08 | IR002 ACCEPTED and CLOSED. The feature dictionary stays PROPOSED — NOT FROZEN; acceptance does not establish usefulness or authorize implementation. All findings, limitations and open questions are preserved | Owner | IR002 review |
| IRD022 | 2026-12-08 | O1 MODIFIED: a range needs only the completed bars in its interval (15m: 3, 30m: 6, 60m: 12), all complete, no extra starting bar. Displacement keeps exact elapsed-time anchors. Track B definitions are preserved for reproducibility and the difference is documented | Owner | IR002 review |
| IRD023 | 2026-12-08 | O2 accepted with clarification: window unchanged; no entry while a required feature is unavailable; no artificial common warm-up; report common supported population, model-specific coverage and the full scheduled population separately | Owner | IR002 review |
| IRD024 | 2026-12-08 | O3: 15-minute acceleration kept as an optional diagnostic, not a required model input. Dependent features are not independent information. IR005 settles the R2 representation and its distance-weighting effects | Owner | IR002 review |
| IRD025 | 2026-12-08 | O4 accepted in principle: time since observed high and low (latest touch), 15-minute high and low extension; completed observations only; no pivot confirmation | Owner | IR002 review |
| IRD026 | 2026-12-08 | O5 conditionally accepted for data quality only: premarket VIX rows are not inputs, substitutes, replacements or eligibility filters; a malformed premarket row does not invalidate the session | Owner | IR002 review |
| IRD027 | 2026-12-08 | O6 accepted with stricter requirements: identical duplicates may be deduplicated with a record; conflicting duplicates are UNKNOWN; disorder is reported and reordered only under a documented safe timestamp contract; no repair, interpolation, forward fill or zero; keep the date. Proposed contract, not an authorization to write a reader | Owner | IR002 review |
| IRD028 | 2026-12-08 | O7 in the IR002 review: DEFERRED to IR008 (superseded by IRD031 the same day) | Owner | IR002 review |
| IRD029 | 2026-12-08 | Calendar: the explanation of 146 vs 148 is accepted; the 148 held sessions stay; they are not complete market-calendar coverage (17 sessions have no file); six populations are kept separate | Owner | IR002 review |
| IRD030 | 2026-12-08 | Model candidates (PROPOSED — NOT FROZEN): R2 no longer requires acceleration; the 22 deferred features stay deferred; no VWAP, ADD, TICK, volume or gamma without a separate design decision | Owner | IR002 review |
| IRD031 | 2026-12-08 | O7 ACCEPTED, owner defined: research in Python; production strategy in Java inside the existing TradeEVO Spring application; one canonical specification for both; deterministic parity tests with shared golden fixtures; prefer versioned model artifacts consumed by Java with no running Python service; the existing pricer is retained. No code or experiment is authorized by this | Owner | O7 decision |
| IRD032 | 2026-12-08 | Claude's reading of IRD026: premarket rows also do not seed the intraday VIX plausibility check, because a regular-session value could then be rejected because of premarket data. **To be confirmed by the owner** | Claude | O5 |
| IRD033 | 2026-12-08 | O8 (relative price unit) and D4 (missing VIX) were not dispositioned and stay open for IR005 | Claude (record) | IR002 review |
| IRD034 | 2026-12-08 | IR003 authorized: read-only pricing and construction audit; IRACS documentation writes only | Owner | IR003 authorization |
| IRD035 | 2026-12-08 | IR003 submitted as READY_FOR_REVIEW. Its contracts are proposals; no owner decision on P1–P10 is recorded | Claude | Task completion |
| IRD036 | 2026-12-08 | Commit and push IRACS work before each review, now and going forward, because the reviewer works from the cloud. Supersedes IRD007 and the no-commit, no-push lines of the IR001-IR003 task restrictions for this purpose; merging and new branches are not covered | Owner | Review access |
