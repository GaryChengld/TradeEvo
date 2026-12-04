# M014 / E021 Phase 1: outcome-free coverage of the fixed opening range

Git HEAD `431a1b86fb54c9960614862928675d39af1a1b53`; working tree: uncommitted changes (scripts not committed in Phase 1 by the user's instruction).

- `e021-coverage.py` sha256 `de0d1ad667d172bf577da146a4bb947293e14bf1363febbd926032cd7b874d56`
- `e021-coverage-check.py` sha256 `0cc7da85890e1a0cbd4c73b04fa247dc0398ae27f5bbc8f8c81a36d4a57fa513`
- input `coverage-input.json` sha256 `00bb3ea8261d84b4bfea12c8a16d1a3640eaccea2704b64061cca393551ab653`
- input `coverage-check.json` sha256 `613de47287114fd3bd3353a07c9c3dad79bc74321167ebe962ea3483b70c9404`
- raw files: 148, overall sha256 `90076494fa782c314d26a226cb68443f344929e21af3e08f13fa78422fefdbb2`; read dates 2026-04-01 .. 2026-11-24

No P&L, exit, strike or M/L label was read; no bar after 09:55 and no trace step after the entry was used.

## Acceptance criteria (fixed before the count)

| # | result | detail |
|---|---|---|
| A1 | PASS | {"files": 148, "without0930": 77, "with0930": 71, "noBarAfter0955": true, "independentCount": "agrees"} |
| A2 | PASS | {"development": "69 of 69 (need 56)", "reference": "42 of 42 (need 34)"} |
| A3 | PASS | {"development": 18, "reference": 6, "combined": 24} |
| A4 | PASS | {"blockedVwapAgree": 15} |
| A5 | PASS | {"blocked": 24, "covered": 111} |

**Overall: ALL PASS**

## Scope

- files 148 (D013a scope); valid days 146 (v3 scope); without a 09:30 bar 77, with 71
- excluded from the v3 scope: [{"date": "2026-04-01", "reason": "other_indexes_history: duplicate or out-of-order time at index 6 (09:10)"}, {"date": "2026-04-02", "reason": "other_indexes_history: duplicate or out-of-order time at index 3 (09:00)"}]

## Days by range status

- files (148, D013a scope): {"development": {"total": 97, "FULL": 46, "SHORT": 51}, "reference": {"total": 51, "FULL": 25, "SHORT": 26}, "combined": {"total": 148, "FULL": 71, "SHORT": 77}}
- valid days (146, v3 scope): {"development": {"total": 95, "FULL": 46, "SHORT": 49}, "reference": {"total": 51, "FULL": 25, "SHORT": 26}, "combined": {"total": 146, "FULL": 71, "SHORT": 75}}

## v3 entries

- development: {"entries": 69, "covered": 69, "coveredByType": {"SHORT": 36, "FULL": 33}, "unknownByReason": {}}
- reference: {"entries": 42, "covered": 42, "coveredByType": {"SHORT": 23, "FULL": 19}, "unknownByReason": {}}
- combined: {"entries": 111, "covered": 111, "coveredByType": {"SHORT": 59, "FULL": 52}, "unknownByReason": {}}

## Blocked entries

- development: {"blocked": 18, "shareOfCovered": "0.2609", "byType": {"FULL": {"covered": 33, "blocked": 10, "blockedVwapAgree": 7}, "SHORT": {"covered": 36, "blocked": 8, "blockedVwapAgree": 4}}, "bySide": {"CALL": {"covered": 34, "blocked": 12}, "PUT": {"covered": 35, "blocked": 6}}, "byTimeBucket": {"10:00": 5, "10:05-10:55": 5, "11:00+": 8}, "entryTimes": {"10:00": 5, "10:05": 3, "10:20": 1, "10:45": 1, "11:05": 1, "11:15": 1, "12:25": 1, "12:30": 1, "12:40": 1, "12:55": 1, "13:05": 1, "14:10": 1}, "at1000": 5, "vwapAgree": {"False": 7, "True": 11}}
- reference: {"blocked": 6, "shareOfCovered": "0.1429", "byType": {"FULL": {"covered": 19, "blocked": 1, "blockedVwapAgree": 0}, "SHORT": {"covered": 23, "blocked": 5, "blockedVwapAgree": 4}}, "bySide": {"CALL": {"covered": 15, "blocked": 3}, "PUT": {"covered": 27, "blocked": 3}}, "byTimeBucket": {"10:00": 2, "11:00+": 2, "10:05-10:55": 2}, "entryTimes": {"10:00": 2, "10:25": 1, "10:45": 1, "11:05": 1, "12:30": 1}, "at1000": 2, "vwapAgree": {"True": 4, "False": 2}}
- combined: {"blocked": 24, "shareOfCovered": "0.2162", "byType": {"FULL": {"covered": 52, "blocked": 11, "blockedVwapAgree": 7}, "SHORT": {"covered": 59, "blocked": 13, "blockedVwapAgree": 8}}, "bySide": {"CALL": {"covered": 49, "blocked": 15}, "PUT": {"covered": 62, "blocked": 9}}, "byTimeBucket": {"10:00": 7, "10:05-10:55": 7, "11:00+": 10}, "entryTimes": {"10:00": 7, "10:05": 3, "10:20": 1, "10:25": 1, "10:45": 2, "11:05": 2, "11:15": 1, "12:25": 1, "12:30": 2, "12:40": 1, "12:55": 1, "13:05": 1, "14:10": 1}, "at1000": 7, "vwapAgree": {"False": 9, "True": 15}}

## Position of covered entries

- development: {"FULL": {"BELOW": 5, "UPPER": 15, "LOWER": 11, "ABOVE": 2}, "SHORT": {"LOWER": 9, "UPPER": 17, "ABOVE": 7, "BELOW": 3}}
- reference: {"FULL": {"UPPER": 10, "LOWER": 8, "ABOVE": 1}, "SHORT": {"UPPER": 13, "LOWER": 4, "ABOVE": 3, "BELOW": 3}}
- combined: {"FULL": {"BELOW": 5, "UPPER": 25, "LOWER": 19, "ABOVE": 3}, "SHORT": {"LOWER": 13, "UPPER": 30, "ABOVE": 10, "BELOW": 6}}

## OR side vs VWAP side at covered entries

- development: {"FULL": {"same side": 26, "opposite side": 7}, "SHORT": {"same side": 32, "opposite side": 4}, "v3SideVsVwap (all entries)": {"True": 62, "False": 7}}
- reference: {"FULL": {"same side": 19}, "SHORT": {"same side": 19, "opposite side": 4}, "v3SideVsVwap (all entries)": {"True": 40, "False": 2}}
- combined: {"FULL": {"same side": 45, "opposite side": 7}, "SHORT": {"same side": 51, "opposite side": 8}, "v3SideVsVwap (all entries)": {"True": 102, "False": 9}}

## OR Mid minus VWAP at covered entries

- development: {"FULL": {"points": {"n": 33, "min": "-53.285", "q25": "-2.34", "median": "-0.055", "q75": "1.515", "max": "38.415", "mean": "0.2367"}, "emDay": {"n": 33, "min": "-0.7119619787715575627821551816", "q25": "-0.03032096820542603875015897871", "median": "-0.0007062422605188176686154150707", "q75": "0.01967659872518001345790811035", "max": "0.4541812412534621894822066988", "mean": "-0.0007"}, "absEmDay": {"n": 33, "min": "0.0004233366149108354512509616013", "q25": "0.01084281391708098688910514162", "median": "0.02394931523423079304821057836", "q75": "0.05195796150426811072067584015", "max": "0.7119619787715575627821551816", "mean": "0.0730"}}, "SHORT": {"points": {"n": 36, "min": "-18.43", "q25": "-2.505", "median": "-1.165", "q75": "1.885", "max": "23.955", "mean": "-1.2053"}, "emDay": {"n": 36, "min": "-0.2375059704037760518044333453", "q25": "-0.02964018553110883978300840854", "median": "-0.01524748206234661654948777636", "q75": "0.02310055286049486165847429432", "max": "0.2651843188780247998718434250", "mean": "-0.0157"}, "absEmDay": {"n": 36, "min": "0.0009682791118884307357951476035", "q25": "0.01537698518890623128694869601", "median": "0.02595468851674193090826909992", "q75": "0.04810592039599824225593633160", "max": "0.2651843188780247998718434250", "mean": "0.0499"}}}
- reference: {"FULL": {"points": {"n": 19, "min": "-3.64", "q25": "-0.845", "median": "0.165", "q75": "3.08", "max": "13.465", "mean": "1.4453"}, "emDay": {"n": 19, "min": "-0.04953546384755883850688249670", "q25": "-0.008712312105951765826483089205", "median": "0.002129970821480667854831892183", "q75": "0.03552410931065355842543055187", "max": "0.1645195215542568344646939132", "mean": "0.0160"}, "absEmDay": {"n": 19, "min": "0.0001283512508856918526949589191", "q25": "0.004721437474249666857300021839", "median": "0.02065164346527283477177828820", "q75": "0.04016529426688933230015328813", "max": "0.1645195215542568344646939132", "mean": "0.0307"}}, "SHORT": {"points": {"n": 23, "min": "-41.08", "q25": "-2.79", "median": "0.27", "q75": "0.88", "max": "28.715", "mean": "-0.6785"}, "emDay": {"n": 23, "min": "-0.3291447498719636389721065188", "q25": "-0.03064926886192369126696503774", "median": "0.003556068406303743484477163614", "q75": "0.009597504157707263430081598280", "max": "0.3624059558856846280221371885", "mean": "0.0008"}, "absEmDay": {"n": 23, "min": "0E+12", "q25": "0.005963299601423696269381276346", "median": "0.01536200008793020128501544773", "q75": "0.04085587875985983897124967759", "max": "0.3624059558856846280221371885", "mean": "0.0522"}}}
- combined: {"FULL": {"points": {"n": 52, "min": "-53.285", "q25": "-1.76", "median": "-0.035", "q75": "1.92", "max": "38.415", "mean": "0.6783"}, "emDay": {"n": 52, "min": "-0.7119619787715575627821551816", "q25": "-0.02303475222861300014713170506", "median": "-0.0004233366149108354512509616013", "q75": "0.02394931523423079304821057836", "max": "0.4541812412534621894822066988", "mean": "0.0054"}, "absEmDay": {"n": 52, "min": "0.0001283512508856918526949589191", "q25": "0.006303784185855970453816713637", "median": "0.02303475222861300014713170506", "q75": "0.04953546384755883850688249670", "max": "0.7119619787715575627821551816", "mean": "0.0576"}}, "SHORT": {"points": {"n": 59, "min": "-41.08", "q25": "-2.505", "median": "-0.63", "q75": "1.26", "max": "28.715", "mean": "-0.9999"}, "emDay": {"n": 59, "min": "-0.3291447498719636389721065188", "q25": "-0.02964018553110883978300840854", "median": "-0.008497813322022779847456007592", "q75": "0.01536200008793020128501544773", "max": "0.3624059558856846280221371885", "mean": "-0.0093"}, "absEmDay": {"n": 59, "min": "0E+12", "q25": "0.009597504157707263430081598280", "median": "0.02442625906108315928509452893", "q75": "0.04432709206418429504259467780", "max": "0.3624059558856846280221371885", "mean": "0.0508"}}}

## OR Width

- development: {"FULL": {"points": {"n": 46, "min": "10.63", "q25": "21.45", "median": "26.22", "q75": "34.70", "max": "95.58", "mean": "29.5535"}, "emDay": {"n": 44, "min": "0.1488692468770152532475719664", "q25": "0.2752366465198715908260043965", "median": "0.3338702693707946462589602716", "q75": "0.4154357535704551161697624264", "max": "1.128318393561578600811500199", "mean": "0.3632"}}, "SHORT": {"points": {"n": 49, "min": "8.45", "q25": "15.84", "median": "20.00", "q75": "28.16", "max": "53.97", "mean": "22.6069"}, "emDay": {"n": 47, "min": "0.1147797315659401150288481176", "q25": "0.1967118402137067895397180230", "median": "0.2567867620620486739144015278", "q75": "0.3431278473005460397761275813", "max": "0.5557398294866265705790343852", "mean": "0.2753"}}}
- reference: {"FULL": {"points": {"n": 25, "min": "13.44", "q25": "19.23", "median": "23.98", "q75": "30.12", "max": "129.93", "mean": "33.5560"}, "emDay": {"n": 25, "min": "0.1725040811903698500220247873", "q25": "0.2377382634092773429322834526", "median": "0.2906317481797135642010139258", "q75": "0.3940768915620886346272294398", "max": "1.587524800263244745785197189", "mean": "0.3898"}}, "SHORT": {"points": {"n": 26, "min": "7.32", "q25": "14.61", "median": "17.36", "q75": "22.29", "max": "79.00", "mean": "21.9485"}, "emDay": {"n": 26, "min": "0.09344283013296533189442827818", "q25": "0.1616950620275770374736549443", "median": "0.2102605756334119895518676783", "q75": "0.2688619786077636016821957190", "max": "0.6329706728306993057155894593", "mean": "0.2485"}}}
- combined: {"FULL": {"points": {"n": 71, "min": "10.63", "q25": "20.23", "median": "25.19", "q75": "34.60", "max": "129.93", "mean": "30.9628"}, "emDay": {"n": 69, "min": "0.1488692468770152532475719664", "q25": "0.2506373202666988723415474766", "median": "0.3238846540057573119862556053", "q75": "0.4065905844465457123209714877", "max": "1.587524800263244745785197189", "mean": "0.3728"}}, "SHORT": {"points": {"n": 75, "min": "7.32", "q25": "15.01", "median": "19.46", "q75": "25.62", "max": "79.00", "mean": "22.3787"}, "emDay": {"n": 73, "min": "0.09344283013296533189442827818", "q25": "0.1880904284387402964171719816", "median": "0.2464240051792107931858972366", "q75": "0.3329414916460048545138245680", "max": "0.6329706728306993057155894593", "mean": "0.2658"}}}

## Blocked entries (list)

| date | time | side | type | position | v3 side with VWAP |
|---|---|---|---|---|---|
| 2026-04-15 | 10:00 | CALL | SHORT | UPPER | False |
| 2026-04-20 | 10:20 | CALL | SHORT | UPPER | True |
| 2026-05-06 | 12:55 | CALL | SHORT | ABOVE | True |
| 2026-05-11 | 10:00 | CALL | SHORT | UPPER | False |
| 2026-05-13 | 10:05 | CALL | SHORT | UPPER | False |
| 2026-05-18 | 12:25 | PUT | FULL | BELOW | False |
| 2026-05-26 | 11:05 | CALL | FULL | UPPER | True |
| 2026-05-27 | 12:40 | PUT | FULL | LOWER | True |
| 2026-06-09 | 11:15 | PUT | FULL | BELOW | False |
| 2026-06-16 | 10:05 | CALL | FULL | UPPER | True |
| 2026-07-15 | 10:00 | CALL | FULL | UPPER | True |
| 2026-07-16 | 10:00 | PUT | FULL | LOWER | True |
| 2026-07-23 | 12:30 | PUT | SHORT | BELOW | True |
| 2026-07-29 | 13:05 | PUT | FULL | BELOW | True |
| 2026-08-04 | 14:10 | CALL | FULL | ABOVE | False |
| 2026-08-05 | 10:05 | CALL | FULL | UPPER | True |
| 2026-08-13 | 10:45 | CALL | SHORT | ABOVE | False |
| 2026-08-31 | 10:00 | CALL | SHORT | UPPER | True |
| 2026-09-03 | 10:00 | CALL | SHORT | UPPER | True |
| 2026-10-01 | 12:30 | PUT | SHORT | BELOW | True |
| 2026-10-06 | 10:25 | CALL | SHORT | UPPER | True |
| 2026-10-09 | 10:00 | PUT | SHORT | LOWER | True |
| 2026-11-23 | 11:05 | CALL | SHORT | ABOVE | False |
| 2026-11-24 | 10:45 | PUT | FULL | LOWER | False |
