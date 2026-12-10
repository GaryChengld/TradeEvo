# Package C C-S1 corrections and C-S2 readiness

**C-S1: ACCEPTED / CLOSED. C-S2 native Windows adaptation: READY_FOR_REVIEW. PKC-C-S2-001: BLOCKED after NTFS publication failure.**

This record covers the owner-authorized correction to PC1–PC4 family tails, the shared Java/Python candidate-geometry protocol, and the native Windows Standard Research Mode adaptation. The owner explicitly accepted Standard Research Mode's weaker assurance. It does not provide OS-enforced filesystem isolation and is not equivalent to the retained Linux backend. One historical C-S2 run was separately authorized and attempted; it stopped during NTFS publication. Recovery and continuation are not authorized. See the [Windows mode decision and limits](native-windows-standard-mode.md); the earlier [runtime design proposal](native-windows-runtime-design.md) is retained as historical design evidence.

Read [report](report.md), [test record](test-report.md), [execution preparation](execution.md), the [NTFS publication diagnosis](ntfs-publication-diagnosis.md), the [Windows commit-marker implementation](commit-marker-implementation.md), and the [bounded recovery runner record](recovery-runner.md). Controlling additions are [Package C amendment 002](../PKC-package-c-research-design/amendment-002.md) and the frozen [C-S2 configuration](../../config/package-c-s2.json).
