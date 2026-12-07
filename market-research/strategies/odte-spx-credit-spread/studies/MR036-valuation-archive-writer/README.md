# MR036 Exit-Independent Valuation Archive Writer

A research-only writer and causal reader verified against synthetic fixtures. [Implementation contract](specification.md) · [Integration and schema compatibility](architecture.md) · [Migration readiness](migration-readiness.md) · [Results](report.md) · [Evidence register](evidence-register.md)

Writer and publication: `src/opportunities/valuation_archive_writer.py`. Source and adjustment adapter: `valuation_archive_source.py`. Process-isolated reader: `valuation_archive_reader.py`. Registered synthetic fixtures and benchmark: `valuation_archive_integration.py`. Paths are relative to the strategy directory.
