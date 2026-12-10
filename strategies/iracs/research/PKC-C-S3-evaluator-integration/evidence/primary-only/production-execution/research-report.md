# C-S4 PRIMARY sealed evaluation report

Status: completed; pending owner review. C-S3: ACCEPTED / CLOSED. Scope: PRIMARY only under Amendment 003.
DELAY5: NOT_ASSESSABLE. Package C configuration robustness: NOT_ASSESSABLE. Within-PRIMARY sensitivity labels do not establish DELAY5 configuration robustness.

## Identity and verification

- Execution commit: `9ffaab66f0a7013ddb9bd606a61e08f543642025`
- Owner: `Gary Cheng`; authorization time UTC: `2026-12-10T21:55:04Z`
- Owner receipt SHA-256: `670b78c68b809be7f4dce8b9b83dfa73c730265fcbf72325ba352597f536c9b5`
- Configuration SHA-256: `7e8a714ff0471ed8b6c8d1cee1531903b4233506ec383dc33cbe14bd12806139`; input manifest SHA-256: `15e7058748208e07783bf9e72a3da28d7b6408701763a4fa67eb011bd254b791`
- Prediction seal: `2a83704639c27fa2c564fccf634062028db587faef1ab0e0561525b35fcccf17`; IR010 report: `559d1fe18e1324f586b71607ac1f161729f9b8fe1ff72ce6dc29ead75b400b79`; C-S2 seal: `131c1144a291db32d1c2b33915f39694c683d94fcd3cca52c74478ae2d7c2ab9`
- Result identity: `820019f2c2c6fd38626294e4fb658c7cc0c37df9b455858c9d16b769f161dbce`; final seal: `c00bf03e24b12b02387dd8b708fe5d54721907bff2c82340010e11a887a37850`
- Separate-process read-only verification: PASS (`syntheticTest=false`).
- Runtime: native Windows Python 3.12 approved venv, Standard Research Mode.
- Duration: 819.884 seconds. Frozen bootstrap: 10,000 draws; block lengths 5 and 10.
- Frozen counts: `{'blockPrimary': 5, 'blockSensitivity': 10, 'draws': 10000, 'pcFamilyLower': '1/80', 'pcFamilyUpper': '79/80'}`.
- Complete canonical result preserving all result and provenance fields: `result.json`; SHA-256 `1f70c03333877d4b1ad94e32b820d4843e60baac884d9b276715b56216ada024`.

## PC1-PC4 PRIMARY endpoints

| Endpoint | Reference | Estimate | Interval | Dates | Verdict |
| --- | --- | --- | --- | --- | --- |
| PC1 | REF | 0.076093655044543435 | [0.039613457126466453, 0.11782759614750912] | 76 | PASS |
| PC2 | REF-ALL | 0.043743850689575904 | [-0.0043710034340988914, 0.097881923736317558] | 76 | INCONCLUSIVE |
| PC3 | REF | 0.064899513354638533 | [0.016805930092700108, 0.17645135456770528] | 76 | INCONCLUSIVE |
| PC4 | REF-ALL | 0.043877599118912966 | [-0.015960701081485944, 0.2030756724382107] | 76 | INCONCLUSIVE |

PC1/PC2 are ADR relative pinball; PC3/PC4 are paired joint-path NSLR/Brier comparisons. Side estimates and bootstrap identities are retained in the full result.

## Prespecified PRIMARY sensitivity endpoints

### PC1 versus REF

| Endpoint | Status | Estimate | Interval | Dates | Degenerate draws |
| --- | --- | --- | --- | --- | --- |
| Primary combined | ASSESSABLE | 0.076093655044543435 | [0.039613457126466453, 0.11782759614750912] | 76 | 0 |
| July-September | ASSESSABLE | 0.071829340456906587 | [0.028643863211185117, 0.13400414895753487] | 52 | 0 |
| October-November | ASSESSABLE | 0.087525023102106997 | [0.024490543341083339, 0.12512926049473658] | 24 | 0 |
| All dates, any clock | ASSESSABLE | 0.068950317541630904 | [0.030949161987027917, 0.11034765642600659] | 79 | 0 |
| G5 | ASSESSABLE | 0.076093655044543435 | [0.038376769975114043, 0.11758067158249995] | 76 | 0 |
| Block 10 | ASSESSABLE | 0.076093655044543435 | [0.03611503095094442, 0.11896216810001611] | 76 | 0 |

