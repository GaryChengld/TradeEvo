package com.tradeevo.market;

import java.time.Instant;
import java.util.List;

import org.junit.jupiter.api.Test;

import static com.tradeevo.market.CausalSwings.Direction.*;
import static com.tradeevo.market.CausalSwings.Kind.*;
import static org.assertj.core.api.Assertions.*;

class CausalSwingsTest {
    private static Ohlc bar(int i, double h, double l, double c) {
        return new Ohlc(Instant.EPOCH.plusSeconds(i * 300L), c, h, l, c);
    }

    @Test
    void sameBarBothWaitsThenDifferentBarsConfirmInOccurrenceOrder() {
        var swings = new CausalSwings(5);
        swings.append(bar(1, 120, 100, 110));
        assertThat(swings.direction()).isEqualTo(NONE);
        swings.append(bar(2, 120, 100, 110));
        assertThat(swings.pivots()).isEmpty();
        swings.append(bar(3, 121, 101, 110));
        assertThat(swings.direction()).isEqualTo(DOWN);
        assertThat(swings.pivots()).extracting(CausalSwings.Pivot::kind).containsExactly(LOW, HIGH);
        assertThat(swings.pivots()).extracting(CausalSwings.Pivot::index).containsExactly(0, 2);
        assertThat(swings.pivots()).extracting(CausalSwings.Pivot::confirmationIndex).containsOnly(2);
    }

    @Test
    void mirrorBothAndSameBarResetUsesCloseRatherThanWick() {
        var swings = new CausalSwings(5);
        swings.append(bar(1, 120, 100, 110));
        swings.append(bar(2, 119, 99, 110));
        assertThat(swings.direction()).isEqualTo(UP);
        assertThat(swings.pivots()).extracting(CausalSwings.Pivot::kind).containsExactly(HIGH, LOW);
        swings.append(bar(3, 109, 105, 105));
        assertThat(swings.pivots().getLast().price()).isEqualTo(110);
        assertThat(swings.pivots().getLast().occurrence()).isEqualTo(bar(2, 119, 99, 110).end());
    }

    @Test
    void thresholdEqualityTieAndRecomputationForEveryPrefix() {
        var bars = List.of(bar(1, 105, 100, 105), bar(2, 110, 102, 106),
                bar(3, 110, 101, 105), bar(4, 106, 98, 102), bar(5, 109, 101, 103));
        var incremental = new CausalSwings(5);
        for (int i = 0; i < bars.size(); i++) {
            var before = incremental.pivots();
            incremental.append(bars.get(i));
            var full = new CausalSwings(5);
            bars.subList(0, i + 1).forEach(full::append);
            var after = incremental.pivots();
            assertThat(after).isEqualTo(full.pivots());
            assertThat(after.subList(0, before.size())).isEqualTo(before);
            assertThat(incremental.direction()).isEqualTo(full.direction());
        }
        assertThat(incremental.pivots()).extracting(CausalSwings.Pivot::price).containsExactly(100.0, 110.0, 98.0);
        assertThat(incremental.pivots()).extracting(CausalSwings.Pivot::index).containsExactly(0, 1, 3);
        assertThat(incremental.pivots()).extracting(CausalSwings.Pivot::confirmationIndex).containsExactly(0, 2, 4);
        assertThatThrownBy(() -> incremental.append(bars.getLast())).isInstanceOf(IllegalArgumentException.class);
        assertThat(new CausalSwings(5).pivots()).isEmpty();
        assertThat(new CausalSwings(5).direction()).isEqualTo(NONE);
    }

    @Test
    void comparesBothKindsAndViolatesOnlyStrictlyAfterOccurrence() {
        List<CausalSwings.Pivot> pivots = List.of(
                pivot(LOW, 100, 0), pivot(HIGH, 120, 1), pivot(LOW, 103, 2), pivot(HIGH, 117, 3));
        assertThat(MarketStructure.compare(pivots, LOW, 3).orElseThrow().relation())
                .isEqualTo(MarketStructure.Relation.HIGHER_LOW);
        assertThat(MarketStructure.compare(pivots, HIGH, 3).orElseThrow().relation())
                .isEqualTo(MarketStructure.Relation.LOWER_HIGH);
        assertThat(MarketStructure.compare(pivots, HIGH, 3.01).orElseThrow().relation())
                .isEqualTo(MarketStructure.Relation.WITHIN_MARGIN);
        var low = pivots.get(2);
        var touch = bar(4, 113, 103, 105);
        var undercut = bar(5, 110, 102, 107);
        assertThat(MarketStructure.firstViolation(List.of(bar(2, 110, 99, 106), touch), low)).isEmpty();
        assertThat(MarketStructure.firstViolation(List.of(touch, undercut), low)).contains(undercut);
        assertThat(MarketStructure.firstViolation(List.of(bar(4, 117, 106, 110)), pivots.getLast())).isEmpty();
        var overshoot = bar(5, 118, 106, 110);
        assertThat(MarketStructure.firstViolation(List.of(overshoot), pivots.getLast())).contains(overshoot);
    }

    private static CausalSwings.Pivot pivot(CausalSwings.Kind kind, double price, int i) {
        return new CausalSwings.Pivot(kind, price, i, Instant.EPOCH.plusSeconds(i * 300L),
                i + 1, Instant.EPOCH.plusSeconds((i + 1) * 300L));
    }
}
