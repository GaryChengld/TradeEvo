# IR010 underlying directional risk validation

**READY_FOR_REVIEW.** One completed historical run IR010-001, under IRACS-VALIDATION-0.2.

Primary comparisons yielded C1 PASS (all gates met), C2 INCONCLUSIVE (GUARD_OR_PRECISION), C3 FAIL (NO_PRACTICAL_BENEFIT). REF versus REF-ALL is descriptive.

R0 versus REF passed in all four conditions. PRIMARY B / 1.00 reduced normalized loss by 7.20%, with improvements of 6.69% in July–September and 8.41% in October–November. All four period and opening-history cohorts in the primary comparison were positive. R1 versus R0 was inconclusive in the primary setting and failed the practical threshold at B / 1.25 and DELAY5. R2 versus R1 failed the primary practical threshold, with opposite point-estimate signs across the two late periods.

The study evaluates technical availability and historical predictive performance. Production suitability and trading profitability were outside the study. No production model was selected. Package B and IR009, IR009-S01 and IR009-S02 remain ACCEPTED / CLOSED.

## Populations and score

All 148 authorized sources reconcile to their pinned identities in the value ledgers. All 3,552 scheduled clocks, 142,080 SHARED forecast rows and 14,208 directional value rows reconcile. OWN contributes availability diagnostics only.

For each comparison the score is the mean fractional pinball-loss reduction across the 16 side by horizon by P80/P90 cells, with equal date weight within each cell. Positive favors the challenger.

Dates/clocks below always refer to the exact common COMPLETE population for the indicated floor. C1 is R0 vs REF, C2 is R1 vs R0, C3 is R2 vs R1 and C4 is REF vs REF-ALL. The two bounds for primary comparisons are one-sided Bonferroni bounds. C4 and any-clock intervals are descriptive.

| Condition | ID | Dates/clocks | Jul–Sep/Oct–Nov dates | Improvement | Block 5 | Block 10 | Points | Jul–Sep | Oct–Nov | All-model result | Verdict/reason | Sensitivity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PRIMARY_1.00 | C1 | 76/1535 | 52/24 | +7.198% | [+3.731%, +10.781%] | [+3.665%, +10.692%] | +7.218% | +6.692% | +8.412% | +7.919% | PASS | PRIMARY |
| PRIMARY_1.00 | C2 | 74/1377 | 50/24 | +0.027% | [-2.434%, +2.309%] | [-2.234%, +2.134%] | +0.028% | -0.904% | +1.916% | -0.334% | INCONCLUSIVE/GUARD_OR_PRECISION | PRIMARY |
| PRIMARY_1.00 | C3 | 75/1352 | 49/26 | -0.763% | [-1.376%, +1.098%] | [-1.351%, +1.102%] | -0.759% | +0.484% | -2.836% | -0.386% | FAIL/NO_PRACTICAL_BENEFIT | PRIMARY |
| PRIMARY_1.00 | C4 | 84/1994 | 54/30 | -2.806% | [-6.991%, -0.121%] | [-6.835%, +0.004%] | -2.848% | -2.927% | -3.020% | -3.725% | DESCRIPTIVE | PRIMARY |
| PRIMARY_1.25 | C1 | 80/1717 | 54/26 | +6.615% | [+3.528%, +10.442%] | [+3.261%, +10.642%] | +6.651% | +6.835% | +7.267% | +6.550% | PASS | CONFIGURATION-ROBUST |
| PRIMARY_1.25 | C2 | 80/1624 | 54/26 | -1.097% | [-3.333%, +1.320%] | [-3.328%, +1.218%] | -1.111% | -1.345% | -0.777% | -1.102% | FAIL/NO_PRACTICAL_BENEFIT | CONFIGURATION-SENSITIVE |
| PRIMARY_1.25 | C3 | 80/1632 | 54/26 | -0.490% | [-1.973%, +1.294%] | [-1.782%, +1.368%] | -0.470% | -0.149% | -1.291% | -0.746% | FAIL/NO_PRACTICAL_BENEFIT | CONFIGURATION-ROBUST |
| PRIMARY_1.25 | C4 | 84/1994 | 54/30 | -2.806% | [-6.960%, -0.166%] | [-6.777%, -0.065%] | -2.848% | -2.927% | -3.020% | -2.836% | DESCRIPTIVE | CONFIGURATION-ROBUST |
| PRIMARY_0.75 | C1 | 62/1176 | 38/24 | +5.502% | [+1.518%, +8.206%] | [+2.146%, +7.441%] | +5.492% | +5.045% | +6.623% | +6.961% | PASS | CONFIGURATION-ROBUST |
| PRIMARY_0.75 | C2 | 53/861 | 32/21 | +0.257% | NA | NA | +0.251% | -1.973% | +3.371% | +0.068% | INCONCLUSIVE/INSUFFICIENT_SUPPORT | INSUFFICIENT_SUPPORT |
| PRIMARY_0.75 | C3 | 48/649 | 29/19 | -0.821% | NA | NA | -0.812% | -0.339% | -1.754% | -0.866% | INCONCLUSIVE/INSUFFICIENT_SUPPORT | INSUFFICIENT_SUPPORT |
| PRIMARY_0.75 | C4 | 84/1994 | 54/30 | -2.806% | [-6.866%, -0.125%] | [-6.800%, -0.025%] | -2.848% | -2.927% | -3.020% | -5.018% | DESCRIPTIVE | CONFIGURATION-ROBUST |
| DELAY5_1.00 | C1 | 76/1530 | 52/24 | +8.220% | [+4.795%, +11.789%] | [+4.681%, +11.758%] | +8.239% | +7.686% | +9.514% | +8.473% | PASS | CONFIGURATION-ROBUST |
| DELAY5_1.00 | C2 | 74/1384 | 50/24 | -0.982% | [-3.384%, +0.960%] | [-3.460%, +0.802%] | -0.983% | -1.984% | +0.960% | -1.049% | FAIL/NO_PRACTICAL_BENEFIT | CONFIGURATION-SENSITIVE |
| DELAY5_1.00 | C3 | 75/1364 | 49/26 | +0.009% | [-0.737%, +1.769%] | [-0.692%, +1.771%] | +0.005% | +1.360% | -2.089% | +0.498% | FAIL/NO_PRACTICAL_BENEFIT | CONFIGURATION-SENSITIVE |
| DELAY5_1.00 | C4 | 84/1994 | 54/30 | -2.952% | [-7.032%, -0.202%] | [-6.794%, -0.104%] | -2.989% | -3.066% | -3.224% | -3.974% | DESCRIPTIVE | CONFIGURATION-ROBUST |

| Condition | All-model six-clock dates/clocks | Jul–Sep dates | Oct–Nov dates | Support | Any-clock dates/clocks |
|---|---|---|---|---|---|
| PRIMARY_1.00 | 72/1278 | 48 | 24 | PASS | 79/1295 |
| PRIMARY_1.25 | 80/1609 | 54 | 26 | PASS | 80/1609 |
| PRIMARY_0.75 | 47/638 | 28 | 19 | INSUFFICIENT_SUPPORT | 63/677 |
| DELAY5_1.00 | 72/1287 | 48 | 24 | PASS | 78/1305 |

The approved B / 0.75 shortfalls remain local support dispositions. C2, C3 and ALL remain INSUFFICIENT_SUPPORT. C1 remains assessable. A sensitivity does not change the primary disposition.

### Absolute pinball-loss diagnostic

Each absolute loss is an equal-date mean within each of the 16 cells, averaged equally across those cells. The confined export reused the frozen evaluator’s loss function and reconciled to every published relative estimate. Per-cell values and both clock floors are retained in ir010-pinball-loss.csv.

| Condition | ID | Challenger bp | Reference bp | Challenger points | Reference points |
|---|---|---|---|---|---|
| PRIMARY_1.00 | C1 | 3.34685 | 3.59837 | 2.56394 | 2.75733 |
| PRIMARY_1.00 | C2 | 3.34450 | 3.35388 | 2.56572 | 2.57295 |
| PRIMARY_1.00 | C3 | 3.96663 | 3.92991 | 3.03367 | 3.00570 |
| PRIMARY_1.00 | C4 | 4.43695 | 4.32077 | 3.37244 | 3.28271 |
| PRIMARY_1.25 | C1 | 3.89073 | 4.14469 | 2.97151 | 3.16677 |
| PRIMARY_1.25 | C2 | 3.92011 | 3.88723 | 2.99427 | 2.96884 |
| PRIMARY_1.25 | C3 | 3.80128 | 3.78188 | 2.90455 | 2.89025 |
| PRIMARY_1.25 | C4 | 4.43695 | 4.32077 | 3.37244 | 3.28271 |
| PRIMARY_0.75 | C1 | 3.40105 | 3.59963 | 2.60603 | 2.75799 |
| PRIMARY_0.75 | C2 | 3.28253 | 3.30577 | 2.52253 | 2.54021 |
| PRIMARY_0.75 | C3 | 3.21830 | 3.19673 | 2.47285 | 2.45650 |
| PRIMARY_0.75 | C4 | 4.43695 | 4.32077 | 3.37244 | 3.28271 |
| DELAY5_1.00 | C1 | 3.32889 | 3.60958 | 2.55042 | 2.76605 |
| DELAY5_1.00 | C2 | 3.34690 | 3.32806 | 2.56746 | 2.55309 |
| DELAY5_1.00 | C3 | 3.86893 | 3.86420 | 2.95994 | 2.95615 |
| DELAY5_1.00 | C4 | 4.44134 | 4.32294 | 3.37570 | 3.28441 |

### Any-clock diagnostic

| Condition | ID | Dates/clocks | Improvement | Block 5 |
|---|---|---|---|---|
| PRIMARY_1.00 | C1 | 79/1543 | +6.105% | [+2.667%, +9.720%] |
| PRIMARY_1.00 | C2 | 79/1387 | +0.086% | [-2.287%, +2.006%] |
| PRIMARY_1.00 | C3 | 80/1364 | -1.247% | [-3.280%, +0.861%] |
| PRIMARY_1.00 | C4 | 84/1994 | -2.806% | [-6.940%, -0.159%] |
| PRIMARY_1.25 | C1 | 80/1717 | +6.615% | [+3.738%, +10.246%] |
| PRIMARY_1.25 | C2 | 80/1624 | -1.097% | [-3.183%, +1.112%] |
| PRIMARY_1.25 | C3 | 81/1633 | -0.309% | [-1.724%, +1.260%] |
| PRIMARY_1.25 | C4 | 84/1994 | -2.806% | [-6.993%, -0.078%] |
| PRIMARY_0.75 | C1 | 68/1189 | +6.434% | [+3.075%, +9.236%] |
| PRIMARY_0.75 | C2 | 64/892 | +0.435% | [-2.813%, +3.346%] |
| PRIMARY_0.75 | C3 | 65/691 | -0.328% | [-2.892%, +1.767%] |
| PRIMARY_0.75 | C4 | 84/1994 | -2.806% | [-6.989%, -0.171%] |
| DELAY5_1.00 | C1 | 79/1538 | +7.042% | [+3.583%, +10.777%] |
| DELAY5_1.00 | C2 | 79/1394 | -1.182% | [-3.493%, +0.412%] |
| DELAY5_1.00 | C3 | 80/1378 | -0.872% | [-3.540%, +1.608%] |
| DELAY5_1.00 | C4 | 84/1994 | -2.952% | [-6.991%, -0.240%] |

## Calibration and directional separation

No primary aggregate P90 assessment was UNDERSTATED. Each guard uses its comparison’s common population. Individual horizon results remain separate.

