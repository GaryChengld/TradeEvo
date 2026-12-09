# IR004 evidence register

Source identities: main `1e91084`; Track B `ce3e642` (read with `git show`). No data or archive file was opened.
`B/` is `market-research/strategies/odte-spx-credit-spread/` on the Track B branch.

| ID | Finding | Source |
|---|---|---|
| J01 | MR020 `path()` takes bars after the anchor, uses `max(0, adverse high or low − spot)`, and returns nothing if **any** required bar is missing | `B/src/opportunities/risk_discovery_market.py` |
| J02 | Forward paths anchor on the close of the bar at clock t and require the exact slots t+5 … t+h | `B/src/opportunities/formation_diagnosis/structure.py`, `pattern_discovery/market.py` |
| J03 | MR020 horizons are 5, 10, 15, 30, 60, 90, 120 and "deadline"; a guard rejects a deadline path whose end clock is 15:00 or later | `B/src/opportunities/displacement_market.py` |
| J04 | MR028 reports 3,552 supported paths per side through 60 minutes, 3,550 at 90, 3,544 at 120, 3,528 at its deadline, over 148 sessions | `B/studies/MR028-multi-horizon-market-risk/report.md` |
| J05 | MR028 reuses MR020 market computation and requires value parity; its SLR flag is a threshold label (5/10/15/20 points), with a known failure counted on an incomplete path | MR028 `specification.md`, `report.md`, `configuration.json` |
| J06 | MR020 range features require the slot at the start of the window (`exact()` covers t−n … t) | `risk_discovery_market.completed_range`, `displacement_features.exact` |
| J07 | MR020 stores causal and future tapes separately; the risk tape excludes the anchor candle; null differs from zero | `B/studies/MR020-…/artifact-schema.md` |
| J08 | MR035 proposes canonical JSON with sorted keys, decimal lexemes, no non-finite values, immutable partitions | `B/studies/MR035-…/architecture.md` |
| J09 | MR036 writer verified on synthetic fixtures; its validation refuses non-synthetic publication | MR036 `report.md`; `B/src/opportunities/valuation_archive_writer.py` |
| J10 | MR037 transformed 5,195 PCV2 positions with 10,390/10,390 Policy D parity; many close paths are incomplete | MR037 `report.md` |
| J11 | The Java VIX check is sequential, so causal; with no reference the first value is judged by range only; it chains over whatever rows it is given | `tradeevo-app/.../odtespx/VixValidation.java` |
| J12 | `StrikeSelector.universe` matches the enumeration written into construction amendment 001 | `tradeevo-app/.../odtespx/StrikeSelector.java` |
| J13 | Scenario parameters: baseline 1.0/1.0, slippage 0.025, $2; conservative 0.8/1.2, 0.05, $4 | `B/config/phase-01.json` |
| J14 | IR001 found the 16:00 candle on 129 of 148 sessions and a missing 09:30 candle on 77 | [IR001 report](../IR001-data-readiness/report.md) |
