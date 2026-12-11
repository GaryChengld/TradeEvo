"""Invented IR011 state/outcome fixtures. No research artifacts are read."""

from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256

from iracs.seqdecision_inputs import ClockState, NeighborIdentity
from iracs.seqdecision_policy import CLOCKS, DayInput


CALENDAR = tuple((date(2026, 1, 1) + timedelta(days=i)).isoformat() for i in range(12))
PATHS = tuple(
    ("2030-01-" + f"{i + 1:02d}", f"09:{i:02d}",
     sha256(f"synthetic-neighbor-{i}".encode()).hexdigest())
    for i in range(30)
)


def build_day(calendar=CALENDAR, day_index=0, admissions=None, taxonomy=None,
              geometry=None, quantile_values=None, path_rows=None, n=30, joint=None):
    day = calendar[day_index]
    admissions = admissions or {}
    taxonomy = taxonomy or {}
    geometry = geometry or {}
    quantile_values = quantile_values or {}
    path_rows = tuple(path_rows or PATHS[:n])
    records = {}
    for tick, clock in enumerate(CLOCKS):
        for side in ("PCS", "CCS"):
            for model in ("R0", "REF", "RALL"):
                key = (clock, side, model)
                gate_ok = admissions.get(key, False)
                status = taxonomy.get(key, "ESTIMATED")
                geo_state, session_valid, spot, isd = geometry.get(
                    (clock, side), ("VALID", True, Decimal("5000"), Decimal("20")))
                quantiles = quantile_values.get((clock, side, model), {
                    (90, 15): Decimal("1.00") - Decimal(tick) / Decimal(1000),
                    (80, 30): Decimal("1.00") - Decimal(tick) / Decimal(1000),
                    (90, 60): Decimal("1.00") - Decimal(tick) / Decimal(1000),
                    (90, 120): Decimal("1.00") - Decimal(tick) / Decimal(1000),
                })
                marginal = ({h: n for h in (15, 30, 60, 120)} if gate_ok else
                            {h: 0 for h in (15, 30, 60, 120)})
                records[key] = ClockState(
                    day=day, clock=clock, side=side, predictor=model,
                    session_valid=session_valid, geometry_state=geo_state,
                    spot=Decimal(spot), isd=Decimal(isd), estimate_status=status,
                    estimate_reason=None if status == "ESTIMATED" else status,
                    causal_available=bool(geometry.get((clock, side), (None, None, None, None))[0] == "VALID"),
                    n=n, joint_pass_count=(joint if joint is not None else (n if gate_ok else 0)),
                    marginal_pass_counts=marginal,
                    quantiles_bp=quantiles,
                    selected_neighbors=tuple(NeighborIdentity(*row) for row in path_rows),
                    quantiles_complete=True,
                )
    return DayInput(day, tuple(calendar), records)


def ready_day(calendar=CALENDAR, day_index=0):
    return build_day(calendar, day_index, admissions={
        (clock, "PCS", model): True
        for clock in CLOCKS for model in ("R0", "REF", "RALL")
    })


def safe_horizon_rows(mae="1"):
    return {h: {"status": "COMPLETE", "observedMae": str(mae)}
            for h in (15, 30, 60, 120)}


def safe_outcomes(calendar=CALENDAR, mae="1"):
    labels = safe_horizon_rows(mae)
    return {(day, clock, side): labels
            for day in calendar for clock in CLOCKS for side in ("PCS", "CCS")}

