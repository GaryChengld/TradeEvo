# IR014-A H5 limited screening: possible spot-excursion crossings inside five-minute bars (with the H2 closure)

**EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.** This is a **fixed-VIX spot-excursion screening**. It is not an option-price bound and says nothing about touch order, fills or intrabar volatility. It replaces no original exit or P&L and produces no revised strategy performance. RUN-001, the diagnosis and the S4 verdicts (PCMP1 to PCMP4 inconclusive, PCMP5 fail, zero primary comparisons passed) are untouched; no variant was selected or tuned. Specification (committed before the run): [specification.md](specification.md). Full tables: [tables.md](tables.md).

## 0. H2 closure (owner's conclusion, accepted at commit `a21c217c6ddf70674de3c3ec64cf1b32bc77a8f2`)

C1 conflict waiting has no consistent economic advantage or disadvantage across policies and execution scenarios. No new conflict-resolution rule is supported. H2 is closed; its report and tables are unchanged ([H2 report](../IR014A-H2-conflict-wait/report.md), [closure note](../IR014A-H2-conflict-wait/closure.md)).

## 1. Question and short answer

*While a RUN-001 position was open, could the range of a five-minute bar have taken the held spread's debit to the stop or target level between two close marks?*

**Under the fixed-VIX screening, rarely in Baseline and more often in Conservative, and never in a way that puts both levels in one bar.**

- **Baseline.** A possible stop-level crossing that the close marks did not see appears in 1.4% to 2.3% of assessable pre-exit bars and on 9% to 20% of trades per variant. Only 3 to 5 target exits per variant (4.8% to 14.7%) have such a bar before the recorded win.
- **Both levels.** No bar in any variant or scenario was flagged for both levels (0 in 6,594 Baseline and 4,251 Conservative assessable pre-exit bars, counted per variant), and no exit bar flagged its opposite level (0 of 466).
- **Conservative.** Stop-level flags are much more frequent (5.1% to 8.9% of bars, 29% to 46% of trades). The Conservative stop sits close to the entry value (for a raw credit of 0.50 the stop is at a spread value of about 0.54 against 0.50 at entry; in Baseline it is at 0.925), so small ranges flag it. That reflects the scenario's cost model, consistent with the diagnosis finding that the Conservative loss is mostly scenario friction, and not a sign of large excursions.
- **V06 and V21.** Their positive Baseline totals are not unusually exposed: 5 of 53 V06 target exits (9.4%) and 3 of 54 V21 target exits (5.6%) have a possible earlier stop-level crossing, against 4.8% to 14.7% for the other variants (§4). The screening cannot see inside the missing marks, which is where the D4 concern lives (§5).

## 2. What was done

The 936 zero-delay RUN-001 trades (V01 132, V03 67, V06 74, V11 51, V17 67, V21 77, each in two scenarios) were rebuilt with the existing code from the sealed decisions and geometry and **equal RUN-001's published rows on all 936** (status, reason, trigger, gaps, net bounds). The 341 entries (682 legs) match the sealed premiums with 0 mismatches. The bar view equals the original market view on all 148 dates, and the 148 day files have the same hash as RUN-001's. One run at commit `969afd8` (clean tree, no retry, no date after 2026-11-24 opened).

For each bar that closed while a position was open, the held spread was priced by the existing Java pricer at the bar's high and at its low, with the VIX of that bar-close mark (73,348 extreme-leg prices). Each value passed through the scenario debit rule; a level is flagged if the larger debit reached the stop level (2.00 C) or the smaller reached the target level (0.30 C), inclusive. Bars without a usable candle or VIX are unassessable and were not imputed. Tests: 16 synthetic hand-calculated tests for the screening (154 pass in total, [output](python-test-output.txt)); the mutation check detects 19 of 19 ([output](mutation-check-output.txt)).

## 3. Results (Baseline; Conservative in tables.md)

Counts are per variant. The variants share many dates and spreads, so rows are not additive.

