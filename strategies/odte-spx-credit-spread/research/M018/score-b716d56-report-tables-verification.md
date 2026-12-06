# M018 report tables: independent verification record

- Run 2026-12-06T04:52:00Z, Python 3.12.10, win32 (platform.system() is not called: its WMI query hangs on this machine).
- Verified script `score-b716d56-report-tables.py` sha256 `05114e8062c49ae1a474805e4a6486f00d7f380d07ed7274176cde405084bfc9` (imported unchanged).
- This script `score-b716d56-report-tables-verification.py` sha256 `6f0b134543fefb6ec057fdf78df3a043444e2fdbefc28e3abb5911f63c6635c9`.
- Formal inputs (read only, unchanged after the run: True): `score-b716d56.json` `922886c9f8ddad069066215db1b1c0be199f5453a0ae5a205c4a6dae59f90186`, `coverage-b716d56.json` `17706267857822c40455e42947986d0500d05241d235801d3901405ae9f8af73`, `score-b716d56-report-tables.md` `2339e1e1e7403d0be0f06fc69e76ffa022f66e5342a273ed1a00d3eea3502f11`.
- **Result: 35 of 35 cases PASS, 0 FAIL.**

| case | input | expected | observed | status |
|---|---|---|---|---|
| control | formal score and coverage, unmodified | completes, identical bytes | completed; output sha256 `2339e1e1…`, identical | PASS |
| pin-score | modified score copy, recorded pin | stops at the SHA-256 check | STOPPED: the score file differs from the recorded scoring output: stops | PASS |
| pin-coverage | coverage copy with one extra byte | stops at the SHA-256 check | STOPPED: the coverage file differs from the approved coverage record: stops | PASS |
| create-only | output file exists | stops, file unchanged | STOPPED: C:\Users\Gary\AppData\Local\Temp\tmp_ikvqf0b\exists.md exists: create-only | PASS |
| m_identity_date | REMOVED trade 1 dated 2026-06-18 in 0.6-1.0 | stops: "REMOVED identities differ from the coverage record" | STOPPED: score cell 0.6-1.0: REMOVED identities differ from the coverage record: stops | PASS |
| m_identity_time | REMOVED trade 2 entry 14:15 in 1.0-0.6 | stops: "REMOVED identities differ from the coverage record" | STOPPED: score cell 1.0-0.6: REMOVED identities differ from the coverage record: stops | PASS |
| m_identity_side | REMOVED trade 1 side PUT in 1-1 | stops: "REMOVED identities differ from the coverage record" | STOPPED: score cell 1-1: REMOVED identities differ from the coverage record: stops | PASS |
| m_order | REMOVED trades swapped in 0.6-0.6 | stops: "REMOVED identities differ" | STOPPED: score cell 0.6-0.6: REMOVED identities differ from the coverage record: stops | PASS |
| m_extra | a third REMOVED record (copy of trade 2) in 1-1 | stops: "REMOVED identities differ" | STOPPED: score cell 1-1: REMOVED identities differ from the coverage record: stops | PASS |
| m_missing | REMOVED trade 2 dropped in 0.6-1.0 | stops: "REMOVED identities differ" | STOPPED: score cell 0.6-1.0: REMOVED identities differ from the coverage record: stops | PASS |
| m_not_object | REMOVED trade 1 replaced by a string in 1-1 | stops: "REMOVED record is missing or not an object" | STOPPED: score cell 1-1 REMOVED record is missing or not an object: stops | PASS |
| m_no_list | removedTrades deleted in 1.0-0.6 | stops: "removedTrades is missing or not a list" | STOPPED: score cell 1.0-0.6 removedTrades is missing or not a list: stops | PASS |
| m_no_netpnl | net P&L key deleted on trade 2 in 0.6-0.6 | stops: "lacks an identity field or net P&L" | STOPPED: score cell 0.6-0.6: a REMOVED record lacks an identity field or net P&L: stops | PASS |
| m_netpnl_null | net P&L null on trade 1 in 1-1 | stops: "is not a finite number" | STOPPED: score cell 1-1 development: a REMOVED net P&L is not a finite number: stops | PASS |
| m_count | combined REMOVED count 3 in 1-1 | stops: "REMOVED count differs" | STOPPED: score cell 1-1 combined: the REMOVED count differs from the identities: stops | PASS |
| m_period_count | reference REMOVED count 1 in 0.6-1.0 | stops: "REMOVED count differs" | STOPPED: score cell 0.6-1.0 reference: the REMOVED count differs from the identities: stops | PASS |
| m_group_count | REMOVED group size 1 (development) in 1.0-0.6 | stops: "REMOVED count differs" | STOPPED: score cell 1.0-0.6 development: the REMOVED count differs from the identities: stops | PASS |
| m_net | combined REMOVED net + 0.01 in 0.6-0.6 | stops: "REMOVED net differs" | STOPPED: score cell 0.6-0.6 combined: the REMOVED net differs from the sum of its trades: stops | PASS |
| m_trade_net | trade 2 net P&L + 1e-6 in 1-1 | stops: "REMOVED net differs" | STOPPED: score cell 1-1 development: the REMOVED net differs from the sum of its trades: stops | PASS |
| m_candidate_net | candidate net + 1 (combined) in 1-1 | stops: "v3 net - candidate net" | STOPPED: score cell 1-1 combined: v3 net - candidate net != REMOVED net: stops | PASS |
| m_no_period | reference period deleted in 0.6-1.0 | stops: "period reference is missing or not an object" | STOPPED: score cell 0.6-1.0 period reference is missing or not an object: stops | PASS |
| m_entry_fact | entryEmPts of trade 1 + 0.01 in 0.6-1.0 | stops: "entry fact entryEmPts differs" | STOPPED: 2026-06-17: entry fact entryEmPts differs between the pricing cells: stops | PASS |
| m_entry_distance | raw signed distance of trade 2 + 1 in 1.0-0.6 | stops: "entry fact rawSignedDistancePts differs" | STOPPED: 2026-08-04: entry fact rawSignedDistancePts differs between the pricing cells: stops | PASS |
| m_label | classification ADVANTAGE | stops: "is not one of" | STOPPED: classification 'ADVANTAGE' is not one of ('MIXED', 'NO ADVANTAGE'): stops | PASS |
| m_r7_pass | R7 carries pass = true | stops: "R7 carries a pass value" | STOPPED: R7 carries a pass value: stops | PASS |
| m_r7_role | r7Role formal | stops: "R7 is not descriptive" | STOPPED: R7 is not descriptive in the score record: stops | PASS |
| m_no_pass | R4 pass deleted | stops: "criterion R4 has no pass value" | STOPPED: criterion R4 has no pass value: stops | PASS |
| m_cov_named | score names another coverage SHA-256 | stops: "does not name the approved coverage record" | STOPPED: the score record does not name the approved coverage record: stops | PASS |
| m_code | score made by different code (one script hash changed) | stops: "made by different code" | STOPPED: the score and coverage records were made by different code: stops | PASS |
| m_commit | score made at another commit | stops: "different commits" | STOPPED: the score and coverage records were made at different commits: stops | PASS |
| m_inputs | score names another run hash | stops: "differ in inputs" | STOPPED: the score and coverage records differ in inputs: stops | PASS |
| m_days | score names other valid days | stops: "differ in validDays" | STOPPED: the score and coverage records differ in validDays: stops | PASS |
| d_unverified_credit | creditVerified false on trade 1 in 0.6-0.6: every credit value NOT AVAILABLE | completes, >= 6 NOT AVAILABLE in the row | COMPLETED; NOT AVAILABLE cells in the row: [6] | PASS |
| d_missing_mae | MAE missing on trade 2 in 1-1 | completes, >= 1 NOT AVAILABLE in the row | COMPLETED; NOT AVAILABLE cells in the row: [1] | PASS |
| d_unknown_touch | touched short strike unknown on trade 1 in 1.0-0.6 | completes, >= 1 NOT AVAILABLE in the row | COMPLETED; NOT AVAILABLE cells in the row: [1] | PASS |
