package com.tradeevo.market;

import java.util.ArrayList;
import java.util.List;

/**
 * The sequential VIX plausibility check, extracted unchanged from the {@code odtespx} strategy's validator so that
 * it can be shared. Each value is checked once, in the order supplied, against earlier values only. One call is one
 * session: the state starts empty, never expires and is not carried over.
 */
public final class VixQualification {

    /** The checks, in the order they are tried. */
    public enum Check {
        /** Within range and within {@code maxStepChange} of the last accepted value (or the first value). */
        ACCEPTED,
        /** A jump confirmed by a later value within range of that rejected one, so the new level is used. */
        NEW_LEVEL,
        /** Outside {@code [min, max]}. */
        OUT_OF_RANGE,
        /** Within range, but too far from the last accepted value and not confirming an earlier jump. */
        JUMP;

        public boolean usable() {
            return this == ACCEPTED || this == NEW_LEVEL;
        }
    }

    /**
     * @param min           lowest plausible VIX
     * @param max           highest plausible VIX
     * @param maxStepChange largest relative change from the last accepted value, as a fraction
     */
    public record Limits(double min, double max, double maxStepChange) {
        public static final Limits DEFAULT = new Limits(5, 100, 0.5);
    }

    /**
     * @param check        null when the value is missing
     * @param comparedWith the last accepted value at that point; null before the first one and for a missing value
     */
    public record Result(Check check, Double comparedWith) {}

    private VixQualification() {
    }

    /** One result per value; a null value is a missing observation and changes no state. */
    public static List<Result> apply(List<Double> values, Limits limits) {
        List<Result> out = new ArrayList<>(values.size());
        Double reference = null;
        Double candidate = null;
        for (Double v : values) {
            if (v == null) {
                out.add(new Result(null, null));
                continue;
            }
            Check check;
            Double comparedWith = reference;
            if (v < limits.min() || v > limits.max()) {
                check = Check.OUT_OF_RANGE;
            } else if (reference == null || close(v, reference, limits)) {
                check = Check.ACCEPTED;
            } else if (candidate != null && close(v, candidate, limits)) {
                check = Check.NEW_LEVEL;
            } else {
                check = Check.JUMP;
            }
            if (check.usable()) {
                reference = v;
                candidate = null;
            } else if (check == Check.JUMP) {
                candidate = v;
            }
            out.add(new Result(check, comparedWith));
        }
        return List.copyOf(out);
    }

    private static boolean close(double v, double reference, Limits limits) {
        return Math.abs(v / reference - 1) <= limits.maxStepChange();
    }
}
