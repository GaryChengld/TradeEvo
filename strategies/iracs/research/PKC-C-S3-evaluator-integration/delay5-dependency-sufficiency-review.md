# DELAY5 census dependency sufficiency review

**Disposition: IR010 contains the numerical inputs needed to calculate the frozen Package C metrics for DELAY5, but it does not contain the authenticated source-census evidence needed to establish scientific provenance and causal integrity. Package C remains blocked for DELAY5.** The missing census must not be replaced by a weaker evidence rule.

## Review scope and method

This was a read-only design and artifact-schema review. It read the frozen IR010 configuration and C-S3 adapter/evaluator, the IR009 phase and feature schemas, IR010 completion-inventory paths, ZIP directory metadata, and JSON field names from the sealed IR010 prediction-seal, report, and representative ledger artifacts. No historical outcome values were inspected or interpreted. No evaluator was run, and no source records were reconstructed.

The configured IR010 completion inventory has 4,167 files. The completed IR010 archive has 8,054 ZIP members, including 296 forecast artifact directories, 296 value artifact directories, both condition ledgers, one prediction seal, and one evaluation report. Its inventory contains no paths for original census `journal/`, `features/`, `support/`, or `availability/` artifacts. The separate PRIMARY archive contains its own sealed census tree. No original DELAY5 census archive was available for this review.

## Required evidence by class

### A. Inputs essential to ADR and NSLR computation

| Input | Frozen evaluator use | Equivalent in sealed IR010? | Assessment |
|---|---|---|---|
| Forecast rows and prediction state | ADR quantile inputs, support states, model/date/clock/side joins | Yes. `IRACS-PREDICTION-0.1` rows are content-addressed in the IR010 inventory. | Numerically sufficient, subject to the authenticated IR010 inventory and the downstream join checks. |
| Quantile witnesses | ADR P50/P80/P90 values and witness/path/rank validation | Yes. Forecast rows carry horizon and level witnesses; C-S3 validates rank, witness, selected path and monotonicity. | Numerically sufficient. |
| Selected path tuples | NSLR sample definition and ordered path provenance | Yes. Forecast rows contain selected date, minute and `inputDigest`; those bytes are authenticated as forecast artifacts. | The tuples are present, but the digest-to-original-feature authentication needed for provenance is absent; see class B. |
| Joint value paths | Exact NSLR values and path identity; ADR realized labels and partial outcome bounds | Yes. `IRACS-RISK-VALUES-0.1` artifacts contain joint identity, source identity, anchor, horizon state/completeness and value fields. | Numerically sufficient, subject to the sealed IR010 inventory. |
| Authorized dates and clock grid | Exact population and joins | Yes. The seal fixes 148 dates / 3,552 clocks, and the evaluator applies the authorized calendar. | Sufficient for computation. |

Thus, the absence of the DELAY5 census alone does not erase the already sealed forecast and value numbers. In principle those rows can be fed to the metric formulas, but this is not authority to do so or to treat their causal history as verified.

### B. Inputs essential to scientific provenance and causal integrity

