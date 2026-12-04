package com.tradeevo.strategies.odtespx;

import java.math.BigDecimal;
import java.time.LocalTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import com.tradeevo.core.rule.Values;
import com.tradeevo.strategies.odtespx.DayData.Candle;

/**
 * M014 / E021: the fixed opening range, ending with the 09:55 bar and known from 10:00. Design:
 * {@code strategies/odte-spx-credit-spread/research/M014-opening-range-structure.md}, section 3.
 * <ul>
 * <li>FULL: the file has a 09:30 bar; the range is the six bars 09:30..09:55.</li>
 * <li>SHORT: the file has no 09:30 bar but has a 09:35 bar; the range is the five bars 09:35..09:55.</li>
 * <li>Every bar of the range must be present once and valid ({@link DiagnosticFacts#validBar} on a candle whose o, h,
 * l, c and vwap are all numbers). A present but incomplete or invalid 09:30 bar is UNKNOWN, with no fallback to
 * 09:35. The 10:00 bar and later bars are never used.</li>
 * </ul>
 * The fact names start with {@code or1000} so that they cannot be confused with the existing {@code openingRange*}
 * facts of {@link DiagnosticFacts} (six bars from the first bar, unchanged). Mid, Width and the difference from SPX
 * are exact {@link BigDecimal}s of the values as written in the file, as the core compares numbers.
 */
final class OpeningRange1000 {

    static final String TYPE = "or1000Type";
    static final String STATUS = "or1000Status";
    static final String REASON = "or1000Reason";
    static final String HIGH = "or1000High";
    static final String LOW = "or1000Low";
    static final String MID = "or1000Mid";
    static final String WIDTH = "or1000Width";
    /** SPX minus OR Mid; present only when the range is COMPLETE and SPX is a finite number. */
    static final String SPX_VS_MID = "spxVsOr1000Mid";
    /** ABOVE, UPPER, MID, LOWER or BELOW; descriptive only. */
    static final String POSITION = "or1000Position";

    static final LocalTime READY = LocalTime.of(10, 0);
    private static final LocalTime FIRST = LocalTime.of(9, 30);
    private static final LocalTime SECOND = LocalTime.of(9, 35);
    private static final LocalTime LAST = LocalTime.of(9, 55);
    private static final BigDecimal TWO = BigDecimal.valueOf(2);

    private OpeningRange1000() {
    }

    /**
     * The opening-range facts at {@code t}.
     *
     * @param usable      the candles usable at t (labels at or before t - 5), as {@link MarketView} cuts them
     * @param candleTimes the time of every candle record in the file ({@link DayData#candleTimes()})
     * @param spx         the step's {@code spx} fact, or null
     */
    static Map<String, Object> facts(LocalTime t, List<Candle> usable, List<LocalTime> candleTimes, Object spx) {
        Map<String, Object> f = new LinkedHashMap<>();
        if (t.isBefore(READY)) {
            f.put(STATUS, "NOT_YET");
            return f;
        }
        LocalTime first;
        if (candleTimes.contains(FIRST)) {
            first = FIRST;
            f.put(TYPE, "FULL");
        } else if (candleTimes.contains(SECOND)) {
            first = SECOND;
            f.put(TYPE, "SHORT");
        } else {
            return unknown(f, "NO_OPENING_BAR");
        }
        double high = Double.NEGATIVE_INFINITY;
        double low = Double.POSITIVE_INFINITY;
        for (LocalTime label = first; !label.isAfter(LAST); label = label.plusMinutes(5)) {
            LocalTime l = label;
            long present = candleTimes.stream().filter(l::equals).count();
            if (present == 0) {
                return unknown(f, "MISSING_BAR");
            }
            Candle bar = usable.stream().filter(c -> c.t().equals(l)).findFirst().orElse(null);
            if (present > 1 || bar == null || !DiagnosticFacts.validBar(bar)) {
                return unknown(f, "INVALID_BAR");
            }
            high = Math.max(high, bar.h());
            low = Math.min(low, bar.l());
        }
        BigDecimal h = BigDecimal.valueOf(high);
        BigDecimal lo = BigDecimal.valueOf(low);
        BigDecimal width = h.subtract(lo);
        if (width.signum() == 0) {
            return unknown(f, "ZERO_WIDTH");
        }
        BigDecimal mid = h.add(lo).divide(TWO);
        f.put(STATUS, "COMPLETE");
        f.put(HIGH, high);
        f.put(LOW, low);
        f.put(MID, mid);
        f.put(WIDTH, width);
        BigDecimal s = spx instanceof Number n ? Values.toDecimal(n) : null;
        if (s == null) {
            f.put(REASON, "NO_SPX");
            return f;
        }
        BigDecimal diff = s.subtract(mid);
        f.put(SPX_VS_MID, diff);
        f.put(POSITION, s.compareTo(h) > 0 ? "ABOVE" : diff.signum() > 0 ? "UPPER" : diff.signum() == 0 ? "MID"
                : s.compareTo(lo) >= 0 ? "LOWER" : "BELOW");
        return f;
    }

    private static Map<String, Object> unknown(Map<String, Object> f, String reason) {
        f.put(STATUS, "UNKNOWN");
        f.put(REASON, reason);
        return f;
    }
}
