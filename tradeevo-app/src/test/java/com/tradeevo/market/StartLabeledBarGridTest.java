package com.tradeevo.market;

import java.time.Instant;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.*;

class StartLabeledBarGridTest {
    private static final ZoneId ET = ZoneId.of("America/New_York");

    @Test
    void missingOpeningIntervalIsNotReplacedByTheFirstPresentBar() {
        var open = ZonedDateTime.of(2026, 7, 1, 9, 30, 0, 0, ET);
        var firstPresent = candle("09:35");
        var regularClose = candle("15:55");
        var closeBoundary = candle("16:00");
        var rows = List.of(regularClose, closeBoundary, firstPresent, firstPresent);

        var projection = StartLabeledBarGrid.project(rows, open, LocalTime.of(16, 0));

        assertThat(projection.firstPresentStart()).isEqualTo(LocalTime.of(9, 35));
        assertThat(projection.missingStarts()).hasSize(76).startsWith(LocalTime.of(9, 30));
        assertThat(projection.bars()).extracting(StartLabeledBarGrid.Bar::sourceRow).containsExactly(0, 2, 3);
        assertThat(projection.bars()).extracting(StartLabeledBarGrid.Bar::end).containsExactly(
                Instant.parse("2026-07-01T20:00:00Z"), Instant.parse("2026-07-01T13:40:00Z"),
                Instant.parse("2026-07-01T13:40:00Z"));
        assertThat(projection.closeBoundaryRows()).containsExactly(
                new StartLabeledBarGrid.Boundary(1, LocalTime.of(16, 0)));
        assertThat(rows).containsExactly(regularClose, closeBoundary, firstPresent, firstPresent);
    }

    @Test
    void usesTheSuppliedEarlyCloseAndWinterOffset() {
        var open = ZonedDateTime.of(2026, 11, 27, 9, 30, 0, 0, ET);
        var rows = List.of(candle("09:30"), candle("12:55"), candle("13:00"));
        var close = LocalTime.of(13, 0);
        var projection = StartLabeledBarGrid.project(rows, open, close);

        assertThat(projection.missingStarts()).hasSize(40);
        assertThat(projection.bars()).extracting(StartLabeledBarGrid.Bar::end)
                .containsExactly(Instant.parse("2026-11-27T14:35:00Z"), Instant.parse("2026-11-27T18:00:00Z"));
        assertThat(projection.closeBoundaryRows()).containsExactly(new StartLabeledBarGrid.Boundary(2, close));
        assertThatThrownBy(() -> StartLabeledBarGrid.project(List.of(candle("13:05")), open, close))
                .isInstanceOf(IllegalArgumentException.class).hasMessageContaining("outside the regular start grid");
    }

    private static RadarsHistory.Candle candle(String time) {
        return new RadarsHistory.Candle(LocalTime.parse(time), 1, 1, 1, 1);
    }
}
