# V002 r5 quantitative mechanism analysis — ER-09 and ER-10

## Authorization and identity

Owner-authorized offline research support for `v002-r5-exploratory-001`, with no new strategy decisions or executions. StrategyResearch reference `dfd244a0f1c550c3ab66ba67f643656c0921e974`, frozen strategy `ceabb539e313e7a03694e6b6f98583b9df845628`, E1 `8ccd72c291f933b224c36234b95944e2bbe30843`, S1 `ec7187825dc77f9589b3acddac7dadff3e807a33`, E2 `dd890e67b34562e8376b6dd2b2f98fd67a376ff6`. Original execution source `ecbdd58f55d1d30b62913edba080d41fbf03f9a2`, evidence generator `52a3dcf3abaa3ad1785084324b756b63c5bf1d31`, original publication `c2245e9bf2406c8dadba3872db427fd9395cd467`, extension and starting TradeEVO checkpoint `a42cc7e842bcba12f9b24a5c553e0249440d79a8`.

**Status: PARTIAL_DESCRIPTIVE_EVIDENCE.** The package contains all Q1–Q8 and ER-10 output families, with specific remaining analytical gaps. It is available for Coordinator review. It does not establish original matched hypothesis criteria, scientific validation or readiness for research closure.

## Methodology and evidence integrity

The prospective plan in `scripts/v002-quantitative-plan.json` was frozen before calculations. Plan SHA-256 `1de1d92fbbd59ea4f7e48c15f83baf1427d413c19a010ce66017cdc4da7dc7dc`. The entire historical population was previously observed. Comparisons are descriptive or post-hoc exploratory. No inference or confidence intervals are claimed. Adjacent horizons, opposite sides, shared variants and repeated holding checks are dependent. Exact same-session/time/side state strata had no overlap. The conditional tables are stratified descriptions and cannot estimate an adjusted effect.

Analysis 001 stopped at blank daily run IDs for nonexecuted calendar rows. The failed receipt was preserved. Analysis 002 uses the 592 populated run IDs, all 148 sessions and 161 trades. The two input ZIP hashes and all included checksums were verified before and after analyses. All 148 accessed raw archive hashes matched the pinned population before and after. Original summary hashes matched, and no journal was accessed directly. Entire original journal directories were not independently byte-verified. All 80,640 original decision-side rows and 42,624 entry-window identities were unique by their specified keys, 10,656 per variant in the original extension. All 255,744 forward horizon identities, 1,774 position checks and 10,644 position-check/horizon identities joined. No changes to the original archive or execution results.

## Q1 — Candidate geometry

6,461 recorded assessments: 4,985 below floor, 1,302 other floor-eligible and 174 side-selected. Of the latter, 161 were actually selected for trades; 13 did not trade. The recorded candidate counts by cushion band reproduce the prior census.

| Cushion | Below floor | Floor passing |
|---|---:|---:|
| <= 0.40 | 0 | 1,040 |
| (0.40, 0.70] | 351 | 415 |
| > 0.70 | 4,634 | 21 |

All 174 recorded candidate contexts had a candidate above 0.70; seven had one passing the floor and seven had one passing all three recorded numerical floor, ceiling and placement predicates. A numerical predicate pass does not establish selection eligibility or independent opportunity. Structural-reference summary distinguishes recorded availability, qualification and selection; it counts assessments and contexts. The package provides candidate and context distributions with continuous credit, distance, scale and cushion measurements. Full selection rank and complete alternative-by-alternative deltas remain partial. There is no generation of missing grid points, no quote repricing and no alternative selection rule.

## Q2 — Entry geometry and R2

All 161 entries were unstructured, 156 were in (0.40, 0.70] and five exceeded 0.70 (all E-0/H). Trade grouping retains actual competing exits and terminal labels. There were 65 E-0/H R2 outcomes across 143 actual trades. Exit categories, time, VIX bands and side/state appear in the tables; no causal adjustment or survival estimate is claimed. Small groups, especially E-P and single-exit categories, are descriptive only. Actual observation termination at another exit cannot establish future R2 absence.

## Q3 — Deep break and recovery

All 65 R2 records have first observed deep-boundary condition equal to the recorded exit decision. Recorded nominal entry-to-exit minutes give median 20, 11 at five minutes, 22 within ten, 34 within twenty and nine beyond 60 minutes. The previous 12/23/35 figures differ by one; no source was changed. The >=15-point preceding 15-minute adverse movement appears in five of seven full-width terminal R2 cases and 11 of the other 58 (10 OTM, one partial ITM), compared with the reported 10. This is post-hoc descriptive only. R2 recovery observations include 40 returns to entry price, 60 observed recoveries above the time-changing deep boundary, 52 above pressure; one R2 recovery window is incomplete. Missing recovery observations cannot prove no event occurred.

