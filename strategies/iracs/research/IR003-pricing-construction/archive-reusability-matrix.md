# IR003 archive reusability matrix

Assessed from reports, schemas and generating code. **No archive data file was opened**, transformed or repriced.

## Compatibility questions (MR037 / PCV2 against IRACS)

| Question | Answer |
|---|---|
| Same construction target? | **No.** PCV2 targets 1.10 **net adjusted credit** (band 1.00–1.20); IRACS targets 1.10 **short-leg premium** |
| Compatible geometry? | Width 10 and 5-point strikes yes. Short strikes are chosen by a different rule; a coincidence is possible and must not be assumed |
| Same expiry? | Yes, 16:00 same day |
| Same pricer configuration? | Yes: revision `e3d817e`, unchanged on `main` |
| Same valuation clock? | Only if IRACS adopts T + 10 s |
| Same scenarios? | Yes if P5 keeps Track B Baseline and Conservative |
| Complete paths? | No: 1,588 of 5,195 positions (30.57%) have every close from entry to the cutoff |
| 15:45 support? | **No.** The cutoff is Policy D's 15:00 deadline |
| Compatible exit convention? | No: strict stop, 15:00 deadline, interval ambiguity rule |

## Classification

| Item | Where | Classification | Reason and limits |
|---|---|---|---|
| Raw spread valuations | MR019 and MR019-S01 paths; MR037 archive | CONDITIONAL REUSE | only for an identical date, side, strikes and clock, up to 15:00; spread level only, no leg values; gaps remain. Of little practical use |
| Construction records | MR019-S01 `construction.jsonl.gz` | NOT COMPATIBLE | net-credit selection |
| Strike-grid quotes | `expanded-strike-grid.jsonl.gz` | NOT COMPATIBLE | stores spread values, not leg premiums, so the IRACS short strike cannot be read from it. Deriving legs by summing spreads would be a transformation, not authorized |
| Adjusted valuations | same paths, MR037 | NOT COMPATIBLE | tied to PCV2 positions; adjusted retention stops at original exits in the source (MR035) |
| Lifecycle records | MR019-S01, MR025, MR037 parity ledgers | NOT COMPATIBLE | other geometry and exit policy |
| Position and valuation schemas | MR035, MR036 | INFRASTRUCTURE ONLY | `PositionDefinition` already has `entrySpot`, strikes, `initialShortStrikeDistance`, raw and scenario credit; it lacks leg premiums and premium target |
| Archive writer, reader, parity method | MR036, MR037 code | INFRASTRUCTURE ONLY | Track B branch, Python |
| Pricing bridge | `phase1/pricing.py`, `PricingBridge.java` | INFRASTRUCTURE ONLY | suits Python research (O7); not on `main` |
| MR028 price excursion labels | MR028 | not a pricing artifact | assessed in IR001 and IR002 |

Nothing qualifies as EXACT REUSE.

MR037's parity PASS (10,390 of 10,390 lifecycles) shows the archive reproduces the earlier model results. It says
nothing about real-market accuracy. Its raw intervals are unordered min/max pairs without per-leg or request
provenance.
