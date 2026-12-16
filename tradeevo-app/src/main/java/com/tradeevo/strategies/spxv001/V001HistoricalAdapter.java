package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import com.tradeevo.strategies.spxv001.Execution.Event;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv001.SessionInputs.Timing;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.Calendar;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.CoverageIssue;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.DayInput;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.InputProvenance;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.LegModel;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.Prepared;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.PricingEvidence;
import com.tradeevo.strategies.spxv001.Valuations.Source;

import static com.tradeevo.strategies.spxv001.HistoricalAtomicSimulator.earlier;
import static com.tradeevo.strategies.spxv001.SessionInputs.CLOSE;

/** Development adapter with supplied sources. No filesystem history loader or runtime registry is attached. */
final class V001HistoricalAdapter {
    record Manifest(String strategyId, String version, String specificationRevision, String specificationCommit,
                    String pivotIndexBasis,
                    LocalDate session, String calendarRevision, String calendarProvenance, InputProvenance sources,
                    HistoricalRunConfig candidate, String executionLabel, String strategyCheckpoint,
                    String adapterEvidence, boolean acceptedForHistoricalEvaluation) {}
    record Result(Manifest manifest, List<V001Session.Tick> trace, List<HistoricalAtomicSimulator.Attempt> matches,
                  List<Execution.Order> orders, List<CoverageIssue> coverageIssues, List<PricingEvidence> pricingEvidence,
                  V001Session.State state, V001Session.Closure outcome, boolean terminalUnresolved) {
        Result {
            trace = List.copyOf(trace);
            matches = List.copyOf(matches);
            orders = List.copyOf(orders);
            coverageIssues = List.copyOf(coverageIssues);
            pricingEvidence = List.copyOf(pricingEvidence);
        }
    }

    private final HistoricalRunConfig config;
    private final Calendar calendar;
    private final LegModel pricer;
    private final String markProvenance;

    V001HistoricalAdapter(HistoricalRunConfig config, Calendar calendar) {
        this.config = Objects.requireNonNull(config);
        this.calendar = Objects.requireNonNull(calendar);
        var model = config.model().pricer();
        this.pricer = (spot, vix, time, leg) -> BigDecimal.valueOf(
                model.price(spot, leg.strike().doubleValue(), vix, time, leg.type()));
        this.markProvenance = "MODEL / TradeEVO ZeroDteOptionPricer (Black-Scholes) / " + config.model().provenance();
    }

    V001HistoricalAdapter(HistoricalRunConfig config, Calendar calendar, LegModel fixture) {
        this.config = Objects.requireNonNull(config);
        this.calendar = Objects.requireNonNull(calendar);
        this.pricer = Objects.requireNonNull(fixture);
        this.markProvenance = "MODEL / injected synthetic fixture (no historical pricing claim)";
    }

    Run prepare(DayInput input) {
        Prepared prepared = V001HistoricalInputs.prepare(calendar, input, config, pricer, markProvenance);
        return new Run(prepared, config, calendar);
    }

    static final class Run {
        private final Prepared prepared;
        private final HistoricalAtomicSimulator simulator;
        private final V001Session strategy;
        private final Manifest manifest;
        private final Instant sessionClose;
        private final List<V001Session.Tick> trace = new ArrayList<>();
        private boolean closeDriven;
        private boolean settlementSent;
        private Instant through;

        Run(Prepared prepared, HistoricalRunConfig config, Calendar calendar) {
            this.prepared = prepared;
            sessionClose = prepared.day().at(CLOSE);
            simulator = prepared.series() != null
                    ? new HistoricalAtomicSimulator(prepared.series(), sessionClose, config, prepared.history().snapshots())
                    : null;
            strategy = new V001Session(prepared.day(), Source.MODEL, simulator == null ? new Execution() {
                @Override
                public void submit(Order order) {
                    throw new IllegalStateException("Order submitted on a non-trading day");
                }

                @Override
                public void cancel(Order order, Instant requested) {
                    throw new IllegalStateException("Cancellation on a non-trading day");
                }
            } : simulator);
            manifest = new Manifest(V001Session.STRATEGY_ID, V001Session.VERSION, V001Session.REVISION,
                    V001Session.SOURCE_COMMIT, V001Diagnostics.PIVOT_INDEX_BASIS, prepared.day().date(),
                    calendar.revision(), calendar.provenance(),
                    prepared.provenance(), config, "SIMULATED_ATOMIC / " + config.fees().kind(),
                    "022c9af66ef37e16135985e8c054aaf7971462b3",
                    "development candidate; strategyCheckpoint identifies the r4 baseline", false);
        }

        /** Incremental and batched advances share this driver. No horizon substitutes for finality or settlement. */
        void advanceTo(Instant watermark) {
            if (through != null && watermark.isBefore(through)) {
                throw new IllegalArgumentException("Session watermark cannot move backward");
            }
            Instant next;
            while ((next = nextEventTime()) != null && !next.isAfter(watermark)) {
                List<Event> available = new ArrayList<>();
                if (simulator != null) available.addAll(simulator.advanceTo(next));
                if (!settlementSent && prepared.settlement() != null && prepared.settlement().available().equals(next)) {
                    available.add(prepared.settlement());
                    settlementSent = true;
                }
                if (next.equals(sessionClose)) closeDriven = true;
                trace.addAll(strategy.advanceTo(next, prepared.history(), available));
            }
            through = watermark;
        }

        private Instant nextEventTime() {
            if (prepared.day().day() == Day.NORMAL && simulator == null) return null;
            LocalTime grid = strategy.nextDecision();
            Instant next = grid == null ? null : prepared.day().at(grid).plus(Timing.R4.evaluationDelay());
            if (simulator != null) {
                if (!closeDriven) next = earlier(next, sessionClose);
                var orderTime = simulator.nextTime();
                if (orderTime != null) next = earlier(next, orderTime);
            }
            if (!settlementSent && prepared.settlement() != null) {
                next = earlier(next, prepared.settlement().available());
            }
            return next;
        }

        Result result() {
            var state = strategy.state();
            boolean eligibleButUnresolved = prepared.day().day() == Day.NORMAL
                    && state != V001Session.State.CLOSED && state != V001Session.State.DONE_NO_TRADE;
            return new Result(manifest, trace, simulator == null ? List.of() : simulator.attempts(),
                    simulator == null ? List.of() : simulator.submitted(), prepared.issues(),
                    prepared.pricingEvidence().stream().filter(e -> through != null && !e.completed().isAfter(through))
                            .toList(), state, strategy.closure(), eligibleButUnresolved);
        }
    }
}
