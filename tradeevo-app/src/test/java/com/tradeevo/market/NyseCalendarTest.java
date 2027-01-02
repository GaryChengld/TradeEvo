package com.tradeevo.market;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalDate;
import java.util.List;

import org.junit.jupiter.api.Test;

class NyseCalendarTest {

    private static List<String> holidays(int year) {
        return LocalDate.of(year, 1, 1).datesUntil(LocalDate.of(year + 1, 1, 1)).filter(NyseCalendar::isHoliday)
                .map(LocalDate::toString).toList();
    }

    @Test
    void computesThePublishedHolidays() {
        assertThat(holidays(2026)).containsExactly("2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03",
                "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25");
        assertThat(holidays(2027)).containsExactly("2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26",
                "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24");
        // New Year's Day 2028 falls on a Saturday and is not observed
        assertThat(holidays(2028)).containsExactly("2028-01-17", "2028-02-21", "2028-04-14", "2028-05-29",
                "2028-06-19", "2028-07-04", "2028-09-04", "2028-11-23", "2028-12-25");
        assertThat(NyseCalendar.isHoliday(LocalDate.of(2027, 12, 31))).isFalse();
    }
}
