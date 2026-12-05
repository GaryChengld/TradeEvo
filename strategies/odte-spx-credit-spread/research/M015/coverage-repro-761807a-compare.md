# M015 Provenance Repair / Reproducibility Verification

Item-by-item comparison of the coverage of `e096ea0` with the reproducibility run (outcome-free).

**Verdict: IDENTICAL**

## Code and inputs

- old: `e096ea027939af9fd9617be73d8e97eddac4dd86` (clean True, autocrlf false), `C:/Users/Gary/AppData/Local/Temp/claude/d95134acef11d317/3725793c-cf47-4af4-bcaf-ed79a19697e2/scratchpad/m015-clone`
- new: `761807acf87e3cb0c6c8a2afb11d94a2c76c38c6` (clean True, autocrlf false), `C:/Users/Gary/AppData/Local/Temp/claude/d95134acef11d317/3725793c-cf47-4af4-bcaf-ed79a19697e2/scratchpad/m015-clone2`
- Input: `coverage-input-e096ea0.json` sha256 `7596a84bf692aa1b145f171d85169d65af656684d62a85e239f616752aa3c210`
- Raw files: 148, overall `90076494fa782c314d26a226cb68443f344929e21af3e08f13fa78422fefdbb2`; latest date read 2026-11-24

## 1. Coverage reports, key by key

| key | equal | may differ |
|---|---|---|
| atStops | True | no |
| code | False | yes |
| entryCoverage | True | no |
| eventCoverage | True | no |
| inputs | True | no |
| matching | True | no |
| medians | True | no |
| observations | True | no |
| positionMonitoring | True | no |
| provenance | False | yes |
| provenanceRecord | False | yes |
| rangeCoverage | True | no |
| rawFiles | True | no |
| readDates | True | no |
| readGuard | True | no |
| secondReplay | True | no |
| skippedSteps | True | no |
| strikeDistance | True | no |
| terciles | True | no |

Markdown from `## 1. Opening range`: equal True (sha256 `2a2e91dddc9e36ec646f8ab080aa03563fba77fdac233a668c4800d167313931`).

## 2. Research content recomputed by both commits

| item | equal | canonical bytes | sha256 (both, if equal) |
|---|---|---|---|
| coverageAggregates | True | 22226 | `82380af3b987e780c22e24c1fdec722790a19b697a869b3430bb523052f38190` |
| dayClasses | True | 3062 | `72b36aac6eecf0846c47fee122268ce217851a4767091a0a5dc8822f30456311` |
| droppedBarRecords | True | 2 | `44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a` |
| entryStates | True | 57733 | `de6b08cf59ea92de9f218cfa7bbab32bddb4a9378b8494fd764ee9e34a498fbf` |
| events | True | 228247 | `3a079efb4d1b29dd28056830783e78cfdbdf368711602d3a2f013760ea3a9515` |
| matchedSetsH1 | True | 491815 | `e6edcae82b2ed0ae035fcd84a76d851744476dc504db3eed52df32e75d8f3460` |
| matchedSetsH2 | True | 426118 | `d0b865c50a34610889974989f75491bd7278f053dd3ec4b9d4c2f10484f1498b` |
| matchedSetsH3 | True | 96791 | `47b68d584a743a215f353a1b3ec05244c2a2ed95d5594cf402dfc92a266c1011` |
| matchedSetsH4 | True | 513151 | `0a961216731128c2adffb754e68b3c3ca00966e3a6c1e3545deeb401a92576c3` |
| medians | True | 78 | `be89bef7fa19c569020725c391f8867822fcb1cce3ae54f7b1456e39f49c2823` |
| missingBars | True | 2340 | `3a700c4f9590f53faa921290114255e3482d06521fe28e07dae471c41725041f` |
| observations | True | 9600283 | `2af4c3be57660bfa4c316d844409b6b5cbd6e71acf782ded3357ed6a5bb4c05a` |
| pullbacks | True | 21802 | `e7a978ae5353e2a48854d281a6daac2f702fb08487dd142705170c1d6459fa96` |
| ranges | True | 35877 | `24a7d84b536494244dc5ac0a062c343bba943e4cd3e6a63c90873c759d9974de` |
| rawFiles | True | 11928 | `0b8254250a37df1ce5b34ac123b85110cddd296bfbd968bbd148d30fd69330b2` |
| readDates | True | 1925 | `6331f5dacfd4357779adfb2a86f6d58d87aad7e61ff77ba4aee22423bacb6069` |
| redundancyH1 | True | 167 | `70801d7222a6f488366d03aac6686aaf142057f02936431bc224fd9190c16ec9` |
| redundancyH2 | True | 167 | `86a48882405407ed30bd323749fd5afb880493073bfc31e999697d9a9adb0599` |
| redundancyH3 | True | 161 | `cc2087a3f66d9b7e429fb93b8456f1af0f431ba275cac85dc9c0607c9bf2eb7a` |
| redundancyH4 | True | 162 | `67a6e539c673bb1d9e31021b8847de7880aca4cd331075163374808b89a90384` |
| skippedSteps | True | 38 | `b5d73b59f594bd62a721876b71892f92c9e978b2d3642b268bd7ad2333d5ccbb` |
| stepRecords | True | 4919697 | `a83060fdefcc315158add0641ce92608bb28a2e89a977f420df3117af44c3be4` |
| stopStateRows | True | 7035 | `9554fb2e103273844bd8f1ef3a7f84cdd12b5726c12b53d457750fcaebe90431` |
| strikeDistance | True | 99 | `664a6a132b441cdfc3b0bdd6b5670d1b728bbc2f04fd89bc2f8b874061d3bf56` |
| terciles | True | 528 | `e38b8ba62d86e97e6d95d82b372b53549fcb015fa488000061025157622cd500` |
| twoSided | True | 7658 | `c9babd82a647ca320318ec7069303e5dd6b36b4ffb51e5cd94ce918e18ee6586` |

Sizes (identical for both): {'days': 148, 'usableDays': 146, 'events': 2032, 'stepRecords': 10658, 'observations': 15940, 'entries': 111, 'stops': 34, 'matchedSetsH1': 72, 'matchedSetsH2': 56, 'matchedSetsH3': 26, 'matchedSetsH4': 71, 'controlsH1': 704, 'controlsH2': 596, 'controlsH3': 106, 'controlsH4': 716}

## 3. Planted differences

- events 2026-04-06[0].usable + 5: detected True
- matchedSetsH1 items[0] one control removed: detected True
