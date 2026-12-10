# IR010-D02 - Independent Statistical Reproduction

**Status: READY_FOR_REVIEW.** IR010-D02 independently reproduced the historical evaluation from the four sealed IR010 evaluation envelopes and frozen report. No raw-data, matching, forecast-generation, or parameter-selection work was performed. The original IR010 verdicts and sensitivity labels are preserved.

## Scope and provenance

- Run: `IR010-001`; prediction seal: `2a83704639c27fa2c564fccf634062028db587faef1ab0e0561525b35fcccf17`.
- Sealed IR010 report: `559d1fe18e1324f586b71607ac1f161729f9b8fe1ff72ce6dc29ead75b400b79`.
- Completion inventory SHA-256: `71971ce39c92a4f8f8a5ef70cb3f8985e16d7ef3dcf8d86c24fbac3b9e2c7c8f`.
- The four condition envelopes matched their exact entries in the inventory: PRIMARY 1.00 `ca6a9f4a2ed6c2a578d4daae1b6f9191b74de5cc2c8d60f3cf6688e5b1f8d58b`; PRIMARY 1.25 `c2d1cbbf370845159a58d820e61da84b787f09792c8a5cf8313042d01e4653d4`; PRIMARY 0.75 `246104b105c3d0f3e55ba2dc8a70da587acc544163a5a3ec83b0f3c6c3aa41ff`; DELAY5 1.00 `ee29a558433ba0f5ce92862c4cd0e86c77a8d3dc57e1749f77f71d563ce6213b`.
- Each input reconciled to 35,520 forecast rows, 7,104 directional value rows and 3,552 opening-history records over the authorized 148 dates.
- The adapter reused the independent synthetic oracle's population, loss, block-bootstrap, calibration and verdict functions. It does not import the frozen production evaluation module. A Landlock/seccomp-constrained process received only the four sealed envelopes, the sealed report, the adapter/oracle code, and its output directory.

## Reproduction results

All 16 condition/comparison cases reproduced the published six-clock and any-clock populations, relative and points-unit scores, block-5 and block-10 intervals where support allowed, July-September and October-November scores, all-model common-population scores, P50/P80/P90 calibration, and verdicts. The three sensitivity configurations also reproduced every published sensitivity label. Equality checks used the oracle's registered numeric tolerance; no report mismatch occurred.

| Condition | Comparison | Dates / clocks | Improvement | Block 5 | Block 10 | Reproduced verdict |
|---|---|---:|---:|---|---|---|
| PRIMARY 1.00 | C1 R0 vs REF | 76 / 1,535 | +7.198% | [+3.731%, +10.781%] | [+3.665%, +10.692%] | PASS |
| PRIMARY 1.00 | C2 R1 vs R0 | 74 / 1,377 | +0.027% | [-2.434%, +2.309%] | [-2.234%, +2.134%] | INCONCLUSIVE / GUARD_OR_PRECISION |
| PRIMARY 1.00 | C3 R2 vs R1 | 75 / 1,352 | -0.763% | [-1.376%, +1.098%] | [-1.351%, +1.102%] | FAIL / NO_PRACTICAL_BENEFIT |
| PRIMARY 1.00 | C4 REF vs REF-ALL | 84 / 1,994 | -2.806% | [-6.991%, -0.121%] | [-6.835%, +0.004%] | DESCRIPTIVE |
| PRIMARY 1.25 | C1 | 80 / 1,717 | +6.615% | [+3.528%, +10.442%] | [+3.261%, +10.642%] | PASS |
| PRIMARY 1.25 | C2 | 80 / 1,624 | -1.097% | [-3.333%, +1.320%] | [-3.328%, +1.218%] | FAIL / NO_PRACTICAL_BENEFIT |
| PRIMARY 1.25 | C3 | 80 / 1,632 | -0.490% | [-1.973%, +1.294%] | [-1.782%, +1.368%] | FAIL / NO_PRACTICAL_BENEFIT |
| PRIMARY 1.25 | C4 | 84 / 1,994 | -2.806% | [-6.960%, -0.166%] | [-6.777%, -0.065%] | DESCRIPTIVE |
| PRIMARY 0.75 | C1 | 62 / 1,176 | +5.502% | [+1.518%, +8.206%] | [+2.146%, +7.441%] | PASS |
| PRIMARY 0.75 | C2 | 53 / 861 | +0.257% | Not computed: support floor | Not computed: support floor | INCONCLUSIVE / INSUFFICIENT_SUPPORT |
| PRIMARY 0.75 | C3 | 48 / 649 | -0.821% | Not computed: support floor | Not computed: support floor | INCONCLUSIVE / INSUFFICIENT_SUPPORT |
| PRIMARY 0.75 | C4 | 84 / 1,994 | -2.806% | [-6.866%, -0.125%] | [-6.800%, -0.025%] | DESCRIPTIVE |
| DELAY5 1.00 | C1 | 76 / 1,530 | +8.220% | [+4.795%, +11.789%] | [+4.681%, +11.758%] | PASS |
| DELAY5 1.00 | C2 | 74 / 1,384 | -0.982% | [-3.384%, +0.960%] | [-3.460%, +0.802%] | FAIL / NO_PRACTICAL_BENEFIT |
| DELAY5 1.00 | C3 | 75 / 1,364 | +0.009% | [-0.737%, +1.769%] | [-0.692%, +1.771%] | FAIL / NO_PRACTICAL_BENEFIT |
| DELAY5 1.00 | C4 | 84 / 1,994 | -2.952% | [-7.032%, -0.202%] | [-6.794%, -0.104%] | DESCRIPTIVE |

