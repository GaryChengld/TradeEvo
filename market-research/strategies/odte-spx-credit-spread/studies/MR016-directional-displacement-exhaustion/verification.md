# MR016 verification and reproduction

The preregistration commit is `9fd7b2b0bcddca9a43334c84148dbeb958f1e5d9`. The corrected feature freeze is `f0a66bf3bfe80540f1e16d12dc460ea0168a1c48`, superseding the initial feature serialization at `c839a05bee98011f0b2a59e3d095f463c399e5a1`. The market-only freeze is `8fc5e182f6862fd6d04e48864490b05eff2883f9`. The retrospective loader authenticates both committed receipts and byte-identical source and declared outputs before opening MR015 or MR006-S01 option artifacts. The input manifests use the same authenticated 148-date list. The full source lineage, specification and software fingerprints are in the receipts.

| Stage | Original verified run | Independent reproduction | Deterministic files |
| --- | --- | --- | ---: |
| Causal features | `20261205T215616Z-d21423f7a7` | `20261205T215642Z-7a79a1d2c7` | 4 |
| Observed SPX and causal episode clocks | `20261205T215815Z-0c44bc3e5c` | `20261205T220155Z-adbd5fa816` | 10 |
| Archived opportunity/payoff joins and atlas | `20261205T220844Z-54edc5e8cb` | `20261205T221043Z-013815da6e` | 190 |

All 204 deterministic artifacts matched byte for byte. Run timestamps and software lineage in manifests are retained separately from deterministic outputs. Runs are under `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR016-directional-displacement-exhaustion\runs\`. Open `atlas/index.html` inside the verified payoff run. The 179 atlas assets include the 148 dated SVGs, 30 observation or retrospective case pages and the index.

The 142-test Track B suite passed, including 12 MR016 synthetic checks. The read-only verifier rechecked stage guards and hashes for both runs per stage, 148 dates, 3,552 exact market marks, 7,104 directional path entries and 21,312 unique archived candidate IDs. It checked exact spot and key agreement, preserved MR015 adverse/favorable sign conversion, causal warm-up and swing/climax times, same-slot reference dates, missing P&L, exact wait peer clocks and the pre-15:00 observable deadline. It parsed every SVG and checked every atlas HTML link. The option stage also independently reconciled every selected window/candidate identity with parent manifests and every original candidate/zone with the archived, authenticated MR006-S01 replay. Market tests rely on inherited exact slot and outcome semantics.

Run `verify_reproduction.py` from the dedicated worktree with the existing Python dependencies. The local execution used `OPENBLAS_NUM_THREADS=1` and a process-only AMD64 platform result to avoid environment WMI delays. Python and production source were left unchanged. See the [reproduction commands](README.md).

## Technical corrections

The first feature stage flattened trailing volume trend dictionaries onto current raw and relative scalar fields. The correction nested trend fields, reproduced the stage in new runs and updated the feature freeze before the formal market freeze. Earlier feature outputs `20261205T215213Z-25c7089dd1` and `20261205T215235Z-86588fd18d` and its exploratory market execution `20261205T215649Z-78d6a00831` are retained but are outside the final analysis. The volume history and preregistered calculations were preserved.

After the committed market freeze, the initial archived payoff computation halted before writing a new run when NumPy quantiles received booleans for the strike-penetration measure. The correction encoded that binary endpoint as 0/1, kept unknown penetration null, and reran the complete option stage twice. Additional reporting tables used the preregistered price-context and continuous methods. The research definitions and original archive remained intact. See the [feature receipt](feature-freeze.json), [market receipt](market-freeze.json) and [retrospective receipt](option-receipt.json).
