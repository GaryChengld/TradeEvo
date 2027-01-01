package com.tradeevo.strategies.spxv002;

import java.util.ArrayList;
import java.util.List;
import com.tradeevo.strategies.spxv001.SessionInputs.BarCheck;
import com.tradeevo.strategies.spxv001.SessionInputs.BarStatus;
import com.tradeevo.strategies.spxv002.ForwardObservations.SpySlot;
import com.tradeevo.strategies.spxv002.ForwardObservations.SpyState;

/** Common complete-prefix calculation for both evidence layers. */
public final class Vwap {
    public enum Status { AVAILABLE, OPENING_INCOMPLETE, PREFIX_TERMINAL, PREFIX_PENDING, SPY_PROVENANCE_UNVERIFIED }
    public record Value(Status status, Double value) {}
    private Vwap() {}

    public static List<Value> asOf(List<BarCheck> bars, List<SpySlot> volumes, boolean provenanceQualified) {
        if (provenanceQualified && bars.size() != volumes.size())
            throw new IllegalArgumentException("SPX and SPY expected-slot counts differ");
        List<Value> result = new ArrayList<>();
        double weighted = 0, volume = 0;
        boolean openingFailure = false, terminal = false, pending = false;
        for (int i = 0; i < bars.size(); i++) {
            if (!provenanceQualified) {
                result.add(new Value(Status.SPY_PROVENANCE_UNVERIFIED, null));
                continue;
            }
            BarCheck bar = bars.get(i);
            SpySlot spy = volumes.get(i);
            boolean failed = bar.status() == BarStatus.INVALID || bar.status() == BarStatus.MISSING
                    || spy.state() == SpyState.SPY_CONFLICT;
            openingFailure |= i == 0 && failed;
            terminal |= failed;
            pending |= bar.status() == BarStatus.PENDING || spy.state() == SpyState.SPY_PENDING;
            if (openingFailure) result.add(new Value(Status.OPENING_INCOMPLETE, null));
            else if (terminal) result.add(new Value(Status.PREFIX_TERMINAL, null));
            else if (pending) result.add(new Value(Status.PREFIX_PENDING, null));
            else {
                var delivery = bar.firstDelivery();
                double v = spy.volume().doubleValue();
                double typical = (delivery.high() + delivery.low() + delivery.close()) / 3;
                weighted += typical * v;
                volume += v;
                result.add(new Value(Status.AVAILABLE, weighted / volume));
            }
        }
        return List.copyOf(result);
    }
}
