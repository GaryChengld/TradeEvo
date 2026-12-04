# Common research framework

This directory provides shared methodology and templates, with room for reusable infrastructure as Track B grows.

| Path | Purpose |
| --- | --- |
| [config/](config/README.md) | Shared configuration conventions and templates |
| [schemas/](schemas/README.md) | Shared contracts for research records and artifacts |
| [src/](src/README.md) | Shared Python package and future reusable utilities |
| [tests/](tests/README.md) | Tests for shared contracts and code |
| [templates/](templates/README.md) | Generic study, run, and publication templates |
| [methodology/](methodology/README.md) | Research lifecycle and governance guidance |

Future shared code may cover configuration, data access interfaces, validation, timestamps, statistical utilities, or reproducibility. Keep functionality with its originating strategy until multiple strategies have a demonstrated need for the same behavior and agree on a stable interface. Promote it with documented ownership and applicable tests. The initialized framework contains documentation, templates, and a Python package marker.
