# Strategy Python source

This source tree holds strategy-local research code and placeholders for future authorized modules. The strategy ID is a repository directory name. Use valid Python module names when adding importable code.

| Path | Intended responsibility |
| --- | --- |
| [features/](features/README.md) | Calculations using information available at the observation or decision time |
| [outcomes/](outcomes/README.md) | Calculations requiring observations after that time |
| [opportunities/](opportunities/README.md) | MR001 pipeline for retrospective spread opportunity discovery |
| [analysis/](analysis/README.md) | Future strategy research analysis code |
| [visualization/](visualization/README.md) | Future strategy research visualization code |

Keep feature inputs and outcome observations separate. Follow the [data timing guidance](../../../common/methodology/data-timing-and-lookahead.md).
