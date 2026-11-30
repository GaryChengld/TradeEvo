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
- **Validate derived values, not only the current one.** A bad opening VIX (478) corrupted `vixChange` and the
  day's expected move for a whole day, while the current-VIX check never saw it. (A003, D007)
- **Accept a data fix on correctness, not on a predefined list.** Acceptance criteria for a validation change
  should require that the known anomalies are caught and that every other rejection is reviewed, not that an
  exact set of points changes. (R001)
- **An ablation or window change means a full re-run.** Filtering existing trades misses the trades that would
  have been entered later or on the other side instead. (R001)
- **Keep the observation separate from the hypothesis.** "Most stopped trades were out of the money at exitBy" is
  a fact; "a wider stop is better" is not tested. (R001, D002)
- **Find the root cause of bad data.** The bad VIX values are another index's value in the `vix` field (it
  matches the same point's ADD or TICK). That explained why they come in isolated spikes, and showed that ADD was
  not affected. (R002 response)
- **A fix touches behavior next to the bug.** Skipping rejected VIX points also changed how v1 handled negative
  VIX (held unpriced, entry blocked), which moved one exit and one entry by 5 minutes. List and explain such
  changes rather than treating them as noise. (E001)
- **Check whether a proposed experiment tests what it says.** E009 as first written would also have moved every
  10:00 entry to 10:05, mixing persistence with timing. (R002 response)
- **One bad trade can flip a rule's subgroup result.** In v1 the fake −307 trade sat in the positive-gamma FALSE
  group; after E001 the gamma reading for April–August reversed. Re-check rule evidence after every data fix.
  (A004)
- **Run baselines from a clean commit.** A dirty working tree proves local determinism but not reproducibility.
  (A002, A003)
