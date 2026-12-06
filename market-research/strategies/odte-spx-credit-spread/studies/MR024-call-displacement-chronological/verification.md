# MR024 verification and reproduction

## Committed boundaries

Initial preregistration `ebed4c11a81939b3e5bc1b6f0ed730eb043f27aa`. Pre-execution normalization clarification `2c6a635c69f51939c4b98b220fe0c86e464689fa`. The latter pins the effective specification and configuration. Outcome-blind admission freeze `061cab0cac16024c26341dd1818d08a5a6e667ee`.

External runs root `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR024-call-displacement-chronological/runs/`.

| Run | Primary | Independent reproduction |
|---|---|---|
| Outcome-blind | `20261206T212009Z-7e6a6010ff` | `20261206T212009Z-2b2de9742a` |
| Completed | `20261206T212631Z-9ef52e2315` | `20261206T212631Z-f74b74a7de` |

Both admission runs matched all six deterministic artifact hashes. Both completed runs matched all 158 deterministic hashes, including 149 atlas HTML pages. Unique physical manifests have per-run hashes. The atlas index links all 148 dates. The profitable and losing reference-only case categories used the same deterministic precedence. The losing reference-only category had no supported example.

The branch and remote initially matched the user-authorized MR023 commit. Read-only predecessor authentication in Stage A bound MR016 causal feature and MR017 entry receipts, the MR019-S01 selection, MR020 causal features, MR021 admission receipt, MR022 and MR023 market receipts and exact authorized daily profiles. Stage B additionally bound MR020 future paths and archived stop marks and MR019-S01 revaluation and opportunity hashes. Parent report reconciliation retains MR016 and MR020 effect units and model configurations. The current study neither overwrites prior files nor changes their conclusions.

## Reproduce

From the authorized Track B checkout, with NumPy installed and the authorized external archive mounted, run each stage in a new process. The analysis module checks the committed freeze before opening future outcomes and consumes the pinned schedules. New admission replays create comparison artifacts in new run directories.

```powershell
$env:PYTHONPATH = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -m call_displacement_admission
python -m call_displacement_outcomes
python -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests
```

The verified sandbox commands used a process-local `platform.machine=lambda:'AMD64'` compatibility workaround before calling `runpy.run_module` and before the suite. There were **242 passing Track B tests**. Run `python verify.py` in this study directory to check the two pairs of receipts, complete artifact inventories, exact scenario admission identities and adverse-book scope. An optional argument supplies the external runs root.

## Artifact schemas

All output pairs bind exact run identity in their committed receipts. Per-market keys are `day,entry` in the authenticated ET available-at convention. Causal decisions add `book`, position identity and side. Scenario rows add `scenario`. JSON null means unsupported or unresolved unless the status explicitly identifies a known zero no-admission or Conservative entry ineligibility.

| Stage and artifact | Contents |
|---|---|
| Admission `source-and-admissions.json` | Universe, both-side construction/selection, exact MR016 and MR020 displacement parity, support, clock, episodes and book counts |
| Admission `causal.jsonl.gz` | Decision-known SPX, exact displacement, history availability, opening support and archived entry-known context |
| Admission `schedule.jsonl.gz` | 444 book-days and exact immutable admissions or missing/no-admission status |
| Admission `decisions.jsonl.gz` | 10,656 causal decisions, mark eligibility, feasibility, cap status and exact episode affiliation |
| Admission `episodes.jsonl.gz`, `templates.jsonl.gz` | Episode origin, chronology and knownness, plus 148 prior-date-only donor populations and exact medoids |
| Completed `books.jsonl.gz` | 888 scenario book-days, exact outcome archive, causal position geometry, unresolved bounds and fixed future price support |
| Completed `results.json`, `strata.json` | Absolute and paired outcomes, disjoint families, all gates, opportunity denominators, geometry, timing, stress and chronological strata |
| Completed `paired-days.jsonl.gz` | Exact applicable date, reference, scenario, timing, financial decomposition, both identities, payoff nulls and bounds |
| Completed `missed-window-audit.jsonl.gz` | One row per book per archived favorable window, deterministic missed precedence and prior-lifecycle flags |
| Completed `later-opportunities.jsonl.gz` | Earliest immutable later favorable identities and causal, price-risk and payoff movement |
| Completed `stop-marks.jsonl.gz` and `scenario-transitions.jsonl.gz` | Exact option exit markers, archived holding paths, stop-buffer and post-stop data and same-geometry scenario differences |
| Completed `cases.json`, `atlas/*.html` | Eighteen deterministic case categories and date-separated causal decision, observed risk, model and hindsight panels |

## Technical corrections

The initial specification prose named the initial close as denominator while instructing exact inherited parity. Direct source inspection established current-close normalization. The specification was clarified in a separate commit before any MR024 results. There were no competing threshold or lookback results and Git history was preserved.

Two initial admission invocations stopped when the support summary attempted to sum nullable opening objects. The technical correction counts their boolean knownness and emits the entry-known new-high flag rather than its diagnostic wrapper. Neither attempt published an artifact. The completed admission reruns reconciled 71 complete openings and the same frozen preregistered definitions.

The first completed smoke run validated the joins. The two delivery runs additionally publish extracted archived holding MAE/MFE, fees, price-adjustment attribution, post-stop and strike-clearance diagnostics, donor concentration, jointly resolved means and stress frequency diagnostics. Admission identities, primary effects, registered gates and the V03 verdict stayed the same. The initial smoke run remains in its own directory.
