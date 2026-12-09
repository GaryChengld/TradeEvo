# IR005 report: risk estimation model design

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.** 2026-12-08. Evidence IDs: [register](evidence-register.md).

## A. Executive summary

One estimator is specified: for the current snapshot, find up to one comparable clock per earlier date, take the 40
closest dates, and read the P50, P80 and P90 of their realized adverse movement for both sides and four horizons.
REF, R0, R1 and R2 differ only in features.

**The candidate parameters are likely too tight to show much (N1).** Warm-up 40, 40 neighbours and a minimum of 40
mean that on the first evaluable days the "neighbours" are the whole history, so all models give nearly the same
answer. As history grows from 40 to about 144 qualifying dates, the share selected falls from 100% to about 28% and
averages about half (arithmetic, ignoring the comparability limit). A model that picks half of all days is only weakly
conditional. R0–R2 can be evaluated on at most 105 sessions (M07).

**The specified quantile rank is expected to sit below its level (N2):** 0.878 for P90 with 40 values, in the ideal
case.

## B. Primary estimator

[Specification](proposed-risk-estimator.md): eligibility, prior-only scaling, capped standardized L1 distance in equal
groups, comparability limit, one clock per date, 40 dates, nearest-rank quantiles on joint paths, UNKNOWN otherwise.

## C. Models

[Definitions](proposed-model-definitions.md). REF: time. R0: time, VIX, range15, range30. R1: R0 + location, D15, D30.
R2: R1 + B1, B2, range evolution, minutes since high and low, 15-minute high and low extensions.

## D. Feature representation

[Representation and scaling](feature-representation-and-scaling.md): basis points of each snapshot's own spot; D30,
B1, B2 carry exactly the information of the three segments; `acceleration15m = 2·D15 − D30`, so it adds nothing.

## E. Similarity distance

Mean over groups of mean over features of `min(abs difference / scale, 3)`; the scale is the mean absolute deviation
from prior sessions. Time distance is the clock gap over 15 minutes.
[Matching contract](historical-matching-contract.md).

## F. Historical matching

Expanding history; ±15 minutes; label support applied before ranking; closest clock per date; ties by time gap, then
more recent date, then earlier clock; SHARED pool for model comparison, OWN pool for availability.

## G. Missing data

| Case | Behaviour |
|---|---|
| VIX missing or rejected at T | REF may answer; R0–R2 UNKNOWN |
| any required feature | that model UNKNOWN; no fallback |
| incomplete opening | kept; features follow their own rules; counted in diagnostics |
| partial or unknown historical label | not a neighbour; never an exact value; lower bounds kept for diagnostics |
| source file missing | UNKNOWN with status; date stays in the calendar |
| early close | not trained on, not scored, kept in the calendar |
| five-minute VIX delay | separate observation contract using the row labelled T−5; no forward fill |

Excluding incomplete labels could remove the roughest days if gaps cluster there, which would lower estimates. Report
label states by session and environment. Earlier support counts suggest the effect is small to 120 minutes (M06), but
they follow other rules.

## H. Quantiles

[Contract](quantile-estimation-contract.md): `r = (p·n + 99) // 100`, no interpolation; monotone in level and horizon
by construction; any violation is an error.

## I. Dependence and sample support

- The date is the unit. Forty neighbours are forty dates, not forty clocks.
- Dates cluster in time, so 40 neighbours are fewer than 40 independent observations; distinct weeks are recorded.
- P90 rests on 4 values; its coverage varies by about ±0.05 (one standard deviation) even in the ideal case.
- **Feasibility of 40 dates** from documented counts: REF can start after 40 sessions (at most 108 evaluation sessions);
  R0–R2 need at least 43 because three early sessions have no VIX (at most 105). Gaps inside a ±15-minute window should
  rarely remove a date, but the joint figures are unknown, and the effect of τ is entirely unknown.

## J. Comparison populations

