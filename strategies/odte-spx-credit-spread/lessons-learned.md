# Lessons learned — odte-spx-credit-spread

Short, durable lessons from the research. Each one names where it came from.

- **Check data plausibility, not only presence.** VIX values of 154 and 568 passed as valid and produced the
  largest loss of version 1. Look for one-step spikes in every input before reading P&L. (A001, D001)
- **Change one exit parameter at a time.** Exits went from 0.30/3.0 to 0.25/2.0 in one step, and the −396 effect
  cannot be split between take-profit and stop-loss. (A001, D002)
- **Check a rule effect in both halves before trusting it.** The wall rule, score ≥ 6 and positive gamma looked
  useful over the full period but reversed between April–August and September–November. (A001, D004)
- **A score level can be a proxy for one rule.** Every score ≥ 6 trade had the wall rule TRUE, so "score 6 is
  better" and "the wall rule works" are the same evidence. (A001)
- **Looking at a period uses it up.** A001 looked at 09-01 to 11-24, so it can no longer validate what A001
  proposed. Keep new data for validation. (A001)
- **Model P&L is a comparison, not a forecast.** The model price is about 1.7× real fills on the real trades.
  (A001, D003)
