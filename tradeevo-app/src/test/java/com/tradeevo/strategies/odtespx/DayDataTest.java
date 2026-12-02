package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.candle;
import static com.tradeevo.strategies.odtespx.OdteFixtures.day;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatDay;
import static com.tradeevo.strategies.odtespx.OdteFixtures.parse;
import static com.tradeevo.strategies.odtespx.OdteFixtures.point;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalDate;
import java.util.List;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.pricing.OptionType;

class DayDataTest {

    @Test
    void duplicateCandleTimeIsADataError() {
        ObjectNode day = flatDay();
        candle(day, "16:00", 1, 1, 1, 1, 1);
        assertThat(parse(day).dataError()).startsWith("candles_5m: duplicate or out-of-order t at index");
    }

    @Test
    void outOfOrderHistoryIsADataError() {
        ObjectNode day = flatDay();
        point(day, "10:00", 20.0, 1.0);
        assertThat(parse(day).dataError()).startsWith("other_indexes_history: duplicate or out-of-order time at index");
    }

    @Test
    void historyAfterFourIsDropped() {
        ObjectNode day = flatDay();
        point(day, "20:15", 20.0, 1.0);
        point(day, "09:00", 20.0, 1.0); // after 20:15 in the array, but 20:15 is ignored
        DayData d = parse(day);
        assertThat(d.history()).noneMatch(p -> p.time().getHour() >= 16);
        assertThat(d.dataError()).startsWith("other_indexes_history"); // 09:00 after 15:55 is still out of order
    }

    @Test
    void singleDigitHoursAndFullWidthColonsAreRead() {
        ObjectNode day = day();
        point(day, "9:30", 20.0, 1.0);
        point(day, "09：35", 20.0, 1.0);
        point(day, "10:00", 20.0, 1.0);
        DayData d = parse(day);
        assertThat(d.dataError()).isNull();
        assertThat(d.history()).extracting(DayData.Point::time).containsExactly(t("09:30"), t("09:35"), t("10:00"));
        point(day, "nine", 20.0, 1.0);
        assertThat(parse(day).dataError()).startsWith("other_indexes_history[3].time: must be HH:mm");
    }

    @Test
    void aCleanDayHasNoError() {
        assertThat(parse(flatDay()).dataError()).isNull();
    }

    @Test
    void evaluationDateComesFromTheTopLevelTimestamp() {
        assertThat(DayData.parse(null, flatDay()).date()).isEqualTo(LocalDate.of(2026, 4, 2));
        ObjectNode day = flatDay();
        day.remove("timestamp");
        assertThat(DayData.parse(null, day).date()).isNull();
    }

    @Test
    void positionsAreParsedByOptionType() {
        ObjectNode day = day();
        day.withArray("positions").addObject().put("status", "OPEN").put("optionType", "PUT")
                .put("strike", "6490/6500").put("quantityRemaining", 1).put("entryPrice", 0.8)
                .put("entryTime", "2026-04-02T10:25");
        day.withArray("positions").addObject().put("status", "CLOSED").put("optionType", "CALL")
                .put("strike", "6610/6600").put("quantityRemaining", 0).put("entryPrice", 0.9)
                .put("entryTime", "2026-04-02T11:40");
        DayData d = parse(day);
        DayData.OpenPosition open = d.openPositionAt(t("11:40")).orElseThrow();
        assertThat(open.type()).isEqualTo(OptionType.PUT);
        assertThat(open.shortStrike()).isEqualTo(6500);
        assertThat(open.longStrike()).isEqualTo(6490);
        assertThat(d.positions().get(1).position().shortStrike()).isEqualTo(6600);
        assertThat(d.positions().get(1).position().longStrike()).isEqualTo(6610);
        assertThat(d.positionsError()).isNull();
    }

