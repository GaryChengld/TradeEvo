# MR020 verification

Preregistration `fa53b2a6a5ccc66fb010b97c5d29cd2fb93bb8e7`. Market-only findings freeze `92eb916396836fad498484c12d62614fceeb8dad`. The guarded join checked the committed market freeze before opening option outcomes or opportunity membership. Two market-only runs reproduced six artifacts. Two outcome joins reproduced 313 artifacts. Two supplemental diagnostic computations reproduced three artifacts.

| Stage | Main run | Independent reproduction |
| --- | --- | --- |
| Market | 20261206T074913Z-96e9c999b7 | 20261206T074913Z-96df814a95 |
| Joined | 20261206T075343Z-099c07329c | 20261206T075343Z-7881e657ec |
| Descriptive diagnostics | 20261206T141341Z-8a4e950248 | 20261206T141342Z-52759ada20 |

The full Track B suite passed 204 tests, including nine MR020 tests. The verifier checks previously archived payoffs for all 5,195 selected positions, all 888 fixed replay records, the exact 2,078 side pairs, 948 favorable windows and 297 atlas assets. The market tape includes 148 dates and 3,552 causal rows, with 7,104 separate future side records. The study uses the prior recorded-availability convention and the unchanged authenticated option archives. No scientific definition changed after the market freeze. An automatic approval service briefly interrupted the final report read; retry succeeded and the reproduced artifacts were unaffected.

[Market freeze](market-freeze.json) · [Join receipt](joined-receipt.json) · [Diagnostics receipt](diagnostics-receipt.json) · [Verifier](verify_reproduction.py)
