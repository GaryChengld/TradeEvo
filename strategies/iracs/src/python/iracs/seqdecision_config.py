"""Frozen IR011 S2 engine configuration validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from .seqdecision_policy import CLOCKS, VARIANTS
from .seqdecision_protocol import PROTOCOL_FAMILY, canonical_json_bytes


CONFIG_PATH = Path("strategies/iracs/config/ir011-seqdecision-s2-synthetic.json")


S4_CONFIG_PATH = Path("strategies/iracs/config/ir011-seqdecision-s4-exploratory.json")


def load_s4_engine_config(repo_root: str | Path) -> dict[str, Any]:
    """The S4 configuration: identical to the S2 one except the execution scope, the two historical flags and the Amendment 001 identities."""
    return validate_engine_config(json.loads((Path(repo_root) / S4_CONFIG_PATH).read_text(encoding="utf-8")), scope="S4")


def load_engine_config(repo_root: str | Path) -> dict[str, Any]:
    path = Path(repo_root) / CONFIG_PATH
    config = json.loads(path.read_text(encoding="utf-8"))
    return validate_engine_config(config)


S4_SCOPE = "S4_EXPLORATORY_HISTORICAL_SCORING"


def validate_engine_config(config: Mapping[str, Any], registration: Mapping[str, Any] | None = None, *, scope: str = "S2") -> dict[str, Any]:
    """scope "S2" is the synthetic-only configuration. scope "S4" differs ONLY in the execution scope and the two historical flags;
    every scientific parameter below is checked identically for both."""
    if scope not in {"S2", "S4"}:
        raise ValueError("unknown engine config scope")
    historical = scope == "S4"
    if config.get("schema") != "IRACS-SEQDECISION-0.1-ENGINE-CONFIG-1":
        raise ValueError("wrong sequential decision engine config schema")
    if config.get("protocol_family") != PROTOCOL_FAMILY:
        raise ValueError("wrong protocol family")
    expected = {
        "execution_scope": S4_SCOPE if historical else "S2_SYNTHETIC_ONLY",
        "historical_access": historical,
        "historical_scoring": historical,
        "clock_start": "10:00",
        "clock_end": "11:55",
        "clock_step_minutes": 5,
        "horizons_minutes": [15, 30, 60, 120],
        "risk_limits": {"15": "0.40", "30": "0.50", "60": "0.80", "120": "1.00"},
        "quantile_levels": {"15": 90, "30": 80, "60": 90, "120": 90},
        "gate_ids": ["AD1", "AD2", "NS1", "NS2"],
        "nslr_fractions": {"NS1": "0.80", "NS2": "0.90"},
        "variant_ids": [v.id for v in VARIANTS],
        "primary_comparison_ids": ["PCMP1", "PCMP2", "PCMP3", "PCMP4", "PCMP5"],
        "block_lengths": {"primary": 5, "sensitivity": 10},
        "bootstrap_draws": 10_000,
        "pass_tail": "1/100",
        "fail_tail": "1/200",
        "secondary_two_sided_tail": "1/40",
        "preserve_all_draws": True,
        "exclude_or_replace_draws": False,
        "confirmation_sessions_feasibility_target": 120,
        "confirmation_sample_size_power_validated": False,
        "outcome_deadline_behavior": "ANALYZE_ONCE_AFTER_REGISTERED_DEADLINE_KEEP_UNAVAILABLE_LABELS_UNKNOWN",
    }
    for key, value in expected.items():
        if config.get(key) != value:
            raise ValueError(f"engine config changes or omits registered setting: {key}")
    if config.get("primary_type_i_margins") != {"safe_gain": "0.02", "unsafe_noninferiority": "0.01"}:
        raise ValueError("Type I registered margins mismatch")
    if config.get("primary_type_f_margins") != {"unsafe_reduction": "-0.02", "maximum_safe_loss": "0.03"}:
        raise ValueError("Type F registered margins mismatch")
    if config.get("support_floors") != {"coverage": "0.15", "decision_discordant_dates": 15,
                                         "outcome_discordant_dates": 10, "safe_entries_a": 10,
                                         "unknown_share": "0.10", "side_entries": 12}:
        raise ValueError("registered support floors mismatch")
    if config.get("guard_status_required") != "ADEQUATE":
        raise ValueError("registered guard requirement must be exactly ADEQUATE")
    if registration is not None:
        if config.get("protocol_core_hash") != registration.get("protocol_core_hash"):
            raise ValueError("config core hash mismatch")
        from hashlib import sha256
        if config.get("registration_hash") != sha256(canonical_json_bytes(registration)).hexdigest():
            raise ValueError("config registration hash mismatch")
    if tuple(CLOCKS) != tuple(f"{h:02d}:{m:02d}" for h in (10, 11) for m in range(0, 60, 5)):
        raise RuntimeError("implementation clock grid does not match the registered 24-clock set")
    return dict(config)
