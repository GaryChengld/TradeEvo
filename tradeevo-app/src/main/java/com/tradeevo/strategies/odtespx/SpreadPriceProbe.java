package com.tradeevo.strategies.odtespx;

import java.time.Duration;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.function.Function;

import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.pricing.ResolvedPricer;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;
import com.tradeevo.pricing.SpreadPricers;

/**
 * Read-only pricing of given spreads with the engine's own market view and pricer (M011 Phase 1). It runs no
 * strategy: at the latest valid step at or before each request's time (at most {@code maxGapMinutes} earlier) it
 * returns the model price, the same call {@link StrikeSelector} makes at entry. Dates after {@code to} are refused
 * before any file is opened; real positions in the files are never read.
 */
public final class SpreadPriceProbe {

    public static final String AFTER_TO = "AFTER_TO";
    public static final String NO_FILE = "NO_FILE";
    public static final String NO_VALID_STEP = "NO_VALID_STEP_WITHIN_GAP";
    public static final String PRICER_REFUSED = "PRICER_REFUSED";

    /** One spread to price; {@code side} is CALL (bear call) or PUT (bull put). */
    public record Request(String id, LocalDate date, LocalTime time, String side, double shortStrike,
            double longStrike) {
    }

    /** The step used, its gap to the request time, SPX, VIX and the model price; or the reason it was not priced. */
    public record Result(String id, LocalTime step, Integer gapSeconds, Double spx, Double vix, Double modelPrice,
            String reason) {

        static Result refused(String id, String reason) {
            return new Result(id, null, null, null, null, null, reason);
        }

        /** The gap in whole minutes (seconds dropped), or null when no step was used. */
        public Integer gapMinutes() {
            return gapSeconds == null ? null : gapSeconds / 60;
        }
    }

    private SpreadPriceProbe() {
    }

    /**
     * @param settings the strategy's {@code settings} (without a price scenario)
     * @param files    the day's file content by date, or empty when there is none; called only for dates up to
     *                 {@code to}
     */
    public static List<Result> price(SpreadPricers pricers, JsonNode settings,
            Function<LocalDate, Optional<JsonNode>> files, LocalDate to, int maxGapMinutes, List<Request> requests) {
        OdteSettings s = OdteSettings.parse(settings);
        if (s.priceScenario() != null) {
            throw new IllegalArgumentException("settings.priceScenario: the probe prices the base model only");
        }
        ResolvedPricer resolved = pricers.create(s.pricing());
        LocalTime close = OdteSpxCreditSpreadStrategy.expiration(resolved);
        Map<LocalDate, Optional<DayData>> days = new HashMap<>();
        List<Result> out = new ArrayList<>();
        for (Request r : requests) {
            if (r.date().isAfter(to)) {
                out.add(Result.refused(r.id(), AFTER_TO));
                continue;
            }
            Optional<DayData> day = days.computeIfAbsent(r.date(),
                    d -> files.apply(d).map(content -> DayData.parse(d, content, s.vixLimits(), false)));
            out.add(day.isEmpty() ? Result.refused(r.id(), NO_FILE)
                    : priceOne(day.get(), s, resolved.pricer(), close, r, maxGapMinutes));
        }
        return out;
    }

    static Result priceOne(DayData day, OdteSettings s, SpreadPricer pricer, LocalTime close, Request r,
            int maxGapMinutes) {
        SpreadDirection direction = switch (r.side()) {
            case "CALL" -> SpreadDirection.BEAR_CALL;
            case "PUT" -> SpreadDirection.BULL_PUT;
            default -> throw new IllegalArgumentException("side must be CALL or PUT, was " + r.side());
        };
        LocalTime time = r.time().withSecond(0).withNano(0);
        int step = s.stepMinutes();
        int minute = time.getHour() * 60 + time.getMinute();
        long maxGapSeconds = maxGapMinutes * 60L;
        for (int m = minute / step * step; m >= 0; m -= step) {
            LocalTime at = LocalTime.of(m / 60, m % 60);
            if (Duration.between(at, r.time()).getSeconds() > maxGapSeconds) {
                break; // the gap is measured in seconds: 10:45:40 is more than 10 minutes after 10:35
            }
            MarketView view = MarketView.at(day, at, s, close);
            if (!view.spx().valid() || !view.vix().valid()) {
                continue;
            }
            double spx = view.spx().value();
            double vix = view.vix().value();
            int gap = (int) Duration.between(at, r.time()).getSeconds();
            double price;
            try {
                price = pricer.price(spx, vix, at, direction, r.shortStrike(), r.longStrike());
            } catch (IllegalArgumentException e) {
                return new Result(r.id(), at, gap, spx, vix, null, PRICER_REFUSED);
            }
            if (!Double.isFinite(price)) {
                return new Result(r.id(), at, gap, spx, vix, null, PRICER_REFUSED);
            }
            return new Result(r.id(), at, gap, spx, vix, price, null);
        }
        return Result.refused(r.id(), NO_VALID_STEP);
    }
}
