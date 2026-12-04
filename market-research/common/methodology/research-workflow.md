# Research workflow

Future studies use strategy-local identifiers and record status in the strategy's research index. The lifecycle describes work progression.

```text
BACKLOG → DRAFT → DESIGN_APPROVED → IMPLEMENTED → RUN_APPROVED → EXECUTED → REVIEWED → CLOSED
```

| Status | Entry condition |
| --- | --- |
| BACKLOG | An authorized study record captures a research question for consideration. |
| DRAFT | A versioned design is being prepared or revised. |
| DESIGN_APPROVED | An approver accepts a specified version of the design. |
| IMPLEMENTED | Separately authorized implementation is complete for the approved design and is traceable to a code version. |
| RUN_APPROVED | A named approver authorizes execution of the specified design, code, configuration, and scope. Any required data access has distinct approval. |
| EXECUTED | The authorized execution occurred and its manifest and summary are recorded. |
| REVIEWED | Evidence, deviations, and limitations have been reviewed against the approved design. |
| CLOSED | The reviewed conclusion and approved disposition are recorded, including any deferred follow-up. |

Design acceptance, implementation authorization, data-access authorization, and run authorization are separate records. An implementation that needs real data is subject to the same pre-access controls as a run. Before execution, confirm that approvals cover the exact inputs, permitted storage, code, and configuration. Record any design change with its rationale and superseded version, then seek renewed approvals for stages affected by the change.

Record conclusions separately from lifecycle status. Evidence may be classified as supported, unsupported, inconclusive, or another classification defined by the approved design. Each study defines its own evaluation criteria before execution. Initialization ends at scaffolding and grants no subsequent research authorization.
