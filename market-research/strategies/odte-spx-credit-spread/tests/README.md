# Strategy tests

Run from the repository root with Python 3.11 or later.

```powershell
python -B -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests -v
```

The MR001 tests use synthetic observations and compile the original calculator against the existing Jackson cache. See the [strategy README](../README.md) for JDK and classpath settings.