    @Test
    void positionsSkippedWhenNotRead() {
        ObjectNode day = day();
        day.withArray("positions").addObject().put("optionType", "SPREAD"); // malformed
        DayData d = DayData.parse(LocalDate.of(2026, 4, 2), day, VixValidation.Limits.DEFAULT, false);
        assertThat(d.positions()).isEmpty();
        assertThat(d.positionsError()).isNull();
        ObjectNode wrongType = day();
        wrongType.put("positions", "not an array");
        DayData w = DayData.parse(LocalDate.of(2026, 4, 2), wrongType, VixValidation.Limits.DEFAULT, false);
        assertThat(w.positions()).isEmpty();
        assertThat(w.positionsError()).isNull();
    }

    @Test
    void positionsMissingNullOrEmptyMeanNoPosition() {
        ObjectNode missing = day();
        missing.remove("positions");
        ObjectNode nul = day();
        nul.putNull("positions");
        ObjectNode empty = day();
        empty.putArray("positions");
        for (ObjectNode day : List.of(missing, nul, empty)) {
            DayData d = parse(day);
            assertThat(d.positions()).isEmpty();
            assertThat(d.positionsError()).isNull();
        }
    }

    @Test
    void positionsOfWrongTypeIsAnError() {
        ObjectNode object = day();
        object.putObject("positions").put("optionType", "PUT");
        ObjectNode text = day();
        text.put("positions", "none");
        ObjectNode number = day();
        number.put("positions", 1);
        for (ObjectNode day : List.of(object, text, number)) {
            assertThat(parse(day).positionsError()).isEqualTo("positions: must be an array");
        }
    }

    @Test
    void aPositionEnteredAfterTIsNotOpenAtT() {
        ObjectNode day = day();
        day.withArray("positions").addObject().put("status", "OPEN").put("optionType", "PUT")
                .put("strike", "6490/6500").put("quantityRemaining", 1).put("entryPrice", 0.8)
                .put("entryTime", "2026-04-02T11:00").putArray("exits");
        DayData d = parse(day);
        assertThat(d.openPositionAt(t("10:00"))).isEmpty();
        assertThat(d.openPositionAt(t("11:00"))).isPresent();
    }

    @Test
    void aPositionClosedAfterTIsStillOpenAtT() {
        ObjectNode day = day();
        ObjectNode p = day.withArray("positions").addObject().put("status", "CLOSED").put("optionType", "CALL")
                .put("strike", "6590/6600").put("quantityRemaining", 0).put("entryPrice", 0.85)
                .put("entryTime", "2026-04-02T10:25");
        p.putArray("exits").addObject().put("exitQuantity", 1).put("exitTime", "2026-04-02T10:39:05.943Z");
        DayData d = parse(day);
        assertThat(d.positionsError()).isNull();
        assertThat(d.openPositionAt(t("10:30")).orElseThrow().quantity()).isEqualTo(1);
        assertThat(d.openPositionAt(t("10:39"))).isEmpty(); // the Z is ignored: exit times are New York time
    }

    @Test
    void malformedExitTimeNamesTheExit() {
        ObjectNode day = day();
        ObjectNode p = day.withArray("positions").addObject().put("status", "CLOSED").put("optionType", "CALL")
                .put("strike", "6590/6600").put("quantityRemaining", 0).put("entryPrice", 0.85)
                .put("entryTime", "2026-04-02T10:25");
        p.putArray("exits").addObject().put("exitQuantity", 1).put("exitTime", "soon");
        assertThat(parse(day).positionsError()).startsWith("positions[0].exits[0].exitTime:");
    }

    @Test
    void malformedStrikeNamesThePosition() {
        ObjectNode day = day();
        day.withArray("positions").addObject().put("status", "OPEN").put("optionType", "PUT")
                .put("strike", "abc").put("quantityRemaining", 1).put("entryPrice", 0.8)
                .put("entryTime", "2026-04-02T10:25");
        assertThat(parse(day).positionsError()).startsWith("positions[0].strike:");
    }
}
