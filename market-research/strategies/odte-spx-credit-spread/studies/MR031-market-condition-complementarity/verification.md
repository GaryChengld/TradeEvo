# MR031 verification and artifact contract

Use the dedicated Track B checkout and the authorized archive. From that checkout, set `PYTHONPATH` to `market-research/strategies/odte-spx-credit-spread/src/opportunities`, `OPENBLAS_NUM_THREADS` to `1` and `PYTHONDONTWRITEBYTECODE` to `1`. Run the modules `complementarity_causal`, `complementarity_market` and `complementarity_correspondence` in that order, twice each, under Python. The market and correspondence entry points require committed, independently reproduced preceding stages. On Windows when Python reports an incompatible machine type for the inherited numeric libraries, use `python -c "import platform,runpy; platform.machine=lambda:'AMD64'; runpy.run_module('complementarity_market',run_name='__main__')"` with the corresponding module name for each stage. Each run writes a unique external ID. Run the standalone `verify.py` to validate the committed receipts, both copies of each output, and independent set arithmetic and identity checks.

| Artifact | Content |
| --- | --- |
| `membership.jsonl.gz` | Decision time, two exact side-specific predicates, three-valued union/intersection, mutually exclusive membership, causal support and ranges |
| `match-identities.jsonl.gz`, `matching-audit.json` | Outcome-blind comparison pairs and inherited range gaps, exposure/reference support and repeated-reference counts |
| `side-coverage.jsonl.gz` | Exact side-clock keys, label support, SLR, delayed expansion and inherited future-derived path category |
| `market-results.json`, `paired-coverage-days.jsonl.gz` | Overlap on each unit, common and observed full coverage, paired estimates, identification bounds, historical periods, Holm and market gate audit |
| `matched-results.json`, `matched-outcomes.jsonl.gz` | Paired support, balance, adverse-risk summaries, tails and SLR comparisons |
| `shared-clock.jsonl.gz`, `windows.jsonl.gz`, `daily-opportunity.jsonl.gz` | Exact shared marks, original retrospective SLR windows, first/last condition coverage and scheduled-date coverage |
| `pcv2-feasibility.jsonl.gz`, `pcv2-results.json`, `pcv2-paired-days.jsonl.gz`, `pcv2-daily-opportunity.jsonl.gz` | Original construction identity, feasibility and history losses, exact date coverage and uncertainty on the common-eligible subset |
| `economic-links.jsonl.gz`, `economic-correspondence.json` | Exact archived lifecycle and per-scenario candidate-level economics |
| `frozen-book-diagnosis.jsonl.gz`, `frozen-books.json` | Original daily schedule, knownness, complementary marks and ordered missed-opportunity reason |
| `gates.json`, `cases.json`, `atlas/index.html` | Complete gate checks, deterministic example index and 148-session atlas |

External root `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR031-market-condition-complementarity/runs/`. Null represents unknown or unsupported. True/false representations are explicit. A scheduled date without a hit on the common supported universe is counted as zero on that universe only. Full-date bounds allow unknown marks to change coverage.

## Reproduction results and technical corrections

| Stage | Primary run | Independent run | Byte-identical artifacts |
| --- | --- | --- | ---: |
| Causal membership and matching | `20261207T034050Z-c30a1daf98` | `20261207T034052Z-4f8c97ead5` | 4 |
| Market-only analysis | `20261207T034241Z-0e5a880a9c` | `20261207T034242Z-81ae0add5c` | 8 |
| Archived correspondence and atlas | `20261207T034930Z-6b14db34ee` | `20261207T034948Z-1d7a1b9f19` | 159 |

All 304 Track B tests passed. The first causal invocation used nominal slots in a grid assertion. It stopped without market outcomes, and the assertion was corrected to compare the inherited available-at clocks ten seconds after nominal slots. Two correspondence invocations exposed archive adapter issues. The older MR021 analysis manifest inherits its date scope from the committed admission schedule and does not carry a dates key. The MR030 ledger is passed as a materialized list to the inherited uniqueness checker. The corrected runs retain exact schedule, hash and archived position checks. These fixes changed execution without changing frozen membership, pairs, estimands, data or thresholds.

Atlas entry point `20261207T034930Z-6b14db34ee/atlas/index.html` under the external run root. The prefatory revisions are preregistration `1f19189d8525115f98285bf04655ca2ebba27848`, causal freeze `2ee0ec5973b9ffb91321f5b63136bbd0788aadb1` and market-only freeze `f892390a6f393ae8defa791cad19e3f43ade69b5`.
