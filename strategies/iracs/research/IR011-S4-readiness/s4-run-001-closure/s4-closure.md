# IR011-S4 closure record

Status: **S4 SCIENTIFICALLY CLOSED. Both basic execution checks COMPLETED and PASSED on 2026-12-13 (section 4, section 6). S4 ADMINISTRATIVELY CLOSED.**
Date: 2026-12-13. Branch `strategy/iracs`. Owner direction: Option B ("Scientific Closure and Exploratory Economic Research").

This record accepts and preserves the registered S4 findings. It changes no threshold, estimator, verdict rule or protocol text, and it re-runs nothing (no scoring, bootstrap, census or verifier).

## 1. Registered scientific findings (accepted and frozen)

Run `S4-RUN-001`, completion seal `0f7c2010062b54f6ea94ecc9b4f67c7f36697c447c1ce0b03faaaa23068b4cb3`, bound to implementation `f9c92e85450156d223bee4157b5e5745b3fe80b1`, authorized by approval commit `f34f33496e787f7684f89c1d5f494400c616a0b0`. Protocol IRACS-SEQDECISION-0.1 with amendment A001. Population: the registered 148-date calendar (2026-04-01 to 2026-11-24).

| ID | Comparison | Verdict | Reason |
|---|---|---|---|
| PCMP1 | V03 vs V11 | **INCONCLUSIVE** | `GUARD` |
| PCMP2 | V06 vs V03 | **INCONCLUSIVE** | `INSUFFICIENT_SUPPORT` |
| PCMP3 | V17 vs V03 | **INCONCLUSIVE** | `INSUFFICIENT_SUPPORT` |
| PCMP4 | V21 vs V03 | **INCONCLUSIVE** | `PRECISION` |
| PCMP5 | V03 vs V01 | **FAIL** | registered FAIL bound met |

- **Zero primary comparisons passed.**
- The block-10 sensitivity gives the same verdict for every comparison.
- Configuration robustness and DELAY5 are `NOT_ASSESSABLE`, as registered.
- Evidence label: **EXPLORATORY - NOT CONFIRMED.**
- Full numbers, intervals and the complete negative list: [scientific evaluation report](../s4-run-001-evaluation/scientific-evaluation-report.md), published at `4c00309`.

**Non-reversal rule.** Economic profitability, in any later study, does not reverse, soften or re-open any registered S4 verdict. An economic result is a separate, exploratory measurement on the same dates. It cannot turn an INCONCLUSIVE into a PASS or the PCMP5 FAIL into anything else, and it cannot be cited as confirming the S4 hypothesis.

## 2. Verification that was done

- An independent re-verification of the published release (seal, manifest, receipt, `result.json` digest, verification report, ledger, bindings): **22 of 22 checks PASS**. Evidence: `../s4-run-001-evaluation/independent-verification-output.txt` and `tools/verify_release.py`.
- `result.json` sha256 `84fe072879b68c05554d210168f912d80f40112189e3ccbda869716568c6b5ae`; receipt identity `a73e558b0c43c02a2acb549d397d186aaeab33bf575a5458e32cf4551c7c7612`.
- The protected files (`result.json`, `verifier-inputs.json`, `verifier-outcomes.json`) are not in the repository.

## 3. Scientific and verification limitations that stay attached to S4

1. **EXPLORATORY - NOT CONFIRMED.** All 148 dates have been seen. Nothing here extends beyond them.
2. **The verifier's own profile is `EXPLORATORY`** and its report lists three checks it does not perform: policy decisions are not recomputed from predictor states (Audit 001 probe A-POL is the retained evidence); P4 descriptor values and predictor state taxonomy classification are not recomputed; side-restricted V03/V06 decisions are not recomputed (identity, side constraint, outcomes and statistics only).
3. **The REF-ALL guard is `NOT_RECORDED`** in all 8 side-by-horizon cells. Its source is a six-clock IR010 C1 validation population that "does not establish 24-clock policy calibration". Any comparison with a REF-ALL predictor, including PCMP1, cannot reach a verdict.
4. **Supports and floors.** PCMP2 and PCMP3 failed registered support floors; PCMP4 failed precision. More of the same dates would not resolve these.
5. **Period splits are degenerate.** Every monthly comparison is INCONCLUSIVE (`DEGENERATE`). They carry no verdict by registration.
6. **Only the unsafe/safe risk outcome was scored.** "SAFE" means passing the registered 120-minute risk limits. It does not mean profitable, target hit or stop avoided (SD-OUT-4). S4 contains no credit, cost or P&L information (SD-SCO-4).
7. **The only favourable signal is exploratory.** V21 against V03 (PCMP4): 2 UNSAFE and 1 UNKNOWN against 6 UNSAFE, with 13 more SAFE entries; the registered PASS bound was not met (upper bound +0.0203 against a required -0.02). It is one of 26 variants.
8. **Launcher authentication of the published run did not run.** The first attempt ran as root and the launcher refused, as designed (an error in my script). The independent checks in section 2 substitute for it until the check in section 4 is run.
9. **Work-directory emptiness was not confirmed** from the owner's listing alone (section 4).