| Required field/evidence | What the frozen design requires | Equivalent in sealed IR010? | Missing evidence / result |
|---|---|---|---|
| Source census identity | Exact census contract, calendar/configuration/specification lineage, census seal, release tip and journal lineage | Partially. The IR010 prediction-seal record names `PRIMARY` and `DELAY5` source census `{seal, tip, lineage}` identities. The frozen config also pins DELAY5 seal `459fee83fffe652b6ae01e8dfcaf2fa0ce6eaa85f8314b1bfe8b3000843214f6`, tip `22e040281bbf2c874d72d038f1cce927fed5e5564612b40ffca6ae9a0140672e`, scope `1e696a9c5469961e1322340ef29f6a9c3af65816351d19952d61403e9ff3facd`, and matching identity `0107838724b79e5992b54343f8cc3804e9e239c038aff355c8143fcfdebf9944`. | The identities are references, not the sealed records that authenticate them. Cannot validate DELAY5 source lineage or seal from IR010 alone. |
| Feature rows (`IRACS-FEATURES-0.4`) | Per date/clock `day`, `minute`, `contract`, `inputDigest`, eligibility/source flags, anchor and readiness/feature state, plus exact schema/content identity and lineage | No. These feature artifacts are absent from the IR010 completion inventory. Forecast rows repeat selected `inputDigest`s only for selected neighbors, not all 3,552 feature rows. | Cannot authenticate selected digest-to-feature joins, verify unselected candidate feature identities, or bind feature rows to the original census lineage. |
| Support rows (`IRACS-SUPPORT-0.1`) | Per date/clock realized support flags and horizon accounting, exact identity/schema/lineage; used by IR010 release validation against the value ledger | No. No source `support/` artifacts exist in the IR010 archive inventory. | IR010 value rows alone do not prove that path values passed the original support validation or that their release used the exact sealed support row. |
| Availability rows (`IRACS-AVAILABILITY-MARK-0.2`) | Per clock the availability decision grid, selected tuples, input digest and opening flag, bound to the source feature and configuration | No. No source `availability/` artifacts exist in the IR010 archive inventory. | Forecast output preserves chosen selections but not the complete decision matrix or its upstream feature/config binding. |
| Census `SEAL`, `DECIDE`, `OPEN`, `RELEASE` phase receipts | Four source phases per date, parent chain, artifact references and exact census journal lineage; release proves source support was opened after DECIDE and released under the sealed chain | No. IR010 has its own value-ledger `DECIDE`, `OPEN`, `RELEASE` receipts for each contract/date, but the source census phase receipts are not in its archive. | The IR010 receipts bind opaque source receipt IDs (`support_decide`, `support_open`, `support_release`). They cannot independently authenticate the missing census receipts or confirm the source journal chain. |
| Value ledger receipts and paths | IR010 prediction/value release and ordering chain | Yes. Both condition-specific IR010 value journals and their DECIDE/OPEN/RELEASE entries and values artifacts are present in the sealed inventory. | Authenticates IR010's own ledger chain. Does not substitute for its source census journal chain. |
| Prediction seal | IR010 seal, tips, counts and source-census identity binding | Yes. Identity `2a83704639c27fa2c564fccf634062028db587faef1ab0e0561525b35fcccf17` is in the archive and inventory. | Validates the IR010 output seal and its declared inputs; does not supply missing source records. |
| D02 evaluation report | Frozen IR010 report identity and calibration disposition used for the C-S3 official P90 guard | Yes. Report identity `559d1fe18e1324f586b71607ac1f161729f9b8fe1ff72ce6dc29ead75b400b79` is archived and inventory-pinned. | Suitable for the report guard as specified; not a replacement for DELAY5 source evidence. |

For provenance, the critical join is not just `prediction.selected[*].inputDigest == some string`. It is: forecast selection tuple → exact census feature artifact row and digest → availability DECIDE record that selected it → prior sealed/released census support and feature chain → IR010 value ledger row with the selected joint identity → IR010 value DECIDE/OPEN/RELEASE receipt chain → IR010 prediction seal. The source-side feature, availability, support and journal links cannot be verified from the surviving IR010 products alone.

### C. Inputs used only for descriptive reporting

| Input | Present evidence | Limitation |
|---|---|---|
| Opening-history flags / opening-history strata | IR010 evaluation input construction used an `opening` vector of `[day, minute, opening_complete]`; the published evaluation report retains aggregate comparison/population outputs and `availability` diagnostics. | The per-clock opening vector is not separately present as a source artifact in the IR010 archive. Aggregate report outputs cannot establish a per-row feature join or recreate all flags. C-S3 uses `opening_complete` for its own opening-history stratum, so that per-row field is not merely optional when producing that frozen descriptive output. |
| Other availability summaries | The D02 report contains per-condition aggregate `availability` diagnostics. | Summaries are useful for reporting/reconciliation but cannot replace complete source availability rows or the selected-path lineage check. |
| Raw evaluation envelope | `IRACS-IR010-EVAL-INPUT-0.1` was assembled in memory from forecasts, labels and opening flags before evaluation. | The envelope itself is not a separately sealed artifact in the completion inventory. The published report is a derived result, not a byte-identical envelope or source evidence. |

Opening-history reporting is descriptive relative to the ADR/NSLR estimands, but the frozen C-S3 design also requires the per-clock flag for its registered stratification. A descriptive report aggregate is not a valid substitute for the required row field and its source binding.

## Sufficiency verdict

**Not sufficient for the frozen integrated evaluator.**

