# IR009-S01 decoder correction and schema preflight

**IR009-S01 remains BLOCKED. Estimator feasibility remains NOT ASSESSED.** The owner accepted the prior source-schema stop at `d12c73a0ea7c033db39319fdea24bbd7eae9449b` and authorized this correction, schema-only preflight and synthetic verification. IR008-A remains ACCEPTED / CLOSED. The [native stop report](report.md) and its audit are preserved.

## Decoder and eligibility

- `extract_raw()` accepts a missing `market_data.other_indexes_history` key as an empty VIX sequence for an authenticated, structurally valid source. The future trusted runner publishes `VIX_CHANNEL_ABSENT` in a separate source-channel audit tied to the exact source hash and status AVAILABLE. An explicit empty array is valid. Strings, objects, null containers and non-object rows raise a structural error.
- An absent channel yields ROW_MISSING slots under PRIMARY and DELAY5. An existing clocked row with no VIX value yields VALUE_MISSING. SPX feature values and L2-SUPPORT remain independent of the VIX channel. No imputation or date exclusion. The digest format, previously supported input outputs and estimator configuration remain unchanged.
- Current R0/R1/R2 require VIX and are FEATURE_UNAVAILABLE when the channel is absent. REF/REF-ALL may still match under their existing SPX and pool requirements. Historical SHARED retains its R2-ready requirement for every model. Historical OWN retains the model-specific requirement.

## Single-pass source schema preflight

148 of 148 exact filenames and hash/date identities authenticated. The audit records all authorized dates and reports field names, categories and counts only, with no market values. File `/home/gary/iracs-data/recovery/IR009-S01-001/decoder-schema-preflight.json`, SHA-256 `190897dc79eb5e65515b53ac074805b2071358702d19f8d8ae19579aa552af04`.

| Classification | Finding | Count and affected dates |
|---|---|---|
| EXPECTED_MISSINGNESS | Absent VIX history array | 1 file, 2026-05-05 |
| EXPECTED_MISSINGNESS | Clocked rows without a VIX value key | 286 rows across 116 dates. Exact dates and per-date counts are in the audit |
| MALFORMED_INPUT | VIX clock labels outside the defined clock structure | 6 rows across 2026-04-01 and 2026-04-02 |
| INTEGRITY_ERROR | Source identity discrepancy | 0 |
| REQUIRES_OWNER_DECISION | Additional schema case outside the existing rules | 0 |

No missing SPX container/array, empty approved array, unexpected type, invalid row container, explicit null VIX value or missing required structural row field was observed. The six invalid labels appear only in the committed prefix. The [frozen contract](../../contracts/support-foundation.md) already excludes unclockable labels from causal prefixes. The correction neither repairs these labels nor replays their dates. The proposed supplement explicitly binds preservation of that rule and the committed prefix. A different unresolved structural finding fails the new authorization gate.

## Verification and checkpoint

37 Python tests passed, including the decoder, phase and isolation regressions. Java 17 and Java 25 each passed 142 synthetic parity cases. The fixtures include supported-input digest equivalence, absent and empty history, missing row and missing value, invalid containers, PRIMARY and DELAY5, unchanged SPX and L2-SUPPORT, and reference eligibility and historical-pool selection. The historical pass only authenticated and inspected structure. No historical features, support, matches or phase records were generated.

The 308-file stopped Linux run inventory still hashes to `f1feca46e8d526d917bfa1c4d124c0dfad3580197da14c0da8b53a01a2afbd2c`. Its 280-file published journal inventory still hashes to `4b50fbbce9ddf9a9c650af2c380502e4c660ea07263d26731d3b91ffe2a31f8a`. The original Windows evidence and both prior authorization receipts were reverified. All 20 releases, 480 L1 and 480 released support records, and 43,200 decisions remain. The last RELEASE is 2026-05-04 with identity `090d43b34c1c7d3d4603c0013c7a15e6d50b5ee0686f2b948d7b87fcb3ee4184`. The next unprocessed date, 2026-05-05, has no SEAL. The scientific lineage is unchanged.

