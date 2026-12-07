# Development Adoption Protocol (DA-1 / DA-2) — design revision 0

**Status: the two-level structure (DA-1 / DA-2) and the principles are APPROVED (user, 2026-12-07); every numeric DA-1
criterion and the new items (rule interaction, cumulative overfitting, paired comparison against v3) remain DRAFT**
(see the [supplement](2026-12-07-da-protocol-supplement-design.md)). Revision 0 text kept below. Part of Framework revision 1. It defines how the
Development Baseline may change in future and when a version may be reviewed for formal adoption. It does not apply
retroactively to ledger entry D-001 (v25), which is a pre-protocol decision, and it modifies neither A021/A022 nor
any E-experiment classification.

## 1. Principles
1. **Fixed before reading.** The DA-1 criteria and every number in them are fixed and approved **before** any
   candidate's economic result is read. A criterion is never written, relaxed or retuned with a known candidate in mind.
2. **No tailoring to v25.** No threshold is derived from v25's E022 figures. Where a frozen number already exists
   (R1–R8a of E022 and the A021/A022 values), it is reused unchanged.
3. **Two baselines, always.** Every DA evaluation compares the candidate with the **current Development Baseline**
   and with **Official Baseline v3**.
4. **Incremental and cumulative** improvements are reported separately.
5. **Reversible.** A Development Baseline can be rolled back by a ledger entry. No old version is deleted.

## 2. Levels

| Level | Meaning | Evidence | Consequence |
|---|---|---|---|
| **DA-1** | Development Baseline upgrade | opened data, one frozen scoring, all DA-1 criteria | the candidate may become the DB, labelled UNVALIDATED |
| **DA-2** | Eligible for formal-adoption **review** | independent forward evidence under the formal protocol | review only; formal adoption is a separate decision |

DA-2 cannot be reached by rescoring opened data and cannot bypass A021/A022. A DA-1 upgrade never counts as DA-2.

## 3. DA-1 criterion groups (values fixed at protocol approval, in a review with no candidate results)

| Group | Content | Number source |
|---|---|---|
| Integrity | identity gates, engine=replay parity, artifact audit, P8-type daily decomposition, manifest and data hashes; any failure blocks | existing gates, unchanged |
| Economic improvement | combined paired difference > 0 against the DB **and** against v3 (base cell), with a stated tolerance for the second | E022 R2 form; tolerance to be fixed |
| Period consistency | development and reference differences both non-negative against the DB; a reference with fewer than the frozen minimum of changed days is flagged `INSUFFICIENT REACH` and cannot count as consistency evidence | R3 and the reach minimum (3) as frozen |
| Pricing robustness | at least 3 of 4 pricing cells positive, base included | R4 as frozen |
| Drawdown | no worsening beyond the frozen tolerance | R5 as frozen |
| Tail risk | gross stop overshoot and worst-10 tail not worse beyond the frozen tolerance | R7a/R7b as frozen |
| Trade frequency | trades within the frozen band | R6 form; band to be fixed relative to the DB |
| Concentration | result survives removal of the largest contribution day; report top-3 | R8a as frozen |
| Decision reach | changed days per period reported; below minimum flagged, never hidden | frozen |
| Rule interaction | re-score together with every rule changed in earlier DB steps; improvement must not exist only in the old configuration | new; method to be fixed |
| Cumulative overfitting | look-ledger count shown with the decision; a stated adjustment to the evidence bar when the number of looks on the opened history grows | new; method to be fixed |

Items marked "to be fixed" are decided at DA-1 protocol approval in a review that does not include candidate results.

## 4. Process
1. **Registration** (create-only, before scoring): candidate, comparison baselines (DB and v3), the criterion list
   with values, the look count so far, whether the candidate is a pre-registered primary or a sensitivity arm.
2. **Scoring** once on opened data under frozen scoring code.
3. **Review** by the user; the result is a ledger entry (fields in the ledger header). Sensitivity-arm candidates
   carry the disclosure used in D-001.
4. **Rollback** conditions are recorded with the entry.

## 5. DA-2
Requires: a frozen candidate (config hash, code commit); **independent** forward data that satisfy the information
isolation rules of the Data Exposure Registry; the formal validation protocol (A021/A022, 250 valid days, one primary
candidate per batch, no interim look); and an unchanged pass rule. A DA-2 pass permits a *formal adoption review*,
nothing more.

## 6. Applying this to existing decisions
- D-001 (v25) is a pre-protocol decision. After the protocol is approved the user may ask for v25 to be **scored**
  under it as an ordinary DA-1 evaluation; no result is assumed, and failing it would trigger rollback condition 4.
- No retroactive change to E008/E022 records.

## 7. Limitations
Opened history is shared and finite; DA-1 passes are exploratory; thresholds in the new items are judgments; and the
protocol cannot remove cumulative overfitting, only make it visible.