Within-PRIMARY sensitivity classifications: G5=CONFIGURATION-ROBUST, all_dates_any_clock=CONFIGURATION-ROBUST, block10=CONFIGURATION-ROBUST.

### PC2 versus REF-ALL

| Endpoint | Status | Estimate | Interval | Dates | Degenerate draws |
| --- | --- | --- | --- | --- | --- |
| Primary combined | ASSESSABLE | 0.043743850689575904 | [-0.0043710034340988914, 0.097881923736317558] | 76 | 0 |
| July-September | ASSESSABLE | 0.052353503153272515 | [0.0040536583701436743, 0.11869239865470985] | 52 | 0 |
| October-November | ASSESSABLE | 0.0235933327473976 | [-0.045989604732032362, 0.11876603895226027] | 24 | 0 |
| All dates, any clock | ASSESSABLE | 0.040957330683629459 | [-0.0066949638081044323, 0.092708582907563175] | 79 | 0 |
| G5 | ASSESSABLE | 0.043743850689575904 | [-0.0047625944568918076, 0.096850154218743323] | 76 | 0 |
| Block 10 | ASSESSABLE | 0.043743850689575904 | [-0.003171670250361372, 0.096020889174024626] | 76 | 0 |

Within-PRIMARY sensitivity classifications: G5=CONFIGURATION-ROBUST, all_dates_any_clock=CONFIGURATION-ROBUST, block10=CONFIGURATION-ROBUST.

### PC3 versus REF

| Endpoint | Status | Estimate | Interval | Dates | Degenerate draws |
| --- | --- | --- | --- | --- | --- |
| Primary combined | ASSESSABLE | 0.064899513354638533 | [0.016805930092700108, 0.17645135456770528] | 76 | 0 |
| July-September | ASSESSABLE | 0.070593669049948099 | [0.0053590327814193846, 0.25533124750082387] | 52 | 0 |
| October-November | ASSESSABLE | 0.095042419053283561 | [0.03914581085145024, 0.21958409322843597] | 24 | 0 |
| All dates, any clock | ASSESSABLE | 0.053347529734952923 | [0.0092233431620331926, 0.14673143200138736] | 79 | 0 |
| G5 | ASSESSABLE | 0.064899513354638533 | [0.016788441699047058, 0.17060687375927336] | 76 | 0 |
| Block 10 | ASSESSABLE | 0.064899513354638533 | [0.016463265934886086, 0.16237372545190532] | 76 | 0 |

Within-PRIMARY sensitivity classifications: G5=CONFIGURATION-ROBUST, all_dates_any_clock=CONFIGURATION-ROBUST, block10=CONFIGURATION-ROBUST.

### PC4 versus REF-ALL

| Endpoint | Status | Estimate | Interval | Dates | Degenerate draws |
| --- | --- | --- | --- | --- | --- |
| Primary combined | ASSESSABLE | 0.043877599118912966 | [-0.015960701081485944, 0.2030756724382107] | 76 | 0 |
| July-September | ASSESSABLE | 0.056532763847700528 | [-0.01704294564562428, 0.29829126620335439] | 52 | 0 |
| October-November | ASSESSABLE | 0.07408602963214847 | [0.0065027147755143868, 0.39809270745277259] | 24 | 0 |
| All dates, any clock | ASSESSABLE | 0.040430570254772931 | [-0.01482108121389826, 0.17997878647906307] | 79 | 0 |
| G5 | ASSESSABLE | 0.043877599118912966 | [-0.015032268397239836, 0.19254000007208411] | 76 | 0 |
| Block 10 | ASSESSABLE | 0.043877599118912966 | [-0.0081939804360546716, 0.17586146380280929] | 76 | 0 |

