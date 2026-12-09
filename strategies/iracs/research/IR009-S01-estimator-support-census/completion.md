# IR009-S01 completion review

**COMPLETED / READY_FOR_REVIEW.** IR009-S01-001 under the frozen support-only scope. Parameter selection remains with the owner.

The runner reused all 20 prior DECIDEs and RELEASEs and resumed on 2026-05-05. All 148 approved identities were authenticated in the schema-only preflight. The resumed execution authenticated the 128 remaining sources as it consumed them. The completed journal accounts for **148 dates, 3,552 clocks and 319,680 matching decisions**. Artifact-only verification checked all 592 phase receipts and bound L1, availability and L2-SUPPORT files, and audited 7,407,620 selected earlier-session identities before reproducing the summary from those artifacts. It verified the 308 pre-resume files and the original blocked Windows run.

## Nine-setting comparison

Cells are common supported dates/clocks. Pairwise cells count support for both models at the same clock.

### SHARED

| Profile / limit | All five | R0 / REF | R1 / R0 | R2 / R1 | Families meeting floor |
|---|---|---|---|---|---|
| A / 0.75 | 42/387 | 55/851 | 46/533 | 48/406 | ALL, R0_REF, R1_R0, R2_R1 |
| A / 1.00 | 69/1021 | 72/1290 | 69/1105 | 81/1139 | ALL, R0_REF, R1_R0, R2_R1 |
| A / 1.25 | 87/1512 | 90/1685 | 88/1541 | 96/1682 | ALL, R0_REF, R1_R0, R2_R1 |
| B / 0.75 | 63/677 | 68/1189 | 64/892 | 65/691 | ALL, R0_REF, R1_R0, R2_R1 |
| B / 1.00 | 79/1295 | 79/1549 | 79/1387 | 80/1364 | ALL, R0_REF, R1_R0, R2_R1 |
| B / 1.25 | 80/1617 | 80/1725 | 80/1632 | 81/1641 | ALL, R0_REF, R1_R0, R2_R1 |
| C / 0.75 | 41/385 | 50/817 | 44/529 | 45/402 | ALL, R0_REF, R1_R0, R2_R1 |
| C / 1.00 | 55/931 | 55/1117 | 55/999 | 59/969 | ALL, R0_REF, R1_R0, R2_R1 |
| C / 1.25 | 59/1144 | 60/1226 | 60/1164 | 61/1203 | ALL, R0_REF, R1_R0, R2_R1 |

### OWN

| Profile / limit | All five | R0 / REF | R1 / R0 | R2 / R1 | Families meeting floor |
|---|---|---|---|---|---|
| A / 0.75 | 42/387 | 54/873 | 46/536 | 48/406 | ALL, R0_REF, R1_R0, R2_R1 |
| A / 1.00 | 69/1025 | 72/1306 | 69/1112 | 81/1139 | ALL, R0_REF, R1_R0, R2_R1 |
| A / 1.25 | 87/1519 | 90/1703 | 88/1549 | 96/1682 | ALL, R0_REF, R1_R0, R2_R1 |
| B / 0.75 | 63/677 | 68/1199 | 64/893 | 65/691 | ALL, R0_REF, R1_R0, R2_R1 |
| B / 1.00 | 79/1299 | 79/1565 | 79/1394 | 80/1364 | ALL, R0_REF, R1_R0, R2_R1 |
| B / 1.25 | 80/1620 | 80/1732 | 80/1636 | 81/1641 | ALL, R0_REF, R1_R0, R2_R1 |
| C / 0.75 | 41/385 | 50/837 | 44/532 | 45/402 | ALL, R0_REF, R1_R0, R2_R1 |
| C / 1.00 | 55/935 | 55/1131 | 55/1006 | 59/969 | ALL, R0_REF, R1_R0, R2_R1 |
| C / 1.25 | 59/1148 | 60/1235 | 60/1169 | 61/1203 | ALL, R0_REF, R1_R0, R2_R1 |

