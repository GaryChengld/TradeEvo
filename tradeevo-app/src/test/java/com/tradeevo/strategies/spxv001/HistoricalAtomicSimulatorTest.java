package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;

import com.tradeevo.pricing.BlackScholesParams;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.TimeParams;
import com.tradeevo.strategies.spxv001.Execution.*;
import com.tradeevo.strategies.spxv001.Valuations.*;

import org.junit.jupiter.api.Test;

import static com.tradeevo.strategies.spxv001.ExampleFixture.*;
import static org.assertj.core.api.Assertions.*;

class HistoricalAtomicSimulatorTest {
    private static final Leg SHORT = new Leg(SERIES, OptionType.PUT, E1_PAIR.shortStrike());
    private static final Leg LONG = new Leg(SERIES, OptionType.PUT, E1_PAIR.longStrike());
    private static final HistoricalRunConfig CONFIG = HistoricalRunConfig.candidate(
            new HistoricalRunConfig.Fees(HistoricalRunConfig.FeeKind.EXPLICIT_ZERO, BigDecimal.ZERO, "synthetic zero"),
            new HistoricalRunConfig.Model("synthetic test unused pricing configuration",
                    new TimeParams(t("09:30"), t("16:00"), 252, 390),
                    new BlackScholesParams(1, 0, 1, 1, 0, 0, 0, 0, 0, 0)));

    @Test
    void neverMatchesStaleOrFutureEvidenceAndMatchesOnlyWhenNewMarkBecomesAvailable() {
        var s = sim(mark("10:25", "10:25:30", "1.10", null), mark("10:32", "10:33", "1.10", null));
        s.advanceTo(at("10:31"));
        s.submit(order("10:31", "10:36"));
        assertThat(s.advanceTo(at("10:32:59"))).isEmpty();
        assertThat(s.attempts()).singleElement().extracting(HistoricalAtomicSimulator.Attempt::result)
                .isEqualTo(HistoricalAtomicSimulator.Check.NO_ELIGIBLE_MARK);
        assertThat(s.advanceTo(at("10:33"))).isEmpty();
        assertThat(s.attempts().getLast().at()).isEqualTo(at("10:33"));
        var report = s.advanceTo(at("10:33:01")).getFirst();
        assertThat(report.status()).isEqualTo(Status.FILLED);
        assertThat(report.occurred()).isEqualTo(at("10:33"));
        assertThat(report.available()).isEqualTo(at("10:33:01"));
        assertThat(report.fills()).hasSize(2).extracting(fill -> fill.occurred()).containsOnly(at("10:33"));
        assertThat(report.finalQuantities()).isEqualTo(Map.of(SHORT, 1, LONG, 1));
        assertThat(report.costs()).isEqualByComparingTo("0.00");
        assertThat(s.advanceTo(at("16:30"))).isEmpty();
    }

    @Test
    void markAtExactMaximumAgeIsEligible() {
        var s = sim(mark("10:26:01", "10:26:30", "1.02", null));
        s.advanceTo(at("10:31"));
        s.submit(order("10:31", "10:36"));
        assertThat(s.advanceTo(at("10:31:02")).getFirst().status()).isEqualTo(Status.FILLED);
        assertThat(s.attempts().getFirst().modeledNetCredit()).isEqualByComparingTo("1.00");
    }

    @Test
    void markOlderThanMaximumAgeIsNotUsed() {
        var s = sim(mark("10:25:59", "10:26:30", "1.02", null));
        s.advanceTo(at("10:31"));
        s.submit(order("10:31", "10:36"));
        assertThat(s.advanceTo(at("10:36:02")).getFirst().status()).isEqualTo(Status.EXPIRED);
        assertThat(s.attempts()).extracting(HistoricalAtomicSimulator.Attempt::result)
                .containsOnly(HistoricalAtomicSimulator.Check.NO_ELIGIBLE_MARK);
    }

    @Test
    void cancellationAndExpiryAreNotFinalityAndAnExpiryTimeMarkCannotMatch() {
        var s = sim(mark("10:36", "10:36", "1.10", null));
        s.advanceTo(at("10:31"));
        var order = order("10:31", "10:36");
        s.submit(order);
        assertThat(s.advanceTo(at("10:36"))).isEmpty();
        s.cancel(order, at("10:36"));
        assertThat(s.advanceTo(at("10:36:01"))).isEmpty();
        var terminal = s.advanceTo(at("10:36:02")).getFirst();
        assertThat(terminal.status()).isEqualTo(Status.CANCELLED);
        assertThat(terminal.finalQuantities()).isEmpty();
        assertThat(terminal.fills()).isEmpty();
        assertThat(s.advanceTo(at("10:40"))).isEmpty();
    }

