# V002 r5: final engineering closeout

Date: 2026-12-31. Status: **CLOSED_WITH_RECORDED_LIMITATIONS**. Merge authorization: `V002_FINAL_MERGE_AUTHORIZATION`.

This record states accepted engineering and scientific status. It does not establish strategy profitability.

## 1. Accepted identities

| Item | Identity |
|---|---|
| Accepted historical execution source | TradeEvo `90079a00f40eef80a55af31f80f2147b9fe36d6b`, tree `5098b5d38b2d801a681c2f14eab6ed78fabedc53` |
| Frozen V002 r5 specification | StrategyResearch `ceabb539e313e7a03694e6b6f98583b9df845628` |
| E1 / S1 / E2 | `8ccd72c291f933b224c36234b95944e2bbe30843` / `ec7187825dc77f9589b3acddac7dadff3e807a33` / `dd890e67b34562e8376b6dd2b2f98fd67a376ff6` |
| EXP-V002-A frozen protocol | `9c05b49823023e0ec0640f9c210be396ae63f147` |
| EXP-V002-A-Q1 frozen protocol | `315132933291399117f3a63cafeb405ebceacbbc` |
| Q1 supplements C1 / C2 / C3 | `f070ff260daa17db26819f20d5598b322bd4cddc` / `2f70379e7be67795fbb7e46210f97acc6b7d9057` / `8e53dd21da7bfd46e79d37f477bed24f02d1e388` |

Commits that only document or merge after `90079a0` did not produce any historical execution evidence.

## 2. Acceptance references

| Gate | Result | Reference |
|---|---|---|
| Engineering | ACCEPTED | `EXP_V002_A_Q1_ENGINEERING_REACCEPTANCE_90079A0` |
| G7 | ACCEPTED | `EXP_V002_A_Q1_002_G7_SCIENTIFIC_ACCEPTANCE` |
| G8 | PASS AND ACCEPTED | G8 gate receipt and population manifest |
| G9 engineering review | ACCEPTED_WITH_RECORDED_LIMITATIONS | `EXP_V002_A_Q1_002_G9_ENGINEERING_ACCEPTANCE` |
| G9 scientific evaluation | ACCEPTED_WITH_RECORDED_LIMITATIONS | `EXP_V002_A_Q1_002_G9_SCIENTIFIC_ACCEPTANCE` |

Research records (StrategyResearch, governance decision V002-HIST-028):

- Final scientific report: `fa782f670a9a24854a3c42389b017093a1f05d0b`.
- Final research closure: `21f105d4ba1d8a86593818e68896af1ec3346474`.

## 3. Coverage and disposition

- Historical execution: **63/63** units complete.
- Combined population: **592 records**.
- Experiment A: SCIENTIFICALLY_INFORMATIVE.
- V002 r5 economic result: **NEGATIVE_KNOWN_FEE_ADJUSTED_MODEL_RESULT**.
- Outcome classes: A1 F, A2 A, A3 B.
- Economic validation: **NOT_ESTABLISHED**.
- Independent validation: **NOT_ESTABLISHED**.
- Strategy adoption: **NOT_AUTHORIZED**. Paper and live trading: **NOT_AUTHORIZED**.

No further V002 backtest is required. No material implementation or accounting defect was identified.

## 4. Remaining limitations

- CR-A09 is **OPEN**.
- H-A5 reporting requirement: PARTIALLY_MET.
- Near-the-money dependence: NOT_ASSESSABLE.
- Late MODEL attribution: NOT_QUANTIFIED.
- Closing-fill bound: NOT_ESTABLISHED.
- Settlement charges are unknown.
- The original A1 evidence is incomplete.
- The combined population relies on conditional reuse and mixes entry clocks.
- Historical information isolation: **NOT_ESTABLISHED**. The historical disclosure is OWNER_ACCEPTED_AND_RECORDED.
- The synthetic 401 MB single-record memory benchmark **failed**. Existing scalability limits remain.

## 5. Evidence

Evidence stays outside Git, under the engineering evidence root `C:\Workspaces\sharedData\ODTE-SPX\V002`, and is not republished here. Do not regenerate, modify or delete it.

- Historical execution: `backtest-restuls/exp-v002-a-q1-001` (original) and `backtest-restuls/exp-v002-a-q1-002` (corrected, including G7 acceptance, G8 receipt and population).
- Reviews and transfer: the `verification/exp-v002-a-q1-002-*` folders (G9 engineering review, final research evidence and its transfer record, disclosure audit).
- Post-merge verification: `verification/v002-final-merge-001`, separate from experiment evidence. It also holds the sealed executable identity and evidence manifest checksums.
