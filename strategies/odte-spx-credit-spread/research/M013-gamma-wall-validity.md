# M013 — Gamma Wall Validity (BACKLOG / DEFERRED)

- **Status: BACKLOG / DEFERRED** (user, 2026-12-04). Recorded only. It is not part of M012.
- No research, experiment, backtest or data reading is authorized.
- The Gamma Wall weights are unchanged, and no new Wall state rule is designed.
- v3 stays the official baseline.

## Why it is recorded

The user has two questions about v3's Gamma Wall rules.

### A. Is the weight reasonable?

- The wall rules give 2 points, which is 40 % of the entry threshold of 5.
- A009 / E003b showed only one thing: removing the wall weight, within the current score structure, did not improve
  results. The wall rules were kept (D004).
- That result does not show that 2 points is the best weight.

### B. Does the Wall still protect?

The current rules compare only the short strike with the Wall. They do not check whether SPX has already gone
through the Wall.

| Side | Current rule | Possible protective condition |
|---|---|---|
| CALL | ShortCallStrike ≥ CallWall | SPX < CallWall ≤ ShortCallStrike |
| PUT | ShortPutStrike ≤ PutWall | ShortPutStrike ≤ PutWall < SPX |

- If SPX has already gone through the Wall, the Wall no longer lies between SPX and the short strike. The reason for
  the protective points then needs to be re-examined.
- If price later returns inside the Wall, the protection cannot be assumed to have come back.

## Possible future questions (not authorized)

- How often the Wall conditions are actually met at every valid decision step.
- How the Wall points affect entry time, side choice and reaching the score threshold.
- Whether SPX has gone through the Wall, and what happens after a return.
- Whether the Wall data is valid at the time it is used, and how it changes during the day.
- Whether the Wall protects independently of the price trend and the strike distance.
- Whether the Gamma Wall fits better as a risk indicator than as a direction score.

## Constraint for any future work

- Wall data must respect its as-of time: the engine's `gexRule` uses a `market_summary.timestamp` on the trading date
  and at or before T, New York time.
- A Wall value not yet published must never be used to judge historical price behaviour.
- Any future study needs its own design and approval. It must not change v3's weights or rules on the opened data
  without the A021 / A022 protocol.
