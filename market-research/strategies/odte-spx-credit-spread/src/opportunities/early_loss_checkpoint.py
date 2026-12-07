"""One-shot chronological decision using only the released original-policy prefix."""
from decimal import Decimal
from fractions import Fraction
from math import inf, isfinite, nextafter

STEP = 300
DELAY = 1800
EXIT = "EARLY_LOSS_CONTROL_30M"


def warning(credit, debit):
    return Decimal(str(debit)) >= Decimal("1.50") * Decimal(str(credit))


def adjusted_mark(credit, headroom, width):
    """Invert the stored adjusted headroom. Retain ambiguity at unidentifiable boundaries."""
    debit = 2*credit - headroom
    if not isfinite(debit) or not 0 <= debit <= width:
        raise ValueError("invalid archived adjusted debit")
    center = Fraction(2*credit)
    target = Fraction(Decimal("1.50") * Decimal(str(credit)))
    lo = center - Fraction(nextafter(headroom, inf))
    hi = center - Fraction(nextafter(headroom, -inf))
    known = True if lo >= target else False if hi < target else None
    return debit, known


def tick_decision(entry, credit, observations, enabled=True):
    """Consume each exact available-at record once and never read past the checkpoint."""
    t = entry + DELAY
    expected = entry + STEP
    prefix = []
    supported = True
    for obs in observations:
        at = obs["at"]
        if at != expected or at > t:
            raise ValueError("observation stream is not exact or exceeds the checkpoint")
        expected += STEP
        if obs["policy_exit"]:
            return {"action": "ORIGINAL_EXIT", "at": at, "debit": None, "prefix": []}
        debit = obs["debit"]
        supported &= debit is not None
        if debit is not None:
            prefix.append(debit)
        if at == t:
            if not enabled:
                return {"action": "KEEP_POLICY_D", "at": None, "debit": None, "prefix": []}
            state = obs["warning"] if "warning" in obs else warning(credit, debit) if debit is not None else None
            if not supported or state is None:
                return {"action": "UNSUPPORTED", "at": t, "debit": None, "prefix": []}
            return {"action": EXIT if state else "KEEP_POLICY_D", "at": t,
                    "debit": debit, "prefix": prefix}
    raise ValueError("causal tape ended before a terminal event or exact checkpoint")


def payoff(credit, debit, fee):
    gross = 100*(credit-debit)
    return gross, gross-fee