1. **Computation-only:** the IR010 inventory appears to preserve enough forecast, selected-path, quantile, value, calendar and sealed IR010 report material to compute ADR/NSLR and their outcome-completeness calculations.
2. **Frozen production evaluation:** insufficient. It cannot pass the strict source artifact adapter, which requires one authenticated support/feature row per date/clock and joins every selected input digest to that row and each selected path to the released exact joint value path.
3. **Scientific provenance / causal integrity:** insufficient. The declared DELAY5 seal/tip and opaque source phase IDs do not authenticate the absent original census artifacts or prove their phase parent chain. The same missing per-row evidence also prevents the frozen opening-history stratification.

No frozen requirement should be weakened to accept forecast-embedded digests, D02 aggregates, or IR010's downstream receipt references in place of the source census artifacts.

## Exact missing dependencies and minimum recovery

The minimum acceptable recovery is byte-preserving access to the original completed `IR009-S02-001` sealed tree or an archive/backup of it, including:

1. Its original completion inventory and archive/recovery seal metadata, with each file hash verified against that inventory.
2. The complete 148-date, 24-clock source journal chain: `SEAL`, `DECIDE`, `OPEN`, `RELEASE` receipts with content-addressed manifests and records, and their original lineage/configuration/contract/calendar/source-manifest identities.
3. Per-date source `features/` (`IRACS-FEATURES-0.4`), `availability/` (`IRACS-AVAILABILITY-MARK-0.2`) and `support/` (`IRACS-SUPPORT-0.1`) artifacts, including the exact row fields described above and their original artifact manifests/lineage.
4. The pinned DELAY5 support review/release-lineage artifact identified by `ir010-execution.json` as `support_review`, plus any archive completion evidence needed to bind the frozen DELAY5 census seal and tip.

The archived IR010 forecast/value ledgers, D02 report, and prediction seal remain their existing separate sealed artifacts. Recovery must preserve both source census identity and IR010 identity; do not merge archives into a new synthetic lineage or rewrite source seals. The PRIMARY source must likewise be authenticated against its own original inventory/seal when assembling the final multi-source manifest.

## Deterministic reconstruction assessment

**The original DELAY5 census identities cannot be reproduced from the surviving IR010 archive alone without recovering the missing original bytes or rerunning/reconstructing census phases.** Content identities depend on canonical feature/support/availability records and their original lineage and phase receipts. IR010 stores only selected digests for some past feature rows, all value-path rows, downstream receipt IDs and derived summaries. Those are insufficient to recover the full feature/support grids, all availability decisions, original manifest bytes, or the original census phase identities. Hashes and receipt IDs are one-way commitments, not source payloads.

Deterministic byte-copy from an extant original archive or backup is recovery, not scientific reconstruction, and is the preferred resolution. If every original copy is irretrievably unavailable, any new census generation would be a new authorized scientific run with new identities; it cannot be represented as the original census or used under the current frozen IR010 pins without a separate owner-approved protocol/configuration decision. No such work is authorized by this review.

## Recommended resolution and owner decisions

1. Locate an original DELAY5 archive, backup, or authoritative storage copy; stage bytes without rewriting, then verify the archive SHA, full inventory, census seal, tip, support-review identity and release lineage against the frozen IR010 configuration.
2. Authenticate the PRIMARY source archive against its frozen identities and build a multi-source manifest that retains separate source inventory and lineage bindings. Keep the IR010 archive/inventory/seal bindings independent.
3. Recheck the frozen IR010 prediction-seal identity, D02 report identity and current C-S4 constants against the accepted source records before regenerating the final manifest/receipt. The accepted archive identities observed in the IR010 completion inventory are prediction seal `2a83704639c27fa2c564fccf634062028db587faef1ab0e0561525b35fcccf17` and report `559d1fe18e1324f586b71607ac1f161729f9b8fe1ff72ce6dc29ead75b400b79`.

**Owner decision needed only if no original DELAY5 copy can be recovered:** whether to leave C-S4 blocked indefinitely under current frozen identities, or initiate a separately reviewed protocol/configuration change for a new census. The existing Package C requirements must not be relaxed to accept downstream-only evidence.

## Evidence boundaries

This review did not read historical outcome values, score outcomes, execute matching, construct a reconstruction, reprice, tune parameters, backtest, or execute C-S4. No source census was modified or staged.