Frozen section 3.3 defines ordinary cushion by fixed entry spot and VIX, and the remaining-slot square-root scale. The current VIX changes late-hold cushion and valuation, not ordinary R2 cushion. The decomposition uses signed raw spot movement, signed strike distance, constant entry denominator and time-changing entry-VIX denominator. Sequential price then time substitution is order-dependent. Actual recorded check cushion differs from the reconstructed time-changing cushion by at most 3.33e-16. At session close cushion is undefined. This is a mathematical decomposition, not estimation of causal market effects. Forward horizons start at the actual nominal exit decision with its cutoff; actual close/fill/settlement timestamps are retained separately. The ordinary five-minute market reference is separate from conditionally selected pre-R2 adverse moves. Further work is needed for fully exposure-contained preceding windows, first recovery against each fixed denominator, consecutive intervals and exact post-fill path comparisons.

## Q4 — Market-state forward paths

255,232 complete, 464 incomplete and 48 reference-unavailable paths. Complete-path event rates for the retrospective 30-minute >=1 ruler excursion are below. Intrabar statistics require a complete nonempty whole-post-cutoff extreme grid. Extreme ordering is unknown. Time-to-extremum fields are used; first-excursion times remain unavailable from the compact evidence.

| E-0/H state | Events | Complete denominator | Previously reported denominator |
|---|---:|---:|---:|
| QUIET | 1,136 | 5,566 | 5,572 |
| DEFICIT | 447 | 1,595 | 1,595 |
| BUILDING_OBSERVED | 478 | 1,649 | 1,652 |
| CONFLICTED_DATA | 23 | 122 | 124 |
| CONFLICTED_UNRESOLVED | 395 | 1,710 | 1,713 |
| CONFLICTED combined | 418 | 1,832 | 1,837 |

The reported event counts reproduce. Denominators are corrected. A separate independent streaming scan verifies every E-0/H state numerator and denominator. Session-state summaries are available with per-session counts, means, medians and rates. Exact within-session nominal/side strata have no mixed-state support, so no adjusted estimate is reported. The original E-H2 criterion specifically requires adverse excursion after BUILDING versus non-BUILDING at matched time and cushion. Unmatched forward distributions do not satisfy it. Other native participation and persistence criteria remain incomplete. The archive lacks qualified SPY interval volume. ADD outcomes and missingness are separately retained by variant. No genuinely unseen holdout exists.

## Q5 — S1

| Variant | Checks | Defined | Undefined |
|---|---:|---:|---:|
| E-0/H | 1,591 | 1,199 | 392 |
| E-P/H1 | 63 | 48 | 15 |
| E-P/H2 | 63 | 48 | 15 |
| E-P/H3 | 57 | 39 | 18 |

All 440 undefined checks carry the recorded ZERO_ELAPSED_SLOT reason; no undefined Z_F became zero. S1 selects earliest occurrence of the most favorable eligible close, with elapsed clock slots from that occurrence, so a later exact tie is a defined genuine zero when elapsed time is positive. The package contains recorded check joins, per-variant descriptive correlations, forward summaries, age/cushion strata and age/exit-relative trajectories with contributing run counts. No predictive model or diagnostic threshold was developed. Joint forward correlation and exact incremental-information assessment remain insufficient; repeated checks are dependent.

## Q6 — Terminal payoff and sensitivity

All eight E-0/H full-width terminal date identities reconcile. Decimal paired terminal intrinsic gross minus actual gross arithmetic is calculated on original entered contracts. It is not a holding comparator. R2 gross -4116.35598648209463 USD; fees 390; fee-adjusted -4506.35598648209463. Terminal OTM +6032.6435024342159300; partial-width -1367.1415105723058500; full-width -6234.7327919706586100; total -1569.2308001087485300. The prior R2 reported gross/fee-adjusted figures differ approximately 0.034 USD from the exact aggregate, consistent with individual rounding (not independently established as the source of the difference). Terminal amounts reproduce to cent-scale. R2 paired difference +2547.1251863733461000. Removing any single R2 trade/session leaves a positive descriptive difference (+2309.2020645691747000 to +3405.5739241551947600); no sign changes. E-0/H paired difference +4691.0914393541761150; leave-one-out range +4237.7467284197031150 to +5662.7719603435293450. Original E-0/H gross sign changes under two single removals, known-fee-adjusted sign under none. These are sensitivity arithmetic, with all original trades still included in the official population.

## Q7 — Duration and costs

