package com.tradeevo.market;

import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.Month;
import java.time.temporal.TemporalAdjusters;
import java.util.Set;

/**
 * The NYSE session calendar from {@link #FIRST_SUPPORTED} on: regular holidays and 13:00 early closes by rule, and
 * exceptional days listed here. Every query about an earlier date is refused, because the rules differed then
 * (Juneteenth became a market holiday in 2022). A closure not yet listed can be marked with a closed-day data file.
 */
public final class NyseCalendar {

    public static final LocalDate FIRST_SUPPORTED = LocalDate.of(2022, 1, 1);
    public static final LocalTime REGULAR_CLOSE = LocalTime.of(16, 0);
    public static final LocalTime EARLY_CLOSE = LocalTime.of(13, 0);

    /** Unscheduled full-day closures: the national day of mourning for President Carter. */
    private static final Set<LocalDate> EXCEPTIONAL_CLOSURES = Set.of(LocalDate.of(2025, 1, 9));

    private NyseCalendar() {
    }

    /** @throws IllegalArgumentException for a date the calendar does not cover */
    public static boolean isTradingDay(LocalDate date) {
        requireSupported(date);
        return !isWeekend(date) && !isHoliday(date) && !EXCEPTIONAL_CLOSURES.contains(date);
    }

    /** The day after Thanksgiving, and July 3 and December 24 when they are sessions before a weekday holiday. */
    public static boolean isEarlyClose(LocalDate date) {
        if (!isTradingDay(date)) {
            return false;
        }
        return date.equals(nth(date.getYear(), Month.NOVEMBER, 4, DayOfWeek.THURSDAY).plusDays(1))
                || date.getDayOfWeek() != DayOfWeek.FRIDAY
                        && (date.getMonth() == Month.JULY && date.getDayOfMonth() == 3
                                || date.getMonth() == Month.DECEMBER && date.getDayOfMonth() == 24);
    }

    /** When the session of a trading day ends, New York time. */
    public static LocalTime closeTime(LocalDate date) {
        return isEarlyClose(date) ? EARLY_CLOSE : REGULAR_CLOSE;
    }

    /** The last trading day before {@code date}. */
    public static LocalDate previousTradingDay(LocalDate date) {
        LocalDate previous = date.minusDays(1);
        while (!isTradingDay(previous)) {
            previous = previous.minusDays(1);
        }
        return previous;
    }

    private static void requireSupported(LocalDate date) {
        if (date.isBefore(FIRST_SUPPORTED)) {
            throw new IllegalArgumentException(
                    "the market calendar covers dates from " + FIRST_SUPPORTED + ", not " + date);
        }
    }

    private static boolean isWeekend(LocalDate date) {
        return date.getDayOfWeek() == DayOfWeek.SATURDAY || date.getDayOfWeek() == DayOfWeek.SUNDAY;
    }

    /** A regular full-day holiday, as observed. */
    public static boolean isHoliday(LocalDate date) {
        requireSupported(date);
        int year = date.getYear();
        LocalDate newYear = LocalDate.of(year, Month.JANUARY, 1);
        // A New Year's Day on Saturday is not observed on the Friday before it.
        return !isWeekend(date) && (date.equals(newYear.getDayOfWeek() == DayOfWeek.SUNDAY ? newYear.plusDays(1) : newYear)
                || date.equals(nth(year, Month.JANUARY, 3, DayOfWeek.MONDAY))
                || date.equals(nth(year, Month.FEBRUARY, 3, DayOfWeek.MONDAY))
                || date.equals(easter(year).minusDays(2))
                || date.equals(LocalDate.of(year, Month.MAY, 1)
                        .with(TemporalAdjusters.lastInMonth(DayOfWeek.MONDAY)))
                || date.equals(observed(LocalDate.of(year, Month.JUNE, 19)))
                || date.equals(observed(LocalDate.of(year, Month.JULY, 4)))
                || date.equals(nth(year, Month.SEPTEMBER, 1, DayOfWeek.MONDAY))
                || date.equals(nth(year, Month.NOVEMBER, 4, DayOfWeek.THURSDAY))
                || date.equals(observed(LocalDate.of(year, Month.DECEMBER, 25))));
    }

    private static LocalDate nth(int year, Month month, int n, DayOfWeek day) {
        return LocalDate.of(year, month, 1).with(TemporalAdjusters.dayOfWeekInMonth(n, day));
    }

    private static LocalDate observed(LocalDate holiday) {
        return switch (holiday.getDayOfWeek()) {
            case SATURDAY -> holiday.minusDays(1);
            case SUNDAY -> holiday.plusDays(1);
            default -> holiday;
        };
    }

    /** Gregorian Easter Sunday (the anonymous computus). */
    private static LocalDate easter(int year) {
        int a = year % 19;
        int b = year / 100;
        int c = year % 100;
        int h = (19 * a + b - b / 4 - (b - (b + 8) / 25 + 1) / 3 + 15) % 30;
        int l = (32 + 2 * (b % 4) + 2 * (c / 4) - h - c % 4) % 7;
        int m = (a + 11 * h + 22 * l) / 451;
        int n = h + l - 7 * m + 114;
        return LocalDate.of(year, n / 31, n % 31 + 1);
    }
}