Within-PRIMARY sensitivity classifications: G5=CONFIGURATION-ROBUST, all_dates_any_clock=CONFIGURATION-ROBUST, block10=CONFIGURATION-ROBUST.

## G0-G5 support populations

Counts below are per side for the ADR comparison populations; PC1 and PC2 reconcile to the same population grids.

| Side | Group | Rows | Dates |
| --- | --- | --- | --- |
| PCS | G0 | 3552 | 148 |
| PCS | G1 | 3280 | 144 |
| PCS | G2 | 1934 | 84 |
| PCS | G3 | 1934 | 84 |
| PCS | G4 | 1535 | 76 |
| PCS | G5 | 1535 | 76 |
| CCS | G0 | 3552 | 148 |
| CCS | G1 | 3280 | 144 |
| CCS | G2 | 1934 | 84 |
| CCS | G3 | 1934 | 84 |
| CCS | G4 | 1535 | 76 |
| CCS | G5 | 1535 | 76 |

NSLR event-support floors:

| Endpoint | Side | False-event dates | True-event dates | Support disposition | Reasons |
| --- | --- | --- | --- | --- | --- |
| PC3 | CCS | 28 | 76 | ASSESSABLE | None |
| PC3 | PCS | 13 | 76 | INCONCLUSIVE | INSUFFICIENT_EVENTS |
| PC4 | CCS | 28 | 76 | ASSESSABLE | None |
| PC4 | PCS | 13 | 76 | INCONCLUSIVE | INSUFFICIENT_EVENTS |

## Official P90 guards

| Endpoint | Side | Official IR010 P90 | Guard | Reason |
| --- | --- | --- | --- | --- |
| PC1 | PCS | ADEQUATE | PASS | None |
| PC1 | CCS | ADEQUATE | PASS | None |
| PC2 | PCS | ADEQUATE | PASS | None |
| PC2 | CCS | ADEQUATE | PASS | None |

## NSLR calibration and discrimination

| Side | Model | Calibration-in-large | Calibration interval | Calibration disposition | AUC | AUC interval | Discrimination |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PCS | R0 | -0.017851460495705743 | [-0.044650506515748506, 0.015185378743375482] | INCONCLUSIVE/ADEQUATE | 0.37538859190961593 | [0.24712865497076023, 0.46592295957284513] | INCONCLUSIVE |
| PCS | REF | -0.022299379047090714 | [-0.058216136147036766, 0.020519672844983405] | ASSESSABLE/INCONCLUSIVE | 0.54543678738210499 | [0.41554222799057233, 0.64928249588575671] | NOT_DEMONSTRATED |
| PCS | REF-ALL | -0.047223246786518604 | [-0.083363151391347118, -0.010395892236794692] | ASSESSABLE/INCONCLUSIVE | 0.59915685114107631 | [0.52469159765355422, 0.66993039760252715] | DISCRIMINATION_SUPPORTED |
| CCS | R0 | 0.0078435695411462978 | [-0.029125591627063328, 0.036824300149611008] | ASSESSABLE/ADEQUATE | 0.58171595072313242 | [0.50640820943439524, 0.67595569708907577] | DISCRIMINATION_SUPPORTED |
| CCS | REF | -0.028649022526515161 | [-0.069658653975424145, 0.0079330359550611237] | ASSESSABLE/INCONCLUSIVE | 0.49483198371230763 | [0.3909347371100112, 0.58463214590865697] | NOT_DEMONSTRATED |
| CCS | REF-ALL | -0.043813840699639596 | [-0.084168295540567512, -0.012238031018272102] | ASSESSABLE/INCONCLUSIVE | 0.47989008167581604 | [0.34836775525019958, 0.59037034005290168] | NOT_DEMONSTRATED |

