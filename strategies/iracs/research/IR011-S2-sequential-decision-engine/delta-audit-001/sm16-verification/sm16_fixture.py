"""SM-16 branch-coverage fixture. Every value is invented.

Date-level design for registered primary comparison PCMP5 (V03 versus V01, Type F):
V01 (fixed-clock 10:00) enters every date. Over the last 26 dates its outcome is UNSAFE (one
contiguous episode); V03 (first-admissible, R0, AD1) abstains on 23 of them and enters SAFE on
three. Earlier dates are mixed and identical between the policies. Nothing here is evidence of
trading performance. It exists only to give the block-5 and block-10 primary verdicts a reason
to differ so that the BLOCK_SENSITIVE branch runs through the production code.

The date-level design was found with the independent verifier's integer code (design search
is recorded in the evidence README), then realised as predictor states and an outcome tape.
"""

from __future__ import annotations

import datetime
from decimal import Decimal
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
sys.path[:0] = [str(ROOT / "strategies/iracs/src/python"), str(ROOT / "strategies/iracs/tests"), str(ROOT)]

from iracs.seqdecision_inputs import ClockState  # noqa: E402
from iracs.seqdecision_policy import CLOCKS, DayInput, required_passes  # noqa: E402
import ir011_repair002b_fixtures as base  # noqa: E402

N = 60
CALENDAR = tuple((datetime.date(2026, 4, 1) + datetime.timedelta(days=i)).isoformat() for i in range(N))
# S = entry with SAFE outcome, U = entry with UNSAFE outcome, '-' = no entry
V03_CODES = "SSSSSSSSSSUUUUUUUUUUSSSSSSSSSSSSSS-----------------------SSS"
V01_CODES = "SSSSSSSSSSUUUUUUUUUUSSSSSSSSSSSSSSUUUUUUUUUUUUUUUUUUUUUUUUUU"
assert len(V03_CODES) == len(V01_CODES) == N
V03_ENTRY_CLOCK = CLOCKS[1]   # 10:05
V01_ENTRY_CLOCK = CLOCKS[0]   # 10:00
ISD_UNITS = 20 * 10 ** base.UNIT_EXPONENT
SPOT = Decimal("5000")
QUANTILES = {h: (100 + 50 * i) * base.CENT for i, h in enumerate(base.HORIZONS)}


def _state(day: str, clock: str, side: str, model: str, admissible: bool) -> ClockState:
    n = 30
    marginal = {h: n for h in base.HORIZONS} if admissible else {h: 0 for h in base.HORIZONS}
    joint = n // 2 if admissible else 0
    # required_passes keeps the registered AD1 gate in view: marginal counts must reach it.
    assert not admissible or all(marginal[h] >= required_passes(p, n)
                                 for h, p in ((15, 90), (30, 80), (60, 90), (120, 90)))
    qvalues = {base.QUANTILE_KEY[h]: base.dec(QUANTILES[h]) for h in base.HORIZONS}
    return ClockState(day, clock, side, model, True, "VALID", SPOT, base.dec(ISD_UNITS), "ESTIMATED", None,
                      True, n, joint, marginal, qvalues, base.POOL[0:n], True)


def build_days() -> tuple[DayInput, ...]:
    days = []
    for i, day in enumerate(CALENDAR):
        states = {}
        for clock in CLOCKS:
            for side in base.SIDES:
                for model in base.MODELS:
                    admissible = (model == "R0" and side == "PCS" and clock == V03_ENTRY_CLOCK
                                  and V03_CODES[i] != "-")
                    states[(clock, side, model)] = _state(day, clock, side, model, admissible)
        days.append(DayInput(day, CALENDAR, states, {"R0": True, "REF": True, "RALL": True}))
    return tuple(days)


def _rows(unsafe: bool) -> dict:
    out = {}
    for h in base.HORIZONS:
        limit = ISD_UNITS * base.LIMIT_NUMERATOR[h] // 100
        mae = limit * 2 if (unsafe and h == 15) else limit // 2
        out[h] = {"status": "COMPLETE", "observedMae": str(Decimal(f"{mae}E-{base.UNIT_EXPONENT}"))}
    return out


def build_outcomes() -> dict:
    tape = {}
    for i, day in enumerate(CALENDAR):
        for clock in CLOCKS:
            for side in base.SIDES:
                tape[(day, clock, side)] = _rows(False)
        for side in base.SIDES:  # V01 enters at 10:00 on whichever side the tie-break picks
            tape[(day, V01_ENTRY_CLOCK, side)] = _rows(V01_CODES[i] == "U")
        if V03_CODES[i] != "-":
            tape[(day, V03_ENTRY_CLOCK, "PCS")] = _rows(V03_CODES[i] == "U")
    return tape