### Aggregate P50, P80 and P90

| Condition | ID | Model | Percentile | Status | Inclusive | Strict | 95% interval | Exceedances | Mean exceedance bp | Mean relative exceedance |
|---|---|---|---|---|---|---|---|---|---|---|
| PRIMARY_1.00 | C1 | R0 | 50 | ADEQUATE | +51.716% | +51.716% | [+50.074%, +54.634%] | 5856 | 11.070532049038109 | 1.0881632772488259 |
| PRIMARY_1.00 | C1 | R0 | 80 | ADEQUATE | +81.018% | +81.018% | [+78.493%, +84.335%] | 2219 | 7.931472863510244 | 0.405393806544389 |
| PRIMARY_1.00 | C1 | R0 | 90 | ADEQUATE | +90.683% | +90.683% | [+88.510%, +93.103%] | 1061 | 6.80810349676765 | 0.2811988007277604 |
| PRIMARY_1.00 | C1 | REF | 50 | ADEQUATE | +54.123% | +54.123% | [+51.219%, +58.498%] | 5574 | 11.02502137290431 | 1.1126072097155542 |
| PRIMARY_1.00 | C1 | REF | 80 | ADEQUATE | +81.872% | +81.872% | [+78.092%, +86.527%] | 2152 | 7.864593728400727 | 0.4108757685377001 |
| PRIMARY_1.00 | C1 | REF | 90 | ADEQUATE | +90.611% | +90.611% | [+87.667%, +93.948%] | 1098 | 7.307381796537984 | 0.3028436886413866 |
| PRIMARY_1.00 | C2 | R0 | 50 | ADEQUATE | +52.131% | +52.131% | [+50.471%, +55.182%] | 5218 | 11.145999247965536 | 1.1122541183298444 |
| PRIMARY_1.00 | C2 | R0 | 80 | ADEQUATE | +80.961% | +80.961% | [+78.547%, +84.295%] | 1982 | 7.840935281793809 | 0.4079940034111984 |
| PRIMARY_1.00 | C2 | R0 | 90 | ADEQUATE | +90.595% | +90.595% | [+88.333%, +93.125%] | 962 | 6.833428245109852 | 0.28739091049095783 |
| PRIMARY_1.00 | C2 | R1 | 50 | ADEQUATE | +53.035% | +53.035% | [+50.750%, +56.680%] | 5116 | 11.13439696092185 | 1.1246304528571727 |
| PRIMARY_1.00 | C2 | R1 | 80 | ADEQUATE | +82.205% | +82.205% | [+79.485%, +85.997%] | 1875 | 7.595837829060542 | 0.3795495505231945 |
| PRIMARY_1.00 | C2 | R1 | 90 | ADEQUATE | +91.523% | +91.523% | [+89.321%, +93.897%] | 877 | 6.7423127272075725 | 0.2659133270811879 |
| PRIMARY_1.00 | C3 | R1 | 50 | ADEQUATE | +52.558% | +52.558% | [+50.327%, +56.333%] | 5006 | 12.26377191860835 | 1.2366562808295898 |
| PRIMARY_1.00 | C3 | R1 | 80 | ADEQUATE | +81.363% | +81.363% | [+78.535%, +85.401%] | 1829 | 8.748374781055034 | 0.42632328666912395 |
| PRIMARY_1.00 | C3 | R1 | 90 | ADEQUATE | +90.867% | +90.867% | [+88.684%, +93.503%] | 863 | 8.510710904276072 | 0.31507533183533337 |
| PRIMARY_1.00 | C3 | R2 | 50 | ADEQUATE | +52.374% | +52.374% | [+50.116%, +56.179%] | 5038 | 12.282089338161297 | 1.237045980230082 |
| PRIMARY_1.00 | C3 | R2 | 80 | ADEQUATE | +80.877% | +80.877% | [+78.218%, +84.903%] | 1872 | 9.1224216823434 | 0.4480948214594956 |
| PRIMARY_1.00 | C3 | R2 | 90 | ADEQUATE | +90.300% | +90.300% | [+88.188%, +93.053%] | 908 | 8.691843043878974 | 0.33850740570509613 |
| PRIMARY_1.00 | C4 | REF | 50 | ADEQUATE | +52.499% | +52.499% | [+48.555%, +57.825%] | 7584 | 12.649560361121186 | 1.2537380590191578 |
| PRIMARY_1.00 | C4 | REF | 80 | ADEQUATE | +80.091% | +80.091% | [+75.248%, +85.758%] | 3190 | 9.661456278711487 | 0.4774854725918698 |
| PRIMARY_1.00 | C4 | REF | 90 | ADEQUATE | +89.186% | +89.186% | [+85.522%, +93.403%] | 1735 | 9.788040432259741 | 0.3702976697621329 |
| PRIMARY_1.00 | C4 | REF-ALL | 50 | ADEQUATE | +53.041% | +53.041% | [+49.190%, +58.633%] | 7485 | 12.538822533625364 | 1.115655043423022 |
| PRIMARY_1.00 | C4 | REF-ALL | 80 | ADEQUATE | +82.115% | +82.115% | [+77.341%, +88.083%] | 2859 | 9.621355390286118 | 0.41912665853290104 |
| PRIMARY_1.00 | C4 | REF-ALL | 90 | ADEQUATE | +91.186% | +91.186% | [+87.612%, +95.247%] | 1410 | 9.646316357413848 | 0.32075901684867214 |
| PRIMARY_1.25 | C1 | R0 | 50 | ADEQUATE | +51.837% | +51.837% | [+49.942%, +55.222%] | 6550 | 12.009051212499827 | 1.1372567746922875 |
| PRIMARY_1.25 | C1 | R0 | 80 | ADEQUATE | +81.291% | +81.291% | [+78.650%, +84.765%] | 2484 | 9.43891073833755 | 0.4528892319343591 |
| PRIMARY_1.25 | C1 | R0 | 90 | ADEQUATE | +90.766% | +90.766% | [+88.910%, +93.233%] | 1194 | 8.658358405136614 | 0.3218751048617652 |
| PRIMARY_1.25 | C1 | REF | 50 | ADEQUATE | +53.978% | +53.978% | [+50.782%, +58.852%] | 6246 | 11.984521420827688 | 1.199473787023827 |
| PRIMARY_1.25 | C1 | REF | 80 | ADEQUATE | +81.468% | +81.468% | [+77.574%, +86.398%] | 2448 | 8.985579792082937 | 0.4491608563915342 |
| PRIMARY_1.25 | C1 | REF | 90 | ADEQUATE | +90.444% | +90.444% | [+87.636%, +93.895%] | 1246 | 9.172186547323674 | 0.35371759464060776 |
| PRIMARY_1.25 | C2 | R0 | 50 | ADEQUATE | +51.722% | +51.722% | [+49.746%, +55.136%] | 6197 | 11.995964102983702 | 1.149683274416263 |
| PRIMARY_1.25 | C2 | R0 | 80 | ADEQUATE | +81.112% | +81.112% | [+78.551%, +84.678%] | 2347 | 9.405844206839868 | 0.4554176033171853 |
| PRIMARY_1.25 | C2 | R0 | 90 | ADEQUATE | +90.655% | +90.655% | [+88.801%, +93.240%] | 1127 | 8.77806701609324 | 0.3293926541715676 |
| PRIMARY_1.25 | C2 | R1 | 50 | ADEQUATE | +52.825% | +52.825% | [+50.444%, +56.773%] | 6050 | 12.072601771974455 | 1.2108107925940312 |
| PRIMARY_1.25 | C2 | R1 | 80 | ADEQUATE | +82.078% | +82.078% | [+79.453%, +86.057%] | 2221 | 8.935492345893545 | 0.4313155422552811 |
| PRIMARY_1.25 | C2 | R1 | 90 | ADEQUATE | +91.360% | +91.360% | [+89.499%, +93.899%] | 1044 | 8.38519174320314 | 0.3088693902990321 |
| PRIMARY_1.25 | C3 | R1 | 50 | ADEQUATE | +52.706% | +52.706% | [+50.377%, +56.524%] | 6086 | 11.837384238652758 | 1.1793279061589996 |
| PRIMARY_1.25 | C3 | R1 | 80 | ADEQUATE | +82.099% | +82.099% | [+79.403%, +86.011%] | 2241 | 8.516265513302931 | 0.4113549264880561 |
| PRIMARY_1.25 | C3 | R1 | 90 | ADEQUATE | +91.525% | +91.525% | [+89.738%, +93.921%] | 1046 | 8.161939256777448 | 0.29947949854303657 |
| PRIMARY_1.25 | C3 | R2 | 50 | ADEQUATE | +52.416% | +52.416% | [+50.003%, +56.525%] | 6132 | 11.838135108349679 | 1.1755521469770511 |
| PRIMARY_1.25 | C3 | R2 | 80 | ADEQUATE | +81.781% | +81.781% | [+79.104%, +85.710%] | 2279 | 8.898560420190208 | 0.43707689042498105 |
| PRIMARY_1.25 | C3 | R2 | 90 | ADEQUATE | +90.983% | +90.983% | [+89.186%, +93.522%] | 1103 | 8.618219001373806 | 0.3317459614596356 |
| PRIMARY_1.25 | C4 | REF | 50 | ADEQUATE | +52.499% | +52.499% | [+48.493%, +57.887%] | 7584 | 12.649560361121186 | 1.2537380590191578 |
| PRIMARY_1.25 | C4 | REF | 80 | ADEQUATE | +80.091% | +80.091% | [+75.397%, +85.894%] | 3190 | 9.661456278711487 | 0.4774854725918698 |
| PRIMARY_1.25 | C4 | REF | 90 | ADEQUATE | +89.186% | +89.186% | [+85.398%, +93.371%] | 1735 | 9.788040432259741 | 0.3702976697621329 |
| PRIMARY_1.25 | C4 | REF-ALL | 50 | ADEQUATE | +53.041% | +53.041% | [+49.144%, +58.497%] | 7485 | 12.538822533625364 | 1.115655043423022 |
| PRIMARY_1.25 | C4 | REF-ALL | 80 | ADEQUATE | +82.115% | +82.115% | [+77.331%, +88.068%] | 2859 | 9.621355390286118 | 0.41912665853290104 |
| PRIMARY_1.25 | C4 | REF-ALL | 90 | ADEQUATE | +91.186% | +91.186% | [+87.856%, +95.210%] | 1410 | 9.646316357413848 | 0.32075901684867214 |
| PRIMARY_0.75 | C1 | R0 | 50 | ADEQUATE | +51.229% | +51.229% | [+49.864%, +53.897%] | 4466 | 11.346691201655137 | 1.1389306401451076 |
| PRIMARY_0.75 | C1 | R0 | 80 | ADEQUATE | +80.334% | +80.334% | [+77.002%, +83.853%] | 1684 | 8.509230234583628 | 0.4384475801757074 |
| PRIMARY_0.75 | C1 | R0 | 90 | ADEQUATE | +89.718% | +89.718% | [+86.469%, +92.312%] | 852 | 7.296579135185614 | 0.30265378947880317 |
| PRIMARY_0.75 | C1 | REF | 50 | ADEQUATE | +52.336% | +52.336% | [+49.707%, +55.806%] | 4334 | 11.3696882706059 | 1.1879652827459624 |
| PRIMARY_0.75 | C1 | REF | 80 | ADEQUATE | +80.041% | +80.041% | [+75.531%, +84.398%] | 1721 | 8.285581161160067 | 0.4311571368977397 |
| PRIMARY_0.75 | C1 | REF | 90 | ADEQUATE | +89.291% | +89.291% | [+85.778%, +92.757%] | 893 | 7.40610026131217 | 0.3172658927944196 |
| PRIMARY_0.75 | C2 | R0 | 50 | ADEQUATE | +52.513% | +52.513% | [+50.138%, +54.905%] | 3215 | 10.648951381503554 | 1.1315322336093308 |
| PRIMARY_0.75 | C2 | R0 | 80 | ADEQUATE | +81.147% | +81.147% | [+77.638%, +84.186%] | 1177 | 7.939908912099526 | 0.43847557451448005 |
| PRIMARY_0.75 | C2 | R0 | 90 | ADEQUATE | +89.585% | +89.585% | [+86.394%, +92.237%] | 607 | 7.1371298192696955 | 0.3144846216221829 |
| PRIMARY_0.75 | C2 | R1 | 50 | ADEQUATE | +53.434% | +53.434% | [+50.849%, +56.244%] | 3149 | 10.715515962504197 | 1.1597735445916864 |
| PRIMARY_0.75 | C2 | R1 | 80 | ADEQUATE | +81.801% | +81.801% | [+78.010%, +85.305%] | 1144 | 7.8663572708599006 | 0.42934375757268806 |
| PRIMARY_0.75 | C2 | R1 | 90 | ADEQUATE | +90.614% | +90.614% | [+87.676%, +93.053%] | 559 | 6.87469925787364 | 0.2902334256113723 |
| PRIMARY_0.75 | C3 | R1 | 50 | ADEQUATE | +53.382% | +53.382% | [+50.577%, +56.261%] | 2379 | 10.726160321051767 | 1.1845929173953549 |
| PRIMARY_0.75 | C3 | R1 | 80 | ADEQUATE | +81.593% | +81.593% | [+76.842%, +85.683%] | 860 | 7.3506772573216566 | 0.4122136572290385 |
| PRIMARY_0.75 | C3 | R1 | 90 | ADEQUATE | +91.053% | +91.053% | [+86.952%, +93.971%] | 394 | 6.540691809272656 | 0.2781560932718281 |
| PRIMARY_0.75 | C3 | R2 | 50 | ADEQUATE | +53.158% | +53.158% | [+50.121%, +56.412%] | 2386 | 10.620620811209074 | 1.1555924764361423 |
| PRIMARY_0.75 | C3 | R2 | 80 | ADEQUATE | +81.935% | +81.935% | [+76.989%, +86.369%] | 840 | 7.48737124012059 | 0.40297772562200207 |
| PRIMARY_0.75 | C3 | R2 | 90 | ADEQUATE | +90.216% | +90.216% | [+86.066%, +93.487%] | 421 | 6.743730549462201 | 0.2918836576623605 |
| PRIMARY_0.75 | C4 | REF | 50 | ADEQUATE | +52.499% | +52.499% | [+48.394%, +57.800%] | 7584 | 12.649560361121186 | 1.2537380590191578 |
| PRIMARY_0.75 | C4 | REF | 80 | ADEQUATE | +80.091% | +80.091% | [+75.291%, +85.789%] | 3190 | 9.661456278711487 | 0.4774854725918698 |
| PRIMARY_0.75 | C4 | REF | 90 | ADEQUATE | +89.186% | +89.186% | [+85.441%, +93.397%] | 1735 | 9.788040432259741 | 0.3702976697621329 |
| PRIMARY_0.75 | C4 | REF-ALL | 50 | ADEQUATE | +53.041% | +53.041% | [+49.321%, +58.506%] | 7485 | 12.538822533625364 | 1.115655043423022 |
| PRIMARY_0.75 | C4 | REF-ALL | 80 | ADEQUATE | +82.115% | +82.115% | [+77.344%, +88.030%] | 2859 | 9.621355390286118 | 0.41912665853290104 |
| PRIMARY_0.75 | C4 | REF-ALL | 90 | ADEQUATE | +91.186% | +91.186% | [+87.661%, +95.188%] | 1410 | 9.646316357413848 | 0.32075901684867214 |
| DELAY5_1.00 | C1 | R0 | 50 | ADEQUATE | +51.711% | +51.711% | [+50.147%, +54.800%] | 5850 | 11.160145835050034 | 1.09885803410306 |
| DELAY5_1.00 | C1 | R0 | 80 | ADEQUATE | +80.992% | +80.992% | [+78.543%, +84.273%] | 2224 | 7.885708939653561 | 0.3985888817547723 |
| DELAY5_1.00 | C1 | R0 | 90 | ADEQUATE | +90.664% | +90.664% | [+88.728%, +92.990%] | 1067 | 6.790309227000691 | 0.28015848598524007 |
| DELAY5_1.00 | C1 | REF | 50 | ADEQUATE | +54.025% | +54.025% | [+51.103%, +58.365%] | 5574 | 11.079061884613603 | 1.1165262158053266 |
| DELAY5_1.00 | C1 | REF | 80 | ADEQUATE | +81.739% | +81.739% | [+78.013%, +86.361%] | 2152 | 7.947951454238873 | 0.4149886035097868 |
| DELAY5_1.00 | C1 | REF | 90 | ADEQUATE | +90.528% | +90.528% | [+87.599%, +93.855%] | 1103 | 6.921035761813684 | 0.2915990187787726 |
| DELAY5_1.00 | C2 | R0 | 50 | ADEQUATE | +52.041% | +52.041% | [+50.457%, +55.190%] | 5267 | 11.114079917767896 | 1.1112441494080072 |
| DELAY5_1.00 | C2 | R0 | 80 | ADEQUATE | +81.008% | +81.008% | [+78.629%, +84.273%] | 2003 | 7.753719039718777 | 0.39901281254301885 |
| DELAY5_1.00 | C2 | R0 | 90 | ADEQUATE | +90.549% | +90.549% | [+88.456%, +92.979%] | 981 | 6.760412997328531 | 0.28327591418728054 |
| DELAY5_1.00 | C2 | R1 | 50 | ADEQUATE | +52.959% | +52.959% | [+50.744%, +56.745%] | 5152 | 11.10598205270575 | 1.1297516360018376 |
| DELAY5_1.00 | C2 | R1 | 80 | ADEQUATE | +82.349% | +82.349% | [+79.635%, +86.059%] | 1889 | 7.671610286418804 | 0.3833861090955266 |
| DELAY5_1.00 | C2 | R1 | 90 | ADEQUATE | +91.507% | +91.507% | [+89.270%, +93.861%] | 891 | 6.937288968611809 | 0.2796200695947806 |
| DELAY5_1.00 | C3 | R1 | 50 | ADEQUATE | +52.641% | +52.641% | [+50.416%, +56.578%] | 5050 | 12.08717729670879 | 1.2259927090835752 |
| DELAY5_1.00 | C3 | R1 | 80 | ADEQUATE | +81.727% | +81.727% | [+78.916%, +85.622%] | 1832 | 8.707691627802438 | 0.4204557732339434 |
| DELAY5_1.00 | C3 | R1 | 90 | ADEQUATE | +91.037% | +91.037% | [+88.778%, +93.497%] | 866 | 8.711031644184883 | 0.322010968565074 |
| DELAY5_1.00 | C3 | R2 | 50 | ADEQUATE | +52.455% | +52.455% | [+50.309%, +56.146%] | 5080 | 12.122498088747642 | 1.2267402854838956 |
| DELAY5_1.00 | C3 | R2 | 80 | ADEQUATE | +81.118% | +81.118% | [+78.397%, +85.120%] | 1876 | 8.706583670964603 | 0.42649402047786994 |
| DELAY5_1.00 | C3 | R2 | 90 | ADEQUATE | +90.602% | +90.602% | [+88.533%, +93.233%] | 901 | 8.561172553125683 | 0.32579190801132735 |
| DELAY5_1.00 | C4 | REF | 50 | ADEQUATE | +52.426% | +52.426% | [+48.467%, +57.685%] | 7598 | 12.665024793061495 | 1.251048362620273 |
| DELAY5_1.00 | C4 | REF | 80 | ADEQUATE | +80.009% | +80.009% | [+75.241%, +85.671%] | 3201 | 9.763102593698278 | 0.4837356097714375 |
| DELAY5_1.00 | C4 | REF | 90 | ADEQUATE | +89.136% | +89.136% | [+85.491%, +93.341%] | 1743 | 9.266581247203874 | 0.3542494553216883 |
| DELAY5_1.00 | C4 | REF-ALL | 50 | ADEQUATE | +52.851% | +52.851% | [+49.032%, +58.377%] | 7515 | 12.566925112405597 | 1.1238923181051603 |
| DELAY5_1.00 | C4 | REF-ALL | 80 | ADEQUATE | +82.148% | +82.148% | [+77.393%, +88.163%] | 2853 | 9.495196119275539 | 0.4124143031500212 |
| DELAY5_1.00 | C4 | REF-ALL | 90 | ADEQUATE | +91.197% | +91.197% | [+87.686%, +95.257%] | 1407 | 9.546799843447223 | 0.3151093382178239 |

