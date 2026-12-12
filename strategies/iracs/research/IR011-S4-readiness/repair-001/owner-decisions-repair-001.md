# IR011-S4 Repair 001: owner dispositions (recorded 2026-12-12)

Source: the owner's Repair 001 instruction for Audit 001 (baseline `cd342571f50527e18c58a078369c87aa5232956b`). This record transcribes those dispositions. It is not an authorization of scoring.

| # | Owner disposition | How Repair 001 applies it |
|---|---|---|
| 1 | Accept the Audit 001 findings A01-A08 and the repair recommendations. | Every finding is repaired in one package. See the delta handoff `README.md`. |
| 2 | Accept the qualifying sealed D02 guard projection: R0 and REF 8/8 ADEQUATE, REF-ALL NOT_RECORDED. Preserve the six-clock limitation and the registered failure ordering. | `s4_launcher.authenticate_guard_projection` pins the projection file (`654e9fb7…`) and the D02 manifest identity (`559d1fe1…`). It requires exactly 3 models x 8 cells with exactly these statuses and carries the provenance and six-clock limitation into every run result. PCMP1 and SCMP5 keep GUARD among their failed checks. The first reason follows the registered order. |
| 3 | Prepare fifth-horizon access for registered diagnostics only. UNTIL_1545 must never influence gates, labels or verdicts. | The receipt field scope names UNTIL_1545 `state` as diagnostic only. `s4_outcome_adapter.split_day` separates it from the four gate horizons, and the evaluator reads it only in `_until_1545_diagnostic`. Tests show that changing it changes no gate input. |
| 4 | Prepare the registered full-grid hindsight diagnostic scope. | The receipt field scope requests the full 24 x 2 grid on every registered date for entered decisions, forced-side runs and the NON-EXECUTABLE hindsight diagnostic (SD-HIND-1/2). |
| 5 | Neither disposition grants historical outcome access now. Scientific scoring authorization remains WITHHELD. | `SCORING_EXECUTION_ENABLED = False`. No owner scoring authorization record exists at the launcher's fixed path, so its binding is `ABSENT`. Draft receipt v6 is refused. The production dry launch reads 0 value files. |

Not decided here, and still required before any scoring: owner acceptance of the delta audit, an owner scoring authorization record, and a separate owner-authorized change that enables execution (see the handoff, "Activation").