| Variant | Trades | Assessable pre-exit bars | Bars: stop level possible | Bars: target level possible | Both | Trades: stop possible | Trades: target possible |
|---|---|---|---|---|---|---|---|
| V01 | 132 | 1,865 | 43 (2.3%) | 60 (3.2%) | 0 | 23 (17.4%) | 35 (26.5%) |
| V03 | 67 | 906 | 19 (2.1%) | 49 (5.4%) | 0 | 10 (14.9%) | 23 (34.3%) |
| V06 | 74 | 1,035 | 21 (2.0%) | 49 (4.7%) | 0 | 11 (14.9%) | 27 (36.5%) |
| V11 | 51 | 852 | 13 (1.5%) | 31 (3.6%) | 0 | 10 (19.6%) | 20 (39.2%) |
| V17 | 67 | 889 | 14 (1.6%) | 47 (5.3%) | 0 | 8 (11.9%) | 22 (32.8%) |
| V21 | 77 | 1,047 | 15 (1.4%) | 26 (2.5%) | 0 | 7 (9.1%) | 15 (19.5%) |

Conservative (stop level much closer to the entry value): bars with a possible stop-level crossing 21 to 75 (5.1% to 8.9%), trades 15 to 54 (29.4% to 46.3%); target-level bars 7 to 15 (1.1% to 2.7%); both levels 0.

### 3.1 Possible stop-level crossings missed by the close marks

Baseline, by the original exit of the trade (the flag is on a bar before the recorded exit):

| Variant | Target exits | …with a possible earlier stop crossing | Stop exits | …with a possible earlier stop crossing (the stop may have come sooner) | Deadline or unresolved |
|---|---|---|---|---|---|
| V01 | 83 | 4 (4.8%) | 47 | 19 | 0 flagged |
| V03 | 43 | 4 (9.3%) | 24 | 6 | none |
| V06 | 53 | 5 (9.4%) | 21 | 6 | none |
| V11 | 34 | 5 (14.7%) | 17 | 5 | none |
| V17 | 42 | 4 (9.5%) | 25 | 4 | none |
| V21 | 54 | 3 (5.6%) | 23 | 4 | none |

A flag on a target exit means the recorded win might have been a stop; it does not say it would have been (the VIX and the touch order are unknown). A flag on a stop exit changes at most when the stop came. Conservative: 7 to 22 target exits per variant carry such a flag (V03 11 of 19, V06 15 of 24, V21 13 of 24), again driven by the closer stop.

### 3.2 Possible target-level crossings missed by the close marks

Baseline: 26 to 60 bars per variant, on 15 to 35 trades; among stop exits only 0 to 2 per variant (V01 2, V06 1, V11 1, V17 1, V03 and V21 0) have an earlier flagged target-level bar, so a recorded loss might have been a win in at most 2 trades per variant. Most target-level flags fall on trades that later exited at the target anyway (the target may simply have come sooner). Conservative: 7 to 15 bars, 5 to 12 trades.

### 3.3 Bars where both levels may have been crossed

None. Neither scenario flagged a pre-exit bar for both levels, and none of the 466 assessable exit bars (STOP and TARGET exits) flagged its opposite level. The screening therefore never faces the question of which level came first.

### 3.4 Counts by variant, side and scenario

The by-side tables are in [tables.md](tables.md). Flagged trades occur on both sides; V06's five flagged target exits are four PCS and one CCS, V21's three are one PCS and two CCS.

## 4. Gap exposure and unassessable observations (item 5)

- The bars the screening could not assess are exactly the RUN-001 gap marks: 21 to 36 per policy (V01 131) in Baseline, on the same 18 to 23 trades (V01 46) that RUN-001 reports as gap-exposed. By reason: VIX row missing, VIX value missing, VIX out of range (V01 only) and one candle missing (V21). No trade had no assessable bar; 32 to 54 per policy (V01 86) were assessed on every bar.
- Of the 14 to 18 gap-exposed target exits per policy, 1 to 3 have a flagged bar outside the gaps (V06 2 of 18, V21 2 of 17), against 3 of 35 and 1 of 37 non-gap target exits.
- **The screening is blind inside the gaps.** The original H5 concern was a stop hidden in the missing marks; those bars are unassessable here, so the screening neither supports nor removes it.

## 5. Particular exposure of the V06 and V21 positive results (item 6)

