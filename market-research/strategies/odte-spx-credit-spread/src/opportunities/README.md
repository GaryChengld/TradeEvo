# Opportunities

[run_phase1.py](run_phase1.py) runs the MR001 retrospective scan. The [phase1/](phase1/) package keeps the data clock, calculator adapter, scan, reporting, and charts in separate modules. Use the [strategy README](../../README.md) for reproduction and the [study design](../../studies/MR001-opportunity-discovery/design.md) for pricing and eligibility semantics.

[run_morning.py](run_morning.py) audits and replays the approved MR001 generated inputs. [summarize_morning.py](summarize_morning.py) writes a separate analysis and chart set. See the [MR002 design](../../studies/MR002-morning-opportunity-analysis/design.md).

[replay_post_open.py](replay_post_open.py) performs the noon-only extension. [summarize_post_open.py](summarize_post_open.py) combines it with filtered Scenario B outcomes and verifies the unchanged comparator. [MR002-S01 reproduction](../../studies/MR002-morning-opportunity-analysis/MR002-S01/README.md)
