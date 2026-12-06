# MR021 artifact schemas

All bulk records and the atlas stay outside Git. Eastern clocks are seconds from midnight, prices and risk excursions use SPX points unless a field ends in `_bp`, and payoff uses modeled US dollars. Rates are fractions. Null marks unavailable or unsupported values. The deterministic gzip format has an empty filename and zero modification timestamp.

| Artifact | Grain |
| --- | --- |
| `admission-summary.json` | Censuses and frozen support, by side and book. |
| `decisions.jsonl.gz` | One per book and scheduled mark. Causal eligibility, location, scenario-blind construction identity, episode and cap reason. |
| `schedule.jsonl.gz` | One per logical book/date. Exact immutable admission, or explicit no-admission/unsupported state. |
| `episodes.jsonl.gz` | Side/date and first true timestamp. Recorded origin, termination, support, age and prior infeasible marks. |
| `templates.jsonl.gz` | Side/date. Prior donor pool, chosen donor, range category and segment. |
| `books.jsonl.gz` | Logical book/date/scenario. Exact PCV2 archived position and lifecycle, separate fixed price risk, visible context and labels. |
| `paired-days.jsonl.gz` | Calendar-aligned contrast and scenario. D01–D06, known components, exact paired value or null, floor and ceiling. |
| `opportunities.jsonl.gz` | Book/favorable window and members. Capture, availability, eligibility, predominant missed-window reason and prior position state. |
| `later-opportunities.jsonl.gz` | Candidate/date with a later favorable mark. Exact later identity, cap, matching episode, archived differences. |
| `extremes.jsonl.gz` | Date, available-at time and side. Position-independent causal extreme-update history. |
| `stop-buffer.jsonl.gz` | Book/date/scenario and archived TP/SL event. Entry references, authenticated option marks and observed market path. |
| `scenario-transitions.jsonl.gz` | Book/date and exact shared identity. Scenario distinctions, feasibility, payoff and exit differences. |
| `results.json`, `strata.json` | Complete numeric tables, all frozen gates, bounds, denominator counts, confidence intervals and stability strata. |
| `cases.json`, `atlas/index.html` | Fixed ranked examples and 148 deterministic daily pages. |
| `manifest.json` | Unique run identity, parent fingerprints, stage and deterministic output map. |

The pre-freeze outputs exclude future outcome fields. Risk horizon paths use future bars only after the anchor; modeled holding exposure is separately archived. Same-bar ambiguity is retained for strike contact at a modeled exit.
