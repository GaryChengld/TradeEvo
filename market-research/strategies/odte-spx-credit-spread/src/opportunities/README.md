# Opportunities

[run_phase1.py](run_phase1.py) runs the MR001 retrospective scan. The [phase1/](phase1/) package keeps the data clock, calculator adapter, scan, reporting, and charts in separate modules. Use the [strategy README](../../README.md) for reproduction and the [study design](../../studies/MR001-opportunity-discovery/design.md) for pricing and eligibility semantics.

[run_morning.py](run_morning.py) audits and replays the approved MR001 generated inputs. [summarize_morning.py](summarize_morning.py) writes a separate analysis and chart set. See the [MR002 design](../../studies/MR002-morning-opportunity-analysis/design.md).

[replay_post_open.py](replay_post_open.py) performs the noon-only extension. [summarize_post_open.py](summarize_post_open.py) combines it with filtered Scenario B outcomes and verifies the unchanged comparator. [MR002-S01 reproduction](../../studies/MR002-morning-opportunity-analysis/MR002-S01/README.md)

[run_mr003.py](run_mr003.py) builds causal feature snapshots and joins retrospective labels from the frozen opened generated sample. [summarize_mr003_sessions.py](summarize_mr003_sessions.py) consumes a completed MR003 run for session-level Opening Range and exposure comparisons. [Study and reproduction](../../studies/MR003-post-opening-range-features/README.md)

[run_mr004_clock.py](run_mr004_clock.py) replays the approved VIX timing assumptions. [summarize_mr004_clock.py](summarize_mr004_clock.py) verifies the parent labels and reports sensitivity before [analyze_mr004_patterns.py](analyze_mr004_patterns.py). [summarize_mr004_controls.py](summarize_mr004_controls.py) adds the full-population trend and pricing controls. [MR004 reproduction](../../studies/MR004-price-action-pattern-discovery/README.md)

[run_mr005.py](run_mr005.py) reuses the generated MR004 valuation tape and reconstructs its causal entry patterns for preregistered independent books. [MR005 reproduction](../../studies/MR005-market-pattern-signals/README.md)

[run_mr006_friction.py](run_mr006_friction.py) decomposes fixed-mark and policy-replay pricing changes. [run_mr006.py](run_mr006.py) analyzes chronological failures, robust opportunity capture, market structure and setup transitions. [MR006 reproduction](../../studies/MR006-opportunity-formation/README.md)

[run_mr006_s01.py](run_mr006_s01.py) reprices authorized generated paths through 15:00 and replays the frozen MR005 entries. [summarize_mr006_s01.py](summarize_mr006_s01.py) builds policy contrasts, turnover, chronological results, afternoon risk and charts. [MR006-S01 reproduction](../../studies/MR006-S01-realistic-exit-policy/README.md)

[run_mr007_market.py](run_mr007_market.py) computes the observed SPX stage. [run_mr007_options.py](run_mr007_options.py) verifies the committed market freeze before joining archived A, D and legacy labels and chronological ledgers. [MR007 methodology and reproduction](../../studies/MR007-underlying-market-behavior/README.md)
