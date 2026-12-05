# Frozen observed SPX analysis

The [preregistered specification](specification.md) was executed on the 148 previously opened generated dates before reading any option label or ledger for MR007. Market run `20261205T014442Z-eddee71c78` and its full artifact hashes are attested by the [freeze receipt](market-freeze.json).

| Preregistered contrast at 30 minutes | Matched dates | Equal-date difference | 95% block interval | Holm p | Verdict |
| --- | ---: | ---: | ---: | ---: | --- |
| H01 repeated tests, put adverse excursion | 131 | −1.65 bp | −3.69 to −0.05 bp | 0.075 | Inconclusive |
| H02 signed close return after consolidation break | 99 | −3.11 bp | −4.49 to −1.78 bp | 0.0000115 | Contrary to predicted follow-through |

All 3,552 scheduled entry slots had complete observed SPX support through 60 minutes. At 90 and 120 minutes, 3,550 and 3,544 slots had complete support. The variable horizon to the last observable mark strictly before 15:00 assessed 3,528 slots over 147 dates. A single session had an intervening gap for all variable paths. The latest observable versus scheduled endpoint and variable elapsed time are recorded in the external coverage and path tables.

The H01 downside estimate was negative in each of the three calendar groups. The call-side analogue showed +1.09 bp of upside adverse excursion at 30 minutes [0.04, 2.20], and weaker effects at longer horizons. The percentile interval and normal-block Holm decision differ for H01 because these are distinct uncertainty summaries with different sampling approximations. The preregistered decision uses Holm. The mostly small estimates are sensitive to direction and horizon.

The H02 30-minute signal had positive raw median signed follow-through (+1.29 bp). Direction-signed references in the same dates and time segments had higher raw return (+5.41 bp median, counting reference use in each direction). Both upward (−2.00 bp) and downward (−4.39 bp) contrasts were negative, and the jointly signed effect was negative in each calendar group. Restricting controls to previous consolidation gave −7.31 bp on 65 dates. Interpretation remains associative. The result tests relative follow-through under a prespecified reference, with nonrandom event times and unequal starting market paths.

Call and Put Consolidation 30-minute adverse effects were +0.72 and +0.80 bp. Put Continuation was −0.84 bp with an interval crossing zero. Unconditional +5-minute Call Consolidation had +1.00 bp and +10 minutes had +0.13 bp. Persistence-required +10 minutes had +1.79 bp on 64 dates. These contrasts are exploratory. Raw signals use actual due timestamps and do not depend on price scenario, option quality, or chronological trades.

These findings use observed SPX prices with causal completed-bar features and OHLC-based excursions. The previously opened archive informed the hypotheses, so the findings leave independent replication unresolved. No intrabar event order is inferred.
