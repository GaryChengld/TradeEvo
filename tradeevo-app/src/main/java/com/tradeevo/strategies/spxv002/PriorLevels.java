package com.tradeevo.strategies.spxv002;

import java.time.LocalTime;
import java.time.Duration;
import java.util.List;
import com.tradeevo.strategies.spxv001.SessionInputs;
import com.tradeevo.strategies.spxv001.SessionInputs.BarCheck;
import com.tradeevo.strategies.spxv001.SessionInputs.BarStatus;
import com.tradeevo.strategies.spxv002.V002Inputs.PriorSession;

/** Frozen previous-session context, derived once for the current session. */
public record PriorLevels(Integer origin, Double high, Double low, Double close,
                          Double observedHigh, Double observedLow, String rangeReason, String closeReason,
                          V002Inputs.Evidence finality, String provenance) {
    public static PriorLevels from(PriorSession prior) {
        if (prior == null) return unavailable(null, "PREV_UNAVAILABLE");
        if (prior.earlyClose() && prior.actualClose() == null)
            return unavailable(prior, "PREV_CLOSE_TIME_UNKNOWN");
        LocalTime closeTime = prior.actualClose() == null ? LocalTime.of(16,0) : prior.actualClose();
        Duration elapsed = Duration.between(SessionInputs.OPEN, closeTime);
        int count = (int) elapsed.toMinutes() / 5;
        List<BarCheck> bars = prior.finalBars();
        if (count < 2 || !SessionInputs.slotEnd(count).equals(closeTime) || prior.date() == null
                || bars.size() != count || bars.stream().anyMatch(b -> b.status() == BarStatus.PENDING))
            return unavailable(prior, "PREV_UNAVAILABLE");
        for (int i = 0; i < count; i++) {
            var expectedEnd = prior.date().atTime(SessionInputs.slotEnd(i+1)).atZone(SessionInputs.EXCHANGE).toInstant();
            if (!expectedEnd.equals(bars.get(i).end())) return unavailable(prior,"PREV_UNAVAILABLE");
        }
        Integer origin = SessionInputs.openingOrigin(bars.get(0).status(), bars.get(1).status());
        Double close = bars.getLast().status() == BarStatus.VALID ? bars.getLast().firstDelivery().close() : null;
        var from = origin == null ? List.<BarCheck>of() : bars.subList(origin - 1, count).stream()
                .filter(b -> b.status() == BarStatus.VALID).toList();
        Double observedHigh = from.stream().mapToDouble(b -> b.firstDelivery().high()).max().stream().boxed().findFirst().orElse(null);
        Double observedLow = from.stream().mapToDouble(b -> b.firstDelivery().low()).min().stream().boxed().findFirst().orElse(null);
        boolean complete = origin != null && origin == 1 && from.size() == count;
        String range = origin == null ? "PREV_UNAVAILABLE" : origin == 2 ? "PREV_RANGE_INCOMPLETE_FALLBACK"
                : complete ? null : "PREV_RANGE_GAP";
        return new PriorLevels(origin, complete ? observedHigh : null, complete ? observedLow : null, close,
                observedHigh, observedLow, range, close == null ? "PREV_CLOSE_UNAVAILABLE" : null,
                prior.finality(), prior.provenance());
    }

    private static PriorLevels unavailable(PriorSession prior, String reason) {
        return new PriorLevels(null, null, null, null, null, null, reason, reason,
                prior == null ? null : prior.finality(), prior == null ? null : prior.provenance());
    }
}