Baseline original totals (resolved trades): V06 +482.11, V21 +311.86 (the others are negative). Target exits carry the wins.

| Variant | Target exits | Flagged (possible earlier stop-level crossing) | Original net of the flagged trades | Gap-exposed target exits (original net) |
|---|---|---|---|---|
| V06 | 53 | 5 (9.4%) | +154.93 | 18 (+606.12) |
| V21 | 54 | 3 (5.6%) | +107.65 | 17 (+531.26) |
| V03 | 43 | 4 (9.3%) | +135.71 | 15 (+541.16) |
| V17 | 42 | 4 (9.5%) | +135.71 | 14 (+504.61) |
| V11 | 34 | 5 (14.7%) | +143.25 | 15 (+485.15) |
| V01 | 83 | 4 (4.8%) | +130.17 | 36 (+963.91) |

The dollar figures are the **original** results of the flagged trades, shown only to size what is exposed; they are not a revised performance, and no stop was substituted. Reading: V06's and V21's flagged shares (9.4% and 5.6%) sit inside the range of the other variants (4.8% to 14.7%); they are not exposed more than the others. The earlier diagnosis (D4) illustrated that about 6 replacements for V06 and about 4 for V21 would remove their Baseline totals; the screening flags 5 and 3 target exits, none of which is shown to be a stop. That comparison of counts is illustrative only: a flag is a possibility under a fixed VIX, and the screening cannot see the 35 and 36 unassessable bars of V06 and V21, which lie in the trades the D4 arithmetic was about. In Conservative every variant has a negative total, and the flags (V06 15 of 24, V21 13 of 24 target exits) mainly reflect the closer stop.

## 6. What this does and does not show

Shown: with the fixed-VIX screening, close marks missed a possible stop-level crossing on a small share of Baseline bars and a minority of Baseline target exits; no bar was flagged for both levels; V06 and V21 are not more exposed than the other variants; in Conservative the stop is close enough that flags are common.

Not shown, not claimed: that any flagged level was actually reached; the time, order or price of any touch; that the original exits or P&L are wrong or right; any revised performance; any rule or variant.

Limitations:

1. **Fixed VIX.** The VIX moved inside each bar and may have moved against the spot extreme; pricing the extremes with the bar-close VIX can understate or overstate the model value. Absence of a flag is not evidence the level was not reached.
2. High and low carry no time and no order. 3. No quotes or fills; nothing about stop-order execution.
4. Blind where RUN-001 had gaps (unassessable bars).
5. The spread value is assumed monotone in spot within a bar; interior extremes are not examined.
6. Model-priced, one period, the policies share dates, no confirmation sample.

What a stronger H5 would need is unchanged from the [data note](../IR014A-H2-conflict-wait/h5-data-availability.md): one-minute or finer SPX, an intrabar VIX series and option quotes. It is not requested here.

## 7. Events

The run went through once, without failure. The Java classpath was assembled as in the H2 study (compiled classes plus the Jackson 2.19.4 jars from the local repository; adapter and pricer class hashes identical to RUN-001's).

## 8. Artifacts

| Item | Location |
|---|---|
| Specification | [specification.md](specification.md) |
| Report and tables | this file, [tables.md](tables.md) (from [make_tables.py](make_tables.py)) |
| Aggregate results | [h5-screening-results-aggregate.json](h5-screening-results-aggregate.json) (sha256 `dd4e29df…d2fe`), manifest [h5-screening-run-manifest.json](h5-screening-run-manifest.json) (`7f070521…031f`) |
| Tests and mutation check | [python-test-output.txt](python-test-output.txt), [mutation_check.py](mutation_check.py), [mutation-check-output.txt](mutation-check-output.txt) |
| External, not published | `C:\Workspaces\sharedData\IRACS\runs\IR014-A-H5-SCREENING-RUN-001\observations.jsonl` (one row per trade and scenario) |
| Code | `src/python/iracs/excursion.py`, `tools/ir014a_h5_screening.py`, `tests/test_ir014a_h5_screening.py` |

Stopped for scientific review. H1, H3, H4, H6, IR013, IR014-B, any rerun, any new date, any new policy and any merge to main need the owner's authorization.
