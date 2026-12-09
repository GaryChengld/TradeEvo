# IR009-S01 evidence register

Run `IR009-S01-001`. Reviewed/execution commit `661ec64a1f6824edb919eedbe5e44dbeaa895343` on `strategy/iracs`. Bulk evidence root `C:/Workspaces/sharedData/IRACS/runs/IR009-S01-001` (WSL mounted at `/mnt/c/Workspaces/sharedData/IRACS/runs/IR009-S01-001`). No prior research report was changed.

| Evidence | SHA-256 |
|---|---|
| IR009-S01 frozen specification, LF | `bd93a3692023669189da96ae11182c11d318e3bece645947d7fdce1503df1bd3` |
| Reviewed readiness specification, LF | `1e4dbbafa656c6379f81a72aa049ec8de9e7f08295ca61dc54a5ff68597ec8d6` |
| Frozen run configuration, LF | `79b657c582e1ddcee398892908778229ce4651af92d87489acc0038c517a88d9` |
| Effective matching configuration | `6aec66148abcd58f07b3e292a19348ae64252cfa5020c29b6215a979f277571f` |
| Published source manifest, LF | `519b556a5a65d2d13bbbb901865d4a84902c479cd9e4e6355d65efb234535fe8` |
| Owner authorization receipt | `5e6f81bc0ab3346e53bfedf5465f5fdb1fea1bb00062603a3a1e94e8be4bdf87` |
| Source identity ledger | `8c4ea21faf19ba6919e749243ae8dbd0c3bf5b476d0625a6ae7325470c2f7474` |

## Preflight

The `audit/source-identities.jsonl` identity ledger records all 148 exact authorized files, expected and observed SHA-256, internal dates and approved session schedules. All 148 verified. Zero missing, hash-mismatched, path, date or schedule discrepancies. The trusted identity process opened the exact filenames via the authorized directory handle and checked the handle against the regular directory entry. The identity pass inspected the internal timestamp only, with no directory-wide source discovery.

`audit/source-preflight.json`, `audit/isolation-preflight.txt` and `audit/owner-authorization.json` retain the receipt, runtime and test evidence. Runtime was Ubuntu 22.04.3 LTS, WSL2 kernel 6.6.87.2-microsoft-standard-WSL2, Python 3.10.12, UID/GID 1000, Landlock ABI 3, libseccomp.so.2, and tzdata 2026e with America/New_York. Both reviewed synthetic isolation probes passed. The source root had read/traverse access, the external root had write/traverse access and the roots were separate. The private Linux work directory check passed with mode 0700. Available capacity at preflight was 164,672,372,736 bytes on the external artifact volume and 1,022,870,409,216 on the private Linux volume.

## Failure and prefix artifacts

- Initial `audit/runner.stderr` (SHA-256 `380beee0707f08ef488fbe19b3239355be7e652b7ddc9a21c7f5ba5df688d6f1`) and initial GNU time audit retain the 2026-04-17 storage denial. `audit/resume-preflight.json` records the verified stage, exact DECIDE and safe atomic probe.
- `audit/resume-runner.stderr` (SHA-256 `237bf27a635f19a06935286e7edfe1adebb639631f780b859f18730eec5b7597`), `audit/resume-finish.json` and `audit/resume-process-resource-usage.txt` preserve the 2026-04-28 OPEN denial and process exit. The blocked run has no published census summary.
- Journal lineage `4d80ae6234f93ce94dd342bf9893d34c3e03e4a0187e8c92b1a15929e93f1f28`. Post-stop verification covered 234 immutable files, canonical inventory SHA-256 `ed944d46e0c589821100bd200485434ebade2355c40dfff28a7f89eaea98a945`.
- Latest committed DECIDE receipt `e6ca59454a430e9c523e19cb8374852c2eeeec1d1ca541ddc363feeee4d0e424`, availability artifact `d835317dba715ed4f27a5a21957291354698ecd1a6eccbf1bed3ecae0a6eb177` and published un-released support artifact `9f29da39bc0f5890c90e76ce3b762eb06543bbeef06d43501c536d469618d3f2` are all for 2026-04-28.
- The two quarantines and their content hashes are in `audit/partial-audit.json` (SHA-256 `28191fbcacb3490e32e992d4e7c51344acd8a5e4f653dc4703d5979ef890dd01`). Prefix diagnostics are `audit/partial-pool-models.json` (SHA-256 `12ab8bf16052ad42caddfe7fd0b8badf9ef83f4b8ea7a33ae6b0422296481553`) and `audit/partial-families.json` (SHA-256 `6e540d29ce8fb43c49c4691a89997c9cdcd6a7c9767ac23d95e2165b13cfd881`).