## Preferred B / 1.00 model detail

Counts use 148 dates and 3,552 clocks as denominators. Historical date and selected-neighbor ranges include zero when the model could not run. The published summary contains exact histograms for historical feature-supported dates, supported pools, comparable dates, selected neighbors and binned selected distances (total and market separately).

### SHARED

| Model | Current clocks feature-ready | Supported D/C | % dates / clocks | First supported | Prior supported dates range | Comparable dates range | Selected neighbors range | UNKNOWN reasons |
|---|---|---|---|---|---|---|---|---|
| REF | 3552 | 84/2002 | 56.8% / 56.4% | 2026-07-14 10:00 ET | 0 to 143 | 0 to 143 | 0 to 30 | INSUFFICIENT_SUPPORTED_DATES 1,550 |
| REF-ALL | 3552 | 84/2002 | 56.8% / 56.4% | 2026-07-14 10:00 ET | 0 to 143 | 0 to 143 | 0 to 143 | INSUFFICIENT_SUPPORTED_DATES 1,550 |
| R0 | 3212 | 79/1549 | 53.4% / 43.6% | 2026-07-14 10:00 ET | 0 to 143 | 0 to 108 | 0 to 30 | INSUFFICIENT_SUPPORTED_DATES 1,313, INSUFFICIENT_COMPARABLE_DATES 350, FEATURE_UNAVAILABLE 340 |
| R1 | 3077 | 80/1464 | 54.1% / 41.2% | 2026-07-14 10:05 ET | 0 to 143 | 0 to 112 | 0 to 30 | INSUFFICIENT_SUPPORTED_DATES 1,261, FEATURE_UNAVAILABLE 475, INSUFFICIENT_COMPARABLE_DATES 352 |
| R2 | 3077 | 80/1431 | 54.1% / 40.3% | 2026-07-14 10:05 ET | 0 to 143 | 0 to 116 | 0 to 30 | INSUFFICIENT_SUPPORTED_DATES 1,261, FEATURE_UNAVAILABLE 475, INSUFFICIENT_COMPARABLE_DATES 385 |

### OWN

| Model | Current clocks feature-ready | Supported D/C | % dates / clocks | First supported | Prior supported dates range | Comparable dates range | Selected neighbors range | UNKNOWN reasons |
|---|---|---|---|---|---|---|---|---|
| REF | 3552 | 88/2112 | 59.5% / 59.5% | 2026-07-07 10:00 ET | 0 to 147 | 0 to 147 | 0 to 30 | INSUFFICIENT_SUPPORTED_DATES 1,440 |
| REF-ALL | 3552 | 88/2112 | 59.5% / 59.5% | 2026-07-07 10:00 ET | 0 to 147 | 0 to 147 | 0 to 147 | INSUFFICIENT_SUPPORTED_DATES 1,440 |
| R0 | 3212 | 79/1565 | 53.4% / 44.1% | 2026-07-14 10:00 ET | 0 to 143 | 0 to 108 | 0 to 30 | INSUFFICIENT_SUPPORTED_DATES 1,313, FEATURE_UNAVAILABLE 340, INSUFFICIENT_COMPARABLE_DATES 334 |
| R1 | 3077 | 80/1464 | 54.1% / 41.2% | 2026-07-14 10:05 ET | 0 to 143 | 0 to 112 | 0 to 30 | INSUFFICIENT_SUPPORTED_DATES 1,261, FEATURE_UNAVAILABLE 475, INSUFFICIENT_COMPARABLE_DATES 352 |
| R2 | 3077 | 80/1431 | 54.1% / 40.3% | 2026-07-14 10:05 ET | 0 to 143 | 0 to 116 | 0 to 30 | INSUFFICIENT_SUPPORTED_DATES 1,261, FEATURE_UNAVAILABLE 475, INSUFFICIENT_COMPARABLE_DATES 385 |

