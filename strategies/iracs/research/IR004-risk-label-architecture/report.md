# IR004 report: directional risk label architecture

**PROPOSED — NOT IMPLEMENTED.** 2026-12-08. Evidence IDs are in the [register](evidence-register.md).

## Result

A four-layer design over a calendar spine, with a fifth, optional economics layer left undesigned. Underlying-risk
research needs only the calendar, features and labels, so it does not depend on option pricing.

## Approved decisions and proposals

**Owner decisions** (IRD037–IRD053): P1–P10, A1, premarket VIX, spread value handling, four-layer separation, labels
and horizons, ADR definition, join and leakage principles, populations.

**Proposals made here, for review:**

| # | Proposal |
|---|---|
| K1 | Calendar spine; every layer writes every key, so a missing row is an error |
| K2 | `inputDigest` (observations up to T) beside `sourceFileSha256`, because live production has no day file |
| K3 | Label states COMPLETE, PARTIAL, UNKNOWN, NOT_APPLICABLE; `mae` only when COMPLETE; `observedMae` as a lower bound |
| K4 | All horizons of one path in one record |
| K5 | `timeToMae` uses the first bar reaching the maximum (the feature rule uses the latest touch) |
| K6 | Terminal displacement signed adverse-positive in the per-side record |
| K7 | State precedence, tolerance 1e-12 and scenario states, in the construction amendment |
| K8 | JSON Lines with decimal strings; parity on parsed values, not bytes |
| K9 | Estimator sees no same-day label, even one already observable intraday |
| K10 | Truncation invariance as the main leakage test; injected valuation function for selector fixtures |

## Reuse of existing artifacts

| Artifact | Class | Condition or reason |
|---|---|---|
| MR020 / MR028 adverse excursion, 15/30/60/120 minutes | **CONDITIONAL REUSE** | Same anchor and formula (J01, J02). Needs: identical day-file hashes, same bar validity and duplicate rules, and value parity. They keep no partial observation, so incomplete rows must be rebuilt |
| MR020 / MR028 deadline excursion | NOT COMPATIBLE | Ends before 15:00, not 15:45 (J03) |
| MR028 SLR flags and classes | NOT COMPATIBLE | Fixed point thresholds, not IRACS labels (J05) |
| MR020 causal feature records | NOT COMPATIBLE as records | Range support rule differs (J06); first-touch extremes. Range and displacement values may be used as parity references where both exist |
| MR020 position linkage, normalized risk, stop buffer | NOT COMPATIBLE | PCV2 net-credit geometry and Policy D |
| MR035 design and canonical JSON rules | INFRASTRUCTURE ONLY | Pattern for identity and immutability (J08) |
| MR036 writer, schemas, sequential reader | INFRASTRUCTURE ONLY | PCV2 identities; synthetic-only guard (J09) |
| MR037 valuation archive and lifecycles | NOT COMPATIBLE | PCV2 positions, 15:00 horizon (J10) |
| Day files, Java pricer, pricing bridge | INFRASTRUCTURE ONLY here | Inputs and tools, not artifacts of these layers |

Nothing is EXACT REUSE: no existing artifact carries IRACS versions and keys. Archive data files were not opened, so
the conditional rows rest on code and reports.

**Parity needed before any conditional reuse:** same session list and file hashes; per path, equal anchor and equal
excursion at each horizon; support differences listed and explained one by one.

Earlier coverage (J04) suggests labels to 120 minutes are nearly complete under Track B's rules. That is not an IRACS
census, and nothing is known about support to 15:45; 129 of 148 sessions have a 16:00 print (J14), which says little
about the bars before it.

## Open questions

**IR005 (risk estimation design)**

| ID | Question |
|---|---|
| Q1 | Missing VIX (D4) |
| Q2 | Relative price unit (O8) |
| Q3 | How PARTIAL (censored) labels are treated |
| Q4 | Collinearity of `displacement30m` with the segments in R2 |
| Q5 | Dependence: 24 overlapping clocks a day; the date is the natural unit |
| Q6 | History window, warm-up, expanding or rolling |
| Q7 | Common-population or model-specific scoring, given different readiness |
| Q8 | Whether early-close labels enter estimation (none in the 148) |

**IR006 (adaptive risk thresholds)**

| ID | Question |
|---|---|
| Q9 | Own-candidate ADR or mapping excursions onto today's distance ([comparison](normalized-risk-label-schema.md)) |
| Q10 | Joint multi-horizon probability from the shared path records |
| Q11 | Tail support with about 148 dates |
| Q12 | Effect of pricer hindsight on ADR-based thresholds |

**Later:** maximum premium deviation (before IR012); minimum acceptable credit; treatment of marks missing before the
deadline (IR012); production liquidation contract (before IR013); dataset root location.

## Blockers

None for IR005. Before any dataset can be built (a later, separately authorized task): label and feature builders, the
IRACS data validator including the VIX reference reset, the premium selector, a pricing bridge usable by IRACS, the
writer, and the fixtures. A safe reorder contract for out-of-order rows is still unwritten.

## Limits

- Design only. No layer, validator or fixture exists, and nothing was validated on data.
- Reuse classes come from source and reports, not from comparing values.
- The 148 sessions are exposed; the pricer is calibrated after most of them.

## Standing reminder

Track B's MR040–MR043 records, handoff and D126 are still uncommitted in a temporary worktree (IRD017, IRD054). They
need a separately authorized Track B session.
