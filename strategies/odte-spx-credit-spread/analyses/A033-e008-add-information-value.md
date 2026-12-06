# A033 — E008: ADD Information Value & Randomized Control, one scoring

**Human decision: APPROVED (user, 2026-12-06).** E008 is **CLOSED — MIXED / INCONCLUSIVE** (mixed trigger **M4**),
with **REACH ADEQUATE**.
- Version 22 (arm B, ADD weights 0) is **EXPERIMENTAL / NOT ADOPTED**. v3 stays the official baseline.
- ADD is marked **PRIORITY FOR FURTHER INVESTIGATION**. Follow-up: E022 (ADD Confirmation Threshold & Neutral Zone),
  design approved separately.
- Not rerun: coverage, parity, the randomized backtests and the scoring. No definition, seed, criterion or period is
  changed. No formal output was modified or overwritten.

**Research conclusion.**
- Real ADD shows **no clear combined profit advantage over the primary random control** (shuffled ADD, arm D): its
  combined rank is 0.363 and it is below the shuffle median in all four pricing cells.
- The **ADD-binding trades** (the 57 trades that need ADD's point to open) have worse combined economics and higher
  tail risk than the other 54.
- But the two periods **reverse** (development rank 0.170, reference 0.851), so this **does not show that ADD has no
  value**, and no equivalence is claimed.

## 1. Metadata

- **Analysis ID:** A033. **Experiment:** E008 ([design](../experiments/E008-add-information-value.md), revision 2,
  frozen, SHA-256 `fefc25e4d0fa790b6e419eb129974f446437118499eb0bdfc8961ebdd4c6c1d5`).
- **Strategy:** `odte-spx-credit-spread`; v3 the official baseline.
- **Category:** RULE_INFORMATION, exploratory, opened data (2026-04-01..2026-11-24; 146 valid days: development 95,
  reference 51). No sealed data was read.
- **Implementation:** `044701f119329e01e53ffa192a4980972b69247b`, run from a clean clone (`core.autocrlf` false in
  the clone), JAR SHA-256 `9706f7d2e422a8a0e042cb4504f8c408e17525bc3006a886586a9680f876e056`.
- **Arms:** A v3; B v22 (ADD weights 0); C random ADD per step (1000 seeds, auxiliary); D ADD shuffled across days
  within each period (1000 seeds, primary control). Four pricing cells a1.0-b1.0 (base), a0.6-b0.6, a0.6-b1.0,
  a1.0-b0.6, which re-price the same decisions and are not independent samples.

## 2. The record

All formal outputs are in `C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E008/` (read-only file attributes).
The small records are also kept byte for byte in [research/E008/](../research/E008/) (§10).

| Step | File | SHA-256 |
|---|---|---|
| Seed manifest (Phase 2A) | `phase2/manifest.json` | `585206a66138d7181b7554e5993f473702b2460149fede068c1178971490d6a4` |
| Outcome-free coverage (Phase 2A) | `phase2/coverage-full.json` / `coverage-summary.json` | `3dfa234dacdbd3f622e5852aeefb1222794d1c5165837c853fbd3da89b9f6e7d` / `6529babd65dd8e60df6672ce8695a908a533a8585ef9f97c2cdc631c81e55fec` |
| Parity-seed check (Phase 2B, INCOMPLETE by design) | `phase2/check.json` | `ff1d84511f288f7f317001ba2d0d975f0c231e9f2ad7eea0f489cc70d12cd270` |
| Provenance (Phase 2 and Phase 3, identical bytes) | `phase2/provenance.json`, `phase3/provenance.json` | `d4c668999ddcc00aff5e4234742f5a39eb1add9f22033577092e19b0f5d7c331` |
| Reach decision (before any economics) | `phase3/reach-decision.json` | `8dc96fc3df02df322f8bb74b0f2bee205d7bdb527952d459bfff3ccc159d8b17` |
| Full integrity check | `phase3/check-full.json` | `53fe328a86fb495bf1be0f6c6e9666ca7603a1dceb691bd66b0090c97de39451` |
| The one formal scoring | `phase3/score-full.json` / `score-summary.json` | `7fa06929af0711b29df1b80b04ca8432ee2bdd96874a86d8911f7a6c5fc2e63e` / `386bd6425e222353ccd125eab365a3e5b319661ca7c4ede15a36da5e3e73dc4f` |
| Descriptive analysis | `phase3/descriptive-analysis.json` | `bcceaba761a92dfae98db5ba9c14d65adefd0c7ce0c6b8f6aeaed14283342403` |
| Integrity supplement / runtime report | `phase3/integrity-supplement.json` / `runtime-report.json` | `f204155a497b4bd52977ecfec9bc7ebbd65460d80a8c9a5ea5bdb368b8713fe1` / `297469def0ff2cf400c3b943a68acf94de188c38b6b7f4063084ffdcfc6081ac` |
| Review tables and their inputs | `phase3/review-tables.md`, `review-descriptive-metrics.json`, `review-ablation-daily.json`, `review-per-seed-metrics.json` | `c362e9b8…09860`, `253c5f9e…11f87d`, `5b99afcd…2863e`, `da062b44…a307` |
| Review text (Chinese) | `phase3/E008-Phase-3-Scoring-Review.md` | `2ff81b25cf37c7a39514fb9160bcc7addab2100d00c1322c85b6430973eda5cd` |
| Phase 3 log | `phase3/phase3.log` | `430f14ecd0883bfd0ca72ec26594ca9e7cf42119930e04880b72ccfff7282ad9` |
| Storage manifests | `storage-phase2.json` (279 files), `storage-phase3.json` (8,063 files), `storage-phase3-final.json` | `e178cb2c6915e0cf75d4b556d73c700b7d0f2b8c3f86b1f143f650fe9d3d1f8c`, `8d386996dd0f0611afaa9a9ee1fc1543f02be06d065831f10df129b9eeca49ad`, `22df3d4468e3c1e46dfa8b77eb7fd5d9024187e1a68e724f26aec59937560126` |
| Storage verification | `storage-phase3-final-verification.json` | `4b6d2b7668a4d9ffba315236ae0c64029f24737a9eb8b33ed754bbe6cb99bbc6` |
| Tolerance cross-check (closing, new) | [research/E008/closing/tolerance-check.json](../research/E008/closing/tolerance-check.json) / `.py` | `14e273d5865775346a6459a9da7678412d53da5cd6f31329a7b4867052ca03df` / `1949a6c4505dc4eaa09755154ddae6d4884458bd928ab3f917f012ff830ab96f` |

- **Review files from more than one session.** The review tables, their inputs, the integrity supplement, the
  runtime report, the Chinese review text and `storage-phase3-final.json` with its verification were written during
  the Phase 3 review alongside the files listed in the scoring session's own notes. All are listed in
  `storage-phase3.json` (every one of the 8,063 files on disk, none unlisted, checked at closing), their figures agree
  with `score-full.json`, and none is an input to the formal scoring.

## 3. Process and integrity

- **ACCEPTED PROCESS DEVIATION (Phase 2).** One pinned run file (`c748fa3a`) was parsed for its strategy keys before
  the provenance check; its SHA-256 was verified afterwards and matched. The user accepted this as a deviation. The
  process is **not** described as fully compliant with verify-before-parse. Phase 3 and later work follow verify
  provenance → parse → project → execute → score.
- **Reach decided before economics:** REACH ADEQUATE, recorded at 2026-12-06T14:23:41Z, before any Phase 3 economic
  result was read, and not changed afterwards. Facts: 57/111 decision-binding trades, 3,948 pivotal steps on 116/146
  days, 2,045 reachable identities, 846 identities selected by the frozen seeds, 1000/1000 unique sequences per arm,
  no seed identical to v3, 688/1000 arm D seeds in the frequency band. It does **not** mean adequate statistical
  power, 1000 independent market samples, or forward-validation power.
- **Execution:** 7,960 new seed-cell runs and 48 reused Phase 2 records (A, B and 10 parity seeds per cell, copied
  byte for byte and re-verified by the batch's resume check), **0 FAILED**.
- **Phase 3 integrity: all PASS.** 2,002 records per cell, none missing, none duplicated, none truncated; 846 identities
  in every cell; P5, P6, P7 and engine = independent Python replay over all 8,000 seed-cells; config, manifest and data
  hashes bound; the daily decomposition identity held in every cell.
- **The formal scoring ran exactly once** (822 s; `runtime-report.json`: `formalScoreInvocations` 1).
- **Storage:** `storage --verify` PASS for Phase 2 (279 files) and Phase 3 (8,063 files, 721.8 MB), rechecked at
  closing (§10).

## 4. Formal result (design §9, fixed in advance)

**MIXED / INCONCLUSIVE, trigger M4.**

| Check | Result | Check | Result |
|---|---|---|---|
| P1–P4 | false | P5 | true |
| N1, N2, N5 | false | N3, N4 | true |
| R1 (D rank 0.363 in [1/4, 3/4]) | true | R2 (v3 drawdown 1,058.46 > D P95 1,028.14) | true |
| R3 (reference drawdown 199.13 < D median 220.90) | false | Mixed trigger | M4 |

- **The rank is not a p-value.** It is v3's position in a conditional randomization distribution on the same
  sessions.
- **No equivalence claim:** no label shows that real and random ADD are equivalent, or that ADD has zero effect.
- **No random seed is recommended**, and no seed is a candidate.

## 5. Real ADD against the random controls (net P&L ranks, formal tolerance)

| Cell | v3 combined net | D rank combined / dev / ref | C rank combined / dev / ref | v3 vs D median |
|---|---|---|---|---|
| a1.0-b1.0 | 286.18 | **0.363** / **0.170** / **0.851** | 0.917 / 0.812 / 0.860 | below (409.52) |
| a0.6-b0.6 | −437.13 | 0.275 / 0.090 / 0.875 | 0.902 / 0.699 / 0.907 | below (−321.33) |
| a0.6-b1.0 | −3,611.86 | 0.205 / 0.000 / 0.989 | 0.681 / 0.098 / 0.994 | below (−3,416.22) |
| a1.0-b0.6 | 2,201.83 | 0.035 / 0.013 / 0.766 | 0.021 / 0.008 / 0.689 | below (2,698.36) |

- **Real ADD is below the shuffle median in all four pricing cells.** No rank has a tie.
- **Base cell practical gap:** v3 minus the D median −123.34 USD (−0.84 per valid day); minus the D mean −127.76; v3
  minus the C median +395.17 (+2.71 per day).
- **Frequency-matched shuffle:** the 688 arm D seeds with 106–116 trades give v3 a rank of **0.371** (median 407.86).
  By period: development 825 seeds in 66–72 trades, rank 0.172; reference 469 seeds in 40–44 trades, rank 0.881.
  Matching the frequency does not change the reading. Arm C trades 119–123 times and has no seed in the band.
- **Arm C** is the auxiliary control: v3 beats it in three cells but not in a1.0-b0.6 (0.021); random ADD also trades
  more often than v3.

## 6. ADD-binding trades (base cell, combined; observational)

| Group (mutually exclusive, 111 in all) | Trades | Net USD | Per trade | Win rate | Stop rate | ≤5 / ≤10 min stops | Gross overshoot |
|---|---|---|---|---|---|---|---|
| G1 decision-binding (needs ADD's point) | **57** | **−531.04** | −9.32 | 61.4 % | 38.6 % | 3 / 5 | **658.33** |
| G2 ADD TRUE, not binding | 17 | +258.48 | +15.20 | 76.5 % | 23.5 % | 1 / 1 | 58.21 |
| G3 own-side ADD not TRUE | 37 | +558.73 | +15.10 | 78.4 % | 21.6 % | 0 / 0 | 126.50 |

- **Binding 57/111; binding net −531.04; non-binding (G2 + G3, 54 trades) +817.21.** The non-binding stop rate is
  22.2 %.
- **The binding trades hold 658.33 of the 843.04 gross stop overshoot (78.1 %)**, and 3 of v3's 4 stops within 5
  minutes.
- By period: development 42 trades −924.27 (stop rate 47.6 %), reference 15 trades +393.24 (13.3 %). By side: CALL 26
  trades −225.91, PUT 31 trades −305.12.
- G1 has the lowest per-trade result in every cell; in a1.0-b0.6 it is net positive (+478.23) but still the lowest per
  trade.
- **This grouping is observational.** The groups differ in entry time, side, rule combination and market; the
  differences are not ADD's causal contribution.

## 7. Arm B (ADD weights 0, v22; descriptive reading NOT DISTINGUISHED)

| Cell | B − A combined | per day [5-day block 95 % interval] | development | reference |
|---|---|---|---|---|
| a1.0-b1.0 | **+508.06** | +3.48 [−4.22, +10.76] | +749.80 | **−241.74** |
| a0.6-b0.6 | +420.92 | +2.88 [−1.61, +7.16] | +547.84 | −126.91 |
| a0.6-b1.0 | +1,023.64 | +7.01 [+0.60, +12.97] | +1,131.06 | −107.42 |
| a1.0-b0.6 | +133.16 | +0.91 [−5.22, +6.58] | +246.29 | −113.12 |

- **Reference worsens in all four cells**; development improves in all four.
- **Formal reading: NOT DISTINGUISHED** (the base interval contains 0). The intervals are descriptive.
- **Trade retention 87/111 = 78.4 %**, below the 80 % lower bound used by the A021 protocol.
- Base: max drawdown 1,058.46 → 322.95; gross overshoot 843.04 → 353 (rounded); worst trade −189.82 → −131.31.
- **Decomposition (base, exact per day):** filter effect (removing the 57 binding trades, F − A) +531.04;
  reselection effect (B − F) −22.98. 24 days become NO_TRADE (v3 net there −278.14); 33 binding trades are replaced
  by later entries (15 same side, 18 opposite side; v3 −252.89 on those days, B −22.98); no earlier entry; the 54
  non-binding trades are unchanged. This matches D012's observation that later replacements are often worse on the
  path, but here their relative P&L changes sign between periods.
- **Rule alignment:** ADD moves with SPX, as VWAP and exhaustion do. A − D measures ADD's overall incremental value
  inside v3's score, not its standalone predictive power; arm B changes the whole entry-selection mechanism.

## 8. Risk (base, combined; descriptive)

- v3 max drawdown 1,058.46 against D median 641.70 (P95 1,028.14); worse than 961 of 1000 D seeds.
- Worst single trade −189.82, worse than all 1000 C and all 1000 D seeds.
- Stops within 5 / 10 minutes: 4 / 6 against D medians 2 / 4 (more than 958 / 930 seeds).
- Gross overshoot 843.04 against D median 612.73 (above 997 seeds); per stop 24.80 against 17.33.
- Reference counter-example: reference drawdown 199.13 is below the D median 220.90.

## 9. Tolerance cross-check (closing)

- **Question:** the formal ranks use a 10⁻⁶ USD tolerance on exact fractions; the descriptive analysis counted
  below / equal / above at 10⁻⁹ on floats. Does that change a conclusion?
- **Method:** [research/E008/closing/tolerance-check.py](../research/E008/closing/tolerance-check.py) reads only the
  fixed `score-full.json` and `descriptive-analysis.json` (hash-checked first) and compares every metric rank present
  in both (648), plus the 24 formal endpoint ranks against the descriptive net-P&L counts. Nothing is regenerated.
- **Result:** all 24 endpoint ranks agree exactly (below and tie counts). Of the 648 metric ranks, 4 differ, all the
  same case: one arm C seed whose combined mean `distanceAt30mEm` lies within 10⁻⁶ but not within 10⁻⁹ of v3's
  (a pricing-independent path measure, so the same in all four cells): rank 0.6945 with one tie (formal) against 0.695
  with none (descriptive). **No conclusion changes.** The formal figures in this record are the 10⁻⁶ ones.

## 10. Storage, backup and closing verification

- **BACKUP NOT AVAILABLE (known risk).** The full E008 data (seed records about 616 MB, 8,063 Phase 3 files) exist
  only in `sharedData/E008` on drive C:. No second verified location was available (drive enumeration hangs on this
  machine). The repository keeps only the small records listed below. Losing drive C: would lose the seed records;
  the scoring could then only be reproduced by rerunning the frozen manifest.
- **Small records in the repository** ([research/E008/](../research/E008/)), byte for byte (marked `-text` so line
  endings are not converted): Phase 2 `coverage-summary.json`, `provenance.json`, `phase2.log`, `manifest.sha256`;
  Phase 3 `reach-decision.json`, `provenance.json`, `check-full.json`, `score-summary.json`, `runtime-report.json`,
  `integrity-supplement.json`, `phase3.log`, the five execution scripts; `storage-phase3-final-verification.json`.
  Large files (`score-full.json`, coverage, manifest, seed records) are not committed.
- **Closing verification:** the closing commit is checked in a fresh clone (every committed record equal to its
  sharedData original by SHA-256) and `storage --verify` is run again for Phase 2 and Phase 3; results are in the
  closing review.

## 11. Limitations

- Opened data, one sample; development and reference both opened; the four cells are not independent; at about
  55 USD daily standard deviation (A021) a few USD per day cannot be resolved.
- Model marks, not quotes; path measures from five-minute candles.
- The randomization breaks ADD's alignment with the other rules; A − D mixes information with that mechanical effect.
- ADD level only (not changes or size); one rule only.
- Groups and the frequency band are descriptive.
- Design-stage finding of E022 (2026-12-06): 10 ADD points before 2026-09-14 appear to hold VIX values (the ADD side of
  D008), and timestamps before 2026-04-20 were wall-clock labels. They affect real ADD in every E008 arm in the same
  recorded way; E008 is not rerun for them.

## 12. Decision

- **E008 CLOSED — MIXED / INCONCLUSIVE (M4), REACH ADEQUATE.**
- v3 unchanged and the official baseline; v22 EXPERIMENTAL / NOT ADOPTED; no ADD weight, threshold or rule change
  from E008.
- ADD: **PRIORITY FOR FURTHER INVESTIGATION** — keep, remove and redesign all remain open. Follow-up E022 (threshold
  and neutral zone, one pre-registered primary candidate), exploratory; any candidate needs A021/A022 forward
  validation.
- Not recommended: deleting ADD early, raising its weight, or any random seed.
- A021/A022 and the seal unchanged; Track B unaffected; M019–M021 stay BACKLOG.