## Proposed owner supplement

The previous storage receipt remains an input identity and authorizes no changed decoder. The owner must supply a new independently pinned canonical UTF-8 JSON receipt with sorted keys, compact separators and one final LF. Store it as `/home/gary/iracs-data/authorization/IR009-S01-001-decoder-resume.json` with mode 0600. The following fields are the exact proposed schema and bindings. The owner must insert the exact accepted correction commit shown by the review package. This task issued no new authorization.

| Field | Proposed value |
|---|---|
| schema | IRACS-OWNER-DECODER-RESUME-AUTHORIZATION-0.1 |
| status | OWNER_AUTHORIZED, only after owner approval |
| task / run_id | IR009-S01 / IR009-S01-001 |
| scope | IR009-S01-VIX-CHANNEL-ABSENT-0.1 |
| corrected_implementation_commit | Exact owner-approved correction commit on strategy/iracs |
| original_authorization_sha256 | `5e6f81bc0ab3346e53bfedf5465f5fdb1fea1bb00062603a3a1e94e8be4bdf87` |
| storage_resume_authorization_sha256 | `78a7354c3b406ac6eea6cb909991fc56445df2652352c80a72f2c4a6b56dadc1` |
| verified_migration_id | `20c99d103f5e612c25a6134e0c15ba9d8ff3c28a04e9279af5221b720dd280c5` |
| migration_receipt_sha256 | `b172d126d90569fc04b61b443642fc77254138373f510356d7dd7ee6d0fd9067` |
| configuration_sha256 | `79b657c582e1ddcee398892908778229ce4651af92d87489acc0038c517a88d9` |
| effective_configuration_sha256 | `6aec66148abcd58f07b3e292a19348ae64252cfa5020c29b6215a979f277571f` |
| source_manifest_sha256 | `519b556a5a65d2d13bbbb901865d4a84902c479cd9e4e6355d65efb234535fe8` |
| journal_lineage | `4d80ae6234f93ce94dd342bf9893d34c3e03e4a0187e8c92b1a15929e93f1f28` |
| new_storage_root | /home/gary/iracs-data |
| released_dates | 20 (integer) |
| last_release_date / next_date | 2026-05-04 / 2026-05-05 |
| last_release | `090d43b34c1c7d3d4603c0013c7a15e6d50b5ee0686f2b948d7b87fcb3ee4184` |
| checkpoint_inventory_sha256 | `f1feca46e8d526d917bfa1c4d124c0dfad3580197da14c0da8b53a01a2afbd2c` |
| schema_preflight_sha256 | `190897dc79eb5e65515b53ac074805b2071358702d19f8d8ae19579aa552af04` |
| committed_clock_disposition | PRESERVE_COMMITTED_PREFIX_AND_FROZEN_INVALID_CLOCK_RULE |

From the approved clean WSL checkout, use the following **only after new owner approval**, with the owner's independent new receipt hash.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=strategies/iracs/src/python \
python3 strategies/iracs/tools/ir009_s01.py \
  --config strategies/iracs/config/ir009-s01-support.json \
  --authorization /home/gary/iracs-data/authorization/ir009-s01-authorization.json \
  --authorization-sha256 5e6f81bc0ab3346e53bfedf5465f5fdb1fea1bb00062603a3a1e94e8be4bdf87 \
  --storage-resume /home/gary/iracs-data/authorization/IR009-S01-001-resume.json \
  --storage-resume-sha256 78a7354c3b406ac6eea6cb909991fc56445df2652352c80a72f2c4a6b56dadc1 \
  --decoder-resume /home/gary/iracs-data/authorization/IR009-S01-001-decoder-resume.json \
  --decoder-resume-sha256 "${IRACS_OWNER_DECODER_RESUME_SHA256:?new owner receipt hash required}" \
  --run-id IR009-S01-001
```

The missing owner approval remains the blocker. No resume command was run. IR009 and Packages B/C remain unauthorized.
