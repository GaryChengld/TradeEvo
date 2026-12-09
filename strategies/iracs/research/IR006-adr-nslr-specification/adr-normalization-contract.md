# ADR normalization contract

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.**

## Three layers of risk

| Layer | Quantity | Depends on |
|---|---|---|
| A underlying | SPX adverse excursion, realized and estimated | market data only |
| B normalized | excursion relative to the candidate's initial short-strike distance | A and the simulated strike |
| C option premium | chance the adjusted debit reaches the stop | path, time, volatility, geometry, valuation assumptions |

ADR and NSLR are layer B. They are not layer C: not an option loss, a stop probability or an expectancy.

## Two ADR concepts

| | Own-candidate (`IRACS-ADR-0.1`, unchanged) | Mapped (`IRACS-ADR-MAPPED-0.1`, primary) |
|---|---|---|
| Formula | `mae_i,h / ISD_i` | `mappedMAE_i,h / ISD_now` |
| Denominator | the historical candidate's distance | today's candidate's distance |
| Needs a valid historical construction | yes | **no** |
| Use | construction diagnostics, pricing sensitivity | entry-risk estimate |

Neither replaces the other. A missing mapped estimate is never filled with own-candidate values.

## Mapping

For selected neighbour i, with `S_i` its anchor spot and `S` today's:

```text
bp_i,h        = (mae_i,h / S_i) × 10000
mappedMAE_i,h = (bp_i,h × S) / 10000            = mae_i,h × S / S_i
mappedADR_i,h = mappedMAE_i,h / ISD
ISD           = S − shortPut (PCS),  shortCall − S (CCS)
```

Requirements: `S > 0`; geometry state VALID (construction 0.3); `ISD > 0`; same S in the estimate and the construction.
The distance is the initial one; the remaining distance is never used. ADR is not capped. A scenario credit that is
infeasible changes nothing here; trading feasibility is a separate state.

## Quantiles

```text
ADR_p,h = ((Q_p,h × S) / 10000) / ISD
```

`Q_p,h` is the underlying basis-point quantile at rank `(p·(n+1) + 99) // 100`.

**Order is preserved.** For a fixed candidate, `mappedADR_i,h = k · bp_i,h` with `k = S / (10000 · ISD) > 0`, the same
for every path. Therefore:

- the paths keep their order at each horizon, so the quantile of the mapped values is the mapped quantile;
- `ADR_P50 ≤ ADR_P80 ≤ ADR_P90`;
- `bp15 ≤ bp30 ≤ bp60 ≤ bp120` on every path gives `ADR15 ≤ ADR30 ≤ ADR60 ≤ ADR120` per path and per quantile level.

## Exact threshold test

Floating arithmetic can turn an exact equality into a breach. On synthetic inputs built so that ADR equals the limit
exactly, 122 of 1,000 cases came out above it (V01). So **every pass/fail decision uses exact decimals and no
division**:

```text
mappedADR_i,h ≤ a      ⇔      mae_i,h × S  ≤  a × ISD × S_i
realized ADR_j,h ≤ a   ⇔      mae_j,h      ≤  a × ISD_j
```

All of `mae`, `S`, `S_i`, `ISD`, `a` are decimals taken from source text; the products are exact. Limits are inclusive.
Binary ADR values are for display and scoring only and never decide a pass.

## Support

| Case | Mapped ADR |
|---|---|
| underlying estimate not ESTIMATED | UNKNOWN, underlying reason kept |
| construction not VALID | UNKNOWN, construction state kept; the underlying estimate is unaffected |
| a quantile rank above n | that quantile unsupported |

## Pricing dependence

| Quantity | Depends on the pricer through |
|---|---|
| underlying quantiles, neighbours | nothing |
| mapped ADR, NSLR | today's strike only |
| own-candidate ADR | each historical strike |
| net credit, targets, stop, scenario feasibility | leg values |

A change δ in the distance multiplies every mapped ADR by `ISD / (ISD + δ)`. It changes NSLR exactly by the paths whose
excursion lies between `a × ISD` and `a × (ISD + δ)` at the binding horizon. Strikes move in steps of 5, so ISD, and
with it NSLR, can jump between adjacent clocks.

The pricer has put skew and no call skew, so equal premiums need not give equal PCS and CCS distances. Its calibration
used November 2026 quotes, later than most research dates. It is not changed or recalibrated, and no quote is generated.

**Volatility enters through the denominator.** The model chooses the strike from VIX, so a higher VIX tends to move it
farther out. Mapped ADR and NSLR therefore respond to volatility even for REF, whose neighbours ignore it. A gain of R0
over REF in NSLR is not the same question as a gain in underlying risk.
