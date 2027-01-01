package com.tradeevo.strategies.odtespx;

import java.util.ArrayList;
import java.util.List;

import com.tradeevo.market.VixQualification;
import com.tradeevo.strategies.odtespx.DayData.Point;

/**
 * Central VIX validation (experiment E001). Each history point's VIX is checked once, in file order, against the
 * point itself and earlier points only, so a check never changes when later points arrive. Raw values are kept;
 * everything downstream ({@code vix}, {@code vixOpen}, {@code vixChange}, {@code emDay}, strikes, prices) uses only
 * points whose check is usable.
 *
 * <p>The bad values in the data are another index's value written into the {@code vix} field (for example
 * {@code vix 478, add 498, tick 492}), so they are checked against plausibility, not against a statistical model.
 */
final class VixValidation {

    /** The checks, in the order they are tried. */
    enum Check {
        /** Within range and within {@code maxStepChange} of the last accepted value (or the first value of the day). */
        ACCEPTED,
        /** A jump confirmed by the point before it: within range of that rejected point, so the new level is used. */
        NEW_LEVEL,
        /** Outside {@code [min, max]}. */
        OUT_OF_RANGE,
        /** Within range, but too far from the last accepted value and not confirming an earlier jump. */
        JUMP;

        boolean usable() {
            return this == ACCEPTED || this == NEW_LEVEL;
        }
    }

    /**
     * @param min           lowest plausible VIX
     * @param max           highest plausible VIX
     * @param maxStepChange largest relative change from the last accepted value, as a fraction
     */
    record Limits(double min, double max, double maxStepChange) {
        static final Limits DEFAULT = new Limits(5, 100, 0.5);
    }

    private VixValidation() {
    }

    /**
     * Returns the points with their VIX check and the reference each was compared with. A rejected jump becomes the
     * candidate for a new level; the next in-range point that agrees with it is {@link Check#NEW_LEVEL} and becomes
     * the reference. The rejected point itself stays rejected.
     */
    static List<Point> apply(List<Point> history, Limits limits) {
        List<VixQualification.Result> results = VixQualification.apply(history.stream().map(Point::vix).toList(),
                new VixQualification.Limits(limits.min(), limits.max(), limits.maxStepChange()));
        List<Point> out = new ArrayList<>(history.size());
        for (int i = 0; i < history.size(); i++) {
            VixQualification.Result r = results.get(i);
            out.add(history.get(i).withCheck(r.check() == null ? null : Check.valueOf(r.check().name()),
                    r.comparedWith()));
        }
        return List.copyOf(out);
    }
}
