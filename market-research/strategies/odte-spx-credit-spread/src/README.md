# Strategy Python source

These directories are organizational scaffolding for future authorized code. The strategy ID is a repository directory name. Use valid Python module names when adding importable code.

| Path | Intended responsibility |
| --- | --- |
| [features/](features/README.md) | Calculations using information available at the observation or decision time |
| [outcomes/](outcomes/README.md) | Calculations requiring observations after that time |
| [opportunities/](opportunities/README.md) | Future authorized opportunity research code |
| [analysis/](analysis/README.md) | Future strategy research analysis code |
| [visualization/](visualization/README.md) | Future strategy research visualization code |

Keep feature inputs and outcome observations separate. Follow the [data timing guidance](../../../common/methodology/data-timing-and-lookahead.md).
