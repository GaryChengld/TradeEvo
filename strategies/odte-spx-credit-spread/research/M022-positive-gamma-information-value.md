# M022 — Positive Gamma Information Value (randomized control): research design revision 0

- **Status: DRAFT - DEFERRED (user, 2026-12-07; priority 4).** Management update only; the design below is unchanged and kept. M22-Q1..Q7 are **not decided**. No freezing, implementation, backtest or new economic-result read. Reason: Credit-based Strike Selection may change entry identity, eligibility, Gamma Wall score, the positive-gamma and ADD bindings, entry reselection and the stop-loss distribution, so M022 is to be re-reviewed on the new trading foundation first.
- **Previous status line (kept):** DESIGN revision 0, DRAFT, for review (2026-12-07). Not frozen. No implementation, no run, no backtest, no data
  read. Every number below marked "proposed" is a design proposal for the user to approve, change or reject; nothing is
  pre-registered until revision 1 is approved and frozen.
- **Character:** exploratory rule-information research on opened data (2026-04-01..2026-11-24; 146 valid days, development 95,
  reference 51; 148 raw files). No sealed data. Not a candidate, not an adoption, not A021 / A022 evidence.
- **Baselines (configurations unchanged):** **v25 = primary** (Development Baseline, UNVALIDATED); **v3 = secondary
  historical reference** (Official Baseline). The two baselines are not assumed to give `positive-gamma` the same role.
- **Standing statements:** BACKUP NOT AVAILABLE; v25 UNVALIDATED; cumulative overfitting risk (v25 itself was chosen after
  viewing E022 results); shared-data statistical dependence; model prices, not fills; Paper Trading DEFERRED.

## 1. Question

Does the `positive-gamma` score contribution carry real information about which entries are worth taking, **in the current
Development Baseline** (primary) and **in v3** (secondary)? "Real information" is measured against the same contribution
placed by chance, never by assuming it.

- **M22-A (primary):** on v25, the information value and the **incremental** value of the point.
- **M22-B (secondary):** the same on v3, so the Development Baseline's change can be read against the original.
- It is observational about the historical record: a supported market regularity is not a proven trading edge.

## 2. What the configurations already say (read from the two config files; no data)

- Rule: `positive-gamma`, type `In`, field `gammaRegime`, values `["positive"]`, action `SCORE_BOTH`, weight 1. It adds the
  same point to **both** sides. Score threshold 5 in both versions; the other rules and weights are identical in v3 and v25
  except the two ADD rules (v25: strict +-500).
- It is therefore a **shared** contribution: it cannot choose a direction by itself, but it can lift either side over the
  threshold (eligibility) and it can change which side is ahead (direction selection).
- Three-valued handling: if `gammaRegime` is missing or not usable the rule is UNKNOWN and, by `onUnknown` default, scores
  nothing. Whether the engine also gates entry on gamma data validity (as it gates on valid ADD) is **not assumed**: it is
  established at the outcome-free coverage step (§6) and recorded.

## 3. Why this is not E008 with another rule

| Property | ADD (E008) | positive-gamma (M022) |
|---|---|---|
| Contribution | one side per step (CALL if ADD < 0, PUT if > 0) | **both** sides, +1 each |
| Randomized object | a direction | a binary regime indicator G(d,t) |
| Direction selection | the point *is* the direction | indirect (score tie or lead changes) |
| Persistence | step-to-step ADD sign | regime label, probably slower (measured, not assumed) |
| Market-state association | ADD vs SPX path | gamma regime vs walls, VWAP, VIX (shared with other rules) |
| Gate | valid-ADD gate | to be established (§2) |

E008's methods (derangement day shuffle, SHA-256 counter-mode RNG, rank of the real arm, outcome-free reach review) are
reused as **methods**; no ADD-specific definition is copied.

## 4. Arms (per baseline B in {v25, v3}; all other rules, weights, the threshold 5, strikes, exits and data rules unchanged)

- **A — Original:** real `gammaRegime`.
- **B — Removed:** weight of `positive-gamma` 0 (a derived experiment configuration with its own version number assigned at
  implementation; the v3 and v25 files are not modified). The rule is still evaluated and traced; only its score is removed.
  Replacement entries occur naturally (entry-reselection effects are part of the removal).
- **C — Independent random indicator (auxiliary):** at each valid-data step the point is given with probability p, drawn
  independently per (seed, date, step). p = the observed share of POSITIVE steps among valid-gamma steps in that period
  (proposed; computed from the outcome-free statistics of §6, not from any result). Destroys persistence.
