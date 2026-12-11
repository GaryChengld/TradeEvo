# S3-A outcome-free access plan

## Field classes

| Class | Fields | Source | Policy and census path |
|---|---|---|---|
| Causal predictor | `day, minute, side, model, pool, profile, limit, n, selected[(day,minute,inputDigest)], state, reason, comparable_dates, inputDigest`; quantile `rank, state, path, joint` | A05 | allowed (key allowlist) |
| Causal geometry | `state, spot (S), ISD` | A08 | allowed |
| Historical support flags | `eligible, source_present, availability, opening_complete, inputDigest` | A04 | allowed |
| Structural metadata | identities, seals, hashes, counts, key sets | all | allowed under the receipt |
| **Mixed (historical path values)** | quantile `bp, mae, anchor` of earlier selected paths (A05); earlier-date rows of A06 needed for `J` and `m_h` | A05, A06 | **owner decision D1 and D2; denied until decided** |
| **Protected outcome** | everything in A06 for the decision date and later; all of A07; any SAFE, UNSAFE or label | A06, A07 | **denied** |

## Artifacts holding both causal and protected fields

1. **A05 forecast rows.** Each quantile level carries the realized `mae` and `anchor` of an earlier path next to `bp`. These are historical, released values, but they are realized path values for dates inside the 148-date calendar.
2. **A06 value rows.** One file per date holds the realized values of that date's own paths. The same format serves as the historical path source for later dates (`J`, `m_h`) and as the protected outcome source for its own date. A file cannot be split at field level.

## Fail-closed mechanism (design)

1. **Deny by default broker.** One module holds the only file-open capability. It accepts an allowlist of (artifact id, date, field set) and rejects everything else. The policy and census modules receive projected records, never paths.
2. **Path allowlist, not path denylist.** Allowed roots are those in the inventory. A06 and A07 are not in the allowlist. If D1 is approved, a narrow grant is added: A06 file for date `e` is readable only while processing decision date `d` with `e < d`, only for rows whose `(day, minute, inputDigest)` are named by A05 `selected` for `d`, and only the fields `state, mae, anchor`. Reading A06 for `e >= d` raises and stops the run.
3. **Projection.** Records are cut to the allowed keys at the reader. Unknown keys, extra horizons (`UNTIL_1545`) or schema drift stop the run. `observedMae`, `bp` text and `timeToMae` are dropped before any value leaves the reader.
4. **Identity before use.** Seal, inventory and per-date identity are checked before the first record of an artifact is read; a mismatch stops the run.
5. **Static isolation.** An import test (as SV-18) shows the policy modules cannot reach the broker's file API or any outcome artifact. A runtime test shows a request for A06 date `d`, A07 or DELAY5 raises.
6. **Output limits.** Only identities, counts, booleans and sealed decision records are written. The runner has no function that classifies SAFE or UNSAFE and does not import the evaluator.
7. **Audit log.** Every read is recorded as (artifact id, date, field set, identity). The log is part of the census receipt evidence.

## Enforcement limits

- **Granularity.** The format enforces the boundary at artifact and date level, not field level inside one file. The broker's projection is software enforcement.
- **Environment.** Windows native Standard Research Mode has no OS-enforced filesystem isolation (recorded in C-S2). IR010 used WSL2 Landlock and seccomp. The owner must choose the environment (D11).
- **Open boundary question.** Whether earlier-date `mae` and `anchor` values count as protected outcome values is the registered boundary's open point. Neither the protocol text nor the receipts classify them. Until D1 is decided, the plan reads none of A06 and treats `mae` and `anchor` in A05 as unread.

Verdict: the boundary is enforceable for the decision date and later dates and for A07. It is not decidable for earlier-date path values, so S3-A records **BLOCKER B1** and prepares no execution beyond the receipts. No outcome record was opened.