### Primary eight-cell P90 detail

| ID | Model | Side/horizon | Status | Inclusive | Strict | Exceedances | Mean exceedance bp |
|---|---|---|---|---|---|---|---|
| C1 | R0 | CCS_H120 | ADEQUATE | +89.220% | +89.220% | 161 | 10.459694934680181 |
| C1 | R0 | CCS_H15 | ADEQUATE | +89.529% | +89.529% | 153 | 4.754882679809047 |
| C1 | R0 | CCS_H30 | ADEQUATE | +90.057% | +90.057% | 143 | 7.848801277665112 |
| C1 | R0 | CCS_H60 | ADEQUATE | +88.547% | +88.547% | 165 | 8.969551588525006 |
| C1 | R0 | PCS_H120 | ADEQUATE | +90.848% | +90.848% | 129 | 10.4138851354267 |
| C1 | R0 | PCS_H15 | ADEQUATE | +92.511% | +92.511% | 104 | 5.841877754396945 |
| C1 | R0 | PCS_H30 | ADEQUATE | +92.854% | +92.854% | 101 | 6.630563431649125 |
| C1 | R0 | PCS_H60 | ADEQUATE | +91.900% | +91.900% | 105 | 8.27099938638551 |
| C1 | REF | CCS_H120 | ADEQUATE | +89.587% | +89.587% | 153 | 12.530784912019646 |
| C1 | REF | CCS_H15 | ADEQUATE | +91.186% | +91.186% | 127 | 5.710928955569679 |
| C1 | REF | CCS_H30 | ADEQUATE | +90.055% | +90.055% | 144 | 8.306564963836328 |
| C1 | REF | CCS_H60 | ADEQUATE | +90.702% | +90.702% | 135 | 9.823287968561178 |
| C1 | REF | PCS_H120 | ADEQUATE | +89.819% | +89.819% | 154 | 10.501389887470523 |
| C1 | REF | PCS_H15 | ADEQUATE | +91.679% | +91.679% | 123 | 6.170904662671404 |
| C1 | REF | PCS_H30 | ADEQUATE | +91.563% | +91.563% | 124 | 7.024237822095172 |
| C1 | REF | PCS_H60 | ADEQUATE | +90.296% | +90.296% | 138 | 7.743524602549797 |
| C2 | R0 | CCS_H120 | ADEQUATE | +88.739% | +88.739% | 152 | 10.11684341482829 |
| C2 | R0 | CCS_H15 | ADEQUATE | +90.050% | +90.050% | 133 | 4.636832809857998 |
| C2 | R0 | CCS_H30 | ADEQUATE | +89.806% | +89.806% | 131 | 7.754312634620031 |
| C2 | R0 | CCS_H60 | ADEQUATE | +88.436% | +88.436% | 151 | 9.493159157346222 |
| C2 | R0 | PCS_H120 | ADEQUATE | +91.219% | +91.219% | 115 | 11.469375763132224 |
| C2 | R0 | PCS_H15 | ADEQUATE | +91.830% | +91.830% | 97 | 5.897183516752462 |
| C2 | R0 | PCS_H30 | ADEQUATE | +92.111% | +92.111% | 94 | 6.548311314392741 |
| C2 | R0 | PCS_H60 | ADEQUATE | +92.573% | +92.573% | 89 | 8.403331865934245 |
| C2 | R1 | CCS_H120 | ADEQUATE | +88.500% | +88.500% | 156 | 8.886732184398081 |
| C2 | R1 | CCS_H15 | ADEQUATE | +90.428% | +90.428% | 128 | 4.718030913383135 |
| C2 | R1 | CCS_H30 | ADEQUATE | +90.489% | +90.489% | 122 | 8.252592564588571 |
| C2 | R1 | CCS_H60 | ADEQUATE | +90.001% | +90.001% | 136 | 9.208209375599326 |
| C2 | R1 | PCS_H120 | ADEQUATE | +91.757% | +91.757% | 109 | 8.941173034974504 |
| C2 | R1 | PCS_H15 | ADEQUATE | +93.511% | +93.511% | 76 | 5.720983558683661 |
| C2 | R1 | PCS_H30 | ADEQUATE | +93.931% | +93.931% | 72 | 8.472138160045443 |
| C2 | R1 | PCS_H60 | ADEQUATE | +93.563% | +93.563% | 78 | 6.178562994362735 |
| C3 | R1 | CCS_H120 | ADEQUATE | +88.129% | +88.129% | 147 | 9.033637718853086 |
| C3 | R1 | CCS_H15 | ADEQUATE | +90.312% | +90.312% | 122 | 4.557321555194308 |
| C3 | R1 | CCS_H30 | ADEQUATE | +91.081% | +91.081% | 112 | 8.34114088695599 |
| C3 | R1 | CCS_H60 | ADEQUATE | +89.467% | +89.467% | 130 | 9.027940037204024 |
| C3 | R1 | PCS_H120 | ADEQUATE | +90.274% | +90.274% | 112 | 15.252170919186309 |
| C3 | R1 | PCS_H15 | ADEQUATE | +92.887% | +92.887% | 80 | 10.612083698923577 |
| C3 | R1 | PCS_H30 | ADEQUATE | +93.108% | +93.108% | 74 | 14.780104163637313 |
| C3 | R1 | PCS_H60 | ADEQUATE | +91.676% | +91.676% | 86 | 11.652711555430013 |
| C3 | R2 | CCS_H120 | ADEQUATE | +88.821% | +88.821% | 138 | 9.022311003198181 |
| C3 | R2 | CCS_H15 | ADEQUATE | +90.109% | +90.109% | 125 | 4.989181483387913 |
| C3 | R2 | CCS_H30 | ADEQUATE | +90.495% | +90.495% | 118 | 7.753203525483678 |
| C3 | R2 | CCS_H60 | ADEQUATE | +89.213% | +89.213% | 131 | 9.427852287885917 |
| C3 | R2 | PCS_H120 | ADEQUATE | +89.419% | +89.419% | 118 | 14.691542400004288 |
| C3 | R2 | PCS_H15 | ADEQUATE | +92.407% | +92.407% | 87 | 10.514863730308937 |
| C3 | R2 | PCS_H30 | ADEQUATE | +92.033% | +92.033% | 86 | 13.05364881592852 |
| C3 | R2 | PCS_H60 | ADEQUATE | +89.905% | +89.905% | 105 | 11.894109110535979 |
| C4 | REF | CCS_H120 | ADEQUATE | +88.938% | +88.938% | 223 | 13.579709487759919 |
| C4 | REF | CCS_H15 | ADEQUATE | +89.385% | +89.385% | 210 | 6.725770835795155 |
| C4 | REF | CCS_H30 | ADEQUATE | +88.343% | +88.343% | 230 | 9.49005686803354 |
| C4 | REF | CCS_H60 | ADEQUATE | +89.633% | +89.633% | 209 | 10.963774489614453 |
| C4 | REF | PCS_H120 | ADEQUATE | +88.393% | +88.393% | 234 | 18.367943726276117 |
| C4 | REF | PCS_H15 | ADEQUATE | +89.931% | +89.931% | 203 | 10.627405872507193 |
| C4 | REF | PCS_H30 | ADEQUATE | +89.831% | +89.831% | 205 | 12.62544949447508 |
| C4 | REF | PCS_H60 | ADEQUATE | +89.033% | +89.033% | 221 | 15.145776311875878 |
| C4 | REF-ALL | CCS_H120 | ADEQUATE | +90.774% | +90.774% | 186 | 11.662772643847566 |
| C4 | REF-ALL | CCS_H15 | ADEQUATE | +91.071% | +91.071% | 176 | 6.715063651420751 |
| C4 | REF-ALL | CCS_H30 | ADEQUATE | +90.030% | +90.030% | 194 | 9.364354975432425 |
| C4 | REF-ALL | CCS_H60 | ADEQUATE | +90.079% | +90.079% | 200 | 10.004469516831543 |
| C4 | REF-ALL | PCS_H120 | ADEQUATE | +91.518% | +91.518% | 171 | 20.83819543899812 |
| C4 | REF-ALL | PCS_H15 | ADEQUATE | +91.455% | +91.455% | 172 | 9.989577246263348 |
| C4 | REF-ALL | PCS_H30 | ADEQUATE | +92.212% | +92.212% | 157 | 15.33167362949321 |
| C4 | REF-ALL | PCS_H60 | ADEQUATE | +92.348% | +92.348% | 154 | 19.033471584553045 |

