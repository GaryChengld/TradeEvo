"""MR038 close-based state changes driven by one authorized reader observation."""
from dataclasses import dataclass


@dataclass
class Protection:
    activation: int | None = None
    disabled: int | None = None

    def observe(self, row, start, credit, original):
        at = row["availableAt"]
        debit = float(row["debit"]) if row["status"] == "OBSERVATION" else None
        supported = debit is not None and row["intervalStatus"] in ("SUPPORTED", "NOT_REQUIRED")
        action = None
        if original["event"]:
            action = "POLICY_D"
        elif self.disabled is not None:
            pass
        elif not supported:
            self.disabled = at
            action = "PROTECTION_DISABLED_UNSUPPORTED_HISTORY"
        elif at != start:
            if self.activation is None and debit <= .50 * credit:
                self.activation = at
                action = "ACTIVATED"
            elif self.activation is not None and at > self.activation and debit >= .75 * credit:
                action = "PROFIT_PROTECTION"
        return {"at": at, "debit": debit, "intervalStatus": row["intervalStatus"],
                "supported": supported, "missingReasons": row["missingReasonCodes"], "action": action,
                "state": "DISABLED" if self.disabled is not None else
                         "ACTIVE" if self.activation is not None else "INACTIVE"}
