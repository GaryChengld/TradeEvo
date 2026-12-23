package com.tradeevo.strategies.spxv001;

/** The historical VIX input quality policy of a run. A run that names none keeps the ledger-only behavior. */
public enum VixInputPolicy {
    LEDGER_ONLY, VIX_Q1;

    public static VixInputPolicy parse(String id) {
        if (id == null) return LEDGER_ONLY;
        if (VixQ1.ID.equals(id)) return VIX_Q1;
        throw new IllegalArgumentException("Unknown input quality policy: " + id);
    }
}