161 trades, 349 orders, 642 fills and 642 fee receipts reconcile by recorded IDs. Each fill matches an order and a fee. Each trade's gross less fees matches known-fee adjusted P&L exactly. E-0/H gross -183.688067940800035, fees 855, adjusted -1038.688067940800035 USD. Known fees account for about 82.3% of the magnitude of that adjusted loss. Complete net unavailable due to unqualified residual settlement charges. E-P/H1 and H2 each gross 127.978699097651292, fees 36, adjusted 91.978699097651292; H3 gross 123.584189809890595, fees 36, adjusted 87.584189809890595. Duration and fee/credit summaries retain actual timestamps and variant separation. They are not an inference about fee causation or improved alternative holding.

## Q8 — Original requirement mapping

36 question IDs, 23 hypothesis IDs and eight kill-test IDs are present, with original comparison criteria and evidence/dependency references in the external package. The question mapping uses the pinned research report's intent labels and frozen section references; it does not reproduce the full private specification. Unsupported comparator/ablation and matched null obligations remain unavailable. Original criterion coverage is partial. All 15 CR-H17 through CR-H31 review findings have an evidence mapping, without final research disposition. CR-H30 retains 161 final-market records marked NOT_REACHED; no LATE_HOLD transition, with original residual settlement exposure intact.

## ER-10 — ADD provenance

11,254 numeric observations among 12,221 rows; 967 null or absent. JSON numeric types: 11,244 integer tokens and ten decimal tokens (all ten noninteger-valued). Among 10,993 numeric ADD rows with numeric same-record VIX, two exact matches occurred. Numeric label duplicate count and conflicting label count are zero; within-session repeated numeric values total 1,247. Pinned June 22 observation is a decimal in `market_data.other_indexes_history[13].add`, label 09:59, exact equality with the same record's VIX. The nearby ADD values differ from VIX. The actual archive record remains unchanged. H1/H2 source and target slot 6, H3 source slot 6 and target slot 7, modeled availability 10:00:30. Six decision-side aligned-current references are confirmed in the existing special-session trace; later snapshots carry possible baseline membership and recorded feed/alpha outcomes, with no direct comparison-sample reference observed in this trace. The source-specific exact trace supersedes the preliminary string-label match column. Producer acquisition, instrument mapping, clock and overwrite semantics are unavailable. Historical reader mapping uses the direct `add` key and separate `vix` key. Disposition SUSPICIOUS_VALUE_PROVENANCE_UNRESOLVED. The exact numeric match warrants source investigation but does not prove contamination.

Timing reconciliation: usable prefix 10,698, 10,551 after source cutoff, 147 own-slot cutoff-available. H1/H2 assignments 147/146; H3 15 (delayed targets must remain within the grid). H1/H2/H3 actual aligned snapshots 15 each; seven determinate-alpha sessions each. H3 delays already accepted own-slot samples. It does not admit a record rejected by own-slot cutoff. Native availability remains unqualified.

## Verification, tooling and artifact

`python -m unittest discover -s scripts -p "test_v002*.py" -q` ran 15 tests successfully (10 new, five inherited). No Java production changes or backtest regression execution. Independent checks covered candidate counts, original trade identity and Decimal accounting, and a streaming complete-path census. This controlled test suite is partial relative to the full requested test matrix (additional provenance, cross-file, decomposition and trajectory fixtures remain useful). All external package checksums and ZIP members verified. The analysis and packaging source checksums are recorded in the receipt and manifest.

Output directory `C:\Workspaces\sharedData\ODTE-SPX\V002\backtest-restuls\v002-r5-exploratory-001\quantitative-mechanism-analysis-002`. ZIP sibling `quantitative-mechanism-analysis-002.zip`, 1,245,880 bytes, 61 files, 60/60 member checksums, SHA-256 `80ae900423bd4d30228c3db6523dd28ab23d8f9129474caaa3fcbccdd737dd5b`. The package has structured output tables, plan, input register, receipt, manifest, tests, dictionary, limitations, discrepancies and mapping; original raw evidence is external. The owner may transfer it together with the prior packages. No transfer to Claude was performed.

Reproduction uses `python scripts/v002-quantitative-analysis.py <original-run-directory> --identity <new-unused-id> --requirements <local-Q8-mapping.json>` followed by `python scripts/v002-quantitative-package.py <new-analysis-directory>`. Supply authoritative mapping from pinned private report questions, hypothesis/kill-test definitions and research checkpoint. The bulk outputs and private mapping stay external. Both stages use create-only files.

## Remaining work and status

Several requested calculations are represented by descriptive summaries or partial fields rather than the full requested analyses. In particular, Q1 within-context rank and exact alternatives, Q2 meaningful overlap-based adjustment, Q3 complete pre/post-fill trajectory and fixed-boundary recovery, Q4 additional original-criterion comparisons and first-excursion timing, Q5 joint forward associations and incremental-information support, Q8 exact question-level requirement reconciliation and ER10 full source producer evidence remain open. No material engineering defect in the historical run was established. The discrepancies above require Coordinator review, and the same-record ADD/VIX match requires producer-level provenance evidence. No source data corrected, no new backtest, no alternative strategy, no production strategy modification, no parameter change and no StrategyResearch changes. V002 research remains open.