[Evaluation design](proposed-model-evaluation.md): a common population for comparing features and model-specific
populations for availability; prediction coverage beside every score.

## K. Prediction output

[Schema](prediction-output-schema.md), including statuses and nine ordered reasons, five distinct support counts,
neighbour identities and distance diagnostics. No pricing or admission field.

## L. Evaluation metrics

Equal-date pinball loss (primary candidate) at P80 and P90, coverage, exceedance magnitude, tail underestimation,
prediction coverage, stability and directional separation, paired for R0–REF, R1–R0, R2–R1.

## M. Python/Java compatibility

[Readiness](implementation-readiness.md): deterministic and small. Main traps: summation functions, library quantiles,
and parsing decimals through binary floating point.

## N. Model complexity and failure modes

No fitted parameters; the freedom is in feature choice, groups, k, τ and the cap, all fixed before outcomes.

| Failure mode | Effect | Guard |
|---|---|---|
| Nearly the whole history selected | models indistinguishable | N1 |
| Weight dilution in R2 | R2 looks worse for matching volatility less tightly | N4 |
| τ likely stricter for bigger models | R2 answers less; common population shrinks | N7, coverage reporting |
| Volatility unlike anything seen | UNKNOWN, or underestimation if matches are calmer | out-of-range flag, τ |
| Zero-inflated extension features | gaps are all-or-nothing | cap; diagnostics |
| Bad first VIX value | later values rejected; R0–R2 UNKNOWN that day | recorded limitation |
| Clustered neighbours | overstated precision | distinct-week count |
| Prior knowledge of MR028 | optimistic R1 | state it; no confirmation claim |

**Alternatives considered:** kernel weighting over all dates (smoother, adds a bandwidth); quantile regression (fits
many coefficients on about 100 dependent dates); Mahalanobis distance (unstable covariance at this size); a
VIX-scaled unconditional quantile (a useful later reference, but ties risk to VIX by assumption); tree or neural
models (excluded for the first experiment).

## O. Unresolved design decisions

| ID | Question | Recommendation |
|---|---|---|
| N1 | k and minimum pool | **30 neighbours from at least 60 qualifying dates**: selects at most half. Cost: at most 85 evaluation sessions instead of 105, and P90 rests on 3 values (2 with N2) |
| N2 | quantile rank | `ceil(p·(n+1))`, so risk is not understated by construction |
| N3 | comparability limit | τ = 1.0 on market distance, confirmed after N7 |
| N4 | group weights | keep equal groups first; revisit only by a new version |
| N5 | add REF-ALL | yes, as a diagnostic |
| N6 | scaling and cap | mean absolute deviation, cap 3 |
| N7 | outcome-free support census | authorize before freezing N1 and N3 |
| N8 | pool policy | SHARED for comparison, OWN for availability |
| N9 | production artifact | scheduled batch; decide at IR013 |

Alternative to N1 for the evaluable-session cost: keep 40 neighbours and require 80 qualifying dates (at most 65
sessions). None of these choices was informed by outcomes.

## P. IR006 handoff

Preferred direction for review:

1. Estimate underlying risk in basis points, independently of pricing.
2. Convert to current points.
3. Divide by the **current** candidate's ISD. A joint probability is the share of the selected paths that satisfy all
   horizon limits at once, using the same k identities.
4. Keep own-candidate historical ADR as a separate diagnostic; the two are not interchangeable.

To settle in IR006: limits per horizon; minimum probability support; tail limits (with 40 paths the step is 0.025, and
zero observed failures is compatible with about 0.075 at 95% for independent draws); pricing-model dependence; the
pricer's later calibration. No threshold is chosen here.

## Standing reminder

Track B's uncommitted records are now in `C:\Workspaces\TradeEvo-track-b` (moved, not by IRACS; 62 files byte-identical
to the IR004 baseline). They are still uncommitted, and need a separate authorized Track B session (IRD073).
