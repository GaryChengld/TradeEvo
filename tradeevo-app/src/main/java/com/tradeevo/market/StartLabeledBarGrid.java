package com.tradeevo.market;

import java.time.Duration;
import java.time.Instant;
import java.time.LocalTime;
import java.time.ZonedDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.TreeSet;

/** Projects five-minute start labels onto a supplied exchange session without changing source rows. */
public final class StartLabeledBarGrid {
    private static final int MINUTES = 5;

    private StartLabeledBarGrid() {}

    public record Bar(int sourceRow, RadarsHistory.Candle candle, Instant end) {}
    public record Boundary(int sourceRow, LocalTime label) {}
    public record Projection(List<Bar> bars, List<Boundary> closeBoundaryRows, List<LocalTime> missingStarts) {
        public Projection {
            bars = List.copyOf(bars);
            closeBoundaryRows = List.copyOf(closeBoundaryRows);
            missingStarts = List.copyOf(missingStarts);
        }

        /** Earliest regular interval present in the source, independent of delivery time. */
        public LocalTime firstPresentStart() {
            return bars.stream().map(bar -> bar.candle().label()).min(LocalTime::compareTo).orElse(null);
        }
    }

    public static Projection project(List<RadarsHistory.Candle> rows, ZonedDateTime open, LocalTime close) {
        LocalTime start = open.toLocalTime();
        if (!close.isAfter(start) || Duration.between(start, close).toNanos() % Duration.ofMinutes(MINUTES).toNanos() != 0) {
            throw new IllegalArgumentException("A same-day session aligned to five-minute intervals is required");
        }
        var missing = new TreeSet<LocalTime>();
        for (LocalTime label = start; label.isBefore(close); label = label.plusMinutes(MINUTES)) {
            missing.add(label);
        }
        var expected = new TreeSet<>(missing);
        var bars = new ArrayList<Bar>();
        var boundaries = new ArrayList<Boundary>();
        for (int index = 0; index < rows.size(); index++) {
            var candle = rows.get(index);
            LocalTime label = candle.label();
            if (label.equals(close)) {
                boundaries.add(new Boundary(index, label));
                continue;
            }
            if (!expected.contains(label)) {
                throw new IllegalArgumentException("RADARS row " + index + " is outside the regular start grid: " + label);
            }
            missing.remove(label);
            Instant end = open.with(label).plusMinutes(MINUTES).toInstant();
            bars.add(new Bar(index, candle, end));
        }
        return new Projection(bars, boundaries, List.copyOf(missing));
    }
}
