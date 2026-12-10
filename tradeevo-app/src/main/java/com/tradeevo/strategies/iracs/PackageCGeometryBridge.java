package com.tradeevo.strategies.iracs;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.ZeroDteOptionPricer;

/** Synthetic-callable IRACS geometry adapter. All option values come from the existing Java pricer. */
public final class PackageCGeometryBridge {

    public record Leg(BigDecimal strike, BigDecimal premium) { }

    public record Geometry(String sessionEligibility, String state, String reason, String side,
            BigDecimal shortStrike, BigDecimal longStrike, BigDecimal shortPremium, BigDecimal longPremium,
            BigDecimal rawNetCredit, BigDecimal normalizedCredit, String boundaryNormalization,
            BigDecimal isd, BigDecimal targetDeviation) { }

    private PackageCGeometryBridge() { }

    /** Canonical exact decimal protocol form shared with the Python JSONL writer. */
    public static String decimalText(BigDecimal value) {
        if (value == null || value.signum() == 0) return value == null ? null : "0";
        return value.stripTrailingZeros().toPlainString();
    }

    /**
     * Price a synthetic strike grid with the existing pricer and apply IR003 nearest-premium construction.
     * No new pricing formula/configuration is introduced.
     */
    public static Geometry priceAndSelect(double spot, double vix, LocalTime time, String side,
            ZeroDteOptionPricer pricer, boolean earlyClose) {
        if (earlyClose) return new Geometry("INELIGIBLE_EARLY_CLOSE", null, null, side,
                null, null, null, null, null, null, null, null, null);
        if (Double.isNaN(spot)) return unknown("NO_SPOT", side);
        if (Double.isNaN(vix)) return unknown("NO_VIX", side);
        if (time == null || time.isBefore(LocalTime.of(9, 30)) || !time.isBefore(LocalTime.of(16, 0))
                || pricer == null || !Double.isFinite(spot) || !Double.isFinite(vix)
                || spot <= 0 || vix <= 0) return invalid("BAD_REQUEST", side);
        final SpreadDirection direction;
        try {
            direction = switch (side) {
                case "PCS" -> SpreadDirection.BULL_PUT;
                case "CCS" -> SpreadDirection.BEAR_CALL;
                default -> null;
            };
        } catch (NullPointerException e) {
            return invalid("BAD_REQUEST", side);
        }
        if (direction == null) return invalid("BAD_REQUEST", side);

        OptionType type = direction.optionType();
        List<Leg> legs = new ArrayList<>();
        List<BigDecimal> universe = boundedUniverse(spot, direction);
        if (universe.isEmpty()) return invalid("EMPTY_UNIVERSE", side);
        int failures = 0;
        for (BigDecimal strike : universe) {
            try {
                double value = pricer.price(spot, strike.doubleValue(), vix, time, type);
                if (!Double.isFinite(value) || value < 0) failures++;
                else legs.add(new Leg(strike, BigDecimal.valueOf(value)));
            } catch (RuntimeException failure) {
                failures++;
            }
        }
        if (failures == universe.size()) return pricingError("ALL_STRIKES_FAILED", side);
        if (failures > 0) return unknown("INCOMPLETE_SEARCH", side);
        Geometry selected = select(spot, side, legs);
        if (!"PRICING_ERROR".equals(selected.state()) || !"LONG_LEG_FAILED".equals(selected.reason())) {
            return selected;
        }
        try {
            double value = pricer.price(spot, selected.longStrike().doubleValue(), vix, time, type);
            if (!Double.isFinite(value) || value < 0) return pricingError("LONG_LEG_FAILED", side);
            return withCredit(selected, BigDecimal.valueOf(value));
        } catch (RuntimeException failure) {
            return pricingError("LONG_LEG_FAILED", side);
        }
    }

    /** Shared construction step, exposed for paired Python/Java synthetic fixtures. */
    public static Geometry select(double spot, String side, List<Leg> legs) {
        if (!Double.isFinite(spot) || spot <= 0 || legs == null) return invalid("BAD_REQUEST", side);
        final SpreadDirection direction;
        if ("PCS".equals(side)) direction = SpreadDirection.BULL_PUT;
        else if ("CCS".equals(side)) direction = SpreadDirection.BEAR_CALL;
        else return invalid("BAD_REQUEST", side);
        BigDecimal spotDecimal = BigDecimal.valueOf(spot);
        BigDecimal target = new BigDecimal("1.10");
        BigDecimal width = new BigDecimal("10");
        if (legs.stream().anyMatch(leg -> leg == null || leg.strike() == null || leg.premium() == null
                || leg.premium().signum() < 0)) return invalid("BAD_GEOMETRY", side);
        List<Leg> eligible = legs.stream().filter(leg -> leg != null && leg.strike() != null
                && leg.premium() != null && leg.premium().signum() >= 0
                && (direction == SpreadDirection.BULL_PUT ? spotDecimal.compareTo(leg.strike()) > 0
                        : leg.strike().compareTo(spotDecimal) > 0)).toList();
        if (eligible.isEmpty()) return infeasible("EMPTY_UNIVERSE", side);
        BigDecimal min = eligible.stream().map(Leg::premium).min(Comparator.naturalOrder()).orElseThrow();
        BigDecimal max = eligible.stream().map(Leg::premium).max(Comparator.naturalOrder()).orElseThrow();
        if (min.compareTo(target) > 0 || max.compareTo(target) < 0) {
            return infeasible("NOT_BRACKETED", side);
        }
        Comparator<Leg> order = Comparator.comparing((Leg leg) -> leg.premium().subtract(target).abs())
                .thenComparing((Leg leg) -> direction == SpreadDirection.BULL_PUT
                                ? spotDecimal.subtract(leg.strike()) : leg.strike().subtract(spotDecimal),
                        Comparator.reverseOrder());
        Leg shortLeg = eligible.stream().min(order).orElseThrow();
        BigDecimal longStrike = direction == SpreadDirection.BULL_PUT
                ? shortLeg.strike().subtract(width) : shortLeg.strike().add(width);
        Leg longLeg = eligible.stream().filter(leg -> leg.strike().compareTo(longStrike) == 0).findFirst().orElse(null);
        BigDecimal isd = direction == SpreadDirection.BULL_PUT
                ? spotDecimal.subtract(shortLeg.strike()) : shortLeg.strike().subtract(spotDecimal);
        if (shortLeg.premium().signum() <= 0) return invalid("BAD_GEOMETRY", side);
        if (longLeg == null) return new Geometry("ELIGIBLE", "PRICING_ERROR", "LONG_LEG_FAILED", side,
                shortLeg.strike(), longStrike, shortLeg.premium(), null, null, null, null, isd,
                shortLeg.premium().subtract(target));
        return withCredit(new Geometry("ELIGIBLE", "PRICING_ERROR", "LONG_LEG_FAILED", side,
                shortLeg.strike(), longStrike, shortLeg.premium(), null, null, null, null, isd,
                shortLeg.premium().subtract(target)),
                longLeg.premium());
    }

