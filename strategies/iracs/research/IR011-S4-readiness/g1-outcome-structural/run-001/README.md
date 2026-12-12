# G1 RUN-001 (receipt revision 1): first structural access to the outcome artifacts

Executed in WSL2 (Landlock ABI 3, seccomp, ext4 staging) at HEAD `062737072edcea2e108e56fd8a721248f3a69841` (registration committed and pushed first),
implementation commit `588b7012b3110dbdff73106ef5c09997f67cff8b`. Git gate passed. 148 value records files staged (7,614,421 bytes), each verified against its
sealed size and SHA-256.

**Evidence status.** The raw `outcome-structural-result.json` was written to WSL `/tmp` and was lost when WSL restarted before it was copied into the repository
(the staged real-file copies were lost with it). The facts below are transcribed from the whitelisted report as it was printed in the session. RUN-002
(receipt revision 2) re-observes everything below, and its raw result is preserved under `../r2/run-002/`.

Observed structural facts (RUN-001):
- 148 of 148 dates inspected, 7,104 rows (24 clocks x 2 sides x 148 dates). Row schema name `IRACS-RISK-VALUES-0.1`; row fields: anchor, anchor_status,
  contract, day, horizons, joint, minute, schema, side, source. The contract equals `IRACS-DATA-0.2` on every row.
- Horizon key set on every row: `H15, H30, H60, H120, UNTIL_1545`. Cell fields: bp, end, expected, mae, missing, observedMae, state, timeToMae, valid.
  There is no `status` field.
- Cell `state` vocabulary: COMPLETE, PARTIAL. Type classes: observedMae decimal text (never null), mae and bp decimal text or null, timeToMae integer or
  null; no binary float anywhere.
- Presence pattern held on every cell: mae and bp present iff COMPLETE; observedMae present iff COMPLETE or PARTIAL.
- Join coverage: 782 of 782 distinct entered (date, clock, side) keys of the sealed RUN-006 decisions have a value-ledger row.
- No forbidden module (evaluator, engine, scoring runner) was loaded and no outcome value was emitted.

**One finding, an inspector bug and not a data defect.** `key_grid_equals_24_clocks_x_2_sides` was false on all 148 dates because the inspector expected side
order PCS,CCS while the producer (`risk_values.SIDES`) emits CCS,PCS. The corrected inspector checks the producer order and, separately, the order-insensitive key set.

**Consequence for SD-SCO-2 (code reading plus the observed names).** `classify_outcome` reads `row.get("status", "MISSING")`, but the real cells carry `state`.
Unadapted, a fully COMPLETE path would classify UNKNOWN. `s4_outcome_adapter` maps `state` to `status` and passes only the four gate horizons; it was tested on
invented rows only. Receipt revision 2 re-registers the same scope for the corrected inspector.
