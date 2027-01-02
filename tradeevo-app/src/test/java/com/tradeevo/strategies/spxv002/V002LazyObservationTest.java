package com.tradeevo.strategies.spxv002;

import static com.tradeevo.strategies.spxv002.V002Inputs.cutoff;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.AbstractList;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.observe.ExecutionObserver;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.strategy.PriorData;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.core.strategy.StrategyResult;
import com.tradeevo.core.strategy.StrategyRunContext;
import com.tradeevo.pricing.SpreadPricers;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.SessionInputs;
import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv001.SessionInputs.Vix;

/** Data that only observation reads is built only when something observes, and observing changes nothing. */
class V002LazyObservationTest {

    private static final LocalDate DATE = LocalDate.of(2030, 1, 7);
    private final ObjectMapper mapper = new ObjectMapper().findAndRegisterModules();
    private final CalendarDay day = new CalendarDay(DATE, Day.NORMAL);

    private static final class Recorder implements ExecutionObserver {
        final List<String> types = new ArrayList<>();
        final List<Object> data = new ArrayList<>();

        @Override
        public void observe(String type, Supplier<?> supplier) {
            types.add(type);
            data.add(supplier.get());
        }

        <T> List<T> of(Class<T> type) {
            return data.stream().filter(type::isInstance).map(type::cast).toList();
        }
    }

    /** A source row that fails the test if anything copies it. */
    private static final class UncopyableRow extends ObjectNode {
        UncopyableRow(ObjectNode row) {
            super(JsonNodeFactory.instance);
            setAll(row);
        }

        @Override
        public ObjectNode deepCopy() {
            throw new AssertionError("source row copied");
        }
    }

    private ObjectNode payload() {
        return new V002StrategyTest().day(DATE, 6000);
    }

    private static ObjectNode uncopyable(ObjectNode payload) {
        ArrayNode rows = (ArrayNode) payload.path("market_data").path("other_indexes_history");
        for (int i = 0; i < rows.size(); i++) {
            rows.set(i, new UncopyableRow((ObjectNode) rows.get(i)));
        }
        return payload;
    }

    @Test
    void projectionCopiesSourceRowsOnlyWhenAskedTo() {
        var lean = HistoricalObservations.project(uncopyable(payload()), day, V002Inputs.Evidence.MODELED, false);
        var full = HistoricalObservations.project(payload(), day, V002Inputs.Evidence.MODELED, true);

        assertThat(lean.history()).isEqualTo(full.history());
        assertThat(lean.addRows()).hasSameSizeAs(full.addRows()).allMatch(row -> row.source() == null);
        assertThat(lean.addRows()).extracting(HistoricalObservations.AddRow::value)
                .containsExactlyElementsOf(full.addRows().stream().map(HistoricalObservations.AddRow::value).toList());
        var source = full.addRows().get(3).source();
        assertThat(source.array()).isEqualTo("market_data.other_indexes_history");
        assertThat(source.ordinal()).isEqualTo(3);
        assertThat(source.original()).isEqualTo(payload().path("market_data").path("other_indexes_history").get(3));
        assertThatThrownBy(() -> HistoricalObservations.project(uncopyable(payload()), day,
                V002Inputs.Evidence.MODELED, true)).hasMessage("source row copied");
    }

    private StrategyResult run(ObjectNode data, ExecutionObserver observer) throws Exception {
        V002Strategy strategy = new V002Strategy(new SpreadPricers(AppTestSupport.PRICING_FILE, mapper));
        StrategyConfig config = mapper.readValue("{\"id\":\"v002\",\"strategyClass\":\""
                + V002Strategy.class.getName() + "\",\"dataset\":\"rawdata\",\"settings\":{\"variant\":\"EP_H1\"}}",
                StrategyConfig.class);
        return strategy.run(new StrategyRunContext(config, new RuleSet(List.of()), List.of(new DataFile(DATE, data)),
                RunMode.BACKTEST, observer,
                PriorData.of(List.of(new DataFile(DATE.minusDays(3), new V002StrategyTest().day(DATE.minusDays(3), 6000))))));
    }

    @Test
    void anUnobservedRunNeverCopiesSourceRows() throws Exception {
        assertThat(run(uncopyable(payload()), ExecutionObserver.NONE).metrics().get("trades")).isEqualTo(1);
        assertThatThrownBy(() -> run(uncopyable(payload()), new Recorder())).hasMessage("source row copied");
    }

    @Test
    void observingChangesNoResult() throws Exception {
        ObjectNode held = payload();
        ArrayNode readings = (ArrayNode) held.path("market_data").path("other_indexes_history");
        for (int i = 39; i < readings.size(); i++) {
            ((ObjectNode) readings.get(i)).put("vix", 1000.0);
        }
        for (ObjectNode data : List.of(payload(), held)) {
            Recorder recorder = new Recorder();
            StrategyResult observed = run(data.deepCopy(), recorder);
            StrategyResult plain = run(data.deepCopy(), ExecutionObserver.NONE);

            assertThat(plain.metrics()).isEqualTo(observed.metrics());
            assertThat(plain.details()).isEqualTo(observed.details());
            assertThat(plain.warnings()).isEqualTo(observed.warnings());
            assertThat(plain.assumptions()).isEqualTo(observed.assumptions());
            assertThat(recorder.types).contains("decision", "vix_windows", "spy_evaluation", "receipt", "trade");
        }
    }

