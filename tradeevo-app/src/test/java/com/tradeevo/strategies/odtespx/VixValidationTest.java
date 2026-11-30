package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.DATE;
import static com.tradeevo.strategies.odtespx.OdteFixtures.day;
import static com.tradeevo.strategies.odtespx.OdteFixtures.point;
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.strategies.odtespx.DayData.Point;
import com.tradeevo.strategies.odtespx.VixValidation.Check;

/** E001: every VIX point is checked once, from itself and earlier points only. */
class VixValidationTest {

    private static List<Check> checks(Double... vix) {
        ObjectNode day = day();
        for (int i = 0; i < vix.length; i++) {
            point(day, String.format("10:%02d", i * 5), vix[i], 100.0);
        }
        return DayData.parse(DATE, day, VixValidation.Limits.DEFAULT).history().stream().map(Point::vixCheck).toList();
    }

    @Test
    void anIsolatedSpikeUpIsRejected() {
        // 2026-06-23 10:25: 154 between 19.49 and 19.13
        assertThat(checks(19.49, 154.0, 19.13)).containsExactly(Check.ACCEPTED, Check.OUT_OF_RANGE, Check.ACCEPTED);
    }

    @Test
    void anIsolatedSpikeDownIsRejected() {
        // 2026-05-04 10:30: 1.0 between 17.49 and 17.21
        assertThat(checks(17.49, 1.0, 17.21)).containsExactly(Check.ACCEPTED, Check.OUT_OF_RANGE, Check.ACCEPTED);
    }

    @Test
    void aNonPositiveValueIsRejected() {
        assertThat(checks(19.14, -622.0, 0.0, 19.25))
                .containsExactly(Check.ACCEPTED, Check.OUT_OF_RANGE, Check.OUT_OF_RANGE, Check.ACCEPTED);
    }

    @Test
    void aJumpInsideTheRangeIsRejected() {
        // 2026-06-29 11:00: 75 between 18.41 and 18.52
        assertThat(checks(18.41, 75.0, 18.52)).containsExactly(Check.ACCEPTED, Check.JUMP, Check.ACCEPTED);
    }

    @Test
    void twoConsecutiveBadPointsAreBothRejected() {
        // 2026-06-18 09:45 and 09:50: 898 and 868 agree with each other but are out of range
        assertThat(checks(16.98, 898.0, 868.0, 17.32))
                .containsExactly(Check.ACCEPTED, Check.OUT_OF_RANGE, Check.OUT_OF_RANGE, Check.ACCEPTED);
    }

    @Test
    void aSustainedRiseIsAcceptedFromItsSecondPoint() {
        assertThat(checks(20.0, 32.0, 33.0, 33.5))
                .containsExactly(Check.ACCEPTED, Check.JUMP, Check.NEW_LEVEL, Check.ACCEPTED);
    }

    @Test
    void aSustainedFallIsAcceptedFromItsSecondPoint() {
        assertThat(checks(40.0, 18.0, 18.2)).containsExactly(Check.ACCEPTED, Check.JUMP, Check.NEW_LEVEL);
    }

    @Test
    void aBadPrintInsideASustainedMoveDoesNotBreakTheConfirmation() {
        assertThat(checks(20.0, 32.0, 500.0, 33.0))
                .containsExactly(Check.ACCEPTED, Check.JUMP, Check.OUT_OF_RANGE, Check.NEW_LEVEL);
    }

    @Test
    void jumpsThatDisagreeWithEachOtherStayRejected() {
        assertThat(checks(20.0, 40.0, 70.0, 20.5)).containsExactly(Check.ACCEPTED, Check.JUMP, Check.JUMP,
                Check.ACCEPTED);
    }

    @Test
    void theFirstPointIsCheckedOnlyAgainstTheRange() {
        assertThat(checks(45.0, 18.0, 18.2)).containsExactly(Check.ACCEPTED, Check.JUMP, Check.NEW_LEVEL);
        assertThat(checks(478.0, 18.16)).containsExactly(Check.OUT_OF_RANGE, Check.ACCEPTED);
    }

    @Test
    void pointsWithoutVixAreSkippedAndHaveNoCheck() {
        assertThat(checks(19.0, null, 19.2)).containsExactly(Check.ACCEPTED, null, Check.ACCEPTED);
    }

    @Test
    void aPointKeepsItsRawValueAndTheReferenceItWasComparedWith() {
        ObjectNode day = day();
        point(day, "10:20", 19.49, 88.0);
        point(day, "10:25", 154.0, 159.0);
        Point bad = DayData.parse(DATE, day, VixValidation.Limits.DEFAULT).history().get(1);
        assertThat(bad.vix()).isEqualTo(154.0);
        assertThat(bad.vixReference()).isEqualTo(19.49);
        assertThat(bad.vixUsable()).isFalse();
        assertThat(bad.add()).isEqualTo(159.0);
    }

    @Test
    void aPointsCheckDoesNotChangeWhenLaterPointsArrive() {
        Double[] series = {20.0, 32.0, 33.0, 154.0, 33.2, 18.0, 18.1};
        List<Check> all = checks(series);
        for (int n = 1; n <= series.length; n++) {
            assertThat(checks(java.util.Arrays.copyOf(series, n))).containsExactlyElementsOf(all.subList(0, n));
        }
    }

    @Test
    void theLimitsComeFromTheSettings() {
        OdteSettings s = OdteFixtures.settings("{'points':{},'vixMin':10,'vixMax':40,'maxVixStepChange':0.2}");
        ObjectNode day = day();
        point(day, "10:00", 9.0, 1.0);
        point(day, "10:05", 20.0, 1.0);
        point(day, "10:10", 25.0, 1.0);
        point(day, "10:15", 45.0, 1.0);
        assertThat(DayData.parse(DATE, day, s.vixLimits()).history()).extracting(Point::vixCheck)
                .containsExactly(Check.OUT_OF_RANGE, Check.ACCEPTED, Check.JUMP, Check.OUT_OF_RANGE);
    }
}