## 4. The two remaining basic execution checks (owner to run)

Both need root on the WSL host. The script is read-only. It does not re-run scoring, bootstrap, census or the verifier. It reads no value file and writes nothing under `/srv`. It holds the operations lock in shared, non-blocking mode.

Script: `owner-s4-closure-checks.sh` (this directory); staged at `~/s4-tools/owner-s4-closure-checks.sh` (sha256 `ed92becb15e88e3e007da5a2bd501d71fd6673b0266746d8e06f5f11d8cd547a`).

Corrections made on 2026-12-13 to the first version (sha `88a21e33…abc8`, never run):
1. The two informational input-root counts now use the registered production roots `/srv/iracs-s4/inputs/values` and `/srv/iracs-s4/inputs/run006`. The first version looked under `/srv/iracs-s4/values` and `/srv/iracs-s4/run006`, which are not the registered paths. These counts are informational only and do not affect the result.
2. The work-directory check can no longer report a directory as empty when it could not be listed. A missing directory, a symbolic link, a non-directory or a listing error prints `UNCHECKED` and fails the check; only a successful listing with zero entries passes. Tested on an empty, a populated, an unreadable, a missing, a symlinked and a non-directory target.

```
sudo bash ~/s4-tools/owner-s4-closure-checks.sh ~/s4-reports/s4-closure-checks-001.txt
```

| Check | Method | Result |
|---|---|---|
| Published-run authentication as the service account | `verify_published_run("PRODUCTION", production_roots(), "S4-RUN-001", expected_seal_sha256=0f7c2010…4cb3, reverify=False)`, run as `iracs-s4` through `runuser` with a sanitized environment | **PASS** (service-account verification exit 0; completion seal identity `0f7c2010...4cb3` matches) |
| Work directory is empty | `find /srv/iracs-s4/work -mindepth 1` returns nothing; names and counts only | **PASS** (0 entries; work-directory check exit 0) |

If either check fails, nothing is changed: the report is kept and brought to the owner. A failure does not alter any scientific verdict; it would be recorded as a verification limitation.

## 5. What closing S4 does and does not authorize

- It does **not** authorize IR012, IR013 or IR014. These stay NOT AUTHORIZED until the owner approves the [economic backtest plan](../../IR012-IR014-economic-path/economic-backtest-plan.md) and then each task explicitly.
- It does **not** open any date after 2026-11-24, any outcome value, or any new data grant.
- The proposed S5 prospective confirmation on fresh sessions remains the only route to a confirmatory statement.

## 6. Completion of the two execution checks (2026-12-13)

The owner ran `owner-s4-closure-checks.sh` as root on the WSL host (the agent has no sudo). The existing report was read and archived unchanged: [`s4-closure-checks-001.txt`](../s4-run-001-evaluation/evidence/owner-reports/s4-closure-checks-001.txt), sha256 `0072fd9568c369d0f8f4507cc3d8d0d9954810e1259a641afea281f0305f272e` (1,565 bytes; identical to the original at `/home/gary/s4-reports/s4-closure-checks-001.txt`). Report timestamp 2026-12-13T20:41:59Z, host `gary-laptop`, deployed checkout `f34f33496e787f7684f89c1d5f494400c616a0b0` with 0 status entries.

| Item | Result |
|---|---|
| Published-run authentication as the service account (`verify_published_run`, PRODUCTION, reverify off) | **PASS**; `verification_status` PASS; confinement LOCKED |
| Service-account verification exit | 0 |
| Completion seal identity | `0f7c2010062b54f6ea94ecc9b4f67c7f36697c447c1ce0b03faaaa23068b4cb3`, matches the expected seal |
| Work directory entries | 0 (expected 0); work-directory check exit 0 |
| Failed or diagnostic leftovers in `runs/` | 0 |
| Private staging leftovers in `/var/tmp` | 0 |
| Informational input-root counts | historical values 148 files; RUN-006 151 files (expected 148 and 151) |
| Report result line | `RESULT: both closure checks PASSED` |

Effect on the limitations in section 3: items 8 and 9 (launcher authentication not run; work-directory emptiness not confirmed) are **resolved**. All other limitations, every scientific verdict, every original result and every deferred task are unchanged. The checks were read-only; nothing was re-run, recalculated or audited, and no further sudo command was run.