The published analysis source differs from the executed working file only by removal of the trailing blank line and Git's line-ending normalization. The execution receipt preserves the exact executed file hash.

## Consolidated quantitative addendum — final handoff identity 003

The partial 002 checkpoint remains intact. The new prospective addendum plan SHA-256 is `b2f89c9261fbf43ba84ea2e90bf95aa97607f97bfc81828eddcbc7f93d91a5b1`. The added comparisons were defined before executing them. They are post-hoc exploratory on the already observed population. Package 003 includes the original derived analysis tables and additional results. Use package 003 with the original research-handoff and historical evidence-extension packages; package 002 is retained for audit. The addendum source and plan are in `scripts/v002-quantitative-addendum.py` and `scripts/v002-quantitative-addendum-plan.json`.

- Q1 adds all 6,461 context-relative recorded candidate deltas in credit, short-strike distance and cushion, with independent predicates and actual selection identities. Frozen selection rank is not reconstructed from a single geometry measure.
- Q2 adds 30 coarse entry-state/side/time/VIX comparison cells, of which ten have both actual R2 and other exit outcomes. Sparse and unmatched cells remain; this is descriptive common-support evidence, not causal adjustment or a survival result.
- Q3 adds 644 pre-exit 5/10/15/30-minute window records with actual fill-time exposure classification, 644 first observed recovery records for fixed entry sigma versus time-changing scale, and 966 actual final-event anchored forward records. R2 fixed-denominator deep recovery occurred in 50/65 and pressure recovery in 15/65, versus 60/65 and 52/65 using entry VIX with changing remaining time. One fixed-pressure non-recovery is not assessable because of missing observations. Actual final-event paths use the last available close at the final event as the explicitly labeled reference, not an inferred underlying fill price. Pre-entry records outside the retained trade path remain unavailable for those windows.
- Q4 adds 174 session-weighted summaries and 64,272 coarse within-session state cells, 3,747 with both BUILDING_OBSERVED and non-BUILDING observations. The predeclared cell includes variant, session, horizon, side, half-hour nominal time, original VIX band and exploratory activity band. For E-0/H 30 minutes, 450 of 2,680 eligible cells have overlap, containing 1,038 BUILDING and 1,238 non-BUILDING complete observations. Unmatched counts are 587 and 7,641. Mean within-cell difference in MAE is -0.3923 ruler units (equal cell weight), descriptive and sensitive to the comparison design. Session-weighted 30-minute one-ruler event rates are 22.26% QUIET, 24.47% DEFICIT, 23.26% BUILDING_OBSERVED, 18.69% CONFLICTED_DATA and 22.73% CONFLICTED_UNRESOLVED. This is not the original matched-cushion E-H2 criterion.
- Q5 adds 1,296 Z_F joint-forward correlation rows by variant and horizon, including predeclared age/cushion strata. 684 correlations have sufficient nonconstant pairs from at least three sessions; others remain blank. No inferential precision or incremental predictive claim is made. Z_F is diagnostic only.
- Q6 adds 48 joined tail-trade horizon records containing last actual holding-check status, Z_F and forward measures. Q7 exact accounting is unchanged.
- ER10 adds source locators for all ten noninteger ADD records. The two same-record ADD/VIX exact matches occur on June 17 and June 22. Producer semantics and mapping remain unresolved. No archive values were altered.

The addendum controlled tests expand the suite to 19/19 passing (four additional fixtures); no production Java source changed. The parent package, both historical evidence packages, original summary files and all 148 pinned archive hashes were verified again. All 75 package checksums and ZIP integrity pass.

Final create-only output `C:\Workspaces\sharedData\ODTE-SPX\V002\backtest-restuls\v002-r5-exploratory-001\quantitative-mechanism-analysis-003`, ZIP sibling `quantitative-mechanism-analysis-003.zip`, 2,001,515 bytes, 76 files, SHA-256 `00f8e3afd530d597efefff490d8ee285e612db52c4682a5868e53fb8e9504b76`. To reproduce the added calculations, run `python scripts/v002-quantitative-addendum.py <run-directory> --identity <new-unused-id>` after generating the parent 002 package. The prior report sections describe the earlier checkpoint; this addendum supersedes its handoff identity and expands the listed partial work. Remaining limits include exact original matched-cushion criteria, independent comparator/ablation runs, full prior-gate and structural mechanism detail, unavailable pre-entry observations outside retained trade paths, independent S1 formula re-evaluation and actual provider provenance. The original strategy and historical execution are untouched. The result remains **PARTIAL_DESCRIPTIVE_EVIDENCE**, with all requested output families available for Coordinator review and further scientific interpretation.