### Directional separation at P90

Primary C1 R0 P90 directional agreement ranged from 49.1% to 51.7%. The pinball-loss gain does not establish useful side separation. Ranges span the four horizon-specific equal-date agreement scores. Tie counts are summed across these horizons. The archived directional table supplies P50, P80 and P90 counts and intervals separately.

| Condition | ID | Model | Agreement range | Ties |
|---|---|---|---|---|
| PRIMARY_1.00 | C1 | R0 | 49.1% to 51.7% | 0 |
| PRIMARY_1.00 | C1 | REF | 47.6% to 49.5% | 0 |
| PRIMARY_1.00 | C2 | R0 | 49.1% to 51.7% | 0 |
| PRIMARY_1.00 | C2 | R1 | 49.3% to 53.7% | 0 |
| PRIMARY_1.00 | C3 | R1 | 49.3% to 53.7% | 0 |
| PRIMARY_1.00 | C3 | R2 | 49.3% to 50.9% | 0 |
| PRIMARY_1.00 | C4 | REF | 47.6% to 49.5% | 0 |
| PRIMARY_1.00 | C4 | REF-ALL | 48.2% to 49.7% | 0 |
| PRIMARY_1.25 | C1 | R0 | 48.5% to 50.6% | 0 |
| PRIMARY_1.25 | C1 | REF | 47.6% to 49.5% | 0 |
| PRIMARY_1.25 | C2 | R0 | 48.5% to 50.6% | 0 |
| PRIMARY_1.25 | C2 | R1 | 48.1% to 53.2% | 0 |
| PRIMARY_1.25 | C3 | R1 | 48.1% to 53.2% | 0 |
| PRIMARY_1.25 | C3 | R2 | 47.3% to 49.1% | 0 |
| PRIMARY_1.25 | C4 | REF | 47.6% to 49.5% | 0 |
| PRIMARY_1.25 | C4 | REF-ALL | 48.2% to 49.7% | 0 |
| PRIMARY_0.75 | C1 | R0 | 46.4% to 49.4% | 0 |
| PRIMARY_0.75 | C1 | REF | 47.6% to 49.5% | 0 |
| PRIMARY_0.75 | C2 | R0 | 46.4% to 49.4% | 0 |
| PRIMARY_0.75 | C2 | R1 | 48.3% to 49.1% | 0 |
| PRIMARY_0.75 | C3 | R1 | 48.3% to 49.1% | 0 |
| PRIMARY_0.75 | C3 | R2 | 49.2% to 53.1% | 0 |
| PRIMARY_0.75 | C4 | REF | 47.6% to 49.5% | 0 |
| PRIMARY_0.75 | C4 | REF-ALL | 48.2% to 49.7% | 0 |
| DELAY5_1.00 | C1 | R0 | 50.1% to 50.7% | 0 |
| DELAY5_1.00 | C1 | REF | 46.8% to 49.0% | 0 |
| DELAY5_1.00 | C2 | R0 | 50.1% to 50.7% | 0 |
| DELAY5_1.00 | C2 | R1 | 49.5% to 52.5% | 0 |
| DELAY5_1.00 | C3 | R1 | 49.5% to 52.5% | 0 |
| DELAY5_1.00 | C3 | R2 | 50.4% to 51.5% | 0 |
| DELAY5_1.00 | C4 | REF | 46.8% to 49.0% | 0 |
| DELAY5_1.00 | C4 | REF-ALL | 48.0% to 50.0% | 0 |

## Chronological and opening-history stability

