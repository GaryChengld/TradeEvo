# Strategy configuration templates

- [dataset-config.json](dataset-config.json) declares environment variable names for user-supplied, read-only input and external output locations. Authorization flags start as `false` and provide no access control. Future code must enforce separately approved scope before opening files.
- [research-settings.json](research-settings.json) records the strategy ID and study ID format. A study ID uses the prefix and a sequence of at least the specified number of digits, padded with leading zeros as needed.

Leave these files machine-independent and follow the [data management guidance](../../../common/methodology/data-management.md).
