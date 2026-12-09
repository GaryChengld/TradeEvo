# MR040 Archived Opportunity Pattern Prioritization

The research owner approved Revision 1 on 2026-12-08 and authorized implementation and synthetic verification. [Approved specification](specification.md)

The design snapshot was written before implementation and is pinned by its SHA-256 in the [verification record](verification.md). The common governance and workflow documents require a traceable approved design and separately authorized stages. They do not require a Git commit before synthetic implementation. The dedicated Track B worktree contains unstaged changes.

The implementation exposes three separate in-memory stages.

1. `pattern_priority_causal.classify_day` accepts only a normalized per-session SPX clock grid and the MR013 causal feature records. `prepare` creates the immutable pattern, episode and match ledger without any option or future-risk input.
2. `pattern_priority_archive.archive` accepts authenticated source record iterables for construction, opportunity cells, positions, favorable windows, robust zones, MR028 risks and MR028 windows. It validates source identity, stored classifications and exact memberships. The authorized runner must call `reconcile_frozen_population` against the authenticated opened-date manifest.
3. `pattern_priority_report.evaluate` attaches outcomes to the fixed ledger. It returns all eight decisions, separate coverage and occurrence accounting, date-level diagnostics, the recommendation and exact window recognition links. `canonical_bytes` gives deterministic encoding for each output independently.

The three implementation modules open no data files. The separately authorized causal runner produced the [verified historical freeze](causal-freeze.json) described in the [causal report](causal-report.md). The subsequently authorized attribution used both immutable causal runs and authenticated archived outcomes. See the [final report](report.md) and [independent reproduction receipt](attribution-receipt.json). Prior verdicts, protected data boundaries and MR039 independence remain in force.