- **D — Persistence-preserving day shuffle (primary random control):** per seed and period, a uniformly random derangement
  of the period's valid days; a target day takes the donor day's regime state at the same step time. Steps where the target's
  gamma data is not usable stay UNKNOWN (no point). Where the donor's state at that time is missing or not usable, the point
  is not given (deterministic, "NOT_POSITIVE"; the target's own state is never used). Development and reference are shuffled
  separately.
- **Randomization changes nothing else:** other rule results, data validity, the entry window and exits are untouched.
- **What D keeps (as far as the data allow):** the donor's regime frequency, intraday timing and persistence. **What it
  breaks:** the link between the regime and the target day's SPX, VIX, VWAP and walls. **What it cannot keep exactly:** places
  where valid steps differ between donor and target (measured in §6).

## 5. Randomization protocol (proposed; frozen only with revision 1)

- N = 1000 seeds for arm C and 1000 for arm D (proposed; no extension, no early stop, no seed excluded or selected).
- Master seed 20261207; SHA-256 counter-mode generator in the style of `E008-RNG-1`, with new domain tags (`M022-RNG-1`);
  rejection sampling for integers; Fisher-Yates derangement redrawn when a fixed point appears; ASCII fields joined by `|`.
- **The same seeds and donor maps are used for v25 and for v3**, so the two baselines see identical placements.
- A seed manifest (canonical JSON, with per-seed table hashes) is written and its SHA-256 recorded before any engine run; the
  runner reads the manifest and does not re-implement the RNG.
- Forbidden: choosing, excluding or reweighting seeds; changing N, p or the rules after seeing results; adopting any seed or
  random placement as a strategy.

## 6. Outcome-free analyses (before any economics; Coverage Review)

1. Availability: share of valid steps with usable `gammaRegime`; days with none; whether gamma data validity gates entry.
2. Frequency and persistence of POSITIVE per period and step time (run lengths, flips, autocorrelation).
3. **Binding count** per baseline: on the baseline's real entries (v25 105, v3 111 trades, identities from the frozen
   E022 records), the number whose side score without the point is below the threshold (the point was decisive), and the
   number of steps where adding or removing the point changes eligibility or the leading side.
4. **Reach:** entries created, removed or moved by arm B; distinct seed sequences; share of seeds identical to the baseline;
   interquartile range of the seeds' trade counts.
5. Properties actually preserved or broken by arms C and D (frequency, persistence, timing, donor-missing share).
6. Association of the regime with the other rules' results (descriptive only), so the shared-information problem is visible.
- **INSUFFICIENT REACH** is decided at the Coverage Review from these facts, with no automatic threshold, and is reported
  next to any label, never instead of one. Thresholds, weights and randomization are never tuned to gain reach.

## 7. Measures and evaluation (proposed; frozen with revision 1)

- **Primary endpoint (per baseline):** base cell, combined period, mean daily net P&L over the 146 valid days (no trade = 0).
- **Rank:** share of arm-D seeds that the real arm A beats (ties at 1e-6 USD count half), with the exceedance share and the
  Monte Carlo standard error; the same against arm C. **Incremental value:** A minus B (removal) in totals, per day and per
  trade, with development, reference and four-cell consistency.
- **Risk and quality:** maximum drawdown, tail (worst 5 and 10), stop count and rate, gross stop overshoot and its
  per-stop and per-trade form, 5-minute and 10-minute rapid stops (M021 definitions), trade and no-trade frequency.
- **Reselection decomposition:** for arms B, C, D the change split into filter effect (entries removed) and reselection effect
  (replacement entries), with entry time, delay, direction and exit reason, as observed facts (supports the M024 hypothesis;
  no cooldown or wait time is searched).
- **Labels (proposed, same ordered structure as E008 s9.2 and the same tolerance rules):** STOP; POSITIVE INFORMATION VALUE;
  POTENTIALLY NEGATIVE INFORMATION VALUE (economic or risk subtype); MIXED / INCONCLUSIVE; NO DEMONSTRATED INFORMATION VALUE.
  The numeric rank and drawdown cut-offs (0.95 / 0.05 / 0.25-0.75, P5 / P95) are **proposed to be carried over from E008 as
  a starting point only**, and are open question M22-Q3. The label is decided for v25; the v3 reading is reported separately
  and the two are never merged into one label. A difference between the two readings is described, not tested.
- **Not claimed:** equivalence when there is no difference; any forward value; any adoption.

## 8. Phases

- P0 this design (revision 0) -> review -> revision 1 freeze.
- P1 implementation (a separate design review of the engine override route and its isolation; whether it can run under the
  Standard Research Execution Protocol depends on that review, since E008-type overrides touch the execution path).
- P2 Coverage Review (section 6), once. P3 scoring, once, from a clean clone of the implementation commit. Provenance is
  verified before parsing, every phase leaves its own record, a STOP gets no rescore.

## 9. Confounders and limits

Same opened days as E003-E022 (shared-data dependence); v25 was selected after viewing results (cumulative overfitting
risk); positive gamma is correlated with the wall and VWAP rules; a historical control is not a real-time signal; a
shared one-point contribution may matter mostly at the threshold margin (small binding counts are possible and would mean
INSUFFICIENT REACH); model prices are not fills; the 5-minute grid hides intra-bar paths.

## 10. Open questions for the user (answers change what revision 1 freezes)

- **M22-Q1** Treat v25 as the only labelled baseline and v3 as a separate, unlabelled reading (recommended), or label both?
- **M22-Q2** Arm D (day shuffle) as the primary control and C as auxiliary (recommended), or add a block-shuffle variant?
- **M22-Q3** Carry E008's rank and drawdown cut-offs over unchanged, or set new ones before any outcome is read?
- **M22-Q4** p for arm C from the period's observed POSITIVE share (proposed) or fixed at 0.5?
- **M22-Q5** N = 1000 per random arm (proposed), the same N as E008.
- **M22-Q6** If the coverage review shows gamma validity gates entry: keep the gate in all arms (proposed, as in E008 for ADD)?
- **M22-Q7** Engine route: reuse E008's replay-with-overrides route after a separate isolation review (proposed).

## 11. Not authorized by this document
Any implementation, run, backtest, data read, sealed-data access, change to v3 / v25 / the engine / the Collector, new
threshold or parameter search, Development Baseline change, push, Paper Trading.
