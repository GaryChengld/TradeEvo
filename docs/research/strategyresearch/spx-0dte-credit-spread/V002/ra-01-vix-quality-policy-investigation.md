# RA-01: existing VIX quality policy investigation (V002 r5)

Status: investigation complete. Publication copy: raw market values and producer storage details are withheld. Read-only work. No behavior, data, evidence or MODEL assumption was
changed, and no arm was replayed. Research input: StrategyResearch `1f25f86734ae8839d150be9de6f95f83b5a5c498`.
Code references are at `7ed5530` (execution source `c409e8a`).

## 1. Answer in brief

- `flaggedVixRows: 26` is a **ledger of exact rows**, not a live rule. None of the five RA-01 rows is in it.
- **No rule approved for V001 or V002 identifies any of the five.**
- TradeEVO already has one quality rule that does: `odtespx/VixValidation`, approved for a different strategy. On the
  148 sessions it rejects exactly the 24 excluded ledger rows plus the five RA-01 rows, and nothing else.
- All five values originate upstream of TradeEVO. TradeEVO did not create them.
- The Owner's fallback can use the existing selector unchanged, but **at two affected checks no previous value exists
  inside the 10-minute window** (06-16 10:50 and 06-29 11:05).

## 2. Existing quality policy (EH-1, EH-2)

### 2.1 What the 26 rows are

`V002HistoricalPopulation.java:111,116` counts every ledger row on the present sessions. The ledger is
`proposed-exploratory-vix-quality-sidecar.json` (SHA-256 `2a1ef58d5bcbd3175a156486e88257596eb00bc948f47d6cf61c05f568bdc351`),
loaded and pinned by `spxv001/ExploratoryVixQuality.java:13-47`.

| Class | Rows | Disposition | Effect in code |
|---|---:|---|---|
| `SUSPECTED_ADD_SHIFT` | 24 | `SOURCE_UNUSABLE` | `usable=false` (`V001HistoricalInputs.java:263-264`); never selected |
| `AMBIGUOUS_IN_RANGE_VIX_EQUALS_ADD` | 2 | `RETAIN_FLAGGED` | Used normally |

### 2.2 Criterion and approval