| Condition | ID | Period/cohort | Dates/clocks | Improvement |
|---|---|---|---|---|
| PRIMARY_1.00 | C1 | JUL_SEP/COMPLETE | 29/600 | +6.239% |
| PRIMARY_1.00 | C1 | JUL_SEP/INCOMPLETE | 23/423 | +7.076% |
| PRIMARY_1.00 | C1 | OCT_NOV/COMPLETE | 12/243 | +8.198% |
| PRIMARY_1.00 | C1 | OCT_NOV/INCOMPLETE | 12/269 | +8.462% |
| PRIMARY_1.00 | C2 | JUL_SEP/COMPLETE | 28/526 | -0.889% |
| PRIMARY_1.00 | C2 | JUL_SEP/INCOMPLETE | 22/377 | -0.969% |
| PRIMARY_1.00 | C2 | OCT_NOV/COMPLETE | 12/221 | +2.870% |
| PRIMARY_1.00 | C2 | OCT_NOV/INCOMPLETE | 12/253 | -0.088% |
| PRIMARY_1.00 | C3 | JUL_SEP/COMPLETE | 27/495 | +0.086% |
| PRIMARY_1.00 | C3 | JUL_SEP/INCOMPLETE | 22/381 | +1.040% |
| PRIMARY_1.00 | C3 | OCT_NOV/COMPLETE | 13/215 | -5.960% |
| PRIMARY_1.00 | C3 | OCT_NOV/INCOMPLETE | 13/261 | +2.297% |
| PRIMARY_1.00 | C4 | JUL_SEP/COMPLETE | 31/722 | -3.223% |
| PRIMARY_1.00 | C4 | JUL_SEP/INCOMPLETE | 23/552 | -2.553% |
| PRIMARY_1.00 | C4 | OCT_NOV/COMPLETE | 15/360 | -4.550% |
| PRIMARY_1.00 | C4 | OCT_NOV/INCOMPLETE | 15/360 | +0.074% |
| PRIMARY_1.25 | C1 | JUL_SEP/COMPLETE | 31/659 | +6.216% |
| PRIMARY_1.25 | C1 | JUL_SEP/INCOMPLETE | 23/492 | +7.674% |
| PRIMARY_1.25 | C1 | OCT_NOV/COMPLETE | 13/276 | +8.259% |
| PRIMARY_1.25 | C1 | OCT_NOV/INCOMPLETE | 13/290 | +5.990% |
| PRIMARY_1.25 | C2 | JUL_SEP/COMPLETE | 31/623 | -1.171% |
| PRIMARY_1.25 | C2 | JUL_SEP/INCOMPLETE | 23/463 | -1.600% |
| PRIMARY_1.25 | C2 | OCT_NOV/COMPLETE | 13/260 | -1.950% |
| PRIMARY_1.25 | C2 | OCT_NOV/INCOMPLETE | 13/278 | -0.658% |
| PRIMARY_1.25 | C3 | JUL_SEP/COMPLETE | 31/625 | -0.684% |
| PRIMARY_1.25 | C3 | JUL_SEP/INCOMPLETE | 23/462 | +0.567% |
| PRIMARY_1.25 | C3 | OCT_NOV/COMPLETE | 13/266 | -3.561% |
| PRIMARY_1.25 | C3 | OCT_NOV/INCOMPLETE | 13/279 | +2.897% |
| PRIMARY_1.25 | C4 | JUL_SEP/COMPLETE | 31/722 | -3.223% |
| PRIMARY_1.25 | C4 | JUL_SEP/INCOMPLETE | 23/552 | -2.553% |
| PRIMARY_1.25 | C4 | OCT_NOV/COMPLETE | 15/360 | -4.550% |
| PRIMARY_1.25 | C4 | OCT_NOV/INCOMPLETE | 15/360 | +0.074% |
| PRIMARY_0.75 | C1 | JUL_SEP/COMPLETE | 23/439 | +7.186% |
| PRIMARY_0.75 | C1 | JUL_SEP/INCOMPLETE | 15/283 | +1.667% |
| PRIMARY_0.75 | C1 | OCT_NOV/COMPLETE | 12/198 | +5.898% |
| PRIMARY_0.75 | C1 | OCT_NOV/INCOMPLETE | 12/256 | +7.202% |
| PRIMARY_0.75 | C2 | JUL_SEP/COMPLETE | 18/292 | -5.020% |
| PRIMARY_0.75 | C2 | JUL_SEP/INCOMPLETE | 14/214 | +1.041% |
| PRIMARY_0.75 | C2 | OCT_NOV/COMPLETE | 9/143 | +5.779% |
| PRIMARY_0.75 | C2 | OCT_NOV/INCOMPLETE | 12/212 | +0.163% |
| PRIMARY_0.75 | C3 | JUL_SEP/COMPLETE | 17/211 | +1.168% |
| PRIMARY_0.75 | C3 | JUL_SEP/INCOMPLETE | 12/156 | -2.025% |
| PRIMARY_0.75 | C3 | OCT_NOV/COMPLETE | 8/108 | -4.428% |
| PRIMARY_0.75 | C3 | OCT_NOV/INCOMPLETE | 11/174 | +0.803% |
| PRIMARY_0.75 | C4 | JUL_SEP/COMPLETE | 31/722 | -3.223% |
| PRIMARY_0.75 | C4 | JUL_SEP/INCOMPLETE | 23/552 | -2.553% |
| PRIMARY_0.75 | C4 | OCT_NOV/COMPLETE | 15/360 | -4.550% |
| PRIMARY_0.75 | C4 | OCT_NOV/INCOMPLETE | 15/360 | +0.074% |
| DELAY5_1.00 | C1 | JUL_SEP/COMPLETE | 29/600 | +6.896% |
| DELAY5_1.00 | C1 | JUL_SEP/INCOMPLETE | 23/421 | +8.527% |
| DELAY5_1.00 | C1 | OCT_NOV/COMPLETE | 12/241 | +9.796% |
| DELAY5_1.00 | C1 | OCT_NOV/INCOMPLETE | 12/268 | +8.981% |
| DELAY5_1.00 | C2 | JUL_SEP/COMPLETE | 28/533 | -1.111% |
| DELAY5_1.00 | C2 | JUL_SEP/INCOMPLETE | 22/373 | -3.343% |
| DELAY5_1.00 | C2 | OCT_NOV/COMPLETE | 12/224 | +1.843% |
| DELAY5_1.00 | C2 | OCT_NOV/INCOMPLETE | 12/254 | -1.130% |
| DELAY5_1.00 | C3 | JUL_SEP/COMPLETE | 27/505 | -0.004% |
| DELAY5_1.00 | C3 | JUL_SEP/INCOMPLETE | 22/383 | +3.157% |
| DELAY5_1.00 | C3 | OCT_NOV/COMPLETE | 13/216 | -4.520% |
| DELAY5_1.00 | C3 | OCT_NOV/INCOMPLETE | 13/260 | +2.033% |
| DELAY5_1.00 | C4 | JUL_SEP/COMPLETE | 31/722 | -3.461% |
| DELAY5_1.00 | C4 | JUL_SEP/INCOMPLETE | 23/552 | -2.563% |
| DELAY5_1.00 | C4 | OCT_NOV/COMPLETE | 15/360 | -4.678% |
| DELAY5_1.00 | C4 | OCT_NOV/INCOMPLETE | 15/360 | -0.496% |

The sealed report retains all incomplete-path bounds and every UNKNOWN/INELIGIBLE state. The archive also contains exact clock membership, period and month diagnostics, full calibration by side/horizon and separate OWN and SHARED availability under `_evidence/ir010-*.csv`.

## Execution, integrity and limitations

- Execution commit `b646078154b7105ea92f15d32f6073207ea2e7ac`, owner receipt SHA-256 `9e9081b51bca4016add62b10b1b238d6a7db7945d9bae6fa5f4313a53026fb23`, configuration SHA-256 `50310301ff3f57de6e7840e4f9de0aeed423b39b28fc42e58802a732844440d8`.

- Runtime 44:28.35, peak RSS 1,460,352 KiB. Native Ubuntu WSL2 ext4 with Landlock ABI 3 and seccomp. The kernel reported no-new-privileges and active seccomp filtering for both live worker roles. Matching selections reused both immutable censuses.

- Authenticated release and forecast artifacts checked 3,107,772 selected references and 925,134 quantile witnesses. The forecast/value chains and all four worker outputs reconcile with the canonical report. Exact clock membership reconciled with the outcome-free population counts. An independent aggregate-only check reproduced all verdicts and sensitivity labels.

- Native artifact seal SHA-256 `71971ce39c92a4f8f8a5ef70cb3f8985e16d7ef3dcf8d86c24fbac3b9e2c7c8f`, 4,167 files, 2,798,719,873 bytes. Prediction seal `2a83704639c27fa2c564fccf634062028db587faef1ab0e0561525b35fcccf17`. Report `559d1fe18e1324f586b71607ac1f161729f9b8fe1ff72ce6dc29ead75b400b79`.

- The separately verified Windows archive is `C:/Workspaces/sharedData/IRACS/archives/IR010-001-completed.zip` (392,228,325 bytes), SHA-256 `3bf12dceff42e2116dcf97c0bf5c6d3c3b93c380b87c6e5cb4ea869543db7aac`.

- Independent historical statistical recomputation remains unavailable. The reviewed oracle is synthetic-only and its safety gate was preserved. Artifact integrity, sealed evaluator output binding, support accounting and rank provenance passed. Historical predictions were not rerun.

- No ADR, NSLR, pricing, spread construction, trading decisions, strategy backtesting, protected data or parameter tuning.

## Review recommendation

Review R0’s result against the strength of the reference before considering further work. C4 favored REF-ALL descriptively, and no direct R0 versus REF-ALL comparison was registered. Inspect the frozen horizon, period and opening-history loss contributions to diagnose C2 and C3. No alternate comparator, parameter or production model was selected. The current evidence does not authorize IR011 or Package C.

### Full P90 direction/horizon diagnostics for every condition