For PRIMARY 1.00 C1, independently reproduced aggregate calibration was ADEQUATE for R0 and REF at all three levels: P50 51.716% / 54.123%, P80 81.018% / 81.872%, and P90 90.683% / 90.611%. All calibration cells, including side/horizon P90, for every condition and comparison are in the machine-readable result. PRIMARY 0.75 C2 and C3 retain their insufficient-support status; no interval was manufactured.

## Exploratory R0 versus REF-ALL

The diagnostic compares R0 and REF-ALL on the exact same eligible marks in each row. It reports the frozen equal-date/equal-cell relative pinball score only; no confidence interval, hypothesis verdict, or selection gate was added.

| Condition | Pairwise common population: dates / clocks | R0 vs REF-ALL | All-model common population: dates / clocks | R0 vs REF-ALL |
|---|---:|---:|---:|---:|
| PRIMARY 1.00 | 76 / 1,535 | +3.491% | 72 / 1,278 | +4.550% |
| PRIMARY 1.25 | 80 / 1,717 | +3.824% | 80 / 1,609 | +4.010% |
| PRIMARY 0.75 | 62 / 1,176 | +2.100% | 47 / 638 | +2.512% |
| DELAY5 1.00 | 76 / 1,530 | +4.310% | 72 / 1,287 | +4.887% |

All four descriptive estimates favor R0 on these common populations. The PRIMARY 0.75 all-model sample is below its frozen feasibility floor. This diagnostic has no inferential status and does not modify C1, C4, any sensitivity label, or the official IR010 verdicts.

## Correction and disposition

IR010 Profile B uses 30 selected neighbors. The earlier IR010-D01 explanatory sentence incorrectly carried over the provisional 40-neighbor count from the IR005 proposal. The D01 text is corrected to 30 for B / 1.00. Frozen forecast artifacts, matching selections, parameters and IR010 findings are unchanged.

Magnitude estimation and direction selection remain separate research components, as accepted by the owner. IR010's magnitude calibration does not establish direction selection performance. Feature-weight attribution and model changes remain deferred.

## Reproduction evidence and boundaries

- Independent result artifact: [ir010-d02-independent-results.json](ir010-d02-independent-results.json), 334,951 bytes, SHA-256 `dad5a69258d17d2c37ef6d097bce637d3766f88f27bbc099f301b8295c272734`.
- Adapter: [verify_ir010_d02.py](../../tools/verify_ir010_d02.py), final source SHA-256 `d89da4b2d5987a2e0c3110b6c77edbe1537f224d8341057b989a250803751be0`. It authenticates the immutable inventory, report and evaluation envelopes, stages only those files, then confines the verifier to the staged inputs. A first adapter attempt exposed a field-reference defect before a result was published; it was corrected. After the successful run, publication was tightened to exclusive-create mode; no calculation code changed.
- No raw sources, matching/census artifacts, or new predictions were read or generated. No forecast artifact or official report was modified. No pricing, ADR/NSLR, or backtesting occurred.
- Independent reproduction is complete for the authorized score, bootstrap, calibration and verdict scope. Exploratory R0 versus REF-ALL estimates have no registered confidence bounds and remain descriptive.