## Chronological and opening-history coverage

Realized joint support is classified independently of matching availability.

| Stratum | Scheduled dates/clocks | Realized joint primary support, clocks |
|---|---|---|
| APR_JUN | 57/1368 | COMPLETE 1,368 |
| JUL_SEP | 61/1464 | COMPLETE 1,456, NOT_COMPLETE 8 |
| OCT_NOV | 30/720 | COMPLETE 720 |
| OPENING_COMPLETE | 71/1704 | COMPLETE 1,696, NOT_COMPLETE 8 |
| OPENING_INCOMPLETE | 77/1848 | COMPLETE 1,848 |

SHARED B / 1.00 model support, dates/clocks.

| B / 1.00 | Apr-Jun | Jul-Sep | Oct-Nov | Opening complete | Opening incomplete |
|---|---|---|---|---|---|
| REF | 0/0 | 54/1282 | 30/720 | 46/1090 | 38/912 |
| REF-ALL | 0/0 | 54/1282 | 30/720 | 46/1090 | 38/912 |
| R0 | 0/0 | 54/1035 | 25/514 | 43/855 | 36/694 |
| R1 | 0/0 | 54/953 | 26/511 | 44/782 | 36/682 |
| R2 | 0/0 | 54/946 | 26/485 | 44/761 | 36/670 |

SHARED B / 1.00 common support, dates/clocks.

| B / 1.00 | Apr-Jun | Jul-Sep | Oct-Nov | Opening complete | Opening incomplete |
|---|---|---|---|---|---|
| ALL | 0/0 | 54/851 | 25/444 | 43/697 | 36/598 |
| R0_REF | 0/0 | 54/1035 | 25/514 | 43/855 | 36/694 |
| R1_R0 | 0/0 | 54/912 | 25/475 | 43/753 | 36/634 |
| R2_R1 | 0/0 | 54/888 | 26/476 | 44/720 | 36/644 |

OWN B / 1.00 model support, dates/clocks.

| B / 1.00 | Apr-Jun | Jul-Sep | Oct-Nov | Opening complete | Opening incomplete |
|---|---|---|---|---|---|
| REF | 0/0 | 58/1392 | 30/720 | 47/1128 | 41/984 |
| REF-ALL | 0/0 | 58/1392 | 30/720 | 47/1128 | 41/984 |
| R0 | 0/0 | 54/1046 | 25/519 | 43/866 | 36/699 |
| R1 | 0/0 | 54/953 | 26/511 | 44/782 | 36/682 |
| R2 | 0/0 | 54/946 | 26/485 | 44/761 | 36/670 |

OWN B / 1.00 common support, dates/clocks.

| B / 1.00 | Apr-Jun | Jul-Sep | Oct-Nov | Opening complete | Opening incomplete |
|---|---|---|---|---|---|
| ALL | 0/0 | 54/854 | 25/445 | 43/700 | 36/599 |
| R0_REF | 0/0 | 54/1046 | 25/519 | 43/866 | 36/699 |
| R1_R0 | 0/0 | 54/917 | 25/477 | 43/759 | 36/635 |
| R2_R1 | 0/0 | 54/888 | 26/476 | 44/720 | 36/644 |

## Missingness and feasibility

Across the full census: SUPPORTED 138,300, INSUFFICIENT_SUPPORTED_DATES 123,258, INSUFFICIENT_COMPARABLE_DATES 34,902, FEATURE_UNAVAILABLE 23,220. Missing VIX values were identified in 286 rows across 116 dates by schema preflight. One approved file, 2026-05-05, had no VIX history. It stayed available. Feature-ready clocks that day were R0 0/24, R1 0/24, R2 0/24, REF 24/24, REF-ALL 24/24. Realized joint support was 24/24. Six invalid VIX clock labels on April 1 and 2 retain the frozen exclusion and the committed prefix was not recomputed.

