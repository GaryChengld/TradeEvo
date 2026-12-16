package com.tradeevo.strategies.spxv001;

import java.time.Duration;
import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import com.tradeevo.market.RadarsHistory;
import com.tradeevo.strategies.spxv001.SessionInputs.BarEvent;
import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv001.SessionInputs.Delivery;
import com.tradeevo.strategies.spxv001.SessionInputs.Missing;
import com.tradeevo.strategies.spxv001.SessionInputs.Vix;

/** Joins canonical RADARS payloads with independently supplied timing and quality evidence. */
public final class RadarsV001Adapter {
    public record CandleEvidence(LocalTime label, Instant end, Instant available, boolean usable) {}
    public record VixEvidence(LocalTime label, Instant observed, Instant available, boolean usable) {}

    public V001Session.History adapt(CalendarDay calendar, RadarsHistory raw,
                                     List<CandleEvidence> candles, List<VixEvidence> points,
                                     List<Missing> declarations, List<Valuations.Listing> listings,
                                     List<Valuations.Snapshot> snapshots) {
        if (candles.size() != raw.candles().size() || points.size() != raw.indexPoints().size()) {
            throw new IllegalArgumentException("C1/C2 evidence required for every RADARS history row");
        }
        var bars = new ArrayList<BarEvent>();
        for (int i = 0; i < candles.size(); i++) {
            var row = raw.candles().get(i);
            var evidence = candles.get(i);
            if (!Objects.equals(row.label(), evidence.label()) || !onGrid(calendar, evidence.end())) {
                throw new IllegalArgumentException("Candle evidence must match its RADARS row and session grid");
            }
            bars.add(new Delivery(evidence.end(), evidence.available(), row.open(), row.high(),
                    row.low(), row.close(), evidence.usable()));
        }
        for (Missing declaration : declarations) {
            if (!onGrid(calendar, declaration.end())) {
                throw new IllegalArgumentException("Missing declaration must refer to a session bar");
            }
            bars.add(declaration);
        }
        var vix = new ArrayList<Vix>();
        for (int i = 0; i < points.size(); i++) {
            var row = raw.indexPoints().get(i);
            var evidence = points.get(i);
            if (!Objects.equals(row.label(), evidence.label())
                    || !evidence.observed().atZone(SessionInputs.EXCHANGE).toLocalDate().equals(calendar.date())) {
                throw new IllegalArgumentException("VIX evidence must match its RADARS row and session date");
            }
            vix.add(new Vix(row.vix(), evidence.observed(), evidence.available(), evidence.usable()));
        }
        return new V001Session.History(bars, vix, listings, snapshots);
    }

    private static boolean onGrid(CalendarDay calendar, Instant end) {
        var seconds = Duration.between(calendar.at(SessionInputs.OPEN), end);
        return seconds.getNano() == 0 && seconds.toSeconds() > 0 && seconds.toSeconds() % 300 == 0
                && !end.isAfter(calendar.at(SessionInputs.CLOSE));
    }
}