    /** Delivers the day's bars and VIX to a session; it never gets a listing, so it never orders. */
    private V002Session session(ExecutionObserver observer) {
        var projection = HistoricalObservations.project(payload(), day, V002Inputs.Evidence.MODELED, false);
        Execution noOrders = new Execution() {
            @Override
            public void submit(Order order) {
                throw new AssertionError("no order expected");
            }

            @Override
            public void cancel(Order order, Instant requested) {
                throw new AssertionError("no order expected");
            }
        };
        var session = new V002Session(new V002Inputs.SessionContext(day, SessionInputs.CLOSE, null, "test"),
                V002Inputs.Variant.EP_H1, V002Inputs.Evidence.MODELED, null, projection.addRows(), null, noOrders,
                observer);
        List<V002Session.Receipt> receipts = new ArrayList<>();
        projection.history().bars().forEach(b -> receipts.add(receipt(b.available(), b)));
        projection.history().vix().forEach(v -> receipts.add(receipt(v.available(), v)));
        receipts.sort(Comparator.comparing(V002Session.Receipt::available));
        List<V002Session.Receipt> numbered = new ArrayList<>();
        Instant through = cutoff(day, 30);
        for (var r : receipts) {
            if (!r.available().isAfter(through)) {
                numbered.add(new V002Session.Receipt(r.available(), numbered.size() + 1, r.evidence(), r.original(),
                        r.projected()));
            }
        }
        session.advanceTo(through, numbered);
        return session;
    }

    private static V002Session.Receipt receipt(Instant available, Object value) {
        return new V002Session.Receipt(available, 0, V002Inputs.Evidence.MODELED, value, value);
    }

    @Test
    void anUnobservedSessionDecidesTheSameWithoutRecordingVixWindows() {
        Recorder recorder = new Recorder();
        var observed = session(recorder).snapshots();
        var plain = session(ExecutionObserver.NONE).snapshots();

        assertThat(plain).hasSameSizeAs(observed).isNotEmpty();
        for (int i = 0; i < plain.size(); i++) {
            var a = plain.get(i);
            var b = observed.get(i);
            assertThat(a.reason()).isEqualTo(b.reason());
            assertThat(a.ruler()).isEqualTo(b.ruler());
            assertThat(a.rulerVix()).isEqualTo(b.rulerVix());
            assertThat(a.currentVix()).isEqualTo(b.currentVix());
            assertThat(a.entry()).isEqualTo(b.entry());
            a.sides().forEach((side, view) -> {
                var other = b.sides().get(side).volatility();
                assertThat(view.state()).isEqualTo(b.sides().get(side).state());
                assertThat(view.volatility().state()).isEqualTo(other.state());
                assertThat(view.volatility().current()).isEqualTo(other.current());
                assertThat(view.volatility().reference()).isEqualTo(other.reference());
                assertThat(view.volatility().conflicts()).isEqualTo(other.conflicts());
                assertThat(view.volatility().windows()).isEmpty();
            });
        }
        assertThat(observed.getLast().sides().values()).allSatisfy(view -> assertThat(view.volatility().windows())
                .isNotEmpty().allSatisfy(window -> assertThat(window.visible()).isNotEmpty()));
        assertThat(recorder.types).contains("vix_windows");
    }

    @Test
    void anUnrecordedWindowSelectsTheSameVixWithoutListingTheVisiblePoints() {
        AtomicInteger streams = new AtomicInteger();
        List<Vix> points = HistoricalObservations.project(payload(), day, V002Inputs.Evidence.MODELED)
                .history().vix();
        List<Vix> counted = new AbstractList<>() {
            @Override
            public Vix get(int index) {
                return points.get(index);
            }

            @Override
            public int size() {
                return points.size();
            }

            @Override
            public Stream<Vix> stream() {
                streams.incrementAndGet();
                return super.stream();
            }
        };
        Instant from = day.at(LocalTime.of(10, 30));
        Instant at = cutoff(day, 18);

        Vix unrecorded = PressureEvidence.vixWindow(counted, "CURRENT", from, at, at, false, new ArrayList<>(), null);
        int selectionOnly = streams.getAndSet(0);
        List<PressureEvidence.VixWindow> windows = new ArrayList<>();
        Vix recorded = PressureEvidence.vixWindow(counted, "CURRENT", from, at, at, false, new ArrayList<>(), windows);

        assertThat(unrecorded).isNotNull().isEqualTo(recorded);
        assertThat(streams.get()).isEqualTo(selectionOnly + 1);
        assertThat(windows).singleElement().satisfies(w -> assertThat(w.visible()).isNotEmpty());
    }
}