| Condition | Comparison | Model | Side / horizon | Status | Inclusive | Strict | Exceedances | Mean exceedance (bp) |
|---|---|---|---|---|---:|---:|---:|---:|
| DELAY5_1.00 | C1 | R0 | CCS/H120 | ADEQUATE | 89.64% | 89.64% | 156 | 9.3914 |
| DELAY5_1.00 | C1 | R0 | CCS/H15 | ADEQUATE | 89.92% | 89.92% | 148 | 4.8337 |
| DELAY5_1.00 | C1 | R0 | CCS/H30 | ADEQUATE | 90.39% | 90.39% | 137 | 8.3078 |
| DELAY5_1.00 | C1 | R0 | CCS/H60 | ADEQUATE | 88.35% | 88.35% | 169 | 8.8529 |
| DELAY5_1.00 | C1 | R0 | PCS/H120 | ADEQUATE | 90.99% | 90.99% | 128 | 9.5035 |
| DELAY5_1.00 | C1 | R0 | PCS/H15 | ADEQUATE | 92.20% | 92.20% | 109 | 5.3601 |
| DELAY5_1.00 | C1 | R0 | PCS/H30 | ADEQUATE | 92.53% | 92.53% | 104 | 6.7163 |
| DELAY5_1.00 | C1 | R0 | PCS/H60 | ADEQUATE | 91.30% | 91.30% | 116 | 8.1580 |
| DELAY5_1.00 | C1 | REF | CCS/H120 | ADEQUATE | 89.40% | 89.40% | 154 | 12.4372 |
| DELAY5_1.00 | C1 | REF | CCS/H15 | ADEQUATE | 91.27% | 91.27% | 127 | 5.7520 |
| DELAY5_1.00 | C1 | REF | CCS/H30 | ADEQUATE | 89.38% | 89.38% | 152 | 8.2129 |
| DELAY5_1.00 | C1 | REF | CCS/H60 | ADEQUATE | 90.43% | 90.43% | 140 | 9.5726 |
| DELAY5_1.00 | C1 | REF | PCS/H120 | ADEQUATE | 89.86% | 89.86% | 150 | 10.3095 |
| DELAY5_1.00 | C1 | REF | PCS/H15 | ADEQUATE | 91.44% | 91.44% | 126 | 5.8590 |
| DELAY5_1.00 | C1 | REF | PCS/H30 | ADEQUATE | 91.52% | 91.52% | 124 | 7.3078 |
| DELAY5_1.00 | C1 | REF | PCS/H60 | ADEQUATE | 90.92% | 90.92% | 130 | 8.4205 |
| DELAY5_1.00 | C2 | R0 | CCS/H120 | ADEQUATE | 89.07% | 89.07% | 151 | 8.7599 |
| DELAY5_1.00 | C2 | R0 | CCS/H15 | ADEQUATE | 90.38% | 90.38% | 129 | 4.8650 |
| DELAY5_1.00 | C2 | R0 | CCS/H30 | ADEQUATE | 90.43% | 90.43% | 124 | 8.3968 |
| DELAY5_1.00 | C2 | R0 | CCS/H60 | ADEQUATE | 87.99% | 87.99% | 160 | 9.1675 |
| DELAY5_1.00 | C2 | R0 | PCS/H120 | ADEQUATE | 91.32% | 91.32% | 115 | 10.4029 |
| DELAY5_1.00 | C2 | R0 | PCS/H15 | ADEQUATE | 91.42% | 91.42% | 104 | 5.3939 |
| DELAY5_1.00 | C2 | R0 | PCS/H30 | ADEQUATE | 91.99% | 91.99% | 97 | 6.7585 |
| DELAY5_1.00 | C2 | R0 | PCS/H60 | ADEQUATE | 91.79% | 91.79% | 101 | 7.5550 |
| DELAY5_1.00 | C2 | R1 | CCS/H120 | ADEQUATE | 89.08% | 89.08% | 152 | 10.0784 |
| DELAY5_1.00 | C2 | R1 | CCS/H15 | ADEQUATE | 91.02% | 91.02% | 124 | 5.2442 |
| DELAY5_1.00 | C2 | R1 | CCS/H30 | ADEQUATE | 90.12% | 90.12% | 129 | 7.7880 |
| DELAY5_1.00 | C2 | R1 | CCS/H60 | ADEQUATE | 89.88% | 89.88% | 138 | 9.0792 |
| DELAY5_1.00 | C2 | R1 | PCS/H120 | ADEQUATE | 91.39% | 91.39% | 114 | 9.2951 |
| DELAY5_1.00 | C2 | R1 | PCS/H15 | ADEQUATE | 93.56% | 93.56% | 77 | 5.4099 |
| DELAY5_1.00 | C2 | R1 | PCS/H30 | ADEQUATE | 93.67% | 93.67% | 76 | 8.9699 |
| DELAY5_1.00 | C2 | R1 | PCS/H60 | ADEQUATE | 93.35% | 93.35% | 81 | 6.7742 |
| DELAY5_1.00 | C3 | R1 | CCS/H120 | ADEQUATE | 89.03% | 89.03% | 142 | 9.8283 |
| DELAY5_1.00 | C3 | R1 | CCS/H15 | ADEQUATE | 91.10% | 91.10% | 117 | 4.7779 |
| DELAY5_1.00 | C3 | R1 | CCS/H30 | ADEQUATE | 91.00% | 91.00% | 116 | 8.2379 |
| DELAY5_1.00 | C3 | R1 | CCS/H60 | ADEQUATE | 89.89% | 89.89% | 130 | 9.3238 |
| DELAY5_1.00 | C3 | R1 | PCS/H120 | ADEQUATE | 89.85% | 89.85% | 115 | 15.6682 |
| DELAY5_1.00 | C3 | R1 | PCS/H15 | ADEQUATE | 93.02% | 93.02% | 80 | 10.3243 |
| DELAY5_1.00 | C3 | R1 | PCS/H30 | ADEQUATE | 92.77% | 92.77% | 79 | 14.5785 |
| DELAY5_1.00 | C3 | R1 | PCS/H60 | ADEQUATE | 91.63% | 91.63% | 87 | 11.8738 |
| DELAY5_1.00 | C3 | R2 | CCS/H120 | ADEQUATE | 89.28% | 89.28% | 137 | 8.6778 |
| DELAY5_1.00 | C3 | R2 | CCS/H15 | ADEQUATE | 91.25% | 91.25% | 115 | 5.2668 |
| DELAY5_1.00 | C3 | R2 | CCS/H30 | ADEQUATE | 90.52% | 90.52% | 118 | 7.7477 |
| DELAY5_1.00 | C3 | R2 | CCS/H60 | ADEQUATE | 89.41% | 89.41% | 134 | 8.2623 |
| DELAY5_1.00 | C3 | R2 | PCS/H120 | ADEQUATE | 89.34% | 89.34% | 119 | 15.3559 |
| DELAY5_1.00 | C3 | R2 | PCS/H15 | ADEQUATE | 92.19% | 92.19% | 92 | 10.0180 |
| DELAY5_1.00 | C3 | R2 | PCS/H30 | ADEQUATE | 92.30% | 92.30% | 86 | 12.7527 |
| DELAY5_1.00 | C3 | R2 | PCS/H60 | ADEQUATE | 90.52% | 90.52% | 100 | 13.2678 |
| DELAY5_1.00 | C4 | REF | CCS/H120 | ADEQUATE | 88.99% | 88.99% | 222 | 13.4849 |
| DELAY5_1.00 | C4 | REF | CCS/H15 | ADEQUATE | 89.38% | 89.38% | 210 | 6.6179 |
| DELAY5_1.00 | C4 | REF | CCS/H30 | ADEQUATE | 88.19% | 88.19% | 233 | 9.5110 |
| DELAY5_1.00 | C4 | REF | CCS/H60 | ADEQUATE | 89.29% | 89.29% | 216 | 10.8691 |
| DELAY5_1.00 | C4 | REF | PCS/H120 | ADEQUATE | 88.44% | 88.44% | 233 | 18.4890 |
| DELAY5_1.00 | C4 | REF | PCS/H15 | ADEQUATE | 89.58% | 89.58% | 210 | 9.9181 |
| DELAY5_1.00 | C4 | REF | PCS/H30 | ADEQUATE | 89.63% | 89.63% | 209 | 12.5319 |
| DELAY5_1.00 | C4 | REF | PCS/H60 | ADEQUATE | 89.58% | 89.58% | 210 | 16.0014 |
| DELAY5_1.00 | C4 | REF-ALL | CCS/H120 | ADEQUATE | 90.82% | 90.82% | 185 | 12.1735 |
| DELAY5_1.00 | C4 | REF-ALL | CCS/H15 | ADEQUATE | 91.32% | 91.32% | 170 | 6.6292 |
| DELAY5_1.00 | C4 | REF-ALL | CCS/H30 | ADEQUATE | 90.18% | 90.18% | 191 | 8.9821 |
| DELAY5_1.00 | C4 | REF-ALL | CCS/H60 | ADEQUATE | 90.23% | 90.23% | 197 | 10.2814 |
| DELAY5_1.00 | C4 | REF-ALL | PCS/H120 | ADEQUATE | 91.42% | 91.42% | 173 | 20.5016 |
| DELAY5_1.00 | C4 | REF-ALL | PCS/H15 | ADEQUATE | 91.21% | 91.21% | 177 | 9.9804 |
| DELAY5_1.00 | C4 | REF-ALL | PCS/H30 | ADEQUATE | 92.10% | 92.10% | 159 | 15.4773 |
| DELAY5_1.00 | C4 | REF-ALL | PCS/H60 | ADEQUATE | 92.30% | 92.30% | 155 | 19.1245 |
| PRIMARY_0.75 | C1 | R0 | CCS/H120 | ADEQUATE | 87.23% | 87.23% | 135 | 11.0476 |
| PRIMARY_0.75 | C1 | R0 | CCS/H15 | ADEQUATE | 88.83% | 88.83% | 119 | 4.2956 |
| PRIMARY_0.75 | C1 | R0 | CCS/H30 | ADEQUATE | 88.95% | 88.95% | 117 | 7.5173 |
| PRIMARY_0.75 | C1 | R0 | CCS/H60 | ADEQUATE | 87.48% | 87.48% | 130 | 10.3887 |
| PRIMARY_0.75 | C1 | R0 | PCS/H120 | ADEQUATE | 89.78% | 89.78% | 109 | 9.1341 |
| PRIMARY_0.75 | C1 | R0 | PCS/H15 | ADEQUATE | 91.89% | 91.89% | 81 | 6.5711 |
| PRIMARY_0.75 | C1 | R0 | PCS/H30 | ADEQUATE | 91.73% | 91.73% | 81 | 6.8017 |
| PRIMARY_0.75 | C1 | R0 | PCS/H60 | ADEQUATE | 91.86% | 91.86% | 80 | 7.3039 |
| PRIMARY_0.75 | C1 | REF | CCS/H120 | ADEQUATE | 88.22% | 88.22% | 122 | 13.0553 |
| PRIMARY_0.75 | C1 | REF | CCS/H15 | ADEQUATE | 90.82% | 90.82% | 95 | 5.3246 |
| PRIMARY_0.75 | C1 | REF | CCS/H30 | ADEQUATE | 89.46% | 89.46% | 111 | 8.1443 |
| PRIMARY_0.75 | C1 | REF | CCS/H60 | ADEQUATE | 89.55% | 89.55% | 108 | 10.7901 |
| PRIMARY_0.75 | C1 | REF | PCS/H120 | ADEQUATE | 87.03% | 87.03% | 138 | 9.0452 |
| PRIMARY_0.75 | C1 | REF | PCS/H15 | ADEQUATE | 90.23% | 90.23% | 101 | 6.6588 |
| PRIMARY_0.75 | C1 | REF | PCS/H30 | ADEQUATE | 89.75% | 89.75% | 103 | 6.9235 |
| PRIMARY_0.75 | C1 | REF | PCS/H60 | ADEQUATE | 89.26% | 89.26% | 115 | 6.7379 |
| PRIMARY_0.75 | C2 | R0 | CCS/H120 | ADEQUATE | 87.72% | 87.72% | 91 | 12.1956 |
| PRIMARY_0.75 | C2 | R0 | CCS/H15 | ADEQUATE | 88.57% | 88.57% | 84 | 3.9585 |
| PRIMARY_0.75 | C2 | R0 | CCS/H30 | ADEQUATE | 89.48% | 89.48% | 80 | 6.9735 |
| PRIMARY_0.75 | C2 | R0 | CCS/H60 | ADEQUATE | 88.06% | 88.06% | 89 | 10.6100 |
| PRIMARY_0.75 | C2 | R0 | PCS/H120 | ADEQUATE | 89.24% | 89.24% | 81 | 9.2827 |
| PRIMARY_0.75 | C2 | R0 | PCS/H15 | ADEQUATE | 91.44% | 91.44% | 60 | 6.1780 |
| PRIMARY_0.75 | C2 | R0 | PCS/H30 | ADEQUATE | 90.84% | 90.84% | 62 | 6.2423 |
| PRIMARY_0.75 | C2 | R0 | PCS/H60 | ADEQUATE | 91.33% | 91.33% | 60 | 7.2276 |
| PRIMARY_0.75 | C2 | R1 | CCS/H120 | ADEQUATE | 87.50% | 87.50% | 92 | 10.6322 |
| PRIMARY_0.75 | C2 | R1 | CCS/H15 | ADEQUATE | 89.43% | 89.43% | 82 | 4.2652 |
| PRIMARY_0.75 | C2 | R1 | CCS/H30 | ADEQUATE | 90.23% | 90.23% | 76 | 7.3315 |
| PRIMARY_0.75 | C2 | R1 | CCS/H60 | ADEQUATE | 88.18% | 88.18% | 85 | 8.9331 |
| PRIMARY_0.75 | C2 | R1 | PCS/H120 | ADEQUATE | 91.46% | 91.46% | 69 | 8.6117 |
| PRIMARY_0.75 | C2 | R1 | PCS/H15 | ADEQUATE | 92.43% | 92.43% | 53 | 5.7697 |
| PRIMARY_0.75 | C2 | R1 | PCS/H30 | ADEQUATE | 92.63% | 92.63% | 50 | 8.6400 |
| PRIMARY_0.75 | C2 | R1 | PCS/H60 | ADEQUATE | 93.07% | 93.07% | 52 | 6.0201 |
| PRIMARY_0.75 | C3 | R1 | CCS/H120 | ADEQUATE | 88.98% | 88.98% | 63 | 9.8219 |
| PRIMARY_0.75 | C3 | R1 | CCS/H15 | ADEQUATE | 91.13% | 91.13% | 53 | 3.6075 |
| PRIMARY_0.75 | C3 | R1 | CCS/H30 | ADEQUATE | 91.68% | 91.68% | 49 | 6.6157 |
| PRIMARY_0.75 | C3 | R1 | CCS/H60 | ADEQUATE | 90.91% | 90.91% | 49 | 9.7532 |
| PRIMARY_0.75 | C3 | R1 | PCS/H120 | ADEQUATE | 90.66% | 90.66% | 56 | 10.1879 |
| PRIMARY_0.75 | C3 | R1 | PCS/H15 | ADEQUATE | 91.47% | 91.47% | 42 | 5.9709 |
| PRIMARY_0.75 | C3 | R1 | PCS/H30 | ADEQUATE | 91.88% | 91.88% | 40 | 9.4116 |
| PRIMARY_0.75 | C3 | R1 | PCS/H60 | ADEQUATE | 91.71% | 91.71% | 42 | 6.6617 |
| PRIMARY_0.75 | C3 | R2 | CCS/H120 | ADEQUATE | 89.44% | 89.44% | 60 | 9.5290 |
| PRIMARY_0.75 | C3 | R2 | CCS/H15 | ADEQUATE | 90.02% | 90.02% | 59 | 3.9582 |
| PRIMARY_0.75 | C3 | R2 | CCS/H30 | ADEQUATE | 91.65% | 91.65% | 48 | 6.3342 |
| PRIMARY_0.75 | C3 | R2 | CCS/H60 | ADEQUATE | 91.28% | 91.28% | 47 | 10.9140 |
| PRIMARY_0.75 | C3 | R2 | PCS/H120 | ADEQUATE | 89.63% | 89.63% | 58 | 8.3840 |
| PRIMARY_0.75 | C3 | R2 | PCS/H15 | ADEQUATE | 91.24% | 91.24% | 44 | 6.6034 |
| PRIMARY_0.75 | C3 | R2 | PCS/H30 | ADEQUATE | 90.54% | 90.54% | 47 | 8.4337 |
| PRIMARY_0.75 | C3 | R2 | PCS/H60 | ADEQUATE | 87.93% | 87.93% | 58 | 6.6392 |
| PRIMARY_0.75 | C4 | REF | CCS/H120 | ADEQUATE | 88.94% | 88.94% | 223 | 13.5797 |
| PRIMARY_0.75 | C4 | REF | CCS/H15 | ADEQUATE | 89.38% | 89.38% | 210 | 6.7258 |
| PRIMARY_0.75 | C4 | REF | CCS/H30 | ADEQUATE | 88.34% | 88.34% | 230 | 9.4901 |
| PRIMARY_0.75 | C4 | REF | CCS/H60 | ADEQUATE | 89.63% | 89.63% | 209 | 10.9638 |
| PRIMARY_0.75 | C4 | REF | PCS/H120 | ADEQUATE | 88.39% | 88.39% | 234 | 18.3679 |
| PRIMARY_0.75 | C4 | REF | PCS/H15 | ADEQUATE | 89.93% | 89.93% | 203 | 10.6274 |
| PRIMARY_0.75 | C4 | REF | PCS/H30 | ADEQUATE | 89.83% | 89.83% | 205 | 12.6254 |
| PRIMARY_0.75 | C4 | REF | PCS/H60 | ADEQUATE | 89.03% | 89.03% | 221 | 15.1458 |
| PRIMARY_0.75 | C4 | REF-ALL | CCS/H120 | ADEQUATE | 90.77% | 90.77% | 186 | 11.6628 |
| PRIMARY_0.75 | C4 | REF-ALL | CCS/H15 | ADEQUATE | 91.07% | 91.07% | 176 | 6.7151 |
| PRIMARY_0.75 | C4 | REF-ALL | CCS/H30 | ADEQUATE | 90.03% | 90.03% | 194 | 9.3644 |
| PRIMARY_0.75 | C4 | REF-ALL | CCS/H60 | ADEQUATE | 90.08% | 90.08% | 200 | 10.0045 |
| PRIMARY_0.75 | C4 | REF-ALL | PCS/H120 | ADEQUATE | 91.52% | 91.52% | 171 | 20.8382 |
| PRIMARY_0.75 | C4 | REF-ALL | PCS/H15 | ADEQUATE | 91.45% | 91.45% | 172 | 9.9896 |
| PRIMARY_0.75 | C4 | REF-ALL | PCS/H30 | ADEQUATE | 92.21% | 92.21% | 157 | 15.3317 |
| PRIMARY_0.75 | C4 | REF-ALL | PCS/H60 | ADEQUATE | 92.35% | 92.35% | 154 | 19.0335 |
| PRIMARY_1.00 | C1 | R0 | CCS/H120 | ADEQUATE | 89.22% | 89.22% | 161 | 10.4597 |
| PRIMARY_1.00 | C1 | R0 | CCS/H15 | ADEQUATE | 89.53% | 89.53% | 153 | 4.7549 |
| PRIMARY_1.00 | C1 | R0 | CCS/H30 | ADEQUATE | 90.06% | 90.06% | 143 | 7.8488 |
| PRIMARY_1.00 | C1 | R0 | CCS/H60 | ADEQUATE | 88.55% | 88.55% | 165 | 8.9696 |
| PRIMARY_1.00 | C1 | R0 | PCS/H120 | ADEQUATE | 90.85% | 90.85% | 129 | 10.4139 |
| PRIMARY_1.00 | C1 | R0 | PCS/H15 | ADEQUATE | 92.51% | 92.51% | 104 | 5.8419 |
| PRIMARY_1.00 | C1 | R0 | PCS/H30 | ADEQUATE | 92.85% | 92.85% | 101 | 6.6306 |
| PRIMARY_1.00 | C1 | R0 | PCS/H60 | ADEQUATE | 91.90% | 91.90% | 105 | 8.2710 |
| PRIMARY_1.00 | C1 | REF | CCS/H120 | ADEQUATE | 89.59% | 89.59% | 153 | 12.5308 |
| PRIMARY_1.00 | C1 | REF | CCS/H15 | ADEQUATE | 91.19% | 91.19% | 127 | 5.7109 |
| PRIMARY_1.00 | C1 | REF | CCS/H30 | ADEQUATE | 90.05% | 90.05% | 144 | 8.3066 |
| PRIMARY_1.00 | C1 | REF | CCS/H60 | ADEQUATE | 90.70% | 90.70% | 135 | 9.8233 |
| PRIMARY_1.00 | C1 | REF | PCS/H120 | ADEQUATE | 89.82% | 89.82% | 154 | 10.5014 |
| PRIMARY_1.00 | C1 | REF | PCS/H15 | ADEQUATE | 91.68% | 91.68% | 123 | 6.1709 |
| PRIMARY_1.00 | C1 | REF | PCS/H30 | ADEQUATE | 91.56% | 91.56% | 124 | 7.0242 |
| PRIMARY_1.00 | C1 | REF | PCS/H60 | ADEQUATE | 90.30% | 90.30% | 138 | 7.7435 |
| PRIMARY_1.00 | C2 | R0 | CCS/H120 | ADEQUATE | 88.74% | 88.74% | 152 | 10.1168 |
| PRIMARY_1.00 | C2 | R0 | CCS/H15 | ADEQUATE | 90.05% | 90.05% | 133 | 4.6368 |
| PRIMARY_1.00 | C2 | R0 | CCS/H30 | ADEQUATE | 89.81% | 89.81% | 131 | 7.7543 |
| PRIMARY_1.00 | C2 | R0 | CCS/H60 | ADEQUATE | 88.44% | 88.44% | 151 | 9.4932 |
| PRIMARY_1.00 | C2 | R0 | PCS/H120 | ADEQUATE | 91.22% | 91.22% | 115 | 11.4694 |
| PRIMARY_1.00 | C2 | R0 | PCS/H15 | ADEQUATE | 91.83% | 91.83% | 97 | 5.8972 |
| PRIMARY_1.00 | C2 | R0 | PCS/H30 | ADEQUATE | 92.11% | 92.11% | 94 | 6.5483 |
| PRIMARY_1.00 | C2 | R0 | PCS/H60 | ADEQUATE | 92.57% | 92.57% | 89 | 8.4033 |
| PRIMARY_1.00 | C2 | R1 | CCS/H120 | ADEQUATE | 88.50% | 88.50% | 156 | 8.8867 |
| PRIMARY_1.00 | C2 | R1 | CCS/H15 | ADEQUATE | 90.43% | 90.43% | 128 | 4.7180 |
| PRIMARY_1.00 | C2 | R1 | CCS/H30 | ADEQUATE | 90.49% | 90.49% | 122 | 8.2526 |
| PRIMARY_1.00 | C2 | R1 | CCS/H60 | ADEQUATE | 90.00% | 90.00% | 136 | 9.2082 |
| PRIMARY_1.00 | C2 | R1 | PCS/H120 | ADEQUATE | 91.76% | 91.76% | 109 | 8.9412 |
| PRIMARY_1.00 | C2 | R1 | PCS/H15 | ADEQUATE | 93.51% | 93.51% | 76 | 5.7210 |
| PRIMARY_1.00 | C2 | R1 | PCS/H30 | ADEQUATE | 93.93% | 93.93% | 72 | 8.4721 |
| PRIMARY_1.00 | C2 | R1 | PCS/H60 | ADEQUATE | 93.56% | 93.56% | 78 | 6.1786 |
| PRIMARY_1.00 | C3 | R1 | CCS/H120 | ADEQUATE | 88.13% | 88.13% | 147 | 9.0336 |
| PRIMARY_1.00 | C3 | R1 | CCS/H15 | ADEQUATE | 90.31% | 90.31% | 122 | 4.5573 |
| PRIMARY_1.00 | C3 | R1 | CCS/H30 | ADEQUATE | 91.08% | 91.08% | 112 | 8.3411 |
| PRIMARY_1.00 | C3 | R1 | CCS/H60 | ADEQUATE | 89.47% | 89.47% | 130 | 9.0279 |
| PRIMARY_1.00 | C3 | R1 | PCS/H120 | ADEQUATE | 90.27% | 90.27% | 112 | 15.2522 |
| PRIMARY_1.00 | C3 | R1 | PCS/H15 | ADEQUATE | 92.89% | 92.89% | 80 | 10.6121 |
| PRIMARY_1.00 | C3 | R1 | PCS/H30 | ADEQUATE | 93.11% | 93.11% | 74 | 14.7801 |
| PRIMARY_1.00 | C3 | R1 | PCS/H60 | ADEQUATE | 91.68% | 91.68% | 86 | 11.6527 |
| PRIMARY_1.00 | C3 | R2 | CCS/H120 | ADEQUATE | 88.82% | 88.82% | 138 | 9.0223 |
| PRIMARY_1.00 | C3 | R2 | CCS/H15 | ADEQUATE | 90.11% | 90.11% | 125 | 4.9892 |
| PRIMARY_1.00 | C3 | R2 | CCS/H30 | ADEQUATE | 90.49% | 90.49% | 118 | 7.7532 |
| PRIMARY_1.00 | C3 | R2 | CCS/H60 | ADEQUATE | 89.21% | 89.21% | 131 | 9.4279 |
| PRIMARY_1.00 | C3 | R2 | PCS/H120 | ADEQUATE | 89.42% | 89.42% | 118 | 14.6915 |
| PRIMARY_1.00 | C3 | R2 | PCS/H15 | ADEQUATE | 92.41% | 92.41% | 87 | 10.5149 |
| PRIMARY_1.00 | C3 | R2 | PCS/H30 | ADEQUATE | 92.03% | 92.03% | 86 | 13.0536 |
| PRIMARY_1.00 | C3 | R2 | PCS/H60 | ADEQUATE | 89.90% | 89.90% | 105 | 11.8941 |
| PRIMARY_1.00 | C4 | REF | CCS/H120 | ADEQUATE | 88.94% | 88.94% | 223 | 13.5797 |
| PRIMARY_1.00 | C4 | REF | CCS/H15 | ADEQUATE | 89.38% | 89.38% | 210 | 6.7258 |
| PRIMARY_1.00 | C4 | REF | CCS/H30 | ADEQUATE | 88.34% | 88.34% | 230 | 9.4901 |
| PRIMARY_1.00 | C4 | REF | CCS/H60 | ADEQUATE | 89.63% | 89.63% | 209 | 10.9638 |
| PRIMARY_1.00 | C4 | REF | PCS/H120 | ADEQUATE | 88.39% | 88.39% | 234 | 18.3679 |
| PRIMARY_1.00 | C4 | REF | PCS/H15 | ADEQUATE | 89.93% | 89.93% | 203 | 10.6274 |
| PRIMARY_1.00 | C4 | REF | PCS/H30 | ADEQUATE | 89.83% | 89.83% | 205 | 12.6254 |
| PRIMARY_1.00 | C4 | REF | PCS/H60 | ADEQUATE | 89.03% | 89.03% | 221 | 15.1458 |
| PRIMARY_1.00 | C4 | REF-ALL | CCS/H120 | ADEQUATE | 90.77% | 90.77% | 186 | 11.6628 |
| PRIMARY_1.00 | C4 | REF-ALL | CCS/H15 | ADEQUATE | 91.07% | 91.07% | 176 | 6.7151 |
| PRIMARY_1.00 | C4 | REF-ALL | CCS/H30 | ADEQUATE | 90.03% | 90.03% | 194 | 9.3644 |
| PRIMARY_1.00 | C4 | REF-ALL | CCS/H60 | ADEQUATE | 90.08% | 90.08% | 200 | 10.0045 |
| PRIMARY_1.00 | C4 | REF-ALL | PCS/H120 | ADEQUATE | 91.52% | 91.52% | 171 | 20.8382 |
| PRIMARY_1.00 | C4 | REF-ALL | PCS/H15 | ADEQUATE | 91.45% | 91.45% | 172 | 9.9896 |
| PRIMARY_1.00 | C4 | REF-ALL | PCS/H30 | ADEQUATE | 92.21% | 92.21% | 157 | 15.3317 |
| PRIMARY_1.00 | C4 | REF-ALL | PCS/H60 | ADEQUATE | 92.35% | 92.35% | 154 | 19.0335 |
| PRIMARY_1.25 | C1 | R0 | CCS/H120 | ADEQUATE | 89.48% | 89.48% | 177 | 10.1191 |
| PRIMARY_1.25 | C1 | R0 | CCS/H15 | ADEQUATE | 89.64% | 89.64% | 170 | 4.8282 |
| PRIMARY_1.25 | C1 | R0 | CCS/H30 | ADEQUATE | 89.49% | 89.49% | 168 | 7.6929 |
| PRIMARY_1.25 | C1 | R0 | CCS/H60 | ADEQUATE | 89.04% | 89.04% | 181 | 9.2713 |
| PRIMARY_1.25 | C1 | R0 | PCS/H120 | ADEQUATE | 90.83% | 90.83% | 145 | 15.6184 |
| PRIMARY_1.25 | C1 | R0 | PCS/H15 | ADEQUATE | 92.82% | 92.82% | 116 | 9.4424 |
| PRIMARY_1.25 | C1 | R0 | PCS/H30 | ADEQUATE | 92.90% | 92.90% | 113 | 11.4091 |
| PRIMARY_1.25 | C1 | R0 | PCS/H60 | ADEQUATE | 91.93% | 91.93% | 124 | 12.9943 |
| PRIMARY_1.25 | C1 | REF | CCS/H120 | ADEQUATE | 89.66% | 89.66% | 173 | 11.5754 |
| PRIMARY_1.25 | C1 | REF | CCS/H15 | ADEQUATE | 90.81% | 90.81% | 148 | 6.2240 |
| PRIMARY_1.25 | C1 | REF | CCS/H30 | ADEQUATE | 89.68% | 89.68% | 167 | 8.2870 |
| PRIMARY_1.25 | C1 | REF | CCS/H60 | ADEQUATE | 90.59% | 90.59% | 157 | 9.3131 |
| PRIMARY_1.25 | C1 | REF | PCS/H120 | ADEQUATE | 89.79% | 89.79% | 166 | 16.0424 |
| PRIMARY_1.25 | C1 | REF | PCS/H15 | ADEQUATE | 91.51% | 91.51% | 139 | 10.0494 |
| PRIMARY_1.25 | C1 | REF | PCS/H30 | ADEQUATE | 91.11% | 91.11% | 143 | 11.3960 |
| PRIMARY_1.25 | C1 | REF | PCS/H60 | ADEQUATE | 90.41% | 90.41% | 153 | 12.4693 |
| PRIMARY_1.25 | C2 | R0 | CCS/H120 | ADEQUATE | 89.39% | 89.39% | 169 | 9.7474 |
| PRIMARY_1.25 | C2 | R0 | CCS/H15 | ADEQUATE | 89.67% | 89.67% | 158 | 4.7807 |
| PRIMARY_1.25 | C2 | R0 | CCS/H30 | ADEQUATE | 89.58% | 89.58% | 156 | 7.7866 |
| PRIMARY_1.25 | C2 | R0 | CCS/H60 | ADEQUATE | 88.94% | 88.94% | 172 | 9.4963 |
| PRIMARY_1.25 | C2 | R0 | PCS/H120 | ADEQUATE | 90.71% | 90.71% | 137 | 16.1633 |
| PRIMARY_1.25 | C2 | R0 | PCS/H15 | ADEQUATE | 92.50% | 92.50% | 111 | 9.3403 |
| PRIMARY_1.25 | C2 | R0 | PCS/H30 | ADEQUATE | 92.63% | 92.63% | 108 | 11.3453 |
| PRIMARY_1.25 | C2 | R0 | PCS/H60 | ADEQUATE | 91.81% | 91.81% | 116 | 13.4122 |
| PRIMARY_1.25 | C2 | R1 | CCS/H120 | ADEQUATE | 89.19% | 89.19% | 173 | 8.4994 |
| PRIMARY_1.25 | C2 | R1 | CCS/H15 | ADEQUATE | 89.80% | 89.80% | 156 | 5.0787 |
| PRIMARY_1.25 | C2 | R1 | CCS/H30 | ADEQUATE | 90.64% | 90.64% | 141 | 8.5824 |
| PRIMARY_1.25 | C2 | R1 | CCS/H60 | ADEQUATE | 89.91% | 89.91% | 161 | 8.3414 |
| PRIMARY_1.25 | C2 | R1 | PCS/H120 | ADEQUATE | 91.44% | 91.44% | 127 | 13.9150 |
| PRIMARY_1.25 | C2 | R1 | PCS/H15 | ADEQUATE | 93.67% | 93.67% | 95 | 8.4216 |
| PRIMARY_1.25 | C2 | R1 | PCS/H30 | ADEQUATE | 93.51% | 93.51% | 90 | 12.5797 |
| PRIMARY_1.25 | C2 | R1 | PCS/H60 | ADEQUATE | 92.71% | 92.71% | 101 | 11.6552 |
| PRIMARY_1.25 | C3 | R1 | CCS/H120 | ADEQUATE | 89.09% | 89.09% | 172 | 8.2070 |
| PRIMARY_1.25 | C3 | R1 | CCS/H15 | ADEQUATE | 89.88% | 89.88% | 157 | 4.9772 |
| PRIMARY_1.25 | C3 | R1 | CCS/H30 | ADEQUATE | 90.82% | 90.82% | 140 | 8.5380 |
| PRIMARY_1.25 | C3 | R1 | CCS/H60 | ADEQUATE | 89.64% | 89.64% | 163 | 8.5387 |
| PRIMARY_1.25 | C3 | R1 | PCS/H120 | ADEQUATE | 91.63% | 91.63% | 130 | 14.1791 |
| PRIMARY_1.25 | C3 | R1 | PCS/H15 | ADEQUATE | 94.06% | 94.06% | 93 | 8.6400 |
| PRIMARY_1.25 | C3 | R1 | PCS/H30 | ADEQUATE | 93.96% | 93.96% | 89 | 12.5344 |
| PRIMARY_1.25 | C3 | R1 | PCS/H60 | ADEQUATE | 93.12% | 93.12% | 102 | 11.4566 |
| PRIMARY_1.25 | C3 | R2 | CCS/H120 | ADEQUATE | 89.68% | 89.68% | 162 | 8.4885 |
| PRIMARY_1.25 | C3 | R2 | CCS/H15 | ADEQUATE | 90.25% | 90.25% | 153 | 5.5909 |
| PRIMARY_1.25 | C3 | R2 | CCS/H30 | ADEQUATE | 90.51% | 90.51% | 146 | 7.6124 |
| PRIMARY_1.25 | C3 | R2 | CCS/H60 | ADEQUATE | 89.63% | 89.63% | 162 | 8.7002 |
| PRIMARY_1.25 | C3 | R2 | PCS/H120 | ADEQUATE | 90.53% | 90.53% | 144 | 13.6719 |
| PRIMARY_1.25 | C3 | R2 | PCS/H15 | ADEQUATE | 93.12% | 93.12% | 104 | 8.6338 |
| PRIMARY_1.25 | C3 | R2 | PCS/H30 | ADEQUATE | 93.03% | 93.03% | 102 | 12.3407 |
| PRIMARY_1.25 | C3 | R2 | PCS/H60 | ADEQUATE | 91.12% | 91.12% | 130 | 11.6903 |
| PRIMARY_1.25 | C4 | REF | CCS/H120 | ADEQUATE | 88.94% | 88.94% | 223 | 13.5797 |
| PRIMARY_1.25 | C4 | REF | CCS/H15 | ADEQUATE | 89.38% | 89.38% | 210 | 6.7258 |
| PRIMARY_1.25 | C4 | REF | CCS/H30 | ADEQUATE | 88.34% | 88.34% | 230 | 9.4901 |
| PRIMARY_1.25 | C4 | REF | CCS/H60 | ADEQUATE | 89.63% | 89.63% | 209 | 10.9638 |
| PRIMARY_1.25 | C4 | REF | PCS/H120 | ADEQUATE | 88.39% | 88.39% | 234 | 18.3679 |
| PRIMARY_1.25 | C4 | REF | PCS/H15 | ADEQUATE | 89.93% | 89.93% | 203 | 10.6274 |
| PRIMARY_1.25 | C4 | REF | PCS/H30 | ADEQUATE | 89.83% | 89.83% | 205 | 12.6254 |
| PRIMARY_1.25 | C4 | REF | PCS/H60 | ADEQUATE | 89.03% | 89.03% | 221 | 15.1458 |
| PRIMARY_1.25 | C4 | REF-ALL | CCS/H120 | ADEQUATE | 90.77% | 90.77% | 186 | 11.6628 |
| PRIMARY_1.25 | C4 | REF-ALL | CCS/H15 | ADEQUATE | 91.07% | 91.07% | 176 | 6.7151 |
| PRIMARY_1.25 | C4 | REF-ALL | CCS/H30 | ADEQUATE | 90.03% | 90.03% | 194 | 9.3644 |
| PRIMARY_1.25 | C4 | REF-ALL | CCS/H60 | ADEQUATE | 90.08% | 90.08% | 200 | 10.0045 |
| PRIMARY_1.25 | C4 | REF-ALL | PCS/H120 | ADEQUATE | 91.52% | 91.52% | 171 | 20.8382 |
| PRIMARY_1.25 | C4 | REF-ALL | PCS/H15 | ADEQUATE | 91.45% | 91.45% | 172 | 9.9896 |
| PRIMARY_1.25 | C4 | REF-ALL | PCS/H30 | ADEQUATE | 92.21% | 92.21% | 157 | 15.3317 |
| PRIMARY_1.25 | C4 | REF-ALL | PCS/H60 | ADEQUATE | 92.35% | 92.35% | 154 | 19.0335 |