## Reliability tables

### PCS - R0

| Probability band | Count | Complete | Unknown | Distinct dates | Observed event rate |
| --- | --- | --- | --- | --- | --- |
| [0, 1/2) | 0 | 0 | 0 | 0 | NA |
| [1/2, 7/10) | 0 | 0 | 0 | 0 | NA |
| [7/10, 17/20) | 64 | 64 | 0 | 24 | 1/1 |
| [17/20, 19/20) | 728 | 727 | 1 | 78 | 701/727 |
| [19/20, 1] | 757 | 752 | 5 | 76 | 181/188 |

### PCS - REF

| Probability band | Count | Complete | Unknown | Distinct dates | Observed event rate |
| --- | --- | --- | --- | --- | --- |
| [0, 1/2) | 0 | 0 | 0 | 0 | NA |
| [1/2, 7/10) | 0 | 0 | 0 | 0 | NA |
| [7/10, 17/20) | 197 | 197 | 0 | 34 | 193/197 |
| [17/20, 19/20) | 751 | 744 | 7 | 72 | 719/744 |
| [19/20, 1] | 986 | 985 | 1 | 72 | 186/197 |

### PCS - REF-ALL

| Probability band | Count | Complete | Unknown | Distinct dates | Observed event rate |
| --- | --- | --- | --- | --- | --- |
| [0, 1/2) | 0 | 0 | 0 | 0 | NA |
| [1/2, 7/10) | 0 | 0 | 0 | 0 | NA |
| [7/10, 17/20) | 126 | 125 | 1 | 27 | 119/125 |
| [17/20, 19/20) | 1400 | 1393 | 7 | 76 | 1340/1393 |
| [19/20, 1] | 408 | 408 | 0 | 30 | 383/408 |

### CCS - R0

| Probability band | Count | Complete | Unknown | Distinct dates | Observed event rate |
| --- | --- | --- | --- | --- | --- |
| [0, 1/2) | 0 | 0 | 0 | 0 | NA |
| [1/2, 7/10) | 0 | 0 | 0 | 0 | NA |
| [7/10, 17/20) | 38 | 38 | 0 | 24 | 37/38 |
| [17/20, 19/20) | 929 | 923 | 6 | 79 | 854/923 |
| [19/20, 1] | 582 | 582 | 0 | 77 | 547/582 |

### CCS - REF

| Probability band | Count | Complete | Unknown | Distinct dates | Observed event rate |
| --- | --- | --- | --- | --- | --- |
| [0, 1/2) | 0 | 0 | 0 | 0 | NA |
| [1/2, 7/10) | 3 | 3 | 0 | 2 | 1/1 |
| [7/10, 17/20) | 487 | 479 | 8 | 65 | 445/479 |
| [17/20, 19/20) | 934 | 934 | 0 | 79 | 438/467 |
| [19/20, 1] | 510 | 510 | 0 | 54 | 157/170 |

### CCS - REF-ALL

| Probability band | Count | Complete | Unknown | Distinct dates | Observed event rate |
| --- | --- | --- | --- | --- | --- |
| [0, 1/2) | 0 | 0 | 0 | 0 | NA |
| [1/2, 7/10) | 0 | 0 | 0 | 0 | NA |
| [7/10, 17/20) | 595 | 587 | 8 | 54 | 543/587 |
| [17/20, 19/20) | 993 | 993 | 0 | 77 | 307/331 |
| [19/20, 1] | 346 | 346 | 0 | 30 | 331/346 |

## Disposition

PC1 verdict: PASS. PC2, PC3, and PC4 verdicts: INCONCLUSIVE. All endpoints and diagnostics are preserved. DELAY5 and configuration robustness remain NOT_ASSESSABLE. No IR011 work was started.

Original sealed publication: `C:\Workspaces\sharedData\IRACS\runs\PKC-C-S4-PRIMARY-001`. Evidence includes result and seal records/manifests, authorized receipt bytes, and separate-process verification.
