# MR002 timestamp audit

The audit read the generated MR001 manifest, daily profiles and candidate records through 2026-11-24. It checked the approved dates before opening individual files and confirmed the profile and pricing provenance. It did not open raw or sealed session contents.

| Check | Count |
| --- | ---: |
| Opened profiles audited | 148 |
| Completion-grid rows audited | 11,544 |
| Scheduled candidates audited | 64,824 |
| Stored candidate valuation paths audited | 59,682 |
| Available mark references reconciled | 2,396,220 |
| Stored exit-event timestamps reconciled | 884,410 |
| Sessions using the 09:35 first-candle fallback | 77 |

Each present SPX bar label led its completion by five minutes, each accepted VIX input matched the nominal completion and modeled capture time, and each candidate path contained the expected chronological sequence of observable prices. Opening-range values appeared at or after completion. The expiry exception followed MR001's terminal intrinsic mark. The per-date checksums are in the external `timestamp-audit.json`.

The available-at seconds reflect the collector convention described in the committed TradeEvo reference. Minute labels can establish sequence under that convention. The archive cannot establish the precise indicator capture second or option execution clock independently. Using the grid mark before each deadline avoids treating the corresponding delayed minute mark as available at the deadline. [MR001 methodology](../MR001-opportunity-discovery/design.md)
