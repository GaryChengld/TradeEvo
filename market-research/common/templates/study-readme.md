# <Study title>

- Strategy and study ID — <fully qualified identifier>
- Objective — <research question and intended scope>
- Mode — <exploration or formal validation>
- Lifecycle status — <current workflow status>
- Owners and reviewers — <responsible parties>
- Record links — <design, configuration, approvals, runs, analysis, conclusion, and decisions as available>

## Illustrative study layout

```text
studies/MRxxx-study-name/
├── README.md
├── design.md
├── config.json
├── review.md
├── run.py
├── runs/
│   └── run-id/
│       ├── manifest.json
│       └── summary.json
├── analysis.md
└── conclusions.md
```

A future authorized study can adapt this layout. Store large and generated outputs externally, with small approved records linked from the study.
