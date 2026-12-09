# IR007 — Walk-Forward Research Architecture

**PROPOSED — NOT IMPLEMENTED.** Design specification for owner review. Dependency: reviewed IR004?IR006. IR008 consumes this design.

Design the minimum chronological architecture for REF, REF-ALL, R0, R1 and R2 to assess whether existing market information improves underlying directional risk estimation. Use only the explicit 148-date exploratory allow-list. Design calendar, features, support flags and underlying values as separate layers. Require prior-session-only history, predictions sealed before current outcomes open, immutable release state, independent SHARED and OWN comparisons, equal-date aggregation and a portable read-only Java artifact. Pricing and normalized risk are separate later work.

Documentation acceptance requires an exact calendar, versioned identities, failure and restart semantics, isolation of current-session labels and support, explicit evaluation populations, and fail-closed model loading. IR009 owns the empirical protocol. No builder, estimator, dataset, fixture or historical execution is authorized.
