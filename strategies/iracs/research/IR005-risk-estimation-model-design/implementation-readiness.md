# Implementation readiness

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.**

## Components

| Component | Exists | Note |
|---|---|---|
| Day files | yes | inputs |
| IRACS data validator and VIX reference reset | no | neither existing validator behaves this way |
| `inputDigest` | no | needs decimal parsing, not binary floating point; existing readers may use the latter |
| Layer 1 and layer 2 builders | no | MR020/MR028 values may serve as parity references |
| Estimator | no | small: scaling, distance, selection, order statistics |
| Release ledger and writer | no | MR036 writer is a pattern |
| Fixtures | no | cases specified in IR004 and amendments |
| Model artifact | no | contract in the [output schema](prediction-output-schema.md) |

## Python and Java parity

| Step | Requirement | Trap |
|---|---|---|
| decimals | parse source text exactly | JSON parsed to double first |
| bp and ratios | same operands, same order: `(v / S) × 10000` | reordering changes the last bit |
| sums | plain left-to-right loop, in the stated order | Python 3.12 `sum()` and Java `DoubleStream.sum()` use compensated summation and differ from a loop |
| median and quantiles | integer rank formula | library quantiles interpolate |
| distance ties | exact comparison, full tie-break key | relying on sort stability or map order |
| dates and clocks | exchange zone | machine default zone |
| artifact | versioned, hashed, read-only | silent version mixing |

Research is Python, production Java inside the TradeEvo Spring application, with no running Python service. Each
session needs an artifact built from earlier sessions only. **Open (N9):** whether a scheduled Python batch produces it
or Java appends labels itself.

Estimator fixtures (proposed, not built): a synthetic history with small k showing scaling, capping, one clock per
date, each tie level, each UNKNOWN reason, an exact τ boundary, and quantile ranks.

## Blockers

| For | Blocker |
|---|---|
| IR006 (design) | none |
| IR009 (protocol) | owner choices N1–N5, N8 |
| any historical run | authorization; data validator; layer 1 and 2 builders; fixtures passing |
| production | later tasks; artifact process (N9) |

## Recommended before freezing parameters

An **outcome-free support census** (N7): count, per model, how many dates are comparable under τ and how often each
UNKNOWN reason occurs, reading features and label *support flags* but no risk values. It needs its own authorization,
and it is the only honest way to choose k, k_min and τ. Without it they are guesses.