    @Test
    void incompatibleDirectPairIsNotSilentlyReplacedByLegs() {
        var s = sim(mark("10:30", "10:31", "1.20", "1.10"));
        s.advanceTo(at("10:31"));
        s.submit(order("10:31", "10:36"));
        assertThat(s.advanceTo(at("10:31:02"))).isEmpty();
        assertThat(s.attempts().getFirst().result()).isEqualTo(HistoricalAtomicSimulator.Check.INCONSISTENT_PAIR);
        assertThat(s.advanceTo(at("10:36:02")).getFirst().status()).isEqualTo(Status.EXPIRED);
    }

    @Test
    void lateReportPreservesPreCutoffOccurrenceAndCutoffBlocksNewMatchesAndOrders() {
        var s = sim(mark("15:59:50", "15:59:58", "1.10", null), mark("16:00", "16:00", "1.10", null));
        s.advanceTo(at("15:59:58.500"));
        var order = order("15:59:58.500", "16:04:58.500");
        s.submit(order);
        assertThat(s.advanceTo(at("16:00"))).isEmpty();
        s.cancel(order, at("16:00"));
        var fill = s.advanceTo(at("16:00:00.500")).getFirst();
        assertThat(fill.status()).isEqualTo(Status.FILLED);
        assertThat(fill.occurred()).isEqualTo(at("15:59:59.500"));
        assertThat(fill.available()).isEqualTo(at("16:00:00.500"));
        assertThatThrownBy(() -> s.submit(order("16:00:00.500", "16:05:00.500")))
                .isInstanceOf(IllegalArgumentException.class).hasMessageContaining("cutoff");

        var late = sim(mark("16:00", "16:00", "1.10", null));
        late.advanceTo(at("15:59:59"));
        late.submit(order("15:59:59", "16:04:59"));
        assertThat(late.advanceTo(at("16:00:02")).getFirst().status()).isEqualTo(Status.EXPIRED);
        assertThat(late.attempts()).isEmpty();
    }

    @Test
    void rejectsCrossExpiryAndIncoherentSnapshotWithoutFilling() {
        Series different = new Series("synthetic next day", ExampleFixture.DATE.plusDays(1));
        Leg wrong = new Leg(different, OptionType.PUT, E1_PAIR.longStrike());
        var s = sim();
        s.advanceTo(at("10:31"));
        var order = new Order(1, Action.SELL_LIMIT, E1_PAIR, 1, bd("1.00"), t("10:30"), at("10:31"),
                at("10:36"), List.of(new Exposure(SHORT, -1), new Exposure(wrong, 1)));
        assertThatThrownBy(() -> s.submit(order)).isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("cross-series");
        assertThat(s.submitted()).isEmpty();
        var incoherent = new Snapshot(at("10:30"), at("10:31"), Source.MODEL, Map.of(),
                Map.of(SHORT, new Value(bd("2.00"), at("10:31:01"), true)));
        assertThatThrownBy(() -> sim(incoherent)).isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("coherent MODEL");
    }

    private static HistoricalAtomicSimulator sim(Snapshot... snapshots) {
        return new HistoricalAtomicSimulator(SERIES, at("16:00"), CONFIG, List.of(snapshots));
    }

    private static Order order(String submitted, String expires) {
        return new Order(1, Action.SELL_LIMIT, E1_PAIR, 1, bd("1.00"), t("10:30"), at(submitted), at(expires),
                List.of(new Exposure(SHORT, -1), new Exposure(LONG, 1)));
    }

    private static Snapshot mark(String observation, String completion, String legNet, String direct) {
        Instant available = at(completion);
        return new Snapshot(at(observation), available, Source.MODEL,
                direct == null ? Map.of() : Map.of(E1_PAIR, new Value(bd(direct), available, true)),
                Map.of(SHORT, new Value(bd("2.00").add(bd(legNet)), available, true),
                        LONG, new Value(bd("2.00"), available, true)), observation);
    }
}
