# MR035 evidence register

| Evidence | Disposition |
| --- | --- |
| MR019/MR019-S01 raw PCV2 generation and MR027 archived observations after original exits | Raw fixed-geometry mark generation is exit-independent. |
| MR020 adjusted stop/target export and MR025 lifecycle headroom | 185,548 distinct post-exit position-clocks lack adjusted retention despite raw observations. Another 10,937 active position-clocks were skipped by the deadline-path export filter. These groups can overlap across scenarios. |
| Exact missing close prices against authenticated profiles | Verified VIX absence at 2,886 position-clocks, SPX absence at 32 and invalid/rejected pricing inputs at 279. |
| Existing interval path builder | 6,655 archived closes lack interval valuations where the previous exact eligible pricing clock was unavailable. |
| Unattributed raw missingness | 5,657 position-clocks remain UNKNOWN. Every corresponding VIX status merged missing and nonnumeric cases. |
| MR027 and MR034 scope | 1,588/5,195 complete archived raw paths. MR034 capability remained 95/118 Baseline and 56/71 Conservative. No D03 decisions or payoff estimates exist. |
| Synthetic prototype | Independent readers share immutable data and see only sequential marks. Supported fixtures match inherited pure Policy D behavior, and unavailable intervals can return unresolved. Historical parity remains untested. |

[Full report](report.md) · [Verified source trace](existing-architecture.md)