| Item | Finding |
|---|---|
| Source of the flag | `V001/historical-readiness-r5/final/vix-source/qualify-vix-source.py:20-34` (a one-off audit, not runtime code) |
| Criterion | Finite value **outside 1 to 150** (the producer's later sanity envelope), inside −5000 to 5000, and integral or equal to the same-row ADD. Ambiguous: in range and equal to ADD |
| Approval | OD-H05, `OWNER_APPROVED`, **exact 26 rows**, scope `EXPLORATORY_HISTORICAL_MODEL_EVALUATION` |
| Approval limit | `accepted-od-h05-amendment.md` line 15: "Do not confirm shifts, add a threshold, expand exclusions dynamically or alter the original archive" |
| V002 use | Inherited: `V002HistoricalPopulation.java:84`; recorded in `V002/first-exploratory-historical-execution-r5.md` line 20. The V002 strategy and annex text do not name it |
| Flagged rows excluded? | The 24 yes, the 2 no |
| Five RA-01 rows flagged? | **None.** All lie inside 1 to 150. 2026-06-29 has a flagged row at 10:15, a different row |

**Implemented versus approved.** Implemented: finite and positive (`SessionInputs.java:88-90`) plus the ledger.
Approved and normative: V001 §2.3 selects the latest *valid* observation without defining validity; OD-H05 adds the
exact rows; a new V002 VIX rule needs separate approval on the research side. The implementation matches these. **No
fidelity defect was found.**

The V001 evaluation contract and amendment text are in the pinned evidence bundle (`controlled-evidence\`). The
contract speaks of "qualified" observations and "real recorded ... quality if supplied"; this archive supplies none.

### 2.3 Other existing rules

| Rule | Criterion | Approved for | Catches the five |
|---|---|---|---|
| V001 and V002 selector | finite, > 0 | V001, V002 | 0 |
| OD-H05 ledger | exact rows | exploratory V001, inherited by V002 | 0 |
| Producer envelope (audit and producer) | 1 to 150 | audit diagnostic only | 0 |
| `odtespx/VixValidation.java:41-86` (E001) | 5 to 100; 50 % step from the last accepted value; a new level is accepted when the next point confirms it; first point of the day by range only | `odte-spx-credit-spread` version 2, Owner approved 2026-11-29 | **5** |

## 3. Trace of the five cases (EH-3, EH-4)

| Session, label | Upstream of TradeEVO | Existing E001 check | Support for a VIX/ADD mix-up |
|---|---|---|---|
| 04-06 13:45 | yes | rejected (range) | no signature |
| 05-04 10:30 | yes | rejected (range) | no signature |
| 06-10 09:40 | yes | rejected (range) | consistent with the same row |
| 06-16 10:40 | yes | rejected (step) | partial |
| 06-29 11:00 | yes | rejected (step) | no signature |

**First layer:** upstream. Archive hashes match the population for all 148 sessions, and comparison with the producer's
side shows that archiving, merge, parsing and selection did not introduce the values. Whether the producer's acquisition
or the data vendor first produced each value cannot be determined.

**VIX/ADD mixing.** The producer fix `d3c3b48` (2026-09-14) documents concurrent requests reading each other's replies.
All five rows predate it. Mixing is the leading explanation, **not proven** for any row. The fixed producer's 1 to 150
envelope would still accept all five values.

**June 10 and the ruler.** The ruler used the 09:35 row, not the suspect 09:40 row.

**June 16.** One source row (10:40). The 10:45 row has no VIX, so decisions at 10:45 and 10:50 both reused it.

## 4. Population survey (EH-5)

148 sessions, one without any VIX history (05-05). 12,221 rows: 11,935 numeric, 286 missing. 11,911 are usable under
the existing V002 rule. No P&L, trade or experiment result was read.

Ratio to the previous usable value in the same session:

| Outside factor | Up | Down | Of which within 10 minutes | Where the row is itself an RA-01 value |
|---|---:|---:|---:|---:|
| 1.1 | 8 | 7 | 12 | 5 |
| 1.25, 1.5, 2, 3, 4 | 5 | 5 | 10 | 5 |

Above a factor of 1.25, all ten moves are the step into one of the five rows and the step back out. The separation is therefore the same
for any factor from 1.25 to 4. This is a property of this sample, not a recommended threshold.

| Other property (usable rows) | Count |
|---|---:|
| Whole numbers | 128 (so "whole number" does not identify errors) |
| Repeats of the previous value | 1,349 |
| First readings of a session | 147 |
| Gaps over 10 minutes | 720 |

`VixValidation` over all rows: 11,906 accepted, 27 out of range, 2 jumps, 0 new levels. The 29 rejected are the 24
`SOURCE_UNUSABLE` rows and the five RA-01 rows; the two retained ambiguous rows are accepted. A Python port was checked
against the Java class: identical on all 11,562 rows Java reads; the other 373 are at or after 16:00, which Java skips.
No ledger row or rejected row is dated after 2026-09-14.

`VixValidation`'s limits were chosen for E001 on this same archive and period after its anomalies were seen, so this
result is not independent confirmation of them.

## 5. Consumers (EH-6, EH-7)

### 5.1 Selection semantics

All V001 and V002 consumers read one joined row list and one selector (`SessionInputs.vixAt`,
`SessionInputs.java:113-145`). **Windows and cutoffs differ, so they do not share one effective value.**

| Consumer | Selection | Reference |
|---|---|---|
| Session ruler | *Earliest* valid label in [09:35, 09:55], cutoff 10:01 | `V002Session.java:993-1001`, `V001Session.java:532-536` |
| Current VIX (entry gate, ranges, side state) | Latest in [T − 10 min, T + 1 min] | `V002Session.java:1007-1008` |
| 30-minute reference | Same window at T − 30, then T − 35, then T − 25 | `PressureEvidence.java:168-184` |
| Entry reference VIX_0 | Current VIX at the entry decision, stored | `TradingDecisions.java:318` |
| Late hold (15:45) | Current VIX; max(VIX_0, current) | `TradingDecisions.java:357-364` |
| MODEL credits and marks | Latest in [nominal − 10 min, nominal + 1 min] | `V001HistoricalInputs.java:289-310` |
| Simulated fills | Pair value of the latest snapshot no older than 300 s | `HistoricalAtomicSimulator.java:177-183` |

At one nominal time the decision and the mark select the same row. A fill can use a snapshot up to 300 s old. The
pricer has no VIX selection of its own. `HistoricalModelValuation.generate` (`:52`, used by `HistoricalRun.java:184`)
applies the same window. A replication of the selector matched the recorded current VIX on all 42,032 original decisions.

### 5.2 Where each row was used in the original V002 run

| Row | Current VIX | Reference | Marks | Fills (E-0/H) | Ruler |
|---|---|---|---|---|---|
| 04-06 | 13:50, all four variants; BULL_PUT warning true | 14:20 | 13:50 | none | no |
| 05-04 | 10:35, all four; E-0/H in position | 11:05 | 10:35 | none | no |
| 06-10 | none | 10:15, 10:20 | 09:45, 09:50 (no consumer) | none | no |
| 06-16 | 10:45, 10:50, all four | 11:15, 11:20 | 10:45, 10:50 | one closing fill | no |
| 06-29 | 11:05, all four; BULL_PUT warning true | 11:35 | 11:05 | one closing fill | no |

No row reached a late hold. An abnormal *reference* value makes the later VIX change strongly negative, so it can also
suppress a warning.

### 5.3 What the fallback would select

The existing selector, with only the five rows marked unusable. This is a selection check, not a replay.

| Check | Would use |
|---|---|
| 04-06 13:50 | the 13:40 row |
| 05-04 10:35 | the 10:25 row |
| 06-10 09:45 | the 09:35 row |
| 06-10 09:50 | **none** |
| 06-16 10:45 | the 10:35 row |
| 06-16 10:50 | **none** |
| 06-29 11:05 | **none** |

"None" follows V001: no entry at that check, and no MODEL mark. The nearby rows are blank or not yet available under the
90-second convention. E-0/H held a position on 06-29 at 11:05.

## 6. Other exposure (EH-8)

| Consumer | Exposure |
|---|---|
| V001 (`v001-r5-exploratory-001`) | Same rows, selector, ledger and pricer. Its records show the values in MODEL marks at all the times in 5.2, and in entry traces at 05-04 10:35, 06-16 10:45 and 10:50, 06-29 11:05. Outcomes were not assessed. Accepted results are unchanged |
| `odte-spx-credit-spread` version 2 | Rejects all five (`VixValidation`) |
| `scripts/m012-structure.py` | Replicates that validation |
| Other research scripts reading `other_indexes_history` | No validation visible by text search (for example `m002-feature-effectiveness.py`, `e022-add-threshold.py`, `e008-synthetic.py`, `v002-quantitative-analysis.py`). Not individually reviewed |

## 7. Recommendation: C, a separately identified shared input policy

- **Not A:** no rule approved for V001 or V002 identifies the rows. Reusing E001's rule would still be a new approval
  for these strategies, OD-H05 currently forbids it, and V002 needs separate approval.
- **Not B:** the implementation matches the approved rules; no defect against them was found.

**Smallest engineering change (not implemented).** Mark additional rows `usable=false` where the ledger is already
applied (`V001HistoricalInputs.java:263-264`), through an opt-in policy with its own identity held in a shared package.
The existing selector then provides the fallback to every V001 and V002 consumer, including marks and fills. No
selector, strategy or MODEL change is needed. The default stays ledger-only, so accepted results remain reproducible.
The forward path takes quality from its caller and would need a separate decision.

**Which criterion the policy carries is the Owner's choice:**

| Option | Content | For | Against |
|---|---|---|---|
| C1 | A second ledger: the 26 rows plus the five exact identities | No new parameter; smallest | Chosen with hindsight; historical only; does not catch future errors |
| C2 | E001's existing rule | Exists, tested, causal, works forward | Brings a 5 to 100 range, a 50 % step and a two-point new-level confirmation; its reference never expires, unlike V001's 10 minutes |
| C3 | Another criterion | Can be shaped to V001 windows | New parameters and new code |

## 8. Experiment A findings

| Finding | Disposition | Engineering check |
|---|---|---|
| CR-A07 | **PARTIAL**, confirmed | `assessability.json` has bare statuses for A1 to A3 only. A0 has no economic status there (its T1 to T5 are in `tail-summary.json`), and counts, trade statistics and exposure have none. A1 `completeNet: ASSESSABLE` means the direction; every arm's level is UNAVAILABLE |
| CR-A08 | **INCOMPLETE** in the package; instructions supplied in section 9 | `reproduction.md` gives only the report step and names `scripts/`; the package holds the byte-identical tool under `tools/` |
| CR-A09 | **CONFIRMED** limitation | A1 to A3 were not repeated. A0 reproducing the original and the synthetic ordering test do not show their determinism. Closing it needs an authorized repeat run |
| CR-A10 | **PASS** | ZIP SHA-256 matches; 89 of 89 members match their manifest hashes and source files; `evidence/SHA256.json` 31 of 31; 13 of 13 evidence inputs; both test-log checksum lists; 631 runtime files unchanged. Manifest source paths are relative to the `V002` folder |
| CR-A11 | **CONFIRMED** labelling defect | `scripts/v002-exp-a-evidence.py:677` maps every `EXIT_DEEP_BREAK` to "15:50 deep break". The A2 2026-07-08 exit was ordinary R2 at 13:00. No P&L effect. **The committed engineering report repeats the label** (`experiment-a-historical-execution-r5.md` section 7.4: read "ordinary deep break 1") |
| CR-A12 | **VERIFIED** as an identity | Commit `9c05b498` exists and precedes the latest publication; the protocol file is unchanged since (blob `ae6da22e`, SHA-256 `b13a5d69bd80787a262974df501b1672a6d9abc828b8e9a402c8d643bf9b7951`); all three run manifests and the decision log record it. Its header still reads "Protocol frozen: NO"; the freeze authority rests on the Owner and Coordinator record, which engineering cannot assess |

## 9. Reproduction instructions for `exp-v002-a-001` (CR-A08)

Original evidence is not modified. Use new, empty output locations.

1. **Source.** Check out `c409e8a30bff57ce95137f6af53722394e29f946` with a clean tree. JDK 25.0.4.1, Python 3.12.
2. **Build and test.** `export JAVA_HOME="/c/Program Files/Java/jdk-25.0.4.1"`, then `./mvnw -o clean test`.
3. **Classpath.** Take `java.class.path` from `tradeevo-app/target/surefire-reports/TEST-*ExpAReplayTest.xml`. The run used a
   frozen copy, listed with checksums in `runtime-sha256.json`.
4. **Inputs.** Bundle `V002\verification\exp-a-inputs-001\V001-r5-first-exploratory-local-authorization\controlled-evidence`;
   archive `ODTE-SPX\rawdata`; original run `V002\backtest-restuls\v002-r5-exploratory-001`.
5. **Preflight.** `java -Xmx4g -cp "$CP" com.tradeevo.strategies.spxv001.ExpAReplay PREFLIGHT <bundle> <archive> <original-run> <new-dir>`
6. **Run.** Copy `run-experiment.ps1`, `classpath.txt`, `runtime\` and `tools\` to a new run root, repoint the classpath to
   it, and run the script (`-CheckOnly` first; needs 80 GB free). It runs, with `-Xmx4g` and GC logs:
   `ExpAReplay CONTROL` → `v002-exp-a-evidence.py gate` → `ExpAReplay TREATMENTS` → `v002-exp-a-evidence.py report`.
   Exact arguments are in the script and in the engineering report section 13.
7. **Compare.** `gate.json` must be PASS. Compare sessions and decisions apart from run identifiers.

The run took 6 h 26 min and 97 GB of compressed disk.

## 10. Remaining Owner decisions

1. **Abnormality criterion:** C1, C2 or C3.
2. **No value in the window:** accept unavailability (existing V001 rule), or change the window (a new parameter). "Use
   the previous valid value" regardless of age would be forward filling, which OD-H05 excludes.
3. **Governance:** the policy identity, and the amendments to the V002 VIX convention and to OD-H05's "no added threshold".
4. **Scope:** V002 only or V001 too, and forward use. Any corrected run needs separate authorization.
5. **Corrections:** whether to fix the evidence tool label and add an erratum to the committed report (CR-A11), and
   whether to extend the assessability record (CR-A07).

## 11. Diagnostics and evidence

`C:\Workspaces\sharedData\ODTE-SPX\V002\verification\ra-01-investigation-003` (`SHA256SUMS` SHA-256
`1122574c3452677cbc618b63eb2c744cd0db86ead5c37b0bdeb4a4ae7ace7b97`): `survey-summary.json`, `vix-rows.csv`,
`consumers.json`, `fallback.json`, `java-crosscheck.json`, CR-A10 checks and the scripts.

- `-001` and `-002` are partial outputs of the survey script's first two attempts (an archive day with a full-width
  colon, then the day without VIX history); they are retained.
- `cr-a10-zip-check.json` lists every member as "source changed" because it was run from the wrong folder;
  `cr-a10-source-check.json` is the valid source comparison.
- Producer-side sources were opened read-only.
