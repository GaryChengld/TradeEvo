package com.tradeevo.strategies.odtespx;

import java.time.LocalTime;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import com.tradeevo.strategies.odtespx.DayData.Candle;

/**
 * The full-horizon observation of one trade, independent of option prices and of when the trade closed
 * (v3 design §5). Prices come from the day's candles with label {@code firstLabel(entryTime) <= t <= exitBy - 5}: labels
 * are bar start times, so these are the bars that start at or after entry (D015). Fractional seconds of the entry time
 * are ignored ({@code toSecondOfDay}); version 3 entries are whole step times. Distances are "how far the short strike still is": call short - SPX, put
 * SPX - short (positive = out of the money, 0 = touched).
 *
 * <p>Price fields are null when no valid candle was observed. When the observation is incomplete, MAE, MFE, the
 * minimum distance and the near-short count describe only the observed part. EM fields are null unless the entry EM is
 * finite and positive.
 */
record Horizon(int horizonExpectedBars, int horizonObservedBars, boolean horizonComplete, Boolean horizonBreached,
        Double horizonMinDistancePts, Double horizonMinDistanceEm, Double horizonMaePts, Double horizonMaeEm,
        Double horizonMfePts, Double horizonMfeEm, Double distanceAt30mEm, Double distanceAt60mEm,
        Double distanceAt120mEm, Integer nearShortBarCount, Double closeDistancePts, Double closeDistanceEm,
        Boolean closeOtm) {

    private static final int CANDLE_DELAY = MarketView.CANDLE_DELAY_MINUTES;
    private static final int BAR_MINUTES = 5;
    private static final double NEAR_SHORT_EM = 0.25;

    static Horizon observe(List<Candle> dayCandles, LocalTime entryTime, LocalTime exitBy, LocalTime close,
            boolean call, double shortStrike, double entrySpx, double entryEmPts) {
        boolean emOk = Double.isFinite(entryEmPts) && entryEmPts > 0;
        int first = firstLabel(entryTime);
        int lastLabel = minute(exitBy) - CANDLE_DELAY;

        Set<LocalTime> validLabels = new HashSet<>();
        int observedCount = 0;
        double high = Double.NEGATIVE_INFINITY;
        double low = Double.POSITIVE_INFINITY;
        boolean breach = false;
        Integer near = null;
        for (Candle c : dayCandles) {
            if (!DiagnosticFacts.validBar(c)) {
                continue;
            }
            validLabels.add(c.t());
            int m = minute(c.t());
            if (m < first || m > lastLabel) {
                continue;
            }
            observedCount++;
            high = Math.max(high, c.h());
            low = Math.min(low, c.l());
            breach |= call ? c.h() >= shortStrike : c.l() <= shortStrike;
            if (emOk) {
                double distance = call ? shortStrike - c.h() : c.l() - shortStrike;
                near = (near == null ? 0 : near) + (distance <= NEAR_SHORT_EM * entryEmPts ? 1 : 0);
            }
        }

        int expected = 0;
        int observedLabels = 0;
        for (int m = first; m <= lastLabel; m += 5) {
            expected++;
            if (validLabels.contains(LocalTime.ofSecondOfDay(m * 60L))) {
                observedLabels++;
            }
        }
        boolean complete = expected > 0 && observedLabels == expected;

        Double minDistPts = null;
        Double maePts = null;
        Double mfePts = null;
        Boolean breached = null;
        if (observedCount > 0) {
            minDistPts = call ? shortStrike - high : low - shortStrike;
            maePts = Math.max(0, call ? high - entrySpx : entrySpx - low);
            mfePts = Math.max(0, call ? entrySpx - low : high - entrySpx);
            breached = breach ? Boolean.TRUE : complete ? Boolean.FALSE : null;
        } else {
            near = null;
        }
        if (!emOk) {
            near = null;
        }

        Candle last = null;
        for (Candle c : dayCandles) {
            if (DiagnosticFacts.validBar(c) && (last == null || c.t().isAfter(last.t()))) {
                last = c;
            }
        }
        Double closeDist = null;
        Boolean otm = null;
        if (last != null && minute(last.t()) >= minute(close) - CANDLE_DELAY && minute(last.t()) <= minute(close)) {
            closeDist = distance(call, shortStrike, last.c());
            otm = closeDist > 0;
        }

        return new Horizon(expected, observedLabels, complete, breached, minDistPts, em(minDistPts, entryEmPts, emOk),
                maePts, em(maePts, entryEmPts, emOk), mfePts, em(mfePts, entryEmPts, emOk),
                fixed(dayCandles, entryTime, exitBy, 30, call, shortStrike, entryEmPts, emOk),
                fixed(dayCandles, entryTime, exitBy, 60, call, shortStrike, entryEmPts, emOk),
                fixed(dayCandles, entryTime, exitBy, 120, call, shortStrike, entryEmPts, emOk), near, closeDist,
                em(closeDist, entryEmPts, emOk), otm);
    }

    private static Double fixed(List<Candle> candles, LocalTime entryTime, LocalTime exitBy, int minutes,
            boolean call, double shortStrike, double entryEmPts, boolean emOk) {
        int target = minute(entryTime) + minutes;
        if (!emOk || target > minute(exitBy)) {
            return null;
        }
        int cutoff = target - CANDLE_DELAY;
        Candle ref = null;
        for (Candle c : candles) {
            int m = minute(c.t());
            if (DiagnosticFacts.validBar(c) && m > minute(entryTime) && m <= cutoff && m >= cutoff - 5
                    && (ref == null || c.t().isAfter(ref.t()))) {
                ref = c;
            }
        }
        return ref == null ? null : distance(call, shortStrike, ref.c()) / entryEmPts;
    }

    private static double distance(boolean call, double shortStrike, double price) {
        return call ? shortStrike - price : price - shortStrike;
    }

    private static Double em(Double pts, double entryEmPts, boolean emOk) {
        return pts == null || !emOk ? null : pts / entryEmPts;
    }

    /**
     * Minute of the day of the first 5-minute grid label at or after {@code entry}, seconds included (D015). Candle
     * labels are bar start times, so this is the first bar that starts at or after entry.
     */
    static int firstLabel(LocalTime entry) {
        int barSeconds = BAR_MINUTES * 60;
        return (entry.toSecondOfDay() + barSeconds - 1) / barSeconds * BAR_MINUTES;
    }

    private static int minute(LocalTime t) {
        return t.toSecondOfDay() / 60;
    }
}