    private static Geometry withCredit(Geometry selected, BigDecimal longPremium) {
        BigDecimal raw = selected.shortPremium().subtract(longPremium);
        BigDecimal width = new BigDecimal("10");
        BigDecimal tolerance = new BigDecimal("1e-12");
        BigDecimal normalized;
        String boundary = "NONE";
        if (raw.abs().compareTo(tolerance) <= 0) {
            normalized = BigDecimal.ZERO;
            if (raw.signum() != 0) boundary = "TO_ZERO";
        } else if (raw.subtract(width).abs().compareTo(tolerance) <= 0) {
            normalized = width;
            if (raw.compareTo(width) != 0) boundary = "TO_WIDTH";
        } else if (raw.signum() < 0 || raw.compareTo(width) > 0) {
            return new Geometry("ELIGIBLE", "INVALID", "RAW_SPREAD_OUT_OF_RANGE", selected.side(),
                    selected.shortStrike(), selected.longStrike(), selected.shortPremium(), longPremium,
                    raw, null, "NONE", selected.isd(), selected.targetDeviation());
        } else {
            normalized = raw;
        }
        if (normalized.signum() <= 0 || normalized.compareTo(width) >= 0) {
            return new Geometry("ELIGIBLE", "INVALID", "BAD_GEOMETRY", selected.side(),
                    selected.shortStrike(), selected.longStrike(), selected.shortPremium(), longPremium,
                    raw, normalized, boundary, selected.isd(), selected.targetDeviation());
        }
        return new Geometry("ELIGIBLE", "VALID", "OK", selected.side(), selected.shortStrike(),
                selected.longStrike(), selected.shortPremium(), longPremium, raw, normalized, boundary,
                selected.isd(), selected.targetDeviation());
    }

    private static List<BigDecimal> boundedUniverse(double spot, SpreadDirection direction) {
        BigDecimal s = BigDecimal.valueOf(spot), five = new BigDecimal("5");
        BigDecimal first, last;
        if (direction == SpreadDirection.BULL_PUT) {
            BigDecimal ceilS = s.divide(five, 0, RoundingMode.CEILING);
            first = ceilS.subtract(BigDecimal.ONE).multiply(five);
            BigDecimal anchor = s.subtract(new BigDecimal("30")).divide(five, 0, RoundingMode.FLOOR)
                    .multiply(five);
            last = anchor.subtract(new BigDecimal("500"));
        } else {
            BigDecimal floorS = s.divide(five, 0, RoundingMode.FLOOR);
            first = floorS.add(BigDecimal.ONE).multiply(five);
            BigDecimal anchor = s.add(new BigDecimal("30")).divide(five, 0, RoundingMode.CEILING)
                    .multiply(five);
            last = anchor.add(new BigDecimal("500"));
        }
        List<BigDecimal> result = new ArrayList<>();
        BigDecimal step = direction == SpreadDirection.BULL_PUT ? five.negate() : five;
        for (BigDecimal strike = first; direction == SpreadDirection.BULL_PUT
                ? strike.compareTo(last) >= 0 : strike.compareTo(last) <= 0; strike = strike.add(step)) {
            if (strike.signum() <= 0) continue;
            if (direction == SpreadDirection.BULL_PUT && strike.subtract(new BigDecimal("10")).signum() <= 0) {
                continue;
            }
            result.add(strike);
        }
        return result;
    }

    private static Geometry infeasible(String reason, String side) {
        return new Geometry("ELIGIBLE", "INFEASIBLE", reason, side,
                null, null, null, null, null, null, null, null, null);
    }

    private static Geometry unknown(String reason, String side) {
        return new Geometry("ELIGIBLE", "UNKNOWN", reason, side,
                null, null, null, null, null, null, null, null, null);
    }

    private static Geometry pricingError(String reason, String side) {
        return new Geometry("ELIGIBLE", "PRICING_ERROR", reason, side,
                null, null, null, null, null, null, null, null, null);
    }

    private static Geometry invalid(String reason) { return invalid(reason, null); }

    private static Geometry invalid(String reason, String side) {
        return new Geometry("ELIGIBLE", "INVALID", reason, side,
                null, null, null, null, null, null, null, null, null);
    }
}
