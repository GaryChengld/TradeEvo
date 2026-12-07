# M021 — Final Closing Review

- **Status: CLOSED — DIAGNOSTIC STUDY** (user approval in principle, 2026-12-07; analysis [A035](../../analyses/A035-m021-dual-baseline-rapid-loss.md)).
  Closing commit is local only; **not pushed**.
- No candidate classification, no new version, no Development Baseline change. v3 Official; v25 Development, UNVALIDATED.

## 1. What closing added (after the Final Research Review)
- **Descriptive numerical check** `consistency-check-r2.json` (supersedes `consistency-check.json`: one boolean flag compared the
  wrong sign; every numeric value is identical). It uses the same verified frozen records; the formal diagnostic was not rerun,
  nothing was backtested, E022 was not rescored, no sealed data was opened. Script `scripts/m021-consistency-check.py`
  with `scripts/test_m021_consistency_check.py` (4 synthetic tests).
- **Persistent hash list** `integrity-manifest.json` (all formal outputs with full SHA-256). Its own SHA-256 is
  `6c7d3d0be52bcedef469ba1df1083a55a308bed3f0b66782a2d76fba735df5de`.
- A035; lessons learned A-G; M022 design revision 0; M024 hypothesis; framework registration record; DA supplement review record.
- The Final Research Review's report text (`final-research-report.md`) and every original output are **unchanged**. Its wording
  corrections are listed in A035 section 8.

## 2. Identity and provenance
- Executed code is bound by file SHA-256, **not** by a clean implementation commit or fresh clone (none was authorized): 
  `m021-rapid-loss.py` `6c63f58768efb2d470f483fd200f32fbccf2725d92a6ab80b9fd4adbb1a91ed1`,
  `test_m021_rapid_loss.py` `60932c5ff3aa0e6ee4826e7c25a6f40bff3781a467a411528d345693be7d58b4`.
  Closing re-check: the working-tree hashes, `runtime.json` and `provenance.json` all agree. The scripts were not edited after
  the execution.
- The consistency-check script and its test are new at closing; the execution identity of the formal diagnostic does not depend on them.
- Design revision 1 SHA-256 `84bc2f86b3c5e7c249d9cca897a144f65a9bb90b4d8923fd628b8b2c36cb24d3` unchanged.

## 3. Verification
- Synthetic tests: M021 28/28; consistency-check 4/4; full repository suite at execution time 1496 OK.
- Storage: all original M021 outputs re-hashed against `storage-manifest.json`: match. `storage-verification.json` SHA-256
  `28b029c3dcc2621341752a49d5257d9ee494bfda694867a4e2065eedd2f2bf4f`. The CRLF bytes of `synthetic-tests.log` are preserved
  (`.gitattributes` `-text` for `research/M021/**`).
- Fresh-clone verification (after the closing commit): reported separately, **in-repo** (clone, synthetic tests, provenance
  against the sharedData inputs, byte comparison of the committed small records) and **out-of-repo** (sharedData hash and storage
  verification); recorded in `sharedData/.../M021/fresh-clone-verification.json`, which is outside the commit.

## 4. Results (see A035 for the full tables)
Base: v3 111 trades / 34 stops / overshoot 843.04; v25 105 / 29 / 708.11. Total overshoot -16.0%, per stop -1.5%: the gain is mostly
fewer stop events. 25 common, 9 removed (5 no-trade, 4 replaced), 4 new stop days (same-side replacements, paired net -476.27,
own net -292.66, overshoot 18.50). (500,1000] ADD group: total risk concentration, unit risk unchanged. a0.6-b1.0: v25 overshoot +16.59.

## 5. Limitations and open items
BACKUP NOT AVAILABLE; v25 UNVALIDATED; cumulative overfitting; shared-data dependence; simulator prices; observational only;
small groups; file-hash binding. **Not done:** push; M022 implementation; M024; any rule, threshold or baseline change;
Paper Trading.
