# Data join and leakage contract

**PROPOSED — NOT IMPLEMENTED**

## Joins

Joins start from the calendar spine and are one-to-one or one-to-two. Timestamps match **exactly**; there is no
nearest-time, as-of or forward-filled join.

| Join | Keys that must be equal | Extra check |
|---|---|---|
| spine → L1 | tradingDate, decisionTime | one row per clock |
| L1 → L3 | tradingDate, decisionTime, dataContractVersion, inputDigest | L3 spot, vix equal L1 spot, vixValue |
| L1 → L2 | tradingDate, decisionTime, dataContractVersion, sourceFileSha256 | L2 anchorSpot equals L1 spot (decimal equality, both null together) |
| L2 → L4 and L3 → L4 | tradingDate, decisionTime, direction, dataContractVersion, sourceFileSha256 | L3 spot equals L2 anchorSpot |
| L3 → L5 | the full L3 key, plus valuation version and scenarioId | — |

Rules:

- A key mismatch or duplicate key **fails** the join. Rows are not dropped silently, and an inner join that shrinks the
  spine is not allowed.
- One dataset holds one `(pricerRevision, pricingConfigHash, constructionContractVersion)` combination. Records from
  another combination belong to another dataset.
- Compatible versions are an explicit allow-list in the dataset manifest, not a prefix match.

## Separation

| Role | May read | May not read |
|---|---|---|
| Causal feature builder | raw observations labelled up to T of that day | later rows, any future layer |
| Construction builder | L1, pricer, exchange calendar | raw future rows, L2, L4, L5 |
| Label builder | raw rows after T, L1 anchor | L3 |
| ADR builder | L2, L3 | — |
| Estimator, deciding for session D | L1 and L3 of D up to the current clock; L2 and L4 of sessions **before** D | any label, ADR or outcome of D, including earlier clocks of D |
| Evaluator | everything, after sealing | — |

Causal and future layers live in separate directories, and a process receives only the paths its role may read. A
`causal` record has no field computed from a `future` record.

The estimator rule is stricter than live trading, where a 10:00 label is partly observable by 11:00. It is deliberate.

## Truncation invariance (the main leakage test)

Layers 1 and 3 built from a day file cut after label T must equal, field by field, those built from the full file,
except `sourceFileSha256`. Cutting is by label, because the export records no arrival time.

Known limit: a duplicate or late correction carries its original label, so its arrival time cannot be reconstructed.

## Walk-forward release (contract only)

For each session D in date order:

1. **Seal.** Freeze the specification, parameters and the list of releasable sessions (all before D).
2. **Decide.** Produce and hash every estimate for the clocks of D using only released data.
3. **Open.** Only after the hash is recorded may D's L2 and L4 records be read for scoring.
4. **Release.** Add D to the released list. Append to a ledger; never rewrite it.

Each ledger entry records: dataset version and manifest hash, code commit, configuration hashes, released session list,
estimate file hash, time of sealing and time of opening, and random seeds.

Warm-up length, expanding or rolling history, and the unit of resampling are IR005 and IR006 questions.

## What this contract cannot do

- It does not make the 148 sessions unseen. They were opened by Track A and Track B research.
- It does not remove the pricer's calibration hindsight in L3 and L4.
- It does not authorize protected confirmation data. Sessions after 2026-11-24 stay sealed, and the MR039 confirmation
  set is not accessed or enrolled.
