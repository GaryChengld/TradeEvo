package com.tradeevo.strategies.spxv002;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import com.tradeevo.pricing.BlackScholesParams;
import com.tradeevo.pricing.TimeParams;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.HistoricalAtomicSimulator;
import com.tradeevo.strategies.spxv001.HistoricalRunConfig;
import com.tradeevo.strategies.spxv001.Valuations.Source;
import com.tradeevo.strategies.spxv001.Valuations.Leg;
import com.tradeevo.strategies.spxv001.Valuations.Pair;
import com.tradeevo.strategies.spxv001.Valuations.Series;
import com.tradeevo.strategies.spxv001.Valuations.Snapshot;
import com.tradeevo.strategies.spxv001.Valuations.Value;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.SpreadDirection;
import org.junit.jupiter.api.Test;

/**
 * A fixed-entry replay must step the clock at the same instants as the run that simulated the entry order, or its
 * journal has fewer clock-advance records than the corrected control reference.
 */
class ExpAQ1EntryClockTest {
    private static final LocalDate DATE = LocalDate.of(2026, 4, 1);
    private static final Series SERIES = new Series("fixture", DATE);
    private static final Pair PAIR = new Pair(SERIES, SpreadDirection.BULL_PUT, new BigDecimal("5955"),
            new BigDecimal("5945"));
    private static final HistoricalRunConfig CONFIG = HistoricalRunConfig.candidate(
            new HistoricalRunConfig.Fees(HistoricalRunConfig.FeeKind.EXPLICIT_ZERO, BigDecimal.ZERO, "synthetic zero"),
            new HistoricalRunConfig.Model("synthetic unused pricing",
                    new TimeParams(LocalTime.of(9, 30), LocalTime.of(16, 0), 252, 390),
                    new BlackScholesParams(1, 0, 1, 1, 0, 0, 0, 0, 0, 0)));

    private record Trace(List<Instant> instants, List<Execution.Report> reports) {}

    private static Instant at(String time) {
        return DATE.atTime(LocalTime.parse(time)).atZone(ZoneId.of("America/New_York")).toInstant();
    }

    private static Execution.Order order() {
        return new Execution.Order(1, Execution.Action.SELL_LIMIT, PAIR, 1, new BigDecimal("0.90"), LocalTime.of(10, 30),
                at("10:31"), at("10:36"), List.of(new Execution.Exposure(new Leg(SERIES, OptionType.PUT,
                PAIR.shortStrike()), -1), new Execution.Exposure(new Leg(SERIES, OptionType.PUT, PAIR.longStrike()), 1)));
    }

    private static Snapshot mark(String time) {
        var shortLeg = new Leg(SERIES, OptionType.PUT, PAIR.shortStrike());
        var longLeg = new Leg(SERIES, OptionType.PUT, PAIR.longStrike());
        return new Snapshot(at(time), at(time), Source.MODEL,
                Map.of(PAIR, new Value(new BigDecimal("1.10"), at(time), true)),
                Map.of(shortLeg, new Value(new BigDecimal("1.50"), at(time), true),
                        longLeg, new Value(new BigDecimal("0.40"), at(time), true)), "model " + time);
    }

    private static HistoricalAtomicSimulator simulator(Snapshot... snapshots) {
        return new HistoricalAtomicSimulator(SERIES, at("16:00"), CONFIG, List.of(snapshots));
    }

    /** The original run: the simulator itself decides when the clock steps. */
    private static Trace original(boolean cancelAtOnce, Snapshot... snapshots) {
        var simulator = simulator(snapshots);
        simulator.advanceTo(at("10:31"));
        simulator.submit(order());
        if (cancelAtOnce) simulator.cancel(order(), at("10:31"));
        var trace = new Trace(new ArrayList<>(), new ArrayList<>());
        for (Instant next; (next = simulator.nextTime()) != null; ) {
            trace.instants().add(next);
            trace.reports().addAll(simulator.advanceTo(next));
        }
        return trace;
    }

    /** The replay of that run's recorded entry report. */
    private static Trace replay(Trace original, boolean entryClock, Snapshot... snapshots) {
        var report = original.reports().getFirst();
        var recorded = new FixedEntry.EntryOrder(order(), report.status(), report.occurred(), report.available(),
                report.fills(), report.costs());
        var simulator = simulator(snapshots);
        var port = new FixedEntry.Port(new FixedEntry(Map.of(), new LinkedHashMap<>(Map.of(1L, recorded))), simulator,
                entryClock);
        simulator.advanceTo(at("10:31"));
        port.submit(order());
        var trace = new Trace(new ArrayList<>(), new ArrayList<>());
        for (Instant next; (next = port.nextTime()) != null && trace.instants().size() < 20; ) {
            trace.instants().add(next);
            trace.reports().addAll(port.advanceTo(next));
        }
        return trace;
    }

    @Test void aFilledEntryStepsAtItsFirstMatchAndAtItsReport() {
        var original = original(false, mark("10:30"));
        // The first-match step carries no report: the report follows one second later.
        assertThat(original.instants()).containsExactly(at("10:31:01"), at("10:31:02"));
    }

    @Test void theReplayStepsAtTheSameInstantsForAFilledOrder() {
        var original = original(false, mark("10:30"));
        assertThat(replay(original, true, mark("10:30"))).isEqualTo(original);
    }

    @Test void theReplayStepsAtTheSameInstantsForAnExpiredOrder() {
        var original = original(false);
        assertThat(original.instants()).containsExactly(at("10:31:01"), at("10:36"), at("10:36:02"));
        assertThat(replay(original, true)).isEqualTo(original);
    }

    @Test void anOrderCancelledBeforeItsFirstMatchHasNoFirstMatchStep() {
        var original = original(true, mark("10:30"));
        assertThat(replay(original, true, mark("10:30"))).isEqualTo(original);
    }

    @Test void theOriginalExperimentAReplayIsUnchanged() {
        var original = original(false);
        assertThat(replay(original, false).instants()).containsExactly(at("10:36:02"));
    }
}