A passing family has at least 30 distinct common supported dates and some common support in each of July-September and October-November. The ranking below uses the frozen minimum across SHARED and OWN: dates first, then clocks, tighter limit, and profile order B/A/C. The proposed rule retains B / 1.00 where feasible.

| Family | B / 1.00 SHARED | B / 1.00 OWN | Feasible settings in joint coverage order (minimum dates/clocks across pools) |
|---|---|---|---|
| ALL | PASS | PASS | A / 1.25 (87/1512), B / 1.25 (80/1617), B / 1.00 (79/1295), A / 1.00 (69/1021), B / 0.75 (63/677), C / 1.25 (59/1144), C / 1.00 (55/931), A / 0.75 (42/387), C / 0.75 (41/385) |
| R0_REF | PASS | PASS | A / 1.25 (90/1685), B / 1.25 (80/1725), B / 1.00 (79/1549), A / 1.00 (72/1290), B / 0.75 (68/1189), C / 1.25 (60/1226), C / 1.00 (55/1117), A / 0.75 (54/851), C / 0.75 (50/817) |
| R1_R0 | PASS | PASS | A / 1.25 (88/1541), B / 1.25 (80/1632), B / 1.00 (79/1387), A / 1.00 (69/1105), B / 0.75 (64/892), C / 1.25 (60/1164), C / 1.00 (55/999), A / 0.75 (46/533), C / 0.75 (44/529) |
| R2_R1 | PASS | PASS | A / 1.25 (96/1682), B / 1.25 (81/1641), A / 1.00 (81/1139), B / 1.00 (80/1364), B / 0.75 (65/691), C / 1.25 (61/1203), C / 1.00 (59/969), A / 0.75 (48/406), C / 0.75 (45/402) |

IR009 owner review should evaluate only comparisons with sufficient support under the intended pool policy. At B / 1.00 the families meeting the technical floor in both pools are ALL, R0_REF, R1_R0, R2_R1. Review period and opening-history coverage before designing an evaluation. Keep the frozen preferences provisional. Technical feasibility does not measure predictive performance. IR009 and Packages B/C require separate authorization.

## Integrity and publication

- Execution commit `682f0468f56bf4c2f711b216abc8885119345906`. Supplemental owner authorization SHA-256 `9239668f3144da5b8f5c145035f597600953f0e9f53ca7ea3e31e3b9b347335a`. No configuration, model or source pins changed.

- Active run `/home/gary/iracs-data/runs/IR009-S01-001`. Summary manifest `ebc2e8d779a6149de43320a82c80b84ad2d3195dee2a0efbd602776d184f4127`, release tip `e228210f4c87040250e88b53bda710a356df3786ed4431973c24ebb8d532ba96`, lineage `4d80ae6234f93ce94dd342bf9893d34c3e03e4a0187e8c92b1a15929e93f1f28`.

- Linux seal `/home/gary/iracs-data/recovery/IR009-S01-001/completion-inventory.json`, SHA-256 `97f87247b914bbfaabb77034ce369d896d4837a31be77199820c62e0455aed78`, 2,106 files, 1,050,551,476 bytes. Published journal inventory SHA-256 `9a5f2d9751d8a72c92594fbffa6164a33318282a02c3ccaa6ddc78e554d1ada0`.

- Runtime 12:08.80, peak RSS 267,664 KiB. Verified native ext4 and private permissions, WSL2 and Landlock ABI 3, with seccomp.

- Verified ZIP `C:/Workspaces/sharedData/IRACS/archives/IR009-S01-001-completed.zip` (65,405,236 bytes), SHA-256 `feb03d91a530cd3c382844117a31e15274d26a99bcd800c71f4da66f5bdab123`. Separate Windows receipt SHA-256 `6ff6ba9dce0686f7986a540bc1f8886db1fbf9b0c9d8895b2501b1d374bbd9e3`.

- No MAE, predictions, ADR/NSLR, pricing, backtesting or protected data. No settings selected.
