package com.tradeevo.strategies.spxv002;

import java.time.Instant;
import java.util.List;

import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.SessionInputs.BarCheck;

/** Position-only R5 diagnostics. Consumes the existing as-of bar status projection. */
public final class RetracementDiagnostics {
    public static final String SUPPLEMENT = "V002-r5-S1";
    public static final String SOURCE_COMMIT = "ec7187825dc77f9589b3acddac7dadff3e807a33";

    public enum ReferenceStatus { AVAILABLE, UNAVAILABLE }
    public enum Status { DEFINED, UNDEFINED }
    public enum Reason { NO_ELIGIBLE_REFERENCE, CURRENT_CLOSE_NOT_VALID, RULER_UNAVAILABLE, ZERO_ELAPSED_SLOT }

    public record Value(int entrySlot, int checkSlot, Instant cutoff, int sideSign,
                        ReferenceStatus favorableCloseStatus, Double favorableClose,
                        ReferenceStatus occurrenceStatus, Integer occurrenceSlot, Integer elapsedSlots,
                        Double ruler, Status status, Double retracement, Reason reason) {}

    private RetracementDiagnostics() {}

    public static Value at(SpreadDirection side, int entrySlot, int checkSlot, Instant cutoff,
                           List<BarCheck> bars, Double ruler) {
        int sign = PressureEvidence.sign(side);
        Double favorable = null;
        Integer occurrence = null;
        for (int j = entrySlot; j <= checkSlot; j++) {
            if (!validAt(bars,j,cutoff)) continue;
            double close = PressureEvidence.close(bars,j);
            if (favorable == null || (sign < 0 ? close > favorable : close < favorable)) {
                favorable = close;
                occurrence = j;
            }
        }
        boolean validRuler = ruler != null && Double.isFinite(ruler) && ruler > 0;
        Double usedRuler = validRuler ? ruler : null;
        Integer elapsed = occurrence == null ? null : checkSlot - occurrence;
        Reason reason;
        Double value = null;
        if (occurrence == null) reason = Reason.NO_ELIGIBLE_REFERENCE;
        else if (!validAt(bars,checkSlot,cutoff)) reason = Reason.CURRENT_CLOSE_NOT_VALID;
        else if (!validRuler) reason = Reason.RULER_UNAVAILABLE;
        else if (elapsed == 0) reason = Reason.ZERO_ELAPSED_SLOT;
        else {
            reason = null;
            value = sign * (PressureEvidence.close(bars,checkSlot) - favorable)
                    / (usedRuler * Math.sqrt(elapsed));
        }
        ReferenceStatus availability = occurrence == null ? ReferenceStatus.UNAVAILABLE : ReferenceStatus.AVAILABLE;
        return new Value(entrySlot,checkSlot,cutoff,sign,availability,favorable,availability,occurrence,elapsed,
                usedRuler,reason == null ? Status.DEFINED : Status.UNDEFINED,value,reason);
    }

    /** Existing VALID status is usable only when its recorded visibility is at or before the check cutoff. */
    private static boolean validAt(List<BarCheck> bars,int slot,Instant cutoff) {
        if (!PressureEvidence.valid(bars,slot)) return false;
        BarCheck check = bars.get(slot-1);
        return check.statusTime() != null && !check.statusTime().isAfter(cutoff)
                && check.firstDelivery() != null && !check.firstDelivery().available().isAfter(cutoff);
    }
}
