package com.tradeevo.strategies.odtespx;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalTime;
import java.util.Arrays;
import java.util.List;

import com.tradeevo.strategies.odtespx.DayData.Point;
import com.tradeevo.strategies.odtespx.VixValidation.Check;

import org.junit.jupiter.api.Test;

/** Frozen VIX-Q1 policy section 5, E4: the original user of the validator keeps its statuses and references. */
class VixQ1OriginalValidatorIsolationTest {
    @Test void E4() {
        List<Point> history = Arrays.stream(new Double[] {4.0, 16.0, null, 30.0, 142.0, 30.2, 66.0, 30.1})
                .map(v -> new Point(LocalTime.of(10, 0), v, null)).toList();
        var checked = VixValidation.apply(history, VixValidation.Limits.DEFAULT);
        assertThat(checked).extracting(Point::vixCheck).containsExactly(Check.OUT_OF_RANGE, Check.ACCEPTED, null,
                Check.JUMP, Check.OUT_OF_RANGE, Check.NEW_LEVEL, Check.JUMP, Check.ACCEPTED);
        assertThat(checked).extracting(Point::vixReference).containsExactly(null, null, null, 16.0, 16.0, 16.0,
                30.2, 30.2);
    }
}
